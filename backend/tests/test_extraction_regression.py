"""T-209: field-level extraction regression checks on frozen fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

import cli
from app.db.models import JobPost
from app.evaluation.entity_benchmark import text_sha256
from app.evaluation.extraction_regression import (
    FIELDS,
    build_label_documents,
    compare_to_baseline,
    evaluate_fixtures,
    predict_document,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "extraction_regression"
FIXTURES = FIXTURE_DIR / "fixtures.jsonl"
BASELINE = FIXTURE_DIR / "baseline.json"


@pytest.fixture(autouse=True)
def _pattern_mode(monkeypatch):
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "patterns")


def _load_documents(path: Path = FIXTURES) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _all_predictions(documents: list[dict]) -> dict[int, dict]:
    return {int(doc["job_id"]): predict_document(doc) for doc in documents}


def test_frozen_fixture_report_matches_baseline():
    documents = _load_documents()
    report = evaluate_fixtures(documents)
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))

    assert report == baseline
    assert compare_to_baseline(baseline, report)["status"] == "pass"
    for field in FIELDS:
        metrics = report["fields"][field]
        assert metrics["precision"] == 1.0
        assert metrics["recall"] == 1.0
        assert metrics["f1"] == 1.0
        assert metrics["coverage"] == 1.0
        assert metrics["evidence_support"] == 1.0
        assert metrics["boundary_accuracy"] == 1.0
        assert metrics["missing_fields"] == 0
    assert report["failures"] == []


def test_report_covers_each_fixture_source():
    report = evaluate_fixtures(_load_documents())

    assert list(report["by_source"]) == [
        "brightermonday.co.ke",
        "gov_careers",
        "jobwebkenya.com",
        "myjobmag.co.ke",
        "runinga.com",
    ]
    for source in report["by_source"].values():
        for field in FIELDS:
            assert source[field]["documents"] > 0


def test_government_connector_fixture_is_evaluated():
    documents = _load_documents()
    government = [doc for doc in documents if doc["source"] == "gov_careers"]
    assert len(government) == 1
    assert government[0]["title"] == "County ICT Officer"
    assert (
        "Employer: Example County Public Service Board" in government[0]["description"]
    )

    report = evaluate_fixtures(documents)
    source = report["by_source"]["gov_careers"]
    for field in FIELDS:
        metrics = source[field]
        assert metrics["documents"] == 1
        assert metrics["precision"] == 1.0
        assert metrics["recall"] == 1.0
        assert metrics["f1"] == 1.0
        assert metrics["coverage"] == 1.0
        assert metrics["evidence_support"] == 1.0
        assert metrics["boundary_accuracy"] == 1.0
        assert metrics["missing_fields"] == 0
    assert not [
        failure for failure in report["failures"] if failure["source"] == "gov_careers"
    ]
    assert source["skills"]["gold"] == 6
    assert source["requirements"]["gold"] == 4


def test_field_metrics_are_computed_from_predictions():
    documents = [
        {
            "job_id": 10,
            "source": "myjobmag.co.ke",
            "title": "Role",
            "description": "Employer: Example Co\nLocation: Nairobi\n",
            "gold": {
                "organization": "Example Co",
                "location": "Nairobi",
                "skills": ["excel", "reporting"],
                "requirements": "Degree\nExcel",
            },
        },
        {
            "job_id": 11,
            "source": "runinga.com",
            "title": "Role",
            "description": "Employer: Other Co\nLocation: Mombasa\n",
            "gold": {
                "organization": "Other Co",
                "location": "Mombasa",
                "skills": ["excel"],
                "requirements": [],
            },
        },
    ]
    predictions = {
        10: {
            "organization": {
                "value": "Example Co",
                "evidence": "Employer: Example Co",
                "start": 10,
                "end": 20,
            },
            "location": {
                "value": "Nairobi",
                "evidence": "Location: Nairobi",
                "start": 31,
                "end": 38,
            },
            "skills": [{"value": "excel", "evidence": "excel", "start": 0, "end": 0}],
            "requirements": [{"value": "Degree\nExcel", "start": 0, "end": 13}],
        },
        11: {
            "organization": None,
            "location": None,
            "skills": [
                {"value": "excel", "evidence": "excel", "start": 0, "end": 0},
                {"value": "extra", "evidence": "extra", "start": 0, "end": 0},
            ],
            "requirements": [],
        },
    }
    report = evaluate_fixtures(documents, predictions)

    org = report["fields"]["organization"]
    assert (org["gold"], org["predicted"], org["tp"]) == (2, 1, 1)
    assert org["precision"] == 1.0
    assert org["recall"] == 0.5
    assert org["f1"] == 0.6667
    assert org["coverage"] == 0.5
    assert org["missing_fields"] == 1

    location = report["fields"]["location"]
    assert (location["gold"], location["predicted"], location["tp"]) == (2, 1, 1)
    assert location["coverage"] == 0.5

    skills = report["fields"]["skills"]
    assert (skills["gold"], skills["predicted"], skills["tp"]) == (3, 3, 2)
    assert skills["precision"] == 0.6667
    assert skills["recall"] == 0.6667

    requirements = report["fields"]["requirements"]
    assert (requirements["gold"], requirements["predicted"], requirements["tp"]) == (
        2,
        2,
        2,
    )
    assert requirements["f1"] == 1.0


def test_missing_field_lowers_coverage_and_records_failure():
    documents = _load_documents()
    predictions = _all_predictions(documents)
    predictions[3]["location"] = None
    report = evaluate_fixtures(documents, predictions)

    location = report["fields"]["location"]
    assert location["missing_fields"] == 1
    assert location["recall"] == 0.8333
    assert location["coverage"] == 0.8333
    failure = next(
        item
        for item in report["failures"]
        if item["job_id"] == 3 and item["field"] == "location"
    )
    assert failure["missing"] == ["nairobi"]
    assert failure["evidence_ok"] is True


def test_evidence_span_verification_rejects_unsupported_values():
    documents = _load_documents()
    predictions = _all_predictions(documents)
    predictions[1]["organization"] = {
        "value": "Example Charity",
        "evidence": "Employer: Invented Charity",
        "start": 33,
        "end": 48,
    }
    predictions[1]["skills"][0]["start"] = 0
    predictions[1]["skills"][0]["end"] = 3
    report = evaluate_fixtures(documents, predictions)

    org = report["fields"]["organization"]
    assert org["f1"] == 1.0
    assert org["evidence_support"] == 0.8571
    skills = report["fields"]["skills"]
    assert skills["evidence_support"] == 0.8571
    evidence_failures = {
        item["field"]
        for item in report["failures"]
        if item["job_id"] == 1 and not item["evidence_ok"]
    }
    assert evidence_failures == {"organization", "skills"}


def test_section_boundary_violation_is_reported():
    documents = _load_documents()
    predictions = _all_predictions(documents)
    predictions[1]["requirements"] = [
        {
            "value": (
                "- Bachelor's degree in a related field\n"
                "- Excellent oral and written communication\n"
                "About Example Charity: Our HR team supports 20 counties."
            ),
            "start": 298,
            "end": 379,
        }
    ]
    report = evaluate_fixtures(documents, predictions)

    requirements = report["fields"]["requirements"]
    assert requirements["boundary_accuracy"] == 0.8571
    assert requirements["precision"] < 1.0
    failure = next(
        item
        for item in report["failures"]
        if item["job_id"] == 1 and item["field"] == "requirements"
    )
    assert any("about example charity" in extra for extra in failure["extra"])


def test_gate_fails_when_a_field_regresses():
    documents = _load_documents()
    baseline = evaluate_fixtures(documents)
    degraded = evaluate_fixtures(
        documents, {int(doc["job_id"]): {} for doc in documents}
    )
    gate = compare_to_baseline(baseline, degraded)

    assert gate["status"] == "fail"
    regressed = {(item["field"], item["metric"]) for item in gate["regressions"]}
    for field in FIELDS:
        assert (field, "f1") in regressed
    assert ("requirements", "boundary_accuracy") in regressed
    assert any(
        item["source"] == "gov_careers" and item["field"] == "organization"
        for item in gate["regressions"]
    )


def test_gate_allows_drops_within_tolerance():
    baseline = {
        "fields": {
            "organization": {
                "precision": 1.0,
                "recall": 1.0,
                "f1": 1.0,
                "coverage": 1.0,
                "evidence_support": 1.0,
            }
        }
    }
    current = {
        "fields": {
            "organization": {
                "precision": 0.98,
                "recall": 1.0,
                "f1": 0.98,
                "coverage": 1.0,
                "evidence_support": 1.0,
            }
        }
    }
    assert compare_to_baseline(baseline, current, tolerance=0.02)["status"] == "pass"
    strict = compare_to_baseline(baseline, current, tolerance=0.01)
    assert strict["status"] == "fail"
    assert {item["metric"] for item in strict["regressions"]} == {
        "precision",
        "f1",
    }


def test_per_source_gate_reports_source_specific_regressions():
    baseline = {
        "fields": {
            "organization": {
                "precision": 1.0,
                "recall": 1.0,
                "f1": 1.0,
                "coverage": 1.0,
                "evidence_support": 1.0,
                "boundary_accuracy": 1.0,
            }
        },
        "by_source": {
            "myjobmag.co.ke": {
                "organization": {
                    "precision": 1.0,
                    "recall": 1.0,
                    "f1": 1.0,
                    "coverage": 1.0,
                    "evidence_support": 1.0,
                    "boundary_accuracy": 1.0,
                }
            },
            "gov_careers": {
                "organization": {
                    "precision": 1.0,
                    "recall": 1.0,
                    "f1": 1.0,
                    "coverage": 1.0,
                    "evidence_support": 1.0,
                    "boundary_accuracy": 1.0,
                }
            },
        },
    }
    current = {
        "fields": baseline["fields"],
        "by_source": {
            "myjobmag.co.ke": baseline["by_source"]["myjobmag.co.ke"],
            "gov_careers": {
                "organization": {
                    "precision": 1.0,
                    "recall": 0.5,
                    "f1": 0.6667,
                    "coverage": 0.5,
                    "evidence_support": 1.0,
                    "boundary_accuracy": 0.5,
                }
            },
        },
    }
    gate = compare_to_baseline(baseline, current, tolerance=0.02)

    assert gate["status"] == "fail"
    assert {
        (item["source"], item["field"], item["metric"]) for item in gate["regressions"]
    } == {
        ("gov_careers", "organization", "recall"),
        ("gov_careers", "organization", "f1"),
        ("gov_careers", "organization", "coverage"),
        ("gov_careers", "organization", "boundary_accuracy"),
    }


def test_ml_eval_labels_score_only_labelled_fields_by_source():
    documents = [
        {
            "job_id": 21,
            "source": "myjobmag.co.ke",
            "title": "Role",
            "description": "Employer: Example Charity\nLocation: Nairobi\n",
            "text_sha256": "hash-21",
        },
        {
            "job_id": 22,
            "source": "gov_careers",
            "title": "Role",
            "description": "Employer: Example County Government\nLocation: Nakuru\n",
            "text_sha256": "hash-22",
        },
        {
            "job_id": 23,
            "source": "runinga.com",
            "title": "Role",
            "description": "No entity here\n",
            "text_sha256": "hash-23",
        },
        {
            "job_id": 24,
            "source": "gov_careers",
            "title": "Role",
            "description": "Employer: Stale Org\nLocation: Kisumu\n",
            "text_sha256": "hash-24",
        },
    ]
    labels = [
        {
            "job_id": 21,
            "status": "reviewed",
            "text_sha256": "hash-21",
            "organization": {"value": "Example Charity"},
            "location": {"value": "Nairobi"},
        },
        {
            "job_id": 22,
            "status": "reviewed",
            "text_sha256": "hash-22",
            "organization": {"value": "Example County Government"},
            "location": {"value": "Nakuru"},
        },
        {
            "job_id": 24,
            "status": "reviewed",
            "text_sha256": "stale-hash",
            "organization": {"value": "Stale Org"},
            "location": {"value": "Kisumu"},
        },
        {
            "job_id": 23,
            "status": "skipped",
            "text_sha256": "hash-23",
            "organization": None,
            "location": None,
        },
    ]

    fixtures, metadata = build_label_documents(documents, labels)
    report = evaluate_fixtures(fixtures)

    assert [int(item["job_id"]) for item in fixtures] == [21, 22]
    assert metadata["label_statuses"] == ["reviewed"]
    assert metadata["reviewed"] is True
    assert metadata["labelled_documents"] == 2
    assert metadata["unlabelled_documents"] == 2
    assert metadata["stale_labels_skipped"] == 1
    assert metadata["gold_fields"] == ["location", "organization"]
    assert set(report["by_source"]) == {"gov_careers", "myjobmag.co.ke"}
    assert report["fields"]["organization"]["documents"] == 2
    assert report["fields"]["location"]["documents"] == 2
    assert report["fields"]["skills"]["documents"] == 0
    assert report["fields"]["requirements"]["documents"] == 0
    for field in ("organization", "location"):
        metrics = report["fields"][field]
        assert metrics["precision"] == 1.0
        assert metrics["recall"] == 1.0
        assert metrics["f1"] == 1.0
        assert metrics["coverage"] == 1.0
        assert metrics["evidence_support"] == 1.0
        assert metrics["boundary_accuracy"] == 1.0
    assert report["failures"] == []


def test_ml_eval_labels_exercise_evidence_and_regression_exit():
    documents = [
        {
            "job_id": 31,
            "source": "myjobmag.co.ke",
            "title": "Role",
            "description": "Employer: Example Charity\nLocation: Nairobi\n",
            "text_sha256": "hash-31",
        },
        {
            "job_id": 32,
            "source": "gov_careers",
            "title": "Role",
            "description": "Employer: Example County Government\nLocation: Nakuru\n",
            "text_sha256": "hash-32",
        },
    ]
    labels = [
        {
            "job_id": 31,
            "status": "reviewed",
            "text_sha256": "hash-31",
            "organization": {"value": "Example Charity"},
            "location": {"value": "Nairobi"},
        },
        {
            "job_id": 32,
            "status": "reviewed",
            "text_sha256": "hash-32",
            "organization": {"value": "Example County Government"},
            "location": {"value": "Nakuru"},
        },
    ]
    fixtures, _ = build_label_documents(documents, labels)
    perfect = {int(item["job_id"]): predict_document(item) for item in fixtures}
    baseline = evaluate_fixtures(fixtures, perfect)

    degraded = {job_id: dict(value) for job_id, value in perfect.items()}
    degraded[31]["organization"] = {
        **degraded[31]["organization"],
        "evidence": "Employer: Invented Charity",
    }
    degraded[32]["location"] = None
    report = evaluate_fixtures(fixtures, degraded)

    assert report["fields"]["organization"]["evidence_support"] == 0.5
    assert report["fields"]["location"]["coverage"] == 0.5
    assert report["fields"]["location"]["boundary_accuracy"] == 0.5
    gate = compare_to_baseline(baseline, report, tolerance=0.02)

    assert gate["status"] == "fail"
    regressed = {
        (item["source"], item["field"], item["metric"]) for item in gate["regressions"]
    }
    assert (None, "organization", "evidence_support") in regressed
    assert (None, "location", "recall") in regressed
    assert (None, "location", "boundary_accuracy") in regressed
    assert ("myjobmag.co.ke", "organization", "evidence_support") in regressed
    assert ("gov_careers", "location", "recall") in regressed


def test_glued_description_evidence_uses_segmented_span_variant():
    document = {
        "job_id": 45,
        "source": "myjobmag.co.ke",
        "title": "ICT Assistant",
        "description": (
            "Employer: Example CoExperience2 - 4 yearsLocationNairobiJob FieldICT"
        ),
        "gold": {
            "organization": "Example Co",
            "location": "Nairobi",
        },
    }
    report = evaluate_fixtures([document])

    for field in ("organization", "location"):
        metrics = report["fields"][field]
        assert metrics["precision"] == 1.0
        assert metrics["recall"] == 1.0
        assert metrics["f1"] == 1.0
        assert metrics["evidence_support"] == 1.0
        assert metrics["boundary_accuracy"] == 1.0
    assert report["failures"] == []


def test_skill_evidence_must_support_canonical_value():
    documents = _load_documents()
    predictions = _all_predictions(documents)
    skills = {item["value"]: item for item in predictions[1]["skills"]}
    communication = skills["communication"]
    procurement = skills["procurement"]
    communication["evidence"] = procurement["evidence"]
    communication["start"] = procurement["start"]
    communication["end"] = procurement["end"]
    report = evaluate_fixtures(documents, predictions)

    metrics = report["fields"]["skills"]
    assert metrics["f1"] == 1.0
    assert metrics["boundary_accuracy"] == 1.0
    assert metrics["evidence_support"] == 0.8571
    failure = next(
        item
        for item in report["failures"]
        if item["job_id"] == 1 and item["field"] == "skills"
    )
    assert failure["evidence_ok"] is False


def test_partial_offsets_are_rejected_as_evidence():
    documents = _load_documents()
    predictions = _all_predictions(documents)
    predictions[1]["organization"]["end"] = None
    report = evaluate_fixtures(documents, predictions)

    metrics = report["fields"]["organization"]
    assert metrics["f1"] == 1.0
    assert metrics["evidence_support"] == 0.8571
    failure = next(
        item
        for item in report["failures"]
        if item["job_id"] == 1 and item["field"] == "organization"
    )
    assert failure["evidence_ok"] is False


def test_gate_fails_when_samples_or_gold_shrink():
    documents = _load_documents()
    baseline = evaluate_fixtures(documents)
    reduced = [doc for doc in documents if doc["source"] != "gov_careers"]
    report = evaluate_fixtures(reduced)
    gate = compare_to_baseline(baseline, report)

    assert gate["status"] == "fail"
    regressed = {
        (item["source"], item["field"], item["metric"]) for item in gate["regressions"]
    }
    assert (None, "organization", "documents") in regressed
    assert (None, "organization", "gold") in regressed
    assert ("gov_careers", "organization", "documents") in regressed
    assert all(
        item["drop"] > 0
        for item in gate["regressions"]
        if item["metric"] in {"documents", "gold"}
    )


def test_stale_and_unmatched_prelabels_do_not_block_reviewed_labels():
    documents = [
        {
            "job_id": 70,
            "source": "myjobmag.co.ke",
            "title": "Role",
            "description": "Employer: Example Charity\nLocation: Nairobi\n",
            "text_sha256": "hash-70",
        },
        {
            "job_id": 71,
            "source": "gov_careers",
            "title": "Role",
            "description": "Employer: Example County Government\nLocation: Nakuru\n",
            "text_sha256": "hash-71",
        },
    ]
    labels = [
        {
            "job_id": 70,
            "status": "reviewed",
            "text_sha256": "hash-70",
            "organization": {"value": "Example Charity"},
            "location": {"value": "Nairobi"},
        },
        {
            "job_id": 71,
            "status": "predicted",
            "text_sha256": "stale-hash",
            "organization": {"value": "Stale Org"},
            "location": None,
        },
        {
            "job_id": 99,
            "status": "predicted",
            "text_sha256": "hash-99",
            "organization": {"value": "Unmatched Org"},
            "location": None,
        },
    ]

    fixtures, metadata = build_label_documents(documents, labels)

    assert [int(item["job_id"]) for item in fixtures] == [70]
    assert metadata["label_statuses"] == ["reviewed"]
    assert metadata["reviewed"] is True
    assert metadata["stale_labels_skipped"] == 1
    assert metadata["unmatched_labels_skipped"] == 1
    assert metadata["labelled_documents"] == 1
    assert metadata["unlabelled_documents"] == 1


def test_ml_eval_prelabels_require_explicit_allowance():
    documents = [
        {
            "job_id": 41,
            "source": "myjobmag.co.ke",
            "title": "Role",
            "description": "Employer: Example Co\nLocation: Nairobi\n",
            "text_sha256": "hash-41",
        }
    ]
    labels = [
        {
            "job_id": 41,
            "text_sha256": "hash-41",
            "organization": {"value": "Example Co"},
            "location": {"value": "Nairobi"},
        }
    ]

    with pytest.raises(ValueError, match="pre-labels"):
        build_label_documents(documents, labels, allow_prelabels=False)

    fixtures, metadata = build_label_documents(documents, labels, allow_prelabels=True)
    assert len(fixtures) == 1
    assert metadata["label_statuses"] == ["predicted"]
    assert metadata["reviewed"] is False


def test_cli_passes_on_frozen_fixtures_and_fails_on_degraded_copy(tmp_path):
    runner = CliRunner()
    passed = runner.invoke(
        cli.app,
        [
            "extraction-regression",
            "--fixtures",
            str(FIXTURES),
            "--baseline",
            str(BASELINE),
        ],
    )
    assert passed.exit_code == 0, passed.output
    assert json.loads(passed.output)["gate"]["status"] == "pass"

    saved = tmp_path / "saved.json"
    assert (
        runner.invoke(cli.app, ["extraction-regression", "--out", str(saved)]).exit_code
        == 0
    )
    documents = _load_documents()
    for document in documents:
        document["description"] = "\n".join(
            line
            for line in document["description"].splitlines()
            if not line.startswith("Employer:")
            and not line.startswith("Location:")
            and "Nairobi" not in line
            and "Mombasa" not in line
        )
    degraded_path = tmp_path / "degraded.jsonl"
    degraded_path.write_text(
        "".join(json.dumps(doc, sort_keys=True) + "\n" for doc in documents),
        encoding="utf-8",
    )
    failed = runner.invoke(
        cli.app,
        [
            "extraction-regression",
            "--fixtures",
            str(degraded_path),
            "--baseline",
            str(saved),
        ],
    )
    assert failed.exit_code == 1, failed.output
    gate = json.loads(failed.output)["gate"]
    assert gate["status"] == "fail"
    assert {item["field"] for item in gate["regressions"]} >= {
        "organization",
        "location",
    }


def test_report_output_can_be_written(tmp_path):
    runner = CliRunner()
    out = tmp_path / "report.json"
    result = runner.invoke(
        cli.app,
        ["extraction-regression", "--out", str(out)],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["report"]["documents"] == 7


def test_cli_extraction_regression_benchmark_uses_reviewed_labels(
    tmp_path, db_session_factory, monkeypatch
):
    rows = [
        (
            51,
            "myjobmag.co.ke",
            "Front Office Assistant",
            "Front Office Assistant\nEmployer: Example Charity\nLocation: Nairobi\n",
        ),
        (
            52,
            "gov_careers",
            "County ICT Officer",
            "County ICT Officer\nEmployer: Example County Government\nLocation: Nakuru\n",
        ),
    ]
    db = db_session_factory()
    try:
        for job_id, source, title, description in rows:
            db.add(
                JobPost(
                    id=job_id,
                    source=source,
                    title_raw=title,
                    description_raw=description,
                    url=f"https://example.test/jobs/{job_id}",
                )
            )
        db.commit()
    finally:
        db.close()
    monkeypatch.setattr(cli, "SessionLocal", db_session_factory)

    benchmark = tmp_path / "benchmark"
    benchmark.mkdir()
    manifest = []
    labels = []
    synthetic_documents = []
    for job_id, source, title, description in rows:
        digest = text_sha256(title, description)
        manifest.append(
            {
                "job_id": job_id,
                "source": source,
                "title": title,
                "title_shape": "plain",
                "description_chars": len(description),
                "text_sha256": digest,
                "benchmark_version": "ner-benchmark-v1",
            }
        )
        synthetic_documents.append(
            {
                "job_id": job_id,
                "source": source,
                "title": title,
                "description": description,
                "text_sha256": digest,
            }
        )
    labels = [
        {
            "job_id": 51,
            "status": "reviewed",
            "text_sha256": text_sha256(rows[0][2], rows[0][3]),
            "organization": {"value": "Example Charity"},
            "location": {"value": "Nairobi"},
        },
        {
            "job_id": 52,
            "status": "reviewed",
            "text_sha256": text_sha256(rows[1][2], rows[1][3]),
            "organization": {"value": "Example County Government"},
            "location": {"value": "Nakuru"},
        },
    ]
    (benchmark / "manifest.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in manifest),
        encoding="utf-8",
    )
    (benchmark / "labels.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in labels),
        encoding="utf-8",
    )
    baseline_docs, _ = build_label_documents(synthetic_documents, labels)
    baseline_path = tmp_path / "baseline.json"
    baseline_path.write_text(
        json.dumps(evaluate_fixtures(baseline_docs), sort_keys=True),
        encoding="utf-8",
    )

    runner = CliRunner()
    passed = runner.invoke(
        cli.app,
        [
            "extraction-regression-benchmark",
            "--benchmark",
            str(benchmark),
            "--baseline",
            str(baseline_path),
        ],
    )
    assert passed.exit_code == 0, passed.output
    payload = json.loads(passed.output)
    assert payload["gate"]["status"] == "pass"
    assert payload["labels"]["label_statuses"] == ["reviewed"]
    assert payload["labels"]["reviewed"] is True
    assert payload["report"]["fields"]["organization"]["documents"] == 2
    assert payload["report"]["fields"]["location"]["documents"] == 2
    assert payload["report"]["fields"]["skills"]["documents"] == 0
    assert set(payload["report"]["by_source"]) == {"gov_careers", "myjobmag.co.ke"}

    baseline_path.write_text(passed.output, encoding="utf-8")
    bad_labels = [
        {**labels[0]},
        {**labels[1], "location": {"value": "Mombasa"}},
    ]
    bad_path = tmp_path / "bad_labels.jsonl"
    bad_path.write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in bad_labels),
        encoding="utf-8",
    )
    failed = runner.invoke(
        cli.app,
        [
            "extraction-regression-benchmark",
            "--benchmark",
            str(benchmark),
            "--labels",
            str(bad_path),
            "--baseline",
            str(baseline_path),
        ],
    )
    assert failed.exit_code == 1, failed.output
    gate = json.loads(failed.output)["gate"]
    assert gate["status"] == "fail"
    assert any(
        item["source"] == "gov_careers" and item["field"] == "location"
        for item in gate["regressions"]
    )

    missing = tmp_path / "no_labels"
    missing.mkdir()
    (missing / "manifest.jsonl").write_text(
        (benchmark / "manifest.jsonl").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    no_review = runner.invoke(
        cli.app,
        ["extraction-regression-benchmark", "--benchmark", str(missing)],
    )
    assert no_review.exit_code == 1
    assert "No reviewed labels" in no_review.output

    (missing / "predictions.jsonl").write_text(
        "".join(
            json.dumps(
                {
                    "job_id": item["job_id"],
                    "text_sha256": item["text_sha256"],
                    "organization": {"value": item["organization"]["value"]},
                    "location": {"value": item["location"]["value"]},
                },
                sort_keys=True,
            )
            + "\n"
            for item in labels
        ),
        encoding="utf-8",
    )
    prelabel_blocked = runner.invoke(
        cli.app,
        ["extraction-regression-benchmark", "--benchmark", str(missing)],
    )
    assert prelabel_blocked.exit_code == 1
    prelabels = runner.invoke(
        cli.app,
        [
            "extraction-regression-benchmark",
            "--benchmark",
            str(missing),
            "--allow-prelabels",
        ],
    )
    assert prelabels.exit_code == 0, prelabels.output
    prelabel_payload = json.loads(prelabels.output)
    assert prelabel_payload["labels"]["label_statuses"] == ["predicted"]
    assert prelabel_payload["labels"]["reviewed"] is False


@pytest.mark.parametrize(
    "bad", ["{}", "null", "{", '{"report":{"fields":{}}}', '{"by_source":{"x":{}}}']
)
def test_cli_rejects_invalid_baseline(tmp_path, bad):
    path = tmp_path / "invalid.json"
    path.write_text(bad)
    result = CliRunner().invoke(
        cli.app, ["extraction-regression", "--baseline", str(path)]
    )
    assert result.exit_code == 2
    assert "baseline" in result.output


@pytest.mark.parametrize(
    "snippet,field",
    [("Acme invented", "title"), ("Acme", "description"), ("Acme", "other")],
)
def test_entity_evidence_requires_matching_source(snippet, field):
    doc = {"job_id": 1, "title": "Acme", "gold": {"organization": "Acme"}}
    entity = {
        "value": "Acme",
        "start": 0,
        "end": 4,
        "field": field,
        "evidence": snippet,
    }
    report = evaluate_fixtures([doc], {1: {"organization": entity}})
    assert report["fields"]["organization"]["evidence_support"] == 0
