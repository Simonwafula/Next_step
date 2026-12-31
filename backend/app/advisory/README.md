# Advisory resource base (ADVIS-01)

Committed, structured career-guidance reference data collected for the
NextStep advisory platform.  Provenance, source URLs and open licence
questions live in [`docs/advisory-resources.md`](../../../docs/advisory-resources.md).

## Contents

| Directory | Contents | Size |
| --- | --- | --- |
| `data/extracted/` | One JSON per collected guideline/scheme document: cadres, grade ladders, entry requirements, progression, and page/snippet evidence per grade. | ~1.9 MB |
| `data/ocr/` | RapidOCR text (dpi 150) for the 9 scanned scheme PDFs that have no text layer. Page markers `=== PAGE n ===`. | ~700 KB |
| `data/kemi/` | KEMI senior-school pathway/track/subject rules, 130 careers, RIASEC interest inventory. | ~123 KB |
| `data/klmis/` | KeSCO occupation taxonomy (9/40/138/439 node levels + 5,918 occupation titles) and 12 KLMIS vacancy-dashboard endpoint snapshots. | ~880 KB |
| `data/kuccps/` | KUCCPS 2025/2026 degree-programme catalogue rows (986 parsed rows with cut-offs and subject requirements). | ~300 KB |

## Rebuild the staging database

```bash
cd backend
python -m app.advisory.build_db            # writes var/advisory.sqlite3
python -m app.advisory.build_db --out /tmp/advisory.sqlite3
```

`var/` is git-ignored; the database is always derived from the committed
JSON, so it is never committed itself.

## Schema notes

- `documents` / `cadres` / `grades`: the structured role/cadre extraction.
  Every `grades` row carries `evidence_page` + `evidence_snippet` taken from
  the source document (OCR text for scanned schemes), so nothing is invented.
- `kemi_*`, `kesco_*`, `klmis_*`, `kuccps_programmes`: collected public
  reference data stored as collected (JSON text preserved in the `_snapshots`
  table for KLMIS endpoints).

## Not included here

- Source PDFs (large; re-fetchable via the URLs in the register doc) and the
  12 MB of pypdf text extracted from readable PDFs (regenerable from the
  PDFs).
- The original 95,358-row scraped-postings CSV and the staging jobs database
  (`/tmp/opencode/staging/`) — those are job-board data with separate terms
  questions, documented in the register doc.
- Anything wired into the application: no API routes, models or training
  pipeline consume this data yet.
