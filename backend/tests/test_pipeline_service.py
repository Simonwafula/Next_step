from datetime import datetime

from typer.testing import CliRunner

import cli
from app.core.locks import file_lock
from app.db.models import JobEntities, JobPost, ProcessingLog
from app.services.pipeline_service import PipelineOptions, run_incremental_pipeline


def _pipeline_job():
    return JobPost(
        source="rss",
        url="https://example.com/jobs/pipeline-1",
        url_hash="hash-pipeline-1",
        title_raw="Junior Data Analyst",
        description_raw="We need SQL and Excel skills with 2 years experience.",
        first_seen=datetime.utcnow(),
        last_seen=datetime.utcnow(),
    )


def test_incremental_pipeline_can_post_process(db_session_factory, tmp_path):
    db = db_session_factory()
    db.add(_pipeline_job())
    db.commit()

    opts = PipelineOptions(
        ingest_incremental=False,
        scrape_sites=False,
        post_process=True,
        post_process_limit=25,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        lock_path=str(tmp_path / "pipeline.lock"),
    )

    result = run_incremental_pipeline(db, opts=opts)
    assert result["status"] == "success"
    assert result["run_id"]
    assert result["steps"]["post_process"]["status"] == "success"

    job = (
        db.query(JobPost)
        .filter(JobPost.url == "https://example.com/jobs/pipeline-1")
        .one()
    )
    assert job.processed_at is not None

    ents = db.query(JobEntities).filter(JobEntities.job_id == job.id).one_or_none()
    assert ents is not None

    log = (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "pipeline_incremental")
        .order_by(ProcessingLog.id.desc())
        .first()
    )
    assert log is not None
    assert log.results["run_id"] == result["run_id"]
    assert log.results["status"] == "success"
    assert log.results["details"]["steps"]["post_process"]["status"] == "success"
    db.close()


def test_pipeline_skips_when_lock_held(db_session_factory, tmp_path):
    db = db_session_factory()
    lock_path = tmp_path / "pipeline.lock"
    base_opts = PipelineOptions(
        ingest_incremental=False,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        lock_path=str(lock_path),
    )

    with file_lock(lock_path) as acquired:
        assert acquired
        skipped = run_incremental_pipeline(db, opts=base_opts)

    assert skipped["status"] == "skipped"
    assert skipped["reason"] == "skipped_lock_held"
    assert skipped["steps"] == {}
    assert db.query(ProcessingLog).count() == 0

    # The lock is released once the first invocation has finished.
    completed = run_incremental_pipeline(db, opts=base_opts)
    assert completed["status"] == "success"
    assert completed["run_id"]
    assert set(completed["steps"]) == {
        "ingest_incremental",
        "scrape_sites",
        "post_process",
        "dedupe",
        "embed",
        "analytics",
    }
    for step in completed["steps"].values():
        assert step["run_id"] == completed["run_id"]
        assert step["status"] == "skipped"
    db.close()


def test_pipeline_logs_run_id_and_stage_statuses(db_session_factory, tmp_path):
    db = db_session_factory()
    opts = PipelineOptions(
        ingest_incremental=False,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        lock_path=str(tmp_path / "pipeline.lock"),
    )

    result = run_incremental_pipeline(db, opts=opts)
    log = (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "pipeline_incremental")
        .one()
    )

    assert log.results["run_id"] == result["run_id"]
    assert log.results["details"]["run_id"] == result["run_id"]
    assert log.results["details"]["steps"]["embed"]["status"] == "skipped"
    db.close()


def test_pipeline_cli_exits_cleanly_when_lock_held(tmp_path, monkeypatch):
    lock_file = tmp_path / "cli-pipeline.lock"
    monkeypatch.setenv("NEXTSTEP_PIPELINE_LOCK_PATH", str(lock_file))

    with file_lock(lock_file) as acquired:
        assert acquired
        result = CliRunner().invoke(cli.app, ["pipeline"])

    assert result.exit_code == 0, result.output
    assert "skipped_lock_held" in result.output
