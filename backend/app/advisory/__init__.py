"""Advisory resource base (ADVIS-01).

Committed, structured career-guidance reference data for the advisory
platform:

- ``data/extracted/``: one JSON per collected guideline/scheme document with
  cadres, grade ladders, entry requirements and page/snippet evidence.
- ``data/ocr/``: RapidOCR text for the scanned scheme PDFs that have no text
  layer (page markers ``=== PAGE n ===``).
- ``data/kemi/``: KEMI senior-school pathways, careers and RIASEC inventory.
- ``data/klmis/``: KeSCO occupation taxonomy and KLMIS dashboard snapshots.
- ``data/kuccps/``: KUCCPS 2025/2026 degree-programme catalogue rows.

``build_db`` rebuilds the staging SQLite database from these files.  Nothing
in this package is wired into the application schema or the training
pipeline yet; see ``docs/advisory-resources.md`` for provenance and open
licence questions.
"""

from __future__ import annotations
