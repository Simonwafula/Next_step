# Runbook

Operational guide for Next Step ingestion, analytics, and monitoring.

## Scope
- Ingestion pipeline runs (scrape -> normalize -> dedupe -> embed -> analytics).
- Analytics refresh and dashboards.
- Monitoring, drift checks, and alerting.

## Preconditions
- `.env` configured for database + Redis.
- A dev venv outside the web root built from `backend/requirements.txt` + `backend/requirements-dev.txt` (never install dev tools into the production `.venv`).
- Jobs database ready (SQLite or Postgres).

## Daily Checks
- Ingestion completed within expected window.
- New job count and duplicates within normal ranges.
- Skill trend and role evolution aggregates updated.
- Job alert timer ran successfully and created notifications without duplicates; check `emails_skipped_not_configured` while SMTP is not approved.

## Common Commands
```bash
<dev-venv>/bin/ruff check backend
<dev-venv>/bin/ruff format backend
DATABASE_URL=sqlite:// <dev-venv>/bin/pytest backend/tests
```

```bash
cd backend

# Full incremental production pipeline (manual/one-off; scheduled pipeline
# runs scrape+process+dedupe only and leaves ingest/embed/analytics to their
# dedicated timers).
python -m cli pipeline --strict

# Concurrent programmatic runs are rejected by non-blocking locks: the shared
# write lock (/tmp/nextstep-write.lock, override NEXTSTEP_WRITE_LOCK_PATH) and
# per-job locks (/tmp/nextstep-<job>.lock; pipeline uses
# /tmp/nextstep-pipeline.lock, override NEXTSTEP_PIPELINE_LOCK_PATH). A
# conflicting job exits cleanly with skipped_lock_held. Each acquired pipeline
# run writes a processing_log row with a run_id and per-stage statuses.

# Individual stages
python -m cli ingest-incremental --min-interval-seconds 10800
python -m cli scrape-sites --max-pages 5
python -m cli post-process --limit 2000
python -m cli dedupe
python -m cli embed
python -m cli analytics
python -m cli job-alerts
python -m cli drift
python -m cli train-ranking --days-back 30
```

### Incremental dedupe (PIPE-02)

`run_incremental_dedup()` pages new jobs by `JobPost.id` (keyset batches, so a
backlog larger than `batch_size` is never skipped) and persists each job's
128-permutation MinHash signature in `job_dedupe_map.minhash_signature`.
Later runs load stored signatures instead of re-reading and re-hashing
baseline descriptions; legacy rows are backfilled once on the next run.

- `NEXTSTEP_DEDUPE_POLICY=flag` (default): duplicate pairs are written with
  `status=pending` for admin review (`/api/admin/dedup/candidates`).
- `NEXTSTEP_DEDUPE_POLICY=auto_merge`: duplicates at or above
  `NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD` (default `0.95`) are written as
  `merged` and the duplicate job is deactivated (`is_active=false`); weaker
  matches remain `pending`. Eligible existing `pending` rows are resolved the
  same way on each run.
- `NEXTSTEP_DEDUPE_BASELINE_LIMIT`: optional cap on how many recent baseline
  jobs are loaded into the in-memory LSH index (`0` or unset = all history).
- Invalid policy, threshold, or `batch_size <= 0` raises `ValueError` and is
  recorded as a failed `dedupe` stage by the pipeline.

### Failure semantics (PIPE-03)

- `run_incremental_sources()` returns a per-source report:
  `status` (`success`/`degraded`/`error`), `ingested`,
  `successful_sources`, `degraded_sources`, `failed_sources`,
  `duration_seconds`, and `results`. Each source entry includes `status`,
  `inserted`/`ingested`, `duration_seconds`, `pages`, `http_status`,
  `http_errors`, and `error`. `IngestionState.status` and
  `meta_json["last_run"]` record the same summary; a failed source rolls back
  its session and does not stop later sources.
- `scrape_site()` and `scrape_all_sites()` report `pages`,
  `duration_seconds`, `http_status`, `error`, and per-site `status`. A 429 or
  other HTTP failure on one page/detail marks that site `degraded` (or `error`
  when the first listing page fails); the aggregate report is `degraded` if
  any site is degraded/failed and `error` only when every site failed.
