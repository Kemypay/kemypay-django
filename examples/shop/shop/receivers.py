"""Marks orders paid from the payment_session.* webhooks. The signature, the 5 minute window and duplicate deliveries
are already handled by kemypay-django: this file only deals with the order.

Keep receivers fast (KemyPay waits at most 15 seconds for the answer). For slow work (emails, shipping), queue a task
here (Celery, Django tasks…) with transaction.on_commit.
"""

import logging
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.dispatch import receiver
from django.utils import timezone

import kemypay
from kemypay_django import is_live, signals

from .models import Order

log = logging.getLogger("shop")


@receiver(signals.payment_session_completed)
def order_paid(sender: Any, event: kemypay.Event, **kwargs: Any) -> None:
    """payment_session.completed: the money is in. Crypto (worldwide) or mobile money."""
    session = event.payment_session()
    if not _same_mode(event) or session is None or session.reference is None:
        return

    with transaction.atomic():
        order = Order.objects.select_for_update().filter(reference=session.reference).first()
        if order is None or order.is_paid:
            return  # unknown order, or already paid: never ship twice

        # Check the amount and currency against YOUR order, never against what the browser said.
        if session.currency != order.currency or not _same_amount(session.amount, order.amount):
            log.error("KemyPay: amount mismatch, order %s not marked paid", order.reference)
            return

        order.status = "paid"
        order.paid_at = timezone.now()
        order.payment_method = session.payment.method if session.payment else None  # "crypto" or "mobile_money"
        order.crypto_status = session.payment.crypto_status if session.payment else None  # crypto only
        order.save()

        # Crypto: `paid` / `paid_over` = the full amount arrived. `wrong_amount` (less than asked) and `paid_late`
        # also complete the session: the money is on your balance, decide what you deliver.
        if session.payment is not None and not session.payment.is_fully_paid:
            log.warning("KemyPay: order %s paid with crypto status %s, check before shipping", order.reference, order.crypto_status)

        log.info("KemyPay: order %s paid by %s, ship it", order.reference, order.payment_method)
        # transaction.on_commit(lambda: ship_order.delay(order.pk))


@receiver(signals.payment_session_expired)
@receiver(signals.payment_session_cancelled)
def order_closed(sender: Any, event: kemypay.Event, **kwargs: Any) -> None:
    """payment_session.expired / payment_session.cancelled: free the stock, let the customer start again."""
    session = event.payment_session()
    if not _same_mode(event) or session is None or session.reference is None:
        return
    Order.objects.filter(reference=session.reference, status="pending").update(status=session.status)


def _same_amount(a: str, b: str) -> bool:
    """"9.00" and "9.00000000" are the same amount. Compared as Decimal: no float, no rounding."""
    try:
        return Decimal(a) == Decimal(b)
    except InvalidOperation:
        return False


def _same_mode(event: kemypay.Event) -> bool:
    """A test event (from a sk_test_ key) must never deliver a real order, and a live event must not reach a test
    environment: accept only the events of the mode of our own secret key."""
    return event.is_live == is_live()
