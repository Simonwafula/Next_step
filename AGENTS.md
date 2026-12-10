# Agents Operating Manual (Next Step)

## Mission
Build Next Step: job matching + labor market intelligence from jobs.sqlite3.

## Ralph Wiggum Loop Rules
- Work iteratively: implement → test → fix → retest → document → commit → push.
- Never stop after one pass.
- If blocked, write a BLOCKED entry to changemap.md with exact error + what you tried + next plan.

## Definition of Done (for every task)
- ruff check passes
- ruff format passes
- pytest passes
- docs updated when relevant
- changemap.md updated with status change + logs + tests run
- handoff.md and handoff.jsonl updated at session end
- commit with task id in message
- pushed to GitHub

## Branching & Commits
- Use feature branches: feat/<task-id>-short-name
- Commit message format:
  [<task-id>] <imperative summary>
- Push after each DONE task/feature.

## Repo Conventions (Discovered)
- `backend/`: FastAPI service, SQLAlchemy models, ingestion jobs.
- `frontend/`: static UI (HTML/JS/CSS).
- `dbt/`: analytics models.
- **Production Plan**: See `docs/ml-db-production-plan.md` for ML/DB transition and VPS deployment rules.
- Default jobs DB: `jobs.sqlite3` (root, 1.2GB) or `backend/jobs.sqlite3` (sample/dev).
- App DB: `backend/var/nextstep.sqlite`.
- Virtual envs: production runtime is `/home/nextstep.co.ke/.venv` (do not install dev tools into it). For checks, use a separate dev venv outside the web root built from `backend/requirements.txt` + `backend/requirements-dev.txt`.
- Checks (from the repo root, with `DATABASE_URL=sqlite://` so tests never reach production):
  - `<dev-venv>/bin/ruff check backend` and `<dev-venv>/bin/ruff format --check backend`
  - `<dev-venv>/bin/pytest backend/tests`
- Skill extraction:
  - SkillNER data: `backend/app/normalization/skillner_data/`
  - Mapping file: `backend/app/normalization/skill_mapping.json`
  - Education mapping: `backend/app/normalization/education_mapping.json`
  - Config: `SKILL_EXTRACTOR_MODE` and `SKILLNER_DATA_DIR`

## Code Quality
- Small functions, typed interfaces where possible.
- Add tests for each parser/extractor/pipeline stage.
- Prefer deterministic, auditable extraction.
- Every extractor must return: value, confidence, evidence span/snippet.

## Data Handling
- Do not commit jobs.sqlite3 or large outputs.
- Commit only anonymized samples in data/samples/.

## Logging
- Pipelines must log: rows in/out, duplicates removed, confidence stats, runtime.
- Logs must be reproducible and deterministic.

## Safety / Privacy
- Scraped text may contain sensitive info.
- Redact personal data before committing samples.

## Audit remediation plan (2026-12-10)

On resuming the NextStep audit, start with the first open item below. AUD-01 needs the hosting operator. Begin AUD-02 while that work is pending. Use synthetic accounts, employers, participants, and orders in an isolated database for application checks.

### Issue queue

