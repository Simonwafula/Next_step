# Deployment

This is the canonical deployment document for Next Step.

If this file disagrees with older deployment notes in the repo, follow this file.

## Production Topology

- Domain: `nextstep.co.ke`
- Repo root: `/home/nextstep.co.ke/public_html`
- OpenLiteSpeed serves `/home/nextstep.co.ke/public_html/frontend`. The repository root and its old allow-list file are outside the document root.
- Shared env file: `/home/nextstep.co.ke/.env`
- Python runtime: `/home/nextstep.co.ke/.venv`
- App user/group: `nexts6451:nexts6451` (the `User=` of the live systemd units)
- Backend bind address: `127.0.0.1:8010`
- Reverse proxy: OpenLiteSpeed vhost for `nextstep.co.ke`

## Live Services

- `nextstep-backend.service`: the FastAPI app on `127.0.0.1:8010`, working directory `public_html/backend`
- Scheduled jobs (PIPE-04) are one-shot systemd services wrapped by `scripts/run_scheduled_job.sh`; timers and calendars are defined in `deploy/systemd/`:
  - `nextstep-pipeline.timer` (every 6h at 00/06/12/18 UTC): `python -m cli pipeline --scrape --no-ingest --process --dedupe --no-embed --no-analytics --strict`. Runs scrape, post-process, and dedupe only; ingestion, embeddings, and analytics have dedicated timers so they are not duplicated.
  - `nextstep-ingestion.timer` (every 4h at 01/05/09/13/17/21 UTC): `python -m cli ingest-incremental --min-interval-seconds 10800`. Each source is skipped while its `IngestionState.last_run_at` is newer than the interval (override with `--min-interval-seconds` or `NEXTSTEP_INGESTION_INTERVAL_SECONDS`); all-skipped runs report `status=skipped`.
  - `nextstep-embeddings.timer` (every 30m at :15/:45 UTC): `python -m cli embed --batch-size 8 --require-semantic`. Every run logs and returns embedding coverage (`model`, `total_jobs`, `embedded_jobs`, `missing_jobs`, `jobs_with_text`, `jobs_without_text`, `coverage_pct`), including no-op runs; CLI prints coverage and stores it in the `embedding` `ProcessingLog`.
  - **Pending rollout** — `nextstep-job-alerts.timer` runs `python -m cli job-alerts` at minutes 07, 22, 37 and 52. It creates in-app notifications. Email also requires explicit consent, a verified account and SMTP.
  - `nextstep-analytics.timer` (daily 02:00 UTC): `python -m cli analytics`.
  - `nextstep-ranking-train.timer` (Monday 03:00 UTC): `python -m cli train-ranking --days-back 30`.
  - `nextstep-drift.timer` (daily 04:00 UTC): `python -m cli drift`.