- Pipeline step status follows the source result: all sources failing is
  `error`, partial failure (including HTTP 429) is `degraded`, and pipeline
  overall status is `error` if any stage errored, otherwise `degraded` if any
  stage degraded. Steps after a failed/degraded stage still run so each stage
  is captured in the same `ProcessingLog` row; strict mode fails on `error`
  (`strict_degraded=True` also fails on `degraded`). Details are persisted in
  `processing_log.results.details.steps` (including source/site reports).
- `process_job_posts()` wraps each job in a savepoint. A malformed row is
  rolled back alone and recorded in `failures` (job id + error, first 20 kept)
  with `failed` count; healthy rows are committed. Status is `degraded` when
  some rows fail and `error` when all selected rows fail.
- Admin ingestion endpoints and `python -m cli ingest` / `ingest-incremental`
  log the detailed report status rather than unconditional success.

### Migrations and runtime checks (PIPE-05)

- `alembic heads` reports a single head (`e3f4a5b6c7d8`). Before deploying a
  schema change run `python scripts/check_runtime.py` with the production
  interpreter and compare with `alembic -c alembic.ini current` from
  `backend/`. Back up the database before an approved migration.
- Production schema evolution no longer relies on FastAPI startup
  `create_all`; `init_db()` only auto-creates tables for SQLite tests/dev or
  when `NEXTSTEP_STARTUP_CREATE_ALL=1` is explicitly set for a non-production
  database. Scrapers also no longer call `create_all` when connecting.
- `backend/requirements.txt` is the runtime set (pinned to the production venv
  observed 2026-12-20), `requirements-dev.txt` holds test/lint tools, and
  `requirements-optional.txt` holds optional integration/visualization
  packages. `scripts/check_runtime.py` reports any missing or
  drifted package and validates the Alembic CLI without changing state.
- Fresh full-chain migration tests live in
  `backend/tests/test_migration_chain.py` (upgrade head -> downgrade base ->
  re-upgrade on SQLite).
- EMB-01 canonical embedding identity is stored in `embedding_models` (seeded
  with `e5-small-v2` v1, `intfloat/e5-small-v2`, dimension 384; a partial
  unique index permits only one active row). Search reads this metadata, uses
  only canonical rows whose vector length matches the model dimension, and
  includes `embedding_model` metadata in its response.
- Reconcile/backfill embeddings with
  `python -m cli backfill-embeddings` (read-only dry run by default). Review the
  report (legacy alias rows found, usable active job coverage, missing count),
  then run `python -m cli backfill-embeddings --apply [--limit N] [--batch-size
  N]` only with owner approval. The apply path ensures the canonical metadata
  row is active, deletes legacy `intfloat/e5-small-v2` rows, and embeds pending
  active jobs that have usable descriptions under the canonical id.

### Scheduling and stage coverage (PIPE-04)

Before enabling timers, create a private directory outside the web root owned
by the application account (mode 0700). Set `NEXTSTEP_LOCK_DIR` to this same
directory for services and manual jobs. Stop writers before changing the path.
The installer does not repair ownership of lock files. Root-owned files in
`/tmp` can block jobs, and services with private temporary directories cannot
share locks there.

On the NextStep host, set `NEXTSTEP_LOCK_DIR=/home/nextstep.co.ke/.nextstep-locks`
in the shared service environment. The wrapper and the Python jobs must use
the same value. Check the directory is writable as `nexts6451` before enabling
timers. The installer leaves other users' files in `/tmp` alone.

For the scheduled embedding job, `--require-semantic` loads e5 from the local
cache with network downloads disabled by the unit. It rejects missing models,
encoding failures, incomplete batches and vectors that are nonfinite, have the
wrong dimension or lack unit length. Earlier successful batches stay committed.
Fix the cache or runtime before retrying the incremental job. For a one-time
rebuild, back up the embedding tables and sequences, then run
`python -m cli embed --force --batch-size 8 --require-semantic` as the application
user with the service environment. Verify coverage with
`python -m cli backfill-embeddings` (dry run). Check that the database role has
SELECT on `public.embedding_models` and that the report uses the active
registry row. Coverage for all rows includes inactive jobs and blank descriptions.
Use the active jobs with usable text to assess the rebuild.

