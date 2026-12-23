from typing import Any, Dict

from django.http import HttpRequest

from kemypay_django import conf


def kemypay_mode(request: HttpRequest) -> Dict[str, Any]:
    """Shows a "Test mode" badge while the shop uses test keys."""
    return {"kemypay_test_mode": conf.publishable_key().startswith("pk_test_")}
