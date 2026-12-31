"""ADVIS-01: committed advisory resource data is complete and well-formed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.advisory.build_db import DATA_DIR, build

EXTRACTED_DIR = DATA_DIR / "extracted"
OCR_DIR = DATA_DIR / "ocr"
KEMI_DIR = DATA_DIR / "kemi"
KLMIS_DIR = DATA_DIR / "klmis"
KUCCPS_PATH = DATA_DIR / "kuccps" / "degree_programmes_2025.json"


def _load(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def test_extracted_documents_parse_and_carry_identity() -> None:
    paths = sorted(EXTRACTED_DIR.glob("*.json"))
    assert paths, "no extracted advisory documents committed"
    seen: set[str] = set()
    for path in paths:
        data = _load(path)
        assert data.get("doc_id") == path.stem, path.name
        assert data.get("title"), path.name
        assert data.get("summary"), path.name
        assert data.get("source_file"), path.name
        assert isinstance(data.get("cadres"), list), path.name
        assert data["doc_id"] not in seen, f"duplicate doc_id {data['doc_id']}"
        seen.add(data["doc_id"])


def test_every_grade_entry_carries_page_evidence() -> None:
    paths = sorted(EXTRACTED_DIR.glob("*.json"))
    checked = 0
    for path in paths:
        data = _load(path)
        for cadre in data.get("cadres") or []:
            assert cadre.get("name"), f"{path.name}: unnamed cadre"
            for grade in cadre.get("grades") or []:
                evidence = grade.get("evidence") or {}
                assert (
                    isinstance(evidence.get("page"), int) and evidence["page"] >= 1
                ), (
                    f"{path.name}/{cadre.get('name')}/{grade.get('grade')}: "
                    "missing evidence page"
                )
                assert (evidence.get("snippet") or "").strip(), (
                    f"{path.name}/{cadre.get('name')}/{grade.get('grade')}: "
                    "missing evidence snippet"
                )
                assert isinstance(grade.get("rank"), int), (
                    f"{path.name}/{cadre.get('name')}/{grade.get('grade')}: "
                    "missing rank"
                )
                checked += 1
    assert checked > 0, "no grade entries found across extracted documents"


def test_ocr_texts_carry_page_markers() -> None:
    paths = sorted(OCR_DIR.glob("*.txt"))
    assert paths, "no OCR texts committed"
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert "=== PAGE 1 ===" in text, path.name
        assert text.count("=== PAGE ") >= 5, f"{path.name}: too few pages"


def test_kemi_careers_have_unique_slugs() -> None:
    careers = _load(KEMI_DIR / "careers.json")
    assert isinstance(careers, list) and careers
    slugs = [c["slug"] for c in careers]
    assert all(c.get("name") and c.get("slug") for c in careers)
    assert len(slugs) == len(set(slugs)), "duplicate KEMI career slugs"
    pathways = _load(KEMI_DIR / "pathways.json")
    assert pathways.get("pathways"), "no KEMI pathways committed"
    inventory = _load(KEMI_DIR / "inventory.json")
    assert set((inventory.get("types") or {}).keys()) == {"R", "I", "A", "S", "E", "C"}


def test_kesco_taxonomy_is_the_nine_isco_major_groups() -> None:
    taxonomy = _load(KLMIS_DIR / "kesco_taxonomy.json")
    roots = taxonomy.get("taxonomy") or []
    assert len(roots) == 9, "KeSCO taxonomy must expose 9 major groups"
    titles: list[dict] = []

    def walk(node: dict) -> None:
        assert node.get("code") and node.get("name")
        titles.extend(node.get("occupation_titles") or [])
        for child in node.get("children") or []:
            walk(child)

    for root in roots:
        walk(root)
    assert len(titles) >= 5900, "KeSCO occupation titles missing"


def test_klmis_endpoint_snapshots_parse() -> None:
    paths = sorted((KLMIS_DIR / "api").glob("*.json"))
    assert paths, "no KLMIS snapshots committed"
    summary = _load(KLMIS_DIR / "api" / "summary.json")
    assert isinstance(summary.get("total_jobs"), int)
    geo = _load(KLMIS_DIR / "api" / "geo.json")
    names = geo.get("names") or geo.get("labels") or []
    values = geo.get("values") or []
    assert names and len(names) == len(values), "KLMIS geo labels/values mismatch"


def test_kuccps_programme_rows_parse() -> None:
    data = _load(KUCCPS_PATH)
    rows = data.get("rows") or []
    assert len(rows) >= 900, "KUCCPS programme rows missing"
    codes = [r.get("prog_code") for r in rows]
    assert all(codes), "KUCCPS rows without programme codes"
    assert len(codes) == len(set(codes)), "duplicate KUCCPS programme codes"
    assert all(isinstance(r.get("page"), int) and 1 <= r["page"] <= 78 for r in rows), (
        "KUCCPS rows outside the 78-page catalogue"
    )


def test_build_db_reproduces_the_staging_database(tmp_path: Path) -> None:
    db_path = tmp_path / "advisory.sqlite3"
    counts = build(db_path)
    assert counts["documents"] >= 40
    assert counts["cadres"] >= 300
    assert counts["grades"] >= 1000
    assert counts["kesco_titles"] >= 5900
    assert counts["kemi_careers"] >= 100
    assert counts["kuccps_programmes"] >= 900
    assert db_path.exists() and db_path.stat().st_size > 0


@pytest.mark.parametrize(
    "doc_id",
    [
        "accountants_scheme_2009",
        "clinical_officers_guidelines_2024",
        "county_assembly_career_guidelines",
        "engineering_technicians_career_2025",
        "medical_officers_dental_pharmacists_2016",
        "tsc_teacher_cpg_2017",
        "tvcs_career_guidelines_2026_draft",
    ],
)
def test_key_documents_have_grade_ladders(doc_id: str) -> None:
    data = _load(EXTRACTED_DIR / f"{doc_id}.json")
    assert data.get("cadres"), f"{doc_id}: no cadres extracted"
    assert any(c.get("grades") for c in data["cadres"]), (
        f"{doc_id}: no grade ladders extracted"
    )
