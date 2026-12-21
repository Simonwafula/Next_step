"""Inspect an existing SQLite catalogue without importing the app or running DDL."""

import argparse
import json
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from .services.management_metrics import catalogue_snapshot

REQUIRED = {
    "organization": {"id", "name"},
    "employer_account": {"id", "org_id"},
    "title_norm": {"id", "canonical_title"},
    "location": {"id", "region", "city"},
    "job_dedupe_map": {"job_id", "canonical_job_id", "status"},
    "job_post": {
        "id",
        "is_active",
        "org_id",
        "title_norm_id",
        "location_id",
        "salary_min",
        "salary_max",
        "last_seen",
    },
}


def audit(path: Path) -> dict:
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    try:
        with Session(engine) as db:
            schema = inspect(db.connection())
            missing = []
            for table, required in REQUIRED.items():
                if not schema.has_table(table):
                    missing.append(table)
                    continue
                existing = {col["name"] for col in schema.get_columns(table)}
                missing.extend(
                    f"{table}.{name}" for name in sorted(required - existing)
                )
            if missing:
                return {"missing_schema": missing}
            return catalogue_snapshot(db, include_audit=True)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help="Existing SQLite snapshot")
    result = audit(parser.parse_args().catalogue)
    print(json.dumps(result, indent=2))
    if "missing_schema" in result:
        raise SystemExit(2)