- Write concurrency is controlled by two levels of non-blocking `fcntl.flock` locks. `scripts/run_scheduled_job.sh` takes the shared write lock (`/tmp/nextstep-write.lock`, override `NEXTSTEP_WRITE_LOCK_PATH` or `NEXTSTEP_LOCK_DIR`) and exports `NEXTSTEP_WRITE_LOCK_HELD=1`; Python CLI/jobs also take the shared lock when invoked directly and always take a per-job lock (`/tmp/nextstep-<job>.lock`; pipeline uses `/tmp/nextstep-pipeline.lock`, override `NEXTSTEP_PIPELINE_LOCK_PATH`). A job that conflicts with another writer exits 0 with `skipped_lock_held` (pipeline returns `status=skipped`), so no two scheduled jobs write concurrently. Job units must not set `PrivateTmp=yes` or they would bypass the shared `/tmp` locks.
- Set `NEXTSTEP_LOCK_DIR` to a shared application-owned directory outside the web root (mode 0700) in the service environment. Confirm the local e5 model cache works with offline inference. Install or reconcile the repo-managed units with owner approval using `sudo scripts/install_systemd_units.sh` (backups existing units, renders repo paths/user, `daemon-reload`, enables timers, prints `systemctl list-timers`). Verify with `systemctl list-timers --all 'nextstep-*'`. The embedding timer runs in offline mode and rejects fallback vectors. See the [runbook](runbook.md) for recovery and coverage checks.
- Incremental dedupe keeps the default review policy (`NEXTSTEP_DEDUPE_POLICY=flag`, duplicates stay `pending` for admin review). Set `NEXTSTEP_DEDUPE_POLICY=auto_merge` to merge high-confidence duplicates automatically (threshold `NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD`, default `0.95`), which also resolves eligible existing `pending` rows. `NEXTSTEP_DEDUPE_BASELINE_LIMIT` optionally caps how many recent baseline jobs enter the LSH index. Migration `b9c0d1e2f3a4` adds `job_dedupe_map.minhash_signature` for persisted signatures.
- Source failures are explicit (PIPE-03): `run_incremental_sources()` returns a report with overall `status` (`success`/`degraded`/`error`), `ingested`, and per-source `status`, `inserted`, `duration_seconds`, `pages`, `http_status`, `http_errors`, and `error`; `scrape_site`/`scrape_all_sites` report the same fields per site. Pipeline stages mirror those statuses (`error` when all sources fail, `degraded` for partial failures), later stages still run for auditability, and `--strict` fails the run on `error` (`strict_degraded=True` also fails on `degraded`). Post-processing uses a per-job savepoint and reports `failed`/`failures` without discarding healthy rows.
- Pipeline observability (PIPE-06): each `pipeline_incremental` `processing_log` row stores `results.details.audit` with per-stage `counts_in`/`counts_out`, durations, failures, duplicate counts, confidence distributions, embedding model/dimension/degraded state and coverage, and model registry versions. `GET /api/admin/pipeline/status` (administrator-only) returns coverage, last successful runs per process type, latest audit, and model state without exposing env values, log messages, raw driver errors, or credentials. Public `/api/health` stays status/database only.

Six timers are deployed. The seventh is the proposed job alert schedule. Check their last result in the journal or the admin pipeline report. A request to the retired `POST /api/workflow/schedule-workflow` returns 410 for administrators.

The backend should remain bound to localhost only. Public access should go through LiteSpeed.

## LiteSpeed Routing

The `nextstep.co.ke` vhost should:

- serve `/` from the frontend docroot
- proxy `/api/` to `127.0.0.1:8010` (live: works)
- proxy `/r/apply/` to `127.0.0.1:8010` for employer apply redirects (live: works; other `/r/` paths are not routed)
- public status is `https://nextstep.co.ke/api/health`, served through the existing `/api/` proxy (AUD-13). It returns `{"status", "database", "timestamp"}` only: 200 when the API and database are up, 503 `degraded` when the database is unreachable, and LiteSpeed's 503 when the backend is down. It is sent with `Cache-Control: no-store`.
- `/health` and `/health/detailed` stay local-only (`127.0.0.1:8010`); do not route them publicly. `/health/detailed` reports the database type and error class for operators.

## Standard Deploy Procedure

1. Update the repo:
   - `cd /home/nextstep.co.ke/public_html`
   - `git pull --ff-only origin main`
2. Check the existing runtime. Only run `bash scripts/setup_prod_environment.sh` as the application user for an approved runtime installation or update.
3. Load env for one-off commands:
   - `set -o allexport; source /home/nextstep.co.ke/.env; set +o allexport`
