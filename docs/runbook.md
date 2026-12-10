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

# Individual stages
python -m cli ingest-incremental
python -m cli scrape-sites --max-pages 5
python -m cli post-process --limit 2000
python -m cli dedupe
python -m cli embed
python -m cli analytics
```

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
python -m cli ner-annotate             # review: accept, edit, or mark no-entity
python -m cli ner-eval                 # score labels.jsonl, else pre-labels
python -m cli ner-eval --fresh         # re-predict instead of saved predictions
```

Output lives in `backend/var/ner/ner-benchmark-v1/` (gitignored, blocked by the docroot stopgap): `manifest.jsonl`, `predictions.jsonl`, `labels.jsonl`, `summary.json`. A label whose text hash no longer matches is skipped as stale. `ner-eval` prints precision/recall/F1, span exact/overlap and no-entity accuracy. Without `labels.jsonl` it scores the pre-labels, which is self-consistency, **not** model accuracy; run `ner-annotate` first for a real measurement. Benchmark commands must use the service environment (see `AGENTS.md` for the `systemd-run` form).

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
