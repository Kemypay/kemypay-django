"""Settings of Acme Shop, the KemyPay example for Django. Test mode only: never put live keys here."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    """Reads KEY=VALUE lines of the example's .env file (real environment variables win)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, value = (part.strip() for part in line.split("=", 1))
            os.environ.setdefault(name, value.split(" #", 1)[0].strip().strip("\"'"))


load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-acme-shop-example-only")
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", ".trycloudflare.com"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "kemypay_django",  # the webhook view, the signals, {% kemypay_js %} and manage.py kemypay_webhook_test
    "shop",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]

ROOT_URLCONF = "acme.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request", "shop.context_processors.kemypay_mode"]},
    }
]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "static/"
USE_TZ = True

# The cache filters duplicate webhook deliveries. With several servers, use a shared one (Redis, database…).
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# KemyPay: read from the environment (or .env). KEMYPAY_SECRET_KEY, KEMYPAY_PUBLISHABLE_KEY and
# KEMYPAY_WEBHOOK_SECRET are enough; kemypay-django reads them from the environment by itself.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"shop": {"handlers": ["console"], "level": "INFO"}, "kemypay_django": {"handlers": ["console"], "level": "INFO"}},
}
