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


DIRECTORIES = {
    **REQUIRED,
    "organization": REQUIRED["organization"] | {"sector", "verified"},
    "employer_account": REQUIRED["employer_account"] | {"is_verified", "plan"},
    "title_norm": REQUIRED["title_norm"] | {"family"},
    "location": REQUIRED["location"] | {"raw"},
    "title_adjacency": {"title_a", "title_b", "similarity"},
    "job_skill": {"job_post_id", "skill_id"},
    "skill": {"id", "name"},
    "job_entities": {"job_id", "experience"},
    "job_post": REQUIRED["job_post"]
    | {
        "source",
        "url",
        "source_url",
        "application_url",
        "first_seen",
        "title_raw",
        "description_raw",
        "description_clean",
        "requirements_raw",
        "education",
        "seniority",
        "tenure",
        "repost_count",
        "currency",
    },
}


def audit(path: Path, *, directories: bool = False) -> dict:
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    try:
        with Session(engine) as db:
            schema = inspect(db.connection())
            missing = []
            tables = DIRECTORIES if directories else REQUIRED
            for table, required in tables.items():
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
    parser.add_argument("--directories", action="store_true")
    args = parser.parse_args()
    result = audit(args.catalogue, directories=args.directories)
    print(json.dumps(result, indent=2))
    if "missing_schema" in result:
        raise SystemExit(2)
