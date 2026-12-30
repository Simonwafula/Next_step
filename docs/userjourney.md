# User Journey

CV upload and reviewed import shipped on 27 December 2026 in [OPS-27](../PLAN.md#completed-work).
See the [feature review](feature-review.md) for evidence and known gaps.

## 1) Visitor / Guest

- Lands on the homepage and searches by job title, skill, course, or degree sentence.
- Applies optional location and seniority filters, browses facets/pages, and opens a public job detail page.
- Sees employer/location where known, publisher date or "First seen by NextStep", supported match reasons, and **Apply** / **View listing** labels.
- Clicks an action to reach the employer listing through `/r/apply/{id}` (tracked redirect).
- Is prompted to sign in only for persistence features such as saving jobs, alerts, applications, and guided modes.

## 2) Registered Job Seeker

- Signs up with email/password (optionally adding top skills and a location) or Google when configured.
- Uses guided modes (`explore`, `match`, `advance`) on the search page; these require an account.
- Edits basic profile fields on the dashboard (role, experience, education, skills, primary location, goals, LinkedIn URL).
- Uploads a PDF/DOCX/TXT CV (max 2 MB) from the Profile tab, reviews/edits extracted fields, selects evidence items, and applies them to profile/evidence; the upload is processed in memory and not stored.
- Reviews market fit, recommendations, saved roles, application tracker (kanban-style stages), activity feed, momentum chart, and in-app notifications with mark-read/mark-all-read controls (draft TODO-F03 branch pending deploy).
- Creates job alerts (name, query, frequency, delivery methods), pauses/resumes them, and receives in-app matches from the 15-minute timer; email is sent only when SMTP is configured and includes a signed unsubscribe link (draft TODO-F03 branch pending deploy). Previews the current query, filters and frequency before saving to see the match count and top results, with an empty-state explanation when nothing matches (draft TODO-F04 branch stacked on TODO-F03, pending deploy). WhatsApp alerts remain unavailable.
- Uses Professional-plan skills gap scan and career pathways (and AI career advice when an LLM provider is configured).
- Requests password reset (requires operator SMTP configuration for actual mail delivery).

## 3) Returning User

- Re-authenticates; `frontend/js/session.js` refreshes an expired access token with the refresh cookie.
- Updates application stages, saves/removes roles, adjusts profile, or checks new recommendations/notifications.
- Can sign out from the homepage, dashboard, or account menu (clears local session and calls `/api/auth/logout`).

## 4) Admin / Operator

- Signs in with a verified admin account provisioned by the operator.
- Uses `admin.html` for coverage/source/run state, maintenance and ingestion controls, dedup/taxonomy/moderation, analytics, users/billing, and audit logs.
- Uses `management.html` for the company, vacancy, role, skills/qualification, and labour-market directory with access controls.
- Ingestion, normalization, embeddings, analytics, ranking, and drift run through CLI/systemd timers defined in `deploy/systemd/`.
- Reviews beta signups and aggregate beta metrics/roster/activity in `beta-admin.html`.

## Not part of the current journey yet

- LinkedIn sync, calendar reminders, WhatsApp job alerts, automated beta reward emails/messages, and OCR for scanned CVs.
- Assessment tests, employer ranking/shortlist UI, candidate evidence UI, and the old Career Insights page.
