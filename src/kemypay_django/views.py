"""The webhook view: verifies every delivery on the raw body, filters duplicates, then sends the Django signals."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from django.core.cache import caches
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

import kemypay
from kemypay import Event, SignatureVerificationError, UnexpectedValueError

from . import conf, signals

logger = logging.getLogger("kemypay_django")

CACHE_PREFIX = "kemypay:webhook:"


def verify(payload: bytes, signature_header: str | None) -> Event:
    """Verifies a delivery against every configured secret (the endpoint secret first, then the additional ones), with
    the check of the kemypay library: HMAC-SHA256, constant-time comparison, 5 minute window, raw body.

    :raises ImproperlyConfigured: no webhook secret configured
    :raises SignatureVerificationError: missing or malformed header, wrong signature, too old or too new
    :raises UnexpectedValueError: correctly signed, but not a KemyPay event
    """
    secrets = conf.webhook_secrets()
    if not secrets:
        raise ImproperlyConfigured(
            "KemyPay: set KEMYPAY_WEBHOOK_SECRET (the signing secret of your endpoint, in Developers → Webhooks). "
            "Webhooks are refused until then."
        )
    tolerance = conf.webhook_tolerance()
    failure: SignatureVerificationError | None = None
    for secret in secrets:
        try:
            kemypay.webhook.verify_signature(payload, signature_header, secret, tolerance=tolerance)
        except SignatureVerificationError as error:
            failure = error
            continue
        return kemypay.construct_event(payload, signature_header, secret, tolerance=tolerance)
    assert failure is not None
    raise failure


@method_decorator(csrf_exempt, name="dispatch")
class WebhookView(View):
    """``POST`` only, outside CSRF (KemyPay signs the body instead).

    - 401: missing or malformed ``X-KemyPay-Signature``, wrong signature, delivery older than the tolerance.
    - 400: signed correctly, but the body is not a KemyPay event.
    - 200 ``{"received": true}`` once every receiver ran; ``"duplicate": true`` for an event already handled.
    - 500 when a receiver raises or no secret is configured: KemyPay delivers the event again later.
    """

    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        try:
            # The RAW body, exactly as received: a re-encoded JSON would never match the signature.
            event = verify(request.body, request.headers.get(kemypay.webhook.SIGNATURE_HEADER))
        except SignatureVerificationError as error:
            logger.warning("KemyPay webhook refused: %s", error)
            return JsonResponse({"error": "Invalid signature"}, status=401)
        except UnexpectedValueError as error:
            logger.warning("KemyPay webhook refused: %s", error)
            return JsonResponse({"error": "Invalid payload"}, status=400)

        cache = caches[conf.webhook_cache_alias()] if conf.webhook_deduplicate() else None
        key = CACHE_PREFIX + hashlib.sha256(event.id.encode()).hexdigest()
        # add() is atomic: two deliveries of the same event at the same moment are never both dispatched.
        if cache is not None and not cache.add(key, True, conf.webhook_deduplicate_ttl()):
            return JsonResponse({"received": True, "duplicate": True})

        try:
            signals.webhook_received.send(sender=WebhookView, event=event, request=request)
            signals.signal_for(event.type).send(sender=WebhookView, event=event, request=request)
        except Exception:
            # Not handled: forget it, so that the next delivery of this event runs the receivers again.
            if cache is not None:
                cache.delete(key)
            logger.exception("KemyPay webhook %s (%s): a receiver failed, KemyPay will deliver it again", event.type, event.id)
            raise

        return JsonResponse({"received": True})


webhook_view = WebhookView.as_view()
