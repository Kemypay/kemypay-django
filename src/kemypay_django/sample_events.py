"""Sample test events for ``python manage.py kemypay_webhook_test``, built from the examples of the KemyPay
documentation. Always ``mode: test``, with a new event id on every call. Only for your local tests: real events come
from KemyPay."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

SESSION_TYPES = {
    "payment_session.completed": "completed",
    "payment_session.expired": "expired",
    "payment_session.cancelled": "cancelled",
    "payment_session.payment_failed": "open",
}
CRYPTO_STATUSES = (
    "created",
    "seen",
    "accepted",
    "wrong_amount_waiting",
    "paid",
    "paid_over",
    "wrong_amount",
    "paid_late",
    "expired",
    "cancelled",
    "under_review",
)
COLLECTION_TYPES = {
    "mobile_money.collection.completed": "completed",
    "mobile_money.collection.failed": "failed",
}


def types() -> List[str]:
    return [*SESSION_TYPES, *(f"crypto.payment.{s}" for s in CRYPTO_STATUSES), *COLLECTION_TYPES]


def make(
    event_type: str,
    reference: Optional[str] = None,
    metadata: Optional[Mapping[str, str]] = None,
    amount: Optional[str] = None,
    currency: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """A test event of this type, or None for a type without a sample."""
    if event_type in SESSION_TYPES:
        data = _session(SESSION_TYPES[event_type], reference, metadata, amount, currency)
    elif event_type.startswith("crypto.payment.") and event_type[15:] in CRYPTO_STATUSES:
        data = _crypto_payment(event_type[15:], reference)
    elif event_type in COLLECTION_TYPES:
        data = _collection(COLLECTION_TYPES[event_type], reference, metadata)
    else:
        return None
    return {
        "id": "evt_test_" + secrets.token_hex(12),
        "type": event_type,
        "created_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "data": data,
        "mode": "test",
    }


def _session(status: str, reference: Optional[str], metadata: Optional[Mapping[str, str]], amount: Optional[str], currency: Optional[str]) -> Dict[str, Any]:
    completed = status == "completed"
    return {
        "id": "6f1c0c3e-8f0a-4a57-9a0e-1f4c3b2a9d10",
        "object": "payment_session",
        "status": status,
        "amount": amount or "49.00",
        "currency": currency or "USD",
        "description": "Order #1042",
        "methods": ["crypto", "mobile_money"],
        "service_code": None,
        "reference": reference or "order-1042",
        "customer_email": None,
        "metadata": dict(metadata) if metadata else {"order_id": "1042"},
        "return_url": "https://acmeshop.example/orders/1042/thanks",
        "cancel_url": "https://acmeshop.example/cart",
        "client_secret": None,
        "url": None,
        "payment": {"method": "crypto", "mobile_money_payment": None, "crypto_status": "paid"} if completed else None,
        "mode": "test",
        "created_at": "2026-12-22T10:05:00+00:00",
        "expires_at": "2026-12-22T10:20:00+00:00",
        "completed_at": "2026-12-22T10:07:40+00:00" if completed else None,
        "cancelled_at": "2026-12-22T10:10:00+00:00" if status == "cancelled" else None,
        "expired_at": "2026-12-22T10:20:00+00:00" if status == "expired" else None,
    }


def _crypto_payment(status: str, reference: Optional[str]) -> Dict[str, Any]:
    received = status in ("paid", "paid_over", "paid_late")
    return {
        "object": "crypto_payment",
        "id": "019b3c2e-7a41-7d10-9c3e-5f2a8b6d1e40",
        "order_id": reference or "order-2026-12-20-0001",
        "service_code": None,
        "link_id": None,
        "status": status,
        "is_final": status in ("paid", "paid_over", "wrong_amount", "paid_late", "expired", "cancelled"),
        "currency": "USDT",
        "network": "TRON",
        "address": "TQx8sV3mKp2nR7wYc4bJ6dF9eH1gL5aZt",
        "amount": "25.000000",
        "network_fee": "1.000000",
        "amount_to_pay": "26.000000",
        "amount_received": "26.000000" if received else "0.000000",
        "fee": "1.000000" if received else "0.000000",
        "network_fee_charged": "1.000000" if received else "0.000000",
        "underpaid_tolerance_percent": "0.50",
        "expires_at": "2026-12-20T10:30:00+00:00",
        "created_at": "2026-12-20T10:00:00+00:00",
        "checkout_url": "https://pay.kemypay.com/pay/crypto/019b3c2e-7a41-7d10-9c3e-5f2a8b6d1e40",
    }


def _collection(status: str, reference: Optional[str], metadata: Optional[Mapping[str, str]]) -> Dict[str, Any]:
    completed = status == "completed"
    return {
        "code": "019a9c41-7e2d-4b8f-a1c3-5d6e7f8a9b0c",
        "reference": reference or "order-2026-10-29-0001",
        "service_code": "019a8f2e-4c1b-7d3a-9e55-2b6f0c1d8a47",
        "status": status,
        "currency": "XAF",
        "value": "1000.00",
        "amount": "1000.00",
        "fee": "33.00",
        "net_amount": "967.00",
        "metadata": dict(metadata) if metadata else {"user_id": "42"},
        "failure_code": None if completed else "payment_not_approved",
        "operator_transaction_id": "MP261029.1001.A12345" if completed else None,
    }
