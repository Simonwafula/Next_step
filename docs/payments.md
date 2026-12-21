# Payments (Pesapal API 3.0)

Next Step uses Pesapal API 3.0 for subscription checkout. Stripe and M-Pesa
remain in the provider list as placeholders from AUD-09 and are not used by the
frontend upgrade buttons.

Docs: https://developer.pesapal.com/how-to-integrate/e-commerce/api-30-json/api-reference

## Configuration

Add these to `/home/nextstep.co.ke/.env` (and mirror them in `.env.example`):

```env
# sandbox for testing, live for real payments
PESAPAL_ENV=sandbox
PESAPAL_CONSUMER_KEY=your_consumer_key
PESAPAL_CONSUMER_SECRET=your_consumer_secret

# Optional overrides (defaults shown for production):
# PESAPAL_BASE_URL=https://cybqa.pesapal.com/pesapalv3   # live: https://pay.pesapal.com/v3
# PESAPAL_NOTIFICATION_ID=pre-registered-ipn-guid
# PESAPAL_IPN_URL=https://nextstep.co.ke/api/payments/webhooks/pesapal
# PESAPAL_CALLBACK_URL=https://nextstep.co.ke/payment-callback.html
# PESAPAL_CANCELLATION_URL=https://nextstep.co.ke/payment-callback.html?status=cancelled
PESAPAL_IPN_NOTIFICATION_TYPE=POST
PESAPAL_TIMEOUT_SECONDS=20
```

- **Sandbox testing:** use the Kenyan demo merchant credentials from
  https://developer.pesapal.com/api3-demo-keys.txt with `PESAPAL_ENV=sandbox`.
- **Live:** open a Pesapal merchant account, copy the live consumer key/secret
  from the Pesapal dashboard, set `PESAPAL_ENV=live`, and replace both keys.
- If `PESAPAL_NOTIFICATION_ID` is blank, the backend looks up the IPN list and
  registers `PESAPAL_IPN_URL` automatically, then caches the returned `ipn_id`
  in memory. You can also pre-register the IPN URL in the Pesapal dashboard and
  paste its `ipn_id` into `PESAPAL_NOTIFICATION_ID`.
- The backend must be restarted after changing `.env`.

## Flow

1. `POST /api/users/subscription/checkout` with
   `{"plan_code": "professional_monthly", "provider": "pesapal"}`:
   - stores a `pending` `payment_orders` row with user, plan, amount (KES),
     and currency;
   - requests a Pesapal token (cached about 5 minutes);
   - resolves/registers the IPN URL;
   - submits the order (`id = order_ref`, amount, KES, callback/cancellation
     URLs, billing email) and stores the returned `order_tracking_id` in
     `provider_ref`;
   - returns `checkout_url` (Pesapal `redirect_url`) for the browser redirect.
2. The customer pays on Pesapal and is redirected to
   `https://nextstep.co.ke/payment-callback.html?OrderTrackingId=...&OrderMerchantReference=...`.
   That page calls `GET /api/payments/pesapal/status` to verify and display the
   result.
3. Pesapal also calls the IPN URL (`GET` or `POST`
   `/api/payments/webhooks/pesapal`). Pesapal callbacks do not include payment
   status or a signature, so both IPN and the callback endpoint call
   `GetTransactionStatus` server-side with our credentials.
4. Verification checks the tracking id against the stored order, the
   merchant reference against the order, and passes the authoritative
   amount/currency/status to `subscription_service.fulfil_order` (AUD-08):
   only `COMPLETED`/`status_code=1` orders that match the stored plan, amount,
   and currency grant the entitlement, atomically and once. Pending/failed
   payments grant nothing; mismatches close the order as `rejected`.
5. The IPN endpoint replies with Pesapal's expected JSON body
   (`orderNotificationType`, `orderTrackingId`, `orderMerchantReference`,
   `status: 200`) and uses `status: 500` only when our verification failed so
   Pesapal retries.

Pesapal reports a still-pending transaction as HTTP 200 with JSON `status:
"500"`, error code `payment_details_not_found`, and message `Pending Payment`.
The service treats that as a normal not-settled status rather than an upstream
failure.

## Endpoints

- `POST /api/users/subscription/checkout` — create order and get Pesapal URL
- `GET|POST /api/payments/webhooks/pesapal` — IPN listener
- `GET /api/payments/pesapal/status?orderTrackingId=...&merchantReference=...`
  — browser callback verification (public, non-sensitive result only)
- `GET /payment-callback.html` — frontend result page

## Tests

```bash
DATABASE_URL=sqlite:// /tmp/ns-dev/bin/pytest -q \
  backend/tests/test_pesapal_payments.py \
  backend/tests/test_payment_webhooks.py \
  backend/tests/test_subscription_paywall.py
```

The Pesapal tests use a fake HTTP client and cover checkout persistence,
token/IPN caching, provider failure, IPN POST/GET, duplicate delivery,
pending/failed payments, amount mismatch, tracking/reference mismatch, status
verification, and the frontend callback contract.
