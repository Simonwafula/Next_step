# Feature specifications and acceptance cases

Use the [master task register](../PLAN.md) for status, priority and sequencing. These specifications retain the original TODO-F01 through TODO-F12 identifiers from the [feature review](feature-review.md).

## Profile and alerts

### TODO-F01 — CV upload and structured import into profile/evidence
- **Status (2026-12-27):** **Deployed in OPS-27** (`a3b4345`). Signed-in `POST /api/users/cv/preview` and `POST /api/users/cv/apply` plus a dashboard Profile tab "Import your CV" panel. PDF/DOCX/TXT files up to 2 MB are extracted in memory (no raw file or text stored), parsed deterministically, shown for editing/selection before any write, and applied idempotently to `UserProfile` + deduplicated `CandidateEvidence` with `VerificationProvenance`. Scanned/encrypted PDFs and malformed/oversized files fail cleanly. Tests: `backend/tests/test_cv_import.py` (10 tests). Remaining limitation: no OCR/scanned-PDF support and heuristic parsing; see `docs/feature-review.md` row 15.
- **Legacy claim:** "Resume import (PDF/Doc) with structured profile extraction" and the CV/CV builder claims in old guides.
- **Verdict:** **Adopted first.** Highest-value missing seeker feature; it feeds profile, matching, skills-gap scan, and the existing `CandidateEvidence` model/endpoints.
- **Why now:** Previously there was no CV upload at all. `POST /api/users/evidence/ingest-cv` only re-reads `cv_data`, which no UI writes. A CV import is self-contained and does not need OAuth.
- **Scope:**
  - Upload endpoint with strict file type/size limits (PDF/DOCX/TXT), text extraction, and safe temporary handling; no storing raw files publicly.
  - Parse skills, education, experience, and evidence items; return a review payload before writing.
  - Authenticated review UI on the dashboard/profile that lets the user accept/edit extracted fields.
  - Write into `UserProfile` and/or `CandidateEvidence` with provenance, confidence, and source span where available.
  - Keep parsing deterministic first; LLM enrichment optional and feature-gated.
- **Acceptance:** seeded sample CVs extract expected skills/education/evidence; malformed/oversized files fail cleanly; accepted review updates profile and evidence idempotently; tests cover extraction and endpoint auth/privacy.
- **Dependencies:** existing `UserProfile`, `CandidateEvidence`, `candidate_evidence_service`; decide which fields are free vs Professional.

### TODO-F02 — Complete profile editing fields and consistency
- **Legacy claim:** "Auth & profiles (registration, login, profile management)" and premium "career profile" expectations.
- **Verdict:** **Adopt.** Small, low-risk, improves matching and AI advice immediately.
- **Scope:**
  - Expose phone number, portfolio URL, certifications, salary expectations, and multiple preferred locations in the dashboard form (API already stores several of these).
  - Align experience-level choices with canonical seniority values used in matching/ranking.
  - Validate LinkedIn/portfolio URLs and show clear save errors.
- **Acceptance:** every form field round-trips through `GET/PUT /api/auth/profile`; profile completeness reflects new fields; tests cover the UI contract and backend validation.

### TODO-F03 — Real job-alert delivery and in-app notification center
- **Status (2026-12-29):** **Implemented on local branch `feat/TODO-F03-alert-delivery`; pending push, merge and deploy.** Shared `services/job_alert_service.py` runs from the legacy Celery task and the new `python -m cli job-alerts` command, scheduled every 15 minutes by `nextstep-job-alerts.timer` under the existing wrapper/lock. Matching uses the saved-search filters; a `job_alert_delivery` ledger with a unique `(alert_id, job_post_id)` index makes reruns idempotent. Frequency windows are immediate 1h, daily 24h and weekly 168h. Each delivery creates one in-app `UserNotification` and records honest per-channel status (`in_app` sent; `email` sent/failed/not_configured/no_recipient). Email uses `SMTP_USER`/`SMTP_PASSWORD` and includes a signed unsubscribe link that pauses the alert; users can also pause/resume from the homepage. The dashboard notification center lists notifications with unread styling, per-item mark-read, mark-all-read and delivery status. WhatsApp alert delivery remains out of scope and is rejected for new alerts (legacy WhatsApp rows report `not_configured` when Twilio is absent). Migration `e1f2a3b4c5d6` adds the ledger; the deploy step must run `alembic -c backend/alembic.ini upgrade heads` and install/enable the timer. Tests: `backend/tests/test_job_alert_delivery.py` (11 tests) and `test_job_alert_hooks.py`.
- **Legacy claim:** "Job alerts (notification system)", "email/WhatsApp alerts", and "priority alerts".
- **Verdict:** **Adopt (email/in-app first).** Alert CRUD already exists, so users create alerts that currently never send.
- **Scope:**
  - Move the existing alert-matching logic out of the Celery-only entry point into a CLI callable that runs under the current systemd timer/wrapper model.
  - Generate `UserNotification` rows for matching new jobs; mark alerted jobs so reruns do not duplicate.
  - Add dashboard notification center UI with mark-read / mark-all-read.
  - Send email when `SMTP_*` is configured; if not configured, keep in-app only and record delivery status honestly.
  - Add frequency handling and a safe unsubscribe/pause path.
