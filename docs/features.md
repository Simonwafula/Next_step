# Features

Status reviewed: 2026-12-27 against `main` commit `7ae2732`; updated for TODO-F01 CV import (branch pending merge/deploy).
For the full feature-by-feature matrix, evidence, gaps, and operator verification list, see
[`docs/feature-review.md`](feature-review.md).

## Live user-facing features

- **Public job search** with keyword, degree/course, skill, location, seniority, facets, pagination, and ranked results.
- **Public job detail** page with publisher date (or "First seen by NextStep"), match explanation, and Apply / View listing destination labels.
- **Guest application redirect** (`/r/apply/{id}`) with lightweight analytics logging.
- **Guided search modes** (`explore`, `match`, `advance`) for signed-in users, backed by role baselines.
- **Accounts**: email/password signup and sign-in, session refresh, sign-out, password reset request/confirm, and Google OAuth (requires production credentials).
- **CV upload and import**: signed-in dashboard Profile tab panel (`POST /api/users/cv/preview`, `POST /api/users/cv/apply`) accepts PDF, DOCX, or TXT up to 2 MB, extracts in memory without storing raw text, returns editable profile/evidence suggestions, and applies them idempotently with provenance after review.
- **Seeker dashboard**: profile snapshot/editing (name, role, experience level, education, skills, primary location, career goals, LinkedIn URL), CV import panel, saved jobs, application tracker/Kanban, recommendations, market fit, job-alert CRUD, activity feed, momentum chart, notifications list, beta progress panel.
- **Job alerts** can be created, updated, and deleted. Delivery scheduling is not active in the systemd deployment yet; see the review.
- **Professional plan tools**: skills gap scan and career pathways, with salary/intelligence provenance notes and upgrade prompts.
- **AI career advice** on the dashboard, via configured LLM provider(s); degrades to a not-configured message when no provider key is available.
- **Paystack checkout**: pending order, hosted checkout, callback status check, signed webhook fulfilment, one-time 30-day entitlement, and paywall on premium routes.
- **Beta program**: 50-slot signup, participant progress bound to the signed-in account, and admin-only metrics/roster/activity views.
- **Admin and management consoles**: ingestion/source/run visibility, maintenance actions, deduplication/taxonomy/moderation/analytics, users and billing views, company/vacancy/role/requirement/market directory views.
- **Operator pipeline**: scraping, normalization, dedupe, embeddings, analytics, ranking and drift CLIs/timers under `deploy/systemd/`.

## Partial, backend-only, or not yet live

- **Profile editing** (TODO-F02, pending merge/deploy): the form covers name, phone, role, canonical experience level, education, skills, certifications, multiple preferred locations, expected salary, goals, LinkedIn URL (linkedin.com only), and portfolio URL, with grounded suggestions from active postings. CV upload/import is available separately; LinkedIn import/sync is not.
- **In-app notifications** are stored and listed, but email/WhatsApp delivery and read-state UI are not implemented.
- **Job alert delivery** is only a Celery task; production uses systemd timers with no Celery worker, so alerts do not currently send.
- **WhatsApp** outbound helper exists for configured/admin use; inbound `/whatsapp/webhook` is not proxied publicly and is not TwiML-compatible.
- **Assessments/verification**, **employer candidate ranking/shortlists/ratings**, manual **candidate evidence** endpoints, and **Career Insights API** are mounted and tested backend surfaces without a current frontend (CV import writes evidence directly; the manual evidence endpoints have no UI).
- **AI CV builder, cover letters, interview questions** in `career_tools_service.py` are mock/unrouted and should not be advertised.
- **Beta welcome emails, WhatsApp messages, lifecycle nudges, `jobs_secured`, and lifetime-premium reward** are stubbed or missing.
- **LinkedIn/calendar/ATS integrations** live in `later_features/` outside the import path and are not mounted.

## Historical or retired

- `docs/product.md` describes the legacy CareerSearch design.
- `docs/integrations.md` describes unimplemented `/api/v1/integrations/*` endpoints.
- Older payment-provider paths are retired; current checkout is Paystack only (see `docs/payments.md`).
- See `docs/feature-review.md` for the retired/deferred inventory and `docs/feature-todo.md` for the prioritized backlog of legacy aspirations worth adopting.