Enabled scheduled stages are defined in `deploy/systemd/` and installed with
`sudo scripts/install_systemd_units.sh` (owner approval required on the live
host; the script backs up existing units, reloads systemd, enables the seven
timers, and prints `systemctl list-timers`).

| Timer | Cadence (UTC) | Command |
|---|---|---|
| `nextstep-pipeline.timer` | every 6h at 00/06/12/18 | `cli pipeline --scrape --no-ingest --process --dedupe --no-embed --no-analytics --strict` |
| `nextstep-ingestion.timer` | every 4h at 01/05/09/13/17/21 | `cli ingest-incremental --min-interval-seconds 10800` |
| `nextstep-embeddings.timer` | every 30m at :15/:45 | `cli embed --batch-size 8 --require-semantic` |
| `nextstep-job-alerts.timer` | after rollout at :07/:22/:37/:52 | `cli job-alerts` requires the schema at `e3f4a5b6c7d8` |
| `nextstep-analytics.timer` | daily 02:00 | `cli analytics` |
| `nextstep-ranking-train.timer` | Monday 03:00 | `cli train-ranking --days-back 30` |
| `nextstep-drift.timer` | daily 04:00 | `cli drift` |

- Stage decision: the pipeline timer owns scrape + post-process + dedupe;
  ingestion connectors use the dedicated ingestion timer; embeddings,
  analytics, drift, and ranking training each have their own timer so every
  stage has a visible last-run/exit status and is not duplicated in the
  pipeline.
- Every timer service runs through `scripts/run_scheduled_job.sh`, which takes
  the shared non-blocking write lock (`/tmp/nextstep-write.lock`, override
  `NEXTSTEP_WRITE_LOCK_PATH` or `NEXTSTEP_LOCK_DIR`) for the duration of the
  job. Python jobs also take per-job locks and therefore also serialize direct
  CLI invocations; a conflicting run logs `skipped_lock_held` and exits 0.
  Do not set `PrivateTmp=yes` on scheduled job units or they will bypass the
  shared `/tmp` lock.
- Ingestion interval gating: `run_sources()`/`run_incremental_sources()` accept
  `min_interval_seconds` (CLI `--min-interval-seconds`, env
  `NEXTSTEP_INGESTION_INTERVAL_SECONDS`, pipeline
  `--ingestion-interval-seconds`). A source whose `IngestionState.last_run_at`
  is newer than the interval is reported `status=skipped`,
  `reason=interval_not_elapsed` with `remaining_seconds`, and its state is not
  modified; if all sources are skipped the report status is `skipped`. The
  timer interval (4h) is longer than the 3h source interval so scheduled runs
  normally ingest.
- Embedding coverage: `run_incremental_embeddings()` computes and returns
  `coverage` (`model`, `total_jobs`, `embedded_jobs`, `missing_jobs`,
  `jobs_with_text`, `jobs_without_text`, `coverage_pct`), logs an
  `Embedding coverage: ...` line on every run including no-op runs, and the CLI
  prints coverage and stores it in the `embedding` `ProcessingLog`.
### Job alerts and account privacy

After an approved deployment, check `journalctl -u nextstep-job-alerts.service` and the `job_alerts` processing log. On staging use a synthetic verified account, one new matching job and a test mailbox. Compare the preview and first scheduled delivery, then rerun. Expect one in-app notification and at most one email. Check pause, resume, unsubscribe, read state and deletion. Windows are one hour, one day and seven days.

The worker commits the unique alert/job claim, notification and last delivery time before sending email. If a process stops after that commit, an email may be missed. Treat `unknown` as unconfirmed and avoid resending. Keep the ledger when rolling back code. A schema downgrade removes the ledger, opt-in timestamps, certifications, pending requests and publisher expiry evidence. Back up the database before migration and stop the alert timer before recovery.

