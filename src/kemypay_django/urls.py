"""URLs of kemypay-django. In your project's ``urls.py``:

    path("kemypay/", include("kemypay_django.urls")),   # POST https://your-site.example/kemypay/webhook/

The webhook URL is then ``reverse("kemypay:webhook")``.
"""

from __future__ import annotations

from django.urls import path

from .views import webhook_view

app_name = "kemypay"

urlpatterns = [
    path("webhook/", webhook_view, name="webhook"),
]