- **Acceptance:** a test timer run after new matching jobs creates one notification and sends at most one email per alert/job/frequency; reruns are idempotent; paused/deleted alerts stop; dashboard read-state API/UI works; deployment docs list the new timer if added.
- **Dependencies:** `JobAlert`, `UserNotification`, `SearchHistory`, existing email helper, systemd timer conventions. WhatsApp delivery stays out of scope until credentials/budget are approved.

### TODO-F04 — Saved-search preview before creating an alert
- **Status (2026-12-30):** **Implemented on local branch `feat/TODO-F04-alert-preview` (stacked on `feat/TODO-F03-alert-delivery`); pending push, merge and deploy.** `POST /api/users/job-alerts/preview` requires a signed-in user and calls the same shared `match_alert_jobs` search/filter/recency/paging rules as delivery, returning the match count, top five results, frequency window and an explanation when empty (`no_matches`, `outside_window`, or `high_confidence_only`) without inserting any alert, notification, ledger or processing-log row. The homepage alert form adds a **Preview matches** button that sends the current query, search filters and frequency and renders results with escaped text and safe links. Tests: `backend/tests/test_job_alert_preview.py` (5 tests) and the preview flow in `backend/tests/seeker_flows.cjs`.
- **Legacy claim:** deferred MVP idea in `docs/crucible-12-rounds.md` ("preview matching jobs before saving alert").
- **Verdict:** **Adopt once F03 works** (or alongside it). Reduces low-quality/empty alerts and sets frequency expectations.
- **Scope:** add a "Preview matches" call on the alert form showing count and top results for the current query/filters without saving.
- **Acceptance:** preview uses the same matching rules as delivery; no DB row created on preview; empty state explains why nothing matches.

## Tracking and career insights

### TODO-F05 — Application tracker follow-ups and lightweight calendar export
- **Legacy claim:** "Google/Outlook calendar integration", interview reminders, and saved application details.
- **Verdict:** **Adopt the lightweight version; defer full OAuth calendar sync.** Full Google/Microsoft OAuth is heavy maintenance for a small gain; `.ics` + reminders capture most value.
- **Scope:**
  - Expose existing application fields in the tracker: notes, interview dates, feedback, salary offered.
  - Generate an `.ics` download per interview/application deadline.
  - Add dashboard follow-up due hints based on `applied_at`/interview dates.
  - Optional email reminder via the F03 email path.
- **Acceptance:** editing details persists and reloads; `.ics` parses as valid calendar data; reminder logic is deterministic and test-covered; no OAuth credentials required.
- **Dependencies:** `JobApplication` fields, F03 email/delivery infrastructure.

### TODO-F06 — Interview prep for tracked applications (selective AI career tools)
- **Legacy claim:** "AI Interview Prep", "Salary Negotiation Tips", and general "career tools" in old guides/beta copy.
- **Verdict:** **Adopt selectively (interview prep + negotiation guidance); keep CV builder/cover-letter generation deferred.** The existing `llm_client` and `generate_interview_questions` give a short path, while generic CV/cover-letter generation is crowded and quality-sensitive.
- **Scope:**
  - Route + UI to generate role/company-specific interview questions and preparation tips for a saved application or target role.
  - Include salary negotiation guidance grounded in stored salary data/career-pathway context where available.
  - Professional plan gating aligned with existing paywall; rate/size limits; clear fallback when no LLM provider is configured.
  - Save generated answers/notes against the application only when the user asks.
- **Acceptance:** tests mock the LLM provider and verify gating, prompt inputs (no unneeded personal data), fallback message, and stored note ownership; a real provider smoke check remains an operator verification item.
- **Dependencies:** `llm_client`, `JobApplication`, `subscription_service`, application-owned authorization rules.

