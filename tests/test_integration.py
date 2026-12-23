"""Settings, client, template tag, system checks and the test command."""

from __future__ import annotations

import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Iterator, List, Tuple

import pytest
from django.core.checks import run_checks
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.template import Context, Template
from django.test import override_settings

import kemypay
import kemypay_django
from kemypay.http import HttpRequest, HttpResponse
from kemypay_django import signals


class FakeHttp:
    def __init__(self) -> None:
        self.requests: List[HttpRequest] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        self.requests.append(request)
        body = {"success": True, "data": {"id": "s1", "status": "open", "amount": "9.00", "currency": "USD"}, "meta": {"request_id": "r"}}
        return HttpResponse(201, json.dumps(body).encode())


FAKE = FakeHttp()


def fake_factory() -> FakeHttp:
    return FAKE


# ── Client ──


def test_client_from_settings() -> None:
    client = kemypay_django.get_client()
    assert client.mode == "test" and client is kemypay_django.get_client()
    assert not kemypay_django.is_live()


@override_settings(KEMYPAY_HTTP_CLIENT="tests.test_integration.fake_factory", KEMYPAY_API_BASE="http://localhost:4343/v1")
def test_client_settings_are_applied() -> None:
    client = kemypay_django.get_client()
    assert client.api_base == "http://localhost:4343/v1"
    client.payment_sessions.create(amount="9.00", currency="USD")
    assert FAKE.requests[-1].url == "http://localhost:4343/v1/payment-sessions"


@override_settings(KEMYPAY_HTTP_CLIENT=FAKE)
def test_http_client_instance() -> None:
    kemypay_django.get_client().payment_sessions.create(amount="9.00", currency="USD")
    assert FAKE.requests[-1].url.startswith("https://api.kemypay.com/v1/")


@override_settings(KEMYPAY_SECRET_KEY="pk_test_fake_abc")
def test_publishable_key_as_secret_key_is_refused() -> None:
    with pytest.raises(ImproperlyConfigured, match="publishable key"):
        kemypay_django.get_client()


def test_secret_key_from_the_environment(monkeypatch: pytest.MonkeyPatch, settings: Any) -> None:
    del settings.KEMYPAY_SECRET_KEY
    monkeypatch.setenv("KEMYPAY_SECRET_KEY", "sk_live_fake_env")
    assert kemypay_django.get_client().mode == "live"
    monkeypatch.delenv("KEMYPAY_SECRET_KEY")
    kemypay_django.client.reset()
    with pytest.raises(ImproperlyConfigured, match="KEMYPAY_SECRET_KEY"):
        kemypay_django.get_client()


# ── Template tag ──


def render(source: str, **context: Any) -> str:
    return Template("{% load kemypay %}" + source).render(Context(context))


def test_template_tag() -> None:
    html = render("{% kemypay_js %}")
    assert html == (
        '<script src="https://unpkg.com/kemypay@0.1.1/dist/kemypay.min.js"></script>'
        '<script>window.kemypay = KemyPay("pk_test_fake_0123456789");</script>'
    )
    assert "sk_test" not in html


def test_template_tag_options() -> None:
    html = render('{% kemypay_js locale=lang nonce="n0nce" global_name="kp" %}', lang="fr")
    assert '<script src="https://unpkg.com/kemypay@0.1.1/dist/kemypay.min.js" nonce="n0nce"></script>' in html
    assert '<script nonce="n0nce">window.kp = KemyPay("pk_test_fake_0123456789", {"locale": "fr"});</script>' in html
    assert render("{% kemypay_js init=False %}").count("<script") == 1


def test_template_tag_escapes_values() -> None:
    html = render("{% kemypay_js locale=lang %}", lang="</script><script>alert(1)</script>")
    assert "</script><script>alert" not in html and "\\u003C/script\\u003E" in html


@override_settings(KEMYPAY_API_BASE="http://localhost:4343/v1", KEMYPAY_JS_INTEGRITY="sha384-abc")
def test_template_tag_local_api_and_sri() -> None:
    html = render("{% kemypay_js %}")
    assert 'integrity="sha384-abc" crossorigin="anonymous"' in html
    assert '{"apiBase": "http://localhost:4343/v1"}' in html


@pytest.mark.parametrize("key", ["sk_test_fake_abc", "sk_live_fake_abc", "", "whatever"])
def test_template_tag_refuses_anything_but_a_publishable_key(key: str) -> None:
    with override_settings(KEMYPAY_PUBLISHABLE_KEY=key):
        with pytest.raises(ImproperlyConfigured) as caught:
            render("{% kemypay_js %}")
    assert "fake_abc" not in str(caught.value)


