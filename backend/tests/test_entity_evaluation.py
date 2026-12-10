"""AUD-26: benchmark sampling, annotation, and entity evaluation."""

from datetime import datetime

import pytest

from app.db.models import JobPost
from app.evaluation.entity_annotation import (
    build_label,
    latest_labels,
    run_annotation_session,
)
from app.evaluation.entity_benchmark import (
    BenchmarkDriftError,
    load_documents,
    read_jsonl,
    sample_benchmark,
    text_sha256,
    title_shape,
)
from app.evaluation.entity_metrics import evaluate, normalize_value


def _job(db, n, title, description="", source="myjobmag", active=True):
    db.add(
        JobPost(
            source=source,
            url=f"https://example.com/bench/{n}",
            title_raw=title,
            description_raw=description,
            first_seen=datetime(2026, 12, 1),
            last_seen=datetime(2026, 12, 1),
            is_active=active,
        )
    )


def test_title_shape_classification():
    assert title_shape("Accountant at Safaricom") == "at_pattern"
    assert title_shape("Safaricom Jobs 2026 - 4 Vacancies") == "roundup"
    assert title_shape("HEAD CHEF") == "plain"
    assert title_shape("") == "plain"


def test_sample_is_deterministic_and_stratified(db_session_factory):
    db = db_session_factory()
    sources = ["myjobmag", "jobwebkenya", "brightermonday", "runinga"]
    for index in range(40):
        source = sources[index % len(sources)]
        title = (
            "Accountant at Safaricom"
            if index % 3 == 0
            else "Safaricom Jobs 2026 - Vacancies"
            if index % 3 == 1
            else "HEAD CHEF"
        )
        _job(db, index, title, source=source)
    _job(db, 99, "Inactive at Safaricom", active=False)
    db.commit()

    first = sample_benchmark(db, size=16, seed=7)
    second = sample_benchmark(db, size=16, seed=7)
    assert [item["job_id"] for item in first] == [item["job_id"] for item in second]
    assert len(first) == 16
    assert len({item["job_id"] for item in first}) == 16
    assert 99 not in {item["job_id"] for item in first}
    assert {item["source"] for item in first} == set(sources)
    assert {item["title_shape"] for item in first} == {
        "at_pattern",
        "roundup",
        "plain",
    }


def test_load_documents_detects_drift(db_session_factory):
    db = db_session_factory()
    _job(db, 1, "Accountant at Safaricom", "Based in Nairobi.")
    db.commit()
    manifest = sample_benchmark(db, size=1, seed=1)
    db.query(JobPost).filter(JobPost.id == 1).update(
        {"description_raw": "Changed text"}
    )
    db.commit()

    with pytest.raises(BenchmarkDriftError):
        load_documents(db, manifest)
    documents = load_documents(db, manifest, allow_drift=True)
    assert documents[0]["description"] == "Changed text"


def test_build_label_records_offsets_and_missing_surface():
    label = build_label(
        5,
        "Accountant at Safaricom",
        "Based in Nairobi.",
        "Safaricom",
        "Nairobi",
        annotator="tester",
        text_hash=text_sha256("Accountant at Safaricom", "Based in Nairobi."),
    )
    assert label["organization"] == {
        "value": "Safaricom",
        "field": "title",
        "start": 14,
        "end": 23,
    }
    assert label["location"]["field"] == "description"
    assert label["status"] == "reviewed"

    dangling = build_label(
        6,
        "Accountant",
        "",
        "Not In Text Ltd",
        None,
        annotator="tester",
        text_hash="x",
    )
    assert dangling["organization"]["start"] is None


def test_annotation_session_accept_edit_and_no_entity(tmp_path):
    documents = [
        {"job_id": 1, "title": "A at Acme", "description": "", "text_sha256": "a"},
        {"job_id": 2, "title": "B at Beta", "description": "", "text_sha256": "b"},
        {"job_id": 3, "title": "HEAD CHEF", "description": "", "text_sha256": "c"},
    ]
    predictions = {
        1: {
            "organization": {"value": "Acme"},
            "location": None,
        },
        2: {
            "organization": {"value": "Beta"},
            "location": None,
        },
    }
    answers = iter(["a", "e", "Gamma", "-", "n"])
    labels_path = tmp_path / "labels.jsonl"
    result = run_annotation_session(
        documents,
        {},
        predictions,
        labels_path,
        annotator="tester",
        prompt=lambda _: next(answers),
        echo=lambda _: None,
    )
    assert result == {"reviewed": 3, "accepted": 1, "edited": 1, "no_entity": 1}
    labels = latest_labels(read_jsonl(labels_path))
    assert labels[1]["organization"]["value"] == "Acme"
    assert labels[1]["prefilled"] is True
    assert labels[2]["organization"]["value"] == "Gamma"
    assert labels[3]["organization"] is None and labels[3]["location"] is None


def test_metrics_handle_matches_false_positives_and_absences():
    labels = [
        {
            "job_id": 1,
            "organization": {"value": "Safaricom Limited", "field": "title"},
            "location": {"value": "Nairobi", "field": "title"},
        },
        {
            "job_id": 2,
            "organization": {"value": "KCB Bank"},
            "location": None,
        },
        {"job_id": 3, "organization": None, "location": None},
    ]
    predictions = {
        1: {
            "organization": {
                "value": "safaricom limited",
                "field": "title",
                "start": 0,
                "end": 17,
            },
            "location": {"value": "Mombasa", "field": "description"},
        },
        2: {"organization": None, "location": None},
        3: {"organization": None, "location": {"value": "Nairobi"}},
    }
    report = evaluate(labels, predictions)
    org = report["entities"]["organization"]
    assert (org["true_positive"], org["false_positive"], org["false_negative"]) == (
        1,
        0,
        1,
    )
    loc = report["entities"]["location"]
    assert (loc["true_positive"], loc["false_positive"], loc["false_negative"]) == (
        0,
        2,
        1,
    )
    assert report["no_entity"]["gold"] == 1
    assert report["no_entity"]["correct"] == 0
    assert normalize_value("  KCB   Bank. ") == "kcb bank"
