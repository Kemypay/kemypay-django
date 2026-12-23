"""KemyPay for Django: get paid in crypto by customers anywhere in the world, and by mobile money where that is how
they pay.

- :func:`get_client`: the :class:`kemypay.KemyPayClient` of your project, from ``KEMYPAY_SECRET_KEY``.
- ``kemypay_django.urls``: the webhook view (signature checked on the raw body, duplicates filtered).
- :mod:`kemypay_django.signals`: one Django signal per event type.
- ``{% load kemypay %}{% kemypay_js %}``: kemypay.js with your publishable key (a secret key is refused).
- ``python manage.py kemypay_webhook_test``: a signed test event to your webhook.

Docs: https://docs.kemypay.com
"""

from __future__ import annotations

from .client import get_client, is_live

__version__ = "0.1.0"
VERSION = __version__

__all__ = ["get_client", "is_live", "VERSION", "__version__"]
