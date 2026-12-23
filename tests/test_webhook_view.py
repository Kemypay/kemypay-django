from __future__ import annotations

import json
import logging
from typing import Any, Dict, Iterator, List

import pytest
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.dispatch import Signal
from django.test import Client, override_settings
from django.urls import reverse

import kemypay
from kemypay_django import sample_events, signals

SECRET = "whsec_fake_0123456789"
URL = "/kemypay/webhook/"


@pytest.fixture(autouse=True)
def clear_cache() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


class Recorder:
    def __init__(self, signal: Signal) -> None:
        self.signal = signal
        self.calls: List[Dict[str, Any]] = []
        signal.connect(self, weak=False)

    def __call__(self, sender: Any, **kwargs: Any) -> None:
        self.calls.append({"sender": sender, **kwargs})

    def close(self) -> None:
        self.signal.disconnect(self)


@pytest.fixture
def record() -> Iterator[Any]:
    recorders: List[Recorder] = []

    def make(signal: Signal) -> Recorder:
        recorders.append(Recorder(signal))
        return recorders[-1]

    yield make
    for recorder in recorders:
        recorder.close()


def post(event: Dict[str, Any], secret: str = SECRET, signature: str | None = None, client: Client | None = None) -> Any:
    payload = json.dumps(event).encode()
    header = signature if signature is not None else kemypay.webhook.generate_test_header(payload, secret)
    return (client or Client()).post(URL, data=payload, content_type="application/json", HTTP_X_KEMYPAY_SIGNATURE=header)


def event(event_type: str = "payment_session.completed", **kwargs: Any) -> Dict[str, Any]:
    made = sample_events.make(event_type, **kwargs)
    assert made is not None
    return made


def test_url_name() -> None:
    assert reverse("kemypay:webhook") == URL


def test_verified_event_sends_both_signals(record: Any) -> None:
    every = record(signals.webhook_received)
    completed = record(signals.payment_session_completed)
    other = record(signals.payment_session_expired)
    response = post(event(reference="order-7"))
    assert response.status_code == 200 and response.json() == {"received": True}
    assert len(every.calls) == 1 and len(completed.calls) == 1 and other.calls == []
    received = completed.calls[0]["event"]
    assert isinstance(received, kemypay.Event) and received.type == "payment_session.completed"
    session = received.payment_session()
    assert session is not None and session.reference == "order-7"
    assert completed.calls[0]["request"].method == "POST"


@pytest.mark.parametrize("event_type", sample_events.types())
def test_every_documented_type_has_its_signal(record: Any, event_type: str) -> None:
    attribute = event_type.replace(".", "_")
    assert getattr(signals, attribute) is signals.signal_for(event_type)
    recorder = record(signals.signal_for(event_type))
    assert post(event(event_type)).status_code == 200
    assert len(recorder.calls) == 1


def test_unknown_type_gets_a_signal_on_demand(record: Any) -> None:
    recorder = record(signals.signal_for("crypto.payment.future_status"))
    body = {**event("crypto.payment.paid"), "type": "crypto.payment.future_status"}
    assert post(body).status_code == 200 and len(recorder.calls) == 1


def test_duplicate_delivery_is_dispatched_once(record: Any) -> None:
    every = record(signals.webhook_received)
    body = event()
    assert post(body).json() == {"received": True}
    second = post(body)
    assert second.status_code == 200 and second.json() == {"received": True, "duplicate": True}
    assert len(every.calls) == 1


@override_settings(KEMYPAY_WEBHOOK_DEDUPLICATE=False)
def test_deduplication_can_be_turned_off(record: Any) -> None:
    every = record(signals.webhook_received)
    body = event()
    post(body)
    post(body)
    assert len(every.calls) == 2


def test_failing_receiver_answers_500_and_the_retry_runs_again(record: Any) -> None:
    attempts: List[int] = []

    def flaky(sender: Any, **kwargs: Any) -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("database down")

    signals.payment_session_completed.connect(flaky, weak=False)
    try:
        body = event()
        client = Client(raise_request_exception=False)
        assert post(body, client=client).status_code == 500
        assert post(body, client=client).status_code == 200
        assert len(attempts) == 2
    finally:
        signals.payment_session_completed.disconnect(flaky)


def test_wrong_secret_is_401(record: Any, caplog: pytest.LogCaptureFixture) -> None:
    every = record(signals.webhook_received)
    with caplog.at_level(logging.WARNING, logger="kemypay_django"):
        response = post(event(), secret="whsec_fake_other")
    assert response.status_code == 401 and response.json() == {"error": "Invalid signature"}
    assert every.calls == [] and "whsec_fake" not in caplog.text


@pytest.mark.parametrize("signature", ["", "t=1,v1=" + "0" * 64, "nonsense"])
def test_missing_old_or_malformed_signature_is_401(signature: str) -> None:
    assert post(event(), signature=signature).status_code == 401


def test_signed_but_not_an_event_is_400() -> None:
    payload = b'{"hello": "world"}'
    response = Client().post(
        URL, data=payload, content_type="application/json",
        HTTP_X_KEMYPAY_SIGNATURE=kemypay.webhook.generate_test_header(payload, SECRET),
    )
    assert response.status_code == 400


def test_body_changed_on_the_way_is_refused() -> None:
    body = event()
    payload = json.dumps(body).encode()
    header = kemypay.webhook.generate_test_header(payload, SECRET)
    changed = json.dumps(body, indent=2).encode()  # same JSON, other bytes: a re-encoded body never matches
    response = Client().post(URL, data=changed, content_type="application/json", HTTP_X_KEMYPAY_SIGNATURE=header)
    assert response.status_code == 401


def test_get_is_not_allowed() -> None:
    assert Client().get(URL).status_code == 405


def test_csrf_is_not_required() -> None:
    client = Client(enforce_csrf_checks=True)
    assert post(event(), client=client).status_code == 200


@override_settings(KEMYPAY_WEBHOOK_SECRET="whsec_fake_new", KEMYPAY_WEBHOOK_ADDITIONAL_SECRETS="whsec_fake_old, whsec_fake_service")
def test_additional_secrets() -> None:
    assert post(event(), secret="whsec_fake_old").status_code == 200
    assert post(event(), secret="whsec_fake_service").status_code == 200
    assert post(event(), secret=SECRET).status_code == 401


@override_settings(KEMYPAY_WEBHOOK_SECRET="")
def test_no_secret_is_a_configuration_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KEMYPAY_WEBHOOK_SECRET", raising=False)
    with pytest.raises(ImproperlyConfigured, match="KEMYPAY_WEBHOOK_SECRET"):
        post(event())
    assert post(event(), client=Client(raise_request_exception=False)).status_code == 500


@override_settings(KEMYPAY_WEBHOOK_TOLERANCE=10)
def test_tolerance_setting() -> None:
    payload = json.dumps(event()).encode()
    import time

    old = kemypay.webhook.generate_test_header(payload, SECRET, int(time.time()) - 60)
    response = Client().post(URL, data=payload, content_type="application/json", HTTP_X_KEMYPAY_SIGNATURE=old)
    assert response.status_code == 401
