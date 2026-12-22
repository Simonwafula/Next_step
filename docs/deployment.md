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
- `nextstep-pipeline.timer` → `nextstep-pipeline.service`: runs every 6 hours as `python -m cli pipeline --scrape --no-ingest --process --dedupe --no-embed --analytics`. Pipeline runs are serialized by a non-blocking file lock (default `/tmp/nextstep-pipeline.lock`, override with `NEXTSTEP_PIPELINE_LOCK_PATH`); a run that overlaps another exits cleanly with `skipped_lock_held`.
- Incremental dedupe keeps the default review policy (`NEXTSTEP_DEDUPE_POLICY=flag`, duplicates stay `pending` for admin review). Set `NEXTSTEP_DEDUPE_POLICY=auto_merge` to merge high-confidence duplicates automatically (threshold `NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD`, default `0.95`), which also resolves eligible existing `pending` rows. `NEXTSTEP_DEDUPE_BASELINE_LIMIT` optionally caps how many recent baseline jobs enter the LSH index. Migration `b9c0d1e2f3a4` adds `job_dedupe_map.minhash_signature` for persisted signatures.
- Source failures are explicit (PIPE-03): `run_incremental_sources()` returns a report with overall `status` (`success`/`degraded`/`error`), `ingested`, and per-source `status`, `inserted`, `duration_seconds`, `pages`, `http_status`, `http_errors`, and `error`; `scrape_site`/`scrape_all_sites` report the same fields per site. Pipeline stages mirror those statuses (`error` when all sources fail, `degraded` for partial failures), later stages still run for auditability, and `--strict` fails the run on `error` (`strict_degraded=True` also fails on `degraded`). Post-processing uses a per-job savepoint and reports `failed`/`failures` without discarding healthy rows.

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
4. Run runtime preflight and migrations carefully:
   - `cd /home/nextstep.co.ke/public_html`
   - `/home/nextstep.co.ke/.venv/bin/python scripts/check_runtime.py`
   - `/home/nextstep.co.ke/.venv/bin/python -m alembic -c backend/alembic.ini heads` (must show one head)
   - `cd /home/nextstep.co.ke/public_html/backend`
   - `/home/nextstep.co.ke/.venv/bin/alembic -c alembic.ini upgrade heads`
   - If the runtime venv lacks `alembic`, stop: installing it or changing the runtime venv requires owner approval (PIPE-05 / AUD-21).
   - PostgreSQL schema evolution is owned by Alembic. Startup `init_db()` skips `create_all` on non-SQLite databases unless `NEXTSTEP_STARTUP_CREATE_ALL=1` is set (development-only escape hatch).
5. Restart app services:
   - `sudo systemctl restart nextstep-backend.service` (the pipeline timer picks up new code on its next run)
6. Verify:
   - `curl http://127.0.0.1:8010/health`
   - `curl http://127.0.0.1:8010/api/search?limit=1`
   - `curl https://nextstep.co.ke/api/health`
   - `curl https://nextstep.co.ke/api/search?limit=1`

## Source of Truth Files

Repo-managed references:

- `scripts/bootstrap_prod.sh` (canonical production bootstrap)
- `scripts/setup_prod_environment.sh` (supporting helper for runtime setup)
- `deploy/systemd/`
- `scripts/legacy/deploy-to-cyberpanel.sh` (legacy reference)
- `scripts/legacy/deploy_upgrades.sh` (legacy reference)

Live server files:

- `/etc/systemd/system/nextstep-backend.service`
- `/etc/systemd/system/nextstep-pipeline.service`
- `/etc/systemd/system/nextstep-pipeline.timer`
- `/usr/local/lsws/conf/vhosts/nextstep.co.ke/vhost.conf`

Long term, the repo should generate or fully define the live server files above.

## Migrations and runtime checks (PIPE-05 / EMB-01)

- Alembic has one head (`d5e6f7a8b9c0`). Revision `a8b9c0d1e2f3` merges the former `f6a7b8c9d0e1` and `7e3a2b1c8d5f` heads and enforces one `job_embeddings(job_id, model_name)` row with supporting model index; `b9c0d1e2f3a4` adds `job_dedupe_map.minhash_signature`; `d5e6f7a8b9c0` (EMB-01) adds the `embedding_models` metadata table seeded with the single active canonical model `e5-small-v2` v1 (`intfloat/e5-small-v2`, 384 dims) and deletes legacy `intfloat/e5-small-v2` rows from `job_embeddings` (affected jobs are re-embedded under the canonical id by `backfill-embeddings --apply` or the next incremental embed run). Production `alembic_version` currently has two rows; `alembic upgrade heads` applies the remaining revisions and leaves one current head.
- Fresh upgrade/downgrade/re-upgrade chain is covered by `backend/tests/test_migration_chain.py` and the per-revision migration tests on SQLite (PIPE-01/02/EMB-01 also verified on a temporary PostgreSQL 16 cluster).
- Canonical embedding identity (EMB-01): `embedding_models` has a partial unique index allowing one active row; `get_active_embedding_model(db)` reads that metadata (falling back to the algorithm registry), and search filters `job_embeddings` by the active model name and expected dimension, returning `embedding_model` metadata in the response. `python -m cli backfill-embeddings` is a dry-run by default; add `--apply` (optionally `--limit`/`--batch-size`) after owner approval to delete legacy alias rows and embed pending active jobs with usable descriptions. Production read-only baseline 2026-12-22: 2,801 active jobs with usable descriptions, only 505 (18.0%) embedded canonically `e5-small-v2`, plus 100 legacy `intfloat/e5-small-v2` rows on inactive/no-description jobs; reaching the 95% coverage target requires backfilling about 2,296 jobs, which needs owner approval before applying.
- `python scripts/check_runtime.py` is the read-only preflight: it compares installed distributions with `backend/requirements.txt` and runs `python -m alembic -c backend/alembic.ini heads` to verify Alembic is importable and reports one head. `--json` emits machine-readable output.
- Runtime reconciliation (2026-12-20): `backend/requirements.txt` pins match the versions observed in the production `.venv`; test tools moved to `backend/requirements-dev.txt`; visualization/integration packages not installed in production moved to `backend/requirements-optional.txt`. The only current runtime gap is `alembic==1.13.2` (the production `.venv` currently cannot import Alembic). Installing it there requires owner approval; until then the runtime preflight reports `alembic: missing` and migration commands cannot run in production.
- Live scraper edits reviewed and committed in PIPE-05: `jobwebkenya` listing selector restricts to job-detail URLs, new `runinga` source with newline content separator and TLS verification (`verify_tls: true`); other sources keep the prior `verify=False` behavior.

## Known Operational Issue

Alembic single head is resolved on the PIPE-05 branch, but production migration application and installing `alembic` into the runtime venv remain owner-approved deploy steps. Until completed, production still runs the pre-PIPE-01 schema and `check_runtime.py` reports the missing `alembic` package.