@override_settings(KEMYPAY_JS_URL="http://cdn.example/kemypay.js")
def test_template_tag_needs_https() -> None:
    with pytest.raises(ImproperlyConfigured):
        render("{% kemypay_js %}")


def test_bad_global_name() -> None:
    with pytest.raises(ImproperlyConfigured):
        render('{% kemypay_js global_name="x;alert(1)" %}')


# ── System checks ──


def ids() -> List[str]:
    return [m.id for m in run_checks() if m.id and m.id.startswith("kemypay.")]


def test_checks_pass() -> None:
    assert ids() == []


@override_settings(KEMYPAY_PUBLISHABLE_KEY="sk_test_fake_abc")
def test_check_secret_key_in_page() -> None:
    assert "kemypay.E001" in ids()


@override_settings(KEMYPAY_SECRET_KEY="pk_test_fake_abc")
def test_check_publishable_key_on_server() -> None:
    assert "kemypay.E003" in ids()


@override_settings(KEMYPAY_SECRET_KEY="sk_live_fake_abc", KEMYPAY_WEBHOOK_SECRET="")
def test_check_mode_mismatch_and_missing_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KEMYPAY_WEBHOOK_SECRET", raising=False)
    assert {"kemypay.W002", "kemypay.W003"} <= set(ids())


# ── Test command ──


def command(*args: str) -> str:
    out = io.StringIO()
    call_command("kemypay_webhook_test", *args, stdout=out)
    return out.getvalue()


def test_command_list() -> None:
    listed = command("--list").split()
    assert listed[0] == "payment_session.completed" and "crypto.payment.paid" in listed
    assert "mobile_money.collection.completed" in listed


def test_command_delivers_in_process() -> None:
    received: List[kemypay.Event] = []

    def receiver(sender: Any, event: kemypay.Event, **kwargs: Any) -> None:
        received.append(event)

    signals.payment_session_completed.connect(receiver, weak=False)
    try:
        output = command("--reference", "order-9", "--amount", "9.00", "--currency", "usd")
    finally:
        signals.payment_session_completed.disconnect(receiver)
    assert "→ HTTP 200" in output and "Delivered" in output
    session = received[0].payment_session()
    assert session is not None and session.reference == "order-9" and session.amount == "9.00" and session.currency == "USD"
    assert received[0].mode == "test"


def test_command_crypto_event() -> None:
    received: List[kemypay.Event] = []
    handler = lambda sender, event, **kwargs: received.append(event)  # noqa: E731
    signals.crypto_payment_paid.connect(handler, weak=False)
    try:
        command("crypto.payment.paid", "--reference", "order-crypto-1")
    finally:
        signals.crypto_payment_paid.disconnect(handler)
    payment = received[0].crypto_payment()
    assert payment is not None and payment.order_id == "order-crypto-1" and payment.is_paid


@pytest.mark.parametrize(
    "args, message",
    [
        (["nope.type"], "No sample"),
        (["--amount", "9,00"], "decimal string"),
        (["crypto.payment.paid", "--amount", "9"], "payment_session"),
        (["--path", "/nowhere/"], "No webhook view"),
    ],
)
def test_command_errors(args: List[str], message: str) -> None:
    with pytest.raises(CommandError, match=message):
        command(*args)


def test_command_reports_a_signature_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    # The command signs with another secret than the one the view knows.
    original = kemypay.webhook.generate_test_header
    monkeypatch.setattr(kemypay.webhook, "generate_test_header", lambda payload, secret: original(payload, "whsec_fake_wrong"))
    with pytest.raises(CommandError, match="signature did not match"):
        command()


@pytest.fixture
def local_server() -> Iterator[Tuple[str, List[Tuple[dict, bytes]]]]:  # type: ignore[type-arg]
    seen: List[Tuple[dict, bytes]] = []  # type: ignore[type-arg]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def do_POST(self) -> None:
            seen.append((dict(self.headers.items()), self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"received": true}')

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/kemypay/webhook/", seen
    server.shutdown()
    server.server_close()


def test_command_over_http(local_server: Tuple[str, List[Tuple[dict, bytes]]]) -> None:  # type: ignore[type-arg]
    url, seen = local_server
    output = command("mobile_money.collection.completed", "--url", url)
    assert "→ HTTP 200" in output
    headers, body = seen[0]
    signature = {k.lower(): v for k, v in headers.items()}["x-kemypay-signature"]
    event = kemypay.construct_event(body, signature, "whsec_fake_0123456789")
    assert event.type == "mobile_money.collection.completed"


def test_command_over_http_unreachable() -> None:
    with pytest.raises(CommandError, match="Could not reach"):
        command("--url", "http://127.0.0.1:1/kemypay/webhook/")
