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
- **Production Plan**: See [docs/ml-db-production-plan.md](file:///Users/hp/Library/CloudStorage/OneDrive-Personal/Codes/Next_step/docs/ml-db-production-plan.md) for ML/DB transition and VPS deployment rules.
- Default jobs DB: `jobs.sqlite3` (root, 1.2GB) or `backend/jobs.sqlite3` (sample/dev).
- App DB: `backend/var/nextstep.sqlite`.
- Virtual Env: `backend/venv3.11`.
- Tool paths:
  - `backend/venv3.11/bin/ruff`
  - `backend/venv3.11/bin/pytest`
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
| [ ] | AUD-02 Beta participant privacy | Give each signed-in participant a progress view bound to their verified identity. Use it from the seeker dashboard. Restrict roster and detailed activity reporting to administrators and bind activity writes to the participant or a trusted service. With two participants and a nonparticipant, verify that each browser receives only the data it may see or change. |
| [ ] | AUD-03 Administrator identity | Bind administrator rights to an explicitly provisioned, verified account. Cover anonymous, ordinary, unverified, and designated verified users in the authorization tests. Only the designated verified account should pass the administrator check. |
| [ ] | AUD-04 Session purpose | Require an access credential for protected requests. Keep refresh and password-reset credentials confined to their respective flows. Test all three purposes and expiry, including normal sign-in and refresh. |
| [ ] | AUD-05 Maintenance authorization | Apply the administrator guard to scraper, migration, and workflow controls. Check anonymous and ordinary users are denied before a job is queued or a record is written. Use a fake worker to verify an authorized operator can queue an action once. |
| [ ] | AUD-06 Employer and candidate access | Check organization ownership and applicant eligibility before scoring, shortlisting, or rating. Test two employers, their postings, and a nonapplicant. Verify authorized results and confirm denied operations return no candidate data and create no records. |
| [ ] | AUD-07 Beta administration UI | Render participant fields as text and bind actions with event listeners. Test names and institutions containing punctuation and markup characters in the roster, filters, and university breakdown. |
| [ ] | AUD-08 Paid access | Grant a paid tier only for a verified, settled order belonging to the account and matching the plan, amount, and currency. Record fulfillment and the entitlement change atomically. Test unpaid orders, settlement mismatches, duplicate notifications, and concurrent delivery. |
| [ ] | AUD-09 Provider checkout | Persist the pending order and initiate a real provider checkout for Stripe and M-Pesa. Verify success, cancellation, failed payment, and retry in provider test environments. Confirm one successful order grants one entitlement through AUD-08. |
| [ ] | AUD-10 Browser sign-out | Wire homepage and dashboard sign-out to the backend logout action. Test both buttons in a browser, reload, and confirm the protected account request returns 401. Surface logout failures so the UI accurately reports session state. |
| [ ] | AUD-11 Beta signup | Make signup use the database session correctly and return confirmation after a successful commit. Test a first signup and retry against the synchronous session adapter. Expect one participant row and a clear response each time. Match confirmation copy to the messages actually delivered. |
| [ ] | AUD-12 Google sign-in | Align the registered callback, frontend callback, and post-login destinations with the deployed layout. Preserve OAuth state validation and allow only intended local destinations. Test a valid round trip and rejection of invalid state. Coordinate registration changes with the provider owner. |
| [ ] | AUD-13 Health reporting | Align documented public health checks with the application and proxy routing. Verify the public status safely reflects backend availability and omits private diagnostics. |
| [ ] | AUD-14 Homepage trending | Reconcile the homepage request, data source, and display element. Verify useful results or a deliberate empty state, with no missing-route request on page load. |
| [ ] | AUD-15 End-to-end verification | Record independent HTTPS reachability and a browser journey covering sign-in, search, save, application tracking, employer redirect, checkout, and sign-out. Use staging and provider test environments for writes. Record external dependencies and any checks still pending. |
| [ ] | AUD-16 Tracked backup | Stop tracking `backend/backups/` and ignore backups and database files. The file stays in git history, so the repository owner confirms repository visibility and rotates exposed credentials if needed. Verify `git ls-files` lists no backup or database files. |
| [ ] | AUD-17 Embedding stub shadowing | `backend/sentence_transformers.py` is a test stub. The services run from `backend/`, so the stub shadows the real library and returns zero vectors. Move it into the test setup. Verify production imports cannot resolve to the stub and the tests still pass. Semantic mode also needs torch and sentence-transformers in the runtime venv, which is an operator-approved install tracked in AUD-21. |
| [ ] | AUD-18 Scraped company and location | Scraped posts get an organization only when content contains a company keyword, and never a location, so most search cards show "Unknown Company" with no location. Extract the company from title patterns such as "<role> at <company>" and the location from labelled content lines. Test it on real title shapes. Backfilling existing rows is a production data change that needs approval. |
| [ ] | AUD-19 Repository junk | Remove the stray `backend/=0.5.0` file and the tracked `backend/venv3.11/bin/ruff`. Leave ad-hoc scripts and `alembic_old/` until their owners confirm. Verify the tests and ruff pass. |
| [ ] | AUD-20 Documentation drift | Make `docs/deployment.md` match the live layout: app user, services (the backend plus the 6-hourly pipeline timer, not Celery units), and the actual docroot and stopgap. Mark `docs/product.md` as the legacy CareerSearch design. Verify each documented fact against read-only service state. |
| [ ] | AUD-21 Runtime dependency drift | The runtime venv does not match `backend/requirements.txt`: torch, spaCy, and pytest are missing, and search runs in degraded mode. The operator decides on an install plan and restart window. Move test tooling into `requirements-dev.txt`. Verify `/health/detailed` or the search response reports semantic mode after the operator install. |
| [ ] | AUD-22 Guest search baseline | Before changing search, select ten realistic Kenyan guest queries covering degree, skills, and location. Include “economics degree, Excel, Nairobi”. Save the queries, review criteria, catalogue snapshot identifier, and first five result IDs in the test evidence. For each query count relevant vacancies in the first five slots (empty slots count as misses). Separately record how many displayed links reach a specific open vacancy, with the number checked and any unverified links. Repeat on the same inputs after AUD-23 through AUD-25 and report before and after counts. |
| [ ] | AUD-23 Rank the whole guest query | Reuse the degree-to-career mapping to find candidate roles. Extract skills and location from the free text, honor explicit filters, and rank eligible listings before limiting the results. With comparable analyst listings, verify that the example in AUD-22 ranks a Nairobi vacancy asking for Excel above a Nairobi vacancy without Excel and respects an explicit location choice. Retain degree-only and keyword-search coverage. |
| [ ] | AUD-24 Explain guest matches and label dates | Give degree and keyword results the fields the guest card needs. Show one specific reason supported by the advert, such as “Lists Excel · based in Nairobi”, only when both facts are present. Use the publisher’s date when available and label discovery dates “First seen by NextStep”. Verify both search paths with a guest and cover missing skill, location, and date evidence. |
| [ ] | AUD-25 Distinguish application and listing links | Reuse the application redirect logic in degree and keyword results. Display “Apply” for a known application destination, “View listing” for a source-page fallback, and omit the action when neither destination is usable. For each search path, check the guest card label and final destination using controlled fixtures. Include the guest journey in AUD-15. |

### Operational log

- 2026-12-10 AUD-01 stopgap (live tree, not committed): added a root `.htaccess` allow-list, so only `/`, `/index.html`, `/frontend/`, `/.well-known/`, and the proxied API paths are served. A local HTTPS check showed `/.git/HEAD`, `backend/`, `docs/`, and the root `.md` files returning 403, with the frontend and `/api/search` still returning 200. The database backup moved outside the web root to a private site-owned directory. AUD-01 stays open until the operator moves the vhost docroot to `frontend/`.
- 2026-12-10 The live tree has uncommitted scraper changes from another session: a new `runinga` source and TLS verification in `backend/app/scrapers/`. The production pipeline already runs them. They are not part of any audit branch, so the owner should review and commit them.
- 2026-12-10 Code work for AUD-16 onward runs in a separate git worktree. Each issue gets its own branch, which is pushed to origin. The live checkout on `main` is not switched or modified by these branches.
- 2026-12-10 Guest search review. For “economics degree, Excel, Nairobi”, the degree path recognizes economics. It drops the Excel preference and uses Nairobi only when supplied in the separate location filter. It takes up to 20 rows without explicit ranking. The guest card omits the existing match explanation, standard results use first-seen time as the posting date, and degree results link to the source listing even when a separate application destination exists. The code review did not measure live relevance or whether destinations were still open. AUD-22 through AUD-25 cover those checks and fixes. See [search logic](backend/app/services/search.py), [guest cards](frontend/js/main.js), and [application redirects](backend/app/api/redirect_routes.py).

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
