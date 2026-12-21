# Deployment

This is the canonical deployment document for Next Step.

If this file disagrees with older deployment notes in the repo, follow this file.

## Production Topology

- Domain: `nextstep.co.ke`
- Repo root: `/home/nextstep.co.ke/public_html`
- Frontend docroot (intended): `/home/nextstep.co.ke/public_html/frontend`
- Frontend docroot (live as of 2026-12-10): `/home/nextstep.co.ke/public_html`, protected by a root `.htaccess` allow-list stopgap. See AUD-01 in `AGENTS.md`. Change the vhost docroot to `frontend/` and then remove the stopgap.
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
  - `nextstep-embeddings.timer` (every 30m at :15/:45 UTC): `python -m cli embed --batch-size 64`. Every run logs and returns embedding coverage (`model`, `total_jobs`, `embedded_jobs`, `missing_jobs`, `jobs_with_text`, `jobs_without_text`, `coverage_pct`), including no-op runs; CLI prints coverage and stores it in the `embedding` `ProcessingLog`.
  - `nextstep-analytics.timer` (daily 02:00 UTC): `python -m cli analytics`.
  - `nextstep-ranking-train.timer` (daily 03:00 UTC): `python -m cli train-ranking --days-back 30`.
  - `nextstep-drift.timer` (daily 04:00 UTC): `python -m cli drift`.
- Write concurrency is controlled by two levels of non-blocking `fcntl.flock` locks. `scripts/run_scheduled_job.sh` takes the shared write lock (`/tmp/nextstep-write.lock`, override `NEXTSTEP_WRITE_LOCK_PATH` or `NEXTSTEP_LOCK_DIR`) and exports `NEXTSTEP_WRITE_LOCK_HELD=1`; Python CLI/jobs also take the shared lock when invoked directly and always take a per-job lock (`/tmp/nextstep-<job>.lock`; pipeline uses `/tmp/nextstep-pipeline.lock`, override `NEXTSTEP_PIPELINE_LOCK_PATH`). A job that conflicts with another writer exits 0 with `skipped_lock_held` (pipeline returns `status=skipped`), so no two scheduled jobs write concurrently. Job units must not set `PrivateTmp=yes` or they would bypass the shared `/tmp` locks.
- Install or reconcile the repo-managed units on the live host with owner approval only: `sudo scripts/install_systemd_units.sh` (backups existing units, renders repo paths/user, `daemon-reload`, enables timers, prints `systemctl list-timers`). Verify with `systemctl list-timers --all 'nextstep-*'`. As of PIPE-04 the live host still only had `nextstep-pipeline.timer`; installing the new timers is an owner-approved operational step, not part of the code deploy.
- Incremental dedupe keeps the default review policy (`NEXTSTEP_DEDUPE_POLICY=flag`, duplicates stay `pending` for admin review). Set `NEXTSTEP_DEDUPE_POLICY=auto_merge` to merge high-confidence duplicates automatically (threshold `NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD`, default `0.95`), which also resolves eligible existing `pending` rows. `NEXTSTEP_DEDUPE_BASELINE_LIMIT` optionally caps how many recent baseline jobs enter the LSH index. Migration `b9c0d1e2f3a4` adds `job_dedupe_map.minhash_signature` for persisted signatures.
- Source failures are explicit (PIPE-03): `run_incremental_sources()` returns a report with overall `status` (`success`/`degraded`/`error`), `ingested`, and per-source `status`, `inserted`, `duration_seconds`, `pages`, `http_status`, `http_errors`, and `error`; `scrape_site`/`scrape_all_sites` report the same fields per site. Pipeline stages mirror those statuses (`error` when all sources fail, `degraded` for partial failures), later stages still run for auditability, and `--strict` fails the run on `error` (`strict_degraded=True` also fails on `degraded`). Post-processing uses a per-job savepoint and reports `failed`/`failures` without discarding healthy rows.
- Pipeline observability (PIPE-06): each `pipeline_incremental` `processing_log` row stores `results.details.audit` with per-stage `counts_in`/`counts_out`, durations, failures, duplicate counts, confidence distributions, embedding model/dimension/degraded state and coverage, and model registry versions. `GET /api/admin/pipeline/status` (administrator-only) returns coverage, last successful runs per process type, latest audit, and model state without exposing env values, log messages, raw driver errors, or credentials. Public `/api/health` stays status/database only.

No Celery worker or beat units are installed on the live server (checked 2026-12-10). The Celery units in `deploy/systemd/` and `docs/operations.md` are not in use.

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
   - `git pull origin main`
2. Ensure the runtime exists:
   - `bash scripts/setup_prod_environment.sh`
3. Load env for one-off commands:
   - `set -o allexport; source /home/nextstep.co.ke/.env; set +o allexport`
4. Run migrations carefully:
   - `cd /home/nextstep.co.ke/public_html/backend`
   - `/home/nextstep.co.ke/.venv/bin/alembic -c alembic.ini current`
   - If multiple heads exist, inspect before upgrading.
5. Restart app services:
   - `sudo systemctl restart nextstep-backend.service` (the pipeline timer picks up new code on its next run)
   - After the first deploy containing PIPE-04, the owner must separately approve and run `sudo scripts/install_systemd_units.sh` to install/refresh all `nextstep-*.service`/`.timer` units and enable the ingestion, embeddings, analytics, drift, and ranking timers.
6. Verify:
   - `curl http://127.0.0.1:8010/health`
   - `curl http://127.0.0.1:8010/api/search?limit=1`
   - `curl https://nextstep.co.ke/api/health`
   - `curl https://nextstep.co.ke/api/search?limit=1`
   - `systemctl list-timers --all 'nextstep-*'` shows all six timers with distinct schedules.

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
- `/etc/systemd/system/nextstep-analytics.service`
- `/etc/systemd/system/nextstep-analytics.timer`
- `/etc/systemd/system/nextstep-ranking-train.service`
- `/etc/systemd/system/nextstep-ranking-train.timer`
- `/etc/systemd/system/nextstep-drift.service`
- `/etc/systemd/system/nextstep-drift.timer`
- `/usr/local/lsws/conf/vhosts/nextstep.co.ke/vhost.conf`

`scripts/install_systemd_units.sh` renders these repo units into `/etc/systemd/system` and enables the six timers; live host approval is required before running it.

## Known Operational Issue

Alembic currently has a multi-head / duplicate-table mismatch in production history. Do not assume `alembic upgrade head` is safe without checking current revision state first.
