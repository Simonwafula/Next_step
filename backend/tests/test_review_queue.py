"""ML-EVAL-01: prioritized review queue and focused annotation."""

from __future__ import annotations

import json

from typer.testing import CliRunner

import cli
from app.db.models import JobPost
from app.evaluation.entity_annotation import (
    latest_labels,
    locate_surface,
    run_annotation_session,
)
from app.evaluation.entity_benchmark import read_jsonl, text_sha256
from app.evaluation.extraction_regression import build_label_documents
from app.evaluation.review_queue import (
    accept_queue_agreements,
    build_review_queue,
    queue_prediction_map,
)


def _entity(document, value, *, evidence=None):
    location = locate_surface(document.get("title"), document.get("description"), value)
    assert location and location["field"]
    field = location["field"]
    start, end = location["start"], location["end"]
    if evidence is None:
        evidence = (document.get(field) or "")[start:end]
    return {**location, "evidence": evidence}


def _documents():
    return [
        {
            "job_id": 1,
            "source": "myjobmag.co.ke",
            "title_shape": "at_pattern",
            "title": "Accountant at Acme",
            "description": "Employer: Acme\nLocation: Nairobi\n",
            "text_sha256": "h1",
        },
        {
            "job_id": 2,
            "source": "runinga.com",
            "title_shape": "plain",
            "title": "Driver",
            "description": "Employer: Beta Ltd\nLocation: Mombasa\n",
            "text_sha256": "h2",
        },
        {
            "job_id": 3,
            "source": "jobwebkenya.com",
            "title_shape": "plain",
            "title": "Chef",
            "description": "Location: Kisumu\n",
            "text_sha256": "h3",
        },
        {
            "job_id": 4,
            "source": "brightermonday.co.ke",
            "title_shape": "plain",
            "title": "Nurse",
            "description": "No entity here.\n",
            "text_sha256": "h4",
        },
        {
            "job_id": 5,
            "source": "myjobmag.co.ke",
            "title_shape": "at_pattern",
            "title": "Clerk at Gamma",
            "description": "Employer: Gamma\nLocation: Nakuru\n",
            "text_sha256": "h5",
        },
        {
            "job_id": 6,
            "source": "jobwebkenya.com",
            "title_shape": "plain",
            "title": "Manager",
            "description": "Location: Eldoret\n",
            "text_sha256": "h6",
        },
        {
            "job_id": 7,
            "source": "runinga.com",
            "title_shape": "roundup",
            "title": "Vacancies 2026",
            "description": "Employer: Missing Ref\nLocation: Nyeri\n",
            "text_sha256": "h7",
        },
    ]


def _predictions(documents):
    by_id = {int(item["job_id"]): item for item in documents}
    current = {
        1: {
            "organization": _entity(by_id[1], "Acme"),
            "location": _entity(by_id[1], "Nairobi"),
        },
        2: {
            "organization": _entity(by_id[2], "Beta Ltd"),
            "location": _entity(by_id[2], "Mombasa"),
        },
        3: {"organization": None, "location": None},
        4: {"organization": None, "location": None},
        5: {
            "organization": _entity(by_id[5], "Gamma"),
            "location": _entity(by_id[5], "Nakuru"),
        },
        6: {
            "organization": None,
            "location": {
                "value": "Eldoret",
                "field": "description",
                "start": 0,
                "end": 7,
                "evidence": "Location",
            },
        },
        7: {
            "organization": _entity(by_id[7], "Missing Ref"),
            "location": _entity(by_id[7], "Nyeri"),
        },
    }
    reference = {
        1: {"organization": {"value": "Acme"}, "location": {"value": "Nairobi"}},
        2: {"organization": {"value": "Beta Ltd"}, "location": {"value": "Nairobi"}},
        3: {"organization": None, "location": {"value": "Kisumu"}},
        4: {"organization": None, "location": None},
        5: {"organization": None, "location": {"value": "Nakuru"}},
        6: {"organization": None, "location": {"value": "Eldoret"}},
    }
    return current, reference


