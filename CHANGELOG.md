# Changelog

All notable changes to `kemypay-django` are listed here. This project follows [Semantic Versioning](https://semver.org).

## 0.1.0 — 2026-12-23

First release.

- `get_client()`: the `kemypay` client of your project, from `KEMYPAY_SECRET_KEY` (settings or environment), shared
  and thread-safe, rebuilt when a `KEMYPAY_*` setting changes. Publishable keys refused.
- Webhook view (`kemypay_django.urls`, name `kemypay:webhook`): CSRF exempt, POST only, signature verified on the raw
  body (HMAC-SHA256, constant time, 300 s window), additional secrets for rotations, 401 on a bad signature, 400 on a
  bad payload, duplicate deliveries dropped by event id through the Django cache, 500 and redelivery when a receiver
  fails.
- Django signals: `webhook_received`, one signal per documented event type (`payment_session.*`, `crypto.payment.*`,
  `mobile_money.collection.*`) and `signal_for()` for any other type.
- `{% kemypay_js %}` template tag: kemypay.js with the publishable key, `locale`, CSP `nonce`, Subresource Integrity;
  secret keys refused.
- `python manage.py kemypay_webhook_test`: signed test events, in process or to `--url`.
- System checks for keys in the wrong place, missing keys and mixed test / live keys.
- Example project `examples/shop` (Acme Shop) with its tests.
- Django 4.2 LTS and 5.x, Python 3.9+, typed (`py.typed`, mypy strict).