### TODO-F07 — Role insights page from the existing Career Insights API
- **Legacy claim:** old user guide's "Career Insights" page with skills chart, education chart, salary range, and top employers.
- **Verdict:** **Adopt as a read-only role insights view; avoid rebuilding the old standalone marketing page.** `/api/career-insights/{title}/*` and tests already exist, and users currently cannot reach them.
- **Scope:**
  - Add a role insights section/panel linked from job detail or career pathways using existing summary/skills/education/experience/visualization endpoints.
  - Show data provenance and minimum-sample warnings; hide charts with insufficient evidence.
  - Keep response handling sanitized and mobile-usable.
- **Acceptance:** a role with data renders all supported sections; sparse roles show explicit empty/low-confidence states; no duplicate data pipeline is created.

### TODO-F08 — Saved-role and application feedback loop in the tracker
- **Legacy claim:** "application tracker UX", interview reminders, and "rejection reasons" from the DS product contract/feedback routes.
- **Verdict:** **Adopt a small structured feedback capture.** `GET /api/users/applications/{id}/feedback` exists; using outcome feedback improves matching and evaluation data.
- **Scope:** let users record outcome/rejection reason and notes after an application; surface simple follow-up nudges; keep it optional and private.
- **Acceptance:** feedback saves/loads per owned application; users cannot read another user's feedback; UI sends no duplicate submissions.

## Assessments, employers and data quality

### TODO-F09 — Seeker-side assessments and verification badges
- **Legacy claim:** assessment/verification trust layer and "verified skills" positioning.
- **Verdict:** **Defer UI until an employer pilot wants verified candidates**, but keep the existing backend healthy. It is a differentiator only if employers consume it.
- **Scope when picked up:** entry point from skills-gap scan/pathways for Professional users, clear score/percentile provenance, retake rules, and candidate control over sharing.

### TODO-F10 — Minimal employer/recruiter portal (admin-provisioned)
- **Legacy claim:** "Employer accounts and verified recruiter tools", shortlist/rating backend, ATS integration.
- **Verdict:** **Defer full ATS integrations; adopt a minimal portal after core seeker loop is solid.** The employer APIs and org/applicant authorization already exist; there is no way for an employer to use them.
- **Scope when picked up:** admin-only provisioning of EmployerAccount/EmployerUser, employer login view for owned jobs, applicants, shortlists, and ratings. Do not restore the broken `later_features` ATS module; add connectors later one at a time.

### TODO-F11 — Data quality operations and source health UX
- **Legacy claims:** source health monitoring/auto-disable, data quality scoring with a manual review queue, government PDF OCR.
- **Verdict:** **Adopt source health/review improvements incrementally (ops-focused); keep OCR as a separate source-specific project.** Admin already exposes sources, ingestions, dedup, and moderation, so improve the existing surfaces rather than build a new system.
- **Scope:** clear health/failure thresholds with alerts; review queue filters for low-confidence entities/skills; OCR only if a prioritized government source requires it.

### TODO-F12 — Geo-aware search polish (commute/county salary insights)
- **Legacy claim:** geo-aware search with commute filters and county-level salary insights.
- **Verdict:** **Small search enhancement later.** Basic location/county filters and salary estimation exist; add only if users ask for commute constraints or county-level pay views, and only where sample sizes support it.

## Evaluated and not adopted for now

| Aspiration | Verdict | Reason |
| --- | --- | --- |
| Full LinkedIn OAuth import/sync | **Defer / drop OAuth for now** | A stored URL plus F01 CV import covers most value; OAuth adds app review, token refresh, and privacy burden. |
| Google/Outlook calendar OAuth | **Drop; use F05 `.ics` + reminders** | Two provider integrations for little incremental value over calendar files. |
| WhatsApp alerts/bot as a primary channel | **Defer out of user-facing promises** | Needs Twilio budget/credentials, public webhook routing, templating, and compliance; email/in-app alerts should prove retention first. |
| AI CV builder / standalone cover-letter generator | **Defer** | Crowded by general tools, quality/hallucination risk; selective interview prep and profile-grounded advice (F06) are higher leverage. |
| Public API keys for partners | **Drop for now** | No demonstrated partner demand; adds auth/quota/abuse surface. |
| Full B2B university/employer LMI report product | **Defer** | Existing report APIs can wait until core seeker retention and data coverage improve. |
| Old `later_features` ATS module | **Do not restore as-is** | Code is stale/broken outside the import path; rebuild narrowly if F10 is validated. |
| Priority-paid alerts tier | **Do not promise yet** | Only meaningful after F03 delivery exists; then measure whether faster cadence is actually valued. |
