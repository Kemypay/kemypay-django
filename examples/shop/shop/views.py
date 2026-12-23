"""A one-product shop. The server sets the price and creates the payment session with the SECRET key; the page only
gets the session's client_secret and the PUBLISHABLE key (through {% kemypay_js %})."""

import logging
import secrets

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

import kemypay
from kemypay_django import get_client

from .models import Order

log = logging.getLogger("shop")

# What we sell. The PRICE IS SET HERE, ON THE SERVER: the browser picks a currency, never an amount.
# Amounts are strings, in the unit of the currency. Both currencies offer crypto (worldwide) and mobile money.
PRODUCT = "Premium T-shirt"
PRICES = {"USD": "9.00", "XAF": "5000"}


@require_GET
def show(request: HttpRequest) -> HttpResponse:
    return render(request, "shop/checkout.html", {"product": PRODUCT, "prices": PRICES})


@require_POST
def create(request: HttpRequest) -> JsonResponse:
    """Creates the order and its payment session, for the payment screen built with kemypay.js."""
    order = _new_order(request)
    if order is None:
        return JsonResponse({"error": "Unknown currency."}, status=400)
    try:
        session = _create_session(request, order)
    except kemypay.APIError as error:
        return _api_error(error)
    # Only the client_secret goes to the browser. Never the secret key.
    return JsonResponse({
        "order": order.reference,
        "client_secret": session.client_secret,
        "thanks_url": reverse("order-thanks", args=[order.reference]),
    })


@require_POST
def hosted(request: HttpRequest) -> HttpResponse:
    """Same order, paid on the KemyPay hosted page instead (nothing to build, 38 languages)."""
    order = _new_order(request)
    if order is None:
        return redirect("shop")
    try:
        session = _create_session(request, order)
    except kemypay.APIError as error:
        return render(request, "shop/checkout.html", {"product": PRODUCT, "prices": PRICES, "error": error.message}, status=502)
    return redirect(session.url or reverse("shop"))


@require_GET
def thanks(request: HttpRequest, reference: str) -> HttpResponse:
    order = _refresh(get_object_or_404(Order, reference=reference))
    return render(request, "shop/thanks.html", {"order": order})


@require_GET
def status(request: HttpRequest, reference: str) -> JsonResponse:
    """Polled by the thank-you page. The answer comes from our database (webhook) and the API, never from the browser."""
    order = _refresh(get_object_or_404(Order, reference=reference))
    return JsonResponse({"order": order.reference, "status": order.status, "method": order.payment_method})


def _new_order(request: HttpRequest) -> "Order | None":
    currency = request.POST.get("currency", "USD")
    if currency not in PRICES:
        return None
    return Order.objects.create(
        reference=f"order-{timezone.now():%Y%m%d%H%M%S}-{secrets.token_hex(3)}",
        product=PRODUCT,
        amount=PRICES[currency],
        currency=currency,
    )


def _create_session(request: HttpRequest, order: Order) -> kemypay.PaymentSession:
    session = get_client().payment_sessions.create(
        amount=PRICES[order.currency],  # a string, from the server
        currency=order.currency,
        reference=order.reference,  # idempotent: a retry with the same body returns the same session
        description=order.product,
        return_url=request.build_absolute_uri(reverse("order-thanks", args=[order.reference])),
        cancel_url=request.build_absolute_uri(reverse("shop")),
        metadata={"order_id": str(order.pk)},
        # No `methods`: the customer can pay by crypto AND mobile money. methods=["crypto"] would offer crypto only.
    )
    order.payment_session_id = session.id
    order.save(update_fields=["payment_session_id"])
    return session


def _refresh(order: Order) -> Order:
    """Safety net next to the webhook: while the order is pending, read the session with the secret key. If the
    webhook is late (or your endpoint was down), the order is still confirmed, by the API and never by the browser."""
    if order.status != "pending" or not order.payment_session_id:
        return order
    try:
        session = get_client().payment_sessions.retrieve(order.payment_session_id)
    except kemypay.APIError as error:
        log.warning("KemyPay: could not read the session (%s, request %s)", error.code, error.request_id)
        return order
    if session.is_completed:
        order.status = "paid"
        order.paid_at = timezone.now()
        order.payment_method = session.payment.method if session.payment else None
        order.crypto_status = session.payment.crypto_status if session.payment else None
        order.save()
    elif session.status in ("expired", "cancelled"):
        order.status = session.status
        order.save(update_fields=["status"])
    return order


def _api_error(error: kemypay.APIError) -> JsonResponse:
    # Every error has a stable code and a request id (quote it to support). Never a key.
    log.error("KemyPay error %s (HTTP %s, request %s)", error.code, error.http_status, error.request_id)
    status = 502 if error.http_status == 0 or error.http_status >= 500 else 400
    return JsonResponse({"error": error.message, "code": error.code}, status=status)
