"""System checks (``python manage.py check``): a secret key where a publishable key goes, and the other way round,
are errors; missing keys are warnings."""

from __future__ import annotations

from typing import Any, List, Optional, Sequence

from django.apps import AppConfig
from django.core.checks import CheckMessage, Error, Tags, Warning, register

from . import conf


@register(Tags.security)
def check_keys(app_configs: Optional[Sequence[AppConfig]] = None, **kwargs: Any) -> List[CheckMessage]:
    messages: List[CheckMessage] = []
    secret = conf.secret_key()
    publishable = conf.publishable_key()
    if publishable.startswith("sk_"):
        messages.append(
            Error(
                "KEMYPAY_PUBLISHABLE_KEY holds a secret key (sk_…). It would be sent to every visitor's browser.",
                hint="Use your publishable key (pk_test_… / pk_live_…) and revoke this secret key if a page ever showed it.",
                id="kemypay.E001",
            )
        )
    elif publishable and not publishable.startswith(("pk_test_", "pk_live_")):
        messages.append(Error("KEMYPAY_PUBLISHABLE_KEY must start with pk_test_ or pk_live_.", id="kemypay.E002"))
    if secret.startswith("pk_"):
        messages.append(
            Error(
                "KEMYPAY_SECRET_KEY holds a publishable key (pk_…).",
                hint="Use your secret key (sk_test_… / sk_live_…) on the server.",
                id="kemypay.E003",
            )
        )
    elif not secret:
        messages.append(Warning("KEMYPAY_SECRET_KEY is not set: API calls will fail.", id="kemypay.W001"))
    if secret and publishable and secret[3:7] != publishable[3:7]:
        messages.append(
            Warning(
                "KEMYPAY_SECRET_KEY and KEMYPAY_PUBLISHABLE_KEY are not in the same mode (test / live).",
                id="kemypay.W002",
            )
        )
    if not conf.webhook_secrets():
        messages.append(
            Warning(
                "KEMYPAY_WEBHOOK_SECRET is not set: the webhook view refuses every delivery.",
                hint="Copy the signing secret of your endpoint (Developers → Webhooks).",
                id="kemypay.W003",
            )
        )
    return messages
