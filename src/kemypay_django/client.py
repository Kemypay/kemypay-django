"""The shared KemyPay client, built once from your settings."""

from __future__ import annotations

import threading
from typing import Any, Optional

from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

import kemypay
from kemypay import KemyPayClient

from . import conf

_lock = threading.Lock()
_client: Optional[KemyPayClient] = None


def get_client() -> KemyPayClient:
    """The :class:`kemypay.KemyPayClient` of your project, created once from ``KEMYPAY_SECRET_KEY`` and the optional
    ``KEMYPAY_API_BASE``, ``KEMYPAY_TIMEOUT``, ``KEMYPAY_CONNECT_TIMEOUT``, ``KEMYPAY_MAX_RETRIES``,
    ``KEMYPAY_MAX_RETRY_DELAY`` and ``KEMYPAY_HTTP_CLIENT`` settings. Safe to share between threads."""
    global _client
    client = _client
    if client is not None:
        return client
    with _lock:
        if _client is None:
            _client = _build()
        return _client


def is_live() -> bool:
    """True when ``KEMYPAY_SECRET_KEY`` is a live key (``sk_live_…``)."""
    return get_client().is_live


def reset() -> None:
    """Forgets the client: the next :func:`get_client` reads the settings again (done for you when a test overrides a
    ``KEMYPAY_*`` setting)."""
    global _client
    with _lock:
        _client = None


def _build() -> KemyPayClient:
    secret_key = conf.secret_key()
    if not secret_key:
        raise ImproperlyConfigured(
            "KemyPay: set KEMYPAY_SECRET_KEY (your sk_test_… or sk_live_… key, in Developers → API keys) in your "
            "settings or environment."
        )
    try:
        return KemyPayClient(
            secret_key,
            api_base=conf.string("KEMYPAY_API_BASE", kemypay.DEFAULT_API_BASE) or kemypay.DEFAULT_API_BASE,
            timeout=conf.number("KEMYPAY_TIMEOUT", 30.0),
            connect_timeout=conf.number("KEMYPAY_CONNECT_TIMEOUT", 10.0),
            max_retries=conf.integer("KEMYPAY_MAX_RETRIES", 2),
            max_retry_delay=conf.number("KEMYPAY_MAX_RETRY_DELAY", 8.0),
            http_client=_http_client(),
        )
    except kemypay.InvalidArgumentError as error:
        raise ImproperlyConfigured(f"KemyPay: {error.message}") from None


def _http_client() -> Any:
    """``KEMYPAY_HTTP_CLIENT``: an object with ``send(request)``, or the dotted path of a callable returning one
    (for example ``"kemypay.HttpxClient"``). Default: the urllib transport of kemypay."""
    value = conf.raw("KEMYPAY_HTTP_CLIENT")
    if value is None or value == "":
        return None
    if isinstance(value, str):
        value = import_string(value)()
    elif callable(value) and not hasattr(value, "send"):
        value = value()
    return value
