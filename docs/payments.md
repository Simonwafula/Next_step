# Paystack payments

NextStep sells 30 days of access per successful order. Professional costs KES 300 and Enterprise costs KES 5,000. Each renewal requires a new checkout. The dashboard, skills gap scan and career pathways use the Professional plan. Paystack hosts the card and mobile money forms.

## Connect the account

1. Choose the matching mode in the [Paystack dashboard](https://dashboard.paystack.com/). Enable Cards and Mobile Money in Preferences. See [M-Pesa setup](https://support.paystack.com/en/articles/2128322).
2. Put `PAYSTACK_SECRET_KEY` in the private environment for the backend. Use an `sk_test_` key with a separate staging database and an `sk_live_` key with `APP_ENV=production`. Production rejects test keys. The production service reads `/home/nextstep.co.ke/.env`. No key belongs in the frontend, version control or a support message.
3. In Developers → API configuration (also called API Keys & Webhooks), save the two URLs below for the deployed environment. For staging, substitute the staging origin for both and set `WEBSITE_URL` to that origin. The API sends its own callback URL, which defaults to `WEBSITE_URL` plus `/payment-callback.html`. Set `PAYSTACK_CALLBACK_URL` only to override it, using an absolute HTTPS URL without a query or fragment.
4. If the dashboard has a webhook signing secret, store the entire `whsec_` value as `PAYSTACK_WEBHOOK_SECRET` for that mode. With this setting the server requires a timestamped `Paystack-Signature` within five minutes. Otherwise it checks `x-paystack-signature` against the secret key. Keep the system clock synchronized. See [Paystack webhook signatures and retries](https://paystack.com/docs/payments/webhooks/).
5. Before switching, reconcile pending orders from retired gateways with their merchant records. Retired webhook paths are removed. Existing order history and paid access remain in the database. Deploy the frontend and backend together, restart `nextstep-backend.service` in the approved window and check `/api/health`. The existing `payment_orders` table needs no migration.

| Dashboard field | Production URL |
| --- | --- |
| Callback URL | `https://nextstep.co.ke/payment-callback.html` |
| Webhook URL | `https://nextstep.co.ke/api/payments/webhooks/paystack` |

## How an order is confirmed

- A signed-in customer posts `{"plan_code":"professional_monthly"}` to `/api/users/subscription/checkout`. The server commits the order, then [initializes checkout](https://paystack.com/docs/api/transaction/) with a unique reference, the account email and the price in subunits. KES 300 becomes 30000. The browser follows the returned hosted checkout URL.
- A signed `charge.success` event can complete the order even when the browser closes. A signed-in customer returning to the callback page can also request `GET /api/payments/paystack/status?reference=…`. Only the order owner can use this endpoint. The server [verifies a pending payment](https://paystack.com/docs/payments/verify-payments/) directly with Paystack.
- Both paths require success in the correct mode and match the order reference, currency, exact amount, user and plan. A unique transaction ID and conditional pending-to-fulfilled update prevent duplicate grants. The order, access expiry and notification commit together.
- A cancelled browser session grants nothing. Failed or abandoned attempts may be retried. A later successful payment on the same order can still settle it. For a mismatch or an unexplained debit, check the reference in the merchant dashboard before asking the customer to pay again. Refunds and disputes need manual review.

## Test before going live

Use a synthetic account and [Paystack test payment details](https://paystack.com/docs/payments/test-payments/). Exercise one successful card, a decline, cancellation, retry and M-Pesa. Confirm the exact KES amount, dashboard access, one notification and a 30-day extension. Close a checkout after payment and check webhook delivery and a 200 response in Paystack. Resend the event and reload the callback to confirm the expiry is unchanged. Verify another account cannot view the order. Keep staging and production credentials, webhook URLs and databases separate.

Run the offline checks from the repo root with the development environment active.

```sh
DATABASE_URL=sqlite:// pytest -q backend/tests/test_payment_webhooks.py backend/tests/test_subscription_paywall.py backend/tests/test_frontend_audit_fixes.py
node backend/tests/payment_callback.cjs
```

## Isolated browser check on 31 December 2026

The [seeker journey](../backend/tests/seeker_browser.py) opens checkout from the Profile tab and checks that the request offers both card and mobile money. A local browser route intercepts the synthetic checkout URL and a stub supplies the provider responses. Cancellation and failed verification leave the plan unchanged. A successful retry, two signed duplicate events and a callback reload produce one fulfilled order, one 30-day entitlement and one notification. This exercises the application only. The hosted test-mode and provider delivery checks above remain open.