4. Run runtime preflight and migrations carefully:
   - `cd /home/nextstep.co.ke/public_html`
   - `/home/nextstep.co.ke/.venv/bin/python scripts/check_runtime.py`
   - `(cd backend && /home/nextstep.co.ke/.venv/bin/python -m alembic -c alembic.ini heads)` (must show one head)
   - `cd /home/nextstep.co.ke/public_html/backend`
   - Compare `/home/nextstep.co.ke/.venv/bin/alembic -c alembic.ini current` with the release head. Review pending migrations and back up the database before an approved upgrade.
   - If the runtime venv lacks `alembic`, stop: installing it or changing the runtime venv requires owner approval (PIPE-05 / AUD-21).
   - PostgreSQL schema evolution is owned by Alembic. Startup `init_db()` skips `create_all` on non-SQLite databases unless `NEXTSTEP_STARTUP_CREATE_ALL=1` is set (development-only escape hatch).
5. Restart app services:
   - `sudo systemctl restart nextstep-backend.service` (the pipeline timer picks up new code on its next run)
   - The six existing timers are installed. Reconcile changed unit templates separately with owner approval.
6. Verify:
   - `curl http://127.0.0.1:8010/health`
   - `curl http://127.0.0.1:8010/api/search?limit=1`
   - `curl https://nextstep.co.ke/api/health`
   - `curl https://nextstep.co.ke/api/search?limit=1`
   - `systemctl list-timers --all 'nextstep-*'` should show six timers before alert rollout and seven afterwards.

## Source of Truth Files

Repo-managed references:

- `scripts/bootstrap_prod.sh` (canonical production bootstrap)
- `scripts/setup_prod_environment.sh` (supporting helper for runtime setup)
- `scripts/run_scheduled_job.sh` (shared write-lock wrapper used by all timer units)
- `scripts/install_systemd_units.sh` (owner-approved installer that reconciles live units with `deploy/systemd/`)
- `deploy/systemd/` (all `nextstep-*.service` and `.timer` units)
- `scripts/legacy/deploy-to-cyberpanel.sh` (legacy reference)
- `scripts/legacy/deploy_upgrades.sh` (legacy reference)

Live server files:

- `/etc/systemd/system/nextstep-backend.service`
- `/etc/systemd/system/nextstep-pipeline.service`
- `/etc/systemd/system/nextstep-pipeline.timer`
- `/etc/systemd/system/nextstep-ingestion.service`
- `/etc/systemd/system/nextstep-ingestion.timer`
- `/etc/systemd/system/nextstep-embeddings.service`
- `/etc/systemd/system/nextstep-embeddings.timer`
- `/etc/systemd/system/nextstep-job-alerts.service`
- `/etc/systemd/system/nextstep-job-alerts.timer`
- `/etc/systemd/system/nextstep-analytics.service`
- `/etc/systemd/system/nextstep-analytics.timer`
- `/etc/systemd/system/nextstep-ranking-train.service`
- `/etc/systemd/system/nextstep-ranking-train.timer`
- `/etc/systemd/system/nextstep-drift.service`
- `/etc/systemd/system/nextstep-drift.timer`
- `/usr/local/lsws/conf/vhosts/nextstep.co.ke/vhost.conf`

`scripts/install_systemd_units.sh` renders these repo units into `/etc/systemd/system` and enables the seven timers; live host approval is required before running it.

## Migrations and runtime checks (PIPE-05 / EMB-01)

