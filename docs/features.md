# Features

CV upload and reviewed import shipped on 27 December 2026 in [OPS-27](../PLAN.md#completed-work).
For the full feature-by-feature matrix, evidence, gaps, and operator verification list, see
[`docs/feature-review.md`](feature-review.md).

## Pending verification on the search and reporting branch

- Signed-in requests to `GET /api/search?personalized=true` rank jobs by the number of distinct saved skill names matched case-insensitively to job links meeting the top-skill confidence threshold (default 0.68). Explicit query preferences take priority. Ordinary keyword searches preserve model order for ties within each existing 200-job window. Guests, opt-outs and empty profiles retain the original order. The API reads skills from the account and keeps them out of public result fields.
- Dashboard fit uses only comparable factors. The strong band starts at 65% and the close band at 35%. Jobs with no comparable factors are counted separately. Recommendations adjust fit for recency. The skills-gap scan reports the fraction of role skills present in the profile and shows a dash when either list is unavailable. Neither score predicts hiring.
- Administrator exports use the same active postings as their corresponding reports. The UTC first-seen period includes both endpoints, from `generated_at` minus `window_days` through `generated_at`. Skills gap defaults to 180 days and market snapshot to 90. The legacy `active_postings_6m` field follows the selected period. A job contributes at most once per skill. Extracted skills supply the fallback when no linked skills exist.

## Live user-facing features

- **Public job search** with keyword, degree/course, skill, location, seniority, facets, pagination, and ranked results.
- **Public job detail** page with publisher date (or "First seen by NextStep"), match explanation, and Apply / View listing destination labels.
- **Guest application redirect** (`/r/apply/{id}`) with lightweight analytics logging.
- **Guided search modes** (`explore`, `match`, `advance`) for signed-in users, backed by role baselines.
- **Accounts**: email/password signup and sign-in, session refresh, sign-out, password reset request/confirm, and Google OAuth (requires production credentials).
- **CV upload and import**: signed-in dashboard Profile tab panel (`POST /api/users/cv/preview`, `POST /api/users/cv/apply`) accepts PDF, DOCX, or TXT up to 2 MB, extracts in memory without storing raw text, returns editable profile/evidence suggestions, and applies them idempotently with provenance after review.
- **Seeker dashboard**: profile snapshot/editing (name, role, experience level, education, skills, primary location, career goals, LinkedIn URL), CV import panel, saved jobs, application tracker/Kanban, recommendations, market fit, job-alert CRUD with pause/resume, activity feed, momentum chart, notification center with read controls, beta progress panel.
- **Job alerts** (pending rollout) use a 15-minute schedule with hourly, daily and weekly windows. In-app notifications are the default. Email requires explicit consent, a verified user and configured mail service. Unsubscribe links pause the alert and revoke email consent.
- **Alert match preview** (pending rollout with TODO-F03): the homepage alert form's **Preview matches** button calls `POST /api/users/job-alerts/preview` to show the count and top results for the current query, filters and frequency without saving anything. It uses the same matching rules as delivery and explains an empty result (no matches, older postings outside the frequency window, or high-confidence filtering).
- **Professional plan tools**: skills gap scan and career pathways, with salary/intelligence provenance notes and upgrade prompts.
- **AI career advice** on the dashboard, via configured LLM provider(s); degrades to a not-configured message when no provider key is available.
- **Paystack checkout**: pending order, hosted checkout, callback status check, signed webhook fulfilment, one-time 30-day entitlement, and paywall on premium routes.
- **Beta program**: 50-slot signup, participant progress bound to the signed-in account, and admin-only metrics/roster/activity views.
- **Admin and management consoles**: ingestion/source/run visibility, maintenance actions, deduplication/taxonomy/moderation/analytics, users and billing views, company/vacancy/role/requirement/market directory views.
- **Operator pipeline**: scraping, normalization, dedupe, embeddings, analytics, ranking and drift CLIs/timers under `deploy/systemd/`.

## Partial, backend-only, or not yet live

- **Profile editing** (TODO-F02, pending rollout): the form covers name, phone, role, canonical experience level, education, skills, certifications, multiple preferred locations, expected salary, goals, LinkedIn URL (linkedin.com only), and portfolio URL, with grounded suggestions from active postings. CV upload/import is available separately; LinkedIn import/sync is not.
- **In-app notifications** in Profile support unread indicators, mark-read, mark-all-read and delivery status.
- **Account privacy** lets verified users request deletion, check the pending state and withdraw a request. Requests pause alerts. An administrator reviews requests manually.
- **WhatsApp** outbound helper exists for configured/admin use; inbound `/whatsapp/webhook` is not proxied publicly and is not TwiML-compatible.
- **Assessments/verification**, **employer candidate ranking/shortlists/ratings**, manual **candidate evidence** endpoints, and **Career Insights API** are mounted and tested backend surfaces without a current frontend (CV import writes evidence directly; the manual evidence endpoints have no UI).
- **AI CV builder, cover letters, interview questions** in `career_tools_service.py` are mock/unrouted and should not be advertised.
- **Beta welcome emails, WhatsApp messages, lifecycle nudges, `jobs_secured`, and lifetime-premium reward** are stubbed or missing.
- **LinkedIn/calendar/ATS integrations** live in `later_features/` outside the import path and are not mounted.

## Historical or retired

- `docs/product.md` describes the legacy CareerSearch design.
- `docs/integrations.md` describes unimplemented `/api/v1/integrations/*` endpoints.
- Older payment-provider paths are retired; current checkout is Paystack only (see `docs/payments.md`).
- See the [feature review](feature-review.md) for the historical inventory and the [master task register](../PLAN.md) for current priorities.
