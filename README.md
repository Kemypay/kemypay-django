# KemyPay for Django

**Get paid in crypto by customers anywhere in the world, and by mobile money where that is how they pay. From your
Django project: a client configured from your settings, a webhook view that is already secure, Django signals per
event type, and a template tag for kemypay.js.**

`kemypay-django` is the official Django integration of [KemyPay](https://kemypay.com). It is built on the official
Python library [`kemypay`](https://pypi.org/project/kemypay/) and adds what a Django project needs:

- **`get_client()`**: the KemyPay client of your project, from `KEMYPAY_SECRET_KEY` (settings or environment).
- **A webhook view, ready**: signature verified on the raw body (HMAC-SHA256, constant time, 5 minute window), CSRF
  exempt, duplicate deliveries dropped, each event sent as a **Django signal per type**.
- **`{% kemypay_js %}`**: kemypay.js and your publishable key in one tag. A secret key there raises an error instead
  of rendering.
- **`python manage.py kemypay_webhook_test`**: a signed test event to your own webhook, without paying.
- **System checks**: a secret key where the publishable key goes (or the other way round) fails `manage.py check`.
- Django 4.2 LTS and 5.x, Python 3.9+. Typed.

```python
from django.shortcuts import redirect
from kemypay_django import get_client

# One payment, crypto (worldwide) and mobile money: send the customer to the hosted page
session = get_client().payment_sessions.create(
    amount="49.00",              # always a string
    currency="USD",
    reference=order.reference,   # idempotent: a retry never creates a second payment
)
return redirect(session.url)
```

```python
from django.dispatch import receiver
from kemypay_django import signals

@receiver(signals.payment_session_completed)
def order_paid(sender, event, **kwargs):
    Order.objects.filter(reference=event.payment_session().reference).update(status="paid")
```

> **See it running first:** the [shop example](#the-shop-example) (checkout view, template with kemypay.js, signal
> receiver that marks the order paid) is covered by the test suite of this package.
>
> **Full documentation:** [docs.kemypay.com](https://docs.kemypay.com).

<p align="center"><img src="https://raw.githubusercontent.com/Kemypay/kemypay-django/main/docs/screenshots/hosted-page-choice.png" alt="KemyPay hosted page: the customer chooses crypto or mobile money" width="720"></p>
<p align="center"><sub>One payment session, two ways to pay: crypto from anywhere, or mobile money. Hosted by KemyPay, in 38 languages.</sub></p>

---

## Contents

- [What you can collect](#what-you-can-collect)
- [Requirements](#requirements)
- [Install](#install)
- [Quick start](#quick-start)
  - [1. Payment sessions (crypto and mobile money)](#1-payment-sessions-crypto-and-mobile-money)
  - [2. Your own payment page with kemypay.js](#2-your-own-payment-page-with-kemypayjs)
  - [3. Crypto payments](#3-crypto-payments)
  - [4. Mobile money](#4-mobile-money)
- [The shop example](#the-shop-example)
- [Webhooks](#webhooks)
- [Testing your webhook receivers](#testing-your-webhook-receivers)
- [Errors](#errors)
- [Settings](#settings)
- [Testing your project](#testing-your-project)
- [Test mode](#test-mode)
- [Going live](#going-live)
- [Security](#security)
- [Development](#development)
- [Support](#support)

## What you can collect

You price in **your** currency (USD by default, EUR or another one), and the customer pays the way they already pay.

### Crypto, from customers anywhere in the world

Stablecoins and major coins, on the networks people already use. KemyPay converts your price, gives the exact amount
to send (network fee included), the address and a QR code, watches the network and tells you when the money is in.

| Network | Cryptos |
|---|---|
| Tron | USDT, TRX |
| Ethereum | USDC, ETH, USDT |
| Base | USDC, ETH |
| Arbitrum | USDC, ETH, USDT |
| Optimism | USDC, ETH, USDT |
| BNB Chain | BNB, USDT, USDC |
| Polygon | USDC, POL, USDT |
| Solana | USDC, SOL, USDT |
| TON | TON, USDT |
| Bitcoin, Litecoin, Dogecoin | BTC, LTC, DOGE |

This is the catalog: pairs are opened one by one. The pairs open for your key right now come from
`get_client().crypto_assets.list()` (and, inside a session, from kemypay.js): never hard-code them. Details:
[Crypto payments](https://docs.kemypay.com/guides/crypto/overview).

### Mobile money, where that is how people pay

The customer types their phone number and approves the payment on their phone. **12 countries, 24 operators**:

| Country | Operators | Currency |
|---|---|---|
| Benin | MTN, Moov | XOF |
| Cameroon | MTN, Orange | XAF |
| Congo - Brazzaville | MTN, Airtel | XAF |
| Congo - Kinshasa | Vodacom M-Pesa, Orange, Airtel | CDF, USD |
| Côte d'Ivoire | MTN, Orange | XOF |
| Gabon | Airtel, Moov | XAF |
| Kenya | M-Pesa | KES |
| Rwanda | MTN, Airtel | RWF |
| Senegal | Orange, Free | XOF |
| Sierra Leone | Orange | SLE |
| Uganda | MTN, Airtel | UGX |
| Zambia | MTN, Airtel, Zamtel | ZMW |

Operators open, close and change their limits: the live list is in
[Supported countries](https://docs.kemypay.com/supported-countries/mobile-money) and `GET /v1/mobile-money/countries`.

## Requirements

- Python 3.9 or newer, Django 4.2 LTS or 5.x.
- No other dependency than [`kemypay`](https://pypi.org/project/kemypay/) (standard library HTTP client).
- A KemyPay business account. Test mode works right away; live payments need a business verified by our team.

## Install

```bash
pip install kemypay-django
```

```python
# settings.py
INSTALLED_APPS = [
    # …
    "kemypay_django",
]
```

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    # …
    path("kemypay/", include("kemypay_django.urls")),  # webhook: https://your-site.example/kemypay/webhook/
]
```

Your keys come from **Developers → API keys** and **Developers → Webhooks** of your KemyPay space. Put them in the
environment (kemypay-django reads it by itself) or in your settings, from your own secret store:

```dotenv
KEMYPAY_SECRET_KEY=sk_test_...        # server only
KEMYPAY_PUBLISHABLE_KEY=pk_test_...   # web pages, through {% kemypay_js %}
KEMYPAY_WEBHOOK_SECRET=whsec_...      # signing secret of your webhook endpoint
```

| Key | Where | Used by |
|---|---|---|
| `sk_test_…` / `sk_live_…` | **Your server only** | `get_client()` |
| `pk_test_…` / `pk_live_…` | Web page, mobile app | `{% kemypay_js %}` (kemypay.js) |
| `whsec_…` | **Your server only** | the webhook view, `kemypay_webhook_test` |

Test keys (`sk_test_…`) work from any IP address. With the IP allowlist turned on, your live secret key works only from
the public IP addresses of your servers. Then run `python manage.py check`: a key in the wrong place is reported.

## Quick start

```python
from kemypay_django import get_client

client = get_client()  # a kemypay.KemyPayClient, created once and shared (thread-safe)
```

The key is read only when you first call `get_client()`, so pages that take no payment never need it.

### 1. Payment sessions (crypto and mobile money)

A payment session fixes the amount, the currency and your reference, then lets the customer pay **in crypto from
anywhere, or by mobile money**, for 15 minutes. By default it offers both; send `methods` to offer only one.

```python
from django.shortcuts import redirect
from django.urls import reverse

session = get_client().payment_sessions.create(
    amount="49.00",                                    # a string in the unit of the currency, never a float
    currency="USD",
    reference=order.reference,                         # your order id: makes the call idempotent
    description="Acme Pro, 1 year",                    # shown to the customer
    return_url=request.build_absolute_uri(reverse("order-thanks", args=[order.reference])),
    cancel_url=request.build_absolute_uri(reverse("cart")),
    metadata={"order_id": str(order.pk)},              # returned in the API and the webhooks, never shown
    # methods=["crypto"],                              # leave out for crypto AND mobile money
)
return redirect(session.url)  # the KemyPay hosted page, in 38 languages
```

Read it back with your secret key (never trust the browser alone):

```python
session = get_client().payment_sessions.retrieve(order.payment_session_id)

if session.is_completed and session.payment and session.payment.is_fully_paid:
    ...  # deliver the order (once)

get_client().payment_sessions.cancel(session_id)  # only an open session
```

`payment.method` is `crypto` or `mobile_money`. For crypto, `payment.crypto_status` is `paid` or `paid_over` when the
full amount arrived; `wrong_amount` (less than asked) and `paid_late` also complete the session, and `is_fully_paid`
is `False` for them: decide yourself what to deliver.

Guide: [Accept a payment](https://docs.kemypay.com/guides/checkout/accept-a-payment).

### 2. Your own payment page with kemypay.js

Keep the customer on your page: your view creates the session and returns only its `client_secret`; the page pays it
with [kemypay.js](https://www.npmjs.com/package/kemypay) and your **publishable** key.

```django
{% load kemypay %}
<head>
  {% kemypay_js %}  {# <script src="…/kemypay.min.js"></script><script>window.kemypay = KemyPay("pk_test_…")</script> #}
</head>
```

```js
// crypto first: the pairs open for this session, then the address, the exact amount and a QR code
const options = await kemypay.getCryptoOptions(clientSecret);
const payment = await kemypay.payWithCrypto(clientSecret, { currency: 'USDT', network: 'TRON' });

// or mobile money: the customer approves on their phone
await kemypay.payWithMobileMoney(clientSecret, { country: 'CMR', operator: 'MTN_CMR', phone: '670000789' });

// then wait for the result (your server still confirms it by webhook)
const session = await kemypay.pollSession(clientSecret);
```

| Tag option | Default | Effect |
|---|---|---|
| `locale="fr"` | none | Language of kemypay.js messages |
| `nonce=request.csp_nonce` | none | `nonce` on both `<script>` tags (Content Security Policy) |
| `global_name="kp"` | `kemypay` | Name of the global variable |
| `init=False` | `True` | Only the `<script src>`: call `KemyPay("pk_…")` yourself |

The tag refuses anything but a `pk_test_…` / `pk_live_…` key with `ImproperlyConfigured`: a secret key can never reach a
page. `KEMYPAY_JS_URL` and `KEMYPAY_JS_INTEGRITY` (Subresource Integrity) let you pin or self-host the file.

### 3. Crypto payments

Direct crypto payments, without a session: you choose the crypto and the network, you get the address and the exact
amount.

```python
# The pairs open for your key right now: the only source of truth
for asset in get_client().crypto_assets.list():
    print(asset.pair, asset.name, asset.decimals)  # USDT:TRON Tether USD (TRC-20) 6

payment = get_client().crypto_payments.create(
    amount="25.00",                    # in the crypto, as a string: never wei / sun / satoshi
    currency="USDT",
    network="TRON",
    order_id="order-2026-12-20-0001",  # idempotent, used forever
    expires_in_minutes=30,             # an integer, 5 to 1440
    underpaid_tolerance_percent="0.5", # a string, "0" to "5"
)

payment.address        # where the customer sends the money
payment.amount_to_pay  # "26.000000" = amount + network fee (paid by the customer)
payment.memo           # TON only: ALWAYS show it, a transfer without it cannot be matched
payment.checkout_url   # or send the customer to the hosted page

payment = get_client().crypto_payments.retrieve(payment.id)  # with .transfers and .history
payment.is_paid        # True for "paid" and "paid_over"

get_client().crypto_payments.cancel(payment.id)  # only while nothing was received
```

Guides: [Create a crypto payment](https://docs.kemypay.com/guides/crypto/create-payment) and
[statuses](https://docs.kemypay.com/guides/crypto/statuses).

### 4. Mobile money

```python
# Ask the customer to pay from their phone; the result arrives by webhook
collection = get_client().mobile_money_collections.create(
    service="019a8f2e-4c1b-7d3a-9e55-2b6f0c1d8a47",  # your service code
    amount="1000",                                   # a string; respect the operator decimals
    currency="XAF",
    phone_number="237670000789",                     # with the country code
    reference="order-2026-10-29-0001",               # the same request again returns the same payment
)
collection.status  # "processing" (or "pending")

# A payment page to share (WhatsApp, SMS, email): fixed amount, paid once, valid 24 hours
link = get_client().mobile_money_payment_links.create(
    service="019a8f2e-4c1b-7d3a-9e55-2b6f0c1d8a47",
    amount="5000",
    currency="XAF",
    description="Order 1042: 2 pairs of shoes",
)
print(link.url)
get_client().mobile_money_payment_links.disable(link.code)
```

Guides: [Collections](https://docs.kemypay.com/guides/collections),
[Payment links](https://docs.kemypay.com/guides/payment-links).

## The shop example

[`examples/shop`](examples/shop) is a complete Django project: **Acme Shop** sells one T-shirt at **9.00 USD** (or
5000 XAF, to show mobile money). The view sets the price and creates the payment session with the secret key; the page
pays it with kemypay.js (**crypto first**, then mobile money); a signal receiver marks the order paid, once, after
checking the amount and the currency.

<p align="center"><img src="https://raw.githubusercontent.com/Kemypay/kemypay-django/main/docs/screenshots/example-crypto.png" alt="Acme Shop: paying 9.00 USD in USDT on Tron, with the address and a QR code" width="860"></p>
<p align="center"><sub>Crypto, from anywhere: the customer picks a network and a coin, gets the exact amount, the address and a QR code.</sub></p>

<p align="center"><img src="https://raw.githubusercontent.com/Kemypay/kemypay-django/main/docs/screenshots/example-mobile-money.png" alt="Acme Shop: paying 5000 XAF by mobile money" width="860"></p>
<p align="center"><sub>Mobile money: country, operator, phone number. The customer approves on their phone.</sub></p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Kemypay/kemypay-django/main/docs/screenshots/example-crypto-mobile.png" alt="Acme Shop on a phone: crypto payment" width="300">
  &nbsp;&nbsp;
  <img src="https://raw.githubusercontent.com/Kemypay/kemypay-django/main/docs/screenshots/example-thanks.png" alt="Acme Shop: order paid, confirmed by the webhook" width="520">
</p>
<p align="center"><sub>On a phone, and the thank-you page once the webhook (or the API, as a safety net) confirmed the payment.</sub></p>

| File | What it shows |
|---|---|
| [`shop/views.py`](examples/shop/shop/views.py) | Price set on the server, `payment_sessions.create()`, only the `client_secret` sent to the page, hosted page redirect, API safety net |
| [`shop/receivers.py`](examples/shop/shop/receivers.py) | `payment_session_completed` / `expired` / `cancelled` receivers: `select_for_update`, amount and currency checks, test vs live |
| [`shop/templates/shop/checkout.html`](examples/shop/shop/templates/shop/checkout.html) | `{% kemypay_js %}`, crypto tab first, mobile money tab, polling |
| [`shop/tests.py`](examples/shop/shop/tests.py) | The whole flow with a fake transport: no network, no real key |

Run it (test keys only):

```bash
cd examples/shop
python -m venv .venv && . .venv/bin/activate
pip install kemypay-django
cp .env.example .env          # then put your sk_test_, pk_test_ and whsec_ values in .env
python manage.py migrate
python manage.py runserver    # http://localhost:8000
python manage.py test shop    # the flow, offline
```

To receive real test webhooks on your computer, expose it with a tunnel (for example `cloudflared tunnel --url
http://localhost:8000`) and add `https://<tunnel>/kemypay/webhook/` as an endpoint in **Developers → Webhooks**. Or
skip the tunnel: `python manage.py kemypay_webhook_test --reference <order>` delivers a signed event to the running
project.

## Webhooks

KemyPay POSTs a signed event to your endpoint for every change. The view of `kemypay_django.urls`:

1. reads the **raw body** and verifies `X-KemyPay-Signature` (`t=…,v1=…`, HMAC-SHA256 of `t.body`, constant-time
   compare, 5 minute window) with `KEMYPAY_WEBHOOK_SECRET` (and `KEMYPAY_WEBHOOK_ADDITIONAL_SECRETS` while you rotate);
   a bad signature gets **401**, a signed body that is not an event gets **400**;
2. drops a delivery it already processed (same event `id`, kept 48 hours in your cache) with **200**;
3. sends `signals.webhook_received`, then the signal of the event type, with `event` (a `kemypay.Event`) and
   `request`;
4. answers **200** `{"received": true}`. If a receiver raises, it answers **500**, forgets the id, and KemyPay
   delivers the event again later.

```python
# yourapp/receivers.py, imported from YourAppConfig.ready()
from django.db import transaction
from django.dispatch import receiver
from kemypay_django import is_live, signals

@receiver(signals.payment_session_completed)
def order_paid(sender, event, **kwargs):
    session = event.payment_session()
    if event.is_live != is_live():
        return  # a test event never delivers a real order
    with transaction.atomic():
        order = Order.objects.select_for_update().get(reference=session.reference)
        if order.status == "paid":
            return
        if session.currency != order.currency or Decimal(session.amount) != Decimal(order.amount):
            return  # compare with YOUR order, never with what the browser said
        order.status = "paid"
        order.save()

@receiver(signals.crypto_payment_paid)
def crypto_paid(sender, event, **kwargs):
    payment = event.crypto_payment()          # order_id, amount_received, transfers…

@receiver(signals.mobile_money_collection_completed)
def mobile_money_paid(sender, event, **kwargs):
    collection = event.mobile_money_collection()

@receiver(signals.webhook_received)           # every event, whatever its type
def log_event(sender, event, **kwargs):
    logger.info("KemyPay %s %s", event.type, event.id)
```

| Signal | Event type |
|---|---|
| `payment_session_completed`, `payment_session_expired`, `payment_session_cancelled`, `payment_session_payment_failed` | `payment_session.*` |
| `crypto_payment_created`, `_seen`, `_accepted`, `_wrong_amount_waiting`, `_paid`, `_paid_over`, `_wrong_amount`, `_paid_late`, `_expired`, `_cancelled`, `_under_review`, `_reversed`, `_received` | `crypto.payment.*` |
| `mobile_money_collection_completed`, `mobile_money_collection_failed` | `mobile_money.collection.*` |
| `signals.signal_for("any.type")` | any type, including ones added later |

Keep receivers fast: KemyPay waits at most 15 seconds. Queue slow work (emails, shipping) with
`transaction.on_commit(...)` and your task runner. With several servers, point `KEMYPAY_WEBHOOK_CACHE` at a shared
cache (Redis, database) so duplicates are caught across servers. Guide: [Webhooks](https://docs.kemypay.com/webhooks).

## Testing your webhook receivers

```bash
python manage.py kemypay_webhook_test                                   # payment_session.completed, in process
python manage.py kemypay_webhook_test crypto.payment.paid --reference order-1042
python manage.py kemypay_webhook_test --reference order-1042 --amount 9.00 --currency USD
python manage.py kemypay_webhook_test --url http://localhost:8000/kemypay/webhook/   # to a running server
python manage.py kemypay_webhook_test --list                            # every type it can send
```

The event is signed with your `KEMYPAY_WEBHOOK_SECRET`, always in `mode: test`, with a new `id` each time. By
default it goes through your project in the same process (no server, no network); `--url` POSTs it over HTTP. The
command prints the HTTP answer and fails if your project did not answer 2xx. To test the whole path from KemyPay, use
**Send test event** in **Developers → Webhooks**.

## Errors

Every failed call raises a `kemypay.APIError` with a **stable code** (match on it, never on the message):

```python
import kemypay
from django.http import JsonResponse

try:
    session = get_client().payment_sessions.create(amount="49.00", currency="USD", reference=order.reference)
except kemypay.InvalidRequestError as e:
    return JsonResponse({"errors": e.field_errors}, status=400)   # VALIDATION_ERROR: field -> message
except kemypay.APIConnectionError:
    ...  # no answer: send the same request again, with the same reference
except kemypay.APIError as e:
    logger.error("%s (HTTP %s, request %s)", e.code, e.http_status, e.request_id)
    return JsonResponse({"error": e.message}, status=502)
```

| Error | HTTP | Typical codes | What to do |
|---|---|---|---|
| `AuthenticationError` | 401 | `AUTHENTICATION_REQUIRED`, `AUTHENTICATION_FAILED`, `PUBLISHABLE_KEY_NOT_ALLOWED` | Check the key and its mode (test or live) |
| `PermissionDeniedError` | 403 | `IP_NOT_ALLOWED`, `BUSINESS_ACCOUNT_REQUIRED`, `BUSINESS_NOT_VERIFIED`, `FORBIDDEN` | Add your server IP, use your business keys, wait for the review |
| `NotFoundError` | 404 | `RESOURCE_NOT_FOUND` | Check the id and the key mode |
| `IdempotencyError` | 409 | `IDEMPOTENCY_CONFLICT` | Same body to get the first result, or a new reference |
| `InvalidRequestError` | 400, 409, 422 | `VALIDATION_ERROR`, `PAYMENT_SESSION_CLOSED`, `COUNTRY_NOT_SUPPORTED` | Read `field_errors` / `details` |
| `RateLimitError` | 429 | `RATE_LIMIT_EXCEEDED` | Wait `retry_after` seconds |
| `APIConnectionError` | 0 | `NETWORK_ERROR`, `TIMEOUT` | Retry; for a create, with the same reference |
| `APIError` | 5xx | `OPERATION_FAILED`, `PRICE_UNAVAILABLE`, `INTERNAL_ERROR`, `API_ERROR` | Try again later |

Every API error gives `code`, `message`, `details`, `http_status` and `request_id` (the `X-Request-ID` of the answer):
quote it when you write to [hi@kemypay.com](mailto:hi@kemypay.com). Wrong arguments (a float amount, a publishable key
on the server, an empty id) raise `kemypay.InvalidArgumentError` (a `ValueError`) before any call. Catch
`kemypay.KemyPayError` to handle everything the library raises; a missing or misplaced key raises Django's `ImproperlyConfigured`. All codes:
[Errors](https://docs.kemypay.com/guides/errors).

Reads (GET) are retried for you (network error, timeout, 429, 5xx) with exponential backoff; writes (POST) are never
retried automatically, and `reference` / `order_id` make them safe to retry yourself. Details: the
[`kemypay` README](https://github.com/Kemypay/kemypay-python#retries-and-idempotency).

## Settings

Each setting is read from your Django settings first, then from the environment variable of the same name.

| Setting | Default | |
|---|---|---|
| `KEMYPAY_SECRET_KEY` | (required) | `sk_test_…` / `sk_live_…`. A `pk_…` key is refused |
| `KEMYPAY_PUBLISHABLE_KEY` | none | `pk_test_…` / `pk_live_…`, for `{% kemypay_js %}`. A `sk_…` key is refused |
| `KEMYPAY_WEBHOOK_SECRET` | (required for webhooks) | Signing secret of your endpoint |
| `KEMYPAY_WEBHOOK_ADDITIONAL_SECRETS` | `[]` | Other accepted secrets (a list, or comma-separated): during a rotation, or several endpoints |
| `KEMYPAY_WEBHOOK_TOLERANCE` | `300` | Seconds a signature stays valid |
| `KEMYPAY_WEBHOOK_DEDUPLICATE` | `True` | Drop deliveries already processed (by event `id`) |
| `KEMYPAY_WEBHOOK_CACHE` | `"default"` | Cache alias used to remember event ids |
| `KEMYPAY_WEBHOOK_DEDUPLICATE_TTL` | `172800` | Seconds an event id is remembered (48 hours) |
| `KEMYPAY_API_BASE` | `https://api.kemypay.com/v1` | Same URL for test and live |
| `KEMYPAY_TIMEOUT` / `KEMYPAY_CONNECT_TIMEOUT` | `30` / `10` | Seconds |
| `KEMYPAY_MAX_RETRIES` / `KEMYPAY_MAX_RETRY_DELAY` | `2` / `8` | Retries of reads (GET) only |
| `KEMYPAY_HTTP_CLIENT` | standard library | An object with `send()`, a factory, or a dotted path (`"kemypay.http.HttpxClient"`) |
| `KEMYPAY_JS_URL` | kemypay.js 0.1.1 on unpkg | Must be `https://` |
| `KEMYPAY_JS_INTEGRITY` | none | `sha384-…` for Subresource Integrity |

The client is rebuilt when a `KEMYPAY_*` setting changes (for example under `override_settings`).

## Testing your project

Nothing calls the network if you give the client a fake transport:

```python
import json
from django.test import TestCase, override_settings
from kemypay.http import HttpResponse

class FakeKemyPay:
    def __init__(self):
        self.requests = []

    def send(self, request):
        self.requests.append(request)
        data = {"id": "sess_1", "status": "open", "amount": "9.00", "currency": "USD", "client_secret": "sess_1_secret"}
        return HttpResponse(201, json.dumps({"success": True, "data": data}).encode())

@override_settings(KEMYPAY_SECRET_KEY="sk_test_fake_123", KEMYPAY_HTTP_CLIENT=FakeKemyPay())
class CheckoutTest(TestCase):
    ...
```

For webhooks, sign a body with `kemypay.webhook.generate_test_header(payload, "whsec_fake_…")` and POST it to
`reverse("kemypay:webhook")` with `HTTP_X_KEMYPAY_SIGNATURE=...`. The [shop tests](examples/shop/shop/tests.py) do both.

## Test mode

Use your `sk_test_` key (and `pk_test_` in the page): payments, sessions and webhooks behave like live, **without real
money**, and the hosted page shows a "Test mode" banner.

- **Crypto** test payments run on public test networks (Tron Nile, Base Sepolia…) with free test coins: real delays,
  real events. `get_client().crypto_assets.list()` gives the test network of each pair in `testnet`.
- **Mobile money** is simulated: the last 3 digits of the phone number choose the result (`789` paid, `049`
  insufficient balance, `129` pending about 60 seconds then paid…). See [Test mode](https://docs.kemypay.com/test-mode).
- **Webhooks without paying**: `python manage.py kemypay_webhook_test` locally, or `POST /v1/webhooks/{code}/test-event`
  with `{"event": "payment_session.completed"}` to have KemyPay send a signed test event to your endpoint.

## Going live

1. Your business is verified by our team; live crypto is opened for your account on request
   ([hi@kemypay.com](mailto:hi@kemypay.com)).
2. Live keys: `sk_live_…` on your server (turn on the IP allowlist with your servers' IP addresses), `pk_live_…` in
   your page.
3. Your `https://` domains in the allowed domains of the live publishable key (if you use kemypay.js).
4. A live webhook endpoint (`payment_session.*`, and `crypto.payment.*` or `mobile_money.collection.*` if you use them)
   and its `whsec_…` on your server. Check `event.is_live == is_live()` before delivering.
5. Orders fulfilled from the webhook, once per event `id`, never from a redirect alone.

Full checklist: [Go live](https://docs.kemypay.com/guides/checkout/go-live).

## Security

- **The secret key stays on your server.** `get_client()` refuses a publishable key; `{% kemypay_js %}` refuses a
  secret key; `manage.py check` reports both mistakes.
- **The amount comes from your database**, never from the browser.
- **Confirm payments on the server** (webhook + `retrieve()`), never from a redirect alone.
- **Every webhook is verified** on the raw body, and each event `id` is processed once.
- Keys and webhook secrets never appear in errors or logs.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest pytest-django mypy django-stubs
pytest           # no network call, no real key; also runs the tests of examples/shop
mypy             # --strict
```

## Support

- Documentation: [docs.kemypay.com](https://docs.kemypay.com)
- Python library: [kemypay](https://github.com/Kemypay/kemypay-python)
- Email: [hi@kemypay.com](mailto:hi@kemypay.com), with the request id of the call (`e.request_id`).

## License

MIT, © Kemite Group, LLC. See [LICENSE](LICENSE).