- Alembic has one head (`f0a1b2c3d4e6`). Revision `a8b9c0d1e2f3` merges the former `f6a7b8c9d0e1` and `7e3a2b1c8d5f` heads and enforces one `job_embeddings(job_id, model_name)` row with supporting model index; `b9c0d1e2f3a4` adds `job_dedupe_map.minhash_signature`; `d5e6f7a8b9c0` (EMB-01) adds the `embedding_models` metadata table seeded with the single active canonical model `e5-small-v2` v1 (`intfloat/e5-small-v2`, 384 dims) and deletes legacy `intfloat/e5-small-v2` rows from `job_embeddings` (affected jobs are re-embedded under the canonical id by `backfill-embeddings --apply` or the next incremental embed run). `e1f2a3b4c5d6` (TODO-F03) adds the `job_alert_delivery` ledger with a unique `(alert_id, job_post_id)` index so job-alert timer runs are idempotent.
- Fresh upgrade/downgrade/re-upgrade chain is covered by `backend/tests/test_migration_chain.py` and the per-revision migration tests on SQLite (PIPE-01/02/EMB-01 also verified on a temporary PostgreSQL 16 cluster).
- Canonical embedding identity (EMB-01): `embedding_models` has a partial unique index allowing one active row; `get_active_embedding_model(db)` reads that metadata (falling back to the algorithm registry), and search filters `job_embeddings` by the active model name and expected dimension, returning `embedding_model` metadata in the response. `python -m cli backfill-embeddings` is a dry-run by default; add `--apply` (optionally `--limit`/`--batch-size`) after owner approval to delete legacy alias rows and embed pending active jobs with usable descriptions.
- `python scripts/check_runtime.py` is the read-only preflight: it compares installed distributions with `backend/requirements.txt` and runs `python -m alembic -c backend/alembic.ini heads` to verify Alembic is importable and reports one head. `--json` emits machine-readable output.
- The OPS-27 runtime check passed all 50 requirements and found one Alembic head at `d0e1f2a3b4c5`. The preflight reads migration files. Use `alembic current` to check the database itself. OPS-30 applied all four subsequent revisions through `e3f4a5b6c7d8` on 2 January 2027. The job alert timer remains a separate staging decision.

### OPS-27 audit and CV release

Apply the four revisions after `d5e6f7a8b9c0` before loading the application. They add `users.token_version`, the salary confidence log, the consumed refresh token table and a 64-character `job_post.url_hash`. From OPS-27 at `d0e1f2a3b4c5`, apply `e7f8a9b0c1d2` (certifications), `e1f2a3b4c5d6` (alert ledger and opt-in time), `e2f3a4b5c6d7` (deletion requests) and `e3f4a5b6c7d8` (nullable publisher expiry evidence and observation time). Migrate before starting API and ingestion workers. Existing vacancies keep their current status. The PostgreSQL upgrade preserves existing accounts, fingerprints and dedupe decisions. New connector writes use SHA-256. Both connector readers accept legacy fingerprints. No catalogue rewrite is required.

Refresh credentials are issued only in the HttpOnly cookie. A refresh records a digest of its signed claims in the same transaction that updates the login timestamp. A second use returns 401. Successful refreshes remove expired entries after a short grace period. A password reset consumes the account version atomically. Sign-out or a password change revokes all existing sessions for that account. Browser clients should share concurrent refresh requests and use the replacement cookie.

The normal request cap is 1 MiB. The CV preview route accepts a 2 MiB file with up to 64 KiB of multipart overhead. Preview is authenticated and import requires a separate review and apply step.

For rollback, keep the expanded schema when reverting application code. Reverting to pre-revocation code loses server-side revocation enforcement. Do not narrow the fingerprint column after new hashes have been written. A schema rollback would also discard the salary and token logs. Use the verified private archive for recovery if required.

## Guest search index

Revision `e4f5a6b7c8d9` follows the publisher expiry columns. It uses the existing PostgreSQL `pg_trgm` extension and builds `idx_job_post_advert_trgm` concurrently on `coalesce(description_clean, description_raw)`. SQLite needs no schema change. Check available storage and verify a recent private backup before upgrading. Run the migration before deploying the query change.

Confirm the index is valid in `pg_index` and inspect the combined keyword search plan. An interrupted concurrent build can leave an invalid index. Inspect its definition and validity before an approved concurrent removal and retry. The prior application can run with the index present. Downgrading this revision removes only that index.

## Directory redirects

Apply `f0a1b2c3d4e6` after `e4f5a6b7c8d9` before restarting the API. It adds nullable `job_post.directory_observed_at`. Existing rows are unchanged until [publisher rechecks](runbook.md#recheck-selected-publisher-closures) record evidence. Keep the column on application rollback to preserve that evidence.