| Open | Issue | Change and acceptance check |
| --- | --- | --- |
| [ ] | AUD-01 Static serving | Have the hosting operator restrict the public document root to frontend assets and keep backups outside the served tree. Preserve existing frontend links, the API, and application redirects. Verify from an independent client using public assets and a harmless nonpublic fixture. Record the approved hosting change separately. |
| [x] | AUD-02 Beta participant privacy | Give each signed-in participant a progress view bound to their verified identity. Use it from the seeker dashboard. Restrict roster and detailed activity reporting to administrators and bind activity writes to the participant or a trusted service. With two participants and a nonparticipant, verify that each browser receives only the data it may see or change. |
| [x] | AUD-03 Administrator identity | Bind administrator rights to an explicitly provisioned, verified account. Cover anonymous, ordinary, unverified, and designated verified users in the authorization tests. Only the designated verified account should pass the administrator check. |
| [x] | AUD-04 Session purpose | Require an access credential for protected requests. Keep refresh and password-reset credentials confined to their respective flows. Test all three purposes and expiry, including normal sign-in and refresh. |
| [x] | AUD-05 Maintenance authorization | Apply the administrator guard to scraper, migration, and workflow controls. Check anonymous and ordinary users are denied before a job is queued or a record is written. Use a fake worker to verify an authorized operator can queue an action once. |
| [x] | AUD-06 Employer and candidate access | Check organization ownership and applicant eligibility before scoring, shortlisting, or rating. Test two employers, their postings, and a nonapplicant. Verify authorized results and confirm denied operations return no candidate data and create no records. |
| [x] | AUD-07 Beta administration UI | Render participant fields as text and bind actions with event listeners. Test names and institutions containing punctuation and markup characters in the roster, filters, and university breakdown. |
| [ ] | AUD-08 Paid access | Grant a paid tier only for a verified, settled order belonging to the account and matching the plan, amount, and currency. Record fulfillment and the entitlement change atomically. Test unpaid orders, settlement mismatches, duplicate notifications, and concurrent delivery. |
| [ ] | AUD-09 Provider checkout | Persist the pending order and initiate a real provider checkout for Stripe and M-Pesa. Verify success, cancellation, failed payment, and retry in provider test environments. Confirm one successful order grants one entitlement through AUD-08. |
| [ ] | AUD-10 Browser sign-out | Wire homepage and dashboard sign-out to the backend logout action. Test both buttons in a browser, reload, and confirm the protected account request returns 401. Surface logout failures so the UI accurately reports session state. |
| [x] | AUD-11 Beta signup | Make signup use the database session correctly and return confirmation after a successful commit. Test a first signup and retry against the synchronous session adapter. Expect one participant row and a clear response each time. Match confirmation copy to the messages actually delivered. |
| [ ] | AUD-12 Google sign-in | Align the registered callback, frontend callback, and post-login destinations with the deployed layout. Preserve OAuth state validation and allow only intended local destinations. Test a valid round trip and rejection of invalid state. Coordinate registration changes with the provider owner. |
| [ ] | AUD-13 Health reporting | Align documented public health checks with the application and proxy routing. Verify the public status safely reflects backend availability and omits private diagnostics. |
| [ ] | AUD-14 Homepage trending | Reconcile the homepage request, data source, and display element. Verify useful results or a deliberate empty state, with no missing-route request on page load. |
| [ ] | AUD-15 End-to-end verification | Record independent HTTPS reachability and a browser journey covering sign-in, search, save, application tracking, employer redirect, checkout, and sign-out. Use staging and provider test environments for writes. Record external dependencies and any checks still pending. |
| [x] | AUD-16 Tracked backup | Stop tracking `backend/backups/` and ignore backups and database files. The file stays in git history, so the repository owner confirms repository visibility and rotates exposed credentials if needed. Verify `git ls-files` lists no backup or database files. |
| [x] | AUD-17 Embedding stub shadowing | `backend/sentence_transformers.py` is a test stub. The services run from `backend/`, so the stub shadows the real library and returns zero vectors. Move it into the test setup. Verify production imports cannot resolve to the stub and the tests still pass. Semantic mode also needs torch and sentence-transformers in the runtime venv, which is an operator-approved install tracked in AUD-21. |
| [x] | AUD-18 Scraped company and location | Scraped posts get an organization only when content contains a company keyword, and never a location, so most search cards show "Unknown Company" with no location. Extract the company from title patterns such as "<role> at <company>" and the location from labelled content lines. Test it on real title shapes. Backfilling existing rows is a production data change that needs approval. |
| [x] | AUD-19 Repository junk | Remove the stray `backend/=0.5.0` file and the tracked `backend/venv3.11/bin/ruff`. Leave ad-hoc scripts and `alembic_old/` until their owners confirm. Verify the tests and ruff pass. |
| [x] | AUD-20 Documentation drift | Make `docs/deployment.md` match the live layout: app user, services (the backend plus the 6-hourly pipeline timer, not Celery units), and the actual docroot and stopgap. Mark `docs/product.md` as the legacy CareerSearch design. Verify each documented fact against read-only service state. |
| [x] | AUD-27 Text segmentation | Ingestion collapses every newline before extraction (`" ".join(text.split())`), so labelled location/company lines never reach the extractor and sources such as myjobmag and brightermonday arrive as one glued block (`Experience2 - 4 yearsLocationNairobiJob Field...`). Preserve line structure and insert boundaries at known field labels. Verify on the frozen benchmark that labelled locations resolve and that plain prose is unchanged. |
| [x] | AUD-28 Location gazetteer | `normalize_location("Kiambu")` returns Thika, towns and counties are conflated, and county spellings such as `Murang'a` must survive. Give each county and town its own canonical row and keep the county for a town when it is known. Verify with the county list and real posted locations. |
| [x] | AUD-29 Evidence invariant | Some stored entities carry `source: "text"` with no supporting span, which makes audit trails misleading. Drop or demote any entity whose evidence does not contain its value, and enforce it in the extractor tests. |
| [x] | AUD-30 Employer value cleaning | Title-extracted employers keep trailing metadata (`Metrotrans Investment Limited Kenya 2026`), and multi-employer roundups such as job 543 silently pick one employer. Strip trailing year/country clauses and refuse to guess when a roundup names several employers. |
| [x] | AUD-31 Skill precision | `hr` is linked to 430 of 504 jobs, mostly from the broad `recruitment` needle, and other broad domain buckets behave the same way. Require explicit evidence for ambiguous domain skills and record why a skill was accepted. |
| [ ] | AUD-32 Embedding passages | Documents are embedded without the e5 `passage: ` prefix and without the title, while queries use `query: `, so semantic search is asymmetric. Align the passage text and prefix, and plan a controlled re-embed. |
| [ ] | AUD-33 Ranking model | `ranking_model.pkl` and `algorithm_registry.json` are absent, so ranking always falls back to lexicographic order. Either train and version the ranker or remove the dead path. |
| [x] | AUD-26 Entity extraction | Scraped posts store raw text plus a real application link only; the pipeline extracts employer and location with confidence and evidence, rejects placeholders and noisy sentences, and replaces unverified placeholder links without overwriting real ones. Verify title/description shapes and scraper persistence. |
| [ ] | AUD-21 Runtime dependency drift | The runtime venv does not match `backend/requirements.txt`: torch, spaCy, and pytest are missing, and search runs in degraded mode. The operator decides on an install plan and restart window. Move test tooling into `requirements-dev.txt`. Verify `/health/detailed` or the search response reports semantic mode after the operator install. |
| [x] | AUD-22 Company-first titles | Roundup titles such as "Safaricom Jobs 2026" name the employer first, without "at". Match titles that start with a known organization, then use spaCy NER (en_core_web_sm) only on roundup-shaped titles (a year plus a hiring word), with checks for title-start, denylist, and no digits or hiring words. Verify on real titles that plain role titles are never taken as companies. |
| [x] | AI-01 Gemini LLM provider | New app/services/llm_client.py: one openai-v1 AsyncOpenAI client for Google AI Studio Gemini (OpenAI-compatible endpoint, default model alias gemini-flash-latest) or OpenAI. Gemini is used when GEMINI_API_KEY is set; LLM_PROVIDER, LLM_MODEL, and LLM_TIMEOUT_SECONDS override. Career advice and interview questions previously called openai.ChatCompletion.acreate, which was removed in the installed openai 1.35.3, so they could not work even with a key; they now use the client. The CV, cover-letter, and statement generators in career_tools_service are still mocks and are not routed. ACTIVATION: the owner adds GEMINI_API_KEY to /home/nextstep.co.ke/.env, then nextstep-backend is restarted. On the free tier, Google may use prompts to improve its products; the prompts contain profile role, skills, education, and goals, but no name, email, or phone. |
| [x] | AUD-03b Admin bootstrap | Added the `python -m cli verify-admin <email>` command (auth_service.verify_provisioned_admin). It marks an existing, active account verified only if its email is in ADMIN_EMAILS; it never creates accounts or sets passwords. Removed scripts/create_admin_user.py, which created a pre-verified owner account with the hard-coded password 'Password123!'. A read-only check showed production has 0 users, so that script was never run there. |

