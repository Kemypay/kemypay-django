from __future__ import annotations

from typing import Any

from django.apps import AppConfig


class KemyPayConfig(AppConfig):
    name = "kemypay_django"
    label = "kemypay"
    verbose_name = "KemyPay"

    def ready(self) -> None:
        from django.core.signals import setting_changed

        from . import checks  # noqa: F401  (registers the system checks)
        from .client import reset

        def on_setting_changed(*, setting: str, **kwargs: Any) -> None:
            if setting.startswith("KEMYPAY_"):
                reset()

        setting_changed.connect(on_setting_changed, weak=False, dispatch_uid="kemypay_django.reset_client")
