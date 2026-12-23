# Acme Shop: KemyPay with Django

A complete Django project that sells one T-shirt at **9.00 USD** (or 5000 XAF, to show mobile money) and takes the
payment with KemyPay: **crypto from anywhere in the world first, then mobile money**.

- `shop/views.py`: the price is set on the server; the view creates the payment session with the **secret** key and
  sends only its `client_secret` to the page. A second button sends the customer to the KemyPay hosted page instead.
- `shop/templates/shop/checkout.html`: `{% kemypay_js %}` loads kemypay.js with the **publishable** key; crypto tab
  first (network and coin, exact amount, address, QR code), then mobile money (country, operator, phone number).
- `shop/receivers.py`: the `payment_session_completed` receiver marks the order paid once, after checking the amount,
  the currency and the mode (test / live). `expired` and `cancelled` close the order.
- `shop/tests.py`: the whole flow with a fake transport (no network, no real key).

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install kemypay-django
cp .env.example .env          # your sk_test_, pk_test_ and whsec_ values
python manage.py migrate
python manage.py runserver    # http://localhost:8000
```

Pay in test mode: test crypto on a public test network, or a mobile money number ending in `789` (paid).

## Webhooks on your computer

- Without a tunnel: create an order on the page, then
  `python manage.py kemypay_webhook_test --reference <order reference> --amount 9.00 --url http://localhost:8000/kemypay/webhook/`.
- With a tunnel (`cloudflared tunnel --url http://localhost:8000`): add `https://<tunnel>/kemypay/webhook/` in
  **Developers → Webhooks** and put its signing secret in `.env`.

## Tests

```bash
python manage.py test shop
```

Docs: [docs.kemypay.com](https://docs.kemypay.com) · Help: [hi@kemypay.com](mailto:hi@kemypay.com)