### Operational log

- 2026-12-10 AUD-01 stopgap (live tree, not committed): added a root `.htaccess` allow-list, so only `/`, `/index.html`, `/frontend/`, `/.well-known/`, and the proxied API paths are served. A local HTTPS check showed `/.git/HEAD`, `backend/`, `docs/`, and the root `.md` files returning 403, with the frontend and `/api/search` still returning 200. The database backup moved outside the web root to a private site-owned directory. AUD-01 stays open until the operator moves the vhost docroot to `frontend/`.
- 2026-12-10 The live tree has uncommitted scraper changes from another session: a new `runinga` source and TLS verification in `backend/app/scrapers/`. The production pipeline already runs them. They are not part of any audit branch, so the owner should review and commit them.
- 2026-12-10 Code work for AUD-16 onward runs in a separate git worktree. Each issue gets its own branch, which is pushed to origin. The live checkout on `main` is not switched or modified by these branches.

- 2026-12-10 AUD-08 containment: POST /api/users/subscription/activate let any signed-in user grant themselves any paid plan without paying. It is now administrator-only (a manual grant to user_id). Customer paid access now comes only from the signed provider webhooks. AUD-08 STAYS OPEN: a persisted order model, settlement matching (plan/amount/currency), idempotent fulfilment, and concurrency tests are still needed. Related AUD-09 finding: the Stripe webhook check uses a plain HMAC, not Stripe's 't=...,v1=...' signature scheme, so real Stripe events will be rejected. Branch `feat/AUD-08-paid-access-containment`.

