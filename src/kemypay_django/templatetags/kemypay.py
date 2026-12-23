"""``{% kemypay_js %}``: the kemypay.js script tag, then a client created with your publishable key.

.. code-block:: django

    {% load kemypay %}
    {% kemypay_js %}                                   {# window.kemypay = KemyPay("pk_…") #}
    {% kemypay_js locale="fr" nonce=request.csp_nonce %}
    {% kemypay_js global_name="kemypayClient" %}
    {% kemypay_js init=False %}                        {# only the script tag: call KemyPay("pk_…") yourself #}

A secret key (``sk_…``) in ``KEMYPAY_PUBLISHABLE_KEY`` raises ``ImproperlyConfigured`` instead of rendering: it can
never reach a page.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

from django import template
from django.core.exceptions import ImproperlyConfigured
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe

import kemypay

from .. import conf

register = template.Library()

_GLOBAL = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
_JS_ESCAPES = {ord("<"): "\\u003C", ord(">"): "\\u003E", ord("&"): "\\u0026", ord("'"): "\\u0027"}


def _js(value: Any) -> str:
    """JSON safe inside a <script> element."""
    return json.dumps(value).translate(_JS_ESCAPES)


@register.simple_tag
def kemypay_js(
    locale: Optional[str] = None,
    nonce: Optional[str] = None,
    global_name: str = "kemypay",
    init: bool = True,
) -> SafeString:
    url = conf.js_url()
    if not url.startswith("https://"):
        raise ImproperlyConfigured("{% kemypay_js %}: KEMYPAY_JS_URL must be an https:// URL.")
    integrity = conf.js_integrity()
    nonce_attr = format_html(' nonce="{}"', nonce) if nonce else ""
    sri = format_html(' integrity="{}" crossorigin="anonymous"', integrity) if integrity else ""
    html = format_html('<script src="{}"{}{}></script>', url, sri, nonce_attr)
    if not init:
        return html

    if not _GLOBAL.match(global_name or ""):
        raise ImproperlyConfigured('{% kemypay_js %}: "global_name" must be a valid JavaScript variable name.')
    try:
        # Checked here: refuses a missing key or a secret key (sk_…) before anything is sent to the browser.
        key = kemypay.check_publishable_key(conf.publishable_key())
    except kemypay.InvalidArgumentError as error:
        raise ImproperlyConfigured(f"KemyPay: KEMYPAY_PUBLISHABLE_KEY: {error.message}") from None

    options: Dict[str, str] = {}
    if locale:
        options["locale"] = str(locale)
    api_base = conf.string("KEMYPAY_API_BASE").rstrip("/")
    if api_base and api_base != kemypay.DEFAULT_API_BASE:
        options["apiBase"] = api_base
    arguments = _js(key) + (", " + _js(options) if options else "")
    script = f"<script{nonce_attr}>window.{global_name} = KemyPay({arguments});</script>"
    return mark_safe(str(html) + script)
