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
| [x] | AUD-08 Paid access | Grant a paid tier only for a verified, settled order belonging to the account and matching the plan, amount, and currency. Record fulfillment and the entitlement change atomically. Test unpaid orders, settlement mismatches, duplicate notifications, and concurrent delivery. |
| [ ] | AUD-09 Provider checkout | Persist the pending order and initiate a real provider checkout for Stripe and M-Pesa. Verify success, cancellation, failed payment, and retry in provider test environments. Confirm one successful order grants one entitlement through AUD-08. |
| [x] | AUD-10 Browser sign-out | Wire homepage and dashboard sign-out to the backend logout action. Test both buttons in a browser, reload, and confirm the protected account request returns 401. Surface logout failures so the UI accurately reports session state. |
| [x] | AUD-11 Beta signup | Make signup use the database session correctly and return confirmation after a successful commit. Test a first signup and retry against the synchronous session adapter. Expect one participant row and a clear response each time. Match confirmation copy to the messages actually delivered. |
| [x] | AUD-12 Google sign-in | Align the registered callback, frontend callback, and post-login destinations with the deployed layout. Preserve OAuth state validation and allow only intended local destinations. Test a valid round trip and rejection of invalid state. Coordinate registration changes with the provider owner. |
| [x] | AUD-13 Health reporting | Align documented public health checks with the application and proxy routing. Verify the public status safely reflects backend availability and omits private diagnostics. |
| [x] | AUD-14 Homepage trending | Reconcile the homepage request, data source, and display element. Verify useful results or a deliberate empty state, with no missing-route request on page load. |
| [ ] | AUD-15 End-to-end verification | Record independent HTTPS reachability and a browser journey covering sign-in, search, save, application tracking, employer redirect, checkout, and sign-out. Use staging and provider test environments for writes. Record external dependencies and any checks still pending. |
| [x] | AUD-16 Tracked backup | Stop tracking `backend/backups/` and ignore backups and database files. The file stays in git history, so the repository owner confirms repository visibility and rotates exposed credentials if needed. Verify `git ls-files` lists no backup or database files. |
| [x] | AUD-17 Embedding stub shadowing | `backend/sentence_transformers.py` is a test stub. The services run from `backend/`, so the stub shadows the real library and returns zero vectors. Move it into the test setup. Verify production imports cannot resolve to the stub and the tests still pass. Semantic mode also needs torch and sentence-transformers in the runtime venv, which is an operator-approved install tracked in AUD-21. |
| [x] | AUD-18 Scraped company and location | Scraped posts get an organization only when content contains a company keyword, and never a location, so most search cards show "Unknown Company" with no location. Extract the company from title patterns such as "<role> at <company>" and the location from labelled content lines. Test it on real title shapes. Backfilling existing rows is a production data change that needs approval. |
| [x] | AUD-19 Repository junk | Remove the stray `backend/=0.5.0` file and the tracked `backend/venv3.11/bin/ruff`. Leave ad-hoc scripts and `alembic_old/` until their owners confirm. Verify the tests and ruff pass. |
| [x] | AUD-20 Documentation drift | Make `docs/deployment.md` match the live layout: app user, services (the backend plus the 6-hourly pipeline timer, not Celery units), and the actual docroot and stopgap. Mark `docs/product.md` as the legacy CareerSearch design. Verify each documented fact against read-only service state. |
| [ ] | AUD-21 Runtime dependency drift | The runtime venv does not match `backend/requirements.txt`: torch, spaCy, and pytest are missing, and search runs in degraded mode. The operator decides on an install plan and restart window. Move test tooling into `requirements-dev.txt`. Verify `/health/detailed` or the search response reports semantic mode after the operator install. |
| [x] | AUD-22 Company-first titles | Roundup titles such as "Safaricom Jobs 2026" name the employer first, without "at". Match titles that start with a known organization, then use spaCy NER (en_core_web_sm) only on roundup-shaped titles (a year plus a hiring word), with checks for title-start, denylist, and no digits or hiring words. Verify on real titles that plain role titles are never taken as companies. |
| [x] | AI-01 Gemini LLM provider | New app/services/llm_client.py: one openai-v1 AsyncOpenAI client for Google AI Studio Gemini (OpenAI-compatible endpoint, default model alias gemini-flash-latest) or OpenAI. Gemini is used when GEMINI_API_KEY is set; LLM_PROVIDER, LLM_MODEL, and LLM_TIMEOUT_SECONDS override. Career advice and interview questions previously called openai.ChatCompletion.acreate, which was removed in the installed openai 1.35.3, so they could not work even with a key; they now use the client. The CV, cover-letter, and statement generators in career_tools_service are still mocks and are not routed. ACTIVATION: the owner adds GEMINI_API_KEY to /home/nextstep.co.ke/.env, then nextstep-backend is restarted. On the free tier, Google may use prompts to improve its products; the prompts contain profile role, skills, education, and goals, but no name, email, or phone. |
| [x] | AUD-03b Admin bootstrap | Added the `python -m cli verify-admin <email>` command (auth_service.verify_provisioned_admin). It marks an existing, active account verified only if its email is in ADMIN_EMAILS; it never creates accounts or sets passwords. Removed scripts/create_admin_user.py, which created a pre-verified owner account with the hard-coded password 'Password123!'. A read-only check showed production has 0 users, so that script was never run there. |
| [x] | AUD-23 Admin session refresh | Access tokens last 30 minutes and the admin page never renewed them, so it showed "Session expired" after 30 minutes. New `frontend/js/session.js` retries a Bearer request once after `POST /api/auth/refresh` (stored refresh token, or the refresh cookie), shares one refresh across concurrent 401s, always sends the newest stored token, and never refreshes unauthenticated requests. `admin.html` loads it before `admin.js`. Verified by `backend/tests/test_admin_session_refresh.py` (Node harness plus a refresh-endpoint check). The seeker dashboard still uses its own request code and can adopt the helper later. |
| [x] | AI-02 Groq fallback | `llm_client` now tries every provider with a key: the primary (`LLM_PROVIDER`, else Gemini, Groq, OpenAI in that order), then the rest as fallbacks. Any failure (network, auth, quota, Gemini's region block, empty answer) moves to the next provider. Groq uses its OpenAI-compatible endpoint, model `GROQ_MODEL` (default `openai/gpt-oss-120b`, 4x token headroom for reasoning). ACTIVATION: the owner adds `GROQ_API_KEY` to `/home/nextstep.co.ke/.env` (and may set `LLM_PROVIDER=groq` to skip the region-blocked Gemini call), then the backend is restarted. The key first shared in chat should be regenerated. |

### Operational log

- 2026-12-10 AUD-01 stopgap (live tree, not committed): added a root `.htaccess` allow-list, so only `/`, `/index.html`, `/frontend/`, `/.well-known/`, and the proxied API paths are served. A local HTTPS check showed `/.git/HEAD`, `backend/`, `docs/`, and the root `.md` files returning 403, with the frontend and `/api/search` still returning 200. The database backup moved outside the web root to a private site-owned directory. AUD-01 stays open until the operator moves the vhost docroot to `frontend/`.
- 2026-12-10 The live tree has uncommitted scraper changes from another session: a new `runinga` source and TLS verification in `backend/app/scrapers/`. The production pipeline already runs them. They are not part of any audit branch, so the owner should review and commit them.
- 2026-12-10 Code work for AUD-16 onward runs in a separate git worktree. Each issue gets its own branch, which is pushed to origin. The live checkout on `main` is not switched or modified by these branches.

- 2026-12-10 AUD-08 containment: POST /api/users/subscription/activate let any signed-in user grant themselves any paid plan without paying. It is now administrator-only (a manual grant to user_id). Customer paid access now comes only from the signed provider webhooks. AUD-08 STAYS OPEN: a persisted order model, settlement matching (plan/amount/currency), idempotent fulfilment, and concurrency tests are still needed. Related AUD-09 finding: the Stripe webhook check uses a plain HMAC, not Stripe's 't=...,v1=...' signature scheme, so real Stripe events will be rejected. Branch `feat/AUD-08-paid-access-containment`.

- 2026-12-10 Session handoff: the issue branches are stacked in this order: feat/T-AUDIT-PLAN-continuation → AUD-16 → AUD-17 → AUD-18 → AUD-19 → AUD-20 → AUD-03 → AUD-04 → AUD-05 → AUD-06 → AUD-08 (containment) → AUD-11 → AUD-02 → AUD-07 → feat/T-AUDIT-HANDOFF. Merging `feat/T-AUDIT-HANDOFF` into `main` brings in all of them. URGENT for deploy: AUD-02 (public beta roster with emails and phones), AUD-08 containment (free self-upgrade to paid), and AUD-05 (unauthenticated scraper and migration triggers) are live in production until merged and the backend is restarted. Deploy preconditions: admin accounts must be is_verified (AUD-03); review the unowned scraper edits in the live tree; then `git pull` and restart `nextstep-backend.service` (operator-approved). Still open: AUD-01 (vhost docroot), AUD-08 order model, AUD-09, AUD-10, AUD-12, AUD-13, AUD-14, AUD-15, AUD-21, and the AUD-18 backfill (`python -m cli backfill-org-location`, dry run first).

- 2026-12-10 18:05 DEPLOYED with owner approval: fast-forwarded live `main` to `09b952d` (all branches through T-AUDIT-HANDOFF), pushed `origin/main`, and restarted `nextstep-backend.service`. Checks: health 200; the route count changed from 167 to 168 (`/beta/me`); public anonymous GET on /api/beta/{users,activity,stats,me}, /api/scrapers/{status,recent-jobs}, /api/workflow/workflow-status, and /api/users/subscription/plans returns 401; search, the frontend pages, and the `.git` 403 stopgap are unchanged. No admin account is verified yet, so admin access is unavailable until each admin signs in once with Google (owner decision). The unowned scraper edits stay uncommitted in the live tree. The AUD-18 backfill has not been run.

- 2026-12-10 18:13 AUD-18 backfill APPLIED with owner approval: `backfill-org-location --apply` scanned 611 jobs and linked 370 organizations and 67 locations (identical to the dry run). Live search now shows 385/505 jobs with a company (about 14 before) and 67 with a location. Manual CLI runs must use the service environment, or they fail with host `postgres`: `systemd-run --quiet --wait --pipe --collect -p User=nexts6451 -p WorkingDirectory=/home/nextstep.co.ke/public_html/backend -p EnvironmentFile=/home/nextstep.co.ke/.env /home/nextstep.co.ke/.venv/bin/python -m cli <command>`.

- 2026-12-10 19:04 Operations (owner-approved): applied the AUD-22 backfill (38 orgs linked). Set NEXTSTEP_DISABLE_TRANSFORMERS=0 in /home/nextstep.co.ke/.env (that line only; file still nexts6451:600) and restarted the backend. Search now reports degraded_mode false (semantic e5-small-v2, 611 job embeddings written by the ML setup agent). The ML agent installed torch 2.3.1+cpu, transformers, sentence-transformers, and skillNer as additions only (freeze files in private-backups). SkillNER stays off (mode=patterns) until canonicalization is fixed. The pipeline still runs --no-embed; the owner must add a systemd drop-in to schedule embeddings. GEMINI_API_KEY was added by the owner, but Google rejects calls from this server: 400 FAILED_PRECONDITION 'User location is not supported for the API use'. AI career features return 'not configured'-style fallbacks until the owner enables a supported plan/region or sets OPENAI_API_KEY with LLM_PROVIDER=openai. ADMIN_EMAILS is not set in .env, so there are no admins until the owner adds it, registers, runs verify-admin, and restarts the backend.

- 2026-12-10 20:45 AUD-12 code pushed on `feat/AUD-12-google-sign-in` (not merged or deployed). The owner registered `https://nextstep.co.ke/auth-callback.html` with Google and moved the vhost docroot to `frontend/` (live check: `/auth-callback.html` 200, `/api/search` 200, `/.git/HEAD` 404; `/health` 404 belongs to AUD-13). The callback page now forwards `state` (it never did, so every Google sign-in failed the state check); the backend uses only `GOOGLE_OAUTH_REDIRECT_URI` and rejects any other `redirect_uri`; missing config returns 503 instead of 500; `?next=` after password sign-in follows same-origin pages only. ACTIVATION: `/home/nextstep.co.ke/.env` still has no `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, or `GOOGLE_OAUTH_REDIRECT_URI`; the owner adds them, then merge, pull, and restart `nextstep-backend.service`. A live browser round trip is still pending (AUD-15). The backend listens on 0.0.0.0:8888 rather than loopback; the operator should confirm the firewall blocks it publicly.

- 2026-12-10 AUD-12 DEPLOYED with owner approval: the owner added the Google OAuth client to `/home/nextstep.co.ke/.env` (three `GOOGLE_OAUTH_*` lines uncommented, redirect set to `https://nextstep.co.ke/auth-callback.html`; file still nexts6451:600; prior copy in private-backups). Fast-forwarded live `main` to `15d5db8` and restarted `nextstep-backend.service`. Live checks: `/api/auth/google/url` returns a Google URL with the registered redirect and a state cookie; a forged state returns 403; a foreign redirect_uri returns 400. The owner completed a real Google sign-in: 2 accounts, both verified, 1 recognized admin. The owner restored the empty LiteSpeed `vhost.conf` for nextstep.co.ke from `vhost.conf0` (identical to RCS rev 1.4, docroot `public_html/frontend`) without a reload. Port 8888 is CyberPanel's `fastapi_ssh_server` (web terminal), not NextStep; the owner decides on firewalling it.

- 2026-12-10 AUD-10 code pushed on `feat/AUD-10-browser-sign-out`. The homepage, dashboard, and admin sign-out buttons only cleared localStorage, so the httponly access and 7-day refresh cookies survived sign-out. All three now call `POST /api/auth/logout` through `session.js` `signOut()` and clear local state only on success; on failure they alert that the user is still signed in. `/auth/logout` no longer requires a valid access token, so a browser with a lapsed 30-minute token can still drop its refresh cookie. JWTs are stateless: a copied token stays valid until expiry. Server-side revocation needs a schema change (token version or denylist) and is not done. A real browser check (sign out, reload, `/api/auth/me` 401) is pending after deploy.

- 2026-12-10 AUD-10 + AI-02 DEPLOYED with owner approval: live `main` at `d285e9d`, backend restarted. Sign-out live check: a cookie session gets `/api/auth/me` 200; after `POST /api/auth/logout` the reload gets 401 and refresh gets 401; logout without a token returns 200. All three pages load `session.js`. AI: the owner added `GROQ_API_KEY` and `LLM_PROVIDER=groq`; `LLM_MODEL=groq` (a provider name, not a model) made Groq return 404, so that line was blanked and the backend restarted again. Live order is groq:openai/gpt-oss-120b, then gemini; a test career prompt returned an answer from Groq. The owner should regenerate the Groq key that was first pasted in chat if that is the key in use.

- 2026-12-10 AUD-13 code pushed on `feat/AUD-13-health-reporting`. Public `/health` returned 404 because the vhost proxies only `/api/` and `/r/apply/`. Added `GET /api/health` (through the existing proxy, so no vhost change): status and database only, 503 when the database is unreachable, `no-store`. `/health/detailed` now reports the error class instead of the raw driver message. Docs (deployment, operations, vps-migration, product) now point at `/api/health` and record `/r/apply/` as routed.

- 2026-12-12 AUD-14 code pushed on `feat/AUD-14-homepage-trending` (stacked on AUD-13). Every homepage load requested `/api/trending`, which no backend route serves (live 404), to fill a `#trendingChips` element the page does not contain, so nothing ever rendered. The homepage trending display is the market-pulse panel (`/api/analytics/market-pulse`: top skills and hiring companies, with "No signal yet." empty states), so the dead loader was removed rather than adding a duplicate endpoint. A live probe of every API path in the homepage scripts found `/trending` as the only missing route. The live `/api/lmi/trending-skills` output contains extraction noise (for example "and team spirithey"); it is not shown on the homepage, and skill quality belongs to the AUD-27..33 entity work. The runtime venv runs FastAPI 0.166.0 (pinned 0.112.0), another AUD-21 drift item.

- 2026-12-12 AUD-13 + AUD-14 DEPLOYED with owner approval: live `main` fast-forwarded to `0b15e64`, pushed, `nextstep-backend.service` restarted (healthy in about 14 s). Public checks: `/api/health` 200 with `{"status":"ok","database":"ok",...}` and `Cache-Control: no-store`; `/health` and `/health/detailed` stay 404 publicly; the served `js/main.js` no longer requests `/trending`; `/`, `/api/search`, and `/api/analytics/market-pulse` 200; `/api/beta/users`, `/api/scrapers/status`, and `/api/auth/me` 401 anonymously; `/.git/HEAD` 404. The unowned scraper edits stay uncommitted in the live tree. The `feat/AUD-27-text-segmentation` worktree holds unpushed AUD-26..31 commits from another agent (Codebuff), pending owner review.

- 2026-12-12 AUD-08 order model pushed on `feat/AUD-08-order-model` (not merged or deployed). New `payment_orders` table: checkout now stores a pending order (user, plan, provider, amount, currency) and returns its `order_ref`. Both webhooks call one `fulfil_order`, which looks the order up by `order_ref` (Stripe `client_reference_id` or `metadata.order_ref`; M-Pesa `reference.order_ref`) and grants the order's own plan only when the notification is settled (Stripe `payment_status=paid`, M-Pesa `status=SUCCESS`) and matches user, plan, amount (Stripe minor units / 100), and currency, with a provider reference. A mismatch closes the order as `rejected` for good; unpaid leaves it pending. A conditional `pending -> fulfilled` UPDATE and the entitlement change share one transaction (user row locked), so duplicate or concurrent deliveries grant once; a provider reference that already settled another order grants nothing. The old payload shape (`user_id` + `plan_code` only) is now `unknown_order`. Concurrency verified with 6 threads on file SQLite (10/10 runs) and a mutation check; Postgres relies on the same conditional UPDATE row lock. DEPLOY: the backend's startup `create_all` creates `payment_orders` on restart (additive, no existing table changes); `alembic/versions/f6a7b8c9d0e1` matches it and skips an existing table. Alembic is not installed in the runtime venv (AUD-21 drift; `docs/deployment.md` names `.venv/bin/alembic`). Checkout URLs are still placeholders and the Stripe signature is still plain HMAC: both are AUD-09.

### Commit, push, and resume

- Give each issue its own feature branch and commit with its issue ID. Include the fix, regression checks, and handoff in that commit. **Push every issue solution to origin as soon as its checks pass, before starting the next solution.**
- Confirm the remote branch head matches the local commit. Record the branch, verification result, and next open issue in the handoff. If a push fails, record the local commit and leave the issue pending push. Resume by verifying or completing that push.
- Mark an item complete only when its acceptance check and remote verification pass. Track merge, release, and operator verification separately so a pushed fix is never mistaken for a deployed fix.

## Statistics and model quality plan (2026-12-12)

A review of the models in the pipeline found the gaps listed below. They are separate from the audit queue. The coursework model is the notebook in `notebooks/`; the production models are in `backend/app/services/` and `backend/app/ml/`.

Work rules for this queue:
- One branch per item: `feat/DS-<id>-short-name`. Commit message: `[DS-<id>] <imperative summary>`. Push and confirm the remote head before you start the next item.
- Each item needs a test that fails before the fix and passes after it. Record the branch, checks, and next item in `changemap.md` and the handoff.
- Do not retrain the production ranker before DS-03 and DS-04 are done. A retrain without the gate can make results worse and the system will not notice.
- Start with DS-01 when you resume this queue. Do not start DS-04 before DS-03.

### Issue queue (ranked, highest first)

| Open | Issue | Change and acceptance check |
| --- | --- | --- |
| [x] | DS-01 e5 prefixes | Search embeds queries as `query: {q}` (`services/search.py:700`), but job text is embedded with no prefix (`services/ai_service.py:139`, `tasks/processing_tasks.py:632`). The e5 model needs `passage: ` for documents. Add one helper in `ml/embeddings.py` for both prefixes, use it for every call, and re-embed the corpus. Check: a fixed query scores its matching job above an unrelated job; a test asserts both prefixes are present. |
| [x] | DS-02 Salary from data | `services/salary_service.py` uses hand-set bands and multipliers, and its `confidence` is a fixed add-up (0.45/0.65/0.85/0.95), so it shows precision the data does not support. Estimate from the stored salary rows: percentile bands per role family and seniority (`lmi.get_salary_insights` already does `percentile_cont`), shrink to the global median when the sample is small, and return the sample size. Check: the response includes n and an interval; a small-sample role is marked low confidence; numbers move when test rows change. |
| [x] | DS-03 Ranker features and gate | `services/ranking_trainer.py` trains the similarity feature at `0.0` for every example, so it has no variance in training and is ignored at serving. Funnel examples have the same problem. Add a time-based holdout over the last served sessions, compute precision@10, NDCG@10, and AUC, and store them with `ml.model_registry.record_ranking_train`. Refuse to save a model that is worse than the current model or the similarity sort. When serve-time features are absent, train on a named feature subset and record it. Check: a fixture run logs metrics; a deliberately bad model is rejected and the old file stays. |
| [x] | DS-04 Retraining loop | Add a scheduled retrain (weekly timer) that uses only data after the last training date, so the model improves as new applies, hires, and rejections arrive. Promote only if the DS-03 gate passes and the label rate and feature distributions are inside set bounds (drift check). Keep the model file and the feature-contract version together, and keep the last good model for rollback. Check: a dry run prints the data window, sample counts, gate result, and drift result; a failed gate leaves production unchanged. |
| [ ] | DS-05 LMI small samples | `services/lmi.py` reports growth from tiny counts (only `prev == 0` is guarded), takes the median of `salary_min` only, and calls any change over 5% a trend. Add a minimum sample rule that returns `insufficient_data`, use the salary midpoint when both bounds exist, and compare with the same period one month earlier. Check: counts of 1 to 5 give `insufficient_data`; a series with a max present uses the midpoint; tests cover both. |
| [ ] | DS-06 Circular seniority label | `normalization/extractors.py:125` builds `seniority` from title keywords, and the notebook predicts `seniority` from the title, so the model learns the label rule. Build an independent label (reviewed sample, employer-stated level, or experience years only) or drop the title features. Report the keyword rule's own accuracy as the floor to beat. Check: labels no longer derive from a model feature; the report shows the rule baseline next to the model. |
| [ ] | DS-07 Notebook split leakage | `train_test_split` is random, but reposts and duplicates exist (`repost_count` is a feature), so near-duplicate posts sit in train and test. Split by group (organisation plus normalised title) or by time, and move the `description_length` clipping inside the pipeline. Check: a duplicate pair never appears on both sides; clipping no longer reads the test distribution. |
| [ ] | DS-08 Match score wording | `services/ai_service.py` uses fixed weights (0.4/0.2/0.15/0.15/0.1) and a fixed experience ladder, then shows the result as `match_percentage`. Either calibrate it against apply rates or label it as a fit score and show its parts. Check: the API field name and the UI wording agree; the score is reproducible from the stated parts. |
| [ ] | DS-09 Notebook evaluation hygiene | Pick the best model by CV score, not by the test table. Add majority-class and keyword-rule baselines. Report macro-F1 and per-class recall next to the weighted scores. Use `log1p` instead of `MinMaxScaler` on skewed counts, and fit `LabelBinarizer` on train. Check: a rerun shows both baselines and the macro scores; the chosen model comes from `best_score_`. |
| [ ] | DS-10 Negative sampling | `ranking_trainer` treats every shown job as a negative, but most were never seen by the user. Use clicked-not-applied as the negative set, or apply a simple position correction. Check: the trainer reports how negatives were formed; a fixture with shown-but-never-clicked rows does not add negatives. |
| [ ] | DS-11 dbt models | `dbt/models/postings_daily.sql` and `weekly_metrics.sql` are passthrough examples with no grain, tests, or incremental logic. Define the grain, add `unique` and `not_null` tests on the keys, and document which reported numbers come from which model. Check: `dbt test` passes; each dashboard number names its model. |
| [ ] | DS-12 One label set and a model report | The notebook uses Entry/Mid/Senior/Executive, while production uses entry/junior/mid/senior/lead/executive/director. Set one list. Expose the registry (`ml/model_registry.get_metric_registry`) through an admin-only read so trained date, metrics, and drift are visible. Check: both code paths use the same list; the report needs admin rights and shows the stored metrics. |
| [x] | DS-13 Search session id join | Live evaluation returned zero examples: the search route logged each search with `session_id=None` (`api/routes.py`), while apply events carried the `ns_session` cookie id. The search route and apply redirect now read and set the same `ns_session` cookie through `api/session_cookie.py`, so `SearchServingLog.session_id` joins `UserAnalytics.session_id`. Check: a search then an apply with the same cookie logs the same id, and `evaluate_search_offline` returns one example. |
| [x] | DS-14 Admin-only model reports | The registry and evaluation routes in `api/intelligence_routes.py` answered anonymously (live 200 on 2026-12-21). Require an administrator on `/algorithm-registry`, `/feature-contract`, `/metric-registry`, `/embedding-mode`, `/quality-dashboard`, and `/evaluation/*`. Check: anonymous 401, ordinary user 403, admin 200. |
| [x] | DS-15 Live metric report | `ml/model_registry.get_metric_registry` read `salary_coverage_pct` and `role_families_with_baseline` from an in-process snapshot that nothing fills, so the live report showed 0.0 and the ranking model state was missing. Compute salary coverage and baseline families from the database, and report `ranking_model_loaded` from the model file. The drift and ranking-train systemd units are not installed live: the drift timer needs owner approval, and the ranking-train timer must wait for DS-03 and DS-04. Check: a seeded database reports its real salary coverage and family count. |

### Continual improvement rules (the model must improve with new data)

These rules apply to every model that is trained from platform data:

1. Train on the past and test on the future. A random split is not enough. Use a time-based holdout, and keep a fixed holdout window so runs are comparable.
2. Log the inputs at serve time (already started by `SearchServingLog`). Training must use those logged values, not values rebuilt after the fact. If a feature is missing in training, exclude it by name and say so in the registry.
3. Save the model together with the feature-contract version (`ml/model_registry.py`) and the training window. Reject a model whose contract does not match the serving code.
4. Keep the last good model. Promotion needs a better score on the holdout, and a rollback needs one command.
5. Retrain on a schedule, and also when enough new labels arrive (start with 200 new applies or hires). Record sample counts and label rate each run.
6. Watch drift: query mix, result counts, label rate, and feature ranges. Alert when a metric moves past a set bound.
7. Prefer a refittable model with few parameters until the data volume supports more. Keep NDCG@10 as the main ranking metric.

### Plan log

- 2026-12-12 Reviewed the models and recorded 12 ranked items. No code changed at that time.
- 2026-12-12 DS-01 DONE on `feat/DS-01-e5-prefixes` (pushed; not merged or deployed). One helper pair in `ml/embeddings.py` now adds `query: ` and `passage: ` at every call site; `cli embed --force` rebuilds the stored vectors. Old vectors are unprefixed, so run the backfill with owner approval. Next open item: DS-02.
- 2026-12-12 DS-02 DONE on `feat/DS-02-salary-from-data` (not merged or deployed). Salary estimates come from stored salary rows: p25/p75 bands per role family and seniority, shrinkage to the global median when the group has fewer than 8 rows, returned `sample_size`, and confidence set from the sample size. Search cards add `salary_sample_size`. Next open item: DS-03 ranker features and gate.
- 2026-12-21 Model review on live data found three evaluation gaps (DS-13 to DS-15): search serving logs had no session id (evaluation returned zero examples), the model and evaluation reports answered anonymously, and the metric registry read an in-process snapshot that nothing fills. Only 2 of 3,072 jobs have salary rows. DS-13 to DS-15 handled first; next open item after them: DS-03.
- 2026-12-21 DS-13 DONE on `feat/DS-13-search-session-id` (stacked on DS-02; not merged or deployed). Search and apply share the `ns_session` cookie id through `api/session_cookie.py`, so serving logs and apply events join for evaluation. Next open item: DS-14.
- 2026-12-21 DS-14 DONE on `feat/DS-14-admin-model-reports` (stacked on DS-13; not merged or deployed). The model registry, embedding-mode, quality-dashboard, and evaluation routes now require an administrator. Next open item: DS-15 live metric report.
- 2026-12-21 DS-15 DONE on `feat/DS-15-metric-registry-live` (stacked on DS-14; not merged or deployed). `get_metric_registry` now computes salary coverage and baseline family count from the database and reports `ranking_model_loaded` from the model file. The drift and ranking-train timers stay uninstalled: drift install needs owner approval, and ranking-train must wait for DS-03 and DS-04. Next open item: DS-03 ranker features and gate.
- 2026-12-22 DS-03 DONE on `feat/DS-03-ranker-gate` (stacked on DS-15; not merged or deployed). `log_search_serving` now stores the 8 serve-time feature vectors keyed by job id. The trainer uses logged features per served session, splits the last 20% of sessions by time as a holdout, computes precision@10, NDCG@10, and AUC, and stores them with `record_ranking_train`. It refuses to save a model whose NDCG@10 is worse than the similarity sort or the current model, leaves the old file in place, and records a named feature subset (absent or constant features excluded by name), feature-contract version, and training window. The feature contract now uses real feature names. No production ranker was retrained. Next open item: DS-04 retraining loop.
- 2026-12-22 DS-04 DONE on `feat/DS-04-retraining-loop` (stacked on DS-03; not merged or deployed). `retrain_ranking_model` uses only data after the last training date (or the last `days_back` on the first run), checks label rate and feature-mean drift against set bounds (`RANKING_LABEL_RATE_MIN`, `RANKING_LABEL_RATE_MAX`, `RANKING_FEATURE_MEAN_SHIFT_MAX`), and promotes only if the DS-03 gate and drift check both pass. `cli train-ranking --dry-run` prints the data window, sample counts, gate result, gate metrics, and drift result without writing files. Promotion keeps the previous model and registry entry in `ranking_model.prev.pkl` and `.json`; `cli ranking-rollback` restores them. The weekly timer template runs Monday 03:00 UTC and the ranking-train and drift units now use live user `nexts6451`. Timers are still not installed live and need owner approval. No production ranker was retrained. Next open item: DS-05.

<!-- pilot-core:begin -->
## pilot-core
- Load and follow `.pilot/templates/agent-rules.md`.
- Source of truth for task state: `.pilot/tasks/*.json`.
- Use `pilot handoff` and `pilot resume` for session continuity.
- Active provider adapter: `codex`.
<!-- pilot-core:end -->