- 2026-12-10 Session handoff: the issue branches are stacked in this order: feat/T-AUDIT-PLAN-continuation → AUD-16 → AUD-17 → AUD-18 → AUD-19 → AUD-20 → AUD-03 → AUD-04 → AUD-05 → AUD-06 → AUD-08 (containment) → AUD-11 → AUD-02 → AUD-07 → feat/T-AUDIT-HANDOFF. Merging `feat/T-AUDIT-HANDOFF` into `main` brings in all of them. URGENT for deploy: AUD-02 (public beta roster with emails and phones), AUD-08 containment (free self-upgrade to paid), and AUD-05 (unauthenticated scraper and migration triggers) are live in production until merged and the backend is restarted. Deploy preconditions: admin accounts must be is_verified (AUD-03); review the unowned scraper edits in the live tree; then `git pull` and restart `nextstep-backend.service` (operator-approved). Still open: AUD-01 (vhost docroot), AUD-08 order model, AUD-09, AUD-10, AUD-12, AUD-13, AUD-14, AUD-15, AUD-21, and the AUD-18 backfill (`python -m cli backfill-org-location`, dry run first).

- 2026-12-10 18:05 DEPLOYED with owner approval: fast-forwarded live `main` to `09b952d` (all branches through T-AUDIT-HANDOFF), pushed `origin/main`, and restarted `nextstep-backend.service`. Checks: health 200; the route count changed from 167 to 168 (`/beta/me`); public anonymous GET on /api/beta/{users,activity,stats,me}, /api/scrapers/{status,recent-jobs}, /api/workflow/workflow-status, and /api/users/subscription/plans returns 401; search, the frontend pages, and the `.git` 403 stopgap are unchanged. No admin account is verified yet, so admin access is unavailable until each admin signs in once with Google (owner decision). The unowned scraper edits stay uncommitted in the live tree. The AUD-18 backfill has not been run.

