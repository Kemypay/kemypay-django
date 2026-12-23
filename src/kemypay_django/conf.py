"""Settings of kemypay-django.

Every setting is read from your Django settings first, then from the environment variable of the same name, then the
default. The three you need:

    KEMYPAY_SECRET_KEY        sk_test_… / sk_live_…   server only
    KEMYPAY_PUBLISHABLE_KEY   pk_test_… / pk_live_…   web pages, through {% kemypay_js %}
    KEMYPAY_WEBHOOK_SECRET    whsec_…                 Developers → Webhooks

The others have good defaults (see the README).
"""

from __future__ import annotations

import os
from typing import Any, List, Optional

from django.conf import settings

DEFAULT_JS_URL = "https://unpkg.com/kemypay@0.1.1/dist/kemypay.min.js"
DEFAULT_TOLERANCE = 300
DEFAULT_DEDUPLICATE_TTL = 172800  # 2 days: KemyPay stops retrying a delivery after about 1 day

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off", ""}


def raw(name: str, default: Any = None) -> Any:
    """The Django setting, else the environment variable of the same name, else ``default``."""
    if hasattr(settings, name):
        return getattr(settings, name)
    if name in os.environ:
        return os.environ[name]
    return default


def string(name: str, default: str = "") -> str:
    value = raw(name, default)
    return value.strip() if isinstance(value, str) else default


def optional_string(name: str) -> Optional[str]:
    value = string(name)
    return value or None


def boolean(name: str, default: bool) -> bool:
    value = raw(name, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in _TRUE | _FALSE:
        return value.strip().lower() in _TRUE
    return default


def number(name: str, default: float) -> float:
    value = raw(name, default)
    if isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def integer(name: str, default: int) -> int:
    return int(number(name, default))


def secret_key() -> str:
    return string("KEMYPAY_SECRET_KEY")


def publishable_key() -> str:
    return string("KEMYPAY_PUBLISHABLE_KEY")


def webhook_secrets() -> List[str]:
    """The endpoint secret first, then ``KEMYPAY_WEBHOOK_ADDITIONAL_SECRETS`` (a list, or comma separated), without
    blanks or duplicates: the webhook_secret of a mobile money service, or the old secret during a rotation."""
    extra = raw("KEMYPAY_WEBHOOK_ADDITIONAL_SECRETS", [])
    if isinstance(extra, str):
        extra = extra.split(",")
    values = [raw("KEMYPAY_WEBHOOK_SECRET", "")] + (list(extra) if isinstance(extra, (list, tuple)) else [])
    out: List[str] = []
    for value in values:
        if isinstance(value, str) and value.strip() and value.strip() not in out:
            out.append(value.strip())
    return out


def webhook_tolerance() -> int:
    return integer("KEMYPAY_WEBHOOK_TOLERANCE", DEFAULT_TOLERANCE)


def webhook_deduplicate() -> bool:
    return boolean("KEMYPAY_WEBHOOK_DEDUPLICATE", True)


def webhook_cache_alias() -> str:
    return string("KEMYPAY_WEBHOOK_CACHE", "default") or "default"


def webhook_deduplicate_ttl() -> int:
    return max(60, integer("KEMYPAY_WEBHOOK_DEDUPLICATE_TTL", DEFAULT_DEDUPLICATE_TTL))


def js_url() -> str:
    return string("KEMYPAY_JS_URL", DEFAULT_JS_URL) or DEFAULT_JS_URL


def js_integrity() -> Optional[str]:
    return optional_string("KEMYPAY_JS_INTEGRITY")
