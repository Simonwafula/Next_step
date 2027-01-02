# ChangeMap (Tasks, Subtasks, Logs)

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

## DES-27 · 2027-01-02 · Dashboard visual alignment

Branch `feat/DES-27-dashboard-alignment` off `main` (`32b8bc2`); not merged or deployed. Live docroot is `frontend/`, so merge requires owner approval.

Aligned `frontend/dashboard.html`, `frontend/admin.html` and `frontend/management.html` on the green/paper workspace visual language in new shared `frontend/styles/workspace.css`, loaded after each page's stylesheet. Preserved every existing ID, route, tab order, permission, API call, copy string and test-asserted markup. Admin and management headers use the shared brand mark and Georgia/system typography; admin external Google Fonts links were removed. Public pages remain on their existing stylesheets.

Fixed three seeker rendering defects in `frontend/js/dashboard-ui.js`: `betaProgressPanel` toggles `hidden` so the panel can become visible; momentum bars use `.momentum-track`/`.momentum-fill` with day and value labels plus a load-error message; the activity feed uses class-based markers without inline styles or emoji icons.

Checks: `node --check` on changed scripts passed; frontend Node harnesses (`frontend_audit_ui.cjs`, `seeker_flows.cjs`, `payment_callback.cjs`) passed; targeted UI suites `87 passed`; Ruff check passed and Ruff format reported 360 files already formatted. Chromium mocked-API checks at 1440, 834 and 390 passed for all three dashboards and public pages with no horizontal overflow, console errors, failed requests or external font requests; management kept `aria-current="location"` and section routing; hidden beta panel and failed-data empty states verified. Full backend suite passed `1150` tests (isolated SQLite, patterns mode).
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

## TODO-F02, TODO-F03, TODO-F04, PLAN-4.1 and AUD-15.1 · 2026-12-31

Integrated the profile, delivery and preview drafts in an isolated checkout based on `eea6ce5`. Reconciled the profile form with the live edits. Retained the original live worktree. Added an explicit email choice distinct from the old hardcoded delivery method. Existing alerts remain in-app only. A verified user may request administrator review for deletion or withdraw it. Requesting review pauses alerts and removes consent. There is no automatic erasure.

The worker commits the notification and unique alert/job claim before external delivery. A crash can leave an email unconfirmed or missed. Retrying cannot send a second email for the same claim. Two invocations of the scheduled wrapper on one synthetic job produced one notification, one ledger row and two processing logs. No email left the machine. Checked the 15-minute calendar starting at minute 07. The timer was rendered into a temporary directory only.

Ruff lint and format passed on 353 backend files. The initial suite passed 1,090 and failed four. Fixed `NoSuchTableError: job_alerts` in partial SQLite catalogues and isolated the password reset test limiter after `429 == 503`. The repeat passed all 1,096 with `DATABASE_URL=sqlite://`, development mode, transformers disabled and the configured pattern extractor. Isolated PostgreSQL 16 installed through `d0e1f2a3b4c5`, upgraded to `e2f3a4b5c6d7`, rolled back to the previous release and upgraded again. One head. Verified JS syntax, seeker flows, payment callback and frontend audit Node checks.

Chromium caught the hybrid session wrapper making missing deletion requests look pending and a same-page dashboard link that left Tracker hidden. Corrected both. The synthetic browser journey passed profile reload, search, redirects, saving, preview with zero and one match, no write before save, pause/resume, email opt-in and withdrawal, first delivery and repeat, notification read state, deletion request, reload, withdrawal with alerts still paused, tracking, both sign-outs with 401 on reload and password reset. The browser harness allows 30-second assertions and a higher test-only limit for rapid reloads. Replayed two saved MyJobMag pages with 10/10 and 6/6 duties/requirements. The remaining layouts and independent live vacancy checks are outstanding.

### BLOCKED · Operator and provider checks

- AUD-01 has no approved disposition for the flagged public CSV. Leave the file unchanged pending a separate owner decision. Verify the approved change independently.
- TODO-F03 and AUD-15.1 have no configured test mailbox. Without SMTP the non-development reset response is `503 Password reset email is currently unavailable. Please try again later.` Verified a synthetic email link. Verify a real delivery and scheduled run on staging once configured.
- AUD-09 and AUD-15 lack a configured staging checkout and Paystack test key. Offline callback, replay and payment checks passed. Run card, M-Pesa and provider webhooks in test mode. Do not use live payments.
- PLAN-4.1 still needs an approved retention and erasure policy. The pending queue contains only account IDs and timestamps. Test the approved procedure on synthetic records.
- The live branch contains uncommitted T-209 and profile work. Preserve those edits before an approved deployment. No production migration, timer, restart or data repair was performed.

## OPS-29 · 2026-12-31 · Verification and branch cleanup

Closed MGT-00 through MGT-05 from one read-only PostgreSQL snapshot, OPS-27.1 from the journal and processing logs, and EXTRACT-02 from two saved adverts and listing fallbacks. Added the ADVIS-01 decision from its draft. The [register](PLAN.md) has 53 unique open items, split 8 / 35 / 10. See the [evidence and remaining boundaries](docs/ops-29-review.md).

Integrated the ML-EVAL-12 offline drift comparison from `c633468` on top of `e4acf96`. Reconciled both handoff histories. Removed four already-merged GitHub extraction branches and 26 local names after ancestry checks. Kept clean worktrees detached at their original commits. Preserved worktrees with changes, stashes and the live checkout.

Ruff lint and format passed on 343 backend files. The full isolated SQLite suite passed 1,042 tests with APP_ENV=dev and the site's SKILL_EXTRACTOR_MODE=patterns. The default hybrid run passed 1,036 and failed six extraction cases. A separate focused pattern run passed 50 tests. Checked register counts, local links, Pilot JSON, both vacancy replays, aggregate directory counts and staged whitespace. No deployment, schema changes or production data writes.

## EXTRACT-05 · 2026-12-30 · Extraction integration

Integrated EXTRACT-01 and EXTRACT-02 at `72285a1` with EXTRACT-04 at `e2414b3` and EXTRACT-05 at `6d6c3ba`. Published both pending feature branches. Combined the overlapping reception aliases and kept database management under a single tag. Reconciled the register and both handoff histories. No changes to authentication or production data.

Ruff lint and format passed on 341 files. The Node frontend audit and syntax check passed. SQLite with APP_ENV=test passed 1,027 tests and failed two reset-token fixtures. Both require APP_ENV=dev. All 60 tests in the refresh revocation and three extraction files then passed in dev mode, including four new regression cases.

## EXTRACT-01, EXTRACT-02 and EXTRACT-04 · 2026-12-28 · Implemented on feature branch