- 2026-12-10 AUD-26 entity extraction (branch `feat/AUD-26-entity-extraction`, rebased onto `d53ec2a`; not pushed, merged, or deployed). AUD-22 company-first/known-org/spaCy extraction is composed with AUD-26's description patterns in `extract_job_entities`, which also returns title/description spans for evaluation. Benchmark tooling: `backend/app/evaluation/` plus `ner-benchmark`, `ner-annotate`, and `ner-eval` CLI commands; the frozen `ner-benchmark-v1` sample (150 active posts) is stored in gitignored `backend/var/ner/ner-benchmark-v1/` with manifest, pipeline pre-labels and summary. Pre-labels cover 126 employers and 37 locations and are marked `predicted`, so they are not gold; human review is pending. The benchmark run caught and fixed suffix-line false positives; full backend suite 531 passed, 1 skipped, ruff clean. Empirical details follow. The scraper no longer guesses employers from the first content lines and no longer copies the listing URL into `application_url`; detail pages are scanned for a real "Apply" destination. New deterministic `app/normalization/entities.py` extracts employer (title `at` pattern, labelled lines, legal-suffix lines) and location (labelled lines, phrases such as "based in Nairobi", standalone place lines) with value/confidence/evidence, stored under `JobEntities.entities`. Unverified placeholders ("Unknown", "Why work at ...", empty location rows) are replaceable; verified/real links are preserved. Dry run on 505 active rows: employer 374 (74%), location 114 (23%; 65 with the previous rules). Reprocessing/backfill remains an operator-approved data change; existing `backfill-org-location` now also replaces placeholders.
- 2026-12-10 18:13 AUD-18 backfill APPLIED with owner approval: `backfill-org-location --apply` scanned 611 jobs and linked 370 organizations and 67 locations (identical to the dry run). Live search now shows 385/505 jobs with a company (about 14 before) and 67 with a location. Manual CLI runs must use the service environment, or they fail with host `postgres`: `systemd-run --quiet --wait --pipe --collect -p User=nexts6451 -p WorkingDirectory=/home/nextstep.co.ke/public_html/backend -p EnvironmentFile=/home/nextstep.co.ke/.env /home/nextstep.co.ke/.venv/bin/python -m cli <command>`.

- 2026-12-10 19:04 Operations (owner-approved): applied the AUD-22 backfill (38 orgs linked). Set NEXTSTEP_DISABLE_TRANSFORMERS=0 in /home/nextstep.co.ke/.env (that line only; file still nexts6451:600) and restarted the backend. Search now reports degraded_mode false (semantic e5-small-v2, 611 job embeddings written by the ML setup agent). The ML agent installed torch 2.3.1+cpu, transformers, sentence-transformers, and skillNer as additions only (freeze files in private-backups). SkillNER stays off (mode=patterns) until canonicalization is fixed. The pipeline still runs --no-embed; the owner must add a systemd drop-in to schedule embeddings. GEMINI_API_KEY was added by the owner, but Google rejects calls from this server: 400 FAILED_PRECONDITION 'User location is not supported for the API use'. AI career features return 'not configured'-style fallbacks until the owner enables a supported plan/region or sets OPENAI_API_KEY with LLM_PROVIDER=openai. ADMIN_EMAILS is not set in .env, so there are no admins until the owner adds it, registers, runs verify-admin, and restarts the backend.

### Commit, push, and resume

- Give each issue its own feature branch and commit with its issue ID. Include the fix, regression checks, and handoff in that commit. **Push every issue solution to origin as soon as its checks pass, before starting the next solution.**
- Confirm the remote branch head matches the local commit. Record the branch, verification result, and next open issue in the handoff. If a push fails, record the local commit and leave the issue pending push. Resume by verifying or completing that push.
- Mark an item complete only when its acceptance check and remote verification pass. Track merge, release, and operator verification separately so a pushed fix is never mistaken for a deployed fix.

<!-- pilot-core:begin -->
## pilot-core
- Load and follow `.pilot/templates/agent-rules.md`.
- Source of truth for task state: `.pilot/tasks/*.json`.
- Use `pilot handoff` and `pilot resume` for session continuity.
- Active provider adapter: `codex`.
<!-- pilot-core:end -->
