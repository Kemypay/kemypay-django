"""The shop, end to end, with a fake KemyPay transport (no network, no real key): python manage.py test"""

import json
from typing import Any, Dict, List

from django.core.cache import cache
from django.test import Client, TestCase, override_settings

import kemypay
from kemypay.http import HttpRequest, HttpResponse

from .models import Order

SESSION: Dict[str, Any] = {"id": "6f1c0c3e-8f0a-4a57-9a0e-1f4c3b2a9d10", "status": "open", "amount": "9.00", "currency": "USD",
                           "client_secret": "6f1c0c3e_secret_demo", "url": "https://kemypay.com/pay/session/demo", "mode": "test"}


class FakeKemyPay:
    def __init__(self) -> None:
        self.requests: List[HttpRequest] = []
        self.status = "open"

    def send(self, request: HttpRequest) -> HttpResponse:
        self.requests.append(request)
        data = {**SESSION, "status": self.status}
        if request.method == "POST":
            body = json.loads(request.body or b"{}")
            data.update(amount=body["amount"], currency=body["currency"], reference=body["reference"])
        return HttpResponse(201 if request.method == "POST" else 200, json.dumps({"success": True, "data": data, "meta": {"request_id": "req_t"}}).encode())


FAKE = FakeKemyPay()
KEYS = dict(KEMYPAY_SECRET_KEY="sk_test_fake_shop", KEMYPAY_PUBLISHABLE_KEY="pk_test_fake_shop", KEMYPAY_WEBHOOK_SECRET="whsec_fake_shop",
            KEMYPAY_HTTP_CLIENT=FAKE)


@override_settings(**KEYS)
class ShopTest(TestCase):
    def setUp(self) -> None:
        cache.clear()
        FAKE.requests.clear()
        FAKE.status = "open"

    def webhook(self, event_type: str, order: Order, event_id: str = "evt_test_shop_1", amount: str = "9.00") -> int:
        data = {**SESSION, "status": event_type.split(".")[1], "reference": order.reference, "amount": amount, "currency": order.currency,
                "payment": {"method": "crypto", "crypto_status": "paid"}}
        payload = json.dumps({"id": event_id, "type": event_type, "created_at": "x", "data": data, "mode": "test"}).encode()
        response = Client().post("/kemypay/webhook/", data=payload, content_type="application/json",
                                 HTTP_X_KEMYPAY_SIGNATURE=kemypay.webhook.generate_test_header(payload, "whsec_fake_shop"))
        return response.status_code

    def test_page_loads_kemypay_js_with_the_publishable_key_only(self) -> None:
        html = Client().get("/").content.decode()
        self.assertIn('KemyPay("pk_test_fake_shop"', html)
        self.assertNotIn("sk_test", html)
        self.assertIn("9.00 USD", html)

    def test_checkout_then_webhook_marks_the_order_paid_once(self) -> None:
        response = Client().post("/checkout/", {"currency": "USD"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["client_secret"], "6f1c0c3e_secret_demo")
        sent = json.loads(FAKE.requests[0].body or b"")
        self.assertEqual((sent["amount"], sent["currency"]), ("9.00", "USD"))
        self.assertNotIn("methods", sent)

        order = Order.objects.get(reference=body["order"])
        self.assertEqual(self.webhook("payment_session.completed", order), 200)
        order.refresh_from_db()
        self.assertEqual((order.status, order.payment_method, order.crypto_status), ("paid", "crypto", "paid"))
        paid_at = order.paid_at
        self.assertEqual(self.webhook("payment_session.completed", order), 200)  # duplicate: ignored
        order.refresh_from_db()
        self.assertEqual(order.paid_at, paid_at)
        self.assertEqual(Client().get(f"/orders/{order.reference}/status/").json()["status"], "paid")

    def test_amount_mismatch_is_not_marked_paid(self) -> None:
        order = Order.objects.create(reference="order-x", product="Premium T-shirt", amount="9.00", currency="USD")
        self.webhook("payment_session.completed", order, amount="1.00")
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    def test_expired_session(self) -> None:
        order = Order.objects.create(reference="order-y", product="Premium T-shirt", amount="5000", currency="XAF")
        self.webhook("payment_session.expired", order)
        order.refresh_from_db()
        self.assertEqual(order.status, "expired")

    def test_safety_net_reads_the_session(self) -> None:
        order = Order.objects.create(reference="order-z", product="Premium T-shirt", amount="9.00", currency="USD", payment_session_id=SESSION["id"])
        FAKE.status = "completed"
        self.assertEqual(Client().get(f"/orders/{order.reference}/status/").json()["status"], "paid")

    def test_hosted_page_redirect(self) -> None:
        response = Client().post("/checkout/hosted/", {"currency": "XAF"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], SESSION["url"])

    def test_unknown_currency(self) -> None:
        self.assertEqual(Client().post("/checkout/", {"currency": "EUR"}).status_code, 400)
