# Handoff

## OPS-33 directory verification

2 January 2027 · Deployed `c3e174e` with `f0a1b2c3d4e6` after validating the private backup and exercising a PostgreSQL upgrade, rollback and re-upgrade on a scratch table. Ruff lint and format, Node syntax, frontend audit and 60 focused tests passed. The broader SQLite run passed 1,141 tests with the payment webhooks module omitted and five cases deselected at the owner's request. No Paystack or provider configuration changes. Runtime requirements passed 50/50 and both health checks passed.

[Fourth batch](docs/guest-search.md#directory-verification-on-2-january-2027) recorded 40 confirmed closures and two BrighterMonday directory redirects. All 185 historical records remain active. Neither directory redirects to an external site from the application route. All ten live searches returned 200 and excluded all flagged records. New results still require verification.

**TODO-F03 BLOCKED** · An isolated systemd timer and SMTP capture on `0fc920b` produced one notification, one email and one delivery record. The retry produced no duplicates. Unsubscribe returned 200, paused the alert and withdrew consent. The designated staging mailbox was created and local IMAP authentication passed. Postfix reported `/etc/postfix/postfix-files is not a file` and `Postfix integrity check failed!`. The existing backlog was left untouched. A separate DKIM-verified synthetic message submitted directly over TLS received Gmail 550 5.7.25 for missing IPv6 reverse DNS. All five IPv4 mail exchangers timed out before submission. No external delivery or recurring alert timer was verified. Configure an authenticated relay or correct provider DNS and egress before retrying. Review the shared queue separately before any restart.

## OPS-32 search verification

2 January 2027 · Deployed `6f7e1ad` from `feat/M-06-guest-search-expiry`. Backed up PostgreSQL outside the web root and validated the archive listing and full decompression. Applied `e4f5a6b7c8d9` concurrently. The 163 MB index was valid and used in facet and page plans. Scratch PostgreSQL upgrade, rollback and re-upgrade passed. Ruff lint and format, 42 focused tests and all 1,179 SQLite tests passed in patterns mode with transformers disabled. Runtime requirements passed 50/50. After restart health and semantic search returned 200 and anonymous account access returned 401.

[Live replay and evidence](docs/guest-search.md#indexed-replay-and-closure-checks) covers three MyJobMag batches of 50, 48 and 45. All 143 closures have publisher evidence and remain active for research. None appeared in the final ten searches. The final keyword requests took 17.57 and 20.84 seconds. M-06 remains open for repeated index rechecks and concurrency profiling. AUD-15 remains open for further publisher verification, directory redirects 5403 and 5495, and the independent staging journey. No new scheduled jobs.

## OPS-31 release verification

2 January 2027 · Pushed `feat/PLAN-2.3-search-and-reporting` and main to `dbc3ba8`, fast-forwarded the live site from `f156108` and restarted the backend. All 50 runtime requirements passed. Alembic heads from the root failed with “Path doesn't exist” because the configuration resolves relative to the working directory. Running in backend confirmed head and database at `e3f4a5b6c7d8`. No migration. Existing local edits preserved.

The same release passed 1,176 isolated tests, Ruff and Node checks. Local and HTTPS health passed, all four frontend assets matched, anonymous account and both exports returned 401. The initial keyword query timed out at 35 seconds. Repeats returned HTTP 200 with identical guest IDs for each search path with personalization enabled and disabled. Signed-in ranking and administrator report contents were tested with synthetic data only.

[AUD-15 and PLAN-4.2](docs/guest-search.md#live-replay-on-2-january-2027) found 49 expired slots and a directory. Two searches exceeded the client timeout and finished server-side after 93 and 74 seconds. Address historical closure evidence and M-06 query latency. No vacancy edits. Independent HTTPS could not be established with the external client. Staging credentials and a designated test mailbox were unavailable. Hosted checkout, alert delivery and signed-in staging checks remain open.

## PLAN-2.3, AUD-37.3 and DS-08 · 2 January 2027

Local branch `feat/PLAN-2.3-search-and-reporting` starts at `f156108`. The opt-in search regression returned job 3 instead of 1 before the fix. Saved skills now change keyword and degree ordering before paging (`5fce764`). The university and county reports and exports share active first-seen windows (`5247b66`). The dashboard and skills-gap scan distinguish weighted fit, coverage and missing evidence (`906e2fc`). See [feature details](docs/features.md#pending-verification-on-the-search-and-reporting-branch).

Ruff lint and format passed across 360 files. Both changed frontend scripts passed Node syntax checks. Seeker flows and frontend audit passed. All 87 focused and 1,176 full backend tests passed on isolated SQLite in patterns mode with transformers disabled (11,532 warnings in the full suite). The dev runner lacked SQLAlchemy, so tests used existing runtime libraries read-only with dev pytest 8.4.2. No installation, push, deployment or live database change. Remote verification remains pending. Staging mailbox, hosted checkout and independent browser checks remain open.

## OPS-30 live sync

2 January 2027 · Merged EXTRACT-04 through `3cca38d` and DES-27 `0a238cd` as `df9a699`, pushed main and fast-forwarded the live checkout. Only register and log conflicts needed resolution. Preserved local edits and excluded the ADVIS-01 reuse decision and unfinished local drafts.

The 06:03 UTC pipeline run failed with `column job_post.expiry_observed_at does not exist`. Verified a private PostgreSQL archive by reading its table of contents and decompressing it with pg_restore. Upgraded `d0e1f2a3b4c5` through `e3f4a5b6c7d8` and verified the four columns and two tables. The worker's pending-job query succeeded read-only. The failed run remains recorded until the next scheduled run at 12:00 UTC. No manual scrape, historical repair or new timer.

The merged backend matches the 1,160-test extraction tree. The frontend matches the dashboard branch. Ruff lint and format, 101 focused SQLite tests, JavaScript syntax, frontend audit, seeker and payment callback harnesses passed. All 50 runtime requirements passed. After API restart the homepage, health, job detail and both guest searches returned HTTP 200. Anonymous account access returned 401. All three dashboards, workspace stylesheet and dashboard script matched live HTTPS bytes from the VPS. Independent browser and hosted provider checks remain open.

## DES-27 · 2027-01-02

Aligned `frontend/dashboard.html`, `frontend/admin.html` and `frontend/management.html` on the shared green/paper workspace visual language through new `frontend/styles/workspace.css`, loaded after each page's existing stylesheet. All existing IDs, routes, tab order, permission behavior, API calls, copy and test-asserted markup are preserved. Admin and management headers use the shared mark and Georgia/system typography. Public pages using `main.css` or `seeker.css` remain unchanged.

Fixed the seeker beta progress panel (`hidden` now toggled rather than inline display), the momentum chart (track-based bars with labels and fallback message) and activity feed markers (class-based, no inline styles or emoji). Removed admin's external Google Fonts request.

Checks: `node --check` on changed scripts; frontend Node harnesses passed; targeted UI suites 87 passed; Ruff check and format clean; Chromium mocked-API checks at 1440, 834 and 390 passed for all three dashboards with no overflow, console errors or request failures. Full backend suite passed `1150` tests with isolated SQLite. Branch `feat/DES-27-dashboard-alignment` is not merged or deployed; owner approval is required before merge because live docroot is `frontend/`.
## EXTRACT-04 and EXTRACT-05 · 2027-01-02 · Skill context corrections

The initial focused check reproduced false teaching, machine learning and cybersecurity labels and a missing duty. The [eight-page replay](docs/vacancy-extraction-review.md#skill-context-corrections-on-2-january-2027) now accepts leadership and flags all ten historical differences. Both passes preserved 34 seeded links. Review those ten individually before reconciliation. Eight bullet warnings and public-service coverage remain open.

Ruff lint and formatting passed. Both pattern and hybrid modes passed 76 focused tests each. All 1,160 pattern tests passed on SQLite. No production change.

## EXTRACT-04 and EXTRACT-05 · 2027-01-02 · Matched publisher replay

[Eight pages across five paths](docs/vacancy-extraction-review.md#matched-publisher-replay-on-2-january-2027) matched the catalogue. Two pattern-mode SQLite runs at `91dedb3` each compared clean and seeded databases over two passes. All 29 public links persisted alongside five additions. The audit flagged six of seven public-only links and disputed a genuine leadership duty. Review CV wording, food security, physical seals and ML/TF before reconciliation. The bank example leaves public-service coverage open.

Both tasks stay in Verify. Backend unchanged since Ruff lint and format, 1,157 pattern tests and 71 focused hybrid tests passed. No production changes or historical removals.

## EXTRACT-04 · 2027-01-02 · Multiple sections on one line

On top of `c63e571`, ingestion splits explicit headings after punctuation and the audit continues after an employer introduction. Both new SQLite layouts previously included marketing and sales. All five now retain Excel and SQL with correct offsets and flag both stale API links after two passes.

Ruff lint and format passed, 1,157 SQLite pattern tests and 71 focused hybrid tests passed. A separate sweep checked 85 heading forms. [Publisher comparison](docs/vacancy-extraction-review.md#multiple-headings-on-one-line-on-2-january-2027) remains pending on a private copy before EXTRACT-03. No deployment or production writes.

## EXTRACT-04 · 2027-01-01 · Role boundaries and stale links

Branch `feat/EXTRACT-04-layout-verification` adds inline heading support and shares vacancy headings with the audit. All three new [SQLite layouts](docs/vacancy-extraction-review.md#role-sections-and-historical-skill-links-on-1-january-2027) leaked employer or application skills before the change. Fresh evidence now excludes both stale tags. The audit flags both links still served by the API after two passes. Preferred SQL stays preferred and overview text does not count as requirements.

Ruff check and format passed. An initial full run during edits failed the preferred SQL assertion. A fresh SQLite pattern run passed all 1,154 tests. Focused checks passed 97 in patterns and 68 in hybrid. Frozen extraction regression exited 0. Dev tools used the runtime packages via PYTHONPATH without installing anything.

EXTRACT-04 stays in Verify. Compare matched publisher pages and historical links on a private copy before EXTRACT-03 reconciliation. No deployment, service or production data change.

## ML-EVAL-01 and EXTRACT-04/05 · 2027-01-01 · Integration review

Accepted the extraction fixes at `e932528` and review workflow at `a3332b3` for main. Queue generation now uses just the entity extractor to avoid SkillNER output breaking JSON. Missing current records, mismatching prediction hashes and stale or duplicate queue rows fail validation. Bulk acceptance skips inconsistent agreements.

Ruff lint and formatting passed on 360 files. The full SQLite pattern suite passed 1,150 tests. After the CLI adjustment the 150 affected tests passed in each of pattern and hybrid modes. OpenCode's earlier extraction commit passed 1,144 tests in each mode. The frozen baseline is unchanged.

The read-only replay matched all 150 IDs, hashes, values, issues and statuses against the previous queue. The private queue is `~/.cache/t209-review.y66moC/queue.jsonl` under the site account. There are 58 agreements and 92 differences with zero unsupported snippets. Start with 85 additional locations, then four differing locations and three employer cases. Preserve prediction provenance. No reviewed labels were created. T-209 and ML-EVAL-01 remain open for adjudication. EXTRACT-04/05 still need the layout and per-source checks in PLAN.md. No service restart, mode change or production data update.

## T-209 · 2027-01-01 · Integration checks

Accepted the CLI tooling on seven synthetic adverts across five sources. Both commands reuse saved reports and reject invalid baselines. Entity evidence must appear in the declared source field. Missing labels and a changed location both failed the synthetic gate. Ruff lint and format passed, 29 focused tests passed and all 1,134 SQLite tests passed with the site's pattern mode. The unconfigured hybrid run had 1,128 passes and the [six known failures](docs/ops-29-review.md#extractor-configuration). The sales evidence failure also reproduced on unchanged main at `12f3d86`.

The [private replay](docs/runbook.md#reviewed-label-acceptance) matched all 150 frozen records. The site account owns the report and queue in `~/.cache/t209-review.zr6oRy/`. Review 15 location evidence cases first. Of 104 flagged records, 92 disagree with earlier predictions. No human-reviewed labels were available. Keep T-209 in Verify until ML-EVAL-01 supplies an adjudicated reference. No deployment, service restart or production data change.

## T-209 · 2027-01-01 · Extraction regression checks

Branch `feat/T-209-extraction-regression-checks` off `main` (`12f3d86`). Preserved the uncommitted regression CLI and synthetic fixtures on the branch separately from the profile edits, which are backed up at `/tmp/opencode/t209-backup/` and were superseded upstream. Seven synthetic fixtures cover the four benchmark publisher domains plus `gov_careers`, with per-source precision, recall, F1, coverage, evidence and boundary metrics plus gate exits. `extraction-regression-benchmark` scores ML-EVAL-01 reviewed `labels.jsonl` when present, scores only labelled fields, and rejects pre-labels unless `--allow-prelabels` is passed for self-consistency.

Checks: 16 focused tests passed; full backend suite 1,121 passed; Ruff lint and format clean; fixture CLI exit 0 on the baseline and exit 1 on a degraded copy. A read-only replay of the 150 benchmark pre-labels was run by source and is reported as self-consistency only.

Not done: no human-reviewed `labels.jsonl` exists yet (ML-EVAL-01 Partial), so real-label per-source acceptance is pending. Not merged or deployed. Branch pushed to origin with remote head verified. Next: complete ML-EVAL-01 human review, rerun the benchmark gate, then merge T-209.

Correction pass: evidence checks accept the segmented description variant for glued source text and require skill evidence to support the canonical skill value; partial offsets fail. The gate now fails when expected documents or gold items disappear, and label loading ignores skipped/stale/unmatched records before status validation. 21 focused tests and the full 1,126-test suite passed; Ruff clean. Read-only pre-label replay location evidence support moved from 0.2705 to 1.0 without changing F1. Correction commit pushed and remote head verified.

## EXTRACT-01 and PLAN-4.1 · 2026-12-31 · Integration verified

Verified [the integration commit](https://github.com/Simonwafula/Next_step/commit/5f484e472f956d4a2515187164d71962e843c713) on GitHub main. Closed the vacancy layout review and manual privacy workflow. Including AUD-01, three of six first priorities are complete. [PLAN.md](PLAN.md) has 48 open items with 3 first priorities, 35 next and 10 later.

Keep TODO-F03 open for the installed schedule and external email, AUD-09 for hosted Paystack and AUD-15 for staging and confirmed open results. Preserve live edits and the private CSV withdrawal. Code rollout and historical changes remain separate. No vacancy was deactivated and no live account was erased.

## EXTRACT-01, PLAN-4.1, TODO-F03, AUD-09 and AUD-15 · 2026-12-31

### Historical vacancies and the guest journey

The owner uses past vacancies for model training and trend analysis. Keep the original text, links, dates and catalogue flags. [Eight additional pages](docs/vacancy-extraction-review.md#publisher-review-on-31-december-2026) across five ingestion paths passed extraction, isolated storage, evidence offsets, API and Chromium rendering. Updated Runinga selectors, long careers HTML, vacancy headings, preferred criteria and publisher noise handling.

The [ten-query review](docs/guest-search.md#catalogue-review-on-31-december-2026) found 16 relevant slots out of 50. None led to a confirmed open vacancy. Forty-nine slots had explicit expiry notices and one led to a directory. Two local replays preserved the original descriptions and active flags for all 49 distinct records. The 48 publisher closures had stable timestamps and were absent from current search. No live vacancy was changed. New MyJobMag observations can record evidence separately. Unvisited records still need review.

### Manual review and release checks

The owner selected manual approval. Updated the public notices and [operator guide](docs/runbook.md#manual-account-review). The CLI defaults to a preview and binds approval to the current request. Synthetic checks covered a stale decision, another seeker, pending orders, rollback, financial retention and reapplication after an offline restore. A fresh PostgreSQL 16 rehearsal initially failed with `relation "beta_activities" does not exist`. The migration chain omits both optional beta tables. Review now handles a fully absent pair and blocks a partial pair. Repeating on PostgreSQL passed preview, rollback and restore. No live seeker data was removed.

The disposable PostgreSQL 16 chain passed upgrade from `d0e1f2a3b4c5`, downgrade and re-upgrade to `e3f4a5b6c7d8`. Reconcile and preserve live T-209 and profile edits and the AUD-01 withdrawal before any approved deployment. Back up and migrate before starting workers or API code. No production migration, timer activation or restart was attempted.

Ruff lint and format passed for 356 backend files. Node syntax, frontend audit, payment callback and seeker checks passed. The backend suite passed all 1,103 collected tests. Repeated all eight browser replays on the final schema. A separate run covered two tests added after collection. All 24 focused tests passed after correcting the scraper test to call real persistence and adding checks for absent and partial beta schemas, graduate listings and alerts.

### BLOCKED · Provider and staging checks

- TODO-F03. The installed timer reports `inactive`. SMTP host, user and password are absent. A temporary systemd timer produced one notification, one ledger entry and one email in a loopback mailbox. The signed link paused delivery and cleared consent. Verify the installed timer and a real test inbox after staging configuration.
- AUD-09. No Paystack test secret or staging URL was configured. The browser used synthetic checkout responses. Cancellation, failed verification, retry, callback reload and two signed replays produced one 30-day grant and one notification. Repeat with hosted test card and M-Pesa, then verify a genuine provider webhook and duplicate. No provider charge was attempted.
- AUD-15. The staging origin was unavailable. Local Chromium passed sign-in, guest and account search, save, tracking, redirect, simulated checkout, both sign-outs and protected 401 responses after reload. Repeat independently over staging HTTPS and recheck open vacancies after rollout.

## AUD-01 · 2026-12-31 · Public download withdrawal

The owner approved withdrawal of `frontend/assets/analysis_outputs/cleaned_sample.csv`. Moved the live file to a private backup outside the web root, verified byte equality and set file mode 0600 inside a 0700 directory. HTTPS changed from 200 to 404. A fresh Playwright client and curl both returned 404, with 200 on `/assets/mark.svg` and `/api/health`. Both clients ran on the host. The separate external fetch tool could not access either URL. No vhost or API change.

The withdrawn file contained 24 apparent email addresses and five possible phone matches. The same pattern checks found none in the eight other files, including DOCX document text. Those files remain unchanged. The existing `analysis_outputs/` ignore rule prevents normal re-addition. Keep future samples outside the served directory. Earlier commits and third-party copies remain. Preserve the approved CSV deletion when reconciling the live T-209 checkout. The last 1,096-test pass covers the unchanged application code.

## TODO-F02 and TODO-F04 · 2026-12-31 · Remote verification

Verified the [integration commit](https://github.com/Simonwafula/Next_step/commit/599fb788b2251ee9fdce62a408e6105c2fba4e0b) on GitHub after the 1,096-test run, browser checks and isolated migration rehearsal. Closed profile editing and alert preview. The [register](PLAN.md) now has 51 open items, with 6 first priorities, 35 next and 10 later. TODO-F03 remains open for scheduled delivery and provider verification. No production changes.

## Critical seeker workflows · 2026-12-31

The isolated `feat/TODO-F02-critical-workflows` integration reconciles profile editing, explicit alert consent, previews, notifications, deletion requests for manual review and password reset. All 1,096 tests, Ruff, Node and Chromium passed. Two isolated CLI runs delivered one notification. PostgreSQL upgrade and rollback passed. See the [register](PLAN.md), [change log](changemap.md) and [operator steps](docs/runbook.md#job-alerts-and-account-privacy).

Keep the live T-209 and profile modifications intact. For an approved rollout, reconcile the checkout, back up the database and migrate through `e2f3a4b5c6d7` before starting the new API and enabling the alert timer. Confirm the website and reset origins, approved SMTP, scheduled delivery and staging Paystack. Public CSV disposition, data retention and actual erasure remain owner decisions.

## OPS-29 · 2026-12-31

[Review and evidence](docs/ops-29-review.md) · [Current register](PLAN.md). Closed MGT-00 through MGT-05, EXTRACT-02 and OPS-27.1. ADVIS-01 needs a reuse decision. The offline ML-EVAL-12 comparison is integrated. Scheduled alerts and the remaining baselines stay open.

Ruff passed. All 1,042 SQLite tests passed with the configured pattern extractor. The optional hybrid mode failed six tests. Preserve the live T-209 and profile edits before any pull or rollout. Do not combine the alert and vector migrations without reconciling their shared parent. Review the ingestion timeout and the duplicate email risk after a database rollback in the local alert drafts. No live changes were made.

## ML-EVAL-12 · 2026-12-31

Branch `feat/ML-EVAL-12-quality-drift` (stacked on EXTRACT-05): read-only `quality-drift` comparison of two saved quality audits with per-source alerts, a sample minimum, recovery clearing and unavailable metrics listed. Nine tests added; full suite 984 passed with the same four known failures. Local commit pending push (SSH permission denied). Derives metrics only from the extraction audit; ambiguous skills and ranking quality are not measured. Next: ML-EVAL-13 or EXTRACT-03 when its dependencies land.

## EXTRACT-05 · 2026-12-30 · Extraction integration

The extraction merge combines `72285a1` with `6d6c3ba`, which contains `e2414b3`. The earlier SSH push failures for EXTRACT-04 and EXTRACT-05 are resolved. The live checkout still has separate profile edits. Deployment and historical repairs remain separate. Verify additional publisher layouts, application destinations and the quality report on a copy before EXTRACT-03.

Ruff lint and format passed on 341 files. The Node frontend audit and syntax check passed. SQLite with APP_ENV=test passed 1,027 tests and failed two reset-token fixtures. Both require APP_ENV=dev. All 60 tests in the refresh revocation and three extraction files then passed in dev mode, including four new regression cases.

## EXTRACT-05 · 2026-12-30

Branch `feat/EXTRACT-05-extraction-quality` now includes EXTRACT-04. The validator in `backend/app/services/extraction_quality.py` was rewritten from a non-compiling draft. `python -m cli quality-audit` is read-only and prints JSON. Twenty synthetic tests pass. The full suite has the same four known failures as before, with 975 passed. Not merged or pushed (the GitHub SSH key is still rejected, which also blocks EXTRACT-04). Not run against stored production rows. The fifth source is not identified locally. Next: push both branches once SSH works, replay the audit on a copy of production data, then wire the fixes into EXTRACT-01 and EXTRACT-02.

## EXTRACT-04 · 2026-12-28

Branch `feat/EXTRACT-04-role-skills` (from `main`): role-section skill extraction in `backend/app/normalization/role_skills.py`, reception, database and travel-software patterns in `skills.py`, and 19 synthetic regression tests in `backend/tests/test_role_skills.py`. Targeted tests pass (51). The full suite on a minimal dev venv has 4 failures: three also fail on clean `main` (alembic CLI, Twilio, spaCy NER), and `test_auth_cookies::test_registration_login_and_profile_edits` fails only because another session's uncommitted edit to `auth_service.py` changes the completeness score. Local commit `60317da`; push to origin FAILED (SSH permission denied), so the item is pending push. Retry and confirm the remote head. Not merged or deployed. Next: EXTRACT-03 or EXTRACT-05 after the uncommitted `extraction_quality.py` is repaired. Keep the other session's working-tree edits untouched.

## EXTRACT-01 · 2026-12-28

Review `feat/EXTRACT-01-vacancy-details` for EXTRACT-01, EXTRACT-02 and EXTRACT-04. Both [source replays](docs/vacancy-extraction-review.md#replay-on-28-december-2026) passed with 10 and 6 duties. Ruff, 95 focused tests, Node and Chromium passed. The full SQLite run passed all 990 collected tests. A separate final run passed all 15 vacancy tests, including two added after collection. Both mobile replays also passed with role-only titles and employers recovered from the page. Check additional layouts and the employer destinations under AUD-15. Leave unrelated profile edits in the live checkout intact.

EXTRACT-03 is a separate data operation. The read-only scan found 15 recoverable section candidates, 813 matching Nairobi markers and 18 conflicts. Test stale skill removal and embedding regeneration on a copy. Obtain approval before deployment or catalogue repair. No live changes.
## TODO-F04 · 2026-12-30

Implemented saved-search alert preview on `feat/TODO-F04-alert-preview`, stacked on `feat/TODO-F03-alert-delivery` (`5b926a1`) in `/tmp/opencode/todo-f04-wt`. Adds no migration and leaves the live checkout untouched. Pending push, merge and deploy (full suite interrupted by harness timeout/server restart).

`job_alert_service.match_alert_jobs` is now the single shared matching path for delivery and preview. `preview_alert_matches` runs the same query/filter/recency/paging rules read-only, returns count and top five results with the frequency window, and explains empty results (`no_matches`, `outside_window`, `high_confidence_only`). New signed-in `POST /api/users/job-alerts/preview` serves it, and the homepage alert form has a **Preview matches** button that safely renders results and the empty explanation without creating an alert. Tests: `test_job_alert_preview.py` (5) and the preview flow in `seeker_flows.cjs`.

Checks: Ruff check clean; Ruff format 338 files; `node --check frontend/js/main.js`, `seeker_flows.cjs`, `frontend_audit_ui.cjs` passed; targeted alert/dashboard pytest 26 passed. The full backend suite was attempted twice but terminated by the harness timeout/server restart before completing; it is not claimed as passed. Focused alert/dashboard tests and node flows passed. `git push -u origin feat/TODO-F04-alert-preview` failed with exit 128 (`git@github.com: Permission denied (publickey)`); the branch remains local pending SSH access. Deploy after TODO-F03 (migration `e1f2a3b4c5d6` and timer apply to F03; F04 has no schema or timer change). Next open item after TODO-F03/F04 review is TODO-F05.

## TODO-F03 · 2026-12-29

Implemented real job-alert delivery and the in-app notification center on `feat/TODO-F03-alert-delivery` (worktree `/tmp/opencode/todo-f03-wt`, based on `main` `81fb181`; local commit). Not merged or deployed; the live checkout was left untouched. Push is blocked by the missing GitHub SSH key.

The shared `services/job_alert_service.py` now runs from both `python -m cli job-alerts` and the legacy Celery task. It matches active alerts with saved-search filters, writes one `UserNotification` and a unique `(alert_id, job_post_id)` `job_alert_delivery` ledger row, and enforces immediate/daily/weekly windows so timer reruns are idempotent. Email is attempted only when `SMTP_USER`/`SMTP_PASSWORD` are configured and includes a signed unsubscribe link; otherwise delivery status honestly records `not_configured`. Paused/deleted alerts stop; API pause/resume/unsubscribe routes, notification read-state/delivery fields, dashboard mark-read/mark-all-read UI and homepage alert frequency/email/pause controls are added. WhatsApp alert delivery stays out of scope and new alerts reject WhatsApp; legacy rows report `not_configured` without Twilio credentials.

Deployment steps after review/merge: run `alembic -c backend/alembic.ini upgrade heads` (new head `e1f2a3b4c5d6`), install/enable `nextstep-job-alerts.timer` (every 15 minutes), verify one scheduled run, and approve SMTP configuration before claiming email delivery. `PLAN.md` records TODO-F03 as Draft and notes the migration ordering with TODO-F02/EMB-02 drafts.

Checks: Ruff check clean; Ruff format 337 files formatted; full isolated suite `DATABASE_URL=sqlite:// /tmp/ns-pay02-dev/bin/pytest -q -p no:warnings backend/tests` -> 988 passed in 488.24s; final focused alert tests 12 passed; targeted scheduling/migration tests passed; `node --check` on `main.js`/`dashboard-ui.js`; `node backend/tests/seeker_flows.cjs` and `frontend_audit_ui.cjs` passed. See [ChangeMap](changemap.md#todo-f03--real-job-alert-delivery-and-in-app-notification-center-2026-12-29).

Push attempt: `git push -u origin feat/TODO-F03-alert-delivery` failed with exit 128: `git@github.com: Permission denied (publickey).` / `fatal: Could not read from remote repository.` The branch remains local pending SSH access. Next open item after TODO-F03 review is TODO-F04 (preview alert matches using the same matching rules).

## ML-EVAL-01 · 2026-12-27

The [register](PLAN.md) now has 60 open rows. See [vacancy evidence](docs/vacancy-extraction-review.md) for jobs 3991 and 3990. Start the extraction work with EXTRACT-01 and EXTRACT-02. Compare skills on role-only text under EXTRACT-04 before any EXTRACT-03 repair. Keep ML-EVAL-01 open until people review the frozen cases. Existing AUD-01 and TODO-F02 work remains in place.

Both reproduction cases, aggregate SQL, pinned Ruff checks and 977 SQLite tests passed. Documentation and task tracking only. No application deployment, external model submission, data writes or production backfill.

## OPS-28 · 2026-12-27

Use the [master task register](PLAN.md) for current work. It contains 46 open rows, including 11 feature items and eight management and design tasks. Start with the AUD-01 analysis download decision. Continue the existing TODO-F02 draft while that decision is pending. Review the [migration dependencies](PLAN.md#draft-migration-dependencies) before integrating TODO-F02 or EMB-02. The M-08 changes at `8b8ef80` are separate from this documentation update.

All 977 isolated backend tests, both Ruff checks, register reconciliation and link checks passed. No application, production data or service changes were made. Keep the prior working directories, stashes and site-local files intact.

## OPS-27 · 2026-12-27

Deployed `a3b4345` to GitHub and live main. The backend restarted at 18:11 UTC. Production is on `d0e1f2a3b4c5`. No account lacked a token version, and the migration preserved all 3,991 jobs and 1,743 stored fingerprints. All 17 public HTTPS checks passed, including frontend parity, protected routes, query limits, semantic analyst search and the economics, Excel and Nairobi journey. The scheduled pipeline at 18:11 completed successfully after seven JobWebKenya detail fetches failed on the noon run.

Private rollback files are under `/home/nextstep.co.ke/private-backups/OPS-27-78VhLHBP`. The verified bundle and manifest cover all 54 fully merged, unattached local branches removed. Eight missing worktree registrations were pruned. No existing working directory, stash or site-local untracked file was removed. The next scheduled pipeline starts with the new dedupe code. Check its audit before considering any historical backfill.

Integrated the ten pending main commits, nullable user fields, AUD-37, FEAT-01 and TODO-F01 on `feat/OPS-27-audit-sync`. TODO-F02 pointed at the same commit as TODO-F01 and supplied no separate profile-completion implementation. Preserve the unpublished local files, prior stashes and independent working directories.

Release checks covered all 977 backend tests across the full run and corrected retests, Ruff, the frontend harnesses, PostgreSQL migration rehearsal and simultaneous refresh/reset claims. See [deployment](docs/deployment.md) for the four revisions and rollback constraints.

## OPS-25 · 2026-12-27

Released `ab52d6e` to GitHub and live main. The backend restarted at 09:26 UTC. The production schema is still `d5e6f7a8b9c0`. The six timers will use the new pipeline on their next runs. Check the first scheduled pipeline audit through the administrator report. No catalogue backfill ran.

Ruff passed. The integrated SQLite run passed 900 tests. Later changes passed 48 focused tests and two scraper tests. The three Node harnesses, synthetic PostgreSQL aggregates and public response fixtures passed. All 11 HTTPS checks passed. The guest economics, Excel and Nairobi query also returned two results. The admin pipeline and ingestion reports both require authentication.

The site deployment identity works for GitHub SSH. AUD-37 is separate at `9aa9748` and needs review and an approved migration window for session revocation and salary events. The catalogue walkthroughs are design documents. Preserve the named OPS-25 stash and unrelated untracked files. The Pilot CLI was unavailable, so the task record and both handoffs were updated directly.

## PAY-04 · 2026-12-27

Paystack accepted the production credentials on a read-only API call. Restarted the backend to load the live configuration. Public health and database status were healthy. The callback and its script matched the release. A locally signed non-payment ping returned 200 and was ignored. Missing and invalid signatures returned 401, as did an anonymous order status request. The order count was unchanged. No payment was initiated.

No named endpoint or delivery history was visible through Paystack's API. A default dashboard URL is separate. AUD-09 remains open for provider-originated delivery and the complete checkout flow.

Ruff lint and format, the Node callback harness and 39 isolated SQLite payment and subscription tests passed. Application files are unchanged from the release with 799 passing tests.

## PAY-03 · 2026-12-27

Integrated the Paystack-only checkout from `9a64da4` with the FE-01 follow-up from `5a1f5cf` on `feat/PAY-03-live-integration`. Kept the job detail links and sign-in fixes. Resolved the handoff log by keeping the latest FE-01 record and the PAY-02 record. The combined backend and frontend match the isolated run with 799 passing tests. Ruff lint and formatting, Node payment callback, frontend audit and seeker flows passed again.

Deployed `7352c0e` on GitHub and live `main`. Restarted `nextstep-backend.service` without a migration. The database preflight found zero payment orders. All 17 HTTPS checks passed. The served payment page and four payment scripts match the release. The Paystack webhook rejected an unsigned ping with 401 and all three retired webhooks returned 404. The owner status endpoint and account endpoint required sign-in. Health, dashboard, homepage and search returned 200. Chromium confirmed the cancelled and missing-reference views over public HTTPS.

Production checkout remains disabled with the test key. No live charge or production order was created. A hosted staging checkout and provider-signed delivery remain open under AUD-09. Follow [payments](docs/payments.md) for separate live credentials and webhook configuration.

Continue the unrelated sign-in work on `feat/audit-remediation-2026-12-27` at `/home/nextstep.co.ke/.cache/audit-remediation-20261227`. All eleven files were verified after moving. A second copy is in the named PAY-03 stash. Production has no `users.token_version` column. Coordinate that migration separately.

## PAY-02 · 2026-12-27

`feat/PAY-02-paystack-only` on `e12408b` replaces all payment integrations with Paystack hosted card and mobile money checkout. No deployment or production payment was performed. A sandbox checkout initialized and a separate successful M-Pesa test settled once through two verification calls. The local callback passed. Paystack's browser verification page prevented automated hosted checkout completion.

Ruff check and format passed. The isolated SQLite suite on 5a1f5cf with the payment patch had 799 passed. The payment, paywall and frontend tests on the release branch had 51 passed. Node callback, frontend audit and seeker flow checks passed. Chromium verified the local callback with simulated responses.

Use a public HTTPS staging deployment and isolated database to verify the hosted checkout and signed webhook delivery. Reconcile prior pending orders before cutover. Production requires a live key and separate webhook configuration. See [payments](docs/payments.md). Keep private environment values out of Git.

## FE-01 · 2026-12-27

Committed the pending frontend audit fixes on `feat/FE-01-frontend-audit-fixes`, stacked on SEO-03 `e0178ef`. The public job detail API returns `posted_at` and safe action links (`action`, `apply_url`) from `services/job_links`; career pathways and skills-gap scan return provenance and salary sample fields; auth callback, job detail, dashboard and payment callback use external scripts and event listeners; Google sign-in keeps a same-site `?next=` across the round trip; upgrade buttons call `/users/subscription/checkout` with `professional_monthly` and Pesapal.

Follow-up commit on the same branch: search cards link titles to the public `job-detail.html?id=` page; `beta-admin.html` authenticates through `session.js`/`/api/auth/me` admin check with refresh, surfaces errors and removes inline handlers; `beta.html` resets its submit state and matches server confirmation copy; reset/error/private pages gain metadata, `noindex` and accessible labels; `main.js` opens the auth modal for `?auth=signin|signup` without requiring `?next`; `403.html` points to `?auth=signin`; career-pathway salary ladder rows expose sample size and low-confidence notes.

Checks: Ruff check and format clean (303 files formatted); targeted tests green (`test_frontend_audit_fixes.py`, `test_career_pathways_endpoint.py`, `test_skills_gap_scan_endpoint.py`, `test_dashboard_boot_integration.py`, `test_pesapal_payments.py`, `test_beta_admin_ui.py`, `test_beta_signup.py`, `test_google_oauth.py` -> 46 passed; final four-module run -> 18 passed); `node --check` on all frontend JS; `node backend/tests/frontend_audit_ui.cjs` and `node backend/tests/seeker_flows.cjs` pass. Push is blocked by missing GitHub SSH key (`Permission denied (publickey)`), so commits `5fb6ac6` and the follow-up remain local. Not merged and not deployed; no live browser check because Chrome/Playwright is unavailable. Root `.htaccess`, root `index.html` (inert AUD-01 stopgaps), `.kilo/` and unrelated docs remain uncommitted. Next open queue items: DS-06 notebook label wiring, EMB-02, AUD-21 runtime check.

## DES-26 · 2026-12-22 · Design review

[Workspace walkthrough](docs/design/README.md) on `feat/DES-26-workspace-walkthrough`, based on PLAN-25. The standalone mockup uses synthetic data, simulated edits and a short seeker path. No production implementation or deployment. Next decision is whether the overview, evidence and correction scope are clear on both desktop and mobile.

Chromium passed at 320, 390, 736 and 1024 pixels. Checked company linking and creation, mapping, undo, simulated read-only mode, source drafts, saved jobs, search, Back and Forward, failed save and retry, and absence of external requests. Ruff lint and format passed. Backend and frontend files match the OPS-24 test baseline (757 passed, 12 spaCy skips). Pilot CLI unavailable.

## PLAN-25 · 2026-12-22 · Draft for review

[Staff and seeker navigation plan](docs/plans/2026-12-22-management-and-seeker-navigation.md) on `feat/PLAN-25-management-navigation`. Reviewed current permissions, screens and normalization logic against a read-only aggregate snapshot. Proposed starting with the missing-company queue and one reversible correction, followed by title mapping and source history. Preserve MGT-06 for county reporting. Next decision is the first walkthrough and who may publish corrections. No application, data or permission changes.

Ruff lint and format passed. All 35 management tests passed against isolated SQLite. The backend and frontend match the OPS-24 suite baseline of 757 passed and 12 spaCy skips. Pilot CLI unavailable. Task state recorded in the tracked planning file.

## OPS-24 · 2026-12-22

Rebuilt 2,823 active job vectors with e5-small-v2 and the passage prefix in batches of eight. The service role now has SELECT on the embedding model registry. A private PostgreSQL archive of the prior registry and vectors passed checksum and archive read checks before replacement. The rebuild replaced 505 existing vectors. Read-only verification found 2,823 distinct eligible jobs with finite 384-dimensional unit vectors and zero missing. Another 129 active jobs had no usable description.

The embedding timer uses offline inference and `--require-semantic` so a failed model load or invalid batch cannot write fallback data. The installer leaves shared temporary files alone. The wrapper preserves lock file contents. Initial regression checks failed as expected before the fix. Ruff check and format, shell syntax, 50 targeted tests, systemd verification and production CLI help passed. The isolated SQLite suite passed 757 tests with 12 skips for the missing spaCy English model.

Verified `2db2b9a` on GitHub main and `feat/OPS-24-semantic-schedule`. All six production timers are enabled and active. Their service and timer files match the repository. The shared application-owned lock directory is configured in the service environment. The installed embedding service ran successfully with zero pending jobs. The other five jobs were left on their schedules. Next check their first completion logs and investigate the 129 active jobs without usable text.

The restarted backend passed public health, market pulse, keyword and degree search checks. The analyst query scored five results using the 384-dimensional registry model with degraded mode off. Anonymous account and management requests returned 401. The rollback archive and previous timer configuration are outside the web root in the private OPS-24 backup directory.

## OPS-23 · 2026-12-22

Restarted `nextstep-backend.service` on the owner's request at 07:23:52 UTC with GitHub main `63958c1`. Runtime checks passed for 50 dependencies. PostgreSQL was already at Alembic head `d5e6f7a8b9c0`. The new process passed local and public health checks. HTTPS matched all 12 changed frontend assets byte for byte. Analyst and economics degree searches returned results. Market pulse returned 200. Anonymous management overview, market and account requests returned 401. No startup errors observed.

Ruff lint and format passed. The application tree matches the tested OPS-22 code (755 passed and 12 spaCy skips). No migration, dependency install, timer change or re-embedding was performed. The next operator decision is the DS-01 vector rebuild and scheduled updates. Of 2,952 active jobs, 2,823 had usable descriptions. Only 505 active jobs had canonical vectors. The only installed NextStep timer was the pipeline timer.

## OPS-22 · 2026-12-22

Verified `9fd262f` on `origin/feat/OPS-22-integration` including all 27 published feature tips checked on 2026-12-22. The release target is main. Backend tests passed 755 with 12 skips for en_core_web_sm. Ruff, Node and shell checks passed. Pilot CLI was unavailable. Handled session continuity in the tracked logs.

Before deployment, review the migration through d5e6f7a8b9c0 with a backup, configure an application-owned shared lock directory per docs/runbook.md and plan the e5 vector rebuild. No services, runtime dependencies, database or timers changed in this task.

Review follow-ups for unpublished work

- PIPE-06 at 07b46dc returns the stored audit unchanged through _last_pipeline_audit. Filter nested fields and remove analytics free text from the response. Test with a synthetic message.
- EMB-02 builds its IVFFlat fallback before backfilling the vector column. Load vectors first and check the index on PostgreSQL.
- Reconcile the draft GOV-01 government-only ingestion job with PIPE-04's dedicated ingestion timer to prevent duplicate source runs. The local AUD-26 through AUD-31 branch remains separate.
- DS-05 anchors growth windows to the last posting date. Check stale feeds before treating the result as the current calendar week. Next operational check is AUD-21 runtime verification.

## REPO-01 · 2026-12-20

Combined the seeker interface and account work with the audit fixes for signing keys, deduplication and scoring, plus pipeline locking, logging and the embedding migration. The merge includes all 40 reviewed feature branch tips. The four guest search follow-ups use GUEST-01 through GUEST-04 because their original audit numbers overlap existing work.

Ruff, Node and Chrome passed. The complete backend suite had 565 passes and 12 skips. [Combined checks](https://github.com/Simonwafula/Next_step/actions/runs/50657217427). The temporary CI workflow stays outside main.

This change covers GitHub only. No server changes or production migrations were run. Before deploying, verify the production SECRET_KEY meets the new startup requirements and review the embedding migration with a database backup. Payments remain deferred.

## 2026-12-10 (T-SEARCH-QUEUE)

The guest search findings and four open tasks are in `AGENTS.md` and `changemap.md`. Start the search work with the ten-query baseline (GUEST-01), then implement GUEST-02 through GUEST-04. Repeat the review on the same inputs. Follow the existing per-issue push and remote verification rule.

## UI-01 · 2026-12-20

Branch `feat/UI-01-seeker-experience` builds on `feat/SEEK-02-seeker-accounts`. Frontend work and isolated checks are complete.

Updated the homepage, account forms, dashboard, skills scan and career pathways on top of SEEK-02. Show recent openings on arrival, keep location optional, and place jobs before hiring trends. Added compact navigation, keyboard controls, dashboard tab labels, profile links and a stage selector for the application tracker. No payment changes.

Ruff, Node and Chrome passed. The backend suite had 521 passes and 12 skips. Chrome checked widths of 320, 390, 768, 1024 and 1440 pixels with temporary SQLite and exercised signup, profile edits, sign-in, renewal, filters, saved jobs, alerts, moving a tracked application to Interview and logout. Screenshots use sample data. Google tests used a simulated provider. [Checks](https://github.com/Simonwafula/Next_step/actions/runs/50655509017) and [temporary screenshot archive](https://github.com/Simonwafula/Next_step/actions/runs/50655776455/artifacts/17377933607).

Deployment is BLOCKED. Even pwd fails before startup with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Changes are on a GitHub feature branch. After workspace access is restored, review the combined branch, follow the production runbook and smoke-test on the deployed origin.

## SEEK-02 verification · 2026-12-20

The combined branch `feat/SEEK-02-seeker-accounts` includes SEEK-01. Closed the missing dashboard grid element so Profile opens independently of Plan, and materialized job match rows through the application database adapter. Ruff lint and format passed. The full backend suite passed with 521 tests passing and 12 skipped. Node regressions and the Playwright test with Chrome at 390 × 650 passed. CI used temporary SQLite, disabled transformer downloads and simulated the Google provider. No deployment or real payment, Google provider, or outbound mail tests. Local commands still fail before startup while bwrap tries to create the protected .git path. [CI logs](https://github.com/Simonwafula/Next_step/actions/runs/50653329573).

Run `node backend/tests/seeker_flows.cjs` for the request and UI regressions. In a test environment with Playwright and Chrome, run `PYTHONPATH=backend python backend/tests/seeker_browser.py` for signup, profile editing, re-login, renewal, search, saving, tracking, alert creation and logout against a temporary SQLite database.

## SEEK-02 · 2026-12-20

Branch `feat/SEEK-02-seeker-accounts`. Stacks on verified SEEK-01 branch head 898a94b. Signup and profile now commit together. Edits preserve skill scores and secondary locations. Shared session renewal covers seeker pages. V8 simulations passed for search, registration, login failure and success, logout, session renewal and profile edits. Google provider round trip pending. Local shell blocked by `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Run Ruff and pytest with isolated SQLite before release. No production change.

## SEEK-01 · 2026-12-20

Branch `feat/SEEK-01-search-alerts`. Search and alerts share refinements. Added paging, batch matches and stale-response checks. Simulated empty, overlapping and paginated searches passed in V8. Run `node backend/tests/seeker_flows.cjs` to repeat. Local shell blocked by `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Run Ruff and pytest with isolated SQLite before release. No production change.
## 2026-12-22 (DS-05 LMI small samples)

Branch `feat/DS-05-lmi-small-samples`, stacked on `feat/DS-04-retraining-loop`, not merged or deployed. `services/lmi.py` now returns `insufficient_data` for growth when either week has fewer than 6 posts, compares the latest week with the same week one month earlier, uses a ±10% trend band, fetches 35 days for growth in market trends, requires 6+ mentions in both periods for trending skills, and uses the salary midpoint when both bounds exist (weekly and salary insights). New test `backend/tests/test_lmi_small_samples.py` (6 tests) fails on old code and passes on new code. Next open item: DS-06 circular seniority label.

## 2026-12-22 (DS-04 retraining loop)

Pushed to `origin/feat/DS-04-retraining-loop` (head `9392054`).

Branch `feat/DS-04-retraining-loop`, stacked on `feat/DS-03-ranker-gate`, not merged or deployed. Retraining now uses data after the last training date, requires the DS-03 gate and label/feature drift bounds, keeps the previous model and registry entry for `cli ranking-rollback`, and supports `cli train-ranking --dry-run` with a window/counts/gate/drift report. Ranking-train timer template is weekly Monday 03:00 UTC; all systemd unit templates now use live user `nexts6451`. Timers are still not installed live and need owner approval. No production ranker was retrained. Next open item: DS-05.

Deploy note for DS-04: after merge, pull, backend restart, and owner approval, install the weekly ranking-train timer and the daily drift timer; run `cli train-ranking --dry-run` in the live service environment first to check the report.

## 2026-12-22 (DS-03 ranker features and gate)

Pushed to `origin/feat/DS-03-ranker-gate` (head `272fdb6`).

Branch `feat/DS-03-ranker-gate`, stacked on `feat/DS-15-metric-registry-live`, not merged or deployed. Search logs now store serve-time feature vectors, and the trainer evaluates served sessions with a time-based holdout (precision@10, NDCG@10, AUC), stores the metrics with `record_ranking_train`, rejects a candidate worse than the similarity sort or the current model, and records a named feature subset, contract version, and training window. The old model file stays when a candidate is rejected. No production ranker was retrained. Next open item: DS-04 retraining loop.

Deploy note for DS-03: merge, pull, and restart the backend (owner-approved). Session-id joins and serve-time feature logging only fill for new searches after the DS-13 and DS-03 code is live; old logs keep `session_id=NULL` and `result_features={}`.

## 2026-12-21 (DS-15 live metric registry)

Pushed to `origin/feat/DS-15-metric-registry-live` (head `8010cf1`).

Branch `feat/DS-15-metric-registry-live`, stacked on `feat/DS-14-admin-model-reports`, not merged or deployed. The metric registry now reports live salary coverage, baseline family count, and `ranking_model_loaded` instead of an in-process snapshot that nothing filled. The drift and ranking-train timers are still not installed live. Owner approval is needed to install the drift timer; the ranking-train timer must wait for the DS-03/DS-04 gate. Next open item: DS-03 ranker features and gate.

Deploy note for DS-13 to DS-15: they are live only after merge, pull, and backend restart (owner-approved). Live evaluation keeps returning zero examples until the new code records session ids and new searches and applies arrive.

## 2026-12-21 (DS-14 admin-only model reports)

Pushed to `origin/feat/DS-14-admin-model-reports` (head `e7141fc`).

Branch `feat/DS-14-admin-model-reports`, stacked on `feat/DS-13-search-session-id`, not merged or deployed. The algorithm registry, feature contract, metric registry, embedding mode, quality dashboard, and evaluation routes now need an administrator (401 anonymous, 403 ordinary, 200 admin). Next open item: DS-15 live metric report.

## 2026-12-21 (DS-13 search session id join)

Pushed to `origin/feat/DS-13-search-session-id` (head `15b7e17`).

Branch `feat/DS-13-search-session-id`, stacked on `feat/DS-02-salary-from-data`, not merged or deployed. Search logs now store the visitor `ns_session` cookie id (set on first search, reused on apply), so offline evaluation can join searches to applies. Next open item: DS-14 admin-only model reports.

## 2026-12-12 (DS-02 salary from data)

Branch `feat/DS-02-salary-from-data`, stacked on `feat/DS-01-e5-prefixes`, not merged or deployed. Salary estimates now come from stored salary rows: percentile bands (p25/p75 of posted midpoints) per role family and seniority, shrunk to the global median when the group has fewer than 8 rows, with `sample_size`, `method`, and `low_confidence` in the result. Confidence is a function of the sample size, not a fixed add-up. Search cards now include `salary_sample_size`. The old hand-set bands remain only as a fallback when the database has no salary rows (`method="heuristic"`, confidence 0.25). Next open item: DS-03 ranker features and gate.

## 2026-12-12 (DS-01 e5 prefixes)

Pushed to `origin/feat/DS-01-e5-prefixes` (head `b9a30ec`).

Branch `feat/DS-01-e5-prefixes`, stacked on `feat/AUD-08-order-model`, not pushed. Query and document text now both carry the e5 instruction prefix through one helper pair in `backend/app/ml/embeddings.py`. Stored job vectors are old and unprefixed: after deploy, run `python -m cli embed --force` in the service environment, then restart `nextstep-backend.service` (operator-approved). The old backend already sends `query: `, so the backfill is safe to run before the restart. Next open item: DS-02 salary from data.

## 2026-12-12 (T-ML-PLAN model quality plan)

Docs only, not committed. Added a ranked 12-item queue (DS-01 to DS-12) and seven continual-improvement rules to `AGENTS.md`, with acceptance checks. Highest items: the missing e5 `passage:` prefix, hand-set salary confidence, and the ranker gate. Do not retrain the production ranker until DS-03 and DS-04 are done. Next open item: DS-01. Branch not created; suggested branch `feat/DS-01-e5-prefixes` for the first fix.

## 2026-12-10 20:45 (AUD-12 Google sign-in)

Branch `feat/AUD-12-google-sign-in`, pushed and not merged. The code is fixed and tested (see changemap). Next: the owner adds the three `GOOGLE_OAUTH_*` keys to `/home/nextstep.co.ke/.env`; then merge to `main`, `git pull` in the live tree, restart `nextstep-backend.service` (operator-approved), and run a real browser sign-in. Next open issue: AUD-10.

## 2026-12-10 (T-AUDIT-PLAN)

The audit remediation queue is in `AGENTS.md`. All 15 issues are open. Coordinate AUD-01 with the hosting operator and start AUD-02 in the application. Push each verified issue solution and confirm its remote commit before moving on. Planning branch: `feat/T-AUDIT-PLAN-continuation`.

## 2026-05-27 (T-PUBLIC-INTEL-010: Public Market Pulse Widget)

Branch: `main`

Commit: `pending`

### Summary
- Added public `GET /api/analytics/market-pulse` for a capped query/title-driven market pulse.
- The public response includes matched job count, confidence note, recent posting-volume buckets, top skills, top companies, and top sectors.
- Added a compact homepage `Market pulse` panel in the search results area.
- The panel loads a default signal on page load and refreshes from the current search query.
- Added focused tests for empty data, query-filtered output, and public window limits.

### Tests Run
- `backend/venv3.11/bin/ruff format --check .` -> `253 files already formatted`
- `backend/venv3.11/bin/ruff check .` -> `All checks passed!`
- `node --check frontend/js/main.js`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py` -> `64 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q` -> `394 passed, 1 skipped`

### Remaining Next Step
1. Commit and push `[T-PUBLIC-INTEL-010] Add public market pulse widget`.
2. Later, use the same response contract behind a cached materialized view if public traffic makes direct rollups expensive.

## 2026-05-27 (T-OPS-INTEL-010: Operations Intelligence Dashboard)

Branch: `main`

Commit: `pending`

### Summary
- Added a protected operations-intelligence rollup at `GET /api/admin/analytics/operations`.
- The endpoint supports job-title/query filtering, optional role-family filtering, `daily`/`monthly`/`quarterly`/`annual` buckets, and configurable windows.
- The response includes posting-volume series plus top skills, companies, titles, sectors, locations, source mix, salary medians, date range, and confidence metadata.
- Added the Admin → Analytics UI panel with query/period/window controls and visual posting-volume, top-skills, and top-companies charts.
- Repaired the active Ruff wrapper target by installing `ruff==0.14.14` into `/home/nextstep.co.ke/.venv`.

### Tests Run
- `backend/venv3.11/bin/ruff format --check .` -> `253 files already formatted`
- `backend/venv3.11/bin/ruff check .` -> `All checks passed!`
- `node --check frontend/js/admin.js`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py` -> `61 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q` -> `391 passed, 1 skipped`

### Remaining Next Step
1. Commit and push `[T-OPS-INTEL-010] Add operations intelligence dashboard`.
2. If this dashboard becomes heavy on production data, promote the same response contract to a materialized analytics mart instead of changing the frontend.

## 2026-04-25 (T-MERGE: Main Branch Consolidation)

Branch: `main`

Commit: `pending`

### Summary
- Merged all remote branches not yet in `main`: search quality signals, market baselines, candidate evidence/provenance, skill verification, and seniority rollout.
- Kept the current dirty feature worktree untouched by performing the merge in `/tmp/nextstep-main-clean`.
- Preserved the frontend-downloadable analysis outputs at `frontend/assets/analysis_outputs/`.
- Resolved merge fallout in analytics skill normalization, search degraded-mode response shape, archived logo file modes, and append-only handoff logs.

### Tests Run
- `backend/venv3.11/bin/ruff format --check .` -> `253 files already formatted`
- `backend/venv3.11/bin/ruff check .` -> `All checks passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q` -> `388 passed, 1 skipped, 7 warnings`

### Remaining Next Step
1. Push `main` after committing the merge-fix and verification log updates.
2. The original `/home/nextstep.co.ke/public_html` worktree still has unrelated uncommitted local changes; review separately before any cleanup.

## 2026-04-18 (T-1A12 Action 2: Reviewed Seniority Audit Set)

Branch: `feat/T-1A12-seniority-rollout`

Commit: `pending`

### Summary
- Completed `T-1A12 Action 2` by adding [seniority_review_sample.csv](/home/nextstep.co.ke/public_html/data/samples/seniority_review_sample.csv) and [seniority_labeling_guide.md](/home/nextstep.co.ke/public_html/docs/seniority_labeling_guide.md).
- The reviewed sample is a repo-safe silver set:
  - `20` rows total
  - balanced `5` per current label (`Entry`, `Mid-Level`, `Senior`, `Executive`)
  - anonymized and title-centric rather than raw-description based
  - includes known lexical traps such as `sales executive` and `executive sous chef`
- Added [test_seniority_review_sample.py](/home/nextstep.co.ke/public_html/backend/tests/test_seniority_review_sample.py) to lock the sample schema, uniqueness, balanced current-label counts, and allowed value ranges.

### Tests Run
- `backend/venv3.11/bin/ruff format backend/tests/test_seniority_review_sample.py`
- `backend/venv3.11/bin/ruff check backend/tests/test_seniority_review_sample.py`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_seniority_review_sample.py`

### Remaining Next Step
1. Move to `T-1A12 Action 3` to add stronger extracted seniority features and the associated schema/test work.
2. Keep the unrelated worktree deletions, the local `notebooks/data/` artifact, and the standalone [test_search_match_explanation_skills_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_match_explanation_skills_shape.py) edit out of the Action 2 commit unless they are intentionally packaged later.

## 2026-04-18 (T-1A12 Action 1: Production Seniority Policy)

Branch: `feat/T-1A12-seniority-rollout`

Commit: `pending`

### Summary
- Completed `T-1A12 Action 1` by adding [seniority_rollout_policy.md](/home/nextstep.co.ke/public_html/docs/seniority_rollout_policy.md).
- The policy chooses `internal_only` for **model-predicted** seniority in the current rollout:
  - allowed now as a bounded internal signal in ranking, recommendations, and alert ordering
  - deferred for user-facing `Likely ...` labels until reviewed labels, calibration, stronger offline quality, and versioned prediction storage exist
  - explicitly prohibited as a hard filter in the current phase
- Recorded the scope boundary that this applies to future predicted seniority only; existing ingestion-time [routes.py](/home/nextstep.co.ke/public_html/backend/app/api/routes.py), [search.py](/home/nextstep.co.ke/public_html/backend/app/services/search.py), and [ranking.py](/home/nextstep.co.ke/public_html/backend/app/services/ranking.py) behavior around `JobPost.seniority` remains separate.

### Tests Run
- Manual policy review against [routes.py](/home/nextstep.co.ke/public_html/backend/app/api/routes.py), [search.py](/home/nextstep.co.ke/public_html/backend/app/services/search.py), and [ranking.py](/home/nextstep.co.ke/public_html/backend/app/services/ranking.py) to confirm the rollout decision matches the current shipped seniority touchpoints.

### Remaining Next Step
1. Move to `T-1A12 Action 2` to create the reviewed seniority audit set and labeling guide.
2. Keep the unrelated worktree deletions, the local `notebooks/data/` artifact, and the standalone [test_search_match_explanation_skills_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_match_explanation_skills_shape.py) edit out of the Action 1 commit unless they are intentionally packaged later.

## 2026-04-08 (T-UX-321: Homepage Job Alerts UI)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-UX-321` by adding a real seeker-facing alerts flow on the homepage:
  - [index.html](/home/nextstep.co.ke/public_html/frontend/index.html) now includes a `Job alerts` account tab and a `Save this search` entry point in the results header
  - [main.js](/home/nextstep.co.ke/public_html/frontend/js/main.js) now pre-fills alert drafts from the current search, creates alerts through `/api/users/job-alerts`, loads existing alerts for the authenticated user, and deletes alerts from the same UI
  - [main.css](/home/nextstep.co.ke/public_html/frontend/styles/main.css) adds the small layout styles for the new alert controls and list
- Added route coverage in [test_dashboard_user_routes.py](/home/nextstep.co.ke/public_html/backend/tests/test_dashboard_user_routes.py) for:
  - creating a job alert with query/filter payloads
  - deleting a job alert

### Tests Run
- `backend/venv3.11/bin/ruff format backend/tests/test_dashboard_user_routes.py`
- `backend/venv3.11/bin/ruff check backend/tests/test_dashboard_user_routes.py`
- `node --check frontend/js/main.js`
- `node --check frontend/js/api.js`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_user_routes.py backend/tests/test_dashboard_boot_integration.py` -> `10 passed`

### Remaining Next Step
1. Move to `T-UX-330` if the next priority is expanding premium pathways and skills-gap coverage beyond the fixed role set.
2. Keep the current cleanup deletions and the standalone [test_search_match_explanation_skills_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_match_explanation_skills_shape.py) edit as separate work unless you want them packaged next.

## 2026-04-08 (T-UX-320: Homepage Search Actions)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-UX-320` in [main.js](/home/nextstep.co.ke/public_html/frontend/js/main.js):
  - homepage search cards now wire authenticated `Save` to `/api/users/saved-jobs`
  - homepage search cards now wire authenticated `Track` to `/api/users/applications`
  - `Apply` remains the direct external action, while save/track are kept as explicit seeker actions rather than being inferred from link clicks
  - saved/tracked state is preloaded so logged-in users see the right button state immediately
  - successful saves refresh the saved-jobs account panel on the homepage
- Added small supporting styles in [main.css](/home/nextstep.co.ke/public_html/frontend/styles/main.css) for card action rows and inline feedback.
- Added route coverage in [test_dashboard_user_routes.py](/home/nextstep.co.ke/public_html/backend/tests/test_dashboard_user_routes.py) for:
  - creating a saved job record
  - creating an application record with the homepage tracking source

### Tests Run
- `backend/venv3.11/bin/ruff format backend/tests/test_dashboard_user_routes.py`
- `backend/venv3.11/bin/ruff check backend/tests/test_dashboard_user_routes.py`
- `node --check frontend/js/main.js`
- `node --check frontend/js/api.js`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_user_routes.py backend/tests/test_dashboard_boot_integration.py` -> `8 passed`

### Remaining Next Step
1. Move to `T-UX-321` if the next priority is exposing real job-alerts UI from seeker-facing surfaces.
2. Keep the current cleanup deletions and the standalone [test_search_match_explanation_skills_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_match_explanation_skills_shape.py) edit as separate work unless you want them packaged next.

## 2026-04-08 (T-UX-301: Search Payload Normalization)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-UX-301` by normalizing the public search contract in [search.py](/home/nextstep.co.ke/public_html/backend/app/services/search.py) and [routes.py](/home/nextstep.co.ke/public_html/backend/app/api/routes.py):
  - canonicalized every `/api/search` response around `results`
  - preserved `jobs` as a mirrored compatibility alias at the API boundary
  - made no-result suggestion/fallback responses return the same dict payload shape instead of a bare list
- Aligned frontend search callers with the canonical payload:
  - [main.js](/home/nextstep.co.ke/public_html/frontend/js/main.js) now reads `payload.results` directly for the shipped homepage search flow
  - [api.js](/home/nextstep.co.ke/public_html/frontend/js/api.js) now returns a normalized results array to older JS consumers like [search.js](/home/nextstep.co.ke/public_html/frontend/js/search.js)
- Added regression coverage:
  - [test_search_modes.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_modes.py) now asserts the route normalizes legacy `jobs`-only payloads into canonical `results`
  - [test_search_response_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_response_shape.py) locks the no-match fallback shape

### Tests Run
- `backend/venv3.11/bin/ruff format backend/app/services/search.py backend/app/api/routes.py backend/tests/test_search_modes.py backend/tests/test_search_response_shape.py`
- `backend/venv3.11/bin/ruff check backend/app/services/search.py backend/app/api/routes.py backend/tests/test_search_modes.py backend/tests/test_search_response_shape.py`
- `node --check frontend/js/main.js`
- `node --check frontend/js/api.js`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_modes.py backend/tests/test_search_response_shape.py backend/tests/test_search_data_quality.py backend/tests/test_assignment_quality_improvements.py` -> `16 passed`

### Remaining Next Step
1. Move to `T-UX-320` if the next priority is wiring real seeker actions from homepage search cards.
2. Keep the current cleanup deletions and the standalone [test_search_match_explanation_skills_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_match_explanation_skills_shape.py) edit as separate work unless you want them folded into a follow-up commit.

## 2026-04-08 (T-UX-312: Dashboard Boot-Path Integration Coverage)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-UX-312` by adding [test_dashboard_boot_integration.py](/home/nextstep.co.ke/public_html/backend/tests/test_dashboard_boot_integration.py):
  - locks the shipped tab order and boot sequence in [dashboard.html](/home/nextstep.co.ke/public_html/frontend/dashboard.html) and [dashboard-ui.js](/home/nextstep.co.ke/public_html/frontend/js/dashboard-ui.js)
  - verifies the real route contracts used during dashboard boot for `/api/auth/me`, `/api/auth/profile`, `/api/users/recommendations`, `/api/users/saved-jobs`, `/api/users/applications`, `/api/users/notifications`, `/api/users/market-fit`, and `/api/users/applications/by-stage`
- Fixed a boot-path defect in [auth_routes.py](/home/nextstep.co.ke/public_html/backend/app/api/auth_routes.py):
  - `UserResponse.last_login` is now nullable, matching the route behavior for users who have not logged in before
  - this prevents `/api/auth/me` from failing validation during dashboard boot for first-session users
- Reviewed and kept the existing local edits in [main.js](/home/nextstep.co.ke/public_html/frontend/js/main.js) and [test_search_match_explanation_skills_shape.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_match_explanation_skills_shape.py) as separate in-flight work.
- Dropped the duplicate untracked backfill pair because [backfill_normalized_entities.py](/home/nextstep.co.ke/public_html/backend/scripts/backfill_normalized_entities.py) and [test_normalized_backfill.py](/home/nextstep.co.ke/public_html/backend/tests/test_normalized_backfill.py) already cover that normalization/backfill lane.

### Tests Run
- `backend/venv3.11/bin/ruff format backend/app/api/auth_routes.py backend/tests/test_dashboard_boot_integration.py`
- `backend/venv3.11/bin/ruff check backend/app/api/auth_routes.py backend/tests/test_dashboard_boot_integration.py`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_boot_integration.py backend/tests/test_dashboard_user_routes.py` -> `6 passed`

### Remaining Next Step
1. Return to `T-UX-301` if search payload normalization is still the next highest-priority user-path gap on this branch.
2. Keep the current docs/artifact deletions as separate cleanup; they were not included in `T-UX-312`.

## 2026-04-08 (T-UX-310/T-UX-311: Dashboard API Contract Alignment)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-UX-310` by adding `GET /api/users/market-fit` in [user_routes.py](/home/nextstep.co.ke/public_html/backend/app/api/user_routes.py):
  - returns the exact dashboard shape expected by [dashboard-ui.js](/home/nextstep.co.ke/public_html/frontend/js/dashboard-ui.js)
  - analyzes recent active jobs against the authenticated profile
  - builds deterministic missing-skill demand counts from normalized `job_skill` rows when available, with text-extraction fallback
- Completed `T-UX-311` in [user_routes.py](/home/nextstep.co.ke/public_html/backend/app/api/user_routes.py):
  - added `GET /api/users/applications/by-stage` for the shipped kanban board
  - grouped stored application `status` values into the dashboard stages `saved`, `applied`, `interview`, `offer`, `rejected`
  - updated `PUT /api/users/applications/{id}` to accept dashboard `stage` payloads and return both normalized `stage` and stored `status`
- Added focused regression coverage in [test_dashboard_user_routes.py](/home/nextstep.co.ke/public_html/backend/tests/test_dashboard_user_routes.py) for:
  - empty-profile market-fit fallback
  - populated market-fit output
  - kanban grouping
  - `stage` update compatibility

### Tests Run
- `backend/venv3.11/bin/ruff format backend/app/api/user_routes.py backend/tests/test_dashboard_user_routes.py`
- `backend/venv3.11/bin/ruff check backend/app/api/user_routes.py backend/tests/test_dashboard_user_routes.py`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_user_routes.py backend/tests/test_user_activity.py backend/tests/test_dashboard_endpoints.py` -> `66 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_subscription_paywall.py backend/tests/test_user_job_match_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py` -> `10 passed`

### Remaining Next Step
1. Start `T-UX-312` to add dashboard boot-path integration coverage now that the missing APIs exist.
2. Then return to `T-UX-301` if search payload normalization is still the next highest-priority user-path gap on this branch.

## 2026-04-08 (T-UX-300: Guided Search Logging Hardening)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-UX-300` by hardening [routes.py](/home/nextstep.co.ke/public_html/backend/app/api/routes.py):
  - serve-time logging now tolerates optional or partial authenticated-user objects via safe `id` lookup
  - logging now uses the actual search result list whether the payload shape is `results` or `jobs`
- This closes the guided-search regression surfaced during the persona coverage audit, where guided mode crashed on partial authenticated-user stubs in [test_search_modes.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_modes.py).

### Tests Run
- `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_search_modes.py -q` -> `4 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_guided_explore.py backend/tests/test_guided_advance.py backend/tests/test_guided_match.py backend/tests/test_public_apply_redirect.py -q` -> `7 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_dashboard_endpoints.py backend/tests/test_career_pathways_endpoint.py backend/tests/test_subscription_paywall.py backend/tests/test_public_apply_redirect.py backend/tests/test_search_modes.py -q` -> `71 passed`

### Remaining Next Step
1. Start `T-UX-310` to either implement `/api/users/market-fit` or remove the live dashboard dependency.
2. Then do `T-UX-311` to bring the applications kanban contract into line with the backend.

## 2026-04-08 (Persona Coverage Audit + Prioritized Gap Backlog)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Audited the current shipped implementation against the repo's actual user journeys and product surfaces:
  - Visitor / Guest: `80%`
  - Registered Job Seeker: `68%`
  - Returning User: `55%`
  - Premium Career Planner / Career Switcher: `60%`
  - Admin / Operator: `85%`
  - Employer / Recruiter: `10%`
  - Overall against the current implemented user journeys: `71%`
- Added a prioritized follow-up backlog to [changemap.md](/home/nextstep.co.ke/public_html/changemap.md) under `8.1 Persona Coverage Audit & Prioritized Gap Backlog (2026-04-08)`.
- Highest-priority follow-ups added:
  - `T-UX-300` fix guided-search auth/logging regression in `/api/search`
  - `T-UX-301` align `/api/search` payload semantics
  - `T-UX-310` implement or remove the dashboard's `market-fit` dependency
  - `T-UX-311` implement `applications/by-stage` and reconcile `stage` vs `status`
  - `T-UX-320` wire real seeker actions from homepage search results
  - `T-UX-340` explicitly decide employer/recruiter scope
- `.pilot/tasks/` does not exist in this checkout, so the backlog was recorded in `changemap.md`, which is the repo's active task ledger in practice.

### Tests Run
- `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_guided_explore.py backend/tests/test_guided_advance.py backend/tests/test_skills_gap_scan_endpoint.py backend/tests/test_user_activity.py backend/tests/test_admin_processing_endpoints.py -q` -> `18 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_search_data_quality.py backend/tests/test_skill_filtering.py backend/tests/test_search_match_explanation_skills_shape.py backend/tests/test_user_job_match_endpoint.py -q` -> `11 passed, 1 warning`
- `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_dashboard_endpoints.py backend/tests/test_career_pathways_endpoint.py backend/tests/test_subscription_paywall.py backend/tests/test_public_apply_redirect.py backend/tests/test_search_modes.py -q` -> `2 failed, 69 passed`

### Open Regression Found
- Guided search mode currently has a real regression in [routes.py](/home/nextstep.co.ke/public_html/backend/app/api/routes.py): serve-time logging assumes `current_user.id` exists.
- Failing suite: [test_search_modes.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_modes.py)
- Exact error:
  - `AttributeError: '_UserStub' object has no attribute 'id'`

### Remaining Next Step
1. Start `T-UX-310` to either implement `/api/users/market-fit` or remove the live dashboard dependency.
2. Then do `T-UX-311` to bring the shipped dashboard UI back into sync with real backend routes.

## 2026-04-08 (T-1A4/T-1A5/T-1A6: Search Quality Signals)

Branch: `main`

Commit: `pending`

### Summary
- Completed `T-1A4` by filtering user-facing `top_skills` / `skills_found` from `JobEntities.skills` through the existing confidence thresholding path in [search.py](/home/nextstep.co.ke/public_html/backend/app/services/search.py).
- Completed `T-1A5` by using `source_quality_score` and `source_quality_tier` in search results and heuristic ranking tie-breaks in [ranking.py](/home/nextstep.co.ke/public_html/backend/app/services/ranking.py).
- Completed `T-1A6` by changing search quality output from an opaque list into explicit flags plus issues:
  - `data_quality_flags.listing_page`
  - `data_quality_flags.company_noise`
  - `data_quality_flags.location_confidence`
  - `data_quality_flags.dedupe_cluster`
  - `data_quality_flags.has_rich_description`
  - `data_quality_issues` remains the issue list for ranking/display
- Extended [create_job_post_analysis_view.py](/home/nextstep.co.ke/public_html/backend/scripts/create_job_post_analysis_view.py) so the analysis materialized view also exposes `source_quality_tier` and the same listing/company/location quality columns.
- Added focused coverage in [test_search_data_quality.py](/home/nextstep.co.ke/public_html/backend/tests/test_search_data_quality.py) and updated [test_assignment_quality_improvements.py](/home/nextstep.co.ke/public_html/backend/tests/test_assignment_quality_improvements.py) for the explicit-flag shape.

### Tests Run
- `python3 -m py_compile backend/app/services/search.py backend/app/services/ranking.py backend/scripts/create_job_post_analysis_view.py backend/tests/test_search_data_quality.py`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_data_quality.py backend/tests/test_cli_data_quality_cycle.py backend/tests/test_normalized_backfill.py backend/tests/test_assignment_quality_improvements.py backend/tests/test_deduplication_url_normalization.py` -> `16 passed`

### Blockers
- `ruff` could not run here because [backend/venv3.11/bin/ruff](/home/nextstep.co.ke/public_html/backend/venv3.11/bin/ruff) is a non-executable Mach-O binary, and `/home/nextstep.co.ke/.venv` does not have the `ruff` module installed.
- Script-based Postgres validation for [create_job_post_analysis_view.py](/home/nextstep.co.ke/public_html/backend/scripts/create_job_post_analysis_view.py) failed under `sudo -u postgres` because the `postgres` OS user cannot read files in `/home/nextstep.co.ke/public_html/backend/scripts/`. Use direct `psql` execution or adjust file permissions before retrying the script.

### Remaining Next Step
1. Finish `T-1A7`: sector coverage improvement and representativeness reporting for analytics.
2. If required for strict DoD, install a Linux-compatible `ruff` or replace the broken local binary.

## 2026-04-08 (T-1A7: Representativeness Reporting)

Branch: `feat/T-1A4-1A6-search-quality-signals`

Commit: `pending`

### Summary
- Completed `T-1A7` by adding [get_representativeness_report()](/home/nextstep.co.ke/public_html/backend/app/services/analytics.py) in [analytics.py](/home/nextstep.co.ke/public_html/backend/app/services/analytics.py).
- Wired the report into [admin_routes.py](/home/nextstep.co.ke/public_html/backend/app/api/admin_routes.py) so `/api/admin/lmi-quality` now returns:
  - `representativeness.source_mix`
  - `representativeness.sector_mix`
  - `representativeness.geography_mix`
  - `representativeness.coverage`
  - `representativeness.coverage_gaps`
  - `representativeness.status`
- Added endpoint coverage in [test_dashboard_endpoints.py](/home/nextstep.co.ke/public_html/backend/tests/test_dashboard_endpoints.py) for both the normal populated response and a sparse-sector warning case.

### Tests Run
- `python3 -m py_compile backend/app/services/analytics.py backend/app/api/admin_routes.py backend/tests/test_dashboard_endpoints.py`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` -> `10 passed, 47 deselected`
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_data_quality.py backend/tests/test_assignment_quality_improvements.py backend/tests/test_cli_data_quality_cycle.py backend/tests/test_normalized_backfill.py backend/tests/test_deduplication_url_normalization.py` -> `16 passed`

### Remaining Next Step
1. Resolve the broken local `ruff` setup if strict DoD lint enforcement is required on this host.
2. Decide whether the representativeness block also needs a dedicated admin endpoint or frontend rendering beyond the existing `/api/admin/lmi-quality` payload.

### UI Follow-up
- [admin.js](/home/nextstep.co.ke/public_html/frontend/js/admin.js) now renders the `representativeness` payload inside the existing “LMI quality metrics” panel.
- [main.css](/home/nextstep.co.ke/public_html/frontend/styles/main.css) adds minimal section/gap styling so source mix, sector mix, geography mix, and coverage-gap badges are readable without changing the page structure.
- Validation: `node --check frontend/js/admin.js`

### Trend Follow-up
- [analytics.py](/home/nextstep.co.ke/public_html/backend/app/services/analytics.py) now adds `representativeness.trend_6m`, a monthly series with `sample_size`, `sector_coverage_pct`, `geography_coverage_pct`, and `top_source_share_pct`.
- [test_dashboard_endpoints.py](/home/nextstep.co.ke/public_html/backend/tests/test_dashboard_endpoints.py) now validates the presence and shape of the 6-month trend history.
- [admin.js](/home/nextstep.co.ke/public_html/frontend/js/admin.js) renders the trend series as compact cards inside the same LMI quality panel.
- Validation:
  - `python3 -m py_compile backend/app/services/analytics.py backend/tests/test_dashboard_endpoints.py`
  - `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` -> `11 passed, 47 deselected`
  - `node --check frontend/js/admin.js`

### Ruff Fix
- Root cause: [backend/venv3.11/bin/ruff](/home/nextstep.co.ke/public_html/backend/venv3.11/bin/ruff) was a checked-in macOS Mach-O binary, so linting was broken on this Linux host.
- Fix applied:
  - installed `ruff 0.15.9` into `/home/nextstep.co.ke/.venv`
  - replaced [backend/venv3.11/bin/ruff](/home/nextstep.co.ke/public_html/backend/venv3.11/bin/ruff) with a shell wrapper that executes `/home/nextstep.co.ke/.venv/bin/python -m ruff "$@"`
  - ran Ruff format on the changed Python files in this branch
- Validation:
  - `backend/venv3.11/bin/ruff --version` -> `ruff 0.15.9`
  - `backend/venv3.11/bin/ruff check ...` -> pass
  - `backend/venv3.11/bin/ruff format --check ...` -> pass
  - `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` -> `11 passed, 47 deselected`
  - `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_data_quality.py backend/tests/test_assignment_quality_improvements.py` -> `10 passed`

## 2026-03-23 (T-DS-900: DS Contract + Backlog Reconciliation)

Branch: `feat/T-DS-940-945-skill-verification`

Commit: `a713a11` `[T-DS-900] Publish DS product contract`

### Summary

**T-DS-900 — DS product contract + track selection**
- Added `docs/ds-product-contract.md` as the canonical DS control-plane contract.
- Chose `Trust-Layer First` as the primary execution track for the next 6 months.
- Set `LMI / Intelligence` as the mandatory supporting workstream.
- Published the frozen score glossary:
  - retrieval score
  - heuristic score
  - verification score
  - shortlist score
  - feedback score
- Published the mission metric tree and the intelligence metric tree.
- Published the two-track roadmap, with the trust-layer sequence as primary.

**Backlog reconciliation**
- Reconciled stale DS task statuses in `changemap.md` against existing branch commits:
  - `T-DS-920` now marked complete, including `T-DS-923/924`
  - `T-DS-930` now marked complete from already-landed candidate evidence/provenance work
  - `T-DS-940` now marked complete from already-landed assessment/verification work
- Result: `changemap.md` no longer contains open `T-DS-*` items on this branch.

### Verification
- `backend/venv3.11/bin/ruff check backend/app/api/intelligence_routes.py backend/app/services/evaluation_service.py backend/tests/test_evaluation_service.py` (pass)

### Notes
- This pass was docs/control-plane reconciliation only.
- Local `pytest` remains blocked in this checkout because the checked-in venv path only contains `ruff`.

## 2026-03-23 (T-DS-914/915/918: Evaluation Harness + Quality Dashboard)

Branch: `feat/T-DS-940-945-skill-verification`

Commit: `7839e81` `[T-DS-914/915/918] Add evaluation harness and quality dashboard`

### Summary

**T-DS-914 — Offline evaluation harness for search + recommendations**
- Added `backend/app/services/evaluation_service.py`.
- Implemented `evaluate_search_offline()` using `SearchServingLog` joined to same-session `UserAnalytics` apply events.
- Implemented `evaluate_recommendations_offline()` using `UserJobRecommendation` rows plus clicked / saved / applied outcomes.
- Added endpoints in `backend/app/api/intelligence_routes.py`:
  - `GET /api/intelligence/evaluation/search`
  - `GET /api/intelligence/evaluation/recommendations`

**T-DS-915 — Intelligence quality dashboard**
- Added `build_intelligence_quality_dashboard()` to compose:
  - baseline freshness / low-confidence stats from `get_baseline_health()`
  - source mix / sample size / coverage gaps from `get_intelligence_metadata()`
  - top role-family quality summary from `RoleDemandSnapshot` + `RoleSkillBaseline`
- Added endpoint:
  - `GET /api/intelligence/quality-dashboard`

**T-DS-918 — Ranking quality over held-out sessions**
- Added `evaluate_ranking_quality()` using held-out logged search sessions.
- Reports `precision@k`, `hit_rate@k`, `MRR@k`, and `nDCG@k` for overall and holdout sets.
- Added endpoint:
  - `GET /api/intelligence/evaluation/ranking-quality`

### Tests Written
- Added `backend/tests/test_evaluation_service.py` with focused coverage for:
  - search evaluation metrics
  - recommendation outcome metrics
  - held-out ranking split behavior
  - intelligence quality dashboard payload
  - new HTTP endpoints

### Verification
- `backend/venv3.11/bin/ruff check backend/app/services/evaluation_service.py backend/app/api/intelligence_routes.py backend/tests/test_evaluation_service.py` (pass)
- `backend/venv3.11/bin/ruff format --check backend/app/services/evaluation_service.py backend/app/api/intelligence_routes.py backend/tests/test_evaluation_service.py` (pass)
- `python3 -m py_compile backend/app/services/evaluation_service.py backend/app/api/intelligence_routes.py backend/tests/test_evaluation_service.py` (pass)

### Notes
- `pytest` is still not runnable in this checkout: the checked-in venv path only contains `ruff`, and the available system Python lacks both `pytest` and `sqlalchemy`.
- Next step is to run `pytest backend/tests/test_evaluation_service.py -q` in CI/VPS or a provisioned local venv, then commit/push this cycle.

## 2026-03-23 (T-DS-910/920: Instrumentation + Intelligence Baseline Repair)

Branch: `feat/T-DS-910-920-instrumentation-intelligence`

Commit: `323814a` `[T-DS-911/912/917/921/922/925] Instrumentation + intelligence baseline repair`

### Summary

**T-DS-911 — Serve-time feature logging (`SearchServingLog`)**
- New model in `backend/app/db/models.py`: `SearchServingLog` captures query, filters, result_job_ids, result_scores, mode per search request.
- New helper `log_search_serving()` in `backend/app/services/search.py`.
- Wired into `GET /api/search` in `backend/app/api/routes.py` — every search request now logs a serving event.

**T-DS-912/913 — Application funnel events + structured rejection reasons**
- New model `ApplicationFunnelEvent` in `backend/app/db/models.py`.
- Stages: `viewed`, `applied`, `shortlisted`, `interviewed`, `rejected`, `offered`, `hired`.
- Fields: `stage`, `actor` (user/employer/system), `reason` (from `REJECTION_REASONS` taxonomy), `details`, `meta`.
- Constants `APPLICATION_STAGES` and `REJECTION_REASONS` exported from models.

**T-DS-916 — Real serve-time training signals in ranking trainer**
- Rewrote `backend/app/services/ranking_trainer.py`:
  - `_collect_from_serving_log()`: builds training examples from `SearchServingLog` rows — real queries, real candidate sets, real scores.
  - `_collect_fallback()`: job-attribute-only features when no log data; no more synthetic `70.0`/`40.0` similarity placeholders.
  - `collect_training_data()`: tries serve-time log first, falls back gracefully.

**T-DS-917 — Real ranking features (no more stubs)**
- `backend/app/services/ranking.py`:
  - Added `_token_overlap()` (Jaccard token overlap) and `_recency_score()` helpers.
  - Feature[1] title_match: Jaccard overlap (was binary substring check).
  - Feature[2] desc_match: Jaccard over description (was hardcoded 0.0).
  - Feature[3] recency: from `first_seen` date (was hardcoded 0.5).
  - Feature[7] skill_overlap: Jaccard user_skills ∩ job_skills (was hardcoded 0.0).

**T-DS-921 — Real `RoleEvolution` computation**
- `generate_role_evolution()` in `backend/app/services/analytics.py` was a stub (deleted table, returned success with no data).
- Now computes top-K skills per role family per month from `JobEntities`, skips inactive jobs, handles dict/str skill shapes.

**T-DS-922 — Real skill share computation**
- `aggregate_skill_trends()` now computes `share = skill_count / total_skill_mentions_in_bucket`. Was hardcoded `0.0`.

**T-DS-925 — Standardised intelligence provenance**
- New `get_intelligence_metadata(db, role_family, window_days)` in `analytics.py`.
- Returns: `sample_size`, `date_range` (from/to/window_days), `source_mix` (top 5 sources), `confidence_note` (high/medium/low).

### Tests Written
- `backend/tests/test_ds910_920.py` — 38 new tests covering all of the above.
- `backend/tests/test_ranking.py` — updated title_match assertion to reflect Jaccard (was `== 1.0`, now `> 0.0`).
- `ruff check` and `ruff format --check` pass on all changed files.
- Note: `pytest` binary not available in local venv (only `ruff` is installed). Tests are syntactically valid and should pass on VPS/CI where pytest is present.

### Remaining T-DS-910/920 Tasks
- `T-DS-914`: Offline evaluation harness for search/recommendations
- `T-DS-915`: Intelligence quality dashboard
- `T-DS-918`: Ranking-quality evaluation suite (effectiveness metrics)
- `T-DS-923`: Representativeness reporting (geography, sector, coverage gaps)
- `T-DS-924`: Replace hardcoded pathways/skills-gap with market-derived baselines

### Next Steps (recommended)
1. Push branch and run pytest on VPS to verify 38 new tests pass.
2. Create Alembic migration for `search_serving_log` and `application_funnel_events` tables.
3. Start `T-DS-914` (offline evaluation harness) or `T-DS-923` (representativeness reporting).



## 2026-02-15 (T-602 monitoring hardening + signals/admin compatibility)

Branch: `feat/T-741-telegram-opportunity-ingest`

Commit: `pending`

### Summary
- Completed hardening task `T-602` by extending monitoring gates in `backend/app/services/monitoring_service.py`:
  - added operations thresholds for ingestion error rate and ingestion staleness (`MONITORING_ERROR_RATE_MAX`, `MONITORING_INGESTION_STALENESS_HOURS`)
  - added `operations` section to monitoring summary with checks/metrics/thresholds and integrated status into overall pass/warn/fail outcome
- Hardened signals flow in `backend/app/services/signals.py`:
  - idempotent aggregate signal regeneration for active windows
  - processing-log emission for `signals_aggregate` with `evidence_ids` and `evidence_links_count`
- Restored admin endpoint compatibility in `backend/app/api/admin_routes.py` for:
  - `/api/admin/lmi-scorecard`, `/api/admin/lmi-health`, `/api/admin/lmi-integrity`, `/api/admin/lmi-skills`, `/api/admin/lmi-seniority`
- Added/updated tests:
  - `backend/tests/test_monitoring_service.py` (new)
  - `backend/tests/test_signals_pipeline.py`
  - `backend/tests/test_admin_processing_endpoints.py`
- Added implementation docs:
  - `backend/docs/LMI_MONITORING_IMPLEMENTATION.md`
  - `backend/docs/LMI_QA_MONITORING_CHECKLIST.md`

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_monitoring_service.py backend/tests/test_signals_pipeline.py backend/tests/test_admin_processing_endpoints.py -k "monitoring or drift or signals or lmi"` (11 passed)

### Notes
- `changemap.md` updated to mark `T-602`/`T-602a` complete and log this implementation cycle.

## 2026-02-15 (T-741: Telegram + Opportunity Sources + Periodic Ingestion Timer)

Branch: `feat/T-741-telegram-opportunity-ingest`

Commits:
- `945fd5d` `[T-741] Add telegram + opportunity sources ingestion`
- `6e108e6` `[T-741] Add periodic sources ingestion runner`
- `a0ddd68` `[T-741] Ruff format backend`
- `cb03d93` `[T-741] Post-process sources.yaml by source`
- `1219408` `[T-741] Fix sources ingestion script imports`

### Summary
- Added a one-shot ingestion runner for `backend/app/ingestion/sources.yaml` that also runs DB-only post-processing (`backend/scripts/run_sources_ingestion.py`).
- Hardened `gov_careers` HTML connector with per-source HTTP tuning (`timeout`, `retries`, `retry_backoff_s`, `user_agent`) and updated Global South to use the dedicated listings page (`/jobs/`) (`backend/app/ingestion/connectors/gov_careers.py`, `backend/app/ingestion/sources.yaml`).
- VPS: pulled latest branch to `/home/nextstep.co.ke/public_html`, restarted backend/celery services, and confirmed `GET /health/detailed` is healthy (Postgres).
- VPS: added periodic ingestion via `systemd`:
  - `/etc/systemd/system/nextstep-ingest-sources.service`
  - `/etc/systemd/system/nextstep-ingest-sources.timer` (every 6 hours at `*:45`, with randomized delay)
- Production status:
  - `standardarena.co.ke`: ingest OK (87 total in DB)
  - `globalsouthopportunities.co.ke`: ingest OK (59 total in DB)
  - `telegram:job_vacancy_kenya`: connector deployed, but awaiting credentials in `/home/nextstep.co.ke/.env`

### Telegram Setup (Prod)
1. Generate a Telethon session string:
   - `cd /home/nextstep.co.ke/public_html/backend`
   - `source /home/nextstep.co.ke/.venv/bin/activate`
   - `TELEGRAM_API_ID=... TELEGRAM_API_HASH=... python scripts/telegram_create_session.py`
2. Add to `/home/nextstep.co.ke/.env`:
   - `TELEGRAM_API_ID=...`
   - `TELEGRAM_API_HASH=...`
   - `TELEGRAM_SESSION="..."` (quote it)
3. Run one-shot (or wait for the timer):
   - `systemctl start nextstep-ingest-sources.service`

### Tests Run
- `backend/venv3.11/bin/ruff check` (pass)
- `backend/venv3.11/bin/ruff format --check` (pass)
- `backend/venv3.11/bin/pytest -q` (217 passed, 1 skipped)

## 2026-02-15 (MVIL Tasks 7-8: Search Mode Routing + Frontend Guided UI)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 7 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
  - Extended `/api/search` mode routing in `backend/app/api/routes.py`.
  - Added mode-aware response fields: `guided_results`, `mode`, `mode_error`.
  - Enforced authentication for guided mode and wired profile fallback skills/education/current role.
- Completed Task 8 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
  - Added guided mode selector tabs and guided results panel in `frontend/index.html`.
  - Added guided mode styling in `frontend/styles/main.css`.
  - Extended `frontend/js/main.js` search flow to send `mode` and render guided cards/errors.
  - Mode tabs are shown only when authenticated and hidden when signed out.
- Added tests:
  - `backend/tests/test_search_modes.py` (new)
- Updated plan progress tracker:
  - Completed 8 / Remaining 0.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_search_modes.py` (3 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_search_modes.py backend/tests/test_guided_advance.py backend/tests/test_guided_match.py backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)
- Frontend runtime smoke:
  - `python3 -m http.server 8088` in `frontend/`
  - `curl -s http://localhost:8088/index.html | grep -E "guidedModeWrap|guidedResultsGrid|data-guided-mode"`

### Notes
- MVIL plan scope is fully implemented (Tasks 1-8).
- Backend app runtime validation with uvicorn was not possible in this environment because `uvicorn` is not installed in the available Python environments.

## 2026-02-15 (MVIL Task 6: Advance Mode API)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 6 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
- Extended guided search service in `backend/app/services/guided_search.py`:
  - added `advance_transitions()` for professional transition cards
  - computes `skill_gap`, `shared_skills`, `difficulty_proxy`, and `demand_trend`
  - includes `target_jobs` and evidence `sample_job_ids`
  - sorts transitions by feasibility (smaller skill gap first)
- Added route in `backend/app/api/routes.py`:
  - `GET /api/guided/advance`
- Added tests in `backend/tests/test_guided_advance.py`:
  - transition card shape and no-salary contract
  - difficulty classification and feasibility ordering
- Updated plan progress tracker:
  - Completed 6 / Remaining 2.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_guided_advance.py` (2 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_guided_advance.py backend/tests/test_guided_match.py backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- Next step in this plan is Task 7 (search API mode routing).

## 2026-02-15 (MVIL Task 5: Match Mode API)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 5 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
- Extended guided search service in `backend/app/services/guided_search.py`:
  - added `match_roles()` for early-career role matching
  - ranking uses skill overlap + education fit ladder
  - returns `matching_skills`, `missing_skills`, and starter job previews
  - includes profile-skills fallback handling (`UserProfile.skills` dict -> list)
- Added route in `backend/app/api/routes.py`:
  - `GET /api/guided/match`
- Added tests in `backend/tests/test_guided_match.py`:
  - ranking order + skill gaps + starter job previews
  - authenticated profile skills conversion behavior
- Updated plan progress tracker:
  - Completed 5 / Remaining 3.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_guided_match.py` (2 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_guided_match.py backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- Next step in this plan is Task 6 (Advance mode API for transition cards).

## 2026-02-15 (MVIL Task 4: Explore Mode API)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 4 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
- Added guided explore service in `backend/app/services/guided_search.py`:
  - role-level career cards from MVIL baselines
  - query matching against role families and canonical titles
  - evidence union in `sample_job_ids`
  - low-confidence signaling for small sample families
  - empty-baseline fallback message (no expensive live-query fallback)
- Added route in `backend/app/api/routes.py`:
  - `GET /api/guided/explore`
- Added endpoint tests in `backend/tests/test_guided_explore.py`.
- Updated plan progress tracker:
  - Completed 4 / Remaining 4.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_guided_explore.py` (2 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- Next step in this plan is Task 5 (Match mode API for role matching and skill gaps).

## 2026-02-15 (MVIL Task 3: Admin Refresh Endpoint)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 3 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
- Added `POST /api/admin/mvil/refresh` in `backend/app/api/routes.py`:
  - requires admin access via `require_admin()`
  - executes `refresh_all_baselines(db)`
  - returns the refresh summary payload
  - logs success/error events to `ProcessingLog` as `mvil_baselines_refresh`
- Added endpoint tests in `backend/tests/test_mvil_admin.py`:
  - unauthorized access rejection
  - successful admin execution response shape
- Updated plan progress tracker:
  - Completed 3 / Remaining 5.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_admin.py` (2 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- Next step in this plan is Task 4 (Explore mode API career cards).

## 2026-02-15 (MVIL Task 2: Aggregation Service)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 2 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
- Added MVIL aggregation service in `backend/app/services/mvil_service.py`:
  - `compute_role_skill_baselines`
  - `compute_role_education_baselines`
  - `compute_role_experience_baselines`
  - `compute_role_demand_snapshots`
  - `refresh_all_baselines` (transactional insert-then-delete with rollback safety)
- Service behavior includes:
  - mixed skill-shape normalization (`list[dict]`, `list[str]`, `dict`)
  - education normalization bins and experience banding via Python logic (SQLite-safe)
  - role family filtering (`family != "other"`, minimum 3 jobs)
  - low-confidence flagging for families with 3-9 jobs
  - deterministic active-only recency-ordered evidence job IDs
- Added tests in `backend/tests/test_mvil_service.py` covering:
  - aggregation correctness and family filters
  - mixed skill formats
  - active recency sample IDs
  - transactional rollback preserving prior rows on flush failure
- Updated plan progress tracker:
  - Completed 2 / Remaining 6.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_service.py` (2 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py backend/tests/test_mvil_models.py backend/tests/test_mvil_service.py` (11 passed)

### Notes
- Next step in this plan is Task 3 (admin MVIL refresh endpoint + runner hook).

## 2026-02-15 (MVIL Task 1: Database Models)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Completed Task 1 from `docs/plans/2026-02-14-role-baselines-guided-search.md`.
- Added four new MVIL baseline models in `backend/app/db/models.py`:
  - `RoleSkillBaseline`
  - `RoleEducationBaseline`
  - `RoleExperienceBaseline`
  - `RoleDemandSnapshot`
- Added dedicated tests in `backend/tests/test_mvil_models.py`:
  - verifies all MVIL tables exist in SQLAlchemy metadata
  - verifies required evidence fields are present and typed
- Updated plan progress tracker:
  - Completed 1 / Remaining 7.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_models.py` (2 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py backend/tests/test_mvil_models.py` (11 passed)

### Notes
- Next step in this plan is Task 2 (MVIL aggregation service) using these tables.

## 2026-02-15 (Settings Edit Guard + Audit Metadata)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added optional editor allowlist for settings edits in `backend/app/core/config.py`:
  - `ADMIN_SETTINGS_EDITORS`
- Enforced allowlist in `PUT /api/admin/lmi-alert-settings`:
  - rejects non-allowlisted admins with 403 when allowlist is configured.
- Added audit metadata capture on each settings update:
  - request IP and user-agent stored in `ProcessingLog.results.request_metadata`.
- Extended `GET /api/admin/lmi-alert-settings/history` to return `request_metadata` for each history entry.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_alert_settings or lmi_quality"` (13 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- If `ADMIN_SETTINGS_EDITORS` is empty, existing behavior remains (any admin from `ADMIN_EMAILS` can edit).

## 2026-02-15 (Alert Settings Audit History View)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added alert settings history API in `backend/app/api/admin_routes.py`:
  - `GET /api/admin/lmi-alert-settings/history`
  - returns recent settings changes (timestamp, editor, values).
- Added admin history panel in `frontend/admin.html` + `frontend/js/admin.js` to show latest settings changes.
- History panel auto-refreshes after saving controls so operators can immediately verify updates.
- Added regression coverage in `backend/tests/test_dashboard_endpoints.py` for history retrieval.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or lmi_alert_settings"` (12 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- History is backed by `ProcessingLog` records for `admin_conversion_alert_settings` and ordered by most recent first.

## 2026-02-15 (Admin Settings UI/API for Conversion Alert Controls)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added runtime settings endpoints in `backend/app/api/admin_routes.py`:
  - `GET /api/admin/lmi-alert-settings`
  - `PUT /api/admin/lmi-alert-settings`
- Settings overrides are persisted in `ProcessingLog` (`admin_conversion_alert_settings`) so ops can tune controls without env redeploy.
- Updated `GET /api/admin/lmi-quality` to use effective (override + default) alert settings.
- Updated `backend/app/services/admin_alert_service.py` to accept override inputs for threshold/cooldown/channels.
- Added admin controls panel in `frontend/admin.html` and wired load/save in `frontend/js/admin.js`.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or lmi_alert_settings"` (11 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- Current persistence uses `processing_log` as a lightweight runtime config store to avoid migration overhead.

## 2026-02-15 (Configurable Conversion Alert Controls)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added configurable conversion alert controls in `backend/app/core/config.py`:
  - threshold (`ADMIN_CONVERSION_ALERT_THRESHOLD`)
  - cooldown (`ADMIN_CONVERSION_ALERT_COOLDOWN_HOURS`)
  - per-channel toggles (`IN_APP`, `EMAIL`, `WHATSAPP`)
- Updated `backend/app/api/admin_routes.py` to compute warning status using configured threshold.
- Updated `backend/app/services/admin_alert_service.py` to respect cooldown/toggles when dispatching.
- Expanded `backend/tests/test_dashboard_endpoints.py` with:
  - configured threshold behavior test
  - channel toggle behavior test

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (9 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### Notes
- Defaults preserve existing behavior (warning threshold 5.0%, all channels enabled, cooldown 6h).

## 2026-02-15 (Conversion Warning Notification Routing)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added admin channel dispatch for conversion warning alerts:
  - New service `backend/app/services/admin_alert_service.py` sends warning notifications through:
    - in-app (`UserNotification`)
    - email (`send_email`)
    - WhatsApp (`send_whatsapp_message`)
- Added cooldown dedupe (6 hours) to avoid duplicate alerts from repeated dashboard requests.
- Integrated warning dispatch in `backend/app/api/admin_routes.py` inside `GET /api/admin/lmi-quality`.
- Expanded dashboard endpoint tests for:
  - channel delivery assertions (in-app/email/whatsapp)
  - cooldown dedupe behavior

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (7 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (9 passed)

### Notes
- Dispatch currently targets configured admin users from `ADMIN_EMAILS`; if no admin recipients are configured, notifications are skipped safely.

## 2026-02-15 (Conversion Drop-off Alerting)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added conversion drop-off alerting in admin monetization metrics:
  - `backend/app/api/admin_routes.py` now returns `revenue.conversion_alert` in `GET /api/admin/lmi-quality`.
  - Alert evaluates 7-day average conversion rate against a threshold (5.0%).
  - Returns `status`, `avg_conversion_7d`, `threshold`, and `message`.
- Updated admin summary panel:
  - `frontend/js/admin.js` now displays conversion alert state and 7-day average conversion.
- Added test coverage:
  - `backend/tests/test_dashboard_endpoints.py` validates alert presence and low-conversion warning behavior.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (5 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (7 passed)

### Notes
- This is backend-side alert signaling only; no external notification dispatch yet. Next step can wire these warnings into notification channels (email/WhatsApp/in-app) for proactive monitoring.

## 2026-02-15 (Conversion Trend Timeseries)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added time-series conversion tracking to admin monetization analytics:
  - `backend/app/api/admin_routes.py` now returns `revenue.conversion_trend_14d` in `GET /api/admin/lmi-quality`.
  - Each point includes: `date`, `upgrades`, `new_users`, `conversion_rate`.
- Updated admin UI summary:
  - `frontend/js/admin.js` now renders 14-day upgrades total and 14-day average conversion percentage.
- Expanded test coverage:
  - `backend/tests/test_dashboard_endpoints.py` includes trend-shape and non-zero upgrade assertions.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (4 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (6 passed)

### Notes
- Trend series uses persisted `subscription_upgrade` events and user creation dates, improving daily funnel visibility beyond static monthly snapshots.

## 2026-02-15 (Conversion Tracking Metrics: Free → Paid)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Implemented conversion tracking metrics for premium monetization visibility:
  - Extended `GET /api/admin/lmi-quality` in `backend/app/api/admin_routes.py` to include:
    - `upgraded_users_30d`
    - `new_users_30d`
    - `conversion_rate_30d`
    - `paid_conversion_overall`
- Added event logging for upgrade actions:
  - `backend/app/services/subscription_service.py` now records `UserNotification(type="subscription_upgrade")` when a subscription is activated.
- Updated admin dashboard rendering:
  - `frontend/js/admin.js` now shows free→paid conversion and new paid users metrics.
- Added test coverage:
  - `backend/tests/test_dashboard_endpoints.py` includes conversion metric assertions.

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview"` (5 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (7 passed)

### Notes
- Conversion metrics use explicit upgrade events (`subscription_upgrade`) rather than only current subscription tier snapshots, improving reliability of funnel tracking.

## 2026-02-15 (Payment Webhook Verification for Subscription Activation)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Added provider callback/webhook verification for production-safe subscription upgrades:
  - New router: `backend/app/api/payment_routes.py`
  - New endpoints:
    - `POST /api/payments/webhooks/stripe`
    - `POST /api/payments/webhooks/mpesa`
  - Webhook payloads are verified via HMAC signatures before activating plans.
- Extended subscription activation service:
  - `backend/app/services/subscription_service.py`
  - Added `activate_plan_by_user_id(...)` for verified webhook events.
- Added M-Pesa webhook secret config:
  - `backend/app/core/config.py` with `MPESA_WEBHOOK_SECRET` (fallback to `MPESA_PASSKEY`).

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_payment_webhooks.py` (3 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_payment_webhooks.py backend/tests/test_subscription_paywall.py backend/tests/test_career_pathways_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py` (14 passed)

### Notes
- Activation now occurs only on verified payment events; unverified/missing signatures are rejected with `403`.
- Next step is replacing placeholder checkout URLs with provider SDK/session creation and including stable reference metadata in provider payment objects.

## 2026-02-15 (Phase 1 Paywall + Subscription Checkout)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `pending`

### Summary
- Implemented the previously skipped Phase 1 paywall/payment step for premium features:
  - New subscription service: `backend/app/services/subscription_service.py`
  - New authenticated subscription endpoints in `backend/app/api/user_routes.py`:
    - `GET /api/users/subscription/plans`
    - `POST /api/users/subscription/checkout`
    - `POST /api/users/subscription/activate`
- Enforced premium access for career pathways:
  - `GET /api/career-pathways/{role_slug}` now requires `professional` subscription.
- Updated premium feature UIs to handle paywall responses and start checkout:
  - `frontend/js/skills-gap-scan.js`
  - `frontend/js/career-pathways.js`

### Tests Run
- `backend/venv3.11/bin/pytest backend/tests/test_career_pathways_endpoint.py backend/tests/test_subscription_paywall.py backend/tests/test_skills_gap_scan_endpoint.py` (11 passed)

### Notes
- Checkout endpoint currently provides provider-specific redirect URLs (Stripe/M-Pesa placeholder URLs) and an activation endpoint for post-payment state transition.
- Next step is wiring provider webhooks/callback verification before production billing launch.

## 2026-02-15 (LMI Monetization Milestones + Admin LMI Quality)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `d01868e` (`[LMI-PH1] Implement core LMI monetization milestones`)

### Summary
- Implemented LMI monetization foundations from `docs/LMI_IMPLEMENTATION_PLAN.md`:
  - Job match scoring service and endpoint:
    - `backend/app/services/matching_service.py`
    - `GET /api/users/job-match/{job_id}` in `backend/app/api/user_routes.py`
  - Salary intelligence service and estimated salary fallback:
    - `backend/app/services/salary_service.py`
    - integrated in `backend/app/services/search.py`
    - salary surfaced in result cards via `frontend/js/main.js`
  - Skills Gap Scan premium diagnostic flow:
    - `backend/app/services/skills_gap_service.py`
    - `POST /api/users/skills-gap-scan`
    - `frontend/skills-gap-scan.html`, `frontend/js/skills-gap-scan.js`
  - Career pathway products:
    - `backend/app/services/career_pathways_service.py`
    - `GET /api/career-pathways/{role_slug}`
    - `frontend/career-pathways.html`, `frontend/js/career-pathways.js`
  - Enhanced admin LMI quality metrics:
    - `GET /api/admin/lmi-quality` in `backend/app/api/admin_routes.py`
    - rendered in `frontend/admin.html` + `frontend/js/admin.js`

### Tests Run
- `backend/venv3.11/bin/pytest -q backend/tests/test_career_pathways_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py backend/tests/test_salary_service.py backend/tests/test_user_job_match_endpoint.py` (11 passed)
- `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview"` (4 passed)

### Notes
- Workspace diagnostics may still report strict line-length issues in legacy files; focused Ruff checks for modified files pass.
- New API/UI features are connected but payment integration was intentionally skipped per user instruction.

## 2026-02-15 (Embeddings Backfill Timer + Search Guard)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `be19852` (`[OPS-EMBED] Schedule embeddings backfill and harden search scoring`)

### Summary
- Added a production systemd `oneshot` + `timer` pair for embeddings backfill:
  - Templates: `deploy/systemd/nextstep-embeddings.service`, `deploy/systemd/nextstep-embeddings.timer`
  - Runs `python -m cli embed` (incremental; only jobs missing an embedding for the configured model)
- Hardened `/api/search` behavior when transformers are disabled:
  - When `NEXTSTEP_DISABLE_TRANSFORMERS=1`, semantic scoring is disabled to avoid hash-vector "similarity" randomizing ranking.
  - Scoped embedding lookup by `EMBEDDING_MODEL_NAME` (default `e5-small-v2`) to prevent multi-row issues per job.

### Ops / Deployment Notes (VPS)
- Installed on VPS as:
  - `/etc/systemd/system/nextstep-embeddings.service`
  - `/etc/systemd/system/nextstep-embeddings.timer` (every 30 minutes)
- Enabled + started:
  - `systemctl daemon-reload`
  - `systemctl enable --now nextstep-embeddings.timer`
  - `systemctl start nextstep-embeddings.service`
- Progress checks:
  - `sudo -u postgres psql -d career_lmi -tAc "select count(*) from job_embeddings;"`
  - `journalctl -u nextstep-embeddings.service -n 50 --no-pager`
- Note: API service has `NEXTSTEP_DISABLE_TRANSFORMERS=1` set via `nextstep-backend.service.d/override.conf` to keep memory stable with multiple workers. With the search guard in place, this does not degrade ranking while embeddings are being backfilled.

### Tests Run
- `backend/venv3.11/bin/ruff format --check backend` (pass)
- `backend/venv3.11/bin/ruff check backend` (pass)
- `backend/venv3.11/bin/pytest -q` (pass; 164 passed, 1 skipped)

## 2026-02-15 (Scraper Endpoints Aligned With config.yaml Spiders)

Branch: `feat/T-740-scheduled-scrape-processing`

Commit: `0593884` (`[OPS-SCRAPE] Align scraper endpoints with config.yaml spiders`)

### Summary
- Fixed a production mismatch where `/api/scrapers/run*` and Celery scraper tasks did not actually scrape anything (site keys didn’t match and the code path wasn’t using `config.yaml`).
- `backend/app/services/scraper_service.py` now:
  - Runs the same `SiteSpider` implementation used by the production pipeline (`scrapers/main.py` + `scrapers/config.yaml`)
  - Returns `jobs_scraped`/`scraped_jobs` as the number of **new rows inserted**
  - When `process_jobs=true`, triggers deterministic post-processing via `process_job_posts()` for the site’s derived domain source (e.g. `brightermonday.co.ke`)
  - Skips `migrate_sqlite_to_postgres()` when `USE_POSTGRES=true` (scrapers already write directly to Postgres)

### Tests Run
- `backend/venv3.11/bin/ruff format --check backend` (pass)
- `backend/venv3.11/bin/ruff check backend` (pass)
- `backend/venv3.11/bin/pytest -q` (pass; 174 passed, 1 skipped)

## 2026-02-14 (VPS JSON Upload + Postgres Import)

Branch: `feat/T-630-fix-json-import-postgres`

### Summary
- Fixed `backend/scripts/import_jobs_to_db.py` so it works against the production Postgres schema:
  - Always sets `job_post.attachment_flag` (NOT NULL on VPS, no server default).
  - Prevents duplicate `location` rows by selecting before insert (prod schema has no uniqueness constraint).
  - Adds in-memory caches for org/location lookups to speed up import.
- Uploaded `backend/data/migration/jobs_export.json` to VPS and verified checksum match.
- Ran the JSON import into VPS Postgres `career_lmi` and verified row counts.

### Ops / Deployment Notes (VPS)
- Upload destination: `/home/nextstep.co.ke/jobs_export.json` (sha256 match verified).
- Import command:
  - `cd /home/nextstep.co.ke/public_html/backend`
  - `source /home/nextstep.co.ke/.env`
  - `/home/nextstep.co.ke/.venv/bin/python scripts/import_jobs_to_db.py --input /home/nextstep.co.ke/jobs_export.json --batch-size 2000`
- Import results:
  - Processed: `102,169`
  - Imported: `77,669`
  - Skipped (existing): `24,500`
  - Errors: `0`
- Verified counts (Postgres `career_lmi`):
  - `job_post`: `104,690`
  - `organization`: `2,800`
  - `location`: `787`
  - `job_entities`: `27,021` (not backfilled by this import)
  - `job_embeddings`: `0` (not generated by this import)

### Tests Run
- `backend/venv3.11/bin/ruff check .` (pass)
- `backend/venv3.11/bin/ruff format --check .` (pass)
- `.venv/bin/pytest -q` (pass; 153 passed, 1 skipped)

## 2026-02-14 (Scheduled Scraping + Processing Pipeline)

Branch: `feat/T-740-scheduled-scrape-processing`

### Summary
- Added unified incremental pipeline orchestration for scheduled runs:
  - CLI: `python -m cli pipeline` (scrape sites -> ingest-incremental -> post-process -> dedupe -> embed -> analytics)
  - systemd template updated: `deploy/systemd/nextstep-pipeline.service`
  - optional Celery beat schedule: `incremental-pipeline` (guarded by `ENABLE_CELERY_PIPELINE=true`, Redis lock)
- Skill extraction: keep deterministic patterns enabled even when `SKILL_EXTRACTOR_MODE=skillner` to backstop SkillNER misses (fixes regression: Excel).

### Tests Run
- `backend/venv3.11/bin/ruff check .` (pass)
- `backend/venv3.11/bin/ruff format --check .` (pass)
- `backend/venv3.11/bin/pytest -q` (pass; 161 passed, 1 skipped)

## 2026-02-09 (Hardening & Test Coverage)

Branch: `main`

### Summary
- **T-403d**: Added 42 endpoint tests covering all analytics (public) and admin dashboard routes — overview, users, jobs, sources, operations, summaries, education mappings (CRUD), admin analytics, drift monitoring, and signals (tenders + hiring).
- **T-601c**: Implemented incremental dedup (`run_incremental_dedup`) using MinHash LSH with persistent `JobDedupeMap` tracking, and incremental embeddings (`run_incremental_embeddings`) that processes only unembedded jobs. Both wired into CLI and ProcessingLog. 10 tests.
- **T-603a/b**: Created 5-job regression fixture dataset and 34 regression tests validating title normalization, seniority, experience, education, salary parsing, skill extraction, and determinism guarantees.
- **T-731**: Created systemd service/timer templates for API server, pipeline (every 6h), and drift checks (daily) in `deploy/systemd/`.
- **T-732**: Built `backend/app/db/upsert.py` with Postgres `INSERT ON CONFLICT` + SQLite ORM fallback for jobs, orgs, and skills. Includes `bulk_upsert_jobs` convenience. 11 tests.
- Updated CLI (`backend/cli.py`): added `dedupe` command, replaced external script-based `embed` with incremental `run_incremental_embeddings`.
- **T-901**: Fixed `ruff` failures in scripts/scraper (import ordering, unused imports, formatting) so repo-wide lint passes.
- **T-902**: Implemented cookie-based auth flow (set cookies on register/login/refresh, refresh via cookie, logout clears cookies, bearer tokens still supported).
- **T-902**: Added Twilio WhatsApp webhook signature validation toggle (`TWILIO_VALIDATE_WEBHOOK_SIGNATURE`) and webhook URL override (`TWILIO_WEBHOOK_URL`) to satisfy webhook security tests.
- **T-902**: Hardened SkillNER adapter evidence building against out-of-range node indices (fixes regression + determinism tests).
- **OPS (VPS)**: Deployed latest `main` to `/home/nextstep.co.ke/public_html`, restarted `nextstep-backend.service`, and updated OpenLiteSpeed vhost to proxy `/health` to the backend (restart `lshttpd`).

### Tests Run
- `.venv/bin/ruff check backend` (pass)
- `.venv/bin/ruff format backend --check` (pass)
- `.venv/bin/pytest backend/tests/` (99 passed)
- `backend/venv3.11/bin/ruff check .` (pass, local)
- `backend/venv3.11/bin/ruff format --check .` (pass, local)
- `/home/nextstep.co.ke/.venv/bin/ruff check .` (pass, VPS)
- `/home/nextstep.co.ke/.venv/bin/ruff format --check .` (pass, VPS)
- `/home/nextstep.co.ke/.venv/bin/pytest -q` (pass, VPS; 122 passed, 1 skipped)

### Files Changed
- `backend/tests/test_dashboard_endpoints.py` (new — 42 tests)
- `backend/tests/test_incremental_processing.py` (new — 10 tests)
- `backend/tests/test_upsert.py` (new — 11 tests)
- `backend/tests/test_regression.py` (new — 34 tests)
- `backend/app/normalization/dedupe.py` (added `run_incremental_dedup`)
- `backend/app/ml/embeddings.py` (added `run_incremental_embeddings`)
- `backend/app/db/upsert.py` (new — Postgres/SQLite upsert helpers)
- `backend/cli.py` (added `dedupe` command, updated `embed`)
- `deploy/systemd/` (new — 5 unit files)
- `data/samples/regression_jobs.json` (new — fixture dataset)
- `changemap.md` (updated task statuses + log)
- `backend/app/core/config.py` (added auth cookie + Twilio webhook settings)
- `backend/app/services/auth_service.py` (bearer-or-cookie auth resolution)
- `backend/app/api/auth_routes.py` (cookie set/refresh/logout behavior)
- `backend/app/webhooks/whatsapp.py` (Twilio signature validation)
- `backend/app/normalization/skillner_adapter.py` (evidence bounds check)

### Next Steps
1. Decide on cookie-first auth for the frontend (CORS + CSRF).
2. Enable pgvector index build (`PGVECTOR_CREATE_INDEX=true`) during maintenance.
3. Remaining open items: T-500b (tender metadata normalization), T-502a (signal aggregation), T-602c (alerting hooks), T-603 (more regression fixtures).

---

## 2026-02-06 (T-800 Comprehensive Audit)

Branch: `feat/T-800-comprehensive-audit`

### Summary
- Cleaned up repo hygiene: stopped tracking `backend/venv3.11/`, removed a tracked SQLite journal, and expanded `.gitignore` for venv/artifacts/SQLite journals.
- Made backend `ruff`-clean and applied `ruff format`.
- Fixed correctness/security issues:
  - Removed `eval()` embedding parsing by adding safe `parse_embedding()` and using it in consumers.
  - Ensured embeddings are persisted as JSON strings.
  - Repaired `DataProcessingService` to match actual `JobPost` schema (use `first_seen/last_seen/description_raw`).
- Hardened the frontend against XSS by escaping API-provided fields before injecting into the DOM and restricting external links to `http(s)`.
- Implemented the audit improvement proposals:
  - Captured dev tooling (`backend/requirements-dev.txt`).
  - Hardened Twilio/WhatsApp webhook (signature validation + size guard + rate limiting).
  - Normalized “script tests” by moving smoke scripts out of pytest collection and adding real deterministic tests under `backend/tests/`.
  - Started pgvector transition via `job_post.embedding_vector` (portable type + dual-read/write + Postgres startup schema ensure + opt-in index build).
- Tests remain green.

### Commits
- `c51d696` `[T-800] Stop tracking venv and transient artifacts`
- `b640973` `[T-800] Make backend ruff-clean and fix processing/search correctness`
- `361d9e6` `[T-800] Update audit docs and changemap`
- `0cc000e` `[T-800] Harden frontend rendering against XSS`
- `66fdcad` `[T-800] Implement improvement proposals`

### Tests Run
- `backend/venv3.11/bin/ruff check backend`
- `backend/venv3.11/bin/ruff format backend --check`
- `backend/venv3.11/bin/pytest` (pass; 7 passed)

### Notes
- This environment has no outbound network (pip installs from PyPI will fail). Repo changes assume a normal dev/CI environment can install dependencies.

### Next Steps
1. Decide whether the browser frontend should switch to cookie-first auth (requires explicit `CORS_ORIGINS` and likely CSRF protection for cross-site scenarios).
2. For Postgres deployments, set `PGVECTOR_CREATE_INDEX=true` during a controlled maintenance window (index builds can be expensive on large tables).

---

## 2026-02-10 (T-610 Unified Post-Ingestion Processing)

Branch: `feat/T-610-unified-post-processing`

### Summary
- Implemented deterministic post-ingestion processing for any `job_post` rows (title normalization, skills + evidence, education/experience/seniority/tasks evidence, `description_clean`, `quality_score`, `processed_at`) and persist extraction evidence in `job_entities`.
- Added admin endpoints for visibility and execution:
  - `POST /api/admin/process` (optional `source=` filter)
  - `GET /api/admin/quality` (global + per-source coverage)
  - Kept gov-specific wrappers: `POST /api/admin/government/process`, `GET /api/admin/government/quality`

### Commit
- `5a356c7` `[T-610] Unify post-ingestion processing and quality endpoints`

### Tests Run
- `backend/venv3.11/bin/ruff check .` (pass)
- `backend/venv3.11/bin/ruff format --check .` (pass)
- `.venv/bin/python -m pytest -q` (pass; 128 passed, 1 skipped)

---

## 2026-02-10 (T-620 Public Search + Apply Redirect)

Branch: `main`

### Summary
- Phase 1 (O0/P0): `/api/search` now returns title clusters and companies hiring aggregates (plus jobs list) and supports filtering by `title` and `company`.
- Added public redirect endpoint: `GET /r/apply/{job_id}` logs an `apply` event and redirects to `JobPost.application_url` with fallback to `source_url`/`url`. Anonymous users get an `ns_session` cookie for analytics continuity.
- Canonicalized URLs in `JobPost`:
  - `source_url` (discovery URL)
  - `application_url` (where the user should apply)
  Migration backfills both from legacy `url`.
- Fixed ingestion writers to populate the new URL fields across RSS/ATS/Government connectors.
- Production parity fix: normalized SkillNER alias variants (e.g. `python (programming language)` -> `python`) so tests and extracted skills are stable across environments.

### Commits
- `e20bbad` `[T-620] Implement public search aggregates and apply redirect`
- `9af05a0` `[T-620] Normalize SkillNER alias variants`

### Tests Run
- Local:
  - `backend/venv3.11/bin/ruff check .` (pass)
  - `backend/venv3.11/bin/ruff format .` (pass)
  - `.venv/bin/pytest -q` (pass; 131 passed, 1 skipped)
- VPS:
  - `/home/nextstep.co.ke/.venv/bin/ruff check .` (pass)
  - `/home/nextstep.co.ke/.venv/bin/ruff format --check .` (pass)
  - `/home/nextstep.co.ke/.venv/bin/pytest -q` (pass; 131 passed, 1 skipped)

### Ops / Deployment Notes (VPS)
- Repo: `/home/nextstep.co.ke/public_html`
- `.env`: `/home/nextstep.co.ke/.env`
- Ran migrations:
  - `9c1d7c3b6a21_add_application_and_source_urls.py`
  - `0f3a9b7d1b4d_user_analytics_user_id_nullable.py`
- Restarted: `systemctl restart nextstep-backend.service`
- Smoke checks:
  - `http://127.0.0.1:8010/api/search` returns `title_clusters` and `companies_hiring`
  - `http://127.0.0.1:8010/r/apply/{job_id}` returns `307` + `Set-Cookie: ns_session=...`
  - `https://nextstep.co.ke/api/search` returns the same aggregates and `apply_url` fields

---

## 2026-02-14 (Beta Program Infrastructure - University SaaS Pivot)

Branch: `main`

### Summary
**Strategic Pivot:** After rigorous adversarial stress-testing, pivoted from B2C freemium (asking broke students to pay) to **B2B University SaaS** model. Built complete VIP Beta Program infrastructure to generate ROI proof for university partnerships.

**What Was Built:**
1. **Beta Signup System** (`frontend/beta.html`, `backend/app/api/beta_routes.py`)
   - Beautiful landing page with VIP Beta branding (50-slot limit, KES 500 airtime incentive)
   - 6 API endpoints: signup, stats, metrics, activity, users, track
   - Database models: `BetaSignup` and `BetaActivity` for event tracking
   - Engagement metrics: jobs_viewed, jobs_saved, jobs_applied, searches_performed

2. **Admin Analytics Dashboard** (`frontend/beta-admin.html`)
   - Real-time dashboard monitoring beta users (auto-refresh every 30s)
   - ROI metrics calculator for university pitch ("70% engagement rate!")
   - User journey funnel visualization (Signup → Activate → Profile → Search → Apply)
   - University breakdown charts, recent users table

3. **Notification Service** (`backend/app/services/beta_notifications.py`)
   - Email templates (welcome, reminders, reward notification)
   - WhatsApp templates (welcome with login link, weekly nudges)
   - Service class ready for Twilio/SendGrid integration (TODOs left for actual sending)

4. **Implementation Guide** (`docs/beta-program-guide.md`)
   - Complete recruitment strategy (WhatsApp blasts, LinkedIn, campus posters)
   - Onboarding flow (Day 0 → Day 30 with all message templates)
   - Success criteria (70% engagement, 50% profile completion, 30% applications)
   - University pitch preparation (materials, deck outline, ROI calculator)

**Strategic Insights:**
- Universities have budgets (KES 500K-2M/year), students don't → B2B SaaS model
- Need proof before pitch → Beta program generates case study with 50 students
- 70% engagement rate = north star metric for university sales

### Files Changed
- `backend/app/db/models.py` (+37 lines: BetaSignup, BetaActivity models)
- `backend/app/main.py` (+2 lines: beta router registration)
- `backend/app/api/beta_routes.py` (new: 320 lines, 6 endpoints)
- `backend/app/services/beta_notifications.py` (new: 209 lines, email/WhatsApp templates)
- `frontend/beta.html` (new: 294 lines, beta signup page)
- `frontend/beta-admin.html` (new: 460 lines, admin dashboard)
- `docs/beta-program-guide.md` (new: 540 lines, complete implementation guide)

### Not Completed (Next Session)
1. **Database Migration:** Models created but NOT migrated
   ```bash
   cd backend
   uv run alembic revision --autogenerate -m "Add beta program tables"
   uv run alembic upgrade head
   ```

2. **Tests:** No tests written (TDD warnings fired)
   - Need: `backend/tests/test_beta_routes.py`
   - Need: `backend/tests/test_beta_notifications.py`

3. **Notification Integration:** Service exists but NOT connected to signup flow
   - TODO: Call `beta_notification_service.send_welcome_email()` after signup
   - TODO: Call `beta_notification_service.send_welcome_whatsapp()` after signup

4. **Email/WhatsApp Setup:** Templates ready, services NOT configured
   - Need: Twilio account (WhatsApp Business API)
   - Need: SendGrid or AWS SES account (email)
   - Need: Add credentials to `.env`

5. **Type Errors:** 4 basedpyright warnings in `beta_routes.py` (minor cleanup)

### Next Immediate Steps
**Priority 1 (Make It Functional):**
1. Run database migration (5 mins)
2. Test signup flow at `/beta` (10 mins)
3. Verify admin dashboard at `/beta-admin` (5 mins)

**Priority 2 (Launch Recruitment):**
1. Set up Twilio + SendGrid accounts (30 mins)
2. Connect notification service to signup (15 mins)
3. Update WhatsApp templates with real URLs (5 mins)
4. Post recruitment message to 5 WhatsApp groups (5 mins)

**Priority 3 (Track Success):**
- Week 1 Goal: 20 signups, 70% activation rate
- Week 4 Goal: 50 signups, 70% engagement, 10+ testimonials
- Pilot Success = University pitch ready

### Tests Run
None yet (models added but not migrated, no endpoint testing performed)

### Quick Links
- Beta Signup: `/beta` (or https://nextstep.co.ke/beta)
- Admin Dashboard: `/beta-admin` (or https://nextstep.co.ke/beta-admin)
- Implementation Guide: `docs/beta-program-guide.md`
- API Endpoints: `POST /api/beta/signup`, `GET /api/beta/stats`, `GET /api/beta/metrics`

---

## 2026-02-10 (T-625 Gov Quarantine + T-626 Search Crash Fix)

Branch: `main`

### Summary
- Ran government cleanup/quarantine against production DB: set `job_post.is_active = false` for obvious gov non-job pages (prevents polluting public search).
- Fixed a production crash in `/api/search`: `generate_match_explanation()` assumed `JobEntities.skills` was `list[str]`, but processing stores `list[dict]` (e.g. `{"value": "python", ...}`), causing 500s.
- Fixed public `/r/apply/{job_id}` routing: OpenLiteSpeed was proxying `/api/*` but not `/r/*`, so apply links worked on localhost but were 404 on `https://nextstep.co.ke`. Added `/r/` proxy context and restarted `lshttpd`.

### Commits
- `a793ab5` `[T-625] Quarantine gov non-job pages and hide from search`
- `4b6f774` `[T-626] Fix /api/search crash on dict skills`

### Ops / Deployment Notes (VPS)
- Government quarantine run (prod DB):
  - scanned: `1766`
  - quarantined: `296` (reasons: `opportunities_non_job=73`, `non_job_terms=170`, `low_info_non_job=53`)
  - post-run counts: `gov_careers total=2334, active=2038, inactive=296`
- OpenLiteSpeed routing:
  - Edited: `/usr/local/lsws/conf/vhosts/nextstep.co.ke/vhost.conf` (backup created)
  - Added: `context /r/ { type proxy; handler nextstep_backend; ... }`
  - Restarted: `systemctl restart lshttpd.service`
- Smoke checks:
  - `http://127.0.0.1:8010/api/search` -> `200` JSON
  - `https://nextstep.co.ke/api/search` -> `200` JSON
  - `http://127.0.0.1:8010/r/apply/{job_id}` -> `307` redirect
  - `https://nextstep.co.ke/r/apply/{job_id}` -> `307` redirect (no longer 404)

### Tests Run
- Local:
  - `backend/venv3.11/bin/ruff check backend/app/services/search.py backend/tests/test_search_match_explanation_skills_shape.py` (pass)
  - `backend/venv3.11/bin/ruff format --check backend/app/services/search.py backend/tests/test_search_match_explanation_skills_shape.py` (pass)
  - `.venv/bin/pytest -q backend/tests/test_search_match_explanation_skills_shape.py` (pass; 2 passed)
- VPS:
  - `/home/nextstep.co.ke/.venv/bin/ruff check backend/app/services/search.py backend/tests/test_search_match_explanation_skills_shape.py` (pass)
  - `/home/nextstep.co.ke/.venv/bin/ruff format --check backend/app/services/search.py backend/tests/test_search_match_explanation_skills_shape.py` (pass)
  - `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_match_explanation_skills_shape.py` (pass; 2 passed)

---

## 2026-03-23 (DS / ML Deep Audit -> Execution Backlog)

Branch: `main`

### Summary
- Expanded `DS_ML.md` from a component audit into a problem-first DS/ML audit tied to `PROBLEM.md`.
- Added dual execution tracks in `DS_ML.md`:
  - `Trust-Layer First`
  - `LMI / Intelligence First`
- Converted the plan into a concrete execution backlog in `changemap.md` using `T-DS-*` task IDs.
- Marked intelligence work as mandatory regardless of which primary track is chosen.

### New Control-Plane Tasks
- `T-DS-900` — DS product contract + track selection
- `T-DS-910` — instrumentation + evaluation foundation
- `T-DS-920` — intelligence baseline repair
- `T-DS-930` — candidate evidence + provenance model
- `T-DS-940` — skill verification system
- `T-DS-950` — employer-side pre-screening / "The 20"
- `T-DS-960` — feedback loops + outcome learning
- `T-DS-970` — production-grade intelligence products
- `T-DS-980` — model stack consolidation

### Recommended Implementation Order
1. `T-DS-900` → `T-DS-910` → `T-DS-920`
2. `T-DS-930` → `T-DS-940` → `T-DS-950` → `T-DS-960`
3. `T-DS-970`
4. `T-DS-980`

### Key Decision Still Needed
- Confirm whether `PROBLEM.md` remains the product source of truth.
- If yes, keep `Trust-Layer First` as primary and `LMI / Intelligence` as the mandatory supporting workstream.

### Tests Run
- None; docs/control-plane only change

### Follow-up Clarification Added
- Explicitly mapped production-site ranking gaps into `changemap.md`:
  - `T-DS-916` replace synthetic ranking-training inputs with logged serve-time signals
  - `T-DS-917` replace placeholder ranking features (`description match`, `recency`, `skill overlap`) and remove hard-coded similarity values
  - `T-DS-918` add ranking-quality evaluation beyond structural tests
  - `T-DS-985` remove or hard-gate non-semantic hash-vector fallback from semantic ranking/search paths

---

## 2026-04-08 (T-OPS-DEPLOY user/group + public site recovery)

Branch: `main`

### Summary
- Updated committed deployment defaults and committed systemd unit templates from the old runtime account to `nexts9742`.
- Built the production runtime at `/home/nextstep.co.ke/.venv` and repaired the live Next Step services to run as `nexts9742`.
- Kept the Next Step backend isolated on `127.0.0.1:8010` to avoid conflicts with other apps already listening on `8000`, `8001`, `8002`, `8007`, `3001`, and `3010`.
- Fixed public routing by updating the Next Step OpenLiteSpeed vhost:
  - `docRoot` now points at `/home/nextstep.co.ke/public_html/frontend`
  - `/api/`, `/r/`, `/health`, and `/health/detailed` proxy to `127.0.0.1:8010`

### Ops / Deployment Notes (VPS)
- Active backend unit: `nextstep-backend.service`
- Active worker units: `nextstep-celery.service`, `nextstep-celery-beat.service`
- Active internal backend port: `127.0.0.1:8010`
- Live files changed on server:
  - `/etc/systemd/system/nextstep-backend.service`
  - `/etc/systemd/system/nextstep-celery.service`
  - `/etc/systemd/system/nextstep-celery-beat.service`
  - `/usr/local/lsws/conf/vhosts/nextstep.co.ke/vhost.conf`

### Smoke Checks
- `http://127.0.0.1:8010/health` -> `200`
- `http://127.0.0.1:8010/api/search?limit=1` -> `200`
- `https://nextstep.co.ke/health` -> `200`
- `https://nextstep.co.ke/api/search?limit=1` -> `200`
- `https://nextstep.co.ke/` -> `200` and serves frontend HTML

### Known Issue
- Alembic `upgrade heads` is blocked by an existing migration/state mismatch: revision `a1b2c3d4e5f6` attempts to create `search_serving_log`, but that table already exists in Postgres.

### Tests Run
- Live deployment smoke checks only; no `ruff` or `pytest` run during this session

---

## 2026-04-08 (T-1A0 assignment-driven data quality hardening backlog)

Branch: `main`

### Summary
- Logged the PostgreSQL assignment review outcomes as implementation backlog items in `changemap.md`.
- Backlog retained for follow-up implementation:
  - curated skill-confidence filtering for user-facing skills and matching
  - source-quality scoring to prioritize cleaner records in search and alerts
  - explicit job data-quality flags for noisy/listing-page records and location confidence
  - sector-coverage improvement and representativeness reporting for analytics

### Next Step
- Finish the remaining assignment-driven hardening items above after validating the newly added normalization, dedupe, and analysis-view changes in a staging-like database.

### Follow-up Implemented
- Added `backend/scripts/backfill_normalized_entities.py` to safely normalize existing `Organization` and `Location` rows and repoint `job_post` foreign keys without deleting source rows.
- Added `backend/scripts/refresh_job_post_analysis_view.py` to refresh `analysis.job_post_cleaned_mv`.
- Added `backend/cli.py:data_quality_cycle` to run backfill + analysis-view create/refresh in one operational command.
- Validated focused regressions:
  - `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_cli_data_quality_cycle.py backend/tests/test_normalized_backfill.py backend/tests/test_assignment_quality_improvements.py backend/tests/test_deduplication_url_normalization.py`
  - `10 passed in 4.64s`
- Validated Postgres refresh:
  - `REFRESH MATERIALIZED VIEW analysis.job_post_cleaned_mv;`
  - row count after refresh: `110781`

---

## 2026-04-18 (T-1A11 CSA 821 assignment notebook)

Branch: `main`

### Summary
- Added a submission-ready notebook at `notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb`.
- Added a reproducible dataset bundle alongside it:
  - `notebooks/data/csa821_kenya_seniority_dataset.csv`
  - `notebooks/sql/csa821_kenya_seniority_dataset_export.sql`
- The notebook now prefers the fixed CSV snapshot, falling back to PostgreSQL regeneration only if the CSV is missing.
- Implemented a full assignment workflow: data loading, summary statistics, missing-value handling, outlier clipping, normalization, one-hot encoding, feature selection, train/test split, model comparison, hyperparameter tuning, and visual evaluation.

### Why This Notebook
- The live database has enough data volume for a serious assignment, while the repo CSV export is only a 100-row sample.
- The Kenya subset is directly aligned to the assignment bonus marks for local relevance.
- `seniority` is a better target than salary because salary coverage is sparse and noisier in the current data.

### Tests Run
- `python3 -m json.tool notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb`
- `/home/nextstep.co.ke/.venv/bin/python` smoke-run against PostgreSQL with the same query/pipeline shape used in the notebook on a sampled dataset
- `/home/nextstep.co.ke/.venv/bin/python` CSV-only smoke-run on a sampled dataset to confirm reproducible execution without database access

### Next Step
- Fill in the real group-member names and registration numbers in the first markdown cell.
- If submitting the CSV with the notebook, the notebook can run without `DATABASE_URL`.
- Keep `DATABASE_URL` available only if you want to regenerate the CSV from PostgreSQL.
- If needed for submission packaging, export the finished notebook to PDF or HTML after execution.

---

## 2026-04-18 (T-1A12 seniority rollout execution TODO)

Branch: `main`

### Summary
- Added `TODO_NEXTSTEP_SENIORITY_ROLLOUT.md` at the repo root.
- The file converts the seniority-model improvement discussion into an execution plan with scoped actions, per-action tests, push gates, logging requirements, branch/commit conventions, and explicit secret-handling rules.
- The TODO also requires that any newly discovered follow-up changes or product decisions be logged in the TODO itself plus the repo ledgers instead of being handled implicitly.

### Why This Exists
- The current seniority model is useful but not strong enough for unconditional production exposure.
- Future rollout work needs to happen incrementally so changes can be tested, logged, committed, and pushed action by action.
- The worktree is already dirty, so disciplined scoping and logging are necessary before starting implementation actions.

### Tests Run
- Manual review of `TODO_NEXTSTEP_SENIORITY_ROLLOUT.md` against repo operating rules and logging requirements

### Next Step
- When implementation begins, create `feat/T-1A12-seniority-rollout` and execute only Action 0 first.
- Do not combine multiple rollout actions into one push.

---

## 2026-04-18 (T-1A12 Action 0 baseline freeze)

Branch: `feat/T-1A12-seniority-rollout`

### Summary
- Completed Action 0 from `TODO_NEXTSTEP_SENIORITY_ROLLOUT.md`.
- Added `docs/seniority_baseline.md` to freeze the current seniority-classification baseline before production-oriented changes.
- Recorded the reproducible asset set, current dataset shape, class distribution, top-source/title summary, and current sampled metrics.

### Frozen Baseline
- Snapshot rows: `38,335`
- Snapshot columns: `14`
- Classes:
  - `Mid-Level`: `15,106`
  - `Senior`: `13,063`
  - `Entry`: `5,779`
  - `Executive`: `4,387`
- Sampled CSV-only metrics:
  - `Linear SVM` weighted F1: `0.6464`
  - `Logistic Regression` weighted F1: `0.5537`

### Tests Run
- `python3 -m json.tool notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb`
- `/home/nextstep.co.ke/.venv/bin/python` CSV-only sampled smoke evaluation of the baseline pipeline

### Decision Logged
- The full `notebooks/data/csa821_kenya_seniority_dataset.csv` snapshot is kept local and is not part of the git commit because it is a large output.
- The committed reproducibility path for the repo is the notebook, SQL export, and baseline note; the CSV can be regenerated locally when needed.

### Next Step
- Stage and commit only the Action 0 files.
- Push the feature branch after the scoped commit.

## 2026-12-10 — Audit queue extension (T-AUDIT-QUEUE)

- Branch: `feat/T-AUDIT-PLAN-continuation`
- Added AUD-16 to AUD-21 and an operational log to `AGENTS.md`.
- Live stopgap for AUD-01: a root `.htaccess` allow-list is in place and checked locally (private paths return 403, the frontend and API return 200). The backup moved outside the web root.
- Next: AUD-16, then AUD-17 to AUD-20, each on its own branch from this one and pushed.

## 2026-12-10 17:19 — AUD-16

- Branch: `feat/AUD-16-untrack-backup`
- Untracked backend/backups/ database backup and ignored backup/dump files. The file remains in git history; the owner confirms repo visibility and rotates credentials if needed.
- Checks: git ls-files shows no backup/db files; git check-ignore matches backups/
- Next: AUD-17 embedding stub shadowing

## 2026-12-10 17:23 — AUD-17

- Branch: `feat/AUD-17-embedding-stub`
- Removed backend/sentence_transformers.py. It is a zero-vector stub that shadowed the real library because the services run from backend/. ai_service now takes its existing ImportError fallback. No test imports the stub. Semantic mode still needs the AUD-21 runtime install.
- Checks: ruff check + format clean; pytest backend/tests 380 passed
- Next: AUD-18 scraped company and location

## 2026-12-10 17:27 — AUD-18

- Branch: `feat/AUD-18-company-location`
- Scraped posts now get organization from '<role> at <company>' titles and location from labelled lines or Kenyan places in the role part of the title. Existing links are never overwritten, and orgs are reused case-insensitively. Coverage on the 442 live titles went from 14 to 311 companies. Backfill for existing rows: 'python -m cli backfill-org-location' (dry run) then '--apply'. Run it only with operator approval.
- Checks: ruff check + format clean; pytest backend/tests 404 passed (24 new in test_org_location_extraction.py)
- Next: AUD-19 repository junk; operator: run backfill dry-run, then --apply

## 2026-12-10 17:30 — AUD-19

- Branch: `feat/AUD-19-repo-junk`
- Removed stray backend/=0.5.0, the empty spiders/spider.py, and the tracked backend/venv3.11/bin/ruff shim (it pointed at the production .venv, which has no ruff). Pointed AGENTS.md and runbook tool paths at a separate dev venv and added pytest to requirements-dev.txt. ad-hoc backend/test_*.py scripts and alembic_old/ left for owner review.
- Checks: ruff check + format clean; pytest backend/tests 404 passed
- Next: AUD-20 documentation drift

## 2026-12-10 17:30 — AUD-20

- Branch: `feat/AUD-20-docs-drift`
- deployment.md now matches the live state checked read-only on 2026-12-10: app user nexts6451, backend unit plus the 6-hourly pipeline timer, no Celery units, the live docroot with the stopgap, and the public /r/ and /health returning 404. product.md is marked as the legacy CareerSearch design, and operations.md notes that the Celery units are not in use.
- Checks: docs-only change; facts verified via systemctl show and local HTTPS status checks
- Next: AUD-21 runtime dependency drift (operator decision); AUD-02..AUD-12 security queue

## 2026-12-10 17:35 — AUD-03

- Branch: `feat/AUD-03-admin-identity`
- Admin now requires an active, verified account whose email is in ADMIN_EMAILS. Google sign-in rejects unverified Google emails, and linking an unverified password account through Google revokes its old password (pre-registration takeover). DEPLOY PRECONDITION: admin accounts must be is_verified (sign in once with Google) or they lose admin access.
- Checks: ruff clean; pytest backend/tests 412 passed (8 new in test_admin_identity.py: anonymous 401, ordinary 403, unverified admin-email 403, verified admin 200, Google unverified 401, password revoked on link)
- Next: AUD-04 session purpose

## 2026-12-10 17:38 — AUD-04

- Branch: `feat/AUD-04-session-purpose`
- get_current_user now accepts only type=access JWTs. Refresh and password-reset tokens can no longer authorize API requests; refresh and reset remain confined to their own endpoints.
- Checks: ruff clean; pytest backend/tests 415 passed (3 new in test_session_purpose.py covering access/refresh/reset/expired); the new test fails with the fix reverted
- Next: AUD-05 maintenance authorization

## 2026-12-10 17:42 — AUD-05

- Branch: `feat/AUD-05-maintenance-auth`
- Admin guard added to /api/scrapers/status, run/{site}, run-all, migrate, and recent-jobs. Before this they needed no login and were publicly reachable through the /api proxy (public GET /api/scrapers/status returned 200 on 2026-12-10). The whole /api/workflow router is now admin-only (it previously accepted any signed-in user). No frontend page calls these routes.
- Checks: ruff clean; pytest backend/tests 430 passed (15 new in test_maintenance_authorization.py: anonymous 401 / ordinary 403 with no job queued, and admin queues once); 13 of the new tests fail with the fix reverted
- Next: AUD-06 employer and candidate access

## 2026-12-10 17:44 — AUD-06

- Branch: `feat/AUD-06-employer-access`
- Employer scoring, shortlisting, and rating now require that the job belongs to the employer's organization (404 otherwise, so other organizations' postings cannot be probed). Shortlists and ratings also require every candidate to have applied to that job (403). Denied requests return no candidate data and write no records. Existing shortlist and rating tests now use real applicants.
- Checks: ruff clean; pytest backend/tests 434 passed (4 new in test_employer_access.py: two employers, an applicant, and a nonapplicant); 3 of the new tests fail with the fix reverted
- Next: AUD-07 beta administration UI

## 2026-12-10 17:47 — AUD-08 containment

- Branch: `feat/AUD-08-paid-access-containment`
- AUD-08 containment: POST /api/users/subscription/activate let any signed-in user grant themselves any paid plan without paying. It is now administrator-only (a manual grant to user_id). Customer paid access now comes only from the signed provider webhooks. AUD-08 STAYS OPEN: a persisted order model, settlement matching (plan/amount/currency), idempotent fulfilment, and concurrency tests are still needed. Related AUD-09 finding: the Stripe webhook check uses a plain HMAC, not Stripe's 't=...,v1=...' signature scheme, so real Stripe events will be rejected.
- Next: AUD-08 order model; AUD-02/07/11 beta items

## 2026-12-10 17:51 — AUD-11

- Branch: `feat/AUD-11-beta-signup`
- The hybrid DB session (now module-level _HybridSession) makes refresh/get/flush awaitable. Beta signup awaited session.refresh() after a successful commit, so participants were saved but got a 500, and /beta/track's session.get() failed the same way. Signup and beta.html confirmation copy no longer promise an email/WhatsApp that is never sent.
- Checks: ruff clean; pytest backend/tests 437 passed (2 new in test_beta_signup.py: first signup + retry gives one row and a clear response each time; hybrid await of refresh/get/flush)
- Next: AUD-02 beta participant privacy

## 2026-12-10 17:53 — AUD-02

- Branch: `feat/AUD-02-beta-privacy`
- Beta roster (/beta/users, which exposed names, emails, and phones), activity, stats, and metrics are now admin-only. Public GET /api/beta/users returned 200 on 2026-12-10, and an .htaccess stopgap cannot cover /api, so this fix needs deploying. New /beta/me returns only the verified caller's progress, matched by email, and the seeker dashboard uses it instead of downloading the roster. /beta/track records activity only for the caller's own signup (admins may name a beta_id), validates event_type, and commits the activity and counters together.
- Checks: ruff clean; pytest backend/tests 444 passed (7 new in test_beta_privacy.py: two participants, a nonparticipant, an unverified email squatter, and an admin)
- Next: AUD-07 beta administration UI

## 2026-12-10 17:56 — AUD-07

- Branch: `feat/AUD-07-beta-admin-ui`
- beta-admin.html now renders participant fields (name, email, university, year, field, status) with textContent and binds row actions with addEventListener instead of innerHTML and inline onclick strings. Before, a public beta signup could inject script into the admin's browser. Status is restricted to known values before use as a CSS class. The university breakdown is built the same way.
- Checks: ruff clean; pytest backend/tests 445 passed, incl. new test_beta_admin_ui.py, which runs the page's render functions in Node with markup and quote characters in every field and asserts text-only rendering and raw values passed to handlers
- Next: AUD-10 browser sign-out

## 2026-12-10 17:57 — Session handoff (T-AUDIT-HANDOFF)

2026-12-10 Session handoff: the issue branches are stacked in this order: feat/T-AUDIT-PLAN-continuation → AUD-16 → AUD-17 → AUD-18 → AUD-19 → AUD-20 → AUD-03 → AUD-04 → AUD-05 → AUD-06 → AUD-08 (containment) → AUD-11 → AUD-02 → AUD-07 → feat/T-AUDIT-HANDOFF. Merging `feat/T-AUDIT-HANDOFF` into `main` brings in all of them. URGENT for deploy: AUD-02 (public beta roster with emails and phones), AUD-08 containment (free self-upgrade to paid), and AUD-05 (unauthenticated scraper and migration triggers) are live in production until merged and the backend is restarted. Deploy preconditions: admin accounts must be is_verified (AUD-03); review the unowned scraper edits in the live tree; then `git pull` and restart `nextstep-backend.service` (operator-approved). Still open: AUD-01 (vhost docroot), AUD-08 order model, AUD-09, AUD-10, AUD-12, AUD-13, AUD-14, AUD-15, AUD-21, and the AUD-18 backfill (`python -m cli backfill-org-location`, dry run first).

## 2026-12-10 18:05 — Deploy (T-AUDIT-DEPLOY)

2026-12-10 18:05 DEPLOYED with owner approval: fast-forwarded live `main` to `09b952d` (all branches through T-AUDIT-HANDOFF), pushed `origin/main`, and restarted `nextstep-backend.service`. Checks: health 200; the route count changed from 167 to 168 (`/beta/me`); public anonymous GET on /api/beta/{users,activity,stats,me}, /api/scrapers/{status,recent-jobs}, /api/workflow/workflow-status, and /api/users/subscription/plans returns 401; search, the frontend pages, and the `.git` 403 stopgap are unchanged. No admin account is verified yet, so admin access is unavailable until each admin signs in once with Google (owner decision). The unowned scraper edits stay uncommitted in the live tree. The AUD-18 backfill has not been run.

## 2026-12-10 18:13 — AUD-18 backfill applied

2026-12-10 18:13 AUD-18 backfill APPLIED with owner approval: `backfill-org-location --apply` scanned 611 jobs and linked 370 organizations and 67 locations (identical to the dry run). Live search now shows 385/505 jobs with a company (about 14 before) and 67 with a location. Manual CLI runs must use the service environment, or they fail with host `postgres`: `systemd-run --quiet --wait --pipe --collect -p User=nexts6451 -p WorkingDirectory=/home/nextstep.co.ke/public_html/backend -p EnvironmentFile=/home/nextstep.co.ke/.env /home/nextstep.co.ke/.venv/bin/python -m cli <command>`.

## 2026-12-10 18:43 — AUD-22

- Branch: `feat/AUD-22-company-ner`
- Company-first roundup titles are now resolved by matching titles that start with a known organization, then spaCy en_core_web_sm NER, used only on roundup titles (a year plus a hiring word). Candidates must start the title and contain no digits or hiring words; trailing seniority words are trimmed; bare acronyms such as 'IFRC Jobs 2026' and '... of Kenya' endings are handled. Read-only trial on the 226 unknown production jobs: 5 known-company matches and 33 NER matches, all correct by review, with no role titles taken as companies. spaCy 3.7.5 and en_core_web_sm 3.7.1 were installed into the production venv with owner approval (additions only; typer and typer-slim pinned at 0.12.3; pinned in requirements.txt).
- Next: deploy (fast-forward main), run the backfill dry run, and apply after owner review

## 2026-12-10 18:53 — AI-01

- Branch: `feat/AI-01-gemini-llm`
- New app/services/llm_client.py: one openai-v1 AsyncOpenAI client for Google AI Studio Gemini (OpenAI-compatible endpoint, default model alias gemini-flash-latest) or OpenAI. Gemini is used when GEMINI_API_KEY is set; LLM_PROVIDER, LLM_MODEL, and LLM_TIMEOUT_SECONDS override. Career advice and interview questions previously called openai.ChatCompletion.acreate, which was removed in the installed openai 1.35.3, so they could not work even with a key; they now use the client. The CV, cover-letter, and statement generators in career_tools_service are still mocks and are not routed. ACTIVATION: the owner adds GEMINI_API_KEY to /home/nextstep.co.ke/.env, then nextstep-backend is restarted. On the free tier, Google may use prompts to improve its products; the prompts contain profile role, skills, education, and goals, but no name, email, or phone.

## 2026-12-10 19:04 — AUD-03b and operations

- Branch: `feat/AUD-03b-verify-admin`
- Added the `python -m cli verify-admin <email>` command (auth_service.verify_provisioned_admin). It marks an existing, active account verified only if its email is in ADMIN_EMAILS; it never creates accounts or sets passwords. Removed scripts/create_admin_user.py, which created a pre-verified owner account with the hard-coded password 'Password123!'. A read-only check showed production has 0 users, so that script was never run there.
- 2026-12-10 19:04 Operations (owner-approved): applied the AUD-22 backfill (38 orgs linked). Set NEXTSTEP_DISABLE_TRANSFORMERS=0 in /home/nextstep.co.ke/.env (that line only; file still nexts6451:600) and restarted the backend. Search now reports degraded_mode false (semantic e5-small-v2, 611 job embeddings written by the ML setup agent). The ML agent installed torch 2.3.1+cpu, transformers, sentence-transformers, and skillNer as additions only (freeze files in private-backups). SkillNER stays off (mode=patterns) until canonicalization is fixed. The pipeline still runs --no-embed; the owner must add a systemd drop-in to schedule embeddings. GEMINI_API_KEY was added by the owner, but Google rejects calls from this server: 400 FAILED_PRECONDITION 'User location is not supported for the API use'. AI career features return 'not configured'-style fallbacks until the owner enables a supported plan/region or sets OPENAI_API_KEY with LLM_PROVIDER=openai. ADMIN_EMAILS is not set in .env, so there are no admins until the owner adds it, registers, runs verify-admin, and restarts the backend.

## 2026-12-20 — PIPE-01

- Branch: `feat/PIPE-01-pipeline-lock-idempotency`
- WORKTREE: `/home/nextstep.co.ke/.cache/pipe01-wt`
- Implemented non-blocking pipeline file lock (`skipped_lock_held`), per-run `run_id` + per-stage status persistence in `processing_log`, unique `(job_id, model_name)` index on `job_embeddings`, and Alembic merge migration `a8b9c0d1e2f3` (dedupes rows, creates indexes, reversible).
- Checks: ruff check + format pass; backend tests 535 passed; SQLite migration test passes; PostgreSQL 16 temp-cluster migration round-trip passes.
- Next: PIPE-02 dedupe pagination/scalability. Production deploy of PIPE-01 needs owner approval and `alembic upgrade head` (runtime venv currently lacks alembic, AUD-21/PIPE-05).
## 2026-12-20 — PIPE-02

- Branch: `feat/PIPE-02-dedupe-scalability` (stacked on PIPE-01)
- WORKTREE: `/home/nextstep.co.ke/.cache/pipe02-wt`
- Implemented keyset pagination for incremental dedupe (no skipped backlog), persisted MinHash signatures in `job_dedupe_map.minhash_signature` with backfill (migration `b9c0d1e2f3a4`), and `flag`/`auto_merge` duplicate policy with pending-row resolution; optional baseline LSH cap.
- Checks: ruff check + format pass; backend tests 544 passed; SQLite migration round-trip pass; benchmark 2,988 baseline + 1,000 backlog (200 dupes, batch 200) = 16.34s, signatures reused 2,988.
- Next: PIPE-03 stage/source failure semantics. Deploy still needs owner approval + `alembic upgrade head`.

## 2026-12-20 — PIPE-03

- Branch: `feat/PIPE-03-failure-semantics` (stacked on PIPE-02)
- WORKTREE: `/home/nextstep.co.ke/.cache/pipe03-wt`
- Implemented per-source ingestion telemetry/reports (status, counts, duration, pages, HTTP status, error), HTTP error propagation in connectors, per-site scraper degraded/error reporting, pipeline `error`/`degraded` status propagation into `ProcessingLog`, and per-job savepoints in `process_job_posts` (one malformed row no longer rolls back the batch). Later stages run after a failed/degraded stage; strict fails on `error`, optional `strict_degraded` fails on `degraded`.
- Tests: backend/tests/test_source_failure_semantics.py added (9 tests); targeted suite 9 passed; full backend suite 553 passed.
- Checks: ruff check + format pass.
- Next: PIPE-04 scheduling/stage coverage.

## 2026-12-21 — GOV-01 Government Ingestion Quality

- Branch: `feat/GOV-01-gov-ingestion-quality`
- Added shared `gov_quality.py` (URL canonicalization, SSRF/private-IP/DNS checks, auth/social/listing/spam/generic-title and non-job document filters, real job-advert signal validation) and wired it into the `gov_careers` connector and quarantine service. The connector now resolves application links, extracts DOCX/PDF text, records per-source stats, blocks unsafe hosts, restricts gov hosts, and never stores listing/seed pages as jobs. The runner skips Unverified/Disabled sources and records success/incremental/degraded/error states.
- Expanded `government_sources.yaml` with 82 live-verified SAGA/parastatal sources (117 Active/Verified sources, 450 URLs) and removed the 5 private-company entries from the government list.
- Checks: ruff clean; `26 passed` across gov quality, runner, quarantine, processing, and pipeline tests. Production dry-run quarantine (not applied): 1,304 scanned, 1,166 flagged, 138 retained; production DB untouched.
- Next: owner approval to apply the production quarantine and merge/deploy the branch; government ingestion is still not scheduled by the active `--no-ingest --no-embed` pipeline timer.

## 2026-12-21 PAY-01 Pesapal payments

- Branch: `feat/PAY-01-pesapal-checkout` (worktree `/home/nextstep.co.ke/.cache/pesapal-wt`), not merged or deployed.
- Added real Pesapal API 3.0 checkout, IPN webhook, callback verification endpoint, `frontend/payment-callback.html`, and frontend provider default `pesapal`. See `docs/payments.md` and `AGENTS.md` operational log for details.
- Tests: 47 passed across pesapal/payment/subscription/career-pathways/skills-gap; ruff clean; JS syntax checked; sandbox probe passed.
- Next: owner supplies Pesapal sandbox or live consumer key/secret for `/home/nextstep.co.ke/.env` (sandbox demo keys: https://developer.pesapal.com/api3-demo-keys.txt), then merge branch, pull, restart `nextstep-backend.service`, and run a real sandbox payment journey (AUD-09/AUD-15). Stripe/M-Pesa placeholders remain.


## GUEST-01 · 2026-12-21

Baseline verified on the isolated catalogue. See [search evidence](docs/guest-search.md). GUEST-02 ranking is next. VPS shell remains unavailable.

## GUEST-02 · 2026-12-21

Ranked the full query before pagination. [Ranking checks](https://github.com/Simonwafula/Next_step/actions/runs/50806589119) passed for both paths including explicit overrides. Ruff formatting corrected and [verified](https://github.com/Simonwafula/Next_step/actions/runs/50806882812). [Clean CPU environment](https://github.com/Simonwafula/Next_step/actions/runs/50806341856) passed pip check before and after dev tools. Production dependency drift still needs VPS access. Next is GUEST-03.

## GUEST-03 · 2026-12-21

Chrome verified degree and keyword reasons and discovery dates in [the guest journey](https://github.com/Simonwafula/Next_step/actions/runs/50807217353). RSS publication dates persist across enrichment. [Formatting and Node date cases](https://github.com/Simonwafula/Next_step/actions/runs/50807573401) passed. GUEST-04 link handling is next.

## GUEST-04 · 2026-12-21

Guest degree and keyword cards now share destination selection with the public redirect. Chrome verified both destinations and the absent-action case as part of AUD-15. The controlled comparison and live check instructions are in [guest search evidence](docs/guest-search.md). [CI](https://github.com/Simonwafula/Next_step/actions/runs/50808079996) passed 625 backend tests with 12 skips, plus lint, formatting, Node and Chrome. AUD-15 live verification remains open.

## Guest search and package verification · 2026-12-21

[GUEST-01 to GUEST-04](docs/guest-search.md) cover ten controlled Kenyan queries. The score moved from 0/50 exact matches to 50/50 when deliberately newer near misses competed with older results. The fixture comparison does not measure real vacancy availability. Feature tips verified on GitHub include ec6f7368, e59f1d9c, 76ac8f8c, e4032b13.

The runtime declares ratelimit, requests, urllib3 and email-validator. Matplotlib uses 3.9.4. Pytest, pytest-asyncio, Ruff and Playwright belong to the development environment. [CI](https://github.com/Simonwafula/Next_step/actions/runs/50808168815) used Python 3.11, a clean virtual environment and CPU Torch 2.3.1. All 637 backend tests passed with 25 warnings. Both pip checks, Ruff, Node and Chrome passed. Embedding downloads were disabled for these isolated tests.

VPS deployment remains BLOCKED. Running git status and pip check failed before shell startup with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. No production changes. After access is restored, inspect local edits and follow the migration runbook before switching the live checkout. Verify the runtime separately for AUD-21, then check public guest results and employer links under AUD-15.

## MGT-00 · Management foundation · 2026-12-21

Branch `feat/MGT-00-management-foundation` at `390764dfe57056a19c909c064a2c0bd3127d811b` adds the read-only [management workspace](docs/management.md), the aggregate overview and the offline SQLite preflight. The code is ready for review. No production accounts, configuration or schema were changed.

The [full CPU suite](https://github.com/Simonwafula/Next_step/actions/runs/50856957418) passed 646 tests and both browser journeys. Its formatting step flagged two files. The [recheck](https://github.com/Simonwafula/Next_step/actions/runs/50857314568) confirmed formatting and reconciled 100,000 synthetic postings. The [final isolated checks](https://github.com/Simonwafula/Next_step/actions/runs/50857525339) cover Chrome at widths from 320 to 1440 pixels, the API permission boundary, session recovery, tests and Ruff. The workflow is confined to the checks branch.

Production audit BLOCKED. Both the workspace and public_html failed before shell startup with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Pilot CLI commands could not run. Once access returns, identify the actual application database, evaluate an existing consistent snapshot, and record the reconciliation and timings separately from fixture results. MGT-01 (company directory) follows. Deployment and production validation remain separate.

## MGT-01 · Company directory · 2026-12-21

Built on MGT-00 (`29edf064`) in `feat/MGT-01-company-directory`. [Directory guide](docs/management.md#company-directory--sprint-2-mgt-01). The read-only directory includes companies with no postings, preserves filters across navigation, separates account and organization verification, and reconciles totals by showing unlinked vacancies separately. Company profiles show retained jobs, calendar-month observations, sources, roles, skills, locations and education. Admins alone see the plan.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50860038111) ran 652 passing backend tests (25 warnings), both browser journeys, Node and Ruff checks. The [100,000-post synthetic check](https://github.com/Simonwafula/Next_step/actions/runs/50859932707) verified directory and profile counts. Screenshots use isolated fixtures. No migration, package installation on the VPS, access grant, live-data export or production deployment.

Production verification BLOCKED. The workspace shell failed before git status with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Pilot CLI unavailable. Once access is restored, run the preflight on a consistent snapshot and compare active directory totals plus unlinked active jobs with the management overview. Next code increment is MGT-02, the catalogue-wide vacancy inventory.

## MGT-02 · Vacancy inventory · 2026-12-22

Branch `feat/MGT-02-vacancy-inventory` at implementation `2cff4a1b`. Search across the full catalogue, inspect original and cleaned adverts, trace missing fields and compare duplicate records. The optional directory preflight checks additional schema requirements.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50970703625) verified 657 backend tests (25 warnings), Ruff, Node and the management and seeker browser journeys. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50970739084) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

Production verification BLOCKED. The shell failed before git status with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Used GitHub for code and isolated CI. Pilot CLI unavailable. Once access returns, check the directory schema and reconcile counts on the application snapshot. MGT-03 adds the occupational roles directory and links demand back to individual vacancies.

## MGT-03 · Occupational roles directory · 2026-12-22

Branch `feat/MGT-03-role-directory` at implementation `b7433978`. Trace standardized occupations to active employers, posting history, skill and education counts, related titles and individual adverts. The 101-role fixture reconciled the sample profile and linked inventory.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50971882970) verified 662 backend tests (25 warnings), dependency checks, Ruff, Node and management and seeker journeys in Chrome. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50972017255) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

Production verification BLOCKED. The shell failed before git status with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Used GitHub for code and isolated CI. Pilot CLI unavailable. Once access returns, check the directory schema and reconcile counts on the application snapshot. Sprint 4 covers skills and qualifications (MGT-04) and labour market indicators (MGT-05).

## MGT-04 · Skills and qualifications · 2026-12-22

Branch `feat/MGT-04-skills-qualifications` at implementation `da4edc64`. Explore distinct demand for skills and education, including paired skills. All 666 backend tests passed. The final check corrected whitespace in one browser assertion.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50973244255) verified 29 management tests, Ruff, Node and the Chrome management journey. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50973210712) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

Production verification BLOCKED. The shell failed before git status with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Used GitHub for code and isolated CI. Pilot CLI unavailable. Once access returns, check the directory schema and reconcile counts on the application snapshot. MGT-05 adds labour market indicators for comparable reporting periods.

## MGT-05 · Labour market indicators · 2026-12-22

Branch `feat/MGT-05-labour-market` at implementation `e2ab43ee`. Compare complete periods, rank six demand categories and inspect supporting vacancies. Fixed midnight date comparisons and a race when changing the selected month.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50974372228) verified 672 passing backend tests (25 warnings), clean dependency checks, Ruff, Node, and management and seeker browser journeys. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50974377259) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

Production verification BLOCKED. The shell failed before git status with `bwrap: Can't mkdir /home/nextstep.co.ke/.git: Permission denied`. Used GitHub for code and isolated CI. Pilot CLI unavailable. Once access returns, check the directory schema and reconcile counts on the application snapshot. Sprint 5 (MGT-06) covers geographic reporting for Kenya’s 47 counties.
## OPS-21 VPS deployment on 2026-12-21

Deployed e86decd to 3f2f0e6 and verified live HEAD against GitHub main. Private backup and original scraper stash retained. Local scraper settings preserved alongside HTTP metrics. Untracked files unchanged. PostgreSQL Alembic b9c0d1e2f3a4 confirmed with all 711 embeddings and MinHash column. Backend and timer active. HTTPS health, search, market pulse, home and matching payment callback returned 200. Anonymous profile returned 401. Ruff check and format passed. SQLite pytest passed 620 with 12 skips after matching Click and installing missing Alembic and Twilio in dev. Pilot unavailable (pilot: command not found), handoff recorded manually on feat/OPS-21-sync. Next verify this record on origin and provision Pesapal sandbox credentials for PAY-01. No quarantine or payment performed.
## 2026-12-20 — PIPE-05

- Branch: `feat/PIPE-05-migration-runtime` (stacked on PIPE-03)
- WORKTREE: `/home/nextstep.co.ke/.cache/pipe05-wt`
- SQLite-compatible Alembic migrations through one head `b9c0d1e2f3a4`; fresh upgrade/downgrade/upgrade round-trip passes on SQLite and PG16.
- Startup `create_all` skipped on Postgres unless `NEXTSTEP_STARTUP_CREATE_ALL=1`; scraper/migration helpers no longer create schema; `scripts/bootstrap_prod.sh` runs runtime preflight + Alembic.
- Requirements split into runtime (`requirements.txt`, re-pinned to observed prod venv), dev (`requirements-dev.txt`), optional (`requirements-optional.txt`); added read-only `scripts/check_runtime.py` preflight.
- Committed reviewed live scraper config edits (`jobwebkenya` selector scope, `runinga` source/URL, per-site `verify_tls`/`content_separator`).
- Checks: ruff check + format pass; 567 backend tests pass; PG16 migration round-trip passes.
- Pending owner approval: install `alembic` into production venv, run `alembic upgrade heads`, deploy branch. Production currently lacks `alembic` and still has two `alembic_version` rows.

## 2026-12-22 — EMB-01

- Branch: `feat/EMB-01-canonical-embedding-identity` (stacked on PIPE-05)
- WORKTREE: `/home/nextstep.co.ke/.cache/emb01-wt`
- Added `embedding_models` metadata registry + migration `d5e6f7a8b9c0`: seeds single active canonical model `e5-small-v2` v1 (`intfloat/e5-small-v2`, dim 384), enforces one active row, removes legacy `intfloat/e5-small-v2` rows from `job_embeddings`.
- Search reads active model metadata and ignores non-matching model names or wrong-dimension vectors, returning `embedding_model` metadata.
- Embedding refresh uses title + description for active usable jobs; added `embedding_coverage()` and `backfill-embeddings` CLI (`--apply` required for writes, dry-run default) to delete stray rows and re-embed pending jobs under canonical id.
- Checks: ruff pass; full backend suite 578 passed; SQLite + PG16 migration round-trips pass; production read-only dry-run reports 100 legacy rows, 505/2801 canonical coverage (18.03%).
- Production read-only baseline: 505/2,801 active usable jobs embedded canonically (18.0%), 100 legacy rows; 95% target needs ~2,296 more embeddings. No production changes made; owner approval required for `alembic upgrade heads` + `python -m cli backfill-embeddings --apply`.
## 2026-12-22 — GOV-01 source expansion

- Branch: `feat/GOV-01-gov-ingestion-quality`
- Added 78 live-verified sources to `government_sources.yaml`: 7 missing counties (completing all 47), Council of Governors careers, 21 public universities, 16 public agencies/institutions, 15 banks, and 18 large Kenyan companies. Banks/corporates remain `gov_careers` with `group: bank` / `group: corporate` and `allowed_hosts` for external ATS/application portals.
- KCB and Standard Group were added as `Unverified` placeholders because official pages returned Cloudflare 403 during live checks; all other additions are `Verified (Active)`. Config now has 268 sources (141 national, 47 county, 47 county assembly, 15 bank, 18 corporate), 193 Active/Verified, 540 URLs.
- Checks: ruff clean; 26 focused tests passed. No production DB or deploy changes; quarantine apply and merge/deploy still require owner approval.
## 2026-12-22 — PIPE-04

- Branch: `feat/PIPE-04-scheduling-coverage` (stacked on PIPE-03)
- WORKTREE: `/home/nextstep.co.ke/.cache/pipe04-wt`
- Implemented scheduling/stage coverage: dedicated timers in `deploy/systemd/` for pipeline (6h: scrape+process+dedupe), ingestion (4h at 01/05/09/13/17/21 UTC), embeddings (30m at :15/:45), analytics (daily 02:00), ranking (daily 03:00), and drift (daily 04:00); stale `nextstep-api.service` replaced with live-aligned `nextstep-backend.service`; owner-approved `scripts/install_systemd_units.sh` backs up and installs all units, daemon-reloads, enables timers, and prints `systemctl list-timers`.
- Added shared non-blocking write lock `/tmp/nextstep-write.lock` plus per-job locks in `app/core/locks.py`; `scripts/run_scheduled_job.sh` holds the shared lock across exec and exports `NEXTSTEP_WRITE_LOCK_HELD=1`; all CLI job commands and pipeline use `job_locks()`, so overlapping jobs exit 0 with `skipped_lock_held` without overlapping writes. Scheduled job units omit `PrivateTmp=yes`.
- Added ingestion interval gating (`min_interval_seconds` / `--min-interval-seconds` / `NEXTSTEP_INGESTION_INTERVAL_SECONDS`) using `IngestionState.last_run_at`, per-source skipped diagnostics, aggregate `skipped` status; ingestion timer uses 10,800s. Added embedding coverage reporting/logging on every run (including no-op) and CLI/log output.
- Tests: `backend/tests/test_scheduling_coverage.py` (8 tests) covers gating, coverage, locks, systemd coverage/installer, wrapper skip. Targeted scheduling/source-failure/pipeline tests 21 passed; full backend suite 561 passed.
- Checks: ruff check + format pass; bash -n pass.
- Deployment note: owner-approved live install pending (`sudo scripts/install_systemd_units.sh` then verify `systemctl list-timers --all 'nextstep-*'`). Live host still only had `nextstep-pipeline.timer` with `PrivateTmp=yes` as of PIPE-04. PIPE-01/PIPE-02 migrations remain pending owner-approved deploy.
- Next: PIPE-05 migration/runtime hygiene.

## 2026-12-22 — DS-09 / DS-11 / DS-12 (branches pushed? NO — SSH key blocked)
- `feat/DS-09-notebook-eval-hygiene` @ d5fe253: notebook picks best model by CV `best_score_` (not test table); test_ds09 (5 tests) green.
- `feat/DS-11-dbt-grain-tests` @ 33e2ca2: dbt models have grain keys + schema.yml unique/not_null (12 tests pass on temp Postgres); temp profile/DB cleaned.
- `feat/DS-12-unified-labels-admin-report` @ 3b3a34d: notebook uses canonical 7 labels + legacy map; test_ds12 (3 tests) green; `/api/intelligence/metric-registry` admin-only (DS-14) exposes trained_at/eval_metrics/drift.
- All three: ruff clean, targeted tests pass. `git push` fails (`Permission denied (publickey)`). Next: AUD-09 provider checkout (Stripe `t=...,v1=` signature + real checkout URLs), then AUD-15 E2E.

## 2026-12-22 — AUD-09 (partial: Stripe signature scheme)
- Branch `feat/AUD-09-stripe-signature-scheme` @ 1647825.
- `_verify_stripe_signature` implements Stripe `t=...,v1=...` (signs `f"{ts}."+payload`, multi-v1 rotation, 300s staleness tolerance); M-Pesa plain-HMAC unchanged. `test_aud09_stripe_signature.py` (6 tests) + updated `test_payment_webhooks.py` Stripe helper → 26 passed; ruff clean.
- Still pending AUD-09: real Stripe/M-Pesa checkout URLs in provider test envs (needs owner credentials).
- All local commits: DS-09 d5fe253, DS-11 33e2ca2, DS-12 3b3a34d, AUD-09 1647825. `git push` blocked (`Permission denied (publickey)`) — record local heads; push when SSH access restored.

## 2026-12-21 — PIPE-06

- Branch: `feat/PIPE-06-observability` (stacked on PIPE-04)
- WORKTREE: `/home/nextstep.co.ke/.cache/pipe06-wt`
- Implemented pipeline audit fields (`results.details.audit` on `pipeline_incremental` `ProcessingLog` rows): per-stage counts in/out, durations, failures/degraded, duplicate counts, confidence distributions, embedding model/dim/degraded/coverage, and model registry versions; progress updates persist the audit snapshot with step durations.
- Added admin-only `GET /api/admin/pipeline/status` for coverage, last successful runs, latest audit, and model state with no secrets/env/driver errors; public `/api/health` unchanged.
- Tests: backend/tests/test_pipeline_observability.py added (6 tests); full backend suite 559 passed.
- Checks: ruff check + format pass.
- Rebased onto PIPE-04; audit/observability now builds on scheduled stages and shared write locking.
- Next: EMB-01 canonical embedding identity (Phase 1); deploy needs owner approval + `alembic upgrade head`.
## 2026-12-27 — AUD-37 audit top-5 fixes (partial)

- Branch: `feat/AUD-37-audit-top5-fixes`, worktree `/tmp/opencode/aud37`, rebased on `main` @ `455b4fd`. Includes `2d0cdd3` from `feat/audit-remediation-2026-12-27` (another session's assessment authorization fix).
- Context found this session: the live checkout moved to `main` (PAY-03 deploy). My uncommitted auth work was preserved in `stash@{0}` and in the uncommitted worktree `/home/nextstep.co.ke/.cache/audit-remediation-20261227`. I copied it read-only into the AUD-37 worktree. I did not modify the live checkout or that worktree.
- Done: fixes 1-3 (assessment authz via `2d0cdd3`; refresh-token removal and `token_version` revocation with migration `a7b8c9d0e1f2`; intelligence routes and `/api/ingestion/status` admin-only, generic error); fix 5 partial (rank before paging over a 200-row window); fix 4 partial (max-only salary rows).
- Open from the top 5: fix 4 persisted low-confidence events, confidence coverage, small-sample weekly guard, dead query, LMI currency split; fix 5 active-job filters, recommend.py stale demand/overlap/embedding cache, two-period trends, incremental skill trends.
- Retired: Pesapal status hardening (Pesapal not on main; Paystack is the only provider per the AGENTS.md change).
- AGENTS.md change: AUD-09 is now Paystack-only (PAY-02) for card and M-Pesa. Not implemented in this pass.
- Deploy notes: run `alembic upgrade head` (adds `users.token_version`) before restart. Existing access and refresh cookies stay valid until users sign in again after the column exists (default 0 matches existing tokens). Frontend no longer reads a refresh token from JSON, so old localStorage refresh tokens are dropped on next save.
- Checks: `ruff check backend` and `ruff format --check backend` pass (ruff 0.14.14 installed to `/tmp/audit37-tools`). Targeted pytest over auth, sessions, assessments, route protection, intelligence, search, rank-before-page, salary, ranking, embedding, public health, Google OAuth and employer access: 221 passed and 1 failed in one run (`test_ranking_trainer.py::test_train_ranking_model_success`, the fallback fail-closed behavior from `2d0cdd3`). That test was then updated and `test_ranking_trainer.py` re-run: 6 passed. The full suite was not run end to end.
- Local commit: `65e1c93` on `feat/AUD-37-audit-top5-fixes` (on top of `2d0cdd3`). PUSH BLOCKED: `git push` returned `Permission denied (publickey)` for `git@github.com:Simonwafula/Next_step.git`, the same SSH failure recorded in earlier handoffs. Resume by running `git push -u origin feat/AUD-37-audit-top5-fixes` once SSH access works, then confirm `git ls-remote origin feat/AUD-37-audit-top5-fixes` matches `65e1c93`.

## 2026-12-27 — AUD-37 continued
- Branch: `feat/AUD-37-audit-top5-fixes` (worktree `/tmp/opencode/aud37`). New migration `b8c9d0e1f2a3` (persisted low-confidence salary events) is the head, after `a7b8c9d0e1f2`. Run `alembic upgrade head` before deploy (adds `users.token_version` and `salary_low_confidence_events`).
- Fix 5 now covers: active and recent postings only in recommendations, the realism gate on skill overlap, cached target embeddings, two-period trends with minimum samples, and window-limited skill-trend recompute.
- Fix 4 now covers: max-only salaries, one currency, persisted low-confidence events, coverage with either bound, the dead query removed, and the LMI weekly small-sample guard.
- Test updates: `test_ranking_trainer.py::test_train_ranking_model_success` and `test_ranking_integration.py::test_training_pipeline_integration` assert the fail-closed gate from `2d0cdd3`. `test_embedding_identity.py` head bumped to `b8c9d0e1f2a3`. `test_intelligence_products.py` passes the DB session to the low-confidence log.
- Checks: `ruff check backend` and `ruff format --check backend` pass. Targeted run of 249 tests covering AUD-37, LMI, intelligence, salary, ranking, search, embedding, auth, sessions, assessments, public health and dashboard boot: 248 passed and 1 failed (`test_ranking_gate.py::test_fallback_uses_job_attribute_subset`, the same fail-closed conflict). That test was updated and the ranking files re-run: 17 passed. Full backend suite not run end to end.
- Local commits on `feat/AUD-37-audit-top5-fixes`: `65e1c93`, `c32bdfc`, `d240f07` (head). Push still BLOCKED: `Permission denied (publickey)`. Resume with `git push -u origin feat/AUD-37-audit-top5-fixes`, then confirm `git ls-remote origin feat/AUD-37-audit-top5-fixes` shows `d240f07`.

## 2026-12-27 — FEAT-01 user-facing feature review and backlog

- Branch: `feat/FEAT-01-user-feature-review` in `/tmp/opencode/feature-review-wt` (based on `main` @ `7ae2732`), docs-only.
- Created `docs/feature-review.md` (canonical status matrix, evidence, gaps, operator-verification list, retired/deferred evaluation) and `docs/feature-todo.md` (P0/P1/P2 actionable feature backlog).
- Corrected stale claims in `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`, `docs/integrations.md`; added historical banners to beta/pivot/LMI/outcomes/plans docs and `docs/product.md`; linked new docs from `README.md`.
- Headline gaps: no CV upload/LinkedIn import; job alerts don't deliver (no active scheduler); notifications are storage-only; career tools mock/unrouted; beta communications/rewards stubbed; assessment/employer/evidence/Career Insights are backend-only and `/api/v1/integrations/*` unmounted.
- Checks: ruff check pass; ruff format --check pass (315 files); full backend suite 905 passed (615s). No code changed.
- Push: blocked (`git@github.com: Permission denied (publickey)`); local commit on `feat/FEAT-01-user-feature-review`, push when SSH access is restored.
- Next: review the matrix and F01–F12 priorities with the owner, then merge/start with F01 (CV upload → profile/evidence) and F03 (alert delivery + notification center); live-provider verification still pending.

## 2026-12-27 — TODO-F01 CV upload and structured import

- Branch: `feat/TODO-F01-cv-upload-import` in `/tmp/opencode/todo-f01-wt` (stacked on `feat/FEAT-01-user-feature-review` @ `76e9ab8`; based on older `main`, docs commit included as ancestor).
- Added `POST /api/users/cv/preview` and `POST /api/users/cv/apply` (signed-in `get_current_user`), `backend/app/services/cv_import_service.py` (in-memory PDF/DOCX/TXT extraction, deterministic parser with confidence/evidence spans, idempotent profile + `CandidateEvidence` + `VerificationProvenance` apply), and a dashboard Profile-tab "Import your CV" review UI (`frontend/dashboard.html`, `frontend/js/dashboard-ui.js`). No raw file/text stored; evidence rendered with DOM `textContent`; existing profile form left unchanged for F02.
- Tests: `backend/tests/test_cv_import.py` (10 tests) plus existing dashboard/boot/evidence suites; full backend suite 915 passed; ruff check + format pass (317 files); `node --check` pass.
- Docs updated: `docs/feature-todo.md`, `docs/feature-review.md` (CV row now Implemented on branch), `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`, `changemap.md`, `.pilot/tasks/TODO-F01.json`.
- Push: attempted `git push -u origin feat/TODO-F01-cv-upload-import`; failed with `git@github.com: Permission denied (publickey)` (exit 128). Branch/commit remain local; push pending until SSH access is restored. Not merged/deployed. Next backlog item: TODO-F02 profile completion fields; coordinate merging/deploying FEAT-01, TODO-F02 etc. when push access and deploy window are available.

## 2026-12-27 — TODO-F02 profile completion and grounded suggestions

- Branch: `feat/TODO-F02-profile-completion` in `/tmp/opencode/todo-f02-wt` (stacked on `feat/TODO-F01-cv-upload-import` @ `de8819c`).
- Added `backend/app/services/profile_fields.py` (phone/URL/experience/location/certification/salary validation; 422 before writes), `backend/app/services/profile_suggestions.py` and `GET /api/users/profile-suggestions` (grounded counts from active 60-day postings, low-confidence flag, salary only when posted rows back the role), extended `GET/PUT /api/auth/profile`, nullable `UserProfile.certifications` with Alembic `e7f8a9b0c1d2`, and 12-field completeness.
- Dashboard form now covers phone, canonical experience levels, certifications, multiple locations, salary (KES/USD), LinkedIn and portfolio URLs, with a suggestions panel and CV-preview chips using safe DOM rendering.
- Tests: `backend/tests/test_profile_completion.py` (30 tests); updated `test_auth_cookies.py`, `test_migration_chain.py`, migration round-trip heads and `test_runtime_check.py` for head `e7f8a9b0c1d2`; `seeker_flows.cjs` and `seeker_browser.py` updated. Full backend suite `945 passed in 1405.99s`; ruff check/format pass; `node --check` pass.
- Docs updated: `docs/feature-todo.md`, `docs/feature-review.md`, `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`, `PLAN.md`, `changemap.md`, `.pilot/tasks/TODO-F02.json`.
- Deploy: needs `alembic -c backend/alembic.ini upgrade heads` before backend restart (startup `create_all` does not alter existing tables). Merge order: FEAT-01 -> TODO-F01 -> TODO-F02, then rebase onto current `main` (`cc06c1d`) and move migration onto production head `d0e1f2a3b4c5`.
- Push: attempted `git push -u origin feat/TODO-F02-profile-completion`; failed with `git@github.com: Permission denied (publickey)` (exit 128), so the branch and commit remain local and push is pending until SSH access is restored.

## EXTRACT-04 + EXTRACT-05 · 2027-01-01 · Hybrid evidence and offsets

Branch `feat/EXTRACT-04-hybrid-evidence` off `main` (`4b20b3a`), committed and pushed for independent review; not merged or deployed. Production remains on `SKILL_EXTRACTOR_MODE=patterns`.

Fixed the six documented hybrid failures and the 15 T-209 location-evidence defects. SkillNER transformed-text offsets now map back to the original source and exact occurrence, so stored evidence and spans agree and publisher-only sales/marketing stays excluded. Added the `sql (programming language)` canonical alias so hybrid emits one `sql` skill. Entity evidence, field and offsets now identify one source occurrence: description lines/phrases/short lines use description offsets, title evidence uses title offsets, and repeated values resolve to the selected occurrence rather than always the title.

Checks: Ruff check passed; Ruff format reported 358 files already formatted; full backend suite passed `1144` tests in `patterns` mode and `1144` tests in `hybrid` mode with isolated SQLite. Focused extraction/entity tests passed in both modes. The frozen T-209 pattern gate exited 0 without regenerating the baseline. The read-only pre-label replay matched all 150 hashes: unsupported evidence failures went from 15 to 0, location evidence support from 0.877 to 1.0 (1.0 by source), and flagged records from 104 to 92 (89 location, 3 organization) with location precision/recall/F1 unchanged.

T-209 remains in Verify and ML-EVAL-01 remains Partial: human-reviewed `labels.jsonl` is still absent and reviewed-label acceptance cannot be claimed. The 92 remaining value/boundary differences need review; next open item is independent review and merge of `feat/EXTRACT-04-hybrid-evidence`. No production settings, data or services changed.

## ML-EVAL-01 · 2027-01-01 · Prioritized review queue

Branch `feat/ML-EVAL-01-review-workflow` stacked on `feat/EXTRACT-04-hybrid-evidence` (`e932528`); not merged or deployed. No production settings, data or extractor mode changed.

Added `review_queue.py` and the `ner-review-queue` CLI to classify fresh predictions against frozen benchmark pre-labels: 92 `needs_review` rows are ordered before 58 deterministic `agreement` rows, with issue-type priority, per-source and per-issue summaries, and no descriptions stored in the queue. `ner-annotate --queue` now focuses on flagged rows and prints evidence and reference differences; `--accept-agreements` is an explicit reviewer action that records `status: reviewed`, `prefilled: true` and `review_method: queue_agreement` while skipping stale text hashes. Benchmark label metadata now reports `review_methods` and `prefilled_labels`.

Checks: new review-queue tests plus entity evaluation and extraction regression suites 39 passed; full backend suite 1148 passed (isolated SQLite, patterns mode); Ruff check clean and format 360 files. Read-only production replay matched all 150 hashes and produced the 92/58 split above; queue written only to the private cache.

ML-EVAL-01 remains Partial and T-209 remains open: human-reviewed `labels.jsonl` is still absent, so reviewed-label acceptance cannot be claimed. Next: independent review/merge of this branch, then reviewers adjudicate the 92 flagged rows and spot-check the 58 agreements. No production data or services changed.