Old alerts start in-app only. New and edited alerts require both `delivery_methods: ["email"]` and `email_opt_in: true` to enable email. Older pages sent the delivery method automatically. A signed-in owner can also change the preference via `PUT /api/users/job-alerts/{id}/email`. For new mail require an explicit opt-in and a verified account. The worker reports `unverified`, `not_configured`, `sent`, `failed` or `unknown`. Check SMTP and the HTTPS destinations `WEBSITE_URL` and `PASSWORD_RESET_URL` before a test delivery. A signed unsubscribe link pauses one alert and removes email permission.

Verified seekers can request review under Profile and withdraw while pending. `GET /api/users/admin/deletion-requests` lists account IDs and UTC request times for administrators, oldest first, with limit and offset. Recheck the queue before acting. Requests pause all alerts and remove consent. Withdrawal leaves alerts paused. Erasure requires manual approval for one request at a time. There is no automatic deletion timer.

#### Manual account review

1. Use the operator shell in `backend/` with the intended database and active administrator settings. Run `python -m cli review-deletion USER_ID` without flags first. This previews row counts, the account UUID and the exact request timestamp. Match them with the verified request and the review record. Keep the output private.
2. Resolve employer responsibilities, administrator access and unsettled orders before proceeding. The legacy beta tables must be present together or absent together. If only one exists, reconcile it before approval. Review retention needs and any external copies separately. Pause writes and workers during the operation. Take a protected recovery backup. Do not proceed on a withdrawn, stale or disputed request.
3. Only after individual approval, run `python -m cli review-deletion USER_ID --approve-request EXACT_UTC_TIMESTAMP` with the timestamp from that preview. A changed request requires fresh review. Store the successful JSON receipt and approval in an access-controlled log separate from restorable backups. Preserve the receipt for as long as an older copy could be restored. Never include receipts in source control or public reports.
4. Check that the request has left the queue, old sessions fail and the unrelated accounts are unchanged. The transaction removes seeker records, including profile, applications, alerts, recommendations, beta participation and user-linked activity. It keeps fulfilled order records for reconciliation and a disabled account with replaced identifiers to preserve financial links. Unsettled orders block the operation. Public vacancies and market history remain intact. External mail, provider systems and private backups require separate handling. No fixed financial retention interval was specified.

#### Restore before reopening service

Keep the restored database offline with outbound jobs disabled. Apply migrations first. Compare it with the independent approval log, including approvals made after the backup date. For each matching identity, authenticate the receipt and operator approval outside the database. In an isolated maintenance session bound only to the restored copy, pass that completed JSON object as `receipt` to the service below. Do not accept uploaded receipts or run this against the live site.

```python
from app.db.database import SessionLocal
from app.services.account_erasure import reapply_on_restore

with SessionLocal.begin() as db:
    result = reapply_on_restore(db, receipt)
    assert result["applied"]
```

The service checks both numeric ID and original UUID before reconstructing a missing request. It enforces the same eligibility, payment and timestamp checks. Reconcile missing accounts, changed identities, already applied receipts and conflicts manually before reopening. Never substitute a different UUID. Verify that no approved personal data or alert permission has returned. Recheck withdrawals and consent changes since the backup, then restart workers.

### Observability and audit fields (PIPE-06)

Every acquired pipeline run writes an `audit` block into the same
`ProcessingLog` row at `processing_log.results.details.audit` (and returns it
as `result["audit"]`). Progress updates rewrite the row after each stage so a
crash still leaves the last completed stage and its audit snapshot.

- `stages`: one entry per pipeline stage (`ingest_incremental`, `scrape_sites`,
  `post_process`, `dedupe`, `embed`, `analytics`) with `status`,
  `duration_seconds`, `counts_in`, `counts_out`, `failures`, `degraded`, and
  stage-specific `details` (for example `duplicates_found`/`auto_merged` for
  dedupe, `pages` for scraping, `skills_created`/`quality` for post-process).
  Skipped stages have `counts_in`/`counts_out` as `null` and duration `0.0`.
- `failures`: total failed items/sources across stages (an errored stage with
  no per-item counter counts as one).
- `duplicates`: duplicate map counts by status (`by_status`, `pending`,
  `merged`, `duplicate_links`) plus `found_this_run`/`merged_this_run`.
