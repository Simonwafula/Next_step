# NextStep User-Facing Feature Review

Date: 2026-12-27 (updated after TODO-F02 implementation on `feat/TODO-F02-profile-completion`, pending merge/deploy)
Reviewed commit: `7ae2732` (`main`, read-only worktree branch `feat/FEAT-01-user-feature-review`)
Method: source review of the live HTML/JS pages, mounted FastAPI routers (`backend/app/main.py`), services, database models, and regression tests. No production data was changed and no external provider was contacted. Live/provider-dependent behavior is marked **needs operator verification**.

This is the canonical status list for current user-facing capabilities. `docs/features.md`, `docs/user-guide.md`, `docs/integrations.md`, and the beta documents are historical or summaries and defer to this file where they disagree.

## Status legend

| Label | Meaning |
| --- | --- |
| **Implemented** | Routed in the backend, wired into a reachable page or intended operator UI, and covered by tests. |
| **Partial** | Some shipped pieces work, but a promised leg, fallback, or integration is missing. |
| **Backend-only** | Mounted API/models/tests exist with no reachable UI yet. |
| **Stub / mock** | Code exists but returns placeholders, has `TODO`s, or keeps fixture data. |
| **Documented-only / dead** | Described or kept in the tree but not routed or referenced by any page. |
| **Needs operator verification** | Code path is present; outcome depends on credentials, deployment routing, or an external provider and was not live-tested in this review. |

## Status matrix

