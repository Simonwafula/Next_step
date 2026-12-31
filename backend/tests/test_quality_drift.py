"""ML-EVAL-12: quality drift alerts on a degraded fixture and recovery.

Reports are built in memory from synthetic adverts with the same validator that
``quality-audit`` uses, so no database or production data is involved.
"""

from __future__ import annotations

import json

from typer.testing import CliRunner

import cli
from app.db.models import JobPost, Organization
from app.normalization.text_segmentation import clean_description
from app.services.extraction_quality import per_source_report, validate_jobs
from app.services.quality_drift import (
    compare_reports,
    metric_rates,
)

HEALTHY_RAW = """Human Resources Officer
Job Type: Full-time
Responsibilities:
- Manage recruitment processes end to end
- Administer payroll and employee records
Requirements:
- Degree in human resources management
- Experience with talent acquisition
Posted 20 December 2026. Closing date 8 January 2027.
"""

HEALTHY_REQUIREMENTS = (
    "Degree in human resources management\nExperience with talent acquisition"
)


def _healthy(job_id: int, source: str) -> JobPost:
    job = JobPost(
        id=job_id,
        source=source,
        url=f"https://{source}/job/{job_id}",
        source_url=f"https://www.{source}/job/{job_id}",
        title_raw="Human Resources Officer",
        description_raw=HEALTHY_RAW,
        description_clean=clean_description(HEALTHY_RAW),
        requirements_raw=HEALTHY_REQUIREMENTS,
        location_id=3,
        tenure="full-time",
        application_url="https://jobs.example-careers.test/apply/hr-officer",
        is_active=True,
    )
    job.organization = Organization(name="Example Bank")
    return job


def _degraded(job_id: int, source: str) -> JobPost:
    job = JobPost(
        id=job_id,
        source=source,
        url=f"https://{source}/job/{job_id}",
        source_url=f"https://www.{source}/job/{job_id}",
        title_raw="Human Resources Officer",
        description_raw=HEALTHY_RAW,
        description_clean=" ".join(HEALTHY_RAW.split()),
        requirements_raw=None,
        location_id=None,
        tenure="full-time",
        application_url=None,
        is_active=True,
    )
    return job


def _report(jobs: list[JobPost]) -> dict:
    return {"summary": per_source_report(validate_jobs(jobs))}


def _batch(source: str, count: int, build, start: int) -> list[JobPost]:
    return [build(start + index, source) for index in range(count)]


A = "myjobmag.co.ke"
B = "runinga.com"
SMALL = "jobwebkenya.com"


def _reference() -> dict:
    return _report(_batch(A, 25, _healthy, 1) + _batch(B, 25, _healthy, 101))


def _degraded_current() -> dict:
    return _report(
        _batch(A, 25, _degraded, 1)
        + _batch(B, 25, _healthy, 101)
        + _batch(SMALL, 5, _degraded, 201)
    )


def test_degraded_source_alerts_on_stored_field_regressions():
    result = compare_reports(_reference(), _degraded_current())

    assert result["status"] == "alert"
    alerts = {(a["source"], a["metric"]) for a in result["alerts"]}
    assert (A, "missing_requirements") in alerts
    assert (A, "lost_line_breaks") in alerts
    assert (A, "location_gaps") in alerts
    assert (A, "employer_gaps") in alerts
    assert (A, "failed_rate") in alerts
    assert not any(source == B for source, _ in alerts)


def test_alert_reports_reference_current_and_rise():
    result = compare_reports(_reference(), _degraded_current())
    item = next(
        a
        for a in result["alerts"]
        if a["source"] == A and a["metric"] == "missing_requirements"
    )
    assert item["reference_rate"] == 0.0
    assert item["current_rate"] == 1.0
    assert item["rise"] == 1.0
    assert item["current_total"] == 25


def test_source_without_baseline_is_not_compared():
    result = compare_reports(_reference(), _degraded_current())
    assert SMALL in result["no_baseline"]
    assert SMALL not in result["sources_compared"]


def test_small_sample_never_alerts():
    reference = _report(_batch(SMALL, 5, _healthy, 201))
    current = _report(_batch(SMALL, 5, _degraded, 201))
    result = compare_reports(reference, current)
    assert result["status"] == "ok"
    assert result["sources_compared"] == []
    assert result["insufficient_sample"] == [
        {"source": SMALL, "reference_total": 5, "current_total": 5}
    ]


def test_recovery_clears_the_alert():
    reference = _reference()
    degraded = compare_reports(reference, _degraded_current())
    assert degraded["status"] == "alert"

    recovered = compare_reports(
        reference, _report(_batch(A, 25, _healthy, 1) + _batch(B, 25, _healthy, 101))
    )
    assert recovered["status"] == "ok"
    assert recovered["alerts"] == []
    assert A in recovered["sources_compared"]


def test_unavailable_metrics_are_reported_separately():
    result = compare_reports(_reference(), _reference())
    metrics = {item["metric"] for item in result["unavailable"]}
    assert metrics == {"ambiguous_skills", "ranking_quality"}
    assert result["status"] == "ok"


def test_metric_rates_accept_bare_summary_and_audit_wrapper():
    summary = _reference()["summary"]
    assert metric_rates(summary) == metric_rates({"summary": summary})


def test_alerts_are_deterministic():
    first = compare_reports(_reference(), _degraded_current())
    second = compare_reports(_reference(), _degraded_current())
    assert first == second


def test_cli_exits_nonzero_on_alert_and_zero_on_recovery(tmp_path):
    reference_path = tmp_path / "reference.json"
    degraded_path = tmp_path / "degraded.json"
    recovered_path = tmp_path / "recovered.json"
    reference_path.write_text(json.dumps(_reference()), encoding="utf-8")
    degraded_path.write_text(json.dumps(_degraded_current()), encoding="utf-8")
    recovered_path.write_text(
        json.dumps(_report(_batch(A, 25, _healthy, 1) + _batch(B, 25, _healthy, 101))),
        encoding="utf-8",
    )
    runner = CliRunner()

    alert = runner.invoke(
        cli.app,
        [
            "quality-drift",
            "--reference",
            str(reference_path),
            "--current",
            str(degraded_path),
        ],
    )
    assert alert.exit_code == 1, alert.output
    assert json.loads(alert.output)["status"] == "alert"

    ok = runner.invoke(
        cli.app,
        [
            "quality-drift",
            "--reference",
            str(reference_path),
            "--current",
            str(recovered_path),
        ],
    )
    assert ok.exit_code == 0, ok.output
    assert json.loads(ok.output)["status"] == "ok"