- `confidence`: `quality_score` and `skills` confidence distributions
  (`count`, `avg`, `min`, `max`, `p50`, `p90`).
- `embeddings`: canonical model (`e5-small-v2`, `intfloat/e5-small-v2`, 384
  dims), `mode` (`semantic`/`hash_fallback`), `degraded`, active-job coverage
  counts (`jobs_with_text`, `embedded_active_jobs`, `missing_embedded_jobs`,
  `coverage_pct`), `rows_by_model`, `incompatible_rows`, and `run_pending` /
  `run_processed` when the embed stage ran.
- `models`: algorithm registry versions for ranking, embeddings, and the
  feature contract (`version`, `trained_at`, `artifact_present`,
  `eval_metrics`; artifact paths and environment values are not stored).

`GET /api/admin/pipeline/status` (administrator-only, via
`get_pipeline_status()`) reports the last pipeline run, last successful run by
process type, latest available pipeline audit, latest runs, embedding coverage,
dedupe/confidence summaries, and model versions. It returns only whitelisted
fields: log messages, raw errors, environment values, and credentials are never
included. `status` is `degraded` when the latest pipeline run is missing or not
`success`, or when embeddings are in hash-fallback/degraded mode. Public
`/api/health` remains status and database only (AUD-13).

## Entity Extraction (AUD-26)

The scraper stores raw page text and, when the detail page has one, a real `application_url`. It never guesses an employer and never treats the listing page as the application destination.

Post-ingestion processing (`python -m cli post-process`) runs `app/normalization/entities.py`:

- employer: title `<role> at <company>`, `Company:`/`Employer:` lines, then short lines ending in a legal or institutional suffix;
- location: labelled lines (`Location:`, `Duty Station:`), phrases (`based in Nairobi`, `operates in Kisii County`), then a standalone place line in the first 25 description lines;
- every result keeps a value, confidence and evidence snippet, stored under `JobEntities.entities` alongside skills and education.

Placeholders (`Unknown`, `N/A`, `Why work at ...`, empty location rows) can be replaced on the next post-process or backfill; real and verified links are never overwritten. To repair existing rows, dry run first and only apply with operator approval:

```bash
python -m cli backfill-org-location          # dry run
python -m cli backfill-org-location --apply  # production data change
```

This is a deterministic Kenyan-context layer, not a trained model. A learned NER model can be added behind the same functions once labelled examples exist; it must keep the value/confidence/evidence contract.

### Benchmark and evaluation

The benchmark freezes a stratified sample (source x title shape) and stores only job ids, source, title and a text hash; descriptions stay in the database. Pre-labels come from the same extractor the pipeline uses.

```bash
python -m cli ner-benchmark            # sample 150 and write pre-labels
python -m cli ner-benchmark --refresh  # keep the sample, re-run the extractor
python -m cli ner-review-queue --benchmark <dir> --out <private-queue.jsonl>
python -m cli ner-annotate --benchmark <dir> --queue <private-queue.jsonl> \
  --include-agreements --annotator <reviewer-id> --labels <private-labels.jsonl>
python -m cli ner-annotate             # review all records, or the flagged queue only
python -m cli ner-eval                 # score labels.jsonl, else pre-labels
python -m cli ner-eval --fresh         # re-predict instead of saved predictions
```

Output lives in `backend/var/ner/ner-benchmark-v1/` (gitignored, blocked by the docroot stopgap): `manifest.jsonl`, `predictions.jsonl`, `labels.jsonl`, `summary.json`. A label whose text hash no longer matches is skipped as stale. `ner-eval` prints precision/recall/F1, span exact/overlap and no-entity accuracy. Without `labels.jsonl` it scores the pre-labels, which is self-consistency, **not** model accuracy; run `ner-annotate` first for a real measurement. Benchmark commands must use the service environment (see `AGENTS.md` for the `systemd-run` form).

