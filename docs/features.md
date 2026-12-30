# Features

CV upload and reviewed import shipped on 27 December 2026 in [OPS-27](../PLAN.md#completed-work).
For the full feature-by-feature matrix, evidence, gaps, and operator verification list, see
[`docs/feature-review.md`](feature-review.md).

## Live user-facing features

- **Public job search** with keyword, degree/course, skill, location, seniority, facets, pagination, and ranked results.
- **Public job detail** page with publisher date (or "First seen by NextStep"), match explanation, and Apply / View listing destination labels.
- **Guest application redirect** (`/r/apply/{id}`) with lightweight analytics logging.
- **Guided search modes** (`explore`, `match`, `advance`) for signed-in users, backed by role baselines.
- **Accounts**: email/password signup and sign-in, session refresh, sign-out, password reset request/confirm, and Google OAuth (requires production credentials).
- **CV upload and import**: signed-in dashboard Profile tab panel (`POST /api/users/cv/preview`, `POST /api/users/cv/apply`) accepts PDF, DOCX, or TXT up to 2 MB, extracts in memory without storing raw text, returns editable profile/evidence suggestions, and applies them idempotently with provenance after review.
- **Seeker dashboard**: profile snapshot/editing (name, role, experience level, education, skills, primary location, career goals, LinkedIn URL), CV import panel, saved jobs, application tracker/Kanban, recommendations, market fit, job-alert CRUD with pause/resume, activity feed, momentum chart, notification center with read controls, beta progress panel.
- **Job alerts** (draft `feat/TODO-F03-alert-delivery`, pending deploy): the 15-minute `nextstep-job-alerts.timer` matches active alerts against saved-search filters, creates one in-app notification per alert with a per-job delivery ledger (reruns are idempotent), and enforces immediate/daily/weekly windows. Email is sent only when SMTP is configured and includes a signed unsubscribe link; otherwise delivery status honestly records `not_configured`. WhatsApp alert delivery is not offered.
- **Alert match preview** (draft `feat/TODO-F04-alert-preview`, stacked on TODO-F03, pending deploy): the homepage alert form's **Preview matches** button calls `POST /api/users/job-alerts/preview` to show the count and top results for the current query, filters and frequency without saving anything. It uses the same matching rules as delivery and explains an empty result (no matches, older postings outside the frequency window, or high-confidence filtering).
- **Professional plan tools**: skills gap scan and career pathways, with salary/intelligence provenance notes and upgrade prompts.
- **AI career advice** on the dashboard, via configured LLM provider(s); degrades to a not-configured message when no provider key is available.
- **Paystack checkout**: pending order, hosted checkout, callback status check, signed webhook fulfilment, one-time 30-day entitlement, and paywall on premium routes.
- **Beta program**: 50-slot signup, participant progress bound to the signed-in account, and admin-only metrics/roster/activity views.
- **Admin and management consoles**: ingestion/source/run visibility, maintenance actions, deduplication/taxonomy/moderation/analytics, users and billing views, company/vacancy/role/requirement/market directory views.
- **Operator pipeline**: scraping, normalization, dedupe, embeddings, analytics, ranking and drift CLIs/timers under `deploy/systemd/`.

## Partial, backend-only, or not yet live

- **Profile editing** is partial: the form covers name, role, experience, education, skills, primary location, goals, and LinkedIn URL; phone, certifications, salary expectations, and multiple-location UI remain. CV upload/import is available separately; LinkedIn import/sync is not.
- **In-app notifications** are stored and listed; the draft TODO-F03 branch adds unread state, mark-read, mark-all-read and delivery status. Email alert delivery awaits deployment, the timer install and an approved SMTP mailbox; WhatsApp alert delivery remains out of scope.
- **Job alert delivery** is implemented on `feat/TODO-F03-alert-delivery` but not yet pushed, merged or deployed; the new migration and timer need operator rollout.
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
