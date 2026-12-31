"""Rebuild the advisory resource SQLite database from committed data.

ADVIS-01.  Inputs are the JSON files committed under ``app/advisory/data/``;
the output is a staging SQLite database (default
``backend/var/advisory.sqlite3``, git-ignored) that mirrors
``/tmp/opencode/advisory/advisory.sqlite3`` from the collection session.
The loader is deterministic and idempotent: every run drops and recreates the
tables, so a rerun always yields the same rows for the same inputs.

Usage::

    python -m app.advisory.build_db [--out PATH]

Nothing here touches the production schema or the jobs database.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_DB = Path(__file__).resolve().parents[2] / "var" / "advisory.sqlite3"

SCHEMA = """
drop table if exists documents;
drop table if exists cadres;
drop table if exists grades;
drop table if exists kemi_careers;
drop table if exists kemi_pathways;
drop table if exists kemi_inventory;
drop table if exists kesco_nodes;
drop table if exists kesco_titles;
drop table if exists klmis_endpoint_snapshots;
drop table if exists klmis_county_vacancies;
drop table if exists kuccps_programmes;
create table documents (
  doc_id text primary key,
  source_file text,
  title text,
  issuer text,
  year integer,
  category text,
  page_count integer,
  summary text,
  notes text,
  loaded_at text
);
create table cadres (
  id integer primary key autoincrement,
  doc_id text not null,
  name text not null,
  sector text
);
create table grades (
  id integer primary key autoincrement,
  cadre_id integer not null,
  grade text,
  job_group_or_csg text,
  rank integer,
  entry_requirements text,
  experience text,
  professional_body text,
  duties text,
  progression_to text,
  salary text,
  evidence_page integer,
  evidence_snippet text
);
create table kemi_careers (
  slug text primary key,
  name text,
  summary text,
  description text,
  education_path text,
  work_environment text,
  pathway text,
  track text,
  subjects text,
  key_subject text,
  related text
);
create table kemi_pathways (
  pathway_id integer,
  pathway_name text,
  description text,
  track_name text,
  subjects text,
  careers text
);
create table kemi_inventory (
  kind text,
  key text,
  data text
);
create table kesco_nodes (
  code text primary key,
  id integer,
  name text,
  level integer,
  parent_code text
);
create table kesco_titles (
  id integer primary key,
  code text,
  name text,
  unit_code text,
  unit_name text
);
create table klmis_endpoint_snapshots (
  endpoint text primary key,
  fetched_file text,
  data text
);
create table klmis_county_vacancies (
  county text,
  vacancy_count integer,
  share_pct real
);
create table kuccps_programmes (
  page integer,
  row_num integer,
  prog_code text,
  entity_name text,
  cutoff_2023 text,
  cutoff_2022 text,
  subjects text,
  source text
);
"""


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    return con


def _iter_extracted_files() -> Iterator[Path]:
    yield from sorted((DATA_DIR / "extracted").glob("*.json"))


def load_extracted(con: sqlite3.Connection) -> dict[str, int]:
    """Load per-document role/cadre JSON into documents/cadres/grades."""
    loaded_at = _now_iso()
    docs = cadres = grades = 0
    for path in _iter_extracted_files():
        data = _read_json(path)
        doc_id = data.get("doc_id") or path.stem
        con.execute(
            "insert or replace into documents values (?,?,?,?,?,?,?,?,?,?)",
            (
                doc_id,
                data.get("source_file"),
                data.get("title"),
                data.get("issuer"),
                data.get("year"),
                data.get("category"),
                data.get("page_count"),
                data.get("summary"),
                data.get("notes"),
                loaded_at,
            ),
        )
        docs += 1
        for cadre in data.get("cadres") or []:
            cur = con.execute(
                "insert into cadres (doc_id,name,sector) values (?,?,?)",
                (doc_id, cadre.get("name") or "", cadre.get("sector")),
            )
            cid = int(cur.lastrowid)
            cadres += 1
            for grade in cadre.get("grades") or []:
                evidence = grade.get("evidence") or {}
                con.execute(
                    "insert into grades (cadre_id,grade,job_group_or_csg,rank,"
                    "entry_requirements,experience,professional_body,duties,"
                    "progression_to,salary,evidence_page,evidence_snippet) "
                    "values (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        cid,
                        grade.get("grade"),
                        grade.get("job_group_or_csg"),
                        grade.get("rank"),
                        json.dumps(grade.get("entry_requirements") or []),
                        grade.get("experience"),
                        grade.get("professional_body"),
                        json.dumps(grade.get("duties") or []),
                        grade.get("progression_to"),
                        grade.get("salary"),
                        evidence.get("page"),
                        evidence.get("snippet"),
                    ),
                )
                grades += 1
    return {"documents": docs, "cadres": cadres, "grades": grades}


def load_kemi(con: sqlite3.Connection) -> dict[str, int]:
    """Load KEMI careers, pathway tracks and the RIASEC inventory."""
    kemi_dir = DATA_DIR / "kemi"
    careers = _read_json(kemi_dir / "careers.json")
    con.executemany(
        "insert or replace into kemi_careers values (?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                c.get("slug"),
                c.get("name"),
                c.get("summary"),
                c.get("description"),
                c.get("education_path"),
                c.get("work_environment"),
                c.get("pathway"),
                c.get("track"),
                json.dumps(c.get("subjects") or []),
                c.get("key_subject"),
                json.dumps(c.get("related") or []),
            )
            for c in careers
        ],
    )
    pathways = _read_json(kemi_dir / "pathways.json")
    track_rows = [
        (
            p.get("id"),
            p.get("name"),
            p.get("description"),
            t.get("name"),
            json.dumps(t.get("subjects") or []),
            json.dumps(t.get("careers") or []),
        )
        for p in pathways.get("pathways", [])
        for t in p.get("tracks", [])
    ]
    con.executemany("insert into kemi_pathways values (?,?,?,?,?,?)", track_rows)
    inventory = _read_json(kemi_dir / "inventory.json")
    inv_rows = [
        ("type", k, json.dumps(v)) for k, v in (inventory.get("types") or {}).items()
    ]
    inv_rows += [
        ("statement", str(s.get("i")), json.dumps(s))
        for s in inventory.get("statements") or []
    ]
    con.executemany("insert into kemi_inventory values (?,?,?)", inv_rows)
    return {
        "kemi_careers": len(careers),
        "kemi_pathway_tracks": len(track_rows),
        "kemi_inventory_rows": len(inv_rows),
    }


def load_klmis(con: sqlite3.Connection) -> dict[str, int]:
    """Load KLMIS endpoint snapshots, geography rows and the KeSCO taxonomy."""
    klmis_dir = DATA_DIR / "klmis"
    snapshots = []
    geo_rows = []
    for path in sorted((klmis_dir / "api").glob("*.json")):
        raw = path.read_text(encoding="utf-8")
        endpoint = path.stem
        snapshots.append((endpoint, path.name, raw))
        if endpoint == "geo":
            data = json.loads(raw)
            geo_rows = list(
                zip(
                    data.get("names") or data.get("labels") or [],
                    data.get("values") or [],
                    data.get("shares") or [],
                )
            )
    con.executemany("insert into klmis_endpoint_snapshots values (?,?,?)", snapshots)
    con.executemany("insert into klmis_county_vacancies values (?,?,?)", geo_rows)

    nodes: list[tuple[str, int | None, str | None, int, str | None]] = []
    titles: list[tuple[int | None, str | None, str | None, str, str | None]] = []

    def walk(node: dict, level: int, parent: str | None) -> None:
        code = str(node.get("code"))
        nodes.append((code, node.get("id"), node.get("name"), level, parent))
        for title in node.get("occupation_titles") or []:
            titles.append(
                (
                    title.get("id"),
                    title.get("code"),
                    title.get("name"),
                    code,
                    node.get("name"),
                )
            )
        for child in node.get("children") or []:
            walk(child, level + 1, code)

    taxonomy = _read_json(klmis_dir / "kesco_taxonomy.json")
    for root in taxonomy.get("taxonomy") or []:
        walk(root, 1, None)
    con.executemany("insert or replace into kesco_nodes values (?,?,?,?,?)", nodes)
    con.executemany("insert or replace into kesco_titles values (?,?,?,?,?)", titles)
    return {
        "klmis_snapshots": len(snapshots),
        "klmis_county_rows": len(geo_rows),
        "kesco_nodes": len(nodes),
        "kesco_titles": len(titles),
    }


def load_kuccps(con: sqlite3.Connection) -> dict[str, int]:
    """Load the KUCCPS 2025/2026 degree-programme rows."""
    path = DATA_DIR / "kuccps" / "degree_programmes_2025.json"
    if not path.exists():
        return {"kuccps_programmes": 0}
    data = _read_json(path)
    rows = data.get("rows") or []
    con.executemany(
        "insert into kuccps_programmes values (?,?,?,?,?,?,?,?)",
        [
            (
                r.get("page"),
                r.get("row_num"),
                r.get("prog_code"),
                r.get("entity_name"),
                r.get("cutoff_2023"),
                r.get("cutoff_2022"),
                r.get("subjects"),
                data.get("source"),
            )
            for r in rows
        ],
    )
    return {"kuccps_programmes": len(rows)}


def build(db_path: Path = DEFAULT_DB) -> dict[str, int]:
    """Rebuild every table from the committed data files and return counts."""
    con = _connect(db_path)
    try:
        counts: dict[str, int] = {}
        counts.update(load_extracted(con))
        counts.update(load_kemi(con))
        counts.update(load_klmis(con))
        counts.update(load_kuccps(con))
        con.commit()
    finally:
        con.close()
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_DB,
        help="Output SQLite path (default: backend/var/advisory.sqlite3).",
    )
    args = parser.parse_args()
    counts = build(args.out)
    print(json.dumps({"db": str(args.out), **counts}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