`ner-review-queue` compares fresh evaluator predictions with the saved benchmark pre-labels and writes one private JSONL row per advert. Rows carry job id, source, status, issue types, current/reference entity values and offsets, and the advert text hash, never descriptions. Evidence failures and missing references get priority 0; value conflicts, missing predictions and extra predictions get priority 1; normalized agreements come last (priority 9). The summary reports counts by status, source and issue. `ner-annotate --queue <file>` walks only `needs_review` rows in queue order (add `--include-agreements` to include the rest) and prints the predicted evidence snippet and reference value where they differ. `--accept-agreements` is an explicit reviewer action: it saves agreement rows with `status: reviewed`, `prefilled: true` and `review_method: queue_agreement` (skipping stale rows whose text hash no longer matches), then leaves the flagged rows for interactive adjudication. Use `--include-agreements` without bulk acceptance to inspect every record individually. `extraction-regression-benchmark` reports `review_methods` and `prefilled_labels` in its label metadata so bulk-confirmed agreements remain visible.

Queue generation rejects incomplete current predictions and mismatching prediction hashes. A missing reference goes to review. Annotation checks the whole queue before writing labels. Rebuild it if a hash is missing or stale, an ID is unknown or an ID appears twice. Bulk acceptance skips inconsistent agreement rows. Use a separate private output path per reviewer and preserve the original predictions.

## Extraction Quality Audit (EXTRACT-05)

