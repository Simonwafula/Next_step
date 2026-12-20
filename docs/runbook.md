# Runbook (Draft)

Operational guide for Next Step ingestion, analytics, and monitoring. This is a working draft to support T-604 and will expand as T-601 to T-603 land.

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
- Alerts delivered (email/WhatsApp) when thresholds are exceeded.

## Common Commands
```bash
<dev-venv>/bin/ruff check backend
<dev-venv>/bin/ruff format backend
DATABASE_URL=sqlite:// <dev-venv>/bin/pytest backend/tests
```

```bash
cd backend

# Full incremental production pipeline (recommended for scheduled runs)
python -m cli pipeline --strict

# Concurrent pipeline runs are rejected by a non-blocking lock
# (default /tmp/nextstep-pipeline.lock, override with
# NEXTSTEP_PIPELINE_LOCK_PATH) and exit cleanly with skipped_lock_held.
# Each acquired run writes a processing_log row with a run_id and per-stage
# statuses.

# Individual stages
python -m cli ingest-incremental
python -m cli scrape-sites --max-pages 5
python -m cli post-process --limit 2000
python -m cli dedupe
python -m cli embed
python -m cli analytics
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