Preserved advert blocks across four HTML scrapers and the government connector. Split criteria, skills and duties with source spans. Added publisher dates, tenure, experience, vacancy-specific application routing, and escaped section lists. Search, matching and new embeddings use role text and criteria. No schema change. [Replay results and EXTRACT-03 dry run](docs/vacancy-extraction-review.md#replay-on-28-december-2026) cover the two original public layouts and 3,667 rows across five sources.

Ruff 0.14.14 lint and formatting passed on 337 files. Node UI checks, 95 focused SQLite tests, two local Chromium mobile replays, and 75 document links and anchors passed. The full SQLite run passed all 990 collected tests. A separate final run passed all 15 vacancy tests, including two added after collection. Both mobile replays also passed with role-only titles and employers recovered from the page. No deployment or historical writes.

**[Master task register](PLAN.md)** tracks current work. This log preserves dated implementation notes, including earlier push and deployment results that later releases superseded.

## ML-EVAL-01 · 2026-12-27 · IN PROGRESS

Added nine evaluation rows and five extraction tasks to [PLAN.md](PLAN.md). Five more proposals extend existing work. All 46 previous items remain, for 60 open rows (10 P0, 40 P1, 10 P2). Recorded [two source comparisons and a repeatable diagnostic](docs/vacancy-extraction-review.md). The stored requirements field was empty on all 3,656 qualifying rows. The Red Cross duty count changed from two to ten when the same extractor received only the duty list. Current replay returned Nairobi on 813 of 831 missing links with the selected marker. No records changed.

Verified both public adverts, the two local HTTPS job responses, read-only aggregate SQL, in-memory replays and the documented comparison on both layouts. Pinned Ruff 0.14.14 lint and format passed, 977 isolated SQLite tests passed. The initial unpinned tools lacked SQLAlchemy and used a different Ruff version. Repeated with the existing development environment. Human adjudication and parser changes remain open.

## OPS-28 · 2026-12-27 · DONE

Consolidated current work in [PLAN.md](PLAN.md) with 46 unique open items across P0 (8), P1 (30) and P2 (8). Reconciled OPS-27, guest search, runtime, model tasks and CV deployment. Linked the older checklists to the register and preserved dated logs and detailed acceptance criteria. Recorded the M-08 build draft, two migration dependencies and a government scheduling decision without changing those branches.

Checked IDs, counts, local links and anchors, all 11 open feature IDs and all eight in-progress Pilot records. Ruff lint and format passed on 333 files. The separate development environment passed all 977 backend tests with SQLite and transformer loading disabled. Documentation and task records only.

## OPS-25 · 2026-12-27 · DONE

Combined the remaining entity extraction, scraper application links, pipeline reporting, ranking sample, dbt, audit and payment verification work with live main at `14bd0d5`. Kept the catalogue walkthroughs under `docs/design/` for review. AUD-37 is published separately at `9aa9748` and needs a coordinated migration for session revocation and salary reporting.

The earlier integration run failed three ranking tests. Fallback training now reports the failed promotion gate consistently. The positive promotion fixture uses independent served sessions. The PostgreSQL scraper defers employer and location extraction to post-processing. Administrator status reads pipeline data and retired scheduling requests return 410. The bootstrap uses the same six timers as the VPS. Historical instructions moved to `docs/archive/`.

Ruff lint and formatting, 48 focused SQLite checks, all three Node harnesses and the disposable PostgreSQL grain and median checks passed. The runtime preflight passed 50 requirements. The database and release both report `d5e6f7a8b9c0`. The integrated SQLite suite passed 900 tests. The focused run covered the subsequent workflow and ingestion changes. Both scraper row formats passed separately after removing unused organization creation. Public smoke response fixtures and shell syntax passed.

Fast-forwarded GitHub and live main to `ab52d6e`. The site account could not append the root-owned stash log. Saved the matching ingestion edit as a named OPS-25 stash with its existing owner, then deployed as the site account. Restarted the backend without a migration, backfill or timer change. Public health, search and static files passed. Anonymous ingestion metrics changed from 200 to 401 and the pipeline status route from 404 to 401. The degree query returned two rows.

## PAY-04 · 2026-12-27

Paystack accepted the production credentials on a read-only API call. Restarted the backend to load the live configuration. Public health and database status were healthy. The callback and its script matched the release. A locally signed non-payment ping returned 200 and was ignored. Missing and invalid signatures returned 401, as did an anonymous order status request. The order count was unchanged. No payment was initiated.

No named endpoint or delivery history was visible through Paystack's API. A default dashboard URL is separate. AUD-09 remains open for provider-originated delivery and the complete checkout flow.

Ruff lint and format, the Node callback harness and 39 isolated SQLite payment and subscription tests passed. Application files are unchanged from the release with 799 passing tests.

## PAY-03 · 2026-12-27

Integrated the Paystack-only checkout from `9a64da4` with the FE-01 follow-up from `5a1f5cf` on `feat/PAY-03-live-integration`. Kept the job detail links and sign-in fixes. Resolved the handoff log by keeping the latest FE-01 record and the PAY-02 record. The combined backend and frontend match the isolated run with 799 passing tests. Ruff lint and formatting, Node payment callback, frontend audit and seeker flows passed again.

Deployed `7352c0e` on GitHub and live `main`. Restarted `nextstep-backend.service` without a migration. The database preflight found zero payment orders. All 17 HTTPS checks passed. The served payment page and four payment scripts match the release. The Paystack webhook rejected an unsigned ping with 401 and all three retired webhooks returned 404. The owner status endpoint and account endpoint required sign-in. Health, dashboard, homepage and search returned 200. Chromium confirmed the cancelled and missing-reference views over public HTTPS.

Production checkout remains disabled with the test key. No live charge or production order was created. A hosted staging checkout and provider-signed delivery remain open under AUD-09. Follow [payments](docs/payments.md) for separate live credentials and webhook configuration.

## PAY-02 · 2026-12-27

PAY-02 moved from open to implemented on `feat/PAY-02-paystack-only`. Paystack is the only gateway. Checkout uses the existing order model and hosted mobile money or card payment. Both an authenticated owner status check and a signed charge event can settle the order once. The production guard rejects test keys. Removed alternate routes, configuration, unused provider clients and the archived payment prototype. No database migration or production restart.

Ruff check and format passed. The isolated SQLite suite on 5a1f5cf with the payment patch had 799 passed. The payment, paywall and frontend tests on the release branch had 51 passed. Node callback, frontend audit and seeker flow checks passed. Chromium verified the local callback with simulated responses.

Provider test mode accepted a KES 300 hosted checkout and returned its reference, amount and plan. A separate sandbox M-Pesa charge using Paystack's documented test number succeeded. Verifying twice granted one synthetic Professional subscription and produced one notification. No real funds or production rows were used.

BLOCKED for AUD-09 end-to-end verification. Hosted Chromium stopped at “Performing security verification”. The provider API succeeded independently. The test endpoint list was empty and no isolated public staging origin was available. Use a public HTTPS staging deployment and isolated database to verify the hosted checkout and signed webhook delivery. Reconcile prior pending orders before cutover. Production requires a live key and separate webhook configuration. See [payment setup](docs/payments.md).

Git SSH reported `git@github.com: Permission denied (publickey).` The GitHub connector supports publishing the same tree. The branch starts from the published FE-01 tip `e12408b` to exclude the unrelated, unpublished local frontend follow-up.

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

Verified the combined code at `9fd262f` on `origin/feat/OPS-22-integration`. All 27 published feature tips at review time are ancestors. The integration includes MGT-00 through MGT-05, DS-01 through DS-05, DS-13 through DS-15, PIPE-04, PIPE-05, EMB-01, GOV-01 and OPS-21. Kept the Monday ranking timer, shared write lock, guest link selection and session tracking. The two existing scraper edits match the tracked PIPE-05 versions byte for byte.

The first two runs exposed shared lock permissions, a persisted test model and Alembic disabling application loggers. Isolated test files and preserved loggers. With DATABASE_URL=sqlite:// and transformer downloads disabled, backend pytest passed 755 with 12 skips for the missing spaCy English model. Ruff check and format, Node seeker flows, changed frontend JS syntax, scheduler shell syntax and git diff --check passed. No production service restart, migration, timer install or model rebuild.

## REPO-01 · 2026-12-20

Combined the seeker interface and account work with the audit fixes for signing keys, deduplication and scoring, plus pipeline locking, logging and the embedding migration. The merge includes all 40 reviewed feature branch tips. The four guest search follow-ups use GUEST-01 through GUEST-04 because their original audit numbers overlap existing work.

Ruff, Node and Chrome passed. The complete backend suite had 565 passes and 12 skips. [Combined checks](https://github.com/Simonwafula/Next_step/actions/runs/50657217427). The temporary CI workflow stays outside main.

This change covers GitHub only. No server changes or production migrations were run. Before deploying, verify the production SECRET_KEY meets the new startup requirements and review the embedding migration with a database backup. Payments remain deferred.

## T-SEARCH-QUEUE — Guest search follow-up (2026-12-10)

The [controlled guest checks](docs/guest-search.md) are complete. [AUD-15](PLAN.md#p0-first-priorities) tracks live destination verification.

- [x] GUEST-01 — Review the first five results and vacancy destinations for ten Kenyan guest queries. Repeat after the fixes.
- [x] GUEST-02 — Carry degree, skills, and location through candidate selection and ranking.
- [x] GUEST-03 — Show an advert-backed match reason and distinguish posting and discovery dates.
- [x] GUEST-04 — Use consistent guest application links and distinguish source-listing fallbacks.

## AUD-34 (2026-12-12)

Status: DONE (branch `feat/AUD-34-secret-key-guard`, from `main` `e86decd`; not merged or deployed). `SECRET_KEY` no longer defaults to a public placeholder: production refuses to start with a missing, placeholder, or short key; dev/test use a random per-process key. Found by an external code review (Antigravity). The production env file passes the guard, so deploying needs no env change. Tests: `backend/tests/test_secret_key_guard.py` (24). Checks: ruff check and format clean; full pytest 553 passed (529 before).
## AUD-35 (2026-12-12)

Status: DONE (branch `feat/AUD-35-dedupe-pagination`, from `main` `e86decd`; not merged or deployed). Incremental dedup used OFFSET over a set that shrinks on each commit, skipping a batch after every batch; now keyset pagination on job id. Found by an external code review (Antigravity). Test: `backend/tests/test_incremental_processing.py::TestIncrementalDedup::test_every_new_job_processed_across_batches` (failed 4/7 before the fix). Checks: ruff check and format clean; full pytest 530 passed.
## AUD-36 (2026-12-12)

Status: DONE (branch `feat/AUD-36-match-score`, from `main` `e86decd`; not merged or deployed). Match score now weights every evaluated component (salary-only no longer gives 100%); fixed salaries match; skill extraction uses whole tokens (no more `r`/`go`/`java` substring hits). Found by an external code review (Antigravity). Users will see lower, more honest match percentages after deploy. Tests: `backend/tests/test_match_score_weights.py` (13). Checks: ruff check and format clean; full pytest 542 passed. May need a small rebase against `feat/DS-01-e5-prefixes`, which edits the imports and embedding calls in the same file.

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
## DS-05 (2026-12-22)

Status: DONE (branch `feat/DS-05-lmi-small-samples`, stacked on `feat/DS-04-retraining-loop`; not merged or deployed). `services/lmi.py` now has a minimum sample rule: `calculate_growth_rates` returns `trend="insufficient_data"` when the recent week or the baseline week has fewer than 6 posts, so counts of 1 to 5 cannot become a trend. Growth now compares the latest 7 days with the same 7 days one month (4 weeks) earlier instead of the prior week, and the trend band is ±10% (`TREND_THRESHOLD_PCT`) instead of ±5%; extra `recent_count` and `baseline_count` fields show the sample. `get_market_trends` fetches at least 35 days for the growth calculation while the reported daily series keeps the requested `days` window. `get_trending_skills` requires at least 6 mentions in both periods. Salary medians now use the midpoint when both `salary_min` and `salary_max` exist (`salary_midpoint` and `_salary_midpoint_expr`), else the known bound, in `get_weekly_insights` and `get_salary_insights`.

Tests run: new `backend/tests/test_lmi_small_samples.py` (6 tests: counts 1 to 5 in either week give `insufficient_data`; growth ignores the prior week and compares with the month-earlier week; 10% change is stable; decline over 10% is declining; salary midpoint helper; weekly insights median uses midpoints for min/max/both). All 6 fail on the old code (import error for `salary_midpoint`) and pass on the new code. Also `test_admin_processing_endpoints`: 13 passed together. `ruff check` and `ruff format --check` clean on the changed files.

## DS-04 (2026-12-22)

Status: DONE (branch `feat/DS-04-retraining-loop`, stacked on `feat/DS-03-ranker-gate`; not merged or deployed). Added `retrain_ranking_model`: it starts from the last training date (registry `trained_at`, or model metadata fallback) and uses only data after that date, or the last `days_back` on the first run. It computes label rate, feature means/ranges, mean result count, and top queries, then checks label rate bounds (`RANKING_LABEL_RATE_MIN` default 0.01, `RANKING_LABEL_RATE_MAX` default 0.90) and feature-mean shift (`RANKING_FEATURE_MEAN_SHIFT_MAX` default 0.35) against the current model reference. Promotion requires both the DS-03 gate and the drift check. `cli train-ranking --dry-run` prints data window, sample counts, gate result, gate metrics, and drift result, and changes no files. Promotion keeps the previous model in `ranking_model.prev.pkl` and its registry entry in `ranking_model.prev.json`; new `cli ranking-rollback` restores both. `load_algorithm_registry()` now returns a deep copy so failed/absent registry reads cannot mutate defaults. Systemd templates: ranking-train timer changed to weekly Monday 03:00 UTC and all unit templates now use live user/group `nexts6451`. Live timer install still needs owner approval; no production ranker was retrained.

Tests run: new `backend/tests/test_ranking_retrain.py` (9 tests: dry-run report and no files changed; promotion backup and rollback restore; failed gate leaves production unchanged; failed drift blocks promotion but reports gate; retrain uses only data after last training date; feature-shift drift check; rollback without backup fails; CLI dry-run output; weekly timer/live user templates). All 9 fail on the old code (import/collection error) and pass on the new code. Also `test_ranking_gate`, `test_ranking_trainer`, `test_ranking_integration`, `test_model_stack`: 34 passed; `test_ranking.py`: 11 passed after removing stale `backend/var` test artifacts (a leftover `ranking_model.pkl` from an earlier test run made one fallback test fail). `ruff check` and `ruff format --check` clean on 258 files.

## DS-03 (2026-12-22)

Status: DONE (branch `feat/DS-03-ranker-gate`, stacked on `feat/DS-15-metric-registry-live`; not merged or deployed). `services/ranking_trainer.py` trained the similarity feature at `0.0` for every example, and funnel examples had the same problem. `log_search_serving` now stores serve-time feature vectors in `SearchServingLog.result_features` keyed by job id, and the trainer uses those logged values per served session. The last served sessions form a time-based holdout (last 20% of sessions, at least one relevant session). It computes precision@10, NDCG@10, and AUC, compares the candidate with the similarity sort and the current model, and stores the metrics with `ml.model_registry.record_ranking_train`. A model that is worse than either baseline is rejected and the old file stays. Absent or constant features are excluded by name; the model artifact and registry record the named feature subset, `feature_contract_version`, and training window. `RankingModel.load` refuses a contract mismatch. `FEATURE_CONTRACT` now has real feature names (`semantic_similarity`, etc.) instead of numeric names. No production ranker was retrained. Live serving logs still need the DS-13 deploy to record session ids.

Tests run: new `backend/tests/test_ranking_gate.py` (6 tests: serve-time features and logged metrics; deliberately bad model rejected with old file intact; absent serve-time features use a named subset without `semantic_similarity`; fallback uses `recency_score` and `has_salary`; search log stores feature vectors; contract mismatch is refused). All 6 fail on the old code. Also `test_ranking_trainer`, `test_ranking`, `test_ranking_integration`: 16 passed; `test_model_stack`, `test_search_modes`, `test_search_session_id`: 25 passed. `ruff check` and `ruff format --check` clean on 257 files.

## DS-15 (2026-12-21)

Status: DONE (branch `feat/DS-15-metric-registry-live`, stacked on `feat/DS-14-admin-model-reports`; not merged or deployed). `backend/app/ml/model_registry.py` `get_metric_registry(db)` read `salary_coverage_pct` and `role_families_with_baseline` from an in-process snapshot that nothing fills, so live showed 0.0 and 0, and the ranking model state was absent. It now computes salary coverage from `job_post` salary bounds, takes the baseline family count from `get_baseline_health`, and reports `ranking_model_loaded` from the ranking model file. The drift and ranking-train systemd timers are still not installed live: the drift timer install needs owner approval, and the ranking-train timer must wait for the DS-03/DS-04 gate. The repo unit templates still name the old `nexts9742` user.

Tests run: new `backend/tests/test_metric_registry_live.py` (2 tests: seeded database reports 50.0% salary coverage and 2 baseline families; the ranking model flag follows the model file); the first fails on the old code. Also `test_model_stack`: 20 passed. `ruff check` and `ruff format --check` clean.

## DS-14 (2026-12-21)

Status: DONE (branch `feat/DS-14-admin-model-reports`, stacked on `feat/DS-13-search-session-id`; not merged or deployed). The registry, embedding-mode, quality-dashboard, and evaluation routes in `backend/app/api/intelligence_routes.py` answered anonymously on live (200 on 2026-12-21). They now require an administrator via `Depends(require_admin())`. Updated `test_model_stack.py` and `test_evaluation_service.py` to authenticate as an admin.

Tests run: new `backend/tests/test_intelligence_admin_reports.py` (8 routes x anonymous 401, ordinary 403, admin 200 = 24 tests; fails on the old code with anonymous 200). Also `test_model_stack`, `test_evaluation_service`, `test_intelligence_products`: 72 passed. `ruff check` and `ruff format --check` clean.

## DS-13 (2026-12-21)

Status: DONE (branch `feat/DS-13-search-session-id`, stacked on `feat/DS-02-salary-from-data`; not merged or deployed). The model review showed that live evaluation returned zero examples because `SearchServingLog.session_id` was always `NULL`: the search route passed `session_id=None`, while apply events used the `ns_session` cookie id from the redirect route. New `backend/app/api/session_cookie.py` holds the cookie name, age, `resolve_session_id`, and `set_session_cookie`. The search route reads the cookie (and sets it when missing) and logs that id; the apply redirect uses the same helper.

Tests run: new `backend/tests/test_search_session_id.py` (2 tests: search then apply with one cookie logs the same id and `evaluate_search_offline` returns one example; an existing cookie is reused); both fail on the old code. Also `test_public_apply_redirect`, `test_search_modes`, `test_evaluation_service`, `test_search_response_shape`: 14 passed. `ruff check` and `ruff format --check` clean.

## DS-02 (2026-12-12)

Status: DONE (branch `feat/DS-02-salary-from-data`; not merged or deployed). `backend/app/services/salary_service.py` now estimates from stored salary rows: `load_market_sample` loads one currency's rows per request (`MarketSalarySample`), `estimate_salary_range` resolves the role family and seniority, uses p25/p75 of the posted salary midpoints, shrinks a group with fewer than 8 rows toward the global median (prior weight 8), and returns `min`, `max`, `median`, `sample_size`, `method`, `low_confidence`, `confidence`. Confidence comes from the sample size (`0.35 + 0.6 * min(n, 30)/30`, cap 0.95). The hand-set bands stay only as a fallback when the corpus has no salary rows (`method="heuristic"`, confidence 0.25). Search loads the sample once per request and adds `salary_sample_size` to each card. Skills gap, career pathways (per-level ladder) and intelligence products now pass `db`.

Tests run: `backend/tests/test_salary_from_data.py` (6 new tests: data band, numbers move with rows, small sample low confidence and shrunk, heuristic fallback, `build_salary_fields`, search card) and `backend/tests/test_salary_service.py` updated to the new fallback contract; also `test_career_pathways_endpoint`, `test_skills_gap_scan_endpoint`, `test_intelligence_products`, `test_search_data_quality`, `test_search_response_shape`: 45 passed; `ruff check` and `ruff format --check` clean.

## DS-01 (2026-12-12)

Status: DONE (branch `feat/DS-01-e5-prefixes`; not merged or deployed). Added `QUERY_PREFIX`/`PASSAGE_PREFIX` and `query_text`, `passage_text`, `embed_query`, `embed_passage`, `embed_passages` to `backend/app/ml/embeddings.py`. Every embedding call now uses them: search query, job embeddings in `ai_service` and `processing_tasks`, career transitions in `recommend.py`, and dedupe in `deduplication_service.py`. `run_incremental_embeddings(force=True)` deletes the stored vectors for the model and rebuilds them; it now embeds title plus description as one passage. New `cli embed --force`. Old stored vectors have no prefix, so they must be rebuilt. Order: run the backfill, then merge and restart the backend.

Tests run: `backend/tests/test_embedding_prefixes.py` 7 passed, plus the search, dedupe, and LLM tests: 31 passed in total; `ruff check` and `ruff format --check` clean. Checked in a new dev venv at `/tmp/ns-dev` (the runtime venv has no pytest). The first `force=True` version looped forever because every job stayed pending; it now pages by id, and the new force test covers it.

Backfill (operator-approved, service env): `systemd-run --quiet --wait --pipe --collect -p User=nexts6451 -p WorkingDirectory=/home/nextstep.co.ke/public_html/backend -p EnvironmentFile=/home/nextstep.co.ke/.env /home/nextstep.co.ke/.venv/bin/python -m cli embed --force`

## T-ML-PLAN — Statistics and model quality plan (2026-12-12)

Status: DONE (docs only; not committed). Reviewed the notebook model, the ranker, salary estimates, LMI numbers, matching, embeddings, and the dbt models. Recorded 12 ranked items (DS-01 to DS-12) with acceptance checks and seven continual-improvement rules in `AGENTS.md`. Main findings: the e5 document prefix is missing, the seniority label is circular with the title feature, the ranker trains its similarity feature at zero, salary confidence is hand-set, and LMI growth uses tiny counts. Next open item: DS-01.

Tests run: docs-only change; no code or test files changed; no checks run.

## AUD-26 (2026-12-10)

Status: DONE (committed on `feat/AUD-26-entity-extraction`, rebased onto `d53ec2a`; not pushed, merged, or deployed). AUD-22's company-first/known-org/spaCy extraction is now composed with AUD-26's description patterns in one `extract_job_entities` path, with span offsets for evaluation. Scraper extraction now stores raw text and only a real application destination: `parse_job_content` no longer guesses employers from the first five lines, `batch_insert` leaves `org_id` NULL and no longer copies the listing URL into `application_url`, and detail pages are scanned for "Apply" links. Post-ingestion processing uses the new deterministic `app/normalization/entities.py`: employer from title `<role> at <company>`, labelled lines, or short legal-suffix lines; location from labelled lines, phrases ("based in Nairobi", "operates in Kisii County"), or a standalone place line. Every result carries value/confidence/evidence and is stored in `JobEntities.entities`. Unverified placeholder employers and empty location rows are replaceable; verified/real links are preserved.

Dry run on the 505 live active rows (read-only export): employer 374 (74%), location 114 (23%, up from 65 with title/label rules only). No suspicious employer candidates in the sample; prose mentions such as "clients from Mombasa to Kisumu" are still ignored.

Benchmark tooling added: `backend/app/evaluation/` (stratified sampler with text hashes, span-aware precision/recall, persistent review records) and `ner-benchmark` / `ner-annotate` / `ner-eval` CLI commands. The frozen `ner-benchmark-v1` sample has 150 active posts (runinga 18, myjobmag 63, jobwebkenya 45, brightermonday 24; 111 at-pattern, 15 roundup, 24 plain) and pipeline pre-labels for 126 employers and 37 locations. Those are pre-labels (`status=predicted`), not gold; human review is still pending. The benchmark run exposed and fixed three suffix-line false positives (joined prose, bullet fragments, comma-list prose); suffix words must now sit near the end of a short line.

Tests run: ruff 0.14.14 check + format clean; pytest 531 passed, 1 skipped (full backend suite), including new benchmark/metrics/annotation tests and the AUD-22/AUD-26 reconciliation tests. Live benchmark generation was read-only against `nextstep_lmi`; no production rows were written.

## AUD-31 (2026-12-10)

Status: DONE in code (branch `feat/AUD-27-text-segmentation`; not pushed, merged, or deployed). The `hr` bucket matched the bare word `recruitment`, which appears in job-board boilerplate ("100% recruitment control", "never pay for any recruitment process"); 425 of the 430 posts linked to `hr` contained it. The needle is removed, leaving `human resources` / `human resource` / standalone `hr` / `talent acquisition`. The other broad domain buckets (`communication`, `sales`, `finance`) were left alone: their needles name the skill itself, and the audit found no boilerplate driver for them.

Benchmark: posts with an `hr` link 129 → 43 of 150, matching the share whose titles or text are actually about HR.

Tests run: ruff clean; pytest test_regression.py + test_skill_filtering.py 17 passed

## AUD-30 (2026-12-10)

Status: DONE in code (branch `feat/AUD-27-text-segmentation`; not pushed, merged, or deployed). Title employers kept listing metadata (`Metrotrans Investment Limited Kenya 2026`); the at-pattern now drops a trailing posting year and a `Kenya` marker that follows a legal suffix, while leaving names such as `Safaricom Kenya` alone. Count-led roundups (`10 Government Agencies with Open Job ... Opportunities in Kenya – December 2026`) no longer take one employer from a description line; the post keeps no employer instead of naming the publisher. Single-employer roundups still resolve from a known organization or NER.

Benchmark: employers 126 → 125 (job 543 correctly empty; every other roundup keeps its employer).

Tests run: ruff clean; pytest test_job_entities.py + test_org_location_extraction.py + test_company_ner.py 100 passed

## AUD-28 (2026-12-10)

Status: DONE in code (branch `feat/AUD-27-text-segmentation`; not pushed, merged, or deployed). `normalize_location("Kiambu")` returned Thika because the legacy alias table listed `kiambu` under `thika`. Counties and towns from the gazetteer are now canonicalised before the alias table, so Kiambu stays Kiambu and Murang'a keeps its apostrophe. A new `TOWN_COUNTY` map records the county for the 25 posted towns, so a town keeps its county in `region` (`Thika` → `Thika/Kiambu`) instead of repeating itself.

Tests run: ruff clean; pytest test_org_location_extraction.py + test_assignment_quality_improvements.py + test_job_entities.py 75 passed

## AUD-27 (2026-12-10)

Status: DONE in code (branch `feat/AUD-27-text-segmentation`; not pushed, merged, or deployed). Ingestion cleaned descriptions with `" ".join(text.split())`, which flattened every source into one line and hid all labelled fields from the entity, skill, and task extractors. New `app/normalization/text_segmentation.py` restores boundaries at a fixed field-label vocabulary (`Location`, `Job Type`, `Experience`, `State`, `Working Hours`, `Job descriptions & requirements`, ...) and `clean_description` keeps lines while collapsing intra-line whitespace. Segmentation runs on stored descriptions and inside `extract_location_raw`, so it also repairs rows already in the database. Three supporting fixes fell out of the benchmark: the title's role-part place now outranks a source's generic `State:` metadata (job 649 says Moyale in the title and Nairobi in metadata), short lines that name an employer (`Company: Machakos County Public Service Board`) are no longer read as duty stations, and a `Key: value` metadata line can no longer become an employer in the suffix-line pass.

Benchmark (`ner-benchmark-v1`, 150 posts, same extractor with segmentation on/off): locations 37 → 122, labelled-line hits 21 → 55, employers 126 → 126. The 53 extra locations use `State: <place>` metadata or `based in <place>` phrases and were spot-checked; two former false positives ("Kiambu-Kamiti Road" in prose) are gone.

Tests run: ruff 0.14.14 check + format clean; pytest tests/test_text_segmentation.py + test_job_entities.py + test_org_location_extraction.py + test_entity_evaluation.py 71 passed

## T-AUDIT-QUEUE2 — Entity pipeline fixes (2026-12-10)

Status: OPEN. Recorded AUD-27 to AUD-33 in `AGENTS.md` from the read-only pipeline audit of 2026-12-10. Evidence: 520 of 611 stored descriptions have fewer than five newlines and the median is zero because ingestion runs `" ".join(text.split())`; only 9 of 72 benchmark posts with a location label resolve, but 54 resolve once camel-case/field boundaries are restored; `normalize_location("Kiambu")` maps to Thika; 7 of 37 benchmark location labels have `source: text` without a supporting span; a title employer keeps a trailing year (`Metrotrans Investment Limited Kenya 2026`); the `hr` skill is linked to 430 of 504 jobs; documents are embedded without the e5 `passage: ` prefix or the title; and no ranking artifacts exist, so ranking is always lexicographic.

Order: AUD-27 (segmentation, largest measured gain) → AUD-28/29/30 (cheap correctness) → AUD-31 (skill precision) → AUD-32/33 (retrieval and ranking, need re-embed or training approval).

## T-AUDIT-PLAN — December 2026 audit remediation

Recorded 15 open issues and their acceptance checks in `AGENTS.md`. Each verified solution gets a separate commit and push. Planning checks cover sequential issue IDs, handoff consistency, and the staged documentation diff.

## AUD-01 independent check and AUD-26..31 review (2026-12-12)

Status: AUD-01 independent-client check passed (6 public URLs 200, 11 repository paths 404); AUD-01 stays open for the owner's `analysis_outputs` decision. Reviewed the unpushed Codebuff branch `feat/AUD-27-text-segmentation`: no merge conflicts, ruff clean, 103 entity tests pass, but two blockers (case-insensitive glued-label splitting corrupts ordinary words in `description_clean`; whole-page apply-link fallback can store another job's link). Details in the `AGENTS.md` operational log. No code changed.

## AUD-08 (2026-12-12)

Status: DONE (branch `feat/AUD-08-order-model`). `PaymentOrder` model plus idempotent migration `f6a7b8c9d0e1`; checkout persists a pending order; `subscription_service.fulfil_order` grants only a settled notification matching the order's user, plan, amount, and currency, with atomic and idempotent fulfilment; webhooks are thin adapters; manual admin grants lock the user row. Tests: `backend/tests/test_payment_webhooks.py` (unpaid, seven mismatch cases, rejected-stays-rejected, forged pre-AUD-08 payload, wrong provider, duplicate notification, reused provider reference, 6-thread concurrent delivery); 19 of them fail on the old code. Checks: ruff clean; full pytest 529 passed; migration and create_all schemas identical in SQLite.

## AUD-14 (2026-12-12)

Status: DONE (branch `feat/AUD-14-homepage-trending`, stacked on AUD-13). Removed the homepage `loadTrendingChips` loader: it requested the nonexistent `/api/trending` on every load and targeted a missing `#trendingChips` element. Trending skills and hiring companies stay in the market-pulse panel. Tests: `backend/tests/test_homepage_api_routes.py` (every `${apiBase}` path in the homepage scripts must be a registered OpenAPI route; fails on the old script with `['/trending']`). Checks: ruff clean; full pytest 512 passed.

## AUD-13 (2026-12-10)

Status: DONE (branch `feat/AUD-13-health-reporting`). Public `GET /api/health` (status, database, timestamp; 503 degraded; no-store). `/health/detailed` stops echoing driver error text. Docs aligned. Tests: `backend/tests/test_public_health.py`. Checks: ruff clean; full pytest passed.

## AI-02 (2026-12-10)

Status: DONE (branch `feat/AI-02-groq-fallback`, stacked on AUD-10). Groq provider plus ordered fallback across Gemini, Groq, and OpenAI in `backend/app/services/llm_client.py`. Tests in `backend/tests/test_llm_client.py`: ordering, overrides, region-blocked Gemini falling back to Groq, empty-answer fallback, all-fail raises. Checks: ruff clean; full pytest passed.

## AUD-10 (2026-12-10)

Status: DONE (branch `feat/AUD-10-browser-sign-out`). Sign-out on all three pages calls the backend logout and reports failures; logout clears cookies without needing a valid access token. Tests: `backend/tests/test_browser_sign_out.py` (Node harness for signOut success/offline/500, button wiring on each page, logout-then-reload 401, logout after access-token expiry). Checks: ruff clean; pytest 501 passed; `node --check` on all four scripts.

## AUD-23 (2026-12-10)

Status: DONE (branch `feat/AUD-23-admin-session-refresh`). The admin page now renews its 30-minute access token through `frontend/js/session.js` instead of dropping to the "Session expired" gate. Frontend only; no backend restart needed. Checks: ruff check and format clean; pytest 493 passed; `node --check` on session.js and admin.js.

## AUD-12 (2026-12-10)

Status: DONE (pushed on `feat/AUD-12-google-sign-in`; not yet merged or deployed; activation needs the owner's Google credentials in `.env`). Registered callback `https://nextstep.co.ke/auth-callback.html`, served from the new `frontend/` docroot. `auth-callback.html` forwards Google's `state` and handles `error`; the frontend no longer sends `redirect_uri`, and the backend pins it to `GOOGLE_OAUTH_REDIRECT_URI` (400 on mismatch, 503 when unconfigured). `redirectAfterAuth` follows `?next=` only to same-origin pages. Tests: new `backend/tests/test_google_oauth.py` (valid round trip, missing/empty/forged state, missing state cookie, foreign redirect_uri, unconfigured). Checks: ruff check and format clean; pytest 486 passed; `node --check` on main.js and the callback script.

## T-AUDIT-QUEUE — Audit queue extension (2026-12-10)

Status: DONE. Added AUD-16 to AUD-21 (tracked backup, embedding stub shadowing, scraped company and location, repository junk, documentation drift, runtime dependency drift) and an operational log to `AGENTS.md`. Logged the live AUD-01 `.htaccess` stopgap with its local HTTPS 403/200 checks, and the backup move outside the web root.

## AUD-16 (2026-12-10)

Status: DONE (pushed on `feat/AUD-16-untrack-backup`; not yet merged or deployed). Untracked backend/backups/ database backup and ignored backup/dump files. The file remains in git history; the owner confirms repo visibility and rotates credentials if needed.

Tests run: git ls-files shows no backup/db files; git check-ignore matches backups/

## AUD-17 (2026-12-10)

Status: DONE (pushed on `feat/AUD-17-embedding-stub`; not yet merged or deployed). Removed backend/sentence_transformers.py. It is a zero-vector stub that shadowed the real library because the services run from backend/. ai_service now takes its existing ImportError fallback. No test imports the stub. Semantic mode still needs the AUD-21 runtime install.

Tests run: ruff check + format clean; pytest backend/tests 380 passed

## AUD-18 (2026-12-10)

Status: DONE (pushed on `feat/AUD-18-company-location`; not yet merged or deployed). Scraped posts now get organization from '<role> at <company>' titles and location from labelled lines or Kenyan places in the role part of the title. Existing links are never overwritten, and orgs are reused case-insensitively. Coverage on the 442 live titles went from 14 to 311 companies. Backfill for existing rows: 'python -m cli backfill-org-location' (dry run) then '--apply'. Run it only with operator approval.

Tests run: ruff check + format clean; pytest backend/tests 404 passed (24 new in test_org_location_extraction.py)

## AUD-19 (2026-12-10)

Status: DONE (pushed on `feat/AUD-19-repo-junk`; not yet merged or deployed). Removed stray backend/=0.5.0, the empty spiders/spider.py, and the tracked backend/venv3.11/bin/ruff shim (it pointed at the production .venv, which has no ruff). Pointed AGENTS.md and runbook tool paths at a separate dev venv and added pytest to requirements-dev.txt. ad-hoc backend/test_*.py scripts and alembic_old/ left for owner review.

Tests run: ruff check + format clean; pytest backend/tests 404 passed

## AUD-20 (2026-12-10)

Status: DONE (pushed on `feat/AUD-20-docs-drift`; not yet merged or deployed). deployment.md now matches the live state checked read-only on 2026-12-10: app user nexts6451, backend unit plus the 6-hourly pipeline timer, no Celery units, the live docroot with the stopgap, and the public /r/ and /health returning 404. product.md is marked as the legacy CareerSearch design, and operations.md notes that the Celery units are not in use.

Tests run: docs-only change; facts verified via systemctl show and local HTTPS status checks

## AUD-03 (2026-12-10)

Status: DONE (pushed on `feat/AUD-03-admin-identity`; not yet merged or deployed). Admin now requires an active, verified account whose email is in ADMIN_EMAILS. Google sign-in rejects unverified Google emails, and linking an unverified password account through Google revokes its old password (pre-registration takeover). DEPLOY PRECONDITION: admin accounts must be is_verified (sign in once with Google) or they lose admin access.

Tests run: ruff clean; pytest backend/tests 412 passed (8 new in test_admin_identity.py: anonymous 401, ordinary 403, unverified admin-email 403, verified admin 200, Google unverified 401, password revoked on link)

## AUD-04 (2026-12-10)

Status: DONE (pushed on `feat/AUD-04-session-purpose`; not yet merged or deployed). get_current_user now accepts only type=access JWTs. Refresh and password-reset tokens can no longer authorize API requests; refresh and reset remain confined to their own endpoints.

Tests run: ruff clean; pytest backend/tests 415 passed (3 new in test_session_purpose.py covering access/refresh/reset/expired); the new test fails with the fix reverted

## AUD-05 (2026-12-10)

Status: DONE (pushed on `feat/AUD-05-maintenance-auth`; not yet merged or deployed). Admin guard added to /api/scrapers/status, run/{site}, run-all, migrate, and recent-jobs. Before this they needed no login and were publicly reachable through the /api proxy (public GET /api/scrapers/status returned 200 on 2026-12-10). The whole /api/workflow router is now admin-only (it previously accepted any signed-in user). No frontend page calls these routes.

Tests run: ruff clean; pytest backend/tests 430 passed (15 new in test_maintenance_authorization.py: anonymous 401 / ordinary 403 with no job queued, and admin queues once); 13 of the new tests fail with the fix reverted

## AUD-06 (2026-12-10)

Status: DONE (pushed on `feat/AUD-06-employer-access`; not yet merged or deployed). Employer scoring, shortlisting, and rating now require that the job belongs to the employer's organization (404 otherwise, so other organizations' postings cannot be probed). Shortlists and ratings also require every candidate to have applied to that job (403). Denied requests return no candidate data and write no records. Existing shortlist and rating tests now use real applicants.

Tests run: ruff clean; pytest backend/tests 434 passed (4 new in test_employer_access.py: two employers, an applicant, and a nonapplicant); 3 of the new tests fail with the fix reverted

## AUD-08 containment (2026-12-10)

Status: IN_PROGRESS (containment pushed on `feat/AUD-08-paid-access-containment`; not yet merged or deployed). AUD-08 containment: POST /api/users/subscription/activate let any signed-in user grant themselves any paid plan without paying. It is now administrator-only (a manual grant to user_id). Customer paid access now comes only from the signed provider webhooks. AUD-08 STAYS OPEN: a persisted order model, settlement matching (plan/amount/currency), idempotent fulfilment, and concurrency tests are still needed. Related AUD-09 finding: the Stripe webhook check uses a plain HMAC, not Stripe's 't=...,v1=...' signature scheme, so real Stripe events will be rejected.

Tests run: ruff clean; pytest backend/tests 435 passed (an ordinary user gets 403 with the tier unchanged; an admin grants a target user)

## AUD-11 (2026-12-10)

Status: DONE (pushed on `feat/AUD-11-beta-signup`; not yet merged or deployed). The hybrid DB session (now module-level _HybridSession) makes refresh/get/flush awaitable. Beta signup awaited session.refresh() after a successful commit, so participants were saved but got a 500, and /beta/track's session.get() failed the same way. Signup and beta.html confirmation copy no longer promise an email/WhatsApp that is never sent.

Tests run: ruff clean; pytest backend/tests 437 passed (2 new in test_beta_signup.py: first signup + retry gives one row and a clear response each time; hybrid await of refresh/get/flush)

## AUD-02 (2026-12-10)

Status: DONE (pushed on `feat/AUD-02-beta-privacy`; not yet merged or deployed). Beta roster (/beta/users, which exposed names, emails, and phones), activity, stats, and metrics are now admin-only. Public GET /api/beta/users returned 200 on 2026-12-10, and an .htaccess stopgap cannot cover /api, so this fix needs deploying. New /beta/me returns only the verified caller's progress, matched by email, and the seeker dashboard uses it instead of downloading the roster. /beta/track records activity only for the caller's own signup (admins may name a beta_id), validates event_type, and commits the activity and counters together.

Tests run: ruff clean; pytest backend/tests 444 passed (7 new in test_beta_privacy.py: two participants, a nonparticipant, an unverified email squatter, and an admin)

## AUD-07 (2026-12-10)

Status: DONE (pushed on `feat/AUD-07-beta-admin-ui`; not yet merged or deployed). beta-admin.html now renders participant fields (name, email, university, year, field, status) with textContent and binds row actions with addEventListener instead of innerHTML and inline onclick strings. Before, a public beta signup could inject script into the admin's browser. Status is restricted to known values before use as a CSS class. The university breakdown is built the same way.

Tests run: ruff clean; pytest backend/tests 445 passed, incl. new test_beta_admin_ui.py, which runs the page's render functions in Node with markup and quote characters in every field and asserts text-only rendering and raw values passed to handlers

## AUD-22 (2026-12-10)

Status: DONE (pushed on `feat/AUD-22-company-ner`). Company-first roundup titles are now resolved by matching titles that start with a known organization, then spaCy en_core_web_sm NER, used only on roundup titles (a year plus a hiring word). Candidates must start the title and contain no digits or hiring words; trailing seniority words are trimmed; bare acronyms such as 'IFRC Jobs 2026' and '... of Kenya' endings are handled. Read-only trial on the 226 unknown production jobs: 5 known-company matches and 33 NER matches, all correct by review, with no role titles taken as companies. spaCy 3.7.5 and en_core_web_sm 3.7.1 were installed into the production venv with owner approval (additions only; typer and typer-slim pinned at 0.12.3; pinned in requirements.txt).

Tests run: ruff clean; pytest backend/tests 470 passed (new test_company_ner.py)

## AI-01 (2026-12-10)

Status: DONE in code (pushed on `feat/AI-01-gemini-llm`); activation needs the key. New app/services/llm_client.py: one openai-v1 AsyncOpenAI client for Google AI Studio Gemini (OpenAI-compatible endpoint, default model alias gemini-flash-latest) or OpenAI. Gemini is used when GEMINI_API_KEY is set; LLM_PROVIDER, LLM_MODEL, and LLM_TIMEOUT_SECONDS override. Career advice and interview questions previously called openai.ChatCompletion.acreate, which was removed in the installed openai 1.35.3, so they could not work even with a key; they now use the client. The CV, cover-letter, and statement generators in career_tools_service are still mocks and are not routed. ACTIVATION: the owner adds GEMINI_API_KEY to /home/nextstep.co.ke/.env, then nextstep-backend is restarted. On the free tier, Google may use prompts to improve its products; the prompts contain profile role, skills, education, and goals, but no name, email, or phone.

Tests run: ruff clean; pytest backend/tests 476 passed (6 new in test_llm_client.py, using a fake client and no network)

## AUD-03b (2026-12-10)

Status: DONE (pushed on `feat/AUD-03b-verify-admin`). Added the `python -m cli verify-admin <email>` command (auth_service.verify_provisioned_admin). It marks an existing, active account verified only if its email is in ADMIN_EMAILS; it never creates accounts or sets passwords. Removed scripts/create_admin_user.py, which created a pre-verified owner account with the hard-coded password 'Password123!'. A read-only check showed production has 0 users, so that script was never run there.

Tests run: ruff clean; pytest backend/tests 479 passed (3 new in test_verify_admin.py)

## Legend
- TODO, IN_PROGRESS, BLOCKED, DONE

## T-OPS-INTEL-010 Operations Intelligence Dashboard (2026-05-27) — DONE

### What changed
- Added protected `GET /api/admin/analytics/operations` for visual-ready labor-market rollups by free-text job query, role family, period, and time window.
- The endpoint summarizes matched active jobs into `daily`, `monthly`, `quarterly`, or `annual` buckets with posting volume, skill mentions, top skills, top companies, titles, sectors, locations, source mix, salary medians, date range, and confidence note.
- Added an Admin → Analytics operations intelligence panel with query, period, and window controls plus visual posting-volume, top-skills, and top-companies charts.
- Added responsive CSS for the new operations dashboard controls and charts.
- Added regression tests covering empty data, query-filtered rollups, and role-family quarterly buckets.

### Verification
- `backend/venv3.11/bin/ruff format --check .` -> `253 files already formatted`
- `backend/venv3.11/bin/ruff check .` -> `All checks passed!`
- `node --check frontend/js/admin.js` -> pass
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py` -> `61 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q` -> `391 passed, 1 skipped`

### Notes
- Repaired the active Ruff environment by installing `ruff==0.14.14` into `/home/nextstep.co.ke/.venv` because the repo wrapper `backend/venv3.11/bin/ruff` pointed there and initially failed with `No module named ruff`.

## T-PUBLIC-INTEL-010 Public Market Pulse Widget (2026-05-27) — DONE

### What changed
- Added public `GET /api/analytics/market-pulse` as a limited, non-admin version of the operations-intelligence rollup.
- The public endpoint accepts an optional job title/query and returns a capped market pulse: matched job count, confidence note, recent posting-volume buckets, top skills, top companies, and top sectors.
- Added a compact homepage `Market pulse` panel in the search results area.
- The widget loads a default hiring signal on page load and refreshes with the current search query.
- Added responsive CSS for the public pulse summary, mini posting-volume chart, and top skills/companies bars.
- Added public endpoint tests for empty data, query-filtered data, and the capped public window.

### Verification
- `backend/venv3.11/bin/ruff format --check .` -> `253 files already formatted`
- `backend/venv3.11/bin/ruff check .` -> `All checks passed!`
- `node --check frontend/js/main.js` -> pass
- `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py` -> `64 passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q` -> `394 passed, 1 skipped`

## Phase-1: UI Rebrand & Views Implementation (2026-02-15)
- [x] (T-UI-010) Logo asset: copied `docs/archive/assets/nextstep-logo-white.png` → `frontend/assets/nextstep-logo.png`
- [x] (T-UI-020) Replace brand-mark spans with `<img class="brand-logo">` across all 10 HTML pages
  - index.html, dashboard.html, admin.html, career-pathways.html, skills-gap-scan.html
  - beta.html, beta-admin.html, 403.html, 404.html, 500.html
- [x] (T-UI-030) CSS: remove dead `.brand-mark` rule, keep `.brand-logo` in main.css
- [x] (T-UI-031) CSS: update inline `.brand-mark` → `.brand-logo` in error pages (403, 404, 500)
- [x] (T-UI-040) CSS: adapt tokens to logo palette (`--teal: #00b64a`, `--sky: #3c4dff`), update all hardcoded accent colors
- [x] (T-UI-050) Backend: extend `/api/search` with `role_family`, `county`, `sector`, `high_confidence_only` params
- [x] (T-UI-051) Backend: add 4 new facets (role_families, seniority_buckets, counties_hiring, sectors_hiring) + enriched result fields (top_skills, quality_tag, contract_type, posted_at)
- [x] (T-UI-052) Backend test: `test_search_forwards_new_filter_params_to_service` passes (4 passed, 209 total)
- [x] (T-UI-060) Homepage: replace title/company filter chips with role_family/seniority/county/sector/quality facet chips
- [x] (T-UI-061) Homepage: update quick-search chips to market-first set (Remote, Internships, Entry-level, Govt, NGO, Tech, Sales)
- [x] (T-UI-070) `main.js`: wire new filter element refs, state vars, renderAggregates for 5 facet types, renderResults with skill chips/quality tags/contract/posted metadata, fetchResults sends new params
- [x] (T-UI-080) Admin: add section nav (`<nav class="admin-section-nav">`) with 9 anchor links
- [x] (T-UI-081) Admin: add scroll-spy active-state logic in admin.js
- [x] (T-UI-082) CSS: admin section-nav active/hover states, result-card-header, result-skills, skill-chip, filter-block.empty styles
- [T-UI-090](PLAN.md#p2-later-work) delete obsolete `frontend/assets/nextstep-logo.svg`
- [T-UI-100](PLAN.md#scope-and-history) institutional portal view (new page)
- [T-UI-110](PLAN.md#seeker-features) student/professional dashboard enhancements
- [x] (T-UI-120) Admin moderation queue, audit log, dedup review endpoints + frontend wiring

## Phase-1b: Admin & Dashboard Backend Endpoints (2026-02-17)
- [x] (T-ADM-010) Model changes: added `status`/`reviewed_at`/`reviewed_by` to `JobDedupeMap`, `moderation_status`/`moderated_at`/`moderated_by` to `CompanyReview`
- [x] (T-ADM-020) Admin dedup routes (`backend/app/api/admin_dedup_routes.py`): GET /candidates, POST /merge, POST /dismiss, GET /stats
- [x] (T-ADM-030) Admin moderation routes (`backend/app/api/admin_moderation_routes.py`): GET /queue, POST /{id}/approve, POST /{id}/reject, GET /stats
- [x] (T-ADM-040) Admin audit routes (`backend/app/api/admin_audit_routes.py`): GET /audit-log, GET /system-events
- [x] (T-ADM-050) User activity endpoints (`backend/app/api/user_routes.py`): GET /activity, GET /momentum
- [x] (T-ADM-060) Registered 3 new admin routers in `backend/app/main.py`
- [x] (T-ADM-070) Alembic migration `7e3a2b1c8d5f` for new model columns
- [x] (T-ADM-080) Frontend admin.js: `loadAdminSections()` wires dedup/moderation/audit/events to real APIs, dedup merge/dismiss actions
- [x] (T-ADM-090) Frontend dashboard-ui.js: `loadActivityFeed()` + `renderMomentumChart()` call real APIs
- [x] (T-ADM-100) Tests: `test_admin_sections.py` (19 tests) + `test_user_activity.py` (4 tests) — 232 total passing

## 0. Repo Scan & Reconcile (MANDATORY)
- [x] (T-000-SCAN) Repo Scan & Reconcile (must run before any new feature work)
  - [x] (T-000a) Generate repo snapshot (tree, deps, tests, DB schema summary)
  - [x] (T-000b) Detect implemented vs missing
  - [x] (T-000c) Update changemap tasks to match reality
  - [x] (T-000d) Update agents.md with repo-specific conventions found
  - [T-000e](PLAN.md#scope-and-history) Commit + push scan baseline

## 1. Ingestion & Normalization (Partially Implemented)
- [x] (T-100) Database Implementation (Alembic/Postgres)
  - [x] (T-101) Set up Alembic for migrations
  - [x] (T-102) Create initial production schema (B3 in plan)
  - [x] (T-102) Company normalize (`backend/app/normalization/companies.py`)
  - [x] (T-103) Location normalize (`backend/app/normalization/locations.py`)
  - [x] (T-104) Salary parser (`backend/app/normalization/parsers.py`)
  - [x] (T-105) Date standardization (`backend/app/normalization/parsers.py`)
  - [x] (T-106) Dedup strategy (MinHash/LSH, `backend/app/normalization/dedupe.py`)
  - [x] (T-107) Pipeline logging/metrics
  - [x] (T-108) Tests for parsers + dedupe (`backend/test_processors.py`, etc.)

## 1.1 Assignment-Driven Data Quality Backlog (2026-04-08)
- [T-1A0](PLAN.md#scope-and-history) Assignment-driven app hardening from PostgreSQL data-mining review
  - [x] (T-1A1) Extend normalization rules for obvious company/title/location artifacts affecting search and analytics
  - [x] (T-1A2) Extend deduplication to support `title + company + first_seen_date` composite matching in addition to URL/content checks
  - [x] (T-1A3) Add reproducible analysis materialized view script for cleaned job-post exploration
  - [x] (T-1A4) Add curated skill-confidence filtering for user-facing skill chips and matching
  - [x] (T-1A5) Add source-quality scoring to rank cleaner sources higher in search and alerts
  - [x] (T-1A6) Add explicit job data-quality flags (`listing_page`, `company_noise`, `location_confidence`, `dedupe_cluster`)
  - [x] (T-1A7) Improve sector coverage and backfill representativeness reporting for analytics
  - [x] (T-1A8) Add safe backfill helper for existing organization/location normalization and `job_post` reference repointing
  - [x] (T-1A9) Add materialized-view refresh helper and validate refresh against Postgres
  - [x] (T-1A10) Add one-step CLI cleanup cycle for normalized-entity backfill plus analysis-view create/refresh
  - [x] (T-1A11) Add CSA 821 assignment notebook plus reproducible CSV/SQL snapshot for Kenya seniority classification
  - [x] (T-1A12) Add action-by-action production rollout TODO for seniority model improvements, testing, and push discipline
  - Log 2026-04-08: search result shaping now filters low-confidence extracted skills, exposes explicit `data_quality_flags` + `data_quality_issues`, adds `source_quality_score/source_quality_tier`, and heuristic ranking now prefers cleaner sources/results when model scores tie.
  - Log 2026-04-08: `/api/admin/lmi-quality` now includes `representativeness` reporting with source mix, sector mix, geography mix, coverage percentages, and `coverage_gaps` warnings when sector/geography attribution is sparse or one source dominates the sample.
  - Log 2026-04-08: admin UI now renders the `representativeness` block inside the existing LMI quality panel, including top source/sector/geography mix plus warning badges for coverage gaps.
  - Log 2026-04-08: representativeness reporting now includes a `trend_6m` monthly series and the admin UI renders it as compact trend cards showing sample size, sector coverage, geography coverage, and top-source concentration over time.
  - Log 2026-04-08: repaired `backend/venv3.11/bin/ruff` on this Linux host by replacing the checked-in macOS binary with a wrapper to `/home/nextstep.co.ke/.venv/bin/python -m ruff` and installing `ruff 0.15.9` into `/home/nextstep.co.ke/.venv`.
  - Log 2026-04-18: added `notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb`, `notebooks/data/csa821_kenya_seniority_dataset.csv`, and `notebooks/sql/csa821_kenya_seniority_dataset_export.sql` for a reproducible Kenya seniority-classification assignment snapshot and export workflow.
  - Log 2026-04-18: added `TODO_NEXTSTEP_SENIORITY_ROLLOUT.md` as the execution ledger for future seniority-model productionization work, including action sequencing, logging rules, test gates, push discipline, secret-handling constraints, and required decision logging when follow-up changes are discovered.
  - Log 2026-04-18: completed `T-1A12 Action 0` by freezing the current baseline in `docs/seniority_baseline.md` with the reproducible snapshot files, row count (`38,335`), class distribution (`Mid-Level 15,106`, `Senior 13,063`, `Entry 5,779`, `Executive 4,387`), top-source/title summary, and current sampled baseline metrics.
  - Log 2026-04-18: decided not to commit the full `notebooks/data/csa821_kenya_seniority_dataset.csv` snapshot because it is a large output (`~179 MB`) and would violate repo hygiene; the committed baseline keeps the notebook, SQL export, and baseline documentation, while the CSV remains a local regeneration artifact.
  - Log 2026-04-18: completed `T-1A12 Action 1` by adding `docs/seniority_rollout_policy.md` and choosing `internal_only` for model-predicted seniority; the policy allows bounded internal use in ranking/recommendation/alert ordering, defers soft user labels until reviewed-label and calibration gates exist, and explicitly prohibits hard filtering in the current rollout.
  - Log 2026-04-18: recorded the scope boundary that this policy governs future model-predicted seniority only; the existing ingestion-time `JobPost.seniority` field remains a separate signal and current search/filter behavior for that field is not changed by Action 1.
  - Log 2026-04-18: completed `T-1A12 Action 2` by adding `data/samples/seniority_review_sample.csv` as a repo-safe silver audit set with `20` reviewed rows, balanced `5` per current class, and deliberate lexical-trap cases like `sales executive` and `executive sous chef` to expose known label-noise patterns.
  - Log 2026-04-18: added `docs/seniority_labeling_guide.md` to define the review taxonomy, lexical traps, confidence rules, and repo-safe sample boundaries; reviewed data is now repo-safe at the anonymized title level, while raw-post back-links remain operational-only and out of git.
  - Tests 2026-04-08: `python3 -m py_compile ...search.py ...ranking.py ...create_job_post_analysis_view.py ...test_search_data_quality.py`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_data_quality.py backend/tests/test_cli_data_quality_cycle.py backend/tests/test_normalized_backfill.py backend/tests/test_assignment_quality_improvements.py backend/tests/test_deduplication_url_normalization.py` -> `16 passed`.
  - Tests 2026-04-08: `python3 -m py_compile backend/app/services/analytics.py backend/app/api/admin_routes.py backend/tests/test_dashboard_endpoints.py`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` -> `10 passed, 47 deselected`.
  - Tests 2026-04-08: `node --check frontend/js/admin.js` -> pass.
  - Tests 2026-04-08: `python3 -m py_compile backend/app/services/analytics.py backend/tests/test_dashboard_endpoints.py`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` -> `11 passed, 47 deselected`; `node --check frontend/js/admin.js` -> pass.
  - Tests 2026-04-08: `backend/venv3.11/bin/ruff --version` -> `ruff 0.15.9`; `backend/venv3.11/bin/ruff check ...` -> pass; `backend/venv3.11/bin/ruff format --check ...` -> pass; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` -> `11 passed, 47 deselected`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_data_quality.py backend/tests/test_assignment_quality_improvements.py` -> `10 passed`.
  - Tests 2026-04-18: `python3 -m json.tool notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb`; `/home/nextstep.co.ke/.venv/bin/python` smoke-run against PostgreSQL data to confirm the query and modelling pipeline execute on a sample; CSV-only smoke-run to confirm the same pipeline works without direct database access.
  - Tests 2026-04-18: manual review of `TODO_NEXTSTEP_SENIORITY_ROLLOUT.md` for action ordering, branch/commit conventions, log requirements, secret-handling rules, and per-action test gates.
  - Tests 2026-04-18: `python3 -m json.tool notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb` -> `NOTEBOOK_OK`; `/home/nextstep.co.ke/.venv/bin/python` CSV-only sampled smoke evaluation -> `logreg weighted_f1=0.5537`, `svm weighted_f1=0.6464`, `rows=38335`, `sampled_rows=3000`.
  - Tests 2026-04-18: manual policy review against the current shipped seniority touchpoints in `backend/app/api/routes.py`, `backend/app/services/search.py`, and `backend/app/services/ranking.py` to confirm the Action 1 rollout decision matches live search/ranking behavior and keeps model-predicted seniority out of hard filters.
  - Tests 2026-04-18: `backend/venv3.11/bin/ruff format backend/tests/test_seniority_review_sample.py` -> `1 file reformatted`; `backend/venv3.11/bin/ruff check backend/tests/test_seniority_review_sample.py` -> `All checks passed!`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_seniority_review_sample.py` -> `2 passed`; `python3 -c '...csv.DictReader(...)'` -> `CSV_OK 20 True`.
  - BLOCKED 2026-04-08: validating `backend/scripts/create_job_post_analysis_view.py` via `sudo -u postgres ... python3 ...create_job_post_analysis_view.py` failed with `Permission denied` because the `postgres` OS user cannot read files under `/home/nextstep.co.ke/public_html/backend/scripts/`; use direct `psql` SQL execution or relax read permissions before script-based validation.

## 2. NLP extraction (Implemented; hardening pending)
- [T-200](PLAN.md#scope-and-history) description_clean builder
  - [x] (T-201) skills taxonomy + matcher (`backend/app/normalization/skills.py`)
  - [x] (T-202) tools taxonomy (integrated in skills matcher)
  - [x] (T-203) education extractor
  - [x] (T-204) experience extractor
  - [x] (T-205) employment/seniority classifier
  - [x] (T-206) entity storage job_entities (`backend/app/db/models.py`)
  - [x] (T-207) evaluation harness on labeled sample
  - [x] (T-208) extraction confidence reporting
  - [T-209](PLAN.md#search-data-and-model-quality) extraction hardening (coverage thresholds + stricter regression gates)

## 3. Embeddings + matching (Partially Implemented)
- [T-300](PLAN.md#scope-and-history) embedding builder (batch + resume)
  - [x] (T-301) vector index abstraction (`backend/app/ml/embeddings.py`)
  - [x] (T-302) profile embedding builder (integrated in `generate_embeddings.py`)
  - [T-303](PLAN.md#scope-and-history) matching (`backend/app/services/search.py`, `backend/app/services/recommend.py`)
  - [x] (T-304) explanation generator (`backend/app/services/search.py`)
  - [x] (T-305) tests for deterministic retrieval (`backend/test_integration.py`)
  - [x] (T-306) learned ranking/classification pipeline (LTR/classifier) for production relevance tuning
    - [x] (T-306a) Core ranking module with feature extraction (`backend/app/ml/ranking.py`)
    - [x] (T-306b) Training pipeline with user analytics (`backend/app/services/ranking_trainer.py`)
    - [x] (T-306c) Integration with search service (`backend/app/services/search.py`)
    - [x] (T-306d) CLI commands (train_ranking, ranking_info) (`backend/cli.py`)
    - [x] (T-306e) Admin API endpoints (model-info, train) (`backend/app/api/admin_routes.py`)
    - [x] (T-306f) Unit tests for ranking module (`backend/tests/test_ranking.py` — 11 tests)
    - [x] (T-306g) Unit tests for training pipeline (`backend/tests/test_ranking_trainer.py` — 5 tests)
    - [x] (T-306h) Integration tests for end-to-end ranking system (`backend/tests/test_ranking_integration.py` — 5 tests)
    - Status: PRODUCTION — All tests passing (21 total), integrated with search, CLI, and admin APIs

## 3.1 Content Generation + RAG (Planned)
- [T-800](PLAN.md#p2-later-work) production content generation with grounded retrieval
  - [T-801](PLAN.md#p2-later-work) prompt-based content generation service (`backend/app/services/career_tools_service.py`)
  - [T-802](PLAN.md#p2-later-work) retrieval layer over verified labor market corpus (RAG context builder)
  - [T-803](PLAN.md#p2-later-work) grounded generation with source attribution/citations
  - [T-804](PLAN.md#p2-later-work) safety + factual guardrails (policy filters, hallucination checks)
  - [T-805](PLAN.md#p2-later-work) evaluation suite (faithfulness + relevance + style) and regression tests

## 4. Intelligence analytics (planned)
- [x] (T-400) skill trends (`backend/app/services/analytics.py`)
- [x] (T-401) role evolution (`backend/app/services/analytics.py`)
- [x] (T-402) adjacency roles (`backend/app/services/analytics.py`)
- [T-403](PLAN.md#scope-and-history) dashboards endpoints
  - [x] (T-403a) define analytics read models + API contracts (`backend/app/services/analytics.py`)
  - [x] (T-403b) add dashboard endpoints (`backend/app/api/admin_routes.py`, `backend/app/api/analytics_routes.py`)
  - [x] (T-403c) wire admin/user dashboard UI to analytics endpoints (`frontend/js/dashboard-ui.js`, `frontend/js/admin.js`)
  - [x] (T-403d) dashboard endpoint tests (`backend/tests/test_dashboard_endpoints.py` — 42 tests)

## 4.1 Career Insight Service (Student/Career Exploration)
- [x] (T-410) Career insight pipeline
  - [x] (T-411) Collection phase: fetch jobs by normalized title (`backend/app/services/career_insight_service.py`)
  - [x] (T-412) Collation phase: extract responsibilities, skills, tools, education, experience (`backend/app/services/career_insight_service.py`)
  - [x] (T-413) Summarization phase: generate career guides (`backend/app/services/career_insight_service.py`)
  - [x] (T-414) API endpoints for career insights (`backend/app/api/career_insight_routes.py`)
  - [x] (T-415) Visualization service: word clouds, bar charts, pie charts (`backend/app/services/career_visualization.py`)
  - [x] (T-416) Tests for career insight service (`backend/tests/test_career_insight_service.py` — 14 tests)

## 4.2 LMI Monetization Foundations (Phase 1+)
- [x] (T-420) Match scoring + salary intelligence + premium diagnostics
  - [x] (T-421) Job match scoring service + endpoint (`backend/app/services/matching_service.py`, `/api/users/job-match/{job_id}`)
  - [x] (T-422) Match/salary visibility in search UI (`frontend/js/main.js`, `frontend/styles/main.css`)
  - [x] (T-423) Salary estimation service + search fallback integration (`backend/app/services/salary_service.py`, `backend/app/services/search.py`)
  - [x] (T-424) Skills Gap Scan premium flow (`backend/app/services/skills_gap_service.py`, `/api/users/skills-gap-scan`, `frontend/skills-gap-scan.html`)
  - [x] (T-425) Career Pathway products API + UI (`backend/app/services/career_pathways_service.py`, `/api/career-pathways/{role_slug}`, `frontend/career-pathways.html`)
  - [x] (T-426) Enhanced admin LMI quality metrics (`/api/admin/lmi-quality`, `frontend/admin.html`, `frontend/js/admin.js`)
  - [x] (T-427) Premium paywall + subscription checkout flow (`/api/users/subscription/plans`, `/api/users/subscription/checkout`, `/api/users/subscription/activate`) and gated career pathways access
  - [x] (T-428) Payment webhook/callback verification for subscription activation (`/api/payments/webhooks/stripe`, `/api/payments/webhooks/mpesa`)
  - [x] (T-429) Conversion tracking (free → paid) metrics for admin visibility (`/api/admin/lmi-quality` + admin panel)
  - [x] (T-430) Conversion trend timeseries (14-day upgrades/new users/conversion rates) for admin monitoring
  - [x] (T-431) Conversion drop-off alerting (7-day average threshold check + admin surface)
  - [x] (T-432) Conversion warning notification routing (email + WhatsApp + in-app with cooldown dedupe)
  - [x] (T-433) Configurable conversion alert threshold + channel toggles (env-driven)
  - [x] (T-434) Admin settings API/UI for conversion alert controls (runtime overrides)
  - [x] (T-435) Settings change audit history view (API + admin panel)
  - [x] (T-436) Settings edit guard + audit metadata (editor allowlist, IP/user-agent)

## 4.3 Guided Search Modes (MVIL)
- [x] (T-440) Role baselines & guided search modes
  - [x] (T-441) MVIL database baseline models (`backend/app/db/models.py`, `backend/tests/test_mvil_models.py`)
  - [x] (T-442) MVIL aggregation service (`backend/app/services/mvil_service.py`, `backend/tests/test_mvil_service.py`)
  - [x] (T-443) MVIL admin refresh endpoint (`backend/app/api/routes.py`, `backend/tests/test_mvil_admin.py`)
  - [x] (T-444) Guided Explore API + service (`backend/app/services/guided_search.py`, `backend/app/api/routes.py`, `backend/tests/test_guided_explore.py`)
  - [x] (T-445) Guided Match API + service (`backend/app/services/guided_search.py`, `backend/app/api/routes.py`, `backend/tests/test_guided_match.py`)
  - [x] (T-446) Guided Advance API + service (`backend/app/services/guided_search.py`, `backend/app/api/routes.py`, `backend/tests/test_guided_advance.py`)
  - [x] (T-447) Search mode routing (`backend/app/api/routes.py`, `backend/tests/test_search_modes.py`)
  - [x] (T-448) Frontend mode selector + guided cards (`frontend/index.html`, `frontend/js/main.js`, `frontend/styles/main.css`)

## 5. Signals (planned)
- [x] (T-500) tender ingestion parser
- [x] (T-501) task→role mapping
- [x] (T-502) likely-hiring signals
- [x] (T-503) evidence + confidence tracking
  - [x] (T-500a) define tender source schema + parser (`backend/app/ingestion/connectors/`, `backend/app/db/models.py`)
  - [x] (T-500b) normalize tender metadata + storage (`backend/app/services/signals.py`, `backend/tests/test_signals_pipeline.py`)
  - [x] (T-501a) task sentence extraction (`backend/app/normalization/extractors.py`)
  - [x] (T-501b) mapping model/rules + storage (`backend/app/services/signals.py`, `backend/app/db/models.py`)
  - [x] (T-502a) signal definitions + aggregation (repost_count, velocity, org activity)
  - [x] (T-502b) API surface for signals (`backend/app/api/admin_routes.py`)
  - [x] (T-503a) evidence schema + confidence scoring (`backend/app/db/models.py`)
  - [x] (T-503b) pipeline logging for evidence links (`backend/app/services/signals.py`)

## 6. Hardening (planned)
- [x] (T-600) orchestration CLI (`backend/cli.py`)
- [x] (T-601) incremental updates
- [x] (T-602) monitoring + drift checks
- [x] (T-603) regression tests
- [x] (T-604) runbook docs
  - [x] (T-601a) watermark/state tracking table (`backend/app/db/models.py`)
  - [x] (T-601b) incremental ingestion runner (`backend/app/ingestion/runner.py`)
  - [x] (T-601c) incremental dedupe + embeddings refresh (`backend/app/normalization/dedupe.py`, `backend/app/ml/embeddings.py` — 10 tests)
  - [x] (T-602a) monitoring metrics + thresholds (`backend/app/services/monitoring_service.py`, `backend/tests/test_monitoring_service.py`)
  - [x] (T-602b) drift detection checks (skills, titles, salary) (`backend/app/services/analytics.py`)
  - [x] (T-602c) alerting hooks (email/whatsapp) (`backend/app/services/notification_service.py`)
  - [x] (T-603a) regression fixture dataset (`data/samples/regression_jobs.json`)
  - [x] (T-603b) regression tests for extraction + analytics (`backend/tests/test_regression.py` — 34 tests)
  - [x] (T-604a) runbook outline + SOPs (`docs/runbook.md`)
  - [x] (T-604b) on-call checklist + rollback steps (`docs/operations.md`)

## 7. Production Readiness (NEW - ML/DB Transition)
- [x] (T-010-PLAN) Integrate production roadmap into control plane
- [x] (T-700-PROD) Postgres 14.20 + pgvector baseline
  - [x] (T-701) Install/verify extensions (vector, pg_trgm, unaccent) in migration
  - [x] (T-702) Schema design & SQL DDL (tables B3, indexes B4)
- [x] (T-710-PROD) Alembic Migrations
  - [x] (T-711) Initialize Alembic in `backend/`
  - [x] (T-712) Generate initial migration from models
- [x] (T-720-PROD) Bulk Load & Artifacts
  - [x] (T-721) CSV/Parquet export scripts for initial bootstrap
  - [x] (T-722) COPY command templates for VPS load
- [x] (T-730-PROD) Hardening & Operations
  - [x] (T-731) Systemd service/timer templates (`deploy/systemd/`)
  - [x] (T-732) Incremental update upsert patterns (`backend/app/db/upsert.py` — 11 tests)

## 8. DS / ML Trust Layer + Intelligence Execution Backlog (NEW - 2026-03-23)
- Note: This section translates `DS_ML.md` into execution tasks.
- Note: These tasks track production-valid completion for trust-layer and intelligence gaps. Earlier DONE items in search, matching, pathways, and analytics sections record prototype delivery, not final mission-complete execution.
- [x] (T-DS-900) Phase 0: DS product contract + track selection
  - [x] (T-DS-901) Choose primary execution track (`Trust-Layer First` or `LMI / Intelligence First`) and mandatory supporting workstream — `docs/ds-product-contract.md`: primary=`Trust-Layer First`, supporting=`LMI / Intelligence`
  - [x] (T-DS-902) Publish canonical score glossary (`retrieval`, `heuristic`, `verification`, `shortlist`, `feedback`) — `docs/ds-product-contract.md`
  - [x] (T-DS-903) Define mission metric tree + intelligence metric tree — `docs/ds-product-contract.md`
  - [x] (T-DS-904) Publish two-track roadmap in docs/control plane — `docs/ds-product-contract.md`
- [x] (T-DS-910) Phase 1: Instrumentation + evaluation foundation
  - [x] (T-DS-911) Add serve-time feature logging for search — `SearchServingLog` model + `log_search_serving()` wired in `/api/search`
  - [x] (T-DS-912) Add application funnel event model (`viewed`, `applied`, `shortlisted`, `interviewed`, `rejected`, `offered`, `hired`) — `ApplicationFunnelEvent` model
  - [x] (T-DS-913) Add structured rejection / decision reasons schema — `reason` + `details` fields on `ApplicationFunnelEvent`
  - [x] (T-DS-914) Build offline evaluation harness for search + recommendations — `backend/app/services/evaluation_service.py`: `evaluate_search_offline()`, `evaluate_recommendations_offline()`; endpoints `GET /api/intelligence/evaluation/search`, `GET /api/intelligence/evaluation/recommendations`
  - [x] (T-DS-915) Build intelligence quality dashboard (baseline stability, source mix, sample size, confidence) — `build_intelligence_quality_dashboard()` + `GET /api/intelligence/quality-dashboard`
  - [x] (T-DS-916) Replace synthetic ranking-training inputs with logged serve-time signals — `ranking_trainer.py` now uses `SearchServingLog`; fallback to job attributes without synthetic placeholders
  - [x] (T-DS-917) Replace placeholder ranking features — real Jaccard title/desc match, real recency from `first_seen`, real skill Jaccard overlap; removed hardcoded 0.5/0.0 stubs
  - [x] (T-DS-918) Add ranking-quality evaluation suite (effectiveness metrics over held-out sessions, not just shape/flow tests) — `evaluate_ranking_quality()` + `GET /api/intelligence/evaluation/ranking-quality`
- [x] (T-DS-920) Shared P0 / Phase 1b: Intelligence baseline repair
  - [x] (T-DS-921) Implement real `RoleEvolution` computation — replaced stub with top-K skills per family per month from `JobEntities`
  - [x] (T-DS-922) Compute skill shares correctly — `aggregate_skill_trends` now computes real `share` (skill_count / total_mentions); was hardcoded 0.0
  - [x] (T-DS-923) Add representativeness reporting (`source mix`, `geography`, `sector`, coverage gaps) — `analytics.get_intelligence_metadata()` now returns geography, sector distribution, and coverage gaps
  - [x] (T-DS-924) Replace hardcoded pathways / skills-gap content with market-derived baselines — `career_pathways_service.py` and `skills_gap_service.py` use `RoleSkillBaseline` and live market data with fallback only where needed
  - [x] (T-DS-925) Standardize intelligence output semantics — `get_intelligence_metadata()` returns `date_range`, `sample_size`, `source_mix`, `confidence_note`
- [x] (T-DS-930) Phase 2: Candidate evidence + provenance model
  - [x] (T-DS-931) Add candidate evidence schema (portfolio items, projects, work samples, gig/informal work)
  - [x] (T-DS-932) Build CV / portfolio ingestion + evidence extraction pipeline
  - [x] (T-DS-933) Add verification provenance schema (`evidence source`, `assessment version`, `confidence`, `expiry`)
  - [x] (T-DS-934) Add intelligence provenance schema exposed in user-facing outputs
- [x] (T-DS-940) Phase 3: Skill verification system
  - [x] (T-DS-941) Build question banks derived from real job requirements for launch role families
  - [x] (T-DS-942) Build assessment delivery + scoring + certification service
  - [x] (T-DS-943) Add percentile / calibration logic and assessment versioning
  - [x] (T-DS-944) Build employer-visible verification summaries and evidence bundles
  - [x] (T-DS-945) Add requirement-extraction QA for verification launch families
- [x] (T-DS-950) Phase 4: Employer-side pre-screening ("The 20")
  - [x] (T-DS-951) Add employer / recruiter account and permissions model — `EmployerAccount`, `EmployerUser`, `CandidateShortlist`, `CandidateShortlistEntry` models + Alembic migration `d4e5f6a7b8c9`
  - [x] (T-DS-952) Build candidate-to-job scoring service (verified skills + evidence + fit) — `backend/app/services/prescreening.py`: weighted composite of `verified_skill_score` (0.55), `evidence_score` (0.30), `profile_score` (0.15)
  - [x] (T-DS-953) Build shortlist API + explanation bundles — `backend/app/api/employer_routes.py`: GET candidates, POST shortlist, GET/list shortlists with explanation bundles
  - [x] (T-DS-954) Attach intelligence sidecars to shortlists — `build_intelligence_sidecar()` pulls `RoleSkillBaseline`, `RoleDemandSnapshot`, `MetricsDaily` into every shortlist/candidate response
- [x] (T-DS-960) Phase 5: Feedback loops + outcome learning
  - [x] (T-DS-961) Add employer quick-rating taxonomy and capture flow — `EmployerCandidateRating` model + migration `e5f6a7b8c9d0` + POST/GET `/api/employer/ratings`
  - [x] (T-DS-962) Build candidate-facing rejection feedback generator — `backend/app/services/feedback.py`: template-driven feedback + skills_to_develop from `RoleSkillBaseline`; exposed via GET `/api/users/applications/{id}/feedback`
  - [x] (T-DS-963) Feed outcomes back into ranking / matching — `ranking_trainer.py` extended with `_collect_from_funnel_events()`: hired/offered → positive, employer-rejected → negative; employer ratings strong_yes/yes → positive, no/strong_no → negative
  - [x] (T-DS-964) Feed outcomes back into intelligence products and reports — `backend/app/services/outcome_intelligence.py`: rejection patterns, hiring outcomes, rating sentiment by role family; exposed via GET `/api/admin/outcome-intelligence`
- [x] (T-DS-970) Phase 6: Production-grade intelligence products
  - [x] (T-DS-971) Build confidence-aware analytics APIs and baseline refresh hardening — `backend/app/services/intelligence_products.py`: `get_baseline_health()` checks staleness of all 4 baseline tables (age_days, stale, low_confidence_pct); `get_confidence_aware_skill_baseline()` adds tier/sample_size/note metadata; `GET /api/intelligence/baseline-health`, `GET /api/intelligence/skill-baseline/{role}`
  - [x] (T-DS-972) Build report-grade datasets/templates for universities, employers, counties, and training providers — `build_university_report()`, `build_employer_report()`, `build_county_report()`, `build_training_provider_report()` in intelligence_products.py; exposed via `GET /api/intelligence/reports/{type}`
  - [x] (T-DS-973) Add salary intelligence confidence and error tracking — `get_salary_with_market_context()`: market-backed (job postings + MetricsDaily) vs. heuristic fallback, confidence tier (high/medium/low), low-confidence call audit log; `get_salary_confidence_summary()` by role family; `GET /api/intelligence/salary/{role_family}`, `GET /api/intelligence/salary/confidence-summary`, `GET /api/intelligence/salary/low-confidence-log`
  - [x] (T-DS-974) Build intelligence export / report endpoints — `backend/app/api/intelligence_routes.py`: 11 endpoints covering baseline health, all 4 report types, salary intelligence, CSV+JSON exports for skills-gap and market-snapshot; registered in main.py; 25 tests in `backend/tests/test_intelligence_products.py`
- [x] (T-DS-980) Phase 7: Model stack consolidation
  - [x] (T-DS-981) Standardize embedding model and dimension — `backend/app/ml/model_registry.py`: `CANONICAL_EMBEDDING_MODEL_SHORT/HF/DIM`; `embeddings.py` and `search.py` now source from registry instead of inline strings/env vars
  - [x] (T-DS-982) Define canonical feature contract — `FEATURE_CONTRACT` (8 FeatureSpec entries) + `FEATURE_DIM` in `model_registry.py`; `RankingModel.features_dim` derives from `FEATURE_DIM`; `GET /api/intelligence/feature-contract`
  - [x] (T-DS-983) Algorithm registry + eval versioning — JSON-persisted `algorithm_registry.json` in `backend/var/`; `load/update_algorithm_registry()`, `record_ranking_train()`; `GET /api/intelligence/algorithm-registry`
  - [x] (T-DS-984) Intelligence metric registry — `IntelligenceMetricSnapshot` dataclass + `get_metric_registry()`; aggregates embedding mode, feature contract, algorithm registry, baseline health; `GET /api/intelligence/metric-registry`
  - [x] (T-DS-985) Hard-gate hash-vector fallback — `set/is_hash_fallback_active()` in registry; `embeddings.py` calls `set_hash_fallback_active(True)` on failure; `search.py` uses `is_hash_fallback_active()` instead of raw env check; `degraded_mode` field in search response; `GET /api/intelligence/embedding-mode`
- Execution order (recommended, if `PROBLEM.md` remains source of truth):
  1. `T-DS-900` → `T-DS-910` → `T-DS-920`
  2. `T-DS-930` → `T-DS-940` → `T-DS-950` → `T-DS-960`
  3. `T-DS-970`
  4. `T-DS-980`
- Execution order (alternative, if LMI / Intelligence becomes primary):
  1. `T-DS-900` → `T-DS-910` → `T-DS-920`
  2. `T-DS-970`
  3. `T-DS-930` → `T-DS-960`
  4. `T-DS-940` → `T-DS-950`
  5. `T-DS-980`
- Mandatory intelligence workstream regardless of primary track:
  - `T-DS-920`
  - `T-DS-971`
  - `T-DS-972`
  - `T-DS-973`
  - `T-DS-974`

## Logs

### 2026-03-23 (T-DS-980: Model stack consolidation)
- T-DS-981: `CANONICAL_EMBEDDING_MODEL_SHORT/HF/DIM` in `model_registry.py`; `embeddings.py` + `search.py` unified
- T-DS-982: `FEATURE_CONTRACT` (8-dim) + `FEATURE_DIM` in registry; `RankingModel.features_dim` uses it; feature-contract endpoint
- T-DS-983: JSON algorithm registry (`backend/var/algorithm_registry.json`); `load/update_algorithm_registry()`; algorithm-registry endpoint
- T-DS-984: `IntelligenceMetricSnapshot` + `get_metric_registry()`; metric-registry endpoint
- T-DS-985: `set/is_hash_fallback_active()` in registry; `search.py` hard-gates hash path; `degraded_mode` in search response; embedding-mode endpoint
- Tests: `backend/tests/test_model_stack.py` — 18 tests, all passing
- Verification: `backend/venv3.11_new/bin/pytest backend/tests/test_model_stack.py -q` → 18 passed

### 2026-03-23 (T-DS-970: Production-grade intelligence products)
- T-DS-971: `get_baseline_health()` + `get_confidence_aware_skill_baseline()` in `intelligence_products.py`; staleness checks on all 4 baseline tables; `GET /api/intelligence/baseline-health` + `GET /api/intelligence/skill-baseline/{role}`
- T-DS-972: `build_university_report()`, `build_employer_report()`, `build_county_report()`, `build_training_provider_report()` — 4 report templates; `GET /api/intelligence/reports/{university|employer|county|training-provider}`
- T-DS-973: `get_salary_with_market_context()` — market-backed vs. heuristic, confidence tier, low-confidence audit log; `get_salary_confidence_summary()`; 3 salary endpoints
- T-DS-974: `backend/app/api/intelligence_routes.py` — 11 endpoints; CSV + JSON exports for skills-gap and market-snapshot; registered in `main.py`
- Tests: `backend/tests/test_intelligence_products.py` — 25 tests, all passing (51 total with feedback/prescreening, no regressions)
- Verification: `backend/venv3.11_new/bin/pytest backend/tests/test_intelligence_products.py backend/tests/test_feedback_loops.py backend/tests/test_prescreening.py -q` → 51 passed

### 2026-03-23 (T-DS-900 Planning Backlog Translation)
- Translated `DS_ML.md` into an execution backlog section in `changemap.md` with dedicated `T-DS-*` task IDs.
- Added implementation ordering for both:
  - `Trust-Layer First` primary track
  - `LMI / Intelligence First` primary track
- Explicitly marked intelligence work as a mandatory supporting workstream so labor market intelligence remains part of the execution plan in either strategy.
- Added explicit ranking-validity backlog items to cover production-site audit gaps:
  - replacement of synthetic training signals
  - replacement of placeholder ranking features
  - model-quality evaluation beyond structural tests
  - removal / hard-gating of hash-vector fallback from semantic paths
- No code or test changes in this step; documentation/control-plane update only.
- Verification:
  - Not run (planning/docs-only change)

### 2026-03-23 (T-DS-900 Control Plane Contract + DS Backlog Reconciliation)
- Added `docs/ds-product-contract.md` as the canonical DS control-plane contract.
- Completed `T-DS-901` through `T-DS-904`:
  - selected `Trust-Layer First` as the primary execution track
  - fixed the score glossary (`retrieval`, `heuristic`, `verification`, `shortlist`, `feedback`)
  - defined mission and intelligence metric trees
  - published the two-track roadmap with the trust-layer track as primary
- Reconciled stale DS backlog entries against branch history:
  - marked `T-DS-920` complete now that `T-DS-923/924` are already on-branch
  - marked `T-DS-930` complete from commit `199a84c`
  - marked `T-DS-940` complete from commit `6262e11`
- Verification:
  - Not run (docs/control-plane reconciliation only)

### 2026-02-15 (Hardening T-602: Monitoring metrics + thresholds)
- Extended monitoring gate logic in `backend/app/services/monitoring_service.py`:
  - added operations thresholds from env (`MONITORING_ERROR_RATE_MAX`, `MONITORING_INGESTION_STALENESS_HOURS`)
  - added operations checks for ingestion error-rate and ingestion freshness/staleness
  - added operations metrics payload (`total_runs`, `error_runs`, `error_rate_pct`, `last_ingestion_at`, `staleness_hours`)
  - integrated operations gate into `overall_status` computation (`pass`/`warn`/`fail`)
- Added focused tests in `backend/tests/test_monitoring_service.py`:
  - fails monitoring when ingestion error-rate exceeds configured threshold
  - fails monitoring when latest ingestion is stale beyond configured threshold
- Verification run:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_monitoring_service.py backend/tests/test_dashboard_endpoints.py -k "monitoring or drift"` (5 passed)

### 2026-02-15 (Admin LMI endpoint compatibility restoration)
- Restored legacy admin LMI endpoints in `backend/app/api/admin_routes.py` to satisfy existing endpoint contract tests:
  - `GET /api/admin/lmi-scorecard`
  - `GET /api/admin/lmi-health`
  - `GET /api/admin/lmi-integrity`
  - `GET /api/admin/lmi-skills`
  - `GET /api/admin/lmi-seniority`
- Added shared `_safe_pct()` helper and reused existing DB models/metrics for payload assembly.
- Regression verification:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_admin_processing_endpoints.py backend/tests/test_signals_pipeline.py` (11 passed)

### 2026-02-15 (Signals T-502a + T-503b: Idempotent Aggregation + Evidence Logging)
- Hardened signal aggregation flow in `backend/app/services/signals.py`:
  - added idempotent refresh behavior by clearing prior aggregate signal rows for active window before regeneration
  - retained existing signal generation types: `posting_velocity`, `repost_intensity`, `org_activity`
  - added `signals_aggregate` processing-log emission with evidence-link metadata (`evidence_ids`, `evidence_links_count`)
- Extended regression coverage in `backend/tests/test_signals_pipeline.py`:
  - verifies reruns do not duplicate `HiringSignal` rows for the same window
  - verifies processing log includes evidence-link details
- Verification run:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_signals_pipeline.py` (4 passed)

### 2026-02-15 (MVIL Task 7: Search Mode Routing)
- Extended `GET /api/search` in `backend/app/api/routes.py`:
  - added `mode` dispatch for `explore`, `match`, `advance`
  - includes `guided_results`, `mode`, `mode_error` in response when mode is provided
  - enforces auth for guided mode requests with explicit `mode_error`
  - adds profile fallback for `skills`, `education`, and `current_role` when authenticated
- Added tests in `backend/tests/test_search_modes.py`:
  - unauthenticated mode request returns `mode_error`
  - authenticated explore mode injects guided results
  - match mode uses `UserProfile.skills` dict keys as skill list fallback
- Verification run:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_search_modes.py` (3 passed)

### 2026-02-15 (MVIL Task 8: Frontend Mode Selector + Guided Results)
- Updated search page UI and client logic:
  - Added mode tabs in `frontend/index.html` (`Explore`, `Match`, `Advance`, `Jobs`)
  - Added guided results container and mode error surface in `frontend/index.html`
  - Added guided mode/tab styling in `frontend/styles/main.css`
  - Added mode state + guided rendering flow in `frontend/js/main.js`
  - Search requests now include `mode` and optional profile-derived params for guided tabs
- Runtime smoke verification:
  - Served frontend via `python3 -m http.server 8088`
  - Verified guided elements are present in served page markup via curl/grep:
    - `guidedModeWrap`, `data-guided-mode`, `guidedResultsGrid`
- Regression verification run:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_search_modes.py backend/tests/test_guided_advance.py backend/tests/test_guided_match.py backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (MVIL Task 6: Advance Mode API)
- Implemented guided Advance mode in `backend/app/services/guided_search.py`:
  - added `advance_transitions(db, current_role, user_skills)`
  - computes transition cards with `skill_gap`, `shared_skills`, `difficulty_proxy`
  - includes `demand_trend`, `target_jobs`, and baseline evidence `sample_job_ids`
  - sorts cards by feasibility (fewest missing skills first)
  - applies difficulty thresholds: 0-3 Low, 4-7 Medium, 8+ High
- Added route in `backend/app/api/routes.py`:
  - `GET /api/guided/advance`
- Added tests in `backend/tests/test_guided_advance.py`:
  - transition card structure + non-salary response contract
  - feasibility ordering + difficulty classification behavior
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_guided_advance.py` (2 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_guided_advance.py backend/tests/test_guided_match.py backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (MVIL Task 5: Match Mode API)
- Implemented guided Match mode in `backend/app/services/guided_search.py`:
  - added `match_roles(db, query, user_skills, education)`
  - computes match score using skill-overlap ratio + education fit ladder
  - includes `matching_skills`, `missing_skills`, and 3-5 `starter_jobs`
  - emits evidence `sample_job_ids` and low-confidence flag per role family
  - supports query filtering by role family/canonical title
- Added route in `backend/app/api/routes.py`:
  - `GET /api/guided/match`
  - accepts `skills` and `education` query params
  - supports authenticated profile fallback (`UserProfile.skills` dict → list of keys)
- Added tests in `backend/tests/test_guided_match.py`:
  - ranking + gap + starter jobs behavior
  - profile skills dict conversion behavior
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_guided_match.py` (2 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_guided_match.py backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (MVIL Task 4: Explore Mode API)
- Implemented guided Explore mode service in `backend/app/services/guided_search.py`:
  - `explore_careers(db, query, limit)` returns role-level career cards
  - sources insights from MVIL baseline tables (skills, education, experience, demand)
  - supports query matching by role family + canonical titles
  - returns deterministic evidence `sample_job_ids`
  - returns low-confidence flags when `count_total_jobs_used < 10`
  - returns empty `guided_results` with helpful message when MVIL baselines are missing
- Added endpoint in `backend/app/api/routes.py`:
  - `GET /api/guided/explore`
- Added endpoint tests in `backend/tests/test_guided_explore.py`:
  - empty-baseline response behavior
  - populated career-card structure with evidence and no salary fields
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_guided_explore.py` (2 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_guided_explore.py backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (MVIL Task 3: Admin Refresh Endpoint)
- Added secure MVIL admin refresh endpoint:
  - `POST /api/admin/mvil/refresh` in `backend/app/api/routes.py`
  - protected with `require_admin()`
  - executes `refresh_all_baselines(db)` and returns summary payload
  - writes success/error processing logs under `process_type="mvil_baselines_refresh"`
- Added test coverage in `backend/tests/test_mvil_admin.py`:
  - verifies unauthenticated requests are rejected
  - verifies admin requests return expected refresh summary shape
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_admin.py` (2 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_admin.py backend/tests/test_mvil_service.py backend/tests/test_mvil_models.py backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (MVIL Task 2: Aggregation Service)
- Implemented MVIL aggregation engine in `backend/app/services/mvil_service.py`:
  - Added compute functions:
    - `compute_role_skill_baselines`
    - `compute_role_education_baselines`
    - `compute_role_experience_baselines`
    - `compute_role_demand_snapshots`
  - Added `refresh_all_baselines` with transactional safety (insert+flush before deleting prior rows, rollback on failure).
  - Added normalization and binning logic for mixed source shapes:
    - skills in `list[dict]`, `list[str]`, and `dict`
    - education canonical bins
    - experience year extraction and banding
  - Enforced MVIL family quality gates:
    - exclude `family='other'`
    - exclude role families with fewer than 3 jobs
    - set `low_confidence=True` for families with 3-9 jobs
  - Sample job evidence IDs are deterministic: active jobs only, sorted by `last_seen` descending.
- Added tests in `backend/tests/test_mvil_service.py`:
  - verifies family filtering + low confidence behavior
  - verifies mixed skill payload support (`list[dict]` and `list[str]`)
  - verifies demand snapshot evidence IDs are active-only and recency-ordered
  - verifies `refresh_all_baselines` rollback preserves existing rows on failure
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_service.py` (2 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py backend/tests/test_mvil_models.py backend/tests/test_mvil_service.py` (11 passed)

### 2026-02-15 (Premium Paywall + Checkout Flow)
- Implemented paywall/upgrade flow for Phase 1 premium features:
  - Added subscription service and authenticated endpoints:
    - `GET /api/users/subscription/plans`
    - `POST /api/users/subscription/checkout`
    - `POST /api/users/subscription/activate`
  - Enforced professional subscription on `GET /api/career-pathways/{role_slug}`
  - Updated premium frontend flows to trigger checkout redirect on 403 paywall response:
    - `frontend/js/skills-gap-scan.js`
    - `frontend/js/career-pathways.js`
- Added/updated tests:
  - `backend/tests/test_subscription_paywall.py` (new)
  - `backend/tests/test_career_pathways_endpoint.py` (auth + subscription gating)
- Verification run:
  - `backend/venv3.11/bin/pytest backend/tests/test_career_pathways_endpoint.py backend/tests/test_subscription_paywall.py backend/tests/test_skills_gap_scan_endpoint.py` (11 passed)

### 2026-02-15 (Payment Webhook Verification)
- Implemented verified payment callbacks before subscription activation:
  - Added payment webhook router: `backend/app/api/payment_routes.py`
  - Added signed webhook endpoints:
    - `POST /api/payments/webhooks/stripe`
    - `POST /api/payments/webhooks/mpesa`
  - Added HMAC signature verification for webhook payloads (rejects missing/invalid signatures)
  - Extended subscription service to activate by user id for provider callbacks
  - Added `MPESA_WEBHOOK_SECRET` config (fallback to `MPESA_PASSKEY`)
- Added tests:
  - `backend/tests/test_payment_webhooks.py` (new)
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_payment_webhooks.py` (3 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_payment_webhooks.py backend/tests/test_subscription_paywall.py backend/tests/test_career_pathways_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py` (14 passed)

### 2026-02-15 (Conversion Tracking: Free → Paid)
- Implemented admin-facing conversion metrics to track free-to-paid movement:
  - Added conversion/revenue fields to `GET /api/admin/lmi-quality`:
    - `upgraded_users_30d`
    - `new_users_30d`
    - `conversion_rate_30d`
    - `paid_conversion_overall`
  - Logged upgrade events from subscription activation via `UserNotification` (`type="subscription_upgrade"`) for measurable conversion events.
  - Updated admin UI quality panel to render conversion metrics (`frontend/js/admin.js`).
- Added/updated tests:
  - `backend/tests/test_dashboard_endpoints.py` (new conversion metric assertions)
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview"` (5 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (7 passed)

### 2026-02-15 (Conversion Trend Timeseries)
- Added 14-day conversion trend series in admin LMI quality endpoint:
  - `revenue.conversion_trend_14d[]` with per-day `date`, `upgrades`, `new_users`, and `conversion_rate`.
- Updated admin panel summary in `frontend/js/admin.js`:
  - displays total upgrades across trend window and average conversion across 14 days.
- Added test coverage in `backend/tests/test_dashboard_endpoints.py` to validate trend payload shape and non-zero upgrade points.
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (4 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (6 passed)

### 2026-02-15 (Conversion Drop-off Alerting)
- Added alerting signal in `GET /api/admin/lmi-quality`:
  - `revenue.conversion_alert` with fields:
    - `status` (`healthy` or `warning`)
    - `avg_conversion_7d`
    - `threshold`
    - `message`
  - alert is triggered when 7-day average conversion falls below threshold (5.0%).
- Updated admin UI summary (`frontend/js/admin.js`) to display conversion alert state and 7-day average conversion.
- Added tests in `backend/tests/test_dashboard_endpoints.py` for alert presence and warning behavior on low conversion.
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (5 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (7 passed)

### 2026-02-15 (Conversion Warning Notification Routing)
- Routed warning-state conversion alerts to admin channels:
  - Added `backend/app/services/admin_alert_service.py`.
  - On warning, dispatches:
    - in-app `UserNotification` (`type="admin_conversion_dropoff_alert"`)
    - email via `send_email`
    - WhatsApp via `send_whatsapp_message`
- Added 6-hour cooldown dedupe to prevent repeated alerts on dashboard refresh.
- Integrated dispatch trigger into `GET /api/admin/lmi-quality` when `conversion_alert.status == "warning"`.
- Added tests in `backend/tests/test_dashboard_endpoints.py`:
  - warning dispatch includes in-app/email/whatsapp delivery status
  - repeated calls within cooldown do not duplicate alerts
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (7 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (9 passed)

### 2026-02-15 (Configurable Conversion Alert Controls)
- Added environment-driven controls for conversion warning alerting in `backend/app/core/config.py`:
  - `ADMIN_CONVERSION_ALERT_THRESHOLD`
  - `ADMIN_CONVERSION_ALERT_COOLDOWN_HOURS`
  - `ADMIN_CONVERSION_ALERT_IN_APP_ENABLED`
  - `ADMIN_CONVERSION_ALERT_EMAIL_ENABLED`
  - `ADMIN_CONVERSION_ALERT_WHATSAPP_ENABLED`
- Updated `backend/app/api/admin_routes.py` to use configurable threshold instead of hardcoded value.
- Updated `backend/app/services/admin_alert_service.py` to honor cooldown + per-channel toggles.
- Added tests in `backend/tests/test_dashboard_endpoints.py` for:
  - custom threshold behavior
  - channel toggle behavior (email/WhatsApp disabled)
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality"` (9 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (Admin Settings UI/API for Alert Controls)
- Added runtime override API for alert controls in `backend/app/api/admin_routes.py`:
  - `GET /api/admin/lmi-alert-settings`
  - `PUT /api/admin/lmi-alert-settings`
- Persisted overrides via `ProcessingLog` (`process_type="admin_conversion_alert_settings"`) to avoid schema migration.
- Applied overrides in `GET /api/admin/lmi-quality` for threshold and dispatch behavior.
- Updated admin dispatch service (`backend/app/services/admin_alert_service.py`) to accept runtime override parameters.
- Added admin UI controls in `frontend/admin.html` + `frontend/js/admin.js` for threshold, cooldown, and channel toggles with save flow.
- Added tests in `backend/tests/test_dashboard_endpoints.py` for:
  - settings defaults retrieval
  - persisted override updates
  - lmi-quality threshold reflecting override value
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or lmi_alert_settings"` (11 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (Alert Settings Audit History View)
- Added audit history endpoint in `backend/app/api/admin_routes.py`:
  - `GET /api/admin/lmi-alert-settings/history?limit=<n>`
  - Returns recent updates (`processed_at`, `updated_by`, `settings`) from `ProcessingLog`.
- Added admin panel history section in `frontend/admin.html` + `frontend/js/admin.js`:
  - renders latest settings changes and refreshes after every settings save.
- Added regression test in `backend/tests/test_dashboard_endpoints.py` for history endpoint behavior.
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or lmi_alert_settings"` (12 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (Settings Edit Guard + Audit Metadata)
- Added optional editor allowlist for alert settings updates:
  - `ADMIN_SETTINGS_EDITORS` in `backend/app/core/config.py`
  - `PUT /api/admin/lmi-alert-settings` now rejects non-allowlisted admins when allowlist is set.
- Added request metadata capture on settings updates:
  - stores `ip` and `user_agent` under `request_metadata` in `ProcessingLog.results`.
- Extended history payload (`GET /api/admin/lmi-alert-settings/history`) to include `request_metadata`.
- Added regression tests in `backend/tests/test_dashboard_endpoints.py` for:
  - allowlist enforcement (403)
  - metadata presence in history.
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_alert_settings or lmi_quality"` (13 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py` (11 passed)

### 2026-02-15 (MVIL Task 1: Database Models)
- Implemented four MVIL baseline models in `backend/app/db/models.py`:
  - `RoleSkillBaseline` (`role_skill_baseline`)
  - `RoleEducationBaseline` (`role_education_baseline`)
  - `RoleExperienceBaseline` (`role_experience_baseline`)
  - `RoleDemandSnapshot` (`role_demand_snapshot`)
- Added tests in `backend/tests/test_mvil_models.py` for:
  - table presence in SQLAlchemy metadata
  - required evidence fields (`sample_job_ids`, `count_total_jobs_used`)
- Updated active plan progress in `docs/plans/2026-02-14-role-baselines-guided-search.md`:
  - Task 1 checked complete (Completed 1 / Remaining 7).
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_mvil_models.py` (2 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview" backend/tests/test_subscription_paywall.py backend/tests/test_payment_webhooks.py backend/tests/test_mvil_models.py` (11 passed)

### 2026-02-15 (LMI Monetization Build-out)
- Delivered core LMI monetization milestones from `docs/LMI_IMPLEMENTATION_PLAN.md`:
  - Match scoring service and user endpoint (`/api/users/job-match/{job_id}`)
  - Salary intelligence service with estimated fallback in search payloads
  - Skills Gap Scan premium diagnostic endpoint + dedicated frontend page
  - Career pathway products endpoint and frontend roadmap page
  - Enhanced admin dashboard metrics endpoint for scraping health, extraction quality, engagement, and revenue signals
- Added/updated test coverage:
  - `backend/tests/test_user_job_match_endpoint.py`
  - `backend/tests/test_salary_service.py`
  - `backend/tests/test_skills_gap_scan_endpoint.py`
  - `backend/tests/test_career_pathways_endpoint.py`
  - `backend/tests/test_dashboard_endpoints.py` (LMI quality metrics tests)
- Verification runs:
  - `backend/venv3.11/bin/pytest -q backend/tests/test_career_pathways_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py backend/tests/test_salary_service.py backend/tests/test_user_job_match_endpoint.py` (11 passed)
  - `backend/venv3.11/bin/pytest -q backend/tests/test_dashboard_endpoints.py -k "lmi_quality or overview"` (4 passed)

### 2026-02-15
- Wired production embeddings backfill as a systemd `oneshot` + `timer` pair:
  - Added `deploy/systemd/nextstep-embeddings.service` and `deploy/systemd/nextstep-embeddings.timer`
  - Deployed to VPS as `/etc/systemd/system/nextstep-embeddings.{service,timer}` and enabled timer
- Prevented search ranking regressions when transformers are disabled:
  - When `NEXTSTEP_DISABLE_TRANSFORMERS=1`, disable semantic scoring (avoid hash-vector "similarity")
  - Scope DB lookup to `job_embeddings.model_name` via `EMBEDDING_MODEL_NAME` (default `e5-small-v2`)
- Fixed scraper execution mismatch (config-driven spiders vs scraper endpoints/tasks):
  - `backend/app/services/scraper_service.py` now runs the same `config.yaml` SiteSpider used by the production pipeline
  - Returns `jobs_scraped` (back-compat) and triggers deterministic `process_job_posts()` instead of the legacy URL re-fetch processor
  - Skips the SQLite->Postgres migration step when `USE_POSTGRES=true`
- Docs:
  - Updated `backend/DEPLOYMENT.md` with embeddings backfill command + systemd unit references
- Tests run:
  - `backend/venv3.11/bin/ruff format --check backend` (pass)
  - `backend/venv3.11/bin/ruff check backend` (pass)
  - `backend/venv3.11/bin/pytest -q` (174 passed, 1 skipped)

### 2026-02-14 (Career Insight Feature)
- (T-410) Implemented Career Insight Service for students/job seekers to understand what careers entail
- Created 3-phase pipeline:
  - **COLLECT**: Fetch jobs matching a normalized title from database
  - **COLLATE**: Extract patterns (responsibilities, skills, tools, education, experience, salary)
  - **SUMMARIZE**: Generate human-readable career guides with outlook
- Files created:
  - `backend/app/services/career_insight_service.py` — Core pipeline (780+ lines)
  - `backend/app/services/career_visualization.py` — Word clouds, bar/pie charts (530+ lines)
  - `backend/app/api/career_insight_routes.py` — API endpoints (220+ lines)
  - `backend/tests/test_career_insight_service.py` — 14 tests
- API endpoints added:
  - `GET /api/career-insights/{title}` — Full career insight
  - `GET /api/career-insights/{title}/summary` — Concise summary
  - `GET /api/career-insights/{title}/visualizations` — All charts
  - `GET /api/career-insights/{title}/skills-chart` — Skills bar chart
  - `GET /api/career-insights/{title}/wordcloud` — Responsibilities wordcloud
  - `GET /api/career-insights/{title}/education-chart` — Education pie chart
  - `GET /api/career-insights/{title}/experience-chart` — Experience distribution
  - `POST /api/career-insights/compare` — Compare multiple careers
- Dependencies added: `matplotlib==3.9.1`, `wordcloud==1.9.3`, `seaborn==0.13.2`
- Registered routes in `main.py`
- Tests run:
  - `backend/venv3.11/bin/ruff check app/services/career_insight_service.py app/services/career_visualization.py app/api/career_insight_routes.py` (pass)
  - `backend/venv3.11/bin/ruff format app/services/career_insight_service.py app/services/career_visualization.py app/api/career_insight_routes.py` (pass)
  - `backend/venv3.11/bin/python -m pytest tests/test_career_insight_service.py -v` (14 passed)

### 2026-02-14 (The Crucible - Strategic Review)
- Conducted adversarial review with 4 AI critics (Financial Realist, Cynical User, Competitor Analyst, Pragmatist)
- **Critical vulnerabilities identified:**
  1. No validated revenue model - users have no money
  2. 65% skill accuracy destroys trust
  3. No defensible moat against competitors
  4. Zero brand awareness
  5. Scraper maintenance debt
- **Strategic pivot decided:**
  - FROM: B2C job board for all users
  - TO: B2B labor market intelligence for universities
- **New target customer:** University Career Centers (KSh 200K-500K/year)
- **New MVP product:** Skill Demand Report for [Degree Program] (KSh 5,000)
- Created `docs/crucible-review.md` with full analysis
- Created implementation todos for pivot execution

### 2026-02-14 (The Crucible - 12-Round Adversarial Review)
- Conducted extended 12-round review with 4 AI critics
- **Monetization models destroyed:**
  1. B2C premium (users have no money, ChatGPT is free)
  2. B2B universities (broke, 90-day payment, no relationships)
  3. B2B recruiters (0 candidates in database, nothing to sell)
  4. "Career intelligence" (65% accuracy destroys trust)
- **Brutal truth exposed:** 0 users, 0 profiles, 0 revenue, 0 traffic
- **Final plan approved:** Skill-Based Job Alerts MVP
  - User enters skills → Preview jobs → Save alert → Get daily notifications
  - Target: Fresh graduates (0-3 years) in Kenya
  - KPI: Alerts Created (target: 50 in Week 1)
  - Launch: 20 WhatsApp groups for first 100 users
- **8-day sprint:**
  - Day 1-2: Migrate 102K jobs to app DB (CRITICAL PATH)
  - Day 3-5: Build alert creation form
  - Day 6-8: Build alert delivery (email/WhatsApp)
  - Day 9-14: Launch and iterate
- **Critical risks identified:**
  - Data not in app DB (102K in raw SQLite, only 500 in app)
  - WhatsApp API requires Twilio verification
  - Skill extraction not run in production
- Created `docs/crucible-12-rounds.md` with full transcript
- Updated todos with new implementation priorities
- **Condition of approval:** Do not pivot for 8 days. Ship on Day 8.

### 2026-02-14 (Day 1-2 Sprint: Data Migration)
- Created migration scripts:
  - `backend/scripts/migrate_raw_jobs.py` - Extract jobs from raw SQLite → JSON export
  - `backend/scripts/import_jobs_to_db.py` - Import JSON → PostgreSQL/SQLite app DB
- **Migration completed (LOCAL):**
  - 102,169 jobs processed
  - 97.7% have organization names
  - 99.4% have location info
  - 90.9% have seniority level
  - 99.9% have education requirements

### 2026-02-14 (Alerting Hooks)
- Implemented job alert delivery hooks for email + WhatsApp
- Added test coverage for delivery flags and status tracking
- Tests run:
  - `/Users/hp/Library/CloudStorage/OneDrive-Personal/Codes/Next_step/.venv/bin/python -m pytest backend/tests/test_job_alert_hooks.py -q` (1 passed)

### 2026-02-14 (Learned Ranking Production - T-306 Complete)
- Implemented full production pipeline for learned ranking model
- Training pipeline: collect implicit feedback (apply clicks from UserAnalytics), train LogisticRegression classifier on 8-dim feature vectors
- CLI commands: `train-ranking --days-back N`, `ranking-info` (model status, training metadata)
- Systemd timers: daily retraining at 03:00 UTC with 10min random delay
- Admin API endpoints: GET `/api/admin/ranking/model-info`, POST `/api/admin/ranking/train?days_back=N`
- Files created:
  - `backend/app/services/ranking_trainer.py` (collect_training_data, train_ranking_model, get_model_info)
  - `backend/tests/test_ranking_trainer.py` (5 tests for insuffic data, success cases, model info)
  - `deploy/systemd/nextstep-ranking-train.service` (systemd service for CLI train-ranking)
  - `deploy/systemd/nextstep-ranking-train.timer` (daily trigger at 03:00 UTC)
- Modified files:
  - `backend/cli.py` (added train_ranking and ranking_info commands)
  - `backend/app/api/admin_routes.py` (added model-info GET, train POST endpoints)
- Tests run:
  - `venv3.11/bin/pytest tests/test_ranking_trainer.py -v` (5 passed)
  - `venv3.11/bin/pytest --ignore=tests/test_admin_processing_endpoints.py --ignore=tests/test_dashboard_endpoints.py --ignore=tests/test_job_alert_hooks.py --ignore=tests/test_public_apply_redirect.py --ignore=tests/test_twilio_whatsapp_webhook.py -q` (95 passed, 2 failed in test_regression.py - skill extraction issues, not ranking)
- Dependencies installed: numpy, scikit-learn, httpx, datasketch, rapidfuzz, skillner, jellyfish, python-dotenv, pyyaml, fastapi-mail, twilio, python-jose, passlib, bcrypt, python-multipart
- Lint checks: All files pass ruff check (E402 noqa annotations added for sys.path imports in cli.py)

### 2026-02-14 (Learned Ranking - T-306)
- Implemented lightweight learned-to-rank hook for job search results
- Built classification-based re-ranker using scikit-learn LogisticRegression
- Feature extraction (8-dim): semantic similarity, keyword match, recency, seniority match, location match, salary presence, skill overlap
- Integrated ranking hook into `search_jobs` with heuristic fallback
- Model persistence at `backend/var/ranking_model.pkl` (train via implicit feedback from `/r/apply` logs)
- Files created:
  - `backend/app/services/ranking.py` (RankingModel, extract_ranking_features, rank_results)
  - `backend/tests/test_ranking.py` (11 tests for feature extraction, model training/scoring, fallback behavior)
- Tests run:
  - `.venv/bin/python -m pytest backend/tests/test_ranking.py -q` (11 passed)
  - `.venv/bin/python -m pytest backend/tests/ -q --tb=short` (132 passed, 284 warnings)
  - Output: `data/migration/jobs_export.json` (688 MB)
- **Local SQLite import verified:**
  - 102,169 jobs in `job_post`
  - 2,933 organizations
  - 925 locations
- **VPS upload + PostgreSQL import completed:**
  - Uploaded `backend/data/migration/jobs_export.json` to VPS at `/home/nextstep.co.ke/jobs_export.json` (sha256 verified match).
  - Fixed `backend/scripts/import_jobs_to_db.py` for production schema:
    - Ensure `job_post.attachment_flag` is always set (NOT NULL on VPS).
    - Avoid ballooning `location` rows by selecting before insert (no uniqueness constraint in prod schema).
    - Added in-memory caches for org/location lookups to speed up import.
  - Import run (VPS): `python scripts/import_jobs_to_db.py --input /home/nextstep.co.ke/jobs_export.json --batch-size 2000`
    - Processed: 102,169
    - Imported: 77,669
    - Skipped (existing): 24,500
    - Errors: 0
  - Verified (VPS Postgres `career_lmi`): `job_post` = 104,690; `organization` = 2,800; `location` = 787
  - Note: `job_entities` still 27,021 and `job_embeddings` 0 (needs pipeline run to backfill).
- Files created:
  - `backend/scripts/migrate_raw_jobs.py`
  - `backend/scripts/import_jobs_to_db.py`
  - `backend/data/migration/jobs_export.json` (not committed - too large)

### 2026-02-14 (Scope Cleanup)
- **Scope Creep Reduction**: Moved ~3,000 lines of incomplete/speculative features to `later_features/`:
  - `payment_service.py` (~500 lines) - M-Pesa/Stripe integration with hardcoded creds, no working endpoints
  - `linkedin_service.py` (~600 lines) - OAuth scaffolded, no actual profile sync
  - `calendar_service.py` (~700 lines) - Google/Microsoft calendar OAuth, no functional use case
  - `ats_service.py` (~900 lines) - ATS integration, unclear intent (ingestion already works)
  - `integration_routes.py` (~600 lines) - API routes for all above features
  - `integration_models.py` (copied) - DB models for above features (still in schema but unused)
- Commented out integration routes in `main.py` and `routes.py` - app no longer exposes these endpoints
- Created `later_features/README.md` documenting restoration criteria and process
- Created `docs/archive/root/SCOPE_CLEANUP.md` with impact analysis and recommendations
- **Recommendation**: Run tests to verify no breakage, consider DB migration to drop unused tables
- **Next**: Focus on MVP per `docs/OUTCOMES_PLAN.md` phases 1-3 (public search, student/early-career/professional outcomes)

### 2026-02-14
- (T-000c) Capability status reconciliation:
  - Extraction from job ads: implemented with deterministic + SkillNER-assisted extraction and evidence/confidence persistence (`extractors.py`, `skills.py`, `skillner_adapter.py`, `post_ingestion_processing_service.py`, `JobEntities`).
  - Ranking/matching: partially implemented (embeddings + heuristic weighted scoring and semantic similarity are in place; learned ranking/classification remains pending).
  - Content generation + RAG: not implemented as a production grounded pipeline; current career tools service is prompt/mock-oriented and lacks retrieval-grounded generation and citation guardrails.
- Updated task states accordingly:
  - `T-200` moved to partial (`[/]`) with hardening subtask `T-209`.
  - `T-300` and `T-303` moved to partial (`[/]`) with ranking gap task `T-306`.
  - Added new section `3.1 Content Generation + RAG` (`T-800` to `T-805`) to track delivery explicitly.
- (T-632) Fixed incremental embeddings batch pagination to avoid skipping rows when processing in small batches; removed OFFSET-based paging because the pending set shrinks as embeddings are inserted. Added regression test `test_batching_does_not_skip_pending_rows`.
- (T-740) Built a runnable incremental pipeline for scheduled scraping + processing:
  - New orchestrator: `backend/app/services/pipeline_service.py` (ingest-incremental -> scrape sites -> deterministic post-process -> dedupe -> embed -> analytics).
  - New Celery task: `backend/app/tasks/pipeline_tasks.py` (+ Redis lock `backend/app/core/locks.py`); scheduled in `backend/app/core/celery_app.py` but guarded by `ENABLE_CELERY_PIPELINE=true`.
  - Enhanced HTML SiteSpider scraper to support `max_pages`/DB-mode overrides + return inserted counts (`backend/app/scrapers/scraper.py`, `backend/app/scrapers/main.py`).
  - Updated systemd template to call the unified pipeline command (`deploy/systemd/nextstep-pipeline.service`).
- (FIX) Skill extraction: keep deterministic patterns enabled even when `SKILL_EXTRACTOR_MODE=skillner` so common skills (e.g., Excel) backstop SkillNER misses.
- Tests run:
  - `backend/venv3.11/bin/ruff check .` (pass, local)
  - `backend/venv3.11/bin/ruff format --check .` (pass, local)
  - `backend/venv3.11/bin/pytest -q` (pass; 161 passed, 1 skipped)

### 2026-02-10
- (GOV) Added deterministic post-ingestion processing for `gov_careers` (persist title_norm, skills + evidence, education/experience/seniority/tasks, and `quality_score`) and admin endpoints to run it and inspect coverage (`/api/admin/government/process`, `/api/admin/government/quality`).
- (T-610) Generalized post-ingestion processing to all sources with global visibility endpoints (`/api/admin/process`, `/api/admin/quality`) via `backend/app/services/post_ingestion_processing_service.py`. Government processing now wraps the unified processor.
- (GOV) Improved skill extraction fallback: when SkillNER is enabled but unavailable, fall back to deterministic pattern extraction so quality/coverage stays observable.
- (T-611) Tightened SkillNER skills output by filtering known-noise skills (denylist) and applying a higher minimum confidence threshold for `skillner_ngram` matches (`SKILLNER_NGRAM_MIN_CONFIDENCE`, default `0.82`).
- (T-620) Phase 1 (O0/P0): public search now returns title clusters + companies hiring aggregates, and `/r/apply/{job_id}` logs + redirects to `application_url` with fallback to `source_url`/`url`. Added canonical URL fields (`source_url`, `application_url`) to `JobPost` and backfilled from `url`.
- (T-620) Stabilized SkillNER alias normalization across environments by mapping common variants (e.g. `python (programming language)`, `sql (programming language)`) to canonical skills.
- (T-621) Government ingestion hardening: normalize `www.` URL variants into the same `url_hash`, filter obvious non-job documents/notices (tenders/memoranda/downloads), and automatically run deterministic post-processing after government ingestion (admin endpoint + Celery task).
- (T-622) Fix Postgres skill upsert integrity: ensure `skill.aliases` is set on insert (raw SQL upsert) and add Alembic migration to set a server default for `skill.aliases` to avoid NOT NULL violations during processing.
- (T-623) Fix post-ingestion processing crash on long titles by clamping `TitleNorm.family`/`canonical_title` to schema limits and adding regression coverage.
- (T-624) Improve gov data quality observability: treat empty descriptions as missing in quality snapshots; set gov `description_raw` to NULL when empty; add stricter gov job-page filter so non-job “opportunities/news” pages are skipped.
- (T-625) Add `job_post.is_active` quarantine flag; exclude inactive jobs from public search; add admin endpoint to quarantine obvious gov non-job pages and a regression test for quarantine behavior.
- (T-626) Fix `/api/search` 500 caused by `JobEntities.skills` storing dict payloads; make `generate_match_explanation()` robust to list[dict]/list[str] skills and add regression tests.
- Tests run:
  - `backend/venv3.11/bin/ruff check .` (pass)
  - `backend/venv3.11/bin/ruff format --check .` (pass)
  - `backend/venv3.11/bin/ruff format backend` (pass)
  - `backend/venv3.11/bin/ruff check backend` (pass)
  - `.venv/bin/python -m pytest -q` (pass; 128 passed, 1 skipped)
  - `.venv/bin/pytest -q backend/tests/test_search_match_explanation_skills_shape.py` (pass; 2 passed)
  - `.venv/bin/pytest -q` (pass; 131 passed, 1 skipped)
  - `/home/nextstep.co.ke/.venv/bin/pytest -q` (pass, VPS; 131 passed, 1 skipped)
  - `.venv/bin/pytest -q` (pass; 133 passed, 1 skipped)

### 2026-02-09
- (T-403d) Added 42 dashboard/analytics endpoint tests covering all public analytics + admin routes (`backend/tests/test_dashboard_endpoints.py`).
- (T-601c) Implemented incremental dedup (`run_incremental_dedup`) and incremental embeddings (`run_incremental_embeddings`) with batch processing and state tracking via `JobDedupeMap`/`JobEmbedding`. Added 10 tests.
- (T-603a/b) Created regression fixture dataset (`data/samples/regression_jobs.json`, 5 jobs) and 34 regression tests for title normalization, seniority classification, experience extraction, education extraction, salary parsing, skill extraction, and determinism.
- (T-731) Created systemd service/timer templates for API, pipeline (6-hourly), and drift checks (daily) in `deploy/systemd/`.
- (T-732) Built Postgres-friendly upsert helpers (`backend/app/db/upsert.py`) with SQLite ORM fallback. 11 tests.
- Updated CLI (`backend/cli.py`): added `dedupe` command, replaced external `embed` script with incremental `run_incremental_embeddings`, wired ProcessingLog for both.
- (T-901) Fixed repo-wide `ruff` failures in scripts/scraper (E402/F401/E401/F541 etc.) and reformatted scripts.
- (T-902) Implemented browser cookie auth flow (set/refresh/logout via cookies) and added Twilio webhook signature validation toggles to satisfy security tests.
- (T-902) Hardened SkillNER evidence extraction against out-of-range node ids to prevent nondeterministic crashes in regression tests.
- (OPS) VPS deployment: pulled `main` and restarted `nextstep-backend.service`. Updated OpenLiteSpeed vhost to proxy `/health` to the backend (`/usr/local/lsws/conf/vhosts/nextstep.co.ke/vhost.conf`, backup: `vhost.conf.bak-20260209`) and restarted `lshttpd` to satisfy external health checks.
- Tests run:
  - `.venv/bin/ruff check backend` (pass)
  - `.venv/bin/ruff format backend --check` (pass)
  - `.venv/bin/pytest backend/tests/` (99 passed)
  - `backend/venv3.11/bin/ruff check .` (pass, local)
  - `backend/venv3.11/bin/ruff format --check .` (pass, local)
  - `/home/nextstep.co.ke/.venv/bin/ruff check .` (pass, VPS)
  - `/home/nextstep.co.ke/.venv/bin/ruff format --check .` (pass, VPS)
  - `/home/nextstep.co.ke/.venv/bin/pytest -q` (pass, VPS; 122 passed, 1 skipped)

### 2026-02-07
- (T-306h) Completed integration tests for ranking system:
  - Created `backend/tests/test_ranking_integration.py` with 5 end-to-end integration tests.
  - Fixed test schema mismatches (User.full_name, JobPost.url, UserAnalytics.event_data JSON structure).
  - Fixed tuple return type handling from collect_training_data and train_ranking_model APIs.
  - All ranking tests now passing: 11 unit tests (test_ranking.py) + 5 unit tests (test_ranking_trainer.py) + 5 integration tests (test_ranking_integration.py) = 21 total.
  - Full backend test suite verified: 142 tests passing with no regressions.
  - Status: PRODUCTION — Ranking system fully integrated and verified with search, CLI, and admin APIs.
- Tests run:
  - `backend/venv3.11/bin/pytest tests/test_ranking_integration.py -v` (5 passed)
  - `backend/venv3.11/bin/pytest tests/ -v --tb=short` (142 passed, 7 warnings)

### 2026-01-26
- Added SkillNER-backed skill extraction adapter with local data files and custom mapping expansion.
- Added mapping file and adapter integration in normalization pipeline; updated recommendations skill extraction.
- Added test coverage for pattern + custom skill extraction; set tests to run SkillNER and stubbed torch import to avoid aborts.
- Added SkillNER-style evidence extractors for education, experience, seniority, and task statements with new mappings and tests.
- Updated feature list + agents instructions for SkillNER config and data paths.
- Tests run:
  - `backend/venv3.11/bin/ruff check backend` (pass)
  - `backend/venv3.11/bin/ruff format backend` (pass)
  - `backend/venv3.11/bin/ruff check backend conftest.py` (pass)
  - `backend/venv3.11/bin/pytest` (pass; warnings for skipped async tests, return-value tests, and SkillNER similarity warnings)
  - `backend/venv3.11/bin/pytest` (pass; 22 passed, 16 skipped, 24 warnings)

### 2026-01-25
- (T-000-SCAN) Initial baseline scan completed.
- (T-010-PLAN) Integrated ML/DB production transition plan into control plane.
- (T-100/T-710) Initialized Alembic and implemented production schema baseline.
- Enhanced migration with Postgres extensions (pgvector/pg_trgm/unaccent) and HNSW indexes.
- Implemented high-precision normalization for companies, locations, salaries, and dates.
- Built deduplication engine using MinHash/LSH with datasketch.
- Implemented advanced extractors for education, experience, and seniority.
- Generated full baseline artifacts (500 jobs) with `e5-small-v2` embeddings and SHA256 checksums.
- Verified 17 tests passing in `backend/` and added normalization/extraction validation scripts.
- (T-400/T-600) Implemented end-to-end integration:
  - Refactored `search.py` and `recommend.py` for `pgvector` compatibility and semantic explanations.
  - Implemented `analytics.py` service for skill trends and role evolution.
  - Built `backend/cli.py` orchestration tool for simplified ingestion/processing/analytics.
  - Verified end-to-end flow with a 500-job local smoke test.
- (T-403/T-500/T-600) Scoped analytics dashboards, signals, and hardening work with file touchpoints.
- (T-403/T-500/T-600) Implemented analytics read endpoints, tender/task signals scaffolding, and incremental/drift wiring.
- (BLOCKED) ruff check backend failed with pre-existing lint violations (E402/F401/E712/F541 etc.); next: decide whether to run repo-wide fixes or scope lint to touched files.
- (BLOCKED) pytest backend aborted importing torch during `backend/scripts/smoke_test.py::test_search_function`; next: isolate torch import or skip embedding-dependent smoke test in CI.

### 2026-02-15 (T-741: Add Telegram + Opportunity Aggregator Sources)
- Added Telegram ingestion connector (`backend/app/ingestion/connectors/telegram.py`) with bounded payload storage + incremental/backfill cursors stored in `ingestion_state.meta_json`.
- Added helper script to generate Telethon `StringSession` for non-interactive server ingestion (`backend/scripts/telegram_create_session.py`).
- Added two HTML opportunity aggregators plus Telegram channel to `backend/app/ingestion/sources.yaml`.
- Updated `gov_careers` connector to support configurable `JobPost.source` attribution via `source:` in YAML (defaults remain unchanged for government).
- Added a one-shot runner script for periodic production ingestion + post-processing of `sources.yaml` (`backend/scripts/run_sources_ingestion.py`).
- Hardened the HTML ingestion connector with per-source HTTP settings (`timeout`/`timeout_s`, `retries`, `retry_backoff_s`, `user_agent`) and added retries for list/detail fetches (`backend/app/ingestion/connectors/gov_careers.py`).
- Updated Global South Opportunities seed URL to the dedicated listings page and set a longer timeout + retries (`backend/app/ingestion/sources.yaml`).
- Wired the new connector type into the ingestion runner (`backend/app/ingestion/runner.py`).
- Updated deployment docs with Telegram ingestion setup (`backend/DEPLOYMENT.md`).
- Verification:
  - `backend/venv3.11/bin/ruff check ...` (pass)
  - `backend/venv3.11/bin/ruff format ...` (pass)
  - `backend/venv3.11/bin/pytest -q` (217 passed, 1 skipped)

### 2026-02-15 (OPS-DEPLOY: Scraper Imports, Frontend API Base, Smoke Checks)
- Scrapers: switched `backend/app/scrapers/*` to relative imports so the scrapers package runs consistently whether invoked as a module or via the app (fixes `from scrapers...` import brittleness).
- Frontend: made `frontend/js/{main,dashboard-ui,admin}.js` derive `apiBase` from `window.location.origin` when not on localhost (prevents production pages accidentally targeting `http://localhost:8000/api`).
- Ops tool: refactored `scripts/repo_smoke_test.py` into side-effect-free operational smoke checks (argparse + env overrides) and removed `test_*` symbols so pytest doesn't treat it as a unit-test module.
- Verification:
  - `backend/venv3.11/bin/ruff check .` (pass)
  - `backend/venv3.11/bin/ruff format ...` (pass)
  - `backend/venv3.11/bin/pytest -q` (246 passed, 1 skipped)

### 2026-02-16 (OPS-DEPLOY: Ruff Format Consistency)
- Applied `ruff format` to newly added admin routes + migration + search service to satisfy `ruff format --check .` under `ruff==0.14.14` (matches `backend/requirements-dev.txt`).
- Verification:
  - `backend/venv3.11/bin/ruff format --check .` (pass)
  - `backend/venv3.11/bin/ruff check .` (pass)
  - `backend/venv3.11/bin/pytest -q` (246 passed, 1 skipped)

### 2026-02-16 (OPS-DEPLOY: Postgres Search Performance Fix)
- Root cause: `/api/search` Postgres queries were doing parallel seq scans + hash joins (slow 45-100s) due to broad `OR` predicates across `job_post` + `title_norm` columns.
- Fix: `backend/app/services/search.py` now uses a Postgres-safe title-focused predicate (`job_post.title_raw ILIKE ... OR job_post.title_norm_id IN (SELECT title_norm.id ...)`) and computes all facets from a bounded sample (single query + Python `Counter`s) to avoid repeated expensive GROUP BY scans.
- Also removed N+1 queries by prefetching `JobEntities` (and embeddings when enabled) with `IN (...)` queries per page.
- Verification:
  - `backend/venv3.11/bin/ruff format --check .` (pass)
  - `backend/venv3.11/bin/ruff check .` (pass)
  - `backend/venv3.11/bin/pytest -q` (246 passed, 1 skipped)

### 2026-02-16 (OPS-DEPLOY: Postgres Search Broad-Term Hotfix)
- Root cause: for broad terms like `remote`, the Postgres narrow-query path still included `description_raw ILIKE '%...%' ORDER BY first_seen DESC LIMIT ...`, which can devolve into multi-second trigram bitmap heap scans (high disk IO) even with `gin_trgm_ops` indexes.
- Fix: in `backend/app/services/search.py`, the Postgres narrow-query description/requirements branches now scan a bounded recent window ordered by `first_seen DESC` and filter it, which avoids full-corpus heap fetches while preserving “most-recent matches first” semantics.
- Also ensured Postgres probe + ID-collection queries include an `Organization` join so sector filters don’t create cartesian products.
- Verification:
  - `backend/venv3.11/bin/ruff format backend/app/services/search.py` (pass)
  - `backend/venv3.11/bin/ruff check backend/app/services/search.py` (pass)
  - `backend/venv3.11/bin/pytest -q` (246 passed, 1 skipped)

### 2026-02-16 (OPS-DEPLOY: Scraper OOM Hardening)
- Root cause: `nextstep-scrape.service` was OOM-killed (exit 137) when a scraper accumulated too much in-memory job content and then attempted large ORM flushes; the VPS only has ~4GB RAM.
- Fix: `backend/app/scrapers/scraper.py` now processes listings per page and inserts results in small batches instead of materializing the full `(title, url, content)` list in memory. Added:
  - `SCRAPER_WORKERS` (default 5), `SCRAPER_INSERT_BATCH_SIZE` (default 50), `SCRAPER_CONTENT_MAX_CHARS` (default 50000).
  - Link de-duplication across a run to avoid duplicate URL flush failures.
- Fix: `backend/app/scrapers/postgres_db.py` now de-dupes URLs within a batch and `expunge_all()` after commit/rollback to avoid unbounded session identity-map growth across many inserts.
- Verification:
  - `backend/venv3.11/bin/ruff format backend/app/scrapers/scraper.py backend/app/scrapers/postgres_db.py` (pass)
  - `backend/venv3.11/bin/ruff check backend/app/scrapers/scraper.py backend/app/scrapers/postgres_db.py` (pass)
  - `backend/venv3.11/bin/pytest -q` (246 passed, 1 skipped)

### 2026-03-23 (T-DS-914/915/918: Evaluation Harness + Quality Dashboard)
- Added `backend/app/services/evaluation_service.py` to compute:
  - offline search effectiveness metrics from `SearchServingLog` + `UserAnalytics` apply outcomes
  - offline recommendation metrics from `UserJobRecommendation` + clicked/saved/applied outcomes
  - held-out ranking quality metrics over logged sessions
  - intelligence quality dashboard payload combining baseline health and market metadata
- Added new intelligence endpoints:
  - `GET /api/intelligence/evaluation/search`
  - `GET /api/intelligence/evaluation/recommendations`
  - `GET /api/intelligence/evaluation/ranking-quality`
  - `GET /api/intelligence/quality-dashboard`
- Added focused coverage in `backend/tests/test_evaluation_service.py`.
- Verification:
  - `backend/venv3.11/bin/ruff check backend/app/services/evaluation_service.py backend/app/api/intelligence_routes.py backend/tests/test_evaluation_service.py` (pass)
  - `backend/venv3.11/bin/ruff format --check backend/app/services/evaluation_service.py backend/app/api/intelligence_routes.py backend/tests/test_evaluation_service.py` (pass)
  - `python3 -m py_compile backend/app/services/evaluation_service.py backend/app/api/intelligence_routes.py backend/tests/test_evaluation_service.py` (pass)
  - `(BLOCKED) pytest not runnable locally: only `backend/venv3.11/bin/ruff` exists in the checked-in tool path, and system Python lacks both `pytest` and `sqlalchemy`; next: run `pytest` in CI/VPS or provision a full local venv.`

### 2026-01-25 (Prior Context)
- (agent instruction audit) Added compatibility instruction files and flagged `docs/archive/root/agent-work.md` as an archived snapshot.
- (local sqlite path) Switched local SQLite storage to `backend/var/nextstep.sqlite` and ensured the dev script prepares the directory; updated local env and docs to match.
- (env quoting) Quoted `.env` values that contain spaces so the dev script can `source` the file safely.

### 2026-01-18 (Prior Context)
- Added auth flows (email/password, Google OAuth, reset), introduced a search-first frontend with account UI, and wired government ingestion + monitoring. Cleaned extra virtual environments and consolidated documentation into `docs/` with new `features.md`, `userjourney.md`, and `changemap.md`.
- Added a helper script to start backend + frontend locally with the `.env` file.
- Fixed auth UI visibility and added token validation on load to prevent mixed signed-in/out states.
- Reworked the database session wrapper to support both sync API usage and async test helpers.
- Added admin KPI endpoints with access control plus new admin/user dashboard pages and navigation links.
- Pinned bcrypt to a compatible version for passlib.
- Made phone fields optional in auth response models.
- Added post-auth redirects to user dashboard or admin console.
- Added clearer login links and host-mismatch messaging for dashboard/admin gates; bound frontend server to 127.0.0.1 in dev script.
- Improved dashboard/admin gate messaging for missing session, expired token, or API offline.
- Added explicit "Signed in as" labels in dashboard and admin headers.
- Stored JWT `sub` as string and parsed it back to int on lookup.
- Added sign-out buttons to user and admin dashboards.
- Prevented admin gate overlay when admin session is valid but data fetch fails.
- Improved government scraper link detection, added PDF text extraction, and fallback capture for list pages.
- Added a script to remove government sources returning 404/410.
- Expanded recommendation scoring with keyword, location, and recency signals and removed stale recs before storing.

## Phase-1 Views Implementation — Admin Restructure & Dashboard Cleanup

### T-UI-200 Admin HTML restructure — DONE
- Replaced entire admin body with 9 properly separated `<div class="admin-section">` wrappers.
- Old: section IDs misaligned (dedupSection inside taxonomySection, moderationSection wrapping education mappings).
- New sections: dashboardSection, sourcesSection, runsSection, dedupSection (NEW), taxonomySection, moderationSection (NEW), analyticsSection, usersSection, auditSection (NEW).
- Each section has `<h2 class="section-heading">` headers.

### T-UI-210 Dedup Review section — DONE
- New HTML section with candidates list (`#dedupCandidatesList`), merge/dismiss action buttons, dedup stats (total/merged/dismissed/pending).
- admin.js: `renderDedupCandidates()`, `updateDedupStats()` helpers, element refs wired.

### T-UI-220 Moderation Queue section — DONE
- New HTML section with status filter select (pending/approved/rejected/all), flagged listings queue, moderation stats, government source quality controls (quality/process/quarantine buttons).
- admin.js: `renderModerationQueue()`, `updateModerationStats()`, `wireGovControls()` — government buttons call existing `/admin/government/{quality,process,quarantine}` endpoints.

### T-UI-230 Audit Logs section — DONE
- New HTML section with action filter select, admin actions table (timestamp/admin/action/target/details), system events list.
- admin.js: `renderAuditLog()`, `renderSystemEvents()` helpers.

### T-UI-240 Dashboard inline style cleanup — DONE
- Replaced all inline `style=` attributes in dashboard.html with CSS classes.
- Beta progress panel: `.beta-progress-panel`, `.beta-hero`, `.beta-hero-title`, `.beta-hero-sub`, `.beta-hero-countdown`, `.beta-days`, `.beta-days-label`, `.beta-kpis`, `.beta-reward`.
- Quick actions: `.quick-actions-grid`, `.quick-action-card`, `.quick-action-icon`, `.quick-action-title`, `.quick-action-desc`.
- Career momentum: `.momentum-panel`, `.momentum-body`, `.momentum-chart`, `.momentum-axis`.
- Placeholders: `.panel-placeholder`.

### T-UI-250 CSS for new components — DONE
Added to `main.css`:
- Admin sections: `.admin-section`, `.section-heading`.
- Compact stats: `.kpi-mini-grid`, `.kpi-mini`, `.kpi-mini-value`, `.kpi-mini-label`.
- Action rows: `.dedup-actions`, `.admin-btn-row` with hover states.
- Filters: `.moderation-filter`, `.audit-filter` select styling.
- Admin table: `.admin-table` with hover row highlight.
- All dashboard panel classes (beta, quick actions, momentum, placeholder).

### Verification
- `pytest backend/tests/ -q --tb=short` → **209 passed, 8 warnings** (60s).
- Zero inline `style=` remaining in dashboard.html.
- All new admin sections render with proper CSS classes.

## T-OPS-DEPLOY NextStep VPS user + public routing fix — DONE

### What changed
- Updated committed deployment defaults and committed systemd unit templates to use `nexts9742` for both user and group.
- Rebuilt the production Python environment at `/home/nextstep.co.ke/.venv` on the VPS.
- Repaired live Next Step systemd services to run as `nexts9742` and bind the backend to `127.0.0.1:8010`.
- Updated the Next Step OpenLiteSpeed vhost so:
  - `docRoot` points to `/home/nextstep.co.ke/public_html/frontend`
  - `/api/`, `/r/`, `/health`, and `/health/detailed` proxy to `127.0.0.1:8010`

### Verification
- `systemctl status nextstep-backend.service` → active
- `systemctl status nextstep-celery.service` → active
- `systemctl status nextstep-celery-beat.service` → active
- `curl http://127.0.0.1:8010/health` → `200`
- `curl http://127.0.0.1:8010/api/search?limit=1` → `200`
- `curl https://nextstep.co.ke/health` via local resolve → `200`
- `curl https://nextstep.co.ke/api/search?limit=1` via local resolve → `200`
- `curl https://nextstep.co.ke/` via local resolve → `200`

### Known follow-up
- Alembic has multiple heads and one pending branch currently fails with `DuplicateTable` for `search_serving_log`; deployment was left running because the app and existing schema objects are healthy.

## 8.1 Persona Coverage Audit & Prioritized Gap Backlog (2026-04-08)

### Current Coverage Snapshot
- Visitor / Guest: `80%`
- Registered Job Seeker: `68%`
- Returning User: `55%`
- Premium Career Planner / Career Switcher: `60%`
- Admin / Operator: `85%`
- Employer / Recruiter: `10%`
- Overall against the current implemented user journeys: `71%`

### Highest-Priority Gaps
- [x] (T-UX-300) Fix guided-search auth/logging regression in `/api/search`
  - Make serve-time logging tolerate optional or partial authenticated-user objects.
  - Restore the failing guided-mode cases in `backend/tests/test_search_modes.py`.
- [x] (T-UX-301) Normalize `/api/search` payload semantics across backend, tests, and frontend
  - Canonicalized `/api/search` around `results`, kept `jobs` as a mirrored compatibility alias at the API boundary, and made fallback/suggestion payloads use the same dict shape.
  - Updated frontend search callers to consume `results` consistently instead of guessing between `results` and `jobs`.
- [x] (T-UX-310) Implement `GET /api/users/market-fit` or remove the live dashboard dependency until backed by real data
  - Added a real `/api/users/market-fit` response in `backend/app/api/user_routes.py` using the authenticated profile plus recent active jobs, with deterministic skill-gap aggregation that prefers normalized `job_skill` rows and falls back to text extraction.
- [x] (T-UX-311) Implement `GET /api/users/applications/by-stage` and align application update semantics
  - Added `/api/users/applications/by-stage` for the dashboard kanban and updated `PUT /api/users/applications/{id}` so dashboard `stage` payloads map cleanly onto stored `status` values without breaking existing callers.
- [x] (T-UX-312) Add dashboard boot-path integration tests
  - Added shipped-contract coverage in `backend/tests/test_dashboard_boot_integration.py` for the dashboard HTML/JS tab boot sequence plus the real route shapes used by `/api/auth/me`, `/api/auth/profile`, `/api/users/recommendations`, `/api/users/saved-jobs`, `/api/users/applications`, `/api/users/notifications`, `/api/users/market-fit`, and `/api/users/applications/by-stage`.
  - Fixed `/api/auth/me` so `last_login` is truly nullable in the response model, which the new boot-path test surfaced for first-session users.
- [x] (T-UX-320) Wire logged-in homepage search results to real seeker actions
  - Homepage search cards now expose authenticated `Save` and `Track` actions backed by the existing `/api/users/saved-jobs` and `/api/users/applications` routes, while keeping `Apply` as the real external action.
  - Cards preload saved/application state so logged-in users see accurate `Saved` / `Tracked` button states and inline action feedback.
- [x] (T-UX-321) Add end-to-end job-alerts UI or remove the implied promise from seeker-facing surfaces until it exists
  - Added a real seeker-facing alerts flow on the homepage: authenticated users can save the current search as an alert, review alerts in the account area, and delete alerts from the same UI.
  - Wired the new UI directly to the existing `/api/users/job-alerts` CRUD routes instead of leaving alerts as an implied capability.
- [T-UX-330](PLAN.md#search-data-and-model-quality) Expand premium pathways and skills-gap coverage beyond the narrow fixed role set
  - T-DS-924 supplied market-derived baselines. T-UX-330 tracks wider role coverage.
- [T-UX-340](PLAN.md#p2-later-work) Decide employer / recruiter scope explicitly
  - Either cut it from near-term product claims or ship a narrow MVP; current code coverage is minimal.

### Audit Notes
- Log 2026-04-08: persona coverage audit was based on shipped frontend pages, active API routes, backend service paths, and representative tests; admin/LMI is the strongest implemented surface, while employer/recruiter capability is largely still roadmap-only.
- Log 2026-04-08: `.pilot/tasks/` does not currently exist in this checkout, so the prioritized backlog was recorded in `changemap.md`, which is the repo's active task ledger in practice.
- Log 2026-04-08: completed `T-UX-300` by hardening `/api/search` so serve-time logging tolerates optional or partial authenticated-user objects and logs the actual search result list whether the payload uses `results` or `jobs`.
- Log 2026-04-08: completed `T-UX-301` by normalizing `/api/search` onto a canonical `results` array across service, route, tests, and frontend callers while preserving a mirrored `jobs` alias for compatibility; no-result suggestion responses now return the same dict shape instead of a bare list.
- Log 2026-04-08: completed `T-UX-320` by wiring logged-in homepage search cards to the real save/application endpoints, preloading saved/tracked state on render, and refreshing the saved-jobs account section after homepage saves.
- Log 2026-04-08: completed `T-UX-321` by adding a real homepage job-alert management surface in the account area plus a results-header “Save this search” entry point, backed directly by the existing job-alert CRUD routes.
- Log 2026-04-08: completed `T-UX-310` and `T-UX-311` by adding the missing dashboard-facing `/api/users/market-fit` and `/api/users/applications/by-stage` endpoints, grouping application statuses into the shipped kanban stages, and accepting dashboard `stage` updates on the existing application update route.
- Log 2026-04-08: completed `T-UX-312` by adding boot-path integration coverage against the shipped dashboard HTML/JS contract and the real backend route shapes it consumes; this also surfaced and fixed a nullable `last_login` response-model bug in `/api/auth/me`.
- Tests 2026-04-08: `backend/venv3.11/bin/ruff format backend/app/api/user_routes.py backend/tests/test_dashboard_user_routes.py`; `backend/venv3.11/bin/ruff check backend/app/api/user_routes.py backend/tests/test_dashboard_user_routes.py`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_user_routes.py backend/tests/test_user_activity.py backend/tests/test_dashboard_endpoints.py`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_subscription_paywall.py backend/tests/test_user_job_match_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py`
- Tests 2026-04-08: `backend/venv3.11/bin/ruff format backend/tests/test_dashboard_user_routes.py`; `backend/venv3.11/bin/ruff check backend/tests/test_dashboard_user_routes.py`; `node --check frontend/js/main.js`; `node --check frontend/js/api.js`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_user_routes.py backend/tests/test_dashboard_boot_integration.py` -> `10 passed`
- Tests 2026-04-08: `backend/venv3.11/bin/ruff format backend/tests/test_dashboard_user_routes.py`; `backend/venv3.11/bin/ruff check backend/tests/test_dashboard_user_routes.py`; `node --check frontend/js/main.js`; `node --check frontend/js/api.js`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_user_routes.py backend/tests/test_dashboard_boot_integration.py` -> `8 passed`
- Tests 2026-04-08: `backend/venv3.11/bin/ruff format backend/app/services/search.py backend/app/api/routes.py backend/tests/test_search_modes.py backend/tests/test_search_response_shape.py`; `backend/venv3.11/bin/ruff check backend/app/services/search.py backend/app/api/routes.py backend/tests/test_search_modes.py backend/tests/test_search_response_shape.py`; `node --check frontend/js/main.js`; `node --check frontend/js/api.js`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_search_modes.py backend/tests/test_search_response_shape.py backend/tests/test_search_data_quality.py backend/tests/test_assignment_quality_improvements.py` -> `16 passed`
- Tests 2026-04-08: `backend/venv3.11/bin/ruff format backend/app/api/auth_routes.py backend/tests/test_dashboard_boot_integration.py`; `backend/venv3.11/bin/ruff check backend/app/api/auth_routes.py backend/tests/test_dashboard_boot_integration.py`; `/home/nextstep.co.ke/.venv/bin/pytest -q backend/tests/test_dashboard_boot_integration.py backend/tests/test_dashboard_user_routes.py` -> `6 passed`

### Representative Validation
- Tests 2026-04-08: `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_guided_explore.py backend/tests/test_guided_advance.py backend/tests/test_skills_gap_scan_endpoint.py backend/tests/test_user_activity.py backend/tests/test_admin_processing_endpoints.py -q` -> `18 passed`
- Tests 2026-04-08: `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_search_data_quality.py backend/tests/test_skill_filtering.py backend/tests/test_search_match_explanation_skills_shape.py backend/tests/test_user_job_match_endpoint.py -q` -> `11 passed, 1 warning`
- Tests 2026-04-08: `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_search_modes.py -q` -> `4 passed`
- Tests 2026-04-08: `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_guided_explore.py backend/tests/test_guided_advance.py backend/tests/test_guided_match.py backend/tests/test_public_apply_redirect.py -q` -> `7 passed`
- Tests 2026-04-08: `/home/nextstep.co.ke/.venv/bin/pytest backend/tests/test_dashboard_endpoints.py backend/tests/test_career_pathways_endpoint.py backend/tests/test_subscription_paywall.py backend/tests/test_public_apply_redirect.py backend/tests/test_search_modes.py -q` -> `71 passed`

## T-MERGE Main Branch Consolidation (2026-04-25) — DONE

### What changed
- Merged all remote feature branches that were not yet in `main`:
  - `origin/feat/T-1A4-1A6-search-quality-signals`
  - `origin/feat/T-DS-923-924-representativeness-market-baselines`
  - `origin/feat/T-DS-930-934-candidate-evidence-provenance`
  - `origin/feat/T-DS-940-945-skill-verification`
  - `origin/feat/T-1A12-seniority-rollout`
- Preserved the downloadable assignment/analysis outputs under `frontend/assets/analysis_outputs/`.
- Resolved merge conflicts in archived logo file modes, append-only handoff logs, analytics imports, and the public search response contract.
- Fixed post-merge regressions:
  - normalized dict-shaped `JobEntities.skills` values before skill trend aggregation
  - restored the missing `os` import for search confidence configuration
  - removed unused imports surfaced by Ruff
  - isolated the hash-fallback unit test from `NEXTSTEP_DISABLE_TRANSFORMERS` in the VPS environment

### Verification
- `backend/venv3.11/bin/ruff format --check .` -> `253 files already formatted`
- `backend/venv3.11/bin/ruff check .` -> `All checks passed`
- `/home/nextstep.co.ke/.venv/bin/pytest -q` -> `388 passed, 1 skipped, 7 warnings`
- Initial full pytest pass found 2 regressions; both were fixed and verified with focused tests before the clean full rerun.

### Notes
- Merge work was performed in `/tmp/nextstep-main-clean` to avoid touching the dirty `/home/nextstep.co.ke/public_html` feature worktree.
- `.pilot/tasks/` is absent in this checkout, so status was recorded in `changemap.md` and handoff files.

## PIPE-01 — Pipeline locking, audit run IDs, and unique embeddings (2026-12-20)

- Branch: `feat/PIPE-01-pipeline-lock-idempotency`
- Status: DONE (tests pass, committed and pushed on feature branch; not deployed)
- `run_incremental_pipeline()` now takes a non-blocking `fcntl.flock` lock on `/tmp/nextstep-pipeline.lock` (override with `NEXTSTEP_PIPELINE_LOCK_PATH`). A concurrent CLI/systemd invocation returns `status=skipped`, `reason=skipped_lock_held`, and the CLI exits 0. `PipelineOptions.lock_path` allows isolated tests.
- Pipeline `processing_log` rows are created at start and updated after every stage with a top-level `run_id`, per-stage `run_id`/`stage`/`status`, and final status. `processing_log_service` now accepts an optional `run_id` on sync and async log/update helpers.
- `job_embeddings` has a model-level unique index on `(job_id, model_name)` plus a `model_name` index. Migration `a8b9c0d1e2f3` merges Alembic heads `f6a7b8c9d0e1` and `7e3a2b1c8d5f`, deduplicates existing rows keeping the highest id, creates both indexes, and reverses cleanly. Incremental embedding writes use dialect upsert/on-conflict-do-nothing so concurrent refreshes cannot create duplicates or fail a batch.
- Docs updated: `docs/deployment.md` notes the pipeline lock; `docs/runbook.md` documents the lock and run/stage audit fields.
- Verification:
  - `ruff check backend` -> All checks passed
  - `ruff format --check backend` -> 252 files already formatted
  - `DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q` -> 535 passed
  - Migration round-trip on SQLite via `backend/tests/test_job_embedding_migration.py` -> pass (dedupe, unique index rejection, downgrade, re-upgrade)
  - Migration round-trip on a temporary PostgreSQL 16 cluster simulating production (`alembic_version` at `e5f6a7b8c9d0` + `7e3a2b1c8d5f` with existing `payment_orders`): upgrade ran `f6a7b8c9d0e1` skip then merge `a8b9c0d1e2f3`, deduplicated duplicate rows, rejected duplicate insert, downgrade/re-upgrade -> pass
- Deployment note: production venv still lacks `alembic` (AUD-21); install/migration remains an owner-approved deploy step (PIPE-05). After merge/pull run `alembic -c alembic.ini upgrade head` before restarting timers.
- Next: PIPE-02 (fix incremental dedupe pagination and scalability).
## PIPE-02 — Incremental dedupe pagination, persisted signatures, duplicate policy (2026-12-20)

- Branch: `feat/PIPE-02-dedupe-scalability` (stacked on `feat/PIPE-01-pipeline-lock-idempotency`)
- Status: DONE (tests pass, committed and pushed on feature branch; not deployed)
- `run_incremental_dedup()` now processes pending jobs with keyset pagination on `JobPost.id` bounded by a snapshot max id, so a backlog larger than `batch_size` is never skipped (1000 jobs / batch 200 -> 1000 processed; rerun processes 0).
- MinHash signatures (128 permutations, little-endian uint64 bytes) are persisted in `job_dedupe_map.minhash_signature`; baseline runs load stored signatures without re-reading/re-hashing descriptions and backfill legacy rows once. Migration `b9c0d1e2f3a4` adds the nullable column (idempotent upgrade, reversible downgrade, SQLite round-trip tested).
- Duplicate resolution policy added: `flag` (default, duplicates recorded `pending` for admin review) and `auto_merge` (`NEXTSTEP_DEDUPE_POLICY=auto_merge`; exact/high-confidence duplicates at or above `NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD`, default 0.95, are recorded `merged` and the duplicate job is deactivated; weaker matches stay pending). Eligible pre-existing `pending` rows are resolved on each run under `auto_merge`. Optional `NEXTSTEP_DEDUPE_BASELINE_LIMIT` caps recent baseline jobs in LSH. Pipeline options pass policy/threshold/limit through.
- Benchmark on a temporary SQLite corpus (2,988 baseline jobs + 1,000-job backlog including 200 duplicates, batch 200): backlog run 16.34s with 2,988 signatures reused (0 recomputed), rerun 0.02s, 3,988 rows -> within the 5-minute budget.
- Docs updated: `docs/deployment.md`, `docs/runbook.md`, `.env.example`.
- Verification:
  - `ruff check backend` -> All checks passed
  - `ruff format --check backend` -> 254 files already formatted
  - `DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q` -> 544 passed
  - Targeted dedupe/migration/pipeline tests -> 34 passed
  - Benchmark above -> 16.34s backlog run, 0 skipped
- Next: PIPE-03 (correct stage/source failure semantics).

## PIPE-03 — Stage and source failure semantics (2026-12-20)

- Branch: `feat/PIPE-03-failure-semantics` (stacked on `feat/PIPE-02-dedupe-scalability`)
- Status: DONE (tests pass, committed and pushed on feature branch; not deployed)
- Added ingestion telemetry (`app/ingestion/telemetry.py`) and rewrote `run_sources()`/`run_incremental_sources()` to return a structured report with per-source status, inserted count, duration, pages, requests, HTTP status/errors, and error message. Connectors (Greenhouse, Lever, RSS, tender RSS, gov_careers, document fetch) now check/record HTTP statuses and fail on HTTP errors instead of silently returning empty results. Failed sources roll back and update `IngestionState` without stopping later sources.
- `scrape_site()`/`SiteSpider.run()`/`scrape_all_sites()` now report per-site/page/detail failures, duration, pages, and HTTP status. Partial detail/page failures (e.g. 429) mark the site `degraded` and are visible in results; all-site failure is `error`; aggregate status is `success`/`degraded`/`error`.
- Pipeline stages mirror source/scraper status; overall status becomes `error` on any error and `degraded` on partial failures. Later stages still run after a failed/degraded stage for auditability; strict mode fails on `error` and optional `strict_degraded=True` fails on `degraded`. Source/scraper reports are stored in `ProcessingLog` step details. Admin ingestion routes, CLI ingestion commands, Celery gov task, and ingestion script now log/return detailed reports.
- `process_job_posts()` processes each job inside a savepoint with `upsert_skill(..., commit=False)` (default `commit=True` preserved), flushes per job, records `failed`/`failures`, clears caches after rollback, and returns `degraded` on partial failure or `error` when all rows fail, without discarding healthy rows.
- Tests added in `backend/tests/test_source_failure_semantics.py`: partial/all source failure reports, HTTP 429 capture, scraper detail/listing 429 degradation, pipeline strict logging, later-stage execution on degraded failures, `strict_degraded`, 2,000-job malformed-row isolation (1,999 committed), and all-failed process status.
- Docs updated: `docs/deployment.md`, `docs/runbook.md`.
- Verification:
  - `ruff check backend` -> All checks passed
  - `ruff format --check backend` -> formatted
  - `DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q` -> 553 passed
  - `backend/tests/test_source_failure_semantics.py` -> 9 passed
- Next: PIPE-04 (complete scheduling and stage coverage).

## GOV-01 Government Ingestion Quality (2026-12-21) — DONE

### What changed
- Added shared `backend/app/ingestion/gov_quality.py` URL/content quality rules: canonical URLs and dedupe keys, private-IP/DNS/SSRF checks, official-host checks, auth/social/listing/spam/generic-title detection, non-job document signals, and real job-advert signal validation.
- Hardened `backend/app/ingestion/connectors/gov_careers.py`: safe retrying fetches with per-source stats, host restriction for `gov_careers`, URL canonicalization, DOCX/PDF text extraction, application-link discovery, and removal of the listing-page fallback so seeds/listings are never stored as jobs.
- Updated `backend/app/ingestion/runner.py`: only Active/Verified sources run; records `success`/`incremental`, `degraded`, or `error` plus per-source stats in `IngestionState.meta_json["last_run"]`; rolls back on exceptions.
- Rewrote `backend/app/services/gov_quarantine_service.py`: hard violations are removed regardless of quality score; soft content failures only when quality is missing or below the threshold; supports dry-run and canonical duplicate grouping.
- Expanded `backend/app/ingestion/government_sources.yaml` with 82 live-verified SAGA/parastatal careers sources (117 Active/Verified sources, 450 URLs total) and removed 5 private-company entries from the government list (Safaricom, KCB, Equity, Kenya Airways, Nation Media).
- Added regression tests in `test_gov_careers_quality_gates.py`, `test_gov_ingestion_runner.py`, and `test_gov_quarantine_service.py`.

### Verification
- `/tmp/ns-dev/bin/ruff format --check` and `/tmp/ns-dev/bin/ruff check` on changed files -> clean.
- `DATABASE_URL=sqlite:// /tmp/ns-dev/bin/pytest -q backend/tests/test_gov_careers_quality_gates.py backend/tests/test_gov_ingestion_runner.py backend/tests/test_gov_quarantine_service.py backend/tests/test_gov_processing_service.py backend/tests/test_pipeline_service.py` -> `26 passed`.
- Production dry-run (`quarantine_government_nonjobs(..., dry_run=True)` on `nextstep_lmi`): scanned 1,304 active `gov_careers` rows; 1,166 would be quarantined, 138 remain; reasons: non_job_document 372, non_job_signal 273, listing_page 195, duplicate_url 131, no_job_signals 129, generic_title 48, social_or_share 11, auth_page 4, spam_content 2, unsafe_url 1; soft_skipped_high_quality 1. Production DB was not modified.

### Notes
- Applying the production quarantine and deploying/merging this branch require owner approval. Production dry-run samples were reviewed; obvious job adverts (e.g. KNBS vacancy adverts) are retained while Hansard/order papers, tender/procurement PDFs, auth/share URLs, and duplicate URL variants are flagged.
- The live pipeline timer still runs `--no-ingest --no-embed`; government ingestion is not scheduled by the active timer.

## PAY-01 Pesapal API 3.0 checkout (2026-12-21) — CODE COMPLETE, NOT DEPLOYED

### What changed
- Added `backend/app/services/pesapal_service.py` (auth token cache, IPN lookup/registration cache, SubmitOrderRequest, GetTransactionStatus, pending-payment handling).
- `backend/app/services/subscription_service.py`: `pesapal` provider now creates a pending order, submits to Pesapal, stores `order_tracking_id`, and returns the real `redirect_url`; failures mark the order `failed` (502) and missing config returns 503.
- `backend/app/api/payment_routes.py`: `GET|POST /api/payments/webhooks/pesapal` IPN handler and `GET /api/payments/pesapal/status` callback verification; both verify via GetTransactionStatus and reuse AUD-08 `fulfil_order`.
- `backend/app/api/user_routes.py`: checkout endpoint is sync (`def`) so the sync Pesapal HTTP call runs in FastAPI's threadpool.
- `backend/app/core/config.py` and `.env.example`: `PESAPAL_*` settings.
- `frontend/payment-callback.html` plus default provider `pesapal` in `career-pathways.js` and `skills-gap-scan.js`.
- `docs/payments.md`: configuration, flow, endpoints, activation.
- `backend/tests/test_pesapal_payments.py`: checkout persistence, token/IPN caching, provider failure, IPN POST/GET, duplicate, pending/failed, amount mismatch, tracking/reference mismatch, status endpoint, frontend contract.

### Verification
- `DATABASE_URL=sqlite:// /tmp/ns-dev/bin/pytest -q backend/tests/test_pesapal_payments.py backend/tests/test_payment_webhooks.py backend/tests/test_subscription_paywall.py backend/tests/test_career_pathways_endpoint.py backend/tests/test_skills_gap_scan_endpoint.py` -> 47 passed.
- `ruff check` and `ruff format --check` clean on changed Python files; `node --check` clean on both edited JS files.
- Live Pesapal sandbox probe (demo Kenyan merchant): token, RegisterIPN, SubmitOrderRequest returned a redirect URL, GetTransactionStatus pending response parsed correctly.

### Activation
- Add `PESAPAL_ENV`, `PESAPAL_CONSUMER_KEY`, `PESAPAL_CONSUMER_SECRET` to `/home/nextstep.co.ke/.env`; merge/pull and restart `nextstep-backend.service`.
- `AUD-09` remains open for Stripe/M-Pesa real checkout and AUD-15 end-to-end browser journey.

## TODO-F02 — Complete profile editing fields and consistency (2026-12-27)

- Branch: `feat/TODO-F02-profile-completion` (stacked on `feat/TODO-F01-cv-upload-import` @ `de8819c`; worktree `/tmp/opencode/todo-f02-wt`; not merged or deployed).
- Added `backend/app/services/profile_fields.py`: shared validation/normalisation for phone (Kenyan formats saved as `+254...`), LinkedIn (must be `linkedin.com`) and portfolio URLs (http(s), valid host/port), canonical experience levels (`entry, junior, mid, senior, lead, executive, director`), deduplicated/bounded locations (max 10) and certifications (max 20), skills normalisation, and salary `{min,max,currency}` (KES/USD, max >= min, empty clears). `validate_profile_update` raises `ProfileFieldError`, which `PUT /api/auth/profile` turns into one clear 422 with nothing written.
- Extended `backend/app/api/auth_routes.py` `GET/PUT /api/auth/profile` to round-trip `phone`, `certifications`, multiple `preferred_locations`, `salary_expectations`, `portfolio_url`, canonical `experience_level`, and the existing fields; added nullable `UserProfile.certifications` in `backend/app/db/models.py` and Alembic revision `e7f8a9b0c1d2` (skips when table/column absent; downgrade guarded).
- Completeness now counts 12 fields (adds certifications and LinkedIn-or-portfolio presence), rounded to one decimal; `test_auth_cookies.py` expectation updated.
- Added grounded suggestions service `backend/app/services/profile_suggestions.py` and signed-in `GET /api/users/profile-suggestions?q=` in `backend/app/api/user_routes.py`: counts active postings from the last 60 days for roles, in-demand skills not in the profile, locations, opportunities this week and for the profile role, and a salary band only when stored rows back the role (never heuristic/global). Each item includes count, low-confidence flag under 3, and notes with sample size; no personal data returned.
- Dashboard Profile form (`frontend/dashboard.html`, `frontend/js/dashboard-ui.js`) exposes all fields, canonical experience options, suggestions panel with clickable chips (delegated handlers, DOM `textContent` only, no inline `onclick`), clear save errors and refetch after save. CV import preview shows the same suggestion chips and canonical experience options. `seeker_flows.cjs` and `seeker_browser.py` updated for `profileLocations`.
- Tests added in `backend/tests/test_profile_completion.py` (30 tests): phone/URL/experience/location/certification/salary validation, canonical option contract, full round-trip and clearing, atomic 422 errors, auth/owner isolation, completeness, grounded suggestion counts/window/low confidence, salary gating, empty states, privacy, DOM-only chips and form field contract.
- Docs updated: `docs/feature-todo.md`, `docs/feature-review.md`, `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`, `PLAN.md`, `.pilot/tasks/TODO-F02.json`.
- Checks: `ruff check backend` pass; `ruff format --check backend` pass (321 files); `node backend/tests/seeker_flows.cjs` pass; `node --check frontend/js/dashboard-ui.js` pass; targeted suites (profile_completion, auth_cookies, migration_chain, cv_import, dashboard_user_routes, dashboard_boot_integration, frontend_audit_fixes) pass; full backend suite `945 passed in 1405.99s`.
- Status: DONE on branch (local). Deploy note: run `alembic -c backend/alembic.ini upgrade heads` before restarting the backend; startup `create_all` does not add columns to existing tables. Limits: suggestions are counts, not predictions; the endpoint accepts `q` but the form has no typeahead yet; suggestions are not in the Market tab.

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
## PIPE-05 — Migration chain hygiene, startup schema, runtime checks (2026-12-20)

- Branch: `feat/PIPE-05-migration-runtime` (stacked on `feat/PIPE-03-failure-semantics`)
- Status: DONE on branch (tests pass, committed and pushed; not deployed — production install/migration needs owner approval)
- Alembic chain now upgrades/downgrades cleanly head <-> base on SQLite and PostgreSQL 16 from a fresh database. SQLite compatibility patches: batch alter for `user_analytics`/`skill.alias`/`job_dedupe_map`, portable JSON variant instead of Postgres JSONB in `a1b2c3d4e5f6`/`b2c3d4e5f6a7`/`c3d4e5f6a7b8`/`d4e5f6a7b8c9`, idempotent batch add/drop with named FKs. New `backend/tests/test_migration_chain.py` asserts one head (`b9c0d1e2f3a4`) and full fresh upgrade -> base -> upgrade round-trip.
- Production `init_db()` no longer calls `create_all` on non-SQLite databases by default (`NEXTSTEP_STARTUP_CREATE_ALL=1` is an explicit dev escape hatch); scraper Postgres/migration helpers no longer create schema at connect time. Schema evolution is Alembic-owned. `scripts/bootstrap_prod.sh` preflights runtime and runs `alembic upgrade heads`/`current`.
- Runtime reconciliation: `backend/requirements.txt` re-pinned to the observed 2026-12-20 production venv (48 runtime packages), test/lint tools moved to `backend/requirements-dev.txt`, optional integrations/visualizations moved to `backend/requirements-optional.txt`. New read-only preflight `backend/app/services/runtime_check.py` + `scripts/check_runtime.py` (`--json`) reports missing/drifted distributions and verifies Alembic imports and reports one head.
- Live scraper edits reviewed and committed: `jobwebkenya` listing selector scoped to job-detail hrefs; new `runinga` source (`verify_tls: true`, newline content separator); `SiteSpider` honors per-site `verify_tls`/`content_separator`. Tests in `backend/tests/test_scraper_live_config.py`.
- Known production gap: `/home/nextstep.co.ke/.venv` does not have `alembic` installed yet; production `alembic_version` still has two rows until owner-approved deploy runs `alembic upgrade heads`. `scripts/check_runtime.py` reports missing and cannot complete migration preflight there until approved.
- Verification:
  - `ruff check backend scripts/check_runtime.py` -> All checks passed; `ruff format --check backend scripts/check_runtime.py` -> clean
  - `DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q` -> 567 passed
  - Fresh SQLite chain round-trip (`test_migration_chain.py`) -> pass; PG 16 fresh upgrade/downgrade/upgrade round-trip -> pass
  - `PYTHONPATH=/tmp/opencode/alembic-deps <prod-python> scripts/check_runtime.py` -> PASS (48 requirements checked, single head b9c0d1e2f3a4)
- Next: PIPE-04 scheduling/stage coverage (other active branch); then PIPE-06. Owner approval needed for production `alembic` install + migration run/deploy.

## EMB-01 — Canonical embedding identity and backfill (2026-12-22)

- Branch: `feat/EMB-01-canonical-embedding-identity` (stacked on `feat/PIPE-05-migration-runtime`)
- Status: DONE on branch (tests pass, committed and pushed; no production changes — migration/backfill need owner approval)
- Added `embedding_models` metadata table + migration `d5e6f7a8b9c0` seeded with canonical active model `e5-small-v2` v1 (`intfloat/e5-small-v2`, dimension 384). Partial unique index enforces one active model row; unique name index. Migration removes legacy `intfloat/e5-small-v2` rows from `job_embeddings` (documented as data cleanup not restored on downgrade).
- `get_active_embedding_model(db)` resolves the active model from DB metadata with algorithm-registry fallback. Search filters by active model name and validates vector dimension, returning explicit `embedding_model` metadata. Stray legacy model rows are never used.
- Embedding refresh now composes title + description text, limits to active jobs with usable descriptions, and returns remaining count; optional `max_jobs` cap supports bounded backfills.
- Added `backfill_canonical_embeddings()` and CLI `python -m cli backfill-embeddings` (dry-run default, `--apply`, `--limit`, `--batch-size`): ensures canonical metadata, deletes legacy alias rows, re-embeds active pending jobs under canonical id, reports before/after coverage. Helper `embedding_coverage()` reports usable active coverage and rows by model.
- Updated scripts `generate_embeddings.py` (canonical metadata id + HF model id split) and `load_baseline_to_sqlite.py` (maps legacy aliases to canonical, dedupes rows) so new artifacts do not reintroduce stray names.
- Production read-only baseline (2026-12-22): 2,930 active jobs, 2,801 with usable descriptions, 505 canonical active embeddings (18.0% coverage), 100 legacy `intfloat/e5-small-v2` rows on inactive/no-description jobs. 95% coverage target requires about 2,296 more canonical embeddings; run `backfill-embeddings --apply` only with owner approval.
- Tests added in `backend/tests/test_embedding_identity.py` (metadata fallback, unique active index, canonical ensure/re-activation, coverage counts, dry-run no mutation, apply cleanup/re-embed/idempotence, limit, search metadata + legacy ignore, migration round trip with single active index).
- Verification:
  - `ruff check backend scripts/...` -> All checks passed; `ruff format --check` -> clean
  - full backend test suite (`DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q`) -> 578 passed
  - SQLite full-chain + EMB-01 migration round-trip -> pass; temporary PostgreSQL 16 upgrade/downgrade/re-upgrade round-trip -> pass
- Next: deploy needs owner approval: run `alembic -c backend/alembic.ini upgrade heads`, install/use runtime with `alembic`, then `python -m cli backfill-embeddings --apply` after reviewing dry-run. EMB-02 (pgvector storage/index) follows.
### Source expansion (2026-12-22)
- Added 78 live-verified sources to `government_sources.yaml`: 7 missing counties (Kilifi, Marsabit, Uasin Gishu, Kericho, Siaya, Kisii, Nyamira) completing all 47 counties, Council of Governors careers, 21 public universities, 16 public agencies/institutions, 15 banks, and 18 large Kenyan companies.
- New banks/corporates keep `type: gov_careers` and default `gov_careers` job attribution with `group: bank` / `group: corporate` metadata; external ATS/application portals are declared in `allowed_hosts`.
- KCB Bank Kenya and Standard Group were added as `Unverified` placeholders because their official pages returned Cloudflare 403 during live checks; all other additions are `Verified (Active)`.
- `government_sources.yaml` now has 268 sources (141 national, 47 county, 47 county assembly, 15 bank, 18 corporate), 193 Active/Verified, 540 URLs.
- Verification: low-concurrency (4 workers) live URL checks; 26 focused gov/runner/quarantine/processing/pipeline tests passed; ruff clean.
## PIPE-04 — Scheduling, shared write locking, and stage coverage (2026-12-22)

- Branch: `feat/PIPE-04-scheduling-coverage` (stacked on `feat/PIPE-03-failure-semantics`)
- Status: DONE (tests pass, committed and pushed on feature branch; live timer install is a separate owner-approved step)
- Stage decision: the 6-hourly pipeline owns scrape + post-process + dedupe only (`--scrape --no-ingest --process --dedupe --no-embed --no-analytics --strict`), while dedicated timers own incremental ingestion (every 4h at 01/05/09/13/17/21 UTC), embeddings (every 30m at :15/:45 UTC), analytics (daily 02:00 UTC), ranking retraining (daily 03:00 UTC), and drift (daily 04:00 UTC). All units are defined in `deploy/systemd/` (`nextstep-backend`, pipeline, ingestion, embeddings, analytics, ranking-train, drift) and run via `scripts/run_scheduled_job.sh`.
- Shared write locking: `backend/app/core/locks.py` adds `lock_dir()` (`NEXTSTEP_LOCK_DIR`), `job_lock_path(job)`, `write_lock_path()` (`/tmp/nextstep-write.lock`, override `NEXTSTEP_WRITE_LOCK_PATH`), and `job_locks()` acquiring both the shared write lock and the per-job lock non-blockingly. `scripts/run_scheduled_job.sh` holds the shared lock across `exec` and exports `NEXTSTEP_WRITE_LOCK_HELD=1`; CLI jobs (`ingest`, `ingest-incremental`, `scrape-sites`, `post-process`, `dedupe`, `embed`, `analytics`, `data-quality-cycle`, `drift`, `train-ranking`) and pipeline runs use these locks, so overlapping scheduled/manual runs exit 0 with `skipped_lock_held` (pipeline returns `status=skipped`, `reason=skipped_lock_held`) and never write concurrently. Scheduled job units intentionally omit `PrivateTmp=yes` so all jobs share the same lock files.
- Installer: `scripts/install_systemd_units.sh` is an owner-approved/revertible reconciler that backs up existing `/etc/systemd/system/nextstep-*` units, renders repo paths/user/group, installs every unit from `deploy/systemd/`, fixes lock-file ownership for the scheduler user in the live unit dir, runs `daemon-reload`, enables/starts the six timers, and prints `systemctl list-timers --all`. Old stale `nextstep-api.service` was replaced by the live-aligned `nextstep-backend.service`.
- Ingestion interval gating: `run_sources()`/`run_incremental_sources()` accept `min_interval_seconds` (`--min-interval-seconds`, `NEXTSTEP_INGESTION_INTERVAL_SECONDS`, pipeline `--ingestion-interval-seconds`). A source whose `IngestionState.last_run_at` is newer than the interval is reported `status=skipped`, `reason=interval_not_elapsed` with `elapsed_seconds`/`remaining_seconds`, leaves its state untouched, and an all-skipped run returns `status=skipped`. The ingestion timer passes 10,800s against its 4h cadence.
- Embedding coverage: `run_incremental_embeddings()` now computes and returns `coverage` (`model`, `total_jobs`, `embedded_jobs`, `missing_jobs`, `jobs_with_text`, `jobs_without_text`, `coverage_pct`), logs an `Embedding coverage:` line on every run including no-op runs, and the embedding CLI prints coverage and stores it in the `embedding` `ProcessingLog`.
- Tests added in `backend/tests/test_scheduling_coverage.py` (8 tests): interval skip/rerun and env/partial-source skip, coverage reporting/logging incl. no-op + CLI, shared/per-job lock overlap, wrapped pipeline self-lock, systemd unit coverage/distinct schedules/installer render, and wrapper lock-conflict skip. Existing PIPE-03 pipeline mocks remain compatible.
- Docs updated: `docs/deployment.md`, `docs/runbook.md`, `.env.example`.
- Verification:
  - `ruff check backend` -> All checks passed
  - `ruff format --check backend` -> 257 files already formatted
  - targeted scheduling/source-failure/pipeline tests -> 21 passed
  - `DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q` (isolated `NEXTSTEP_LOCK_DIR`) -> 561 passed
- Deployment note (owner approval required, not performed): install/refresh live units and enable the six timers with `sudo scripts/install_systemd_units.sh`, verify with `systemctl list-timers --all 'nextstep-*'`, then smoke-check `systemctl status`/journal for each job. Live host still had only `nextstep-pipeline.timer` (with `PrivateTmp=yes`) as of PIPE-04. PIPE-01/PIPE-02 migrations remain pending owner-approved deploy.
- Next: PIPE-05 (migration and runtime hygiene).

## DS-09 / DS-11 / DS-12 — notebook eval hygiene, dbt grain, unified labels (2026-12-22)
- Branches (all committed locally; push blocked by missing SSH key `git@github.com: Permission denied (publickey)`):
  - `feat/DS-09-notebook-eval-hygiene` @ `d5fe253` — notebook now selects the best model by CV `best_score_` (`max(cv_scores, key=cv_scores.get)`), not the test table (`results_df.iloc[0]` removed). Added `backend/tests/test_ds09_notebook_eval_hygiene.py` (5 tests: CV selection, macro/per-class metrics, baselines, log1p-not-MinMaxScaler, train-only LabelBinarizer).
  - `feat/DS-11-dbt-grain-tests` @ `33e2ca2` — `postings_daily.sql` / `weekly_metrics.sql` defined with surrogate grain keys (`md5(concat_ws(...))`), `dbt/models/schema.yml` with `unique`/`not_null` on keys and grain columns (12 data tests). Verified with a temporary Postgres profile (`dbt test` -> 12/12 PASS); temp profile/DB/role cleaned up.
  - `feat/DS-12-unified-labels-admin-report` @ `3b3a34d` — notebook now declares the canonical 7-label `SENIORITY_LABELS` and maps its 4 legacy labels via `LEGACY_SENIORITY_MAP` (same aliases as `extractors.normalize_seniority_label`), asserting mapped values are a subset of the canonical set; added `backend/tests/test_ds12_unified_labels_admin_report.py` (3 tests: notebook labels == `SENIORITY_LABELS`, legacy mapping, metric registry exposes `trained_at`/`eval_metrics`/`drift`). `/api/intelligence/metric-registry` is admin-only (DS-14) and returns the stored training record.
- Verification (all green): `ruff check` / `ruff format --check` clean; `pytest backend/tests/test_ds07_notebook_split.py test_ds09_notebook_eval_hygiene.py test_ds12_unified_labels_admin_report.py` -> 10 passed; `dbt test` (temp Postgres) -> 12 passed.
- Push status: NOT pushed (SSH key unavailable). Local heads: DS-09 `d5fe253`, DS-11 `33e2ca2`, DS-12 `3b3a34d`.
- Next open: AUD-09 (Stripe `t=...,v1=...` signature + real checkout URLs), AUD-15 (E2E guest journey), then DS-05/DS-04 are already DONE per the plan log.

## AUD-09 (partial) — Stripe signature scheme (2026-12-22)
- Branch: `feat/AUD-09-stripe-signature-scheme` @ 1647825 (committed locally; push blocked).
- `backend/app/api/payment_routes.py`: replaced plain-HMAC Stripe verification with `_verify_stripe_signature` implementing Stripe's ``t=...,v1=...`` scheme (signs ``f"{timestamp}." + payload``, supports multiple v1 for rotation, rejects stale timestamps >300s and missing components). M-Pesa plain-HMAC path unchanged. Added `import time`.
- Tests: new `backend/tests/test_aud09_stripe_signature.py` (6 tests: valid signature, rotation/multiple v1, plain-HMAC rejection, wrong secret, stale timestamp, missing parts); updated `test_payment_webhooks.py` Stripe helper to sign `t=...,v1=...`. `test_payment_webhooks.py` + `test_aud09_stripe_signature.py`: 26 passed. ruff clean.
- Remaining AUD-09: real checkout URLs for Stripe/M-Pesa in provider test envs needs owner-provided credentials + live checkout endpoints (currently placeholders).

## SEO-01 — Meta tags, Open Graph, canonical URLs, robots.txt, sitemap.xml (2026-12-22)
- Branch: none yet (static frontend changes; commit pending)
- `frontend/index.html`: added Open Graph (og:type/url/title/description/image), Twitter card/site, canonical `https://nextstep.co.ke/`; existing meta description retained.
- `frontend/skills-gap-scan.html`: added meta description + Open Graph + Twitter + canonical `https://nextstep.co.ke/skills-gap-scan.html`.
- `frontend/career-pathways.html`: added meta description + Open Graph + Twitter + canonical `https://nextstep.co.ke/career-pathways.html`.
- OG image: `https://nextstep.co.ke/assets/nextstep-logo.png` (verified exists, 870x620 PNG). Twitter site `@nextstepke` (placeholder handle to be confirmed by owner).
- `frontend/robots.txt` (new): allows public pages, disallows dashboard/admin/management/api/r, references sitemap.
- `frontend/sitemap.xml` (new): index, skills-gap-scan, career-pathways, auth-callback with lastmod/changefreq/priority.
- Verification: read all three head sections; tags well-formed, no typos (fixed `name("twitter:site"` typo in career-pathways). HTML syntax validated by parser. ruff/pytest not applicable to static HTML.
- Status: DONE (committed pending on feature branch).
- Next: Phase 5 item 5.3 (job detail pages + JobPosting structured data — see SEO-03 below) or Phase 1 item 1.1 (real Stripe checkout).

## SEO-03 — Job detail pages + JobPosting structured data (2026-12-22)
- Branch: none yet (static frontend + backend route; commit pending)
- Backend: added public `GET /api/jobs/{job_id}` in `backend/app/api/routes.py:221` (no auth required, crawlable). Returns full job fields: title, organization (name/sector/verified), location (city/region/country/raw), title_norm (family/canonical_title), tenure, salary_min/max/currency, seniority, description (clean fallback raw), requirements, education, quality_score, is_active, skills (name + confidence), source URLs, timestamps. Raises 404 when job missing. Uses `joinedload` for org/location/title_norm/skills.
- Frontend: new `frontend/job-detail.html` (`?id=` param). Self-contained fetch of `/api/jobs/{id}`, loading/not-found states, dynamic meta title/description + Open Graph + canonical URL updated after fetch, JSON-LD `JobPosting` (schema.org) injected into `#nextstep-job-ld`: title, description, identifier (job_id), datePosted, employmentType (tenure), hiringOrganization, jobLocation (PostalAddress), applicantLocationRequirements (Country), baseSalary (MonetaryAmount/QuantitativeValue, unitText YEAR, currency), url. Apply button → `application_url` (else source URL), plus `/r/apply/{id}` NextStep fallback. Displays salary (Intl.NumberFormat en-KE), skills chips, requirements, source line.
- `frontend/robots.txt`: added `Allow: /api/jobs/` (overrides `Disallow: /api/` for the crawlable job API) and `Allow: /job-detail.html`.
- Verification: `job-detail.html` parses as HTML; `routes.py` ruff check + format clean; routes module imports OK; `GET /api/jobs/{id}` returns 404 for missing job (handled).
- Remaining: commit on feature branch + push; dynamic sitemap for job IDs (not static-listable) is a follow-up.
- Update 2026-12-27: committed at `e0178ef` on `feat/SEO-03-public-jobs` and `feat/FE-01-frontend-audit-fixes`; pushed to origin.

## DS-06 — independent seniority label (2026-12-22)
- Branch: `feat/DS-06-seniority-independent-label` @ `150f3da`
- `normalization/extractors.py`: added `SENIORITY_LABELS` (the canonical 7 labels), `normalize_seniority_label`, and `seniority_from_experience(experience_years, stated_level)`. Marked `classify_seniority_detailed` deprecated for training use.
- Check: `backend/tests/test_ds06_seniority_label_non_circular.py` (passes).
- Caveat: the notebook does not call `seniority_from_experience` yet; it still trains on the keyword-derived `seniority` field, so the circularity remains in the trained model. Acceptance not fully met; keep the item open until the notebook uses the independent label or drops title features and reports the keyword baseline.
- Push: recorded 2026-12-27 (branch pushed to origin).

## DS-07 — notebook group split (2026-12-22)
- Branch: `feat/DS-07-notebook-group-split` @ `972f07e`
- Notebook splits by group (organisation plus normalised title) or time and moves `description_length` clipping inside the pipeline (train-only).
- Check: `backend/tests/test_ds07_notebook_split.py` (passes).
- Push: recorded 2026-12-27 (branch pushed to origin).

## DS-08 — fit score wording (2026-12-22)
- Branch: `feat/DS-08-fit-score-wording` @ `5f7efa0`
- `services/ai_service.py` returns `fit_score` with `label: fit_score` and `weights_used`; `overall_score` kept as an alias. `frontend/js/main.js` card wording updated.
- Check: `backend/tests/test_ds08_fit_score.py` (passes).
- Caveat: `frontend/js/dashboard.js`, `frontend/js/dashboard-ui.js`, and `frontend/skills-gap-scan.html` still show "% match" wording. Push: recorded 2026-12-27.

## DS-10 — clicked-not-applied negatives (2026-12-22)
- Branch: `feat/DS-10-clicked-negative-sampling` @ `4960181` (also in `feat/DES-27-catalogue-editor`)
- `services/ranking_trainer.py` forms negatives from clicked-not-applied rows and reports `negatives_formed`; shown-but-never-clicked rows do not add negatives.
- Check: `backend/tests/test_ds10_negative_sampling.py` (passes).
- Push: recorded 2026-12-27.

## FE-01 — Frontend audit fixes (2026-12-27)
- Branch: `feat/FE-01-frontend-audit-fixes` (stacked on SEO-03 `e0178ef`; also pushed as `feat/SEO-03-public-jobs`)
- Backend: public `GET /api/jobs/{job_id}` now returns `posted_at` (publisher date), `action`, `apply_url`, safe `source_url`/`application_url` via `services/job_links.link_fields`, and skills via the `JobSkill` join (`confidence` default 0.5). A copied listing URL is not treated as an application form; with no usable destination `action` is `null`.
- Career pathways: adds `intelligence_provenance` (`baseline_updated_at`, `sample_size`, `confidence_note`) from `RoleSkillBaseline` rows; UI shows data notes and the editorial-guidance note when `market_data` is false.
- Skills gap scan: adds `salary_sample_size`, `salary_low_confidence`, `salary_method`; UI shows the salary sample note or the fallback-estimate note.
- Auth: new `frontend/js/auth-callback.js` (external script, no inline code, `noindex`); `sanitize.js` exports `safeLocalDestination`; `main.js` stores only a same-site `?next=` in `sessionStorage` (`nextstep_auth_next`) across the Google round trip; post-login routes to safe next, then admin/management/dashboard; `?auth=signup` opens the signup modal.
- Job detail: new `frontend/js/job-detail.js` uses shared `sanitize.js` and `session.js`, no inline handlers; shows publisher date or "First seen by NextStep"; uses `job.apply_url` for the action label.
- Dashboard: upgrade button calls `/users/subscription/checkout` with `plan_code: professional_monthly` and `provider: pesapal`; actions use `data-dashboard-action` listeners; last tab persists.
- Career tools: guest/user gates (`data-auth-guest`/`data-auth-user`), plan details from `/users/subscription/plans`, "Upgrade to Professional" with Pesapal default; `navigation.js` toggles header actions for guest/user.
- Payment callback: description/Open Graph/canonical, `noindex`, order reference and Pesapal tracking id, retries `/payments/pesapal/status`, support email `hello@nextstep.co.ke`.
- Follow-up (2026-12-27, second commit): search result titles now link to `job-detail.html?id=<id>` so the public detail page is reachable; `beta-admin.html` now loads `session.js`, checks `/auth/me` for `is_admin`, sends Bearer tokens through the shared refresh helper, surfaces errors, removes inline handlers and adds a visible admin notice; `beta.html` no longer promises instant activation, shows the server message and restores its submit button in `finally`; `reset.html` gets labels, `minlength=8`, metadata and `noindex`; dashboard adds a `#profile` anchor, advise field label and reordered session init; `main.js` opens sign-in for `?auth=signin|signup` even without `?next=`; duplicate admin progress IDs removed; error pages get descriptions/`noindex` and the 403 sign-in link uses `?auth=signin`; tool sign-in links include `auth=signin`; career-pathway ladder rows expose salary sample size/low-confidence; upgrade errors remain visible without replacing the button.
- Checks (2026-12-27): `ruff check backend` clean; `ruff format --check backend` 303 files formatted; targeted `pytest` (frontend audit, career pathways, skills-gap, dashboard boot integration, Pesapal, beta admin UI, beta signup, Google OAuth) -> 46 passed after installing dev-only `pytest-asyncio`; final `test_frontend_audit_fixes.py` + `test_beta_admin_ui.py` + `test_beta_signup.py` + `test_dashboard_boot_integration.py` -> 18 passed; `node --check` on all frontend JS; `node backend/tests/frontend_audit_ui.cjs` -> "frontend audit UI checks passed"; `node backend/tests/seeker_flows.cjs` passed.
- Status: DONE on branch (committed locally; push blocked: `git@github.com: Permission denied (publickey)`). Not merged and not deployed. No live browser check done; no Chrome/Playwright available here. Dashboard/loader web responses remain static-code verified only.

## PIPE-06 — Observability and audit fields (2026-12-21)

- Branch: `feat/PIPE-06-observability` (stacked on `feat/PIPE-04-scheduling-coverage`)
- Status: DONE (tests pass, committed and pushed on feature branch; not deployed)
- Added `app/services/pipeline_observability.py`: builds a structured `audit` block persisted on each pipeline `ProcessingLog` row (`results.details.audit`): per-stage `status`, `duration_seconds`, `counts_in`, `counts_out`, `failures`, `degraded` and stage details; total failures; duplicate counts by status plus run found/merged counts; quality-score and skill-confidence distributions (`count`/`avg`/`min`/`max`/`p50`/`p90`); embedding model/HF id/384 dimension/mode/degraded state plus active-job coverage, rows by model, incompatible rows, and run pending/processed; model registry versions for ranking, embeddings, and feature contract. Pipeline stages now record durations and refresh the audit snapshot on progress updates and finalization.
- Added admin endpoint `GET /api/admin/pipeline/status` (administrator-only, `get_pipeline_status()`): overall `ok`/`degraded`, latest and last successful pipeline runs, latest available audit, last successful runs by process type, latest runs, embedding coverage/state, dedupe/confidence summaries, and model versions. Whitelisted fields only; log messages, raw errors, env values, credentials, and model artifact paths are excluded. Public `/api/health` stays status/database only.
- Tests added in `backend/tests/test_pipeline_observability.py`: audit fields after a pipeline run, degraded source failure counts, status/coverage/last-success reporting, hash-fallback degraded flag, admin endpoint secret redaction, and admin auth requirement.
- Docs updated: `docs/runbook.md`, `docs/deployment.md`, `docs/operations.md`.
- Verification:
  - `ruff check backend` -> All checks passed
  - `ruff format --check backend` -> 258 files already formatted
  - `DATABASE_URL=sqlite:// <dev-python> -m pytest backend/tests -q` -> 559 passed
  - `backend/tests/test_pipeline_observability.py` -> 6 passed
- Rebased onto PIPE-04 so audit/observability builds on the scheduled-stage and shared-write-lock implementation.
- Next: EMB-01 canonical embedding identity (Phase 1); deploy still needs owner approval + `alembic upgrade head`.
## AUD-37 — Audit Top 5 immediate fixes (2026-12-27)
- Branch: `feat/AUD-37-audit-top5-fixes`, rebased onto `main` @ `455b4fd`, carrying `2d0cdd3` (`[AUDIT-2026-12-27]`, assessment authorization from another session). Worktree: `/tmp/opencode/aud37`.
- Fix 1 assessment authz: `2d0cdd3` provides answer ownership (404 for foreign sessions), no correctness leak, 409 on re-answer, selected_index range checks, verification IDOR limited to self/admin/active employer with shortlist or application, admin guard on seed and QA. Verified by `test_assessment_endpoints.py`.
- Fix 2 refresh-token hardening: refresh token removed from JSON and localStorage (cookie only); `users.token_version` (migration `a7b8c9d0e1f2`, head) embedded as `tv` in access and refresh tokens; logout bumps the version; password reset bumps it and reset tokens are version-bound. Tests: `test_refresh_token_revocation.py`, updated `test_auth_cookies.py`, `test_admin_session_refresh.py`.
- Fix 3 route protection: every `/api/intelligence/*` route (baseline, skill baseline, reports, salary, exports) now requires an administrator; `/api/ingestion/status` requires an administrator and no longer returns `str(exception)`. Pesapal status is not in this base (Paystack replaced it on main), so that item is retired. Tests: `test_aud37_route_protection.py`, `test_intelligence_products.py` (admin override).
- Fix 4 salary: max-only postings are loaded and valued (`_salary_value`), SQL filter widened. Test: `test_aud37_salary_max_only.py`. NOT done: persisted low-confidence events, confidence coverage, small-sample weekly guard, dead query removal, currency split in LMI.
- Fix 5 search: default relevance ranking now runs over a 200-row candidate window before paging (`RANK_CANDIDATE_LIMIT`). Test `test_aud37_rank_before_page.py` fails on the old code and passes on the new. NOT done: active-job filter audit, recommend.py stale-demand/overlap/embedding cache, two-period trends, incremental skill trends.
- Test adjustments: `test_ranking_integration.py::test_training_pipeline_integration` now asserts the DS-03 fallback gate refusal introduced by `2d0cdd3` (was asserting promotion). `test_embedding_identity.py` HEAD_REVISION -> `a7b8c9d0e1f2`.
- Migration note: `users.token_version` is a column add. Startup `create_all` does not alter existing tables, so run `alembic upgrade head` before deploy.
- Checks: ruff check and format clean on backend; targeted suites green (auth, assessment, route protection, intelligence, search, salary, ranking, embedding; see handoff).
- Status: PARTIAL. Fixes 1-3 and the search pagination part of 5 done on branch. Local commit `65e1c93`; push BLOCKED by SSH (`Permission denied (publickey)`). Not merged or deployed.

## AUD-37 update — remaining fix 4 and fix 5 items (2026-12-27)
- Recommendations (`services/recommend.py`): demand and skill evidence use active postings only (skills window 180 days, demand window 90 days). The realistic-transition gate uses skill overlap or open demand, not the semantic score, which passed nearly every title. `overlap` now means skill overlap; `semantic_match` is reported separately. Target embeddings are cached per process, keyed by text and hash-fallback mode. `get_trending_transitions` compares two equal periods; a role needs at least 6 postings in each period and at least 10% growth. Tests: `test_aud37_recommend.py` (4 tests).
- LMI weekly (`services/lmi.py`): `week_over_week_change` is `null` with `week_over_week_status: insufficient_data` when either week has fewer than 6 postings. The weekly median needs at least 3 salary rows and uses KES only. Tests in the same file.
- Salary intelligence (`services/intelligence_products.py`): removed the dead `MetricsDaily` query. Job salary evidence is limited to one currency (default KES) and counts max-only postings. Coverage in `get_salary_confidence_summary` counts either bound.
- Low-confidence salary events are persisted (`SalaryLowConfidenceEvent`, migration `b8c9d0e1f2a3`, new head). `get_salary_low_confidence_log(db, limit)` and `recent_low_confidence_calls` read the table. The admin route reads it with a DB session. Tests: `test_aud37_salary_intelligence.py`.
- Skill trends (`services/analytics.py`): `aggregate_skill_trends` recomputes only months from two months back (`window_start` reported), leaving older rows. `full=True` rebuilds everything. Tests: `test_aud37_skill_trends.py`.
- Test adjustments from `2d0cdd3` fail-closed gate: `test_ranking_trainer.py::test_train_ranking_model_success` asserts no promotion and no model file. Embedding round-trip test head is `b8c9d0e1f2a3`.
- Still open after this update: the currency split in LMI market trends and role-family salary estimates beyond those above; `ranking/recommend` serve-time logging; the `intelligence` export for the recent window. Nothing is merged or deployed.

## FEAT-01 — User-facing feature review and legacy-aspiration backlog (2026-12-27)

- Branch: `feat/FEAT-01-user-feature-review` (worktree `/tmp/opencode/feature-review-wt`, based on `main` @ `7ae2732`). Docs-only; no application code or production data changed.
- Additions: `docs/feature-review.md` (canonical status matrix across 36 user-facing surfaces, gaps/risks, test evidence, operator-verification list, retired/deferred inventory, deferred-idea evaluation, priorities) and `docs/feature-todo.md` (actionable backlog F01–F12 with acceptance bars plus evaluated-but-not-adopted legacy aspirations).
- Corrections: rewrote `docs/features.md` and `docs/user-guide.md` to remove live claims for CV builder, cover letters, interview prep, WhatsApp alerts, Career Insights page, and beta reward communications; annotated `docs/integrations.md` as unimplemented; updated `docs/userjourney.md`; added historical/status banners to `docs/BETA_PROGRAM_SUMMARY.md`, `docs/beta-program-guide.md`, `docs/PIVOT_TO_B2C.md`, `docs/LMI_IMPLEMENTATION_PLAN.md`, `docs/OUTCOMES_PLAN.md`, `docs/plans/2026-02-14-role-baselines-guided-search.md`, `docs/product.md`; linked the new docs from `README.md`.
- Key findings: CV upload and LinkedIn import/sync are absent despite legacy claims; job-alert CRUD exists but delivery has no active scheduler (Celery-only task, unused `notification_service.py`); in-app notifications are stored/listed but no read-state UI; `career_tools_service.py` is mock/unrouted; beta communications/rewards are stubbed; assessment, employer ranking, candidate evidence, Career Insights API, and `/api/v1/integrations/*` are backend-only or unmounted; Paystack is the current payment provider. Several external integrations need operator/live verification (Paystack, Google OAuth, SMTP reset, LLM keys, Twilio, admin provisioning, systemd timers).
- Backlog priorities: P0 F01 CV upload → profile/evidence import, F02 complete profile form, F03 real alert delivery + notification center, F04 alert preview; P1 F05 tracker follow-ups/`.ics`, F06 selective interview prep/negotiation, F07 role insights from existing API, F08 outcome feedback; P2 F09 assessments UI, F10 minimal employer portal, F11 source-health/review ops, F12 geo/county polish. Not adopted for now: full LinkedIn OAuth, Google/Outlook calendar OAuth, WhatsApp-first bot/alerts, AI CV/cover-letter generation, public partner API keys, full B2B report product, restoring `later_features` ATS as-is, priority-paid alerts tier.
- Checks: `/tmp/ns-pay02-dev/bin/ruff check backend` -> all checks passed; `ruff format --check backend` -> 315 files formatted; `DATABASE_URL=sqlite:// /tmp/ns-pay02-dev/bin/pytest backend/tests -q` -> 905 passed (10250 deprecation warnings) in 615s. Node frontend syntax unaffected (no JS edits).
- Status: DONE on branch (local commit only; `git push -u origin feat/FEAT-01-user-feature-review` failed with `git@github.com: Permission denied (publickey)`, so push is pending until SSH access is restored). Not merged and not deployed; docs are ready for review/merge.

## TODO-F01 — CV upload and structured import into profile/evidence (2026-12-27)

- Branch: `feat/TODO-F01-cv-upload-import` (stacked on `feat/FEAT-01-user-feature-review` @ `76e9ab8`; worktree `/tmp/opencode/todo-f01-wt`; not merged or deployed).
- Added `backend/app/services/cv_import_service.py`: in-memory PDF/DOCX/TXT extraction (2 MB upload cap, PDF first 15 pages, DOCX zip/XML with DTD/entity rejection and decompressed-size cap, Latin-1 fallback for TXT), deterministic section parser with confidence/evidence spans for full name, role, experience level, skills (known-skill canonicalization + explicit tokens), locations (gazetteer), education (degree regex fixed), career goals, LinkedIn/portfolio URLs, and work/project/certification evidence. Review-before-write: malformed/empty/encrypted/corrupt/unsupported/oversized files and scanned (no-text) PDFs return clear 4xx errors. Apply validates and updates the current user's profile, merges skills/locations, writes deduplicated `CandidateEvidence` (by `(evidence_type, lower(title))`) with `VerificationProvenance` (`evidence_source="cv_extracted"`, `assessment_version="cv-upload-v1"`) in one transaction, and updates profile completeness. Raw files/text are never stored.
- Added signed-in endpoints `POST /api/users/cv/preview` (UploadFile, no writes, returns filename/file_type/profile/field_evidence/evidence/warnings, never raw text) and `POST /api/users/cv/apply` in `backend/app/api/user_routes.py`; both require `get_current_user`. Existing Professional-gated `/api/users/evidence*` routes are unchanged.
- Added dashboard Profile-tab "Import your CV" panel in `frontend/dashboard.html`, `frontend/js/dashboard-ui.js`: file upload, editable extracted profile fields, selectable evidence items, apply/discard, status and profile refresh. Evidence rows are built with DOM `textContent` (no raw CV HTML injection); existing profile edit form left without the F02 portfolio/extra fields.
- Tests added in `backend/tests/test_cv_import.py` (10 tests): TXT/PDF/DOCX extraction and parsing (including inline/labelled sections, parenthesised dates, degree titles), malformed/empty/oversized/unsupported/encrypted/scanned/corrupt files, DTD/entity DOCX rejection and decompression cap, anonymous preview rejection, preview makes no DB writes, apply updates only the current user idempotently with provenance and skips duplicates, invalid apply payloads roll back atomically, and dashboard UI contract.
- Docs updated: `docs/feature-todo.md` (F01 status/limitations), `docs/feature-review.md` (rows 14/15/30, gaps, evaluation, priorities), `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`; `.pilot/tasks/TODO-F01.json`.
- Checks: `ruff check backend` pass; `ruff format --check backend` pass (317 files); `DATABASE_URL=sqlite:// /tmp/ns-pay02-dev/bin/pytest backend/tests/test_cv_import.py` 10 passed; targeted regression suite (cv_import, candidate_evidence_endpoints, dashboard_boot_integration, frontend_audit_fixes, dashboard_user_routes) 40 passed; `DATABASE_URL=sqlite:// /tmp/ns-pay02-dev/bin/pytest backend/tests -q` 915 passed in 367.9s; `node --check frontend/js/dashboard-ui.js` pass.
- Status: DONE on branch. Local commit `[TODO-F01] Add CV upload preview and reviewed profile/evidence import`; push attempted (`git push -u origin feat/TODO-F01-cv-upload-import`) failed with exit 128 `git@github.com: Permission denied (publickey)` — branch is pending push until SSH access is restored. Not merged and not deployed. Remaining limits: no OCR/scanned-PDF support, heuristic extraction only, evidence items selectable but not text-edited in UI.

## OPS-27 · 2026-12-27

- Integrated the ten local audit commits, nullable M-07 fields, AUD-37, FEAT-01 and TODO-F01. Preserved the current ingestion dependency and ranking gate coverage. The earlier OPS-26 branch archive remains independent.
- Three regression tests failed before the fixes for refresh reuse, stale logout and pages crossing the 200-candidate boundary. Reworked refresh and reset consumption, separated ranked windows, escaped filter wildcards and bounded request sizes while retaining the 2 MiB CV allowance.
- M-07 now distinguishes same-day vacancies by timestamp and URL. New URL fingerprints use SHA-256 and legacy connectors can still find existing rows. No backfill.
- The four migrations passed upgrade, downgrade and repeat upgrade in a private PostgreSQL cluster restored from schema only. Runtime preflight passed 50 requirements with one head. Frontend audit, seeker flows, payment callback and changed JavaScript syntax passed. Full SQLite verification in progress.
- OPS-27 release checks. The first full run was interrupted for VPS memory pressure. The serial SQLite suite had 970 passes and seven failures. Six assertions still expected older Alembic heads and the ingestion error test replaced the former session factory. The checks now share one pinned revision and override the injected database. Restored the safe report error and blocked logout with a spent refresh credential. All 67 targeted retests passed, including every failure. Ruff lint and format passed on 333 files. Transformer loading was disabled during the SQLite suite. Concurrent PostgreSQL refresh and reset attempts each produced one success and one 401. Verified private Git bundle and PostgreSQL archive before rollout.
- DONE. GitHub and live main fast-forwarded to `a3b4345`. Applied all four revisions with a short lock timeout. Verified head `d0e1f2a3b4c5`, both tables, account versions, column width and unchanged job and fingerprint counts. Backend restarted at 18:11 UTC. All 17 public HTTPS checks passed. The 18:11 scheduled report succeeded with no degraded sources after the noon partial JobWebKenya fetch. Pruned eight stale worktree registrations and removed 54 unattached merged local branches after checking their exact tips against the recovery bundle.

## EXTRACT-04 · 2026-12-28

- Branch `feat/EXTRACT-04-role-skills` from `main`. New `backend/app/normalization/role_skills.py` splits a description into duties, requirements, role, company, site and unlabelled sections. Standalone, inline, glued and "About <name>:" headings are recognised. Publisher boilerplate sentences are masked without changing offsets. `extract_role_skills` runs the existing extractor on role sections only and reports skills found only in company or site copy under `excluded` with a reason. Each skill keeps evidence, offsets, section, a required or preferred criterion, and alternatives.
- `skills.py`: reception, database management, reservation systems and travel reservation software patterns (Tourplan, WETU, Amadeus, Sabre and similar). The full-page extractor is unchanged for existing terms.
- Tests: `backend/tests/test_role_skills.py`, 19 synthetic regression tests (reviewed-layout Front Office and Reservations fixtures, inline and "Selection Criteria" headings, glued headings, prose-only fallback, company-only text, HR, sales and marketing positive controls, offsets, determinism). Targeted set (role skills, skill filtering, regression, post-ingestion, entity evaluation, skills gap, AUD-37 skill trends, search shape): 51 passed.
- Full backend suite on a minimal dev venv (`/tmp/opencode/ns-extract-dev`, SQLite): 955 passed, 20 skipped, 4 failed, 4 collection errors. Three failures and the collection errors also occur on clean `main` in a detached worktree: alembic CLI (not importable in this venv), Twilio webhook (package missing), and company NER roundup (spaCy model absent). Collection errors are migration modules needing the full ML and alembic stack. The fourth failure, `test_auth_cookies::test_registration_login_and_profile_edits`, passes on `main` but fails here because of uncommitted edits from another session to `backend/app/services/auth_service.py` that add a completeness field (45.45 instead of 50). Those edits were not touched.
- Ruff check and format pass on the new and changed files.
- PUSH PENDING: local commit `60317da` on `feat/EXTRACT-04-role-skills`. `git push -u origin` failed with `git@github.com: Permission denied (publickey)`; the remote branch does not exist yet. Retry the push once SSH access to origin is restored, then confirm `git ls-remote` matches.
- Not done: the pipeline still feeds full text to the skill extractor. Wiring in role sections and any backfill belongs to EXTRACT-03 with approval. Merge, push verification and live checks remain open.

## EXTRACT-05 · 2026-12-30

- Branch `feat/EXTRACT-05-extraction-quality`, fast-forwarded to include EXTRACT-04 so the audit reuses `role_skills.split_sections` and `extract_role_skills`. Rewrote the untracked draft `backend/app/services/extraction_quality.py`, which did not compile (a missing closing parenthesis at the employer check) and had signal-word false positives. Draft saved outside the repository at `/tmp/opencode/extraction_quality.draft.py`.
- Checks: missing requirements only when a requirements or combined section exists in source with empty `requirements_raw`; collapsed or lost bullet lists; publisher boilerplate (warning) and CV promotions (error) with word-boundary matching; publisher-only skills (error) and unsupported skills (warning) against role sections; missing employer, location and tenure; listing-only, repeated-listing, same-host mismatched and off-host unverified application destinations; preferred criteria stored without their wording; conflicting experience figures; entity evidence missing or not containing its value. Each finding carries check, severity, evidence, span, confidence and a recommendation. Per-source reports give pass rate, average score and check counts with the recommendation.
- `python -m cli quality-audit` (`--source`, `--limit`, `--details`, `--out`) prints JSON from SELECT statements only; the command rolls back and closes its session. Documented in `docs/runbook.md`.
- Tests: `backend/tests/test_extraction_quality.py`, 20 synthetic tests covering the 3991 and 3990 stored failure modes, inline and "Selection Criteria" headings, a prose control that mentions "must" without a heading, HR, marketing and sales positive controls that pass without errors, preferred-criterion and experience checks, destination checks, per-source reporting for the four publisher domains in the local benchmark, read-only and deterministic output, and the CLI JSON and file output.
- Full backend suite on the minimal dev venv: 975 passed, 20 skipped, 4 failed, 4 collection errors. Failures are the same four as before: three reproduce on clean `main` (alembic CLI, Twilio, spaCy NER) and `test_auth_cookies::test_registration_login_and_profile_edits` depends on another session's uncommitted `auth_service.py` edit.
- Not established: the fifth vacancy source is not identified in local data (the NER benchmark covers myjobmag.co.ke, jobwebkenya.com, brightermonday.co.ke and runinga.com), so five-source coverage is incomplete. No replay against stored production rows or the API was run; the audit has not been run on real data. EXTRACT-01 and EXTRACT-02 fixes are not in this branch.

## ML-EVAL-12 · 2026-12-31

- Branch `feat/ML-EVAL-12-quality-drift` stacked on EXTRACT-05. New `backend/app/services/quality_drift.py` compares two saved `quality-audit` reports per source and alerts when a rate rises by more than the absolute threshold (default 0.10). Metrics: missing requirements, lost line breaks, boilerplate, publisher-only skills, unsupported skills, location and employer gaps, preferred criteria stored as required, and failure rate. Sources with fewer than 20 jobs in either report are not compared. Ambiguous skills and ranking quality are reported as unavailable because the audit does not measure them.
- `python -m cli quality-drift --reference <json> --current <json>` is read-only, needs no database, and exits 1 on an alert. Documented in `docs/runbook.md`.
- Tests: `backend/tests/test_quality_drift.py`, 9 synthetic tests: degraded source alerts on the right metrics while a healthy source does not, alert fields, no baseline and small samples never alert, recovery clears the alert, unavailable metrics reported, wrapper and bare summary accepted, deterministic output, CLI exit codes.
- Targeted set (extraction quality and quality drift): 29 passed. Full backend suite on the minimal dev venv: 984 passed, 20 skipped, 4 failed, 4 collection errors. Same four known failures: three reproduce on clean `main` (alembic CLI, Twilio, spaCy NER) and `test_auth_cookies::test_registration_login_and_profile_edits` depends on another session's uncommitted `auth_service.py` edit. The run took about 48 minutes because one other suite ran at the same time.
- Not done: live scheduling, alerts wired to a notification channel, and ambiguous-skill and ranking baselines remain open. Push pending (SSH permission denied).
## TODO-F03 — Real job-alert delivery and in-app notification center (2026-12-29)

- Branch `feat/TODO-F03-alert-delivery` off `main` (`81fb181`), worktree `/tmp/opencode/todo-f03-wt`. Local commit `[TODO-F03] Deliver job alerts and notification center`. Not merged or deployed; live checkout untouched.
- Added shared `backend/app/services/job_alert_service.py`: saved-search-filter matching over `search_jobs` with paging, frequency windows (`immediate` 1h, `daily` 24h, `weekly` 168h), and per-alert/job idempotence through the new `job_alert_delivery` ledger (unique `(alert_id, job_post_id)`). Creates one in-app `UserNotification` per delivery and records honest `delivery_status` (`in_app` sent; `email` sent/failed/not_configured/no_recipient; legacy `whatsapp` sent/failed/not_configured/no_recipient). Email uses `SMTP_USER`/`SMTP_PASSWORD` via `is_email_configured()` and includes a signed HMAC unsubscribe link (`job_alert_tokens.py`) built from `SECRET_KEY`; without SMTP config email is skipped with `not_configured` and no send attempt. WhatsApp alert delivery is not offered for new alerts; legacy rows report `not_configured` without Twilio credentials.
- Legacy Celery task `_process_job_alerts_sync` now delegates to the shared service and enables email only when SMTP is configured or a sender was injected; removed dead old alert formatting/sending helpers. New CLI `python -m cli job-alerts [--frequency ...]` takes `job_locks("job_alerts")`, writes a `job_alerts` `ProcessingLog`, and prints counters.
- New `deploy/systemd/nextstep-job-alerts.service`/`.timer` (every 15 minutes via `scripts/run_scheduled_job.sh`) and installer entry. Migration `e1f2a3b4c5d6` (down_revision `d0e1f2a3b4c5`) adds `job_alert_delivery`; test fixture/docs heads updated to `e1f2a3b4c5d6`. Deployment needs `alembic -c backend/alembic.ini upgrade heads` and timer install with owner approval.
- API (`user_routes.py`): validates alert frequency/delivery methods (email-only for new alerts), adds `POST`/`PUT` pause and resume routes, signed-token `GET /api/users/job-alerts/unsubscribe` (pauses the alert), deletes delivery rows before alert deletion, exposes `delivered_via`/`delivery_status` on notifications and `last_jobs_count` on alerts. Notification read-state writes use `datetime.utcnow()`.
- Frontend: dashboard notification center shows unread styling, per-item Mark read, Mark all read, delivery status and error/status text via event listeners; homepage alert form adds Immediate frequency, optional email checkbox/note, pause/resume buttons and honest delivery/last-match subtext. No inline handlers.
- Tests: `backend/tests/test_job_alert_delivery.py` (11 tests: idempotent rerun, SMTP-unconfigured honest status, frequency windows, paused/deleted alerts stop, legacy WhatsApp status, API validation/pause/resume/signed unsubscribe/ownership, delete ledger/read-state, email failure status, CLI lock/logging, normalizers/token tampering incl. non-ASCII, UI contract); `test_job_alert_hooks.py` adapted for Twilio status; `test_scheduling_coverage.py` expects 7 timers and unique calendars 6; `test_migration_chain.py` checks new table.
- Docs: `docs/feature-todo.md`, `docs/feature-review.md`, `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`, `docs/deployment.md`, `docs/runbook.md`, `docs/ingestion-workflows.md`, `docs/operations.md`, `docs/ml-db-production-plan.md`, `PLAN.md` register and draft migration dependencies, `.pilot/tasks/TODO-F03.json`.
- Checks: `/tmp/ns-pay02-dev/bin/ruff check backend` clean; `ruff format --check backend` 337 files formatted; `DATABASE_URL=sqlite:// /tmp/ns-pay02-dev/bin/pytest -q -p no:warnings backend/tests` -> 988 passed in 488.24s; focused final `test_job_alert_delivery.py + test_job_alert_hooks.py` -> 12 passed; migration chain + scheduling targeted -> 24 passed; `node --check frontend/js/main.js frontend/js/dashboard-ui.js` pass; `node backend/tests/seeker_flows.cjs` exit 0; `node backend/tests/frontend_audit_ui.cjs` passed.
- Status: DONE on branch; `git push -u origin feat/TODO-F03-alert-delivery` failed with exit 128 (`git@github.com: Permission denied (publickey)` / `fatal: Could not read from remote repository.`). Pending push until SSH access is restored; not merged or deployed. Operator follow-ups after merge: run migration `e1f2a3b4c5d6`, install/enable `nextstep-job-alerts.timer`, verify one scheduled run, and approve SMTP credentials for real email delivery (otherwise in-app only).

## TODO-F04 — Saved-search preview before creating an alert (2026-12-30)

- Branch `feat/TODO-F04-alert-preview` stacked on `feat/TODO-F03-alert-delivery` (`5b926a1`), worktree `/tmp/opencode/todo-f04-wt`. No migration. Not pushed, merged or deployed; live checkout untouched.
- `backend/app/services/job_alert_service.py`: extracted shared read-only `match_alert_jobs(...)` used by both delivery (`matching_alert_jobs`) and new `preview_alert_matches(...)`. Preview applies the same query, allowed saved-search filters, `high_confidence_only`, search paging and frequency recency window (immediate 1h/daily 24h/weekly 168h) as a first delivery, returns count, capped flag, frequency/window, applied filters, top five results and an empty-state explanation (`no_matches`, `outside_window`, or `high_confidence_only`), and never adds/flushes/commits rows.
- `backend/app/api/user_routes.py`: new `POST /api/users/job-alerts/preview` (`JobAlertPreviewRequest`, authenticated) with trimmed non-blank query, frequency validation, and unknown filter keys ignored by the shared sanitizer.
- Frontend: homepage alert form adds **Preview matches** button and preview panel; `main.js` posts current query/search filters/frequency and renders escaped titles/reasons and safe links, showing the server's count/window/empty explanation. CSS added for the preview list. No inline handlers.
- Tests: `backend/tests/test_job_alert_preview.py` (5 tests: count/top results/no rows/validation, authentication, preview and delivery share matcher/criteria/notification IDs, all three empty states + weekly window, UI contract); `backend/tests/seeker_flows.cjs` adds preview flow checking request payload, escaped markup, safe link and empty explanation.
- Docs/register: `docs/feature-todo.md`, `docs/feature-review.md`, `docs/features.md`, `docs/user-guide.md`, `docs/userjourney.md`, `PLAN.md` row/header/dependencies, `.pilot/tasks/TODO-F04.json`.
- Checks: `ruff check backend` clean; `ruff format --check backend` 338 files formatted; `node --check frontend/js/main.js`; `node backend/tests/seeker_flows.cjs`; `node backend/tests/frontend_audit_ui.cjs` passed; targeted `DATABASE_URL=sqlite:// /tmp/ns-pay02-dev/bin/pytest -q -p no:warnings backend/tests/test_job_alert_preview.py backend/tests/test_job_alert_delivery.py backend/tests/test_job_alert_hooks.py backend/tests/test_dashboard_user_routes.py` -> 26 passed in 237.39s; full backend suite attempted twice but was terminated by the harness timeout/server restart before completing, so it is not claimed as passed; focused suites and node checks passed.
- Status: DONE on branch (focused tests and checks passed; full suite interrupted by harness timeout/server restart). `git push -u origin feat/TODO-F04-alert-preview` failed with exit 128 (`git@github.com: Permission denied (publickey)` / `fatal: Could not read from remote repository.`), so the branch remains local pending SSH access.

## T-209 · 2027-01-01

- Branch `feat/T-209-extraction-regression-checks` off `main` (`12f3d86`), separated from the live profile edits; old profile and CSV edits are backed up at `/tmp/opencode/t209-backup/` and were superseded upstream. Not merged or deployed.
- `backend/app/evaluation/extraction_regression.py`: evaluates production extractors on frozen labelled documents for organization, location, skills and requirements; reports precision, recall, F1, coverage, evidence support, missing fields and boundary accuracy overall and by source. `compare_to_baseline` checks overall and per-source metrics and fails on drops past tolerance. `build_label_documents` consumes ML-EVAL-01 label JSONL, rejecting pre-labels unless explicitly allowed and ignoring stale hashes and `skipped` labels. `backend/cli.py` adds `extraction-regression` (fixture gate) and `extraction-regression-benchmark` (ML-EVAL-01 label runner with read-only manifest hash verification).
- Fixtures: seven synthetic adverts covering `myjobmag.co.ke`, `brightermonday.co.ke`, `jobwebkenya.com`, `runinga.com` and `gov_careers`, with a frozen baseline. `docs/runbook.md` documents both commands and their limits.
- Tests: `backend/tests/test_extraction_regression.py`, 16 passed, covering five sources, government connector per-source metrics, evidence and boundaries, degraded fixture CLI exit 1, passing fixture exit 0, ML-EVAL-01 reviewed/pre-label/stale/skipped handling, per-source gate failures and the benchmark CLI. Full backend suite: 1,121 passed. Ruff check clean; `ruff format --check` 358 files formatted.
- Read-only pre-label replay in the service environment: `extraction-regression-benchmark --allow-prelabels` scored the 150 benchmark adverts by source, reported as `predicted` with `reviewed: false`; self-consistency only, not accuracy. No human-reviewed `labels.jsonl` exists in the benchmark directory, repository or git history, so ML-EVAL-01 stays Partial and T-209 stays open for reviewed labels and merge.
- DONE on branch; pushed `feat/T-209-extraction-regression-checks` to origin and verified the remote head. Merge and deployment pending. Next: complete ML-EVAL-01 human review, rerun the benchmark gate with reviewed labels, then merge T-209.

### T-209 correction pass · 2027-01-01

- Evidence checks now test spans and evidence against both the raw and segmented description, because entity extraction segments glued field labels before locating offsets. On the frozen pre-label benchmark replay, location evidence support changed from 0.2705 to 1.0 for predicted locations; values and F1 are unchanged. A glued-description fixture test covers this.
- Skill evidence must now support the canonical skill value through its name, aliases, patterns or custom skills, not merely appear in the source. Partial or malformed offsets (one end missing, booleans, negative or reversed spans) fail instead of falling back to text containment.
- The regression gate now fails when a baseline field or source loses expected `documents` or `gold` items, closing the hole where a removed fixture could pass with perfect ratios. ML-EVAL-01 label loading filters skipped, stale and unmatched records before rejecting `predicted` pre-labels. `_gold_set` handles mapping-shaped gold values.
- Tests: `backend/tests/test_extraction_regression.py`, 21 passed (5 new correction tests). Full backend suite: 1,126 passed. Ruff check and format clean (358 files). Fixture CLI pass exit 0 on baseline; read-only pre-label benchmark replay re-run successfully.
- Committed on `feat/T-209-extraction-regression-checks` and pushed; remote head verified. Still not merged or deployed; ML-EVAL-01 reviewed labels remain pending.

## EXTRACT-04 + EXTRACT-05 — Hybrid evidence and offsets (2027-01-01)

- Branch `feat/EXTRACT-04-hybrid-evidence` from `main` (`4b20b3a`); not merged or deployed. Production stays on `SKILL_EXTRACTOR_MODE=patterns`.
- `skillner_adapter.py`: SkillNER matches are built against the original source. Transformed-text tokens are mapped back through SkillNER's punctuation/whitespace/lowercase transformation to original offsets, so stored evidence and spans agree with the source and exact occurrence. The six known hybrid failures are fixed: tourism/training evidence no longer slices shifted text, company-only sales and marketing stay excluded, and the four other-source cases no longer emit the duplicate SQL alias.
- `skill_mapping.json`: added the `sql (programming language)` alias to canonical `sql`.
- `entities.py`: entity evidence, field and offsets now describe the same occurrence. Description lines, location phrases, short place lines and company lines carry their own description offsets; title evidence carries title offsets; repeated values are located in the selected occurrence instead of always using the first or title match. This removes all 15 unsupported location evidence cases reported by the T-209 replay while preserving valid title locations and company evidence.
- Regression tests added in `backend/tests/test_role_skills.py` and `backend/tests/test_job_entities.py`: original-source SkillNER evidence offsets, hybrid role-section classification of publisher copy, SQL alias collapse, description-vs-title location evidence/offset consistency (description line, phrase, short line, title), labelled-company occurrence and whitespace-normalised title evidence.
- Checks with isolated SQLite (`DATABASE_URL=sqlite://`): focused extraction/entity tests passed (hybrid 130 passed; pattern 165 passed including regression and entity evaluation); full backend suite `1144 passed` with `SKILL_EXTRACTOR_MODE=patterns` and `1144 passed` with `SKILL_EXTRACTOR_MODE=hybrid`; Ruff check passed and Ruff format reported 358 files already formatted.
- T-209 frozen gate (pattern mode, committed baseline, not regenerated): `extraction-regression --baseline tests/fixtures/extraction_regression/baseline.json` exited 0. Read-only pre-label replay in the service environment matched all 150 hashes: unsupported evidence failures 15 -> 0, location evidence support 0.877 -> 1.0 (1.0 for every source), flagged records 104 -> 92 (56 MyJobMag, 33 JobWebKenya, 3 Runinga; 89 location and 3 organization value/boundary differences). Location precision 0.2705, recall 0.8919, F1 0.4151 and predicted values are unchanged; report remains `predicted`, not accuracy.
- Docs updated: `docs/ops-29-review.md`, `docs/runbook.md`, `PLAN.md`, `.pilot/tasks/{EXTRACT-04,EXTRACT-05,T-209,ML-EVAL-01}.json`, `handoff.md`, `handoff.jsonl`.
- Committed on `feat/EXTRACT-04-hybrid-evidence` and pushed to origin; remote head verified. Next open item: independent review/merge of this branch while ML-EVAL-01 human-reviewed `labels.jsonl` remains pending; T-209 stays open for the 92 remaining value/boundary differences and reviewed-label acceptance.

## ML-EVAL-01 — Prioritized review queue (2027-01-01)

- Branch `feat/ML-EVAL-01-review-workflow` stacked on `feat/EXTRACT-04-hybrid-evidence` (`e932528`); not merged or deployed. No production settings, data or extractor mode changed.
- New `backend/app/evaluation/review_queue.py`: compares current extractor predictions with frozen benchmark pre-labels per organization and location, validates evidence with `entity_evidence_ok`, and classifies each advert as `needs_review` or `agreement`. Issues are prioritized: evidence failures and missing references (priority 0) before value conflicts, missing predictions and extra predictions (priority 1); normalized agreements are priority 9. Queue rows include job id, source, title shape, text hash, issue types, and current/reference entity values, offsets and confidence; full descriptions are never written. Summary counts cover status, per-source and per-issue totals.
- `entity_annotation.build_label` accepts optional `review_method`; `run_annotation_session` accepts a queue and prints status, priority, issues, sourced evidence snippets and differing reference values. CLI adds `ner-review-queue` (`--benchmark`, optional `--predictions`, `--reference`, `--labels`, `--out`) and extends `ner-annotate` with `--queue`, `--include-agreements` and `--accept-agreements`.
- Reviewed status remains an explicit human action. Focused annotation walks only flagged rows by default. `--accept-agreements` records agreement rows as `status: reviewed`, `prefilled: true` and `review_method: queue_agreement`, skipping already labelled, unmatched and text-hash-stale rows. `build_label_documents` reports `review_methods` and `prefilled_labels` so bulk-confirmed agreements stay visible in benchmark metadata.
- Tests: new `backend/tests/test_review_queue.py` (4 tests covering classification and priority, stale hash and provenance handling, queue context during annotation, and CLI queue/focused annotate), plus entity evaluation and extraction regression suites: 39 passed. Full backend suite: `1148 passed` with isolated SQLite in patterns mode. Ruff check passed; Ruff format reported 360 files already formatted.
- Read-only production replay in the service environment on the frozen 150-advert benchmark matched all hashes: 92 `needs_review` (56 MyJobMag, 33 JobWebKenya, 3 Runinga) and 58 `agreement` (24 BrighterMonday, 12 JobWebKenya, 7 MyJobMag, 15 Runinga). Issue counts: 85 location extra predictions, 4 location value conflicts, 2 organization value conflicts, 1 organization missing prediction. Queue written only to the private cache; no `labels.jsonl` written, no baseline regenerated, reviewed-label acceptance still pending.
- Docs updated: `docs/runbook.md`, `PLAN.md`, `.pilot/tasks/{ML-EVAL-01,T-209}.json`, `handoff.md`, `handoff.jsonl`.