| # | Capability | Entry point(s) | Status | Evidence / gap |
| --- | --- | --- | --- | --- |
| 1 | Public job search, filters, pagination, facets | `/`, `GET /api/search`; `frontend/js/main.js`, `backend/app/services/search.py` | **Implemented** | Keyword, degree/skill/course, location, seniority; rank-before-limit; publisher dates, match reasons, saved-card state. |
| 2 | Guest degree/course guidance | `GET /api/search` (`degree` intent), `/api/careers-for-degree` | **Implemented** | Degree intent maps to role families; covered by `test_guest_search.py`. |
| 3 | Public job detail and destination labels | `/job-detail.html`, `GET /api/jobs/{id}`; `frontend/js/job-detail.js` | **Implemented** | Shows publisher date or "First seen by NextStep", Apply vs View listing, safe redirect links; `test_frontend_audit_fixes.py`. |
| 4 | Application redirect tracking | `GET /r/apply/{job_id}` (proxied at `/r/apply/`) | **Implemented** | Logs `UserAnalytics` and redirects safely; public. |
| 5 | Guided search modes (`explore`, `match`, `advance`) | `GET /api/search?mode=...`, `GET /api/guided/*`; `main.js` | **Implemented** (auth-bound) | Mode selector hidden when signed out; unauthenticated mode requests return `mode_error`; depends on MVIL baselines (`test_guided_explore.py`, `test_guided_match.py`, `test_guided_advance.py`, `test_search_modes.py`). |
| 6 | Saved jobs | Dashboard/homepage; `GET/POST/DELETE /api/users/saved-jobs` | **Implemented** | Save/remove and list work; folders/notes are accepted by the model/API but have no UI. |
| 7 | Application tracker / Kanban | Dashboard; `GET/POST/PUT /api/users/applications`, `/applications/by-stage` | **Implemented** | Add from search, stage changes/drag, status counts; feedback reminders/calendar/interview UX are not built. |
| 8 | Job alert CRUD | Homepage account view + dashboard quick action; `GET/POST/PUT/DELETE /api/users/job-alerts` | **Implemented** (CRUD only) | Creating/editing/deleting alerts works; delivery is separate (see #9). |
| 9 | Scheduled job alert delivery (email/WhatsApp) | `backend/app/tasks/processing_tasks.py:process_job_alerts`, `backend/app/core/celery_app.py` | **Partial / not scheduled locally** | Production uses systemd timers in `deploy/systemd/`; there is no Celery worker and no job-alert timer. Live alerts currently notify nobody. Code also expects Celery, not the live timer wrapper. |
| 10 | Notifications API and dashboard list | `GET/PUT /api/users/notifications*`; `dashboard-ui.js` | **Partial** | In-app `UserNotification` rows exist (subscription and admin alert writers), dashboard loads last 5 and a list container, but no channel delivery loop (`notification_service.py` is imported by nothing) and no mark-read UI call. |
| 11 | Recommendations | `GET /api/users/recommendations`, `/recommendations/{job_id}/interaction`; dashboard | **Implemented** (UI consumes recommendations) | Dashboard loads recommendation cards; the interaction endpoint has no frontend caller. |
| 12 | Market fit overview | `GET /api/users/market-fit`; dashboard "Market" tab | **Implemented** | Distribution, missing skills, counties, industries; covered by dashboard tests. |
| 13 | Activity feed and momentum | `GET /api/users/activity`, `/momentum`; dashboard Plan tab | **Implemented** | Composed from searches, saves, applications; 7-day momentum chart. |
| 14 | Profile editing | Dashboard profile form; `GET/PUT /api/auth/profile`; `GET /api/users/profile-suggestions` | **Implemented** (TODO-F02; branch pending merge/deploy) | Form saves full name, phone (normalised to +254), current/target role, canonical experience level (entry…director), education, skills, certifications, multiple preferred locations, expected salary (KES/USD), career goals, LinkedIn URL (must be linkedin.com), and portfolio URL. Every field round-trips; invalid input returns one clear 422 and writes nothing. Completeness counts 12 fields. Real LinkedIn import/OAuth is not offered (#16). Covered by `test_profile_completion.py`. |
| 15 | CV upload / import | Dashboard Profile tab "Import your CV"; `POST /api/users/cv/preview`, `POST /api/users/cv/apply` | **Implemented** (TODO-F01; branch pending merge/deploy) | Signed-in users upload PDF/DOCX/TXT (max 2 MB) processed in memory; deterministic parser returns editable profile fields and selectable work/project/certification evidence with confidence/evidence spans; applying merges profile data and deduplicates `CandidateEvidence` with `VerificationProvenance` in one transaction. Rejects malformed/oversized/encrypted PDFs and scanned PDFs (no OCR). Raw files/text are not stored. Covered by `test_cv_import.py` (10 tests). The older premium `/api/users/evidence/ingest-cv` route remains for stored `cv_data` only. |
| 16 | LinkedIn import / sync | Dashboard "LinkedIn URL" text field only | **Absent** | URL is stored in `UserProfile.linkedin_url`; no OAuth, fetch, or sync. `later_features/services/linkedin_service.py` is outside the app import path. |
| 17 | Skills gap scan | `/skills-gap-scan.html`, `POST /api/users/skills-gap-scan` | **Implemented** (Professional) | Requires sign-in + Professional plan (paywall UI on rejection); returns gap, projects, 30/60/90 plan, provenance/salary sample notes. |
| 18 | Career pathways | `/career-pathways.html`, `GET /api/career-pathways/{role_slug}` | **Implemented** (Professional) | Role ladder, skills, certs, employers, resources, projects; curated editorial fallback plus baseline provenance; tests cover route + paywall. |
| 19 | AI career advice | Dashboard Plan tab; `POST /api/users/career-advice` | **Partial / needs operator verification** | Wired and Professional-gated; requires `GEMINI_API_KEY`/`GROQ_API_KEY`/`OPENAI_API_KEY` via `llm_client`. Without configuration returns "AI career advice is not configured yet." Provider availability/region can still fail and fall back. |
| 20 | AI CV builder, cover letters, interview prep | `backend/app/services/career_tools_service.py`, `ai_service.generate_interview_questions` | **Stub / mock + unreferenced** | `career_tools_service.py` is imported by no route and contains mock generation; `generate_interview_questions` has no route. Dashboard/user-guide marketing claims overstate this. |
| 21 | Email/password signup, sign-in, refresh, reset, logout | Auth modal, `/reset.html`, `frontend/js/session.js`; `/api/auth/*` | **Implemented**; reset email **needs operator verification** | Signup/login/refresh/logout covered by auth/session purpose/cookie tests. Forgot-password creates token and calls SMTP; without `SMTP_USER`/`SMTP_PASSWORD` it silently skips sending while returning the generic message. |
| 22 | Google OAuth sign-in | Landing modal, `/auth-callback.html`; `/api/auth/google/*` | **Implemented / needs operator verification** | Callback state validation and safe `?next=` handling tested; requires `GOOGLE_OAUTH_CLIENT_ID`, secret, redirect URI in production env and a real browser round trip. |
| 23 | Premium subscription checkout (Paystack) | Dashboard/scan/pathways upgrade; `/api/users/subscription/checkout`, `/api/payments/paystack/status`, `/api/payments/webhooks/paystack`; `/payment-callback.html` | **Implemented / needs operator verification** | Pending order, server-verified callback/webhook, exact plan/amount/currency/user match, one-time fulfilment, 30-day entitlement, notification; tests cover webhooks, concurrency, paywall. Live Paystack test/live mode transaction is still operator verification. |
| 24 | Beta signup | `/beta.html`, `POST /api/beta/signup` | **Implemented** | 50 spots, duplicate rejection, synchronous adapter regression test. Confirmation copy is honest; **no** welcome email or WhatsApp is sent. |
| 25 | Beta participant progress / admin metrics | `/dashboard.html` beta panel, `/beta-admin.html`; `/api/beta/{me,track,stats,metrics,users,activity}` | **Implemented** | Participant progress bound to signed-in email; roster/details admin-only and XSS-tested (`test_beta_privacy.py`, `test_beta_admin_ui.py`). |
| 26 | Beta reward / lifecycle notifications | `beta_notifications.py`, `beta_routes.py` | **Stub / missing** | `beta_notifications.py` is imported by nothing and consists of `TODO` mocks; `jobs_secured` is hard-coded `0`; no lifetime-premium or reward automation. |
| 27 | Admin console and management directory | `/admin.html`, `/management.html`, `/api/admin/*`, `/api/management/*` | **Implemented** (staff/admin) | Source/coverage/run stats, maintenance jobs, dedup/taxonomy/moderation/analytics, users/billing, audit logs; management company/vacancy/role/requirement/market views. Needs verified admin provisioning. |
| 28 | Assessment / skills verification | `POST /api/assessment/*`, `GET /api/candidates/{id}/verification`, admin seed/QA | **Backend-only** | Mounted, Professional-gated for candidate delivery, admin-gated for QA; no page calls these endpoints. |
| 29 | Employer candidate ranking/shortlist/ratings | `/api/employer/*` | **Backend-only** | Org ownership and applicant eligibility enforced with tests; no employer portal or self-service EmployerAccount provisioning route. |
| 30 | Candidate evidence endpoints | `POST/GET /api/users/evidence`, `/evidence/ingest-cv` | **Backend-only** | Premium-gated and tested; no UI. CV upload/import (#15) now writes evidence for signed-in users, while these manual/stored-`cv_data` endpoints remain unused by pages. |
| 31 | Career Insights API | `/api/career-insights/{title}/*` | **Backend-only** | Mounted service/routes and tests exist; no linked frontend caller after the page cleanup. |
| 32 | WhatsApp inbound/outbound | `backend/app/webhooks/whatsapp.py` (`/whatsapp/webhook`), `send_whatsapp_message` | **Partial / disabled in deployment** | Public vhost proxies only `/api/` and `/r/apply/`, so `/whatsapp/webhook` is not publicly reachable. Inbound returns JSON, not Twilio TwiML. Outbound helper is called by admin LMI alerts and Celery alert task; needs Twilio credentials and (for job alerts) a scheduler. |
| 33 | LinkedIn / calendar / ATS integrations | `later_features/`, `docs/integrations.md` | **Documented-only / dead** | Code is outside the app import path; `later_features/integration_routes.py` even references a nonexistent `db.integration_models`. No `/api/v1/integrations/*` routes are mounted. |
| 34 | Legacy frontend scripts | `frontend/js/{api,auth,config,dashboard,search}.js` | **Dead** | Not loaded by any HTML page in the current frontend. |
| 35 | Scraping, ingestion, dedupe and analytics operations | CLI/timers; admin/management routes | **Implemented** (operator) | Scheduled systemd timers in `deploy/systemd/`; admin controls are admin-gated (`test_maintenance_authorization.py`). Live timer installation/coverage requires operator confirmation. |
| 36 | Labor-market analytics/LMI endpoints and reports | `/api/lmi/*`, `/api/analytics/*`, `/api/intelligence/*` | **Partial** | Public/admin consumption exists for some endpoints; intelligence reports/admin-only routes have RBAC tests; dbt models are minimal. Not a standalone seeker feature beyond dashboard/search. |

## Main gaps and risks

1. **LinkedIn promises still exceed the product; CV upload was addressed by TODO-F01.** CV upload now exists on `feat/TODO-F01-cv-upload-import` (pending merge/deploy) with in-memory PDF/DOCX/TXT extraction, review before write, and evidence import; scanned PDFs/OCR and full LinkedIn import are still absent. Only a stored LinkedIn URL and a premium endpoint that reads existing `cv_data` exist on `main`.
2. **Job alerts look complete but deliver nothing.** Alert creation persists rows, but `process_job_alerts` is a Celery task with no production scheduler/worker, and `notification_service.py` is never imported. This is the largest "silent promise" gap in the seeker journey.
3. **Notifications are storage, not delivery.** In-app rows are listed in the dashboard, but email/WhatsApp delivery is unimplemented and read-state controls are not wired in the UI.
4. **Profile editing is implemented (TODO-F02, pending merge/deploy).** The form exposes every stored profile field and uses the canonical experience levels. Suggestions are grounded counts from active postings, not predictions. Remaining gap: no typeahead on the form yet.
5. **Career tools are mock/unrouted.** `career_tools_service.py` has placeholder generation and no callers; only `career-advice` is wired to a real provider-backed service, and it can degrade to an unconfigured message.
6. **Beta program communications/rewards are stubs.** Signup and tracking are real, but no confirmation email/WhatsApp, no lifecycle nudges, no `jobs_secured` reporting, and no automated lifetime-premium reward.
7. **Backend-only surfaces are easy to mistake for live features.** Assessments, employer shortlisting/ratings, candidate evidence, Career Insights API, and most `/api/intelligence/*` reports are mounted and tested but have no current UI.
8. **Docs and dead files drift.** `docs/features.md`, `docs/user-guide.md`, `docs/integrations.md`, `docs/BETA_PROGRAM_SUMMARY.md`, and `docs/beta-program-guide.md` still describe retired or mock capabilities as done; five old JS modules remain loaded nowhere.
9. **Runtime claims need external verification.** Paystack, Google OAuth, SMTP reset delivery, LLM provider keys/region, Twilio, admin provisioning, and systemd timer state depend on the production environment and were not externally exercised here.

## Quality and test evidence (source review)

Regression coverage exists for the live paths reviewed:

- Search/guest/guided: `test_guest_search.py`, `test_search_modes.py`, `test_guided_explore.py`, `test_guided_match.py`, `test_guided_advance.py`, `test_frontend_audit_fixes.py`.
- Dashboard/profile/seeker: `test_dashboard_endpoints.py`, `test_dashboard_user_routes.py`, `test_dashboard_boot_integration.py`, `test_user_activity.py`, `test_user_job_match_endpoint.py`, `test_seeker_flows.cjs` (repo root/Node fixture).
- Auth/paywall/payments: `test_auth_cookies.py`, `test_session_purpose.py`, `test_google_oauth.py`, `test_payment_webhooks.py`, `test_subscription_paywall.py`.
- Beta/admin/management: `test_beta_signup.py`, `test_beta_privacy.py`, `test_beta_admin_ui.py`, `test_admin_identity.py`, `test_maintenance_authorization.py`, `test_assessment_endpoints.py`, `test_employer_access.py`.
- WhatsApp/Twilio helper: `test_twilio_whatsapp_webhook.py` (tests handler behavior directly; deployment route is still not proxied).

No code behavior was changed by this review, so these checks were read rather than used to claim new live verification.

## Needs operator / live verification before claiming completion

- Paystack test-mode (card + M-Pesa) checkout, cancel, decline, retry, webhook redelivery, and one entitlement per paid order in the deployed environment; also confirm production callback/webhook URLs and keys.
- Google OAuth real browser round trip with production credentials and registered redirect URI.
- Password reset email delivery (`SMTP_*` configured) and reset link on the public origin.
- AI career advice against each configured provider (Groq primary / Gemini fallback / OpenAI) from the server region.
- Twilio WhatsApp outbound credentials; public routing/TwiML decision if inbound WhatsApp is ever exposed; install and verify a delivery scheduler for job alerts.
- Verified admin/manager account provisioning (`ADMIN_EMAILS`, `verify-admin`) and live role checks.
- Six systemd timers installed and reporting in production if operational claims depend on them.
- Browser pass across landing, search, job detail, save/apply, dashboard Kanban/profile, scan, pathways, payment callback, and sign-out (staging/test accounts preferred).

## Retired and legacy inventory

| Item | Current state | Disposition |
| --- | --- | --- |
| `docs/product.md` CareerSearch design | Marked legacy at top; describes WhatsApp bot, CV/cover-letter tools, notification loop, LinkedIn card | Keep as historical design; do not treat as current feature list. |
| `later_features/` (LinkedIn, calendar, ATS) | Moved out of the app import path; README says non-MVP; routes reference missing `integration_models` | Deferred, not routable. Re-evaluate per idea below before any restoration. |
| Old payment providers (Stripe/Pesapal/M-Pesa direct) | Retired webhook paths; current `main` uses Paystack only, `docs/payments.md` matches. `PAY-01` Pesapal branch work is not merged/deployed. | Keep history; do not mix provider implementations into current `main` without a decision. |
| Legacy frontend JS: `api.js`, `auth.js`, `config.js`, `dashboard.js`, `search.js` | No HTML references | Safe to remove in a cleanup change after confirming no external bookmarks/scripts depend on them. |
| Unused services: `notification_service.py`, `career_tools_service.py`, `beta_notifications.py`, `company_directory.py`, `market_report.py`, `requirement_directory.py`, `role_directory.py`, `runtime_check.py` | Imported by no route (or only test/static references) | Keep `beta_notifications`/`career_tools_service` only if they become bases for near-term work; otherwise archive/remove rather than document as features. |
| `docs/BETA_PROGRAM_SUMMARY.md`, `docs/beta-program-guide.md` | Mix implemented signup/metrics with mock notifications and reward promises | Corrected with status banners; retain as historical campaign material. |
| `docs/integrations.md` | Describes OAuth/ATS endpoints that do not exist in the mounted app | Marked historical/unimplemented. |

## Deferred ideas: adopt or drop?

These come from `later_features/README.md`, the archived/deferred sections of `docs/plans/2026-02-14-role-baselines-guided-search.md`, `docs/PIVOT_TO_B2C.md`, `docs/LMI_IMPLEMENTATION_PLAN.md`, and `docs/OUTCOMES_PLAN.md`.

| Deferred idea | Value today | Cost / risk | Recommendation |
| --- | --- | --- | --- |
| CV upload → structured profile/evidence extraction | **High.** Directly closes a visible seeker gap, improves matching and skills-gap/provenance, and uses the existing evidence model/endpoints. | Medium parsing/accuracy and privacy work; no OAuth maintenance. | **Adopted first — TODO-F01 implemented** (PDF/DOCX/TXT in-memory extraction, review-before-save UI, deterministic confidence/evidence, idempotent profile/evidence writes; OCR/scanned PDFs remain out of scope). |
| LinkedIn import/sync | Medium. Users expect it, but a URL field already captures the profile link and OAuth adds review/maintenance burden. | Medium-high (OAuth app, token refresh, privacy review, API changes). | **Defer OAuth; adopt a lightweight "import public profile text" later** only if users ask. Do not restore the old service as-is. |
| Calendar integration (Google/Outlook) | Medium-low. Useful for interview dates already stored on applications. | High OAuth + provider policy maintenance for two providers. | **Adopt a lightweight substitute first:** `.ics` export and in-app reminders from application interview dates; revisit OAuth only with demonstrated use. |
| ATS integration / employer portal | Medium-long-term, but no employer UI or account provisioning exists yet. | High; `later_features` code is stale and employer backend is only just built. | **Defer.** First validate employer backend with a minimal invite/admin-provisioned portal; do not restore broken integration module. |
| Job alert delivery scheduler + email/WhatsApp | **High.** Core promise already built in UI; currently alerts never arrive. | Medium; needs scheduler integration, provider config, unsubscribe/compliance, rate limits. | **Adopt next after CV/profile polish.** Run the existing alert logic from the systemd timer model (replace Celery dependency) and start with email or in-app; add WhatsApp only when Twilio is configured. |
| WhatsApp bot/outbound channel | Medium. Distinct Kenyan channel, but API cost, routing, and compliance burden. | High (TwiML, signature validation, public proxy route, template messages, support). | **Drop from user-facing claims until scheduled email/in-app alerts work and provider budget is approved.** Keep the outbound helper only for admin alerts if configured. |
| AI CV builder / cover-letter generator / interview prep | Medium-high perceived value, but crowded by free general tools and currently mock. | Medium; LLM cost, hallucination, quality control. | **Adopt selectively:** interview prep and profile-grounded summary/advice via existing `llm_client` with plan limits and clear provenance; skip full CV/cover-letter generation until quality evaluation exists. Remove claims in the meantime. |
| Assessment/verification trust layer (candidate tests, evidence) | Medium for differentiation with employers; backend and evidence storage already exist. | Medium; needs anti-cheating, question quality, and employer demand. | **Defer surface UI** until an employer/recruiter pilot requests verified candidates; keep backend tested and admin-gated. |
| University/employer LMI reports (B2B) | Medium-long-term; analytics foundations exist (`/api/intelligence/reports/*`). | High; data quality and sales cycle. | **Defer until core seeker retention and data coverage improve.** Archive the 12-month roadmap claims as historical. |
| Public API keys / partner rate limits | Low for current stage. | Medium; auth/abuse/quotas. | **Drop for now.** |
| Geo-aware commute filters / county salary depth | Low incremental value; location and county filters already work and AUD-28 gazetteer separates towns/counties. | Low-medium. | **Keep as small search improvement after core gaps**, not a separate program. |
| Resume parsing / saved-search UI polish / application feedback reminders | Covered above by CV upload, alert delivery, and lightweight reminders. | — | Fold into the CV + alerts + tracker workstreams. |

## Suggested priorities (if implementation follows)

1. **Truth-in-marketing cleanup** (docs touched here): make every reachable page/doc match the matrix; hide or remove references to CV builder, WhatsApp alerts, AI interview prep, and lifetime beta rewards.
2. **CV/profile completion:** CV upload + review (TODO-F01) and the expanded profile form with grounded suggestions (TODO-F02) are implemented on their branches, pending merge/deploy. Next: merge both and run the Alembic migration `e7f8a9b0c1d2` before deploy.
3. **Make job alerts actually deliver:** schedule `_process_job_alerts_sync` in the existing systemd timer pattern, add an in-app notification center with read state, then email provider integration; retire Celery-only assumption.
4. **Seeker surface cleanup:** remove dead JS and unused mock services; wire or delete Career Insights API references; document backend-only assessment/employer surfaces as internal until UI exists.
5. **Provider verification pass:** test Paystack, Google OAuth, SMTP reset, LLM advice, admin login, and timer state in staging/production before promising them to users.

## Related docs

- Actionable backlog from this review: `docs/feature-todo.md` (adopted priorities, deferred/dropped legacy aspirations, acceptance bars)
- Search evidence: `docs/guest-search.md`
- Payments: `docs/payments.md`
- Deployment and timers: `docs/deployment.md`, `docs/runbook.md`
- Management directory: `docs/management.md`
- Feature overview: `docs/features.md` (summary aligned to this review)
- User guide: `docs/user-guide.md` (rewritten to current capabilities, with historical caveats)