def test_queue_classifies_prioritizes_and_omits_descriptions():
    documents = _documents()
    current, reference = _predictions(documents)
    payload = build_review_queue(
        documents,
        current,
        reference,
        existing_labels={1: {"job_id": 1}},
    )
    rows = {int(row["job_id"]): row for row in payload["rows"]}

    assert rows[1]["status"] == "agreement"
    assert rows[1]["already_reviewed"] is True
    assert rows[4]["status"] == "agreement"
    assert rows[2]["status"] == "needs_review"
    assert rows[2]["issues"] == [{"field": "location", "type": "value_conflict"}]
    assert rows[2]["fields"]["location"]["current"]["value"] == "Mombasa"
    assert rows[2]["fields"]["location"]["reference"]["value"] == "Nairobi"
    assert rows[3]["status"] == "needs_review"
    assert rows[3]["issues"] == [{"field": "location", "type": "missing_prediction"}]
    assert rows[5]["issues"] == [{"field": "organization", "type": "extra_prediction"}]
    assert rows[6]["issues"] == [{"field": "location", "type": "evidence_error"}]
    assert rows[7]["issues"] == [
        {"field": "organization", "type": "missing_reference"},
        {"field": "location", "type": "missing_reference"},
    ]
    assert rows[6]["priority"] == 0
    assert rows[7]["priority"] == 0
    assert rows[2]["priority"] == 1
    assert rows[1]["priority"] == 9
    priorities = [row["priority"] for row in payload["rows"]]
    assert priorities == sorted(priorities)

    summary = payload["summary"]
    assert summary["documents"] == 7
    assert summary["needs_review"] == 5
    assert summary["agreement"] == 2
    assert summary["already_reviewed"] == 1
    assert summary["issue_counts"]["location:value_conflict"] == 1
    assert summary["by_source"]["runinga.com"] == {
        "documents": 2,
        "needs_review": 2,
        "agreement": 0,
        "already_reviewed": 0,
    }
    assert "description" not in payload["rows"][0]
    assert "evidence" not in rows[1]["fields"]["organization"]["current"]


def test_accept_queue_agreements_writes_review_method_and_skips_existing(tmp_path):
    all_documents = _documents()
    documents = all_documents[:3]
    current, reference = _predictions(all_documents)
    reference[2]["location"]["value"] = "Mombasa"
    reference[3] = {"organization": None, "location": {"value": "Kisumu"}}
    queue = build_review_queue(documents, current, reference)["rows"]
    labels_path = tmp_path / "labels.jsonl"
    existing = {1: {"job_id": 1}}
    messages = []

    result = accept_queue_agreements(
        documents,
        queue,
        labels_path,
        existing,
        annotator="tester",
        echo=messages.append,
    )

    assert result == {"accepted": 1, "skipped": 1}
    labels = latest_labels(read_jsonl(labels_path))
    assert set(labels) == {2}
    assert labels[2]["status"] == "reviewed"
    assert labels[2]["prefilled"] is True
    assert labels[2]["review_method"] == "queue_agreement"
    assert labels[2]["organization"]["value"] == "Beta Ltd"
    assert labels[2]["organization"]["field"] == "description"
    assert labels[2]["location"]["value"] == "Mombasa"
    location = labels[2]["location"]
    assert documents[1]["description"][location["start"] : location["end"]] == "Mombasa"
    assert 2 in existing
    assert any("Accepted 1 queue agreement" in line for line in messages)
    _, metadata = build_label_documents(documents, read_jsonl(labels_path))
    assert metadata["reviewed"] is True
    assert metadata["review_methods"] == {"queue_agreement": 1}
    assert metadata["prefilled_labels"] == 1

    agreement_row = next(row for row in queue if row["job_id"] == 2)
    stale_queue = [dict(agreement_row, text_sha256="changed")]
    stale_resisted = latest_labels(read_jsonl(labels_path))
    stale_resisted.pop(2)
    stale_messages = []
    stale_result = accept_queue_agreements(
        documents,
        stale_queue,
        tmp_path / "stale-labels.jsonl",
        stale_resisted,
        annotator="tester",
        echo=stale_messages.append,
    )
    assert stale_result == {"accepted": 0, "skipped": 1}
    assert not (tmp_path / "stale-labels.jsonl").exists()


def test_annotation_session_shows_queue_evidence_and_reference(tmp_path):
    all_documents = _documents()
    documents = all_documents[:1]
    current, reference = _predictions(all_documents)
    reference[1]["location"]["value"] = "Upper Hill"
    row = build_review_queue(documents, current, reference)["rows"][0]
    predictions = queue_prediction_map([row])
    messages = []
    labels_path = tmp_path / "labels.jsonl"
    answers = iter(["a"])
    result = run_annotation_session(
        documents,
        {},
        predictions,
        labels_path,
        annotator="tester",
        prompt=lambda _: next(answers),
        echo=messages.append,
        queue={1: row},
    )

    assert result == {"reviewed": 1, "accepted": 1, "edited": 0, "no_entity": 0}
    joined = "\n".join(messages)
    assert "Queue: needs_review priority=1 issues=location value_conflict" in joined
    assert "location evidence (description): Nairobi" in joined
    assert "location reference: Upper Hill" in joined


