"""Django signals sent for every verified KemyPay webhook.

Each receiver gets ``event`` (a :class:`kemypay.Event`, signature and age already checked, duplicates already
filtered) and ``request``. First :data:`webhook_received` (every event), then the signal of the event type:

.. code-block:: python

    from django.dispatch import receiver
    from kemypay_django import signals

    @receiver(signals.payment_session_completed)
    def mark_order_paid(sender, event, **kwargs):
        session = event.payment_session()
        ...

A receiver that raises makes the view answer 500, and KemyPay delivers the event again later: keep receivers fast and
idempotent, and queue the slow work (emails, shipping).
"""

from __future__ import annotations

import threading
from typing import Dict

from django.dispatch import Signal

__all__ = [
    "EVENT_TYPES",
    "signal_for",
    "webhook_received",
    "payment_session_completed",
    "payment_session_expired",
    "payment_session_cancelled",
    "payment_session_payment_failed",
    "crypto_payment_created",
    "crypto_payment_seen",
    "crypto_payment_accepted",
    "crypto_payment_wrong_amount_waiting",
    "crypto_payment_paid",
    "crypto_payment_paid_over",
    "crypto_payment_wrong_amount",
    "crypto_payment_paid_late",
    "crypto_payment_expired",
    "crypto_payment_cancelled",
    "crypto_payment_under_review",
    "crypto_payment_reversed",
    "crypto_payment_received",
    "mobile_money_collection_completed",
    "mobile_money_collection_failed",
]

#: Every event, whatever its type.
webhook_received = Signal()

#: The event types documented today, each with its own signal (``payment_session.completed`` →
#: ``payment_session_completed``). A type added later gets its signal from :func:`signal_for`.
EVENT_TYPES = (
    "payment_session.completed",
    "payment_session.expired",
    "payment_session.cancelled",
    "payment_session.payment_failed",
    "crypto.payment.created",
    "crypto.payment.seen",
    "crypto.payment.accepted",
    "crypto.payment.wrong_amount_waiting",
    "crypto.payment.paid",
    "crypto.payment.paid_over",
    "crypto.payment.wrong_amount",
    "crypto.payment.paid_late",
    "crypto.payment.expired",
    "crypto.payment.cancelled",
    "crypto.payment.under_review",
    "crypto.payment.reversed",
    "crypto.payment.received",
    "mobile_money.collection.completed",
    "mobile_money.collection.failed",
)

_lock = threading.Lock()
_by_type: Dict[str, Signal] = {event_type: Signal() for event_type in EVENT_TYPES}


def signal_for(event_type: str) -> Signal:
    """The signal of an event type, for example ``signal_for("crypto.payment.paid")``. Created on first use for a
    type this version does not list yet, so you can connect to it before KemyPay sends it."""
    with _lock:
        if event_type not in _by_type:
            _by_type[event_type] = Signal()
        return _by_type[event_type]


payment_session_completed = _by_type["payment_session.completed"]
payment_session_expired = _by_type["payment_session.expired"]
payment_session_cancelled = _by_type["payment_session.cancelled"]
payment_session_payment_failed = _by_type["payment_session.payment_failed"]
crypto_payment_created = _by_type["crypto.payment.created"]
crypto_payment_seen = _by_type["crypto.payment.seen"]
crypto_payment_accepted = _by_type["crypto.payment.accepted"]
crypto_payment_wrong_amount_waiting = _by_type["crypto.payment.wrong_amount_waiting"]
crypto_payment_paid = _by_type["crypto.payment.paid"]
crypto_payment_paid_over = _by_type["crypto.payment.paid_over"]
crypto_payment_wrong_amount = _by_type["crypto.payment.wrong_amount"]
crypto_payment_paid_late = _by_type["crypto.payment.paid_late"]
crypto_payment_expired = _by_type["crypto.payment.expired"]
crypto_payment_cancelled = _by_type["crypto.payment.cancelled"]
crypto_payment_under_review = _by_type["crypto.payment.under_review"]
crypto_payment_reversed = _by_type["crypto.payment.reversed"]
crypto_payment_received = _by_type["crypto.payment.received"]
mobile_money_collection_completed = _by_type["mobile_money.collection.completed"]
mobile_money_collection_failed = _by_type["mobile_money.collection.failed"]