`python -m cli quality-audit` reads active, processed posts and prints a JSON report. It only runs SELECT statements and never writes to the database. Use the service environment for the database connection, as in the manual CLI note in [AGENTS.md](../AGENTS.md#operational-log).

- `--source <publisher domain>` limits the audit to one `job_post.source`.
- `--limit N` caps the rows read (default 500).
- `--details` adds per-job findings, each with a check name, severity, evidence, span and recommendation.
- `--out <file>` writes the JSON to a file.

The summary reports pass rate, average score and finding counts per source. A post fails when it has an error-level finding, such as an empty requirements section with source evidence, a CV promotion, a publisher-only skill, or a missing location. Warnings and info items do not fail a post. Checks are deterministic and documented in `backend/app/services/extraction_quality.py`. The audit reports defects. It does not repair them, and any repair needs a separate reviewed change.

### Quality drift (ML-EVAL-12)

`python -m cli quality-drift --reference <old.json> --current <new.json>` compares two saved `quality-audit` reports. It is read-only and needs no database. It exits 1 when a source's rate rose by more than `--max-rise` (default 0.10, absolute) for missing requirements, lost line breaks, boilerplate, publisher-only skills, unsupported skills, location or employer gaps, preferred criteria stored as required, or the failure rate. Sources with fewer than `--min-total` jobs (default 20) in either report are not compared. Ambiguous skills and ranking quality are reported as unavailable, because the audit does not measure them. Use the same extractor configuration and comparable samples for both reports. Check `sources_compared` before interpreting a zero exit code. A source missing from the current file will not raise an alert. An alert clears when a comparable audit returns within the threshold.

### Field-level extraction regression (T-209)

Run from `backend/` with the development environment. The committed baseline uses pattern extraction. An ambient hybrid or SkillNER configuration can load a different matcher and change the scores. Pin the same mode for both runs.

```bash
export SKILL_EXTRACTOR_MODE=patterns
python -m cli extraction-regression --baseline tests/fixtures/extraction_regression/baseline.json
```

Both commands accept a raw report or a complete JSON file saved with `--out`. Exit 2 indicates invalid baseline input or tolerance. Keep the frozen reference separate from new reports. Compare the same source set, labels and extractor configuration. Do not substitute a prediction report for a reviewed reference.

`python -m cli extraction-regression [--fixtures <jsonl>] --baseline <json> [--tolerance 0.02] [--out <file>]` evaluates the production extractors on frozen labelled fixtures and gates against a saved baseline. It needs no database and is read-only. Without `--baseline` it prints the report and exits 0; with a baseline it exits 1 when any field or source metric drops by more than `--tolerance`.

- Fields: `organization` and `location` (one value or none), `skills` (canonical role-section skill names) and `requirements` (requirement section lines). Each field reports precision, recall, F1, coverage (expected documents with a prediction), evidence support, missing fields and `boundary_accuracy`, overall and by source. Boundary accuracy catches an extra line from another section such as "About" entering the requirements span, or a missing or extra value, and exact-set mismatches for skills. The gate checks both overall and per-source metrics, and fails if a baseline field or source loses expected `documents` or `gold` items, naming the source, field and metric in each regression.
- Evidence checks: entities need a source snippet containing the value in the declared field. When present, the offsets must locate the value in that same field; when source text is glued, spans are also checked against the segmented description variant. Partial or malformed offsets fail. Skills need the matched snippet at its offsets and evidence that actually supports the canonical skill name via its name, aliases or patterns (for example "database" supporting "database management"); requirements need their lines inside the recorded span.
- Fixtures: `backend/tests/fixtures/extraction_regression/fixtures.jsonl` holds seven synthetic adverts covering five sources: the four publisher domains identified in the local benchmark (`myjobmag.co.ke`, `brightermonday.co.ke`, `jobwebkenya.com`, `runinga.com`) and the government connector (`gov_careers`). They include reviewed Front Office and Reservations layouts and a no-heading control. `baseline.json` is the current frozen report. No real applicant or contact data is included.
- ML-EVAL-01 labels: `python -m cli extraction-regression-benchmark [--benchmark <dir>] [--labels <jsonl>] [--baseline <json>] [--tolerance 0.02] [--allow-prelabels] [--out <file>]` loads the frozen benchmark manifest, verifies each job's text hash against the database read-only, and scores the extractors against reviewed labels (`labels.jsonl` by default). The adapter reads top-level organization and location values and includes skills and requirements only when provided, so entity-only labels do not penalise unlabelled skills or requirements. Stale hashes, skipped labels and labels for jobs absent from the manifest are ignored before status validation. Missing reviewed labels exit 1. `--allow-prelabels` falls back to `predictions.jsonl`; its status is reported as `predicted` and the score is self-consistency only, not accuracy. Run database-backed commands in the service environment (see [AGENTS.md](../AGENTS.md#operational-log)).
- Limits: ML-EVAL-01 human review is still pending, so there is no `labels.jsonl` evidence yet and the reviewed two adverts exist only as free-text readings in `docs/vacancy-extraction-review.md`. The frozen 150-advert benchmark predates the government connector and contains only the four publisher sources; government coverage is currently in the synthetic fixture. A read-only self-consistency replay of the 150 pre-labels on 1 January 2027 scored 150 documents by source but cannot be reported as accuracy. A degraded copy of the fixtures makes `extraction-regression` exit 1 with the regressed fields named.

#### Reviewed-label acceptance

On 1 January 2027 an in-memory SQLite replay passed all seven synthetic adverts across five sources through the benchmark command. Missing labels returned 1, matching labels returned 0 and changing one Nairobi label to Mombasa returned 1. Location precision and recall fell from 1.0 to 0.8333. These checks exercise the input format and gate.

The read-only pattern replay on 1 January matched all 150 hashes. Comparing current results with the original predictions flagged 92 value differences (89 locations and three employers) and 15 unsupported location snippets. Three records had both issues. The private queue puts evidence cases first, other differences second and the 46 agreements last. Agreement still needs review.

| Source | Frozen adverts | Flagged for review |
| --- | ---: | ---: |
| BrighterMonday | 24 | 1 |
| JobWebKenya | 45 | 37 |
| MyJobMag | 63 | 59 |
| Runinga | 18 | 7 |
| Total | 150 | 104 |

Before EXTRACT-04 the span locator preferred the title even when the evidence selector chose a description line. Verify the field, text variant and supporting occurrence together before changing an extractor.

Update, 1 January 2027: on branch `feat/EXTRACT-04-hybrid-evidence` entity evidence, field and offsets now describe the same source occurrence. A read-only replay of the same 150 pattern-mode records matched all hashes and produced zero unsupported snippets, with location evidence support 1.0 overall and for every source. The 15 evidence cases are no longer flagged; 92 value or boundary differences remain (89 location and three organization: 56 MyJobMag, 33 JobWebKenya and three Runinga). Location precision, recall, F1 and predicted values are unchanged. The frozen fixture baseline was not regenerated and `extraction-regression` stays exit 0. Human review of the remaining differences and reviewed `labels.jsonl` are still pending.

Update, 1 January 2027: branch `feat/ML-EVAL-01-review-workflow` (stacked on `feat/EXTRACT-04-hybrid-evidence`) adds the prioritized queue and focused annotation workflow. A read-only production replay matched all 150 hashes and produced 92 `needs_review` rows (56 MyJobMag, 33 JobWebKenya, three Runinga) and 58 `agreement` rows (24 BrighterMonday, 12 JobWebKenya, seven MyJobMag, 15 Runinga). The issues were 85 location extra predictions, four location value conflicts, two organization value conflicts and one organization missing prediction. No `labels.jsonl` was written, no baseline was changed and reviewed-label acceptance is still pending; the queue is a review aid, not a reference set.

For ML-EVAL-01, use a private copy of the matching catalogue. Build a private queue with `python -m cli ner-review-queue --benchmark <dir> --out <private-queue.jsonl>` and have reviewers run `python -m cli ner-annotate --benchmark <dir> --queue <private-queue.jsonl> --accept-agreements --annotator <reviewer-id>` with separate private label files via `--labels`. Reviewers should inspect every flagged row and spot-check bulk-confirmed agreements; `review_method` and `prefilled` record that path. Use `--include-agreements` instead of bulk acceptance for individual review of all records. Reconcile disagreements before using the adjudicated file. Run `python -m cli extraction-regression-benchmark --benchmark <dir> --labels <adjudicated.jsonl> --out <private-report.json>` without enabling pre-labels. Check the reviewed flag, `review_methods`, `prefilled_labels`, counts by source, missing labels and stale hashes before accepting the reference. The original manifest contains 63 MyJobMag, 45 JobWebKenya, 24 BrighterMonday and 18 Runinga records. Record exclusions and holdout membership. Compare subsequent runs with the reviewed reference via `--baseline`. Keep raw labels, queues and reports outside Git and the public document root.

## Known Failure Modes
- Scraper 403/429 responses (rate limits, selector drift).
- Database lock timeouts during batch writes.
- Embedding refresh failures (model download or GPU/CPU memory).
- Analytics refresh returning empty aggregates (missing entities).

## Initial Triage
- Check processing logs and error traces.
- Verify last processed watermark (T-601).
- Re-run targeted stage via CLI with smaller batch sizes.

## Rollback Notes
- Preserve raw scrape outputs.
- Revert to last known good analytics snapshot if aggregates are empty.
- Disable flaky source entries in `backend/app/ingestion/sources.yaml`.

## Next Additions
- Define runbooks for drift thresholds, evidence tracking, and regression suites.
- Document alert routing and escalation paths.

## Recheck selected publisher closures

Use the backend service environment and application user from the deployment guide. From `backend/`, run `python -m cli recheck-expiry 123 456` with the reviewed posting IDs in place of the examples. Each run accepts 1–60 IDs. The default dry run reads publisher pages and prints statuses without changing records. Check for the expected IDs and review `expired` and `directory` observations separately.

For an approved update with a verified backup, repeat the command with `--apply`. It checks the pages again. Only an explicit MyJobMag expiry banner on a successful listing response can set `expiry_observed_at` and `expiry_evidence`. The observation time is UTC. Original text, links, discovery times and active flags stay intact. Updated rows are excluded by the existing seeker filter. A repeat run skips them.

BrighterMonday listing links qualify for `directory` only after up to three permanent redirects (301 or 308) on the same HTTPS origin through listing paths to `/jobs` or `/jobs/` with a final 200. The worker records `directory_observed_at` separately. Search and the public redirect suppress the broken fallback while the detail page stays available. A distinct application or source link takes precedence. If the original listing recovers, verify the specific vacancy and review the observation before clearing it.

An unsupported URL, temporary redirect, oversized page, fetch failure or missing notice cannot establish vacancy status. A 429 ends the batch. Respect the publisher's retry guidance before revisiting unchecked IDs. Check the returned `updated` IDs and rerun guest searches. If evidence is disputed, compare the affected IDs with the private pre-update archive and review the current publisher page before correcting those fields.