def test_cli_review_queue_and_focused_annotate(
    tmp_path, db_session_factory, monkeypatch
):
    rows = [
        (
            61,
            "myjobmag.co.ke",
            "Accountant at Example Co",
            "Employer: Example Co\nLocation: Nairobi\n",
        ),
        (
            62,
            "runinga.com",
            "Driver",
            "Employer: Example Co\nLocation: Mombasa\n",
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
    for job_id, source, title, description in rows:
        manifest.append(
            {
                "job_id": job_id,
                "source": source,
                "title": title,
                "title_shape": "plain",
                "text_sha256": text_sha256(title, description),
                "benchmark_version": "ner-benchmark-v1",
            }
        )
    (benchmark / "manifest.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in manifest),
        encoding="utf-8",
    )
    reference = [
        {
            "job_id": 61,
            "organization": {"value": "Example Co"},
            "location": {"value": "Nairobi"},
        },
        {
            "job_id": 62,
            "organization": {"value": "Example Co"},
            "location": {"value": "Nairobi"},
        },
    ]
    (benchmark / "predictions.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in reference),
        encoding="utf-8",
    )

    runner = CliRunner()
    queue_path = tmp_path / "queue.jsonl"
    queued = runner.invoke(
        cli.app,
        [
            "ner-review-queue",
            "--benchmark",
            str(benchmark),
            "--out",
            str(queue_path),
        ],
    )
    assert queued.exit_code == 0, queued.output
    summary = json.loads(queued.output.split("\nWrote", 1)[0])
    assert summary["documents"] == 2
    assert summary["agreement"] == 1
    assert summary["needs_review"] == 1
    queue_rows = read_jsonl(queue_path)
    assert [row["job_id"] for row in queue_rows] == [62, 61]
    assert queue_rows[0]["status"] == "needs_review"
    assert queue_rows[1]["status"] == "agreement"

    labels_path = tmp_path / "labels.jsonl"
    stale = tmp_path / "stale.jsonl"
    stale.write_text(
        "\n".join(
            json.dumps(row)
            for row in [dict(queue_rows[0], text_sha256="old"), queue_rows[1]]
        )
    )
    rejected = runner.invoke(
        cli.app,
        [
            "ner-annotate",
            "--benchmark",
            str(benchmark),
            "--queue",
            str(stale),
            "--accept-agreements",
            "--labels",
            str(labels_path),
        ],
        input="a\n",
    )
    assert rejected.exit_code == 2
    assert not labels_path.exists()
    annotated = runner.invoke(
        cli.app,
        [
            "ner-annotate",
            "--benchmark",
            str(benchmark),
            "--labels",
            str(labels_path),
            "--queue",
            str(queue_path),
            "--accept-agreements",
            "--annotator",
            "tester",
        ],
        input="a\n",
    )
    assert annotated.exit_code == 0, annotated.output
    labels = latest_labels(read_jsonl(labels_path))
    assert set(labels) == {61, 62}
    assert labels[61]["review_method"] == "queue_agreement"
    assert labels[61]["prefilled"] is True
    assert labels[61]["location"]["value"] == "Nairobi"
    assert labels[62]["status"] == "reviewed"
    assert "review_method" not in labels[62]
    assert labels[62]["location"]["value"] == "Mombasa"
    assert "Queue: needs_review" in annotated.output
    assert "location reference: Nairobi" in annotated.output

    no_queue = runner.invoke(
        cli.app,
        ["ner-annotate", "--benchmark", str(benchmark), "--accept-agreements"],
    )
    assert no_queue.exit_code == 1
    assert "--accept-agreements requires --queue" in no_queue.output


def test_missing_or_stale_predictions_cannot_become_agreements():
    import pytest

    docs = _documents()
    current, reference = _predictions(docs)
    current[4]["text_sha256"] = "old"
    with pytest.raises(ValueError, match="Stale current"):
        build_review_queue(docs, current, reference)
    del current[4]
    with pytest.raises(ValueError, match="Incomplete current"):
        build_review_queue(docs, current, reference)


def test_bulk_review_skips_malformed_agreements(tmp_path):
    docs = _documents()
    current, reference = _predictions(docs)
    rows = build_review_queue(docs, current, reference)["rows"]
    row = next(r for r in rows if r["job_id"] == 1)
    path = tmp_path / "labels.jsonl"
    result = accept_queue_agreements(
        docs,
        [dict(row, fields={}), dict(row, text_sha256="")],
        path,
        {},
        annotator="tester",
    )
    assert result == {"accepted": 0, "skipped": 2}
    assert not path.exists()
