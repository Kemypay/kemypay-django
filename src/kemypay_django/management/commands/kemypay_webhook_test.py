"""``python manage.py kemypay_webhook_test``: sends a signed KemyPay test event to your webhook, so you can check your
receivers without paying.

By default the event goes through your project in the same process (no server needed). With ``--url`` it is POSTed
over HTTP to a running server, for example ``--url http://localhost:8000/kemypay/webhook/``.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional, Tuple

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.test import Client
from django.urls import NoReverseMatch, reverse

import kemypay

from ... import conf, sample_events

_AMOUNT = re.compile(r"^\d+(\.\d+)?$")


class Command(BaseCommand):
    help = "Send a signed KemyPay test event to your webhook (in process, or to --url), without paying."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("type", nargs="?", default="payment_session.completed", help="Event type, e.g. crypto.payment.paid")
        parser.add_argument("--reference", help="Your order reference to put in the sample (session / mobile money reference, crypto order_id)")
        parser.add_argument("--amount", help="Amount of the payment session in the sample, as a decimal string (payment_session.* only)")
        parser.add_argument("--currency", help="Currency of the payment session in the sample (payment_session.* only)")
        parser.add_argument("--url", help="POST over HTTP to this local URL instead, e.g. http://localhost:8000/kemypay/webhook/")
        parser.add_argument("--path", help="Webhook path inside the project (default: reverse('kemypay:webhook'))")
        parser.add_argument("--list", action="store_true", help="List the event types this command can send")

    def handle(self, *args: Any, **options: Any) -> None:
        if options["list"]:
            for listed in sample_events.types():
                self.stdout.write(listed)
            return

        event_type: str = options["type"]
        amount: Optional[str] = options["amount"]
        currency: Optional[str] = options["currency"]
        if amount is not None and not _AMOUNT.match(amount):
            raise CommandError("--amount must be a decimal string, for example 9.00 or 5000.")
        if (amount or currency) and not event_type.startswith("payment_session."):
            raise CommandError("--amount and --currency apply to payment_session.* events only.")
        event = sample_events.make(event_type, options["reference"], None, amount, currency.upper() if currency else None)
        if event is None:
            raise CommandError(f'No sample for "{event_type}". Run "python manage.py kemypay_webhook_test --list".')

        secrets = conf.webhook_secrets()
        if not secrets:
            raise CommandError("Set KEMYPAY_WEBHOOK_SECRET first (Developers → Webhooks of your KemyPay space).")
        payload = json.dumps(event, separators=(",", ":")).encode()
        signature = kemypay.webhook.generate_test_header(payload, secrets[0])

        if options["url"]:
            target, status, body = self._over_http(options["url"], payload, signature, event_type)
        else:
            target, status, body = self._in_process(options["path"], payload, signature, event_type)

        self.stdout.write(f"POST {target}  {event_type} ({event['id']}, mode test)")
        self.stdout.write(f"→ HTTP {status} {body}")
        if 200 <= status < 300:
            self.stdout.write(self.style.SUCCESS("Delivered: your receivers ran."))
            return
        if status == 401:
            raise CommandError("Refused: the signature did not match. Is the view using the same KEMYPAY_WEBHOOK_SECRET?")
        if status in (404, 405):
            raise CommandError("No webhook view at this address. Include kemypay_django.urls, or pass --path / --url.")
        raise CommandError("Your project did not answer 2xx: KemyPay would deliver this event again later. Check your logs.")

    def _in_process(self, path: Optional[str], payload: bytes, signature: str, event_type: str) -> Tuple[str, int, str]:
        if not path:
            try:
                path = reverse("kemypay:webhook")
            except NoReverseMatch:
                raise CommandError(
                    'No "kemypay:webhook" URL: add path("kemypay/", include("kemypay_django.urls")) to your urls.py, '
                    "or pass --path."
                ) from None
        client = Client(raise_request_exception=False, HTTP_HOST=_local_host())
        response = client.post(
            path,
            data=payload,
            content_type="application/json",
            HTTP_X_KEMYPAY_SIGNATURE=signature,
            HTTP_X_KEMYPAY_EVENT=event_type,
        )
        return path, response.status_code, response.content.decode(errors="replace")[:500]

    def _over_http(self, url: str, payload: bytes, signature: str, event_type: str) -> Tuple[str, int, str]:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise CommandError("--url must be an http(s) URL, for example http://localhost:8000/kemypay/webhook/")
        request = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json", kemypay.webhook.SIGNATURE_HEADER: signature, "X-KemyPay-Event": event_type},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as answer:
                return url, int(answer.status), answer.read().decode(errors="replace")[:500]
        except urllib.error.HTTPError as error:
            return url, int(error.code), error.read().decode(errors="replace")[:500]
        except (urllib.error.URLError, OSError) as error:
            raise CommandError(f"Could not reach {url}: {error}. Is the server running?") from None


def _local_host() -> str:
    """A host your ALLOWED_HOSTS accepts, for the in-process request."""
    for host in getattr(settings, "ALLOWED_HOSTS", []):
        if host and host != "*":
            return str(host).lstrip(".")
    return "localhost"
