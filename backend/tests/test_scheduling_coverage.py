from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from typer.testing import CliRunner

import cli
from app.core.locks import file_lock, job_locks, job_lock_path, write_lock_path
from app.db.models import IngestionState, JobEmbedding, JobPost, ProcessingLog
from app.ingestion import runner
from app.ml import embeddings as embeddings_module
from app.ml.embeddings import run_incremental_embeddings
from app.services.pipeline_service import PipelineOptions, run_incremental_pipeline

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write_sources_config(tmp_path: Path, sources: list[dict]) -> str:
    import yaml

    path = tmp_path / "sources.yaml"
    path.write_text(yaml.safe_dump({"sources": sources}), encoding="utf-8")
    return str(path)


def _add_job(db, index: int, description: str | None = "Python and SQL skills"):
    job = JobPost(
        source="test",
        url=f"https://example.com/scheduled/{index}",
        url_hash=f"sched-{index}",
        title_raw=f"Scheduled Job {index}",
        description_raw=description,
    )
    db.add(job)
    db.flush()
    return job


def test_ingestion_interval_skips_until_ingest_state_is_old(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    config_path = _write_sources_config(
        tmp_path,
        [{"name": "Interval Feed", "type": "rss", "url": "https://feed.example/rss"}],
    )
    calls = []

    def fake_ingest_rss(db, **src):
        calls.append(src.get("url"))
        return 2

    monkeypatch.setattr(runner, "ingest_rss", fake_ingest_rss)
    base = datetime.utcnow()

    first = runner.run_incremental_sources(
        db,
        config_paths=[config_path],
        min_interval_seconds=3600,
        now=base,
    )
    assert first["status"] == "success"
    assert first["ingested"] == 2
    assert calls == ["https://feed.example/rss"]
    state = db.query(IngestionState).filter_by(source_key="Interval Feed").one()
    first_last_run = state.last_run_at
    assert first_last_run is not None

    # Within the interval the source is skipped and state is left untouched.
    skipped = runner.run_incremental_sources(
        db,
        config_paths=[config_path],
        min_interval_seconds=3600,
        now=base + timedelta(minutes=10),
    )
    assert skipped["status"] == "skipped"
    assert skipped["ingested"] == 0
    assert skipped["skipped_sources"] == ["Interval Feed"]
    entry = skipped["results"]["Interval Feed"]
    assert entry["status"] == "skipped"
    assert entry["reason"] == "interval_not_elapsed"
    assert entry["remaining_seconds"] > 0
    assert len(calls) == 1
    db.expire_all()
    assert (
        db.query(IngestionState).filter_by(source_key="Interval Feed").one().last_run_at
        == first_last_run
    )

    # Once last_run_at is older than the interval, ingestion starts again.
    rerun = runner.run_incremental_sources(
        db,
        config_paths=[config_path],
        min_interval_seconds=3600,
        now=base + timedelta(hours=2),
    )
    assert rerun["status"] == "success"
    assert rerun["ingested"] == 2
    assert calls == ["https://feed.example/rss", "https://feed.example/rss"]
    db.close()


def test_ingestion_interval_env_configuration_and_partial_skip(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    config_path = _write_sources_config(
        tmp_path,
        [
            {"name": "Fresh Feed", "type": "rss", "url": "https://fresh.example/rss"},
            {"name": "Stale Feed", "type": "rss", "url": "https://stale.example/rss"},
        ],
    )
    monkeypatch.setattr(runner, "ingest_rss", lambda db, **src: 1)
    now = datetime.utcnow()
    db.add_all(
        [
            IngestionState(
                source_key="Fresh Feed",
                last_run_at=now - timedelta(minutes=5),
                last_count=1,
                status="success",
            ),
            IngestionState(
                source_key="Stale Feed",
                last_run_at=now - timedelta(hours=3),
                last_count=1,
                status="success",
            ),
        ]
    )
    db.commit()
    monkeypatch.setenv("NEXTSTEP_INGESTION_INTERVAL_SECONDS", "3600")

    report = runner.run_incremental_sources(db, config_paths=[config_path], now=now)
    assert report["min_interval_seconds"] == 3600.0
    assert report["status"] == "success"
    assert report["skipped_sources"] == ["Fresh Feed"]
    assert report["successful_sources"] == ["Stale Feed"]
    assert report["ingested"] == 1
    assert report["results"]["Fresh Feed"]["status"] == "skipped"
    assert report["results"]["Stale Feed"]["status"] == "success"
    db.close()


def test_embedding_coverage_is_reported_and_logged_every_run(
    db_session_factory, monkeypatch
):
    db = db_session_factory()
    _add_job(db, 1)
    _add_job(db, 2)
    _add_job(db, 3, description=None)
    db.commit()
    info_messages: list[str] = []
    original_info = embeddings_module.logger.info

    def capture_info(message, *args, **kwargs):
        info_messages.append(str(message % args if args else message))
        return original_info(message, *args, **kwargs)

    monkeypatch.setattr(embeddings_module.logger, "info", capture_info)

    first = run_incremental_embeddings(db)
    assert first["processed"] == 2
    coverage = first["coverage"]
    assert coverage["total_jobs"] == 3
    assert coverage["embedded_jobs"] == 2
    assert coverage["missing_jobs"] == 1
    assert coverage["jobs_with_text"] == 2
    assert coverage["jobs_without_text"] == 1
    assert coverage["coverage_pct"] == 66.7
    assert first["coverage_pct"] == 66.7
    assert any("Embedding coverage" in line for line in info_messages)
    assert any("2/3" in line for line in info_messages)

    # A no-op run still logs and returns coverage.
    info_messages.clear()
    second = run_incremental_embeddings(db)
    assert second["processed"] == 0
    assert second["total_pending"] == 0
    assert second["coverage"]["coverage_pct"] == 66.7
    assert any("Embedding coverage" in line for line in info_messages)
    assert db.query(JobEmbedding).count() == 2
    db.close()


def test_embed_cli_logs_coverage_and_skips_when_write_lock_held(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    _add_job(db, 1)
    db.add(_add_job(db, 2, description=None))
    db.commit()
    monkeypatch.setenv("NEXTSTEP_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.delenv("NEXTSTEP_WRITE_LOCK_PATH", raising=False)
    monkeypatch.delenv("NEXTSTEP_WRITE_LOCK_HELD", raising=False)
    monkeypatch.setenv(
        "NEXTSTEP_PIPELINE_LOCK_PATH", str(tmp_path / "locks" / "pipeline.lock")
    )
    monkeypatch.setattr(cli, "SessionLocal", lambda: db_session_factory())

    held = CliRunner().invoke(cli.app, ["embed"])
    assert held.exit_code == 0, held.output
    assert "Coverage:" in held.output
    log = (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "embedding")
        .order_by(ProcessingLog.id.desc())
        .first()
    )
    assert log is not None
    assert log.results["details"]["coverage"]["total_jobs"] == 2
    assert log.results["details"]["coverage"]["coverage_pct"] == 50.0

    with file_lock(write_lock_path()) as acquired:
        assert acquired
        skipped = CliRunner().invoke(cli.app, ["embed"])
    assert skipped.exit_code == 0, skipped.output
    assert "skipped_lock_held" in skipped.output
    assert (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "embedding")
        .count()
        == 1
    )
    db.close()


def test_shared_write_lock_prevents_overlapping_jobs(
    db_session_factory, tmp_path, monkeypatch
):
    monkeypatch.setenv("NEXTSTEP_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setenv(
        "NEXTSTEP_PIPELINE_LOCK_PATH", str(tmp_path / "locks" / "pipeline.lock")
    )
    monkeypatch.delenv("NEXTSTEP_WRITE_LOCK_PATH", raising=False)
    monkeypatch.delenv("NEXTSTEP_WRITE_LOCK_HELD", raising=False)

    assert job_lock_path("embeddings").name == "nextstep-embeddings.lock"
    assert write_lock_path().name == "nextstep-write.lock"
    assert job_lock_path("pipeline") == tmp_path / "locks" / "pipeline.lock"
    assert job_lock_path("pipeline") != write_lock_path()

    with job_locks("embeddings") as acquired:
        assert acquired is True
        with job_locks("analytics") as other:
            assert other is False
        with job_locks("embeddings") as same:
            assert same is False

    with file_lock(write_lock_path()) as acquired:
        assert acquired
        with job_locks("ingestion") as blocked:
            assert blocked is False

    # Pipeline also refuses to run while the shared write lock is held.
    db = db_session_factory()
    opts = PipelineOptions(
        ingest_incremental=False,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        lock_path=str(tmp_path / "locks" / "pipeline.lock"),
    )
    with file_lock(write_lock_path()) as acquired:
        assert acquired
        result = run_incremental_pipeline(db, opts=opts)
    assert result["status"] == "skipped"
    assert result["reason"] == "skipped_lock_held"
    db.close()


def test_wrapped_pipeline_is_not_blocked_by_its_own_shared_lock(
    db_session_factory, tmp_path, monkeypatch
):
    monkeypatch.setenv("NEXTSTEP_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.delenv("NEXTSTEP_WRITE_LOCK_PATH", raising=False)
    monkeypatch.setenv(
        "NEXTSTEP_PIPELINE_LOCK_PATH", str(tmp_path / "locks" / "pipeline.lock")
    )
    # Simulate run_scheduled_job.sh: shell already holds the shared write lock.
    monkeypatch.setenv("NEXTSTEP_WRITE_LOCK_HELD", "1")
    db = db_session_factory()
    opts = PipelineOptions(
        ingest_incremental=False,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
    )
    with file_lock(write_lock_path()) as acquired:
        assert acquired
        result = run_incremental_pipeline(db, opts=opts)
    assert result["status"] == "success"
    assert result["run_id"]
    db.close()


def test_systemd_units_cover_all_scheduled_jobs_and_installer_renders(tmp_path):
    systemd_dir = REPO_ROOT / "deploy" / "systemd"
    expected = {
        "nextstep-pipeline.timer": ["pipeline", "--scrape", "--process", "--dedupe"],
        "nextstep-ingestion.timer": ["ingest-incremental", "--min-interval-seconds"],
        "nextstep-embeddings.timer": ["embed", "--require-semantic", "--batch-size 8"],
        "nextstep-job-alerts.timer": ["job-alerts"],
        "nextstep-analytics.timer": ["analytics"],
        "nextstep-drift.timer": ["drift"],
        "nextstep-ranking-train.timer": ["train-ranking"],
    }
    calendars = []
    for timer_name, tokens in expected.items():
        timer_path = systemd_dir / timer_name
        assert timer_path.exists(), timer_name
        timer_text = timer_path.read_text(encoding="utf-8")
        assert "OnCalendar=" in timer_text
        if timer_name == "nextstep-job-alerts.timer":
            # Stagger the alert writer between hourly jobs and embedding runs.
            assert "OnCalendar=*-*-* *:07/15:00" in timer_text
        calendars.append(timer_text)

        service_name = timer_name.replace(".timer", ".service")
        service_path = systemd_dir / service_name
        assert service_path.exists(), service_name
        service_text = service_path.read_text(encoding="utf-8")
        assert "scripts/run_scheduled_job.sh" in service_text
        assert "User=nexts6451" in service_text
        for token in tokens:
            assert token in service_text, (service_name, token)
        # Job units must not isolate /tmp or they would bypass the shared lock.
        assert "PrivateTmp=yes" not in service_text
    assert "nextstep-backend.service" in [p.name for p in systemd_dir.glob("*.service")]

    # Distinct calendars for the long-running jobs (embeddings is every 30m by design).
    unique_calendars = {
        line
        for text in calendars
        for line in text.splitlines()
        if line.startswith("OnCalendar=") and ":15/30:" not in line
    }
    assert len(unique_calendars) == 6

    wrapper = REPO_ROOT / "scripts" / "run_scheduled_job.sh"
    installer = REPO_ROOT / "scripts" / "install_systemd_units.sh"
    assert os.access(wrapper, os.X_OK)
    assert os.access(installer, os.X_OK)

    install_dir = tmp_path / "systemd"
    env = os.environ.copy()
    env.update(
        {
            "SYSTEMD_DIR": str(install_dir),
            "SKIP_SYSTEMCTL": "1",
            "APP_USER": "nexts6451",
            "APP_GROUP": "nexts6451",
        }
    )
    result = subprocess.run(
        ["bash", str(installer)],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    installed = sorted(p.name for p in install_dir.iterdir())
    assert "nextstep-pipeline.service" in installed
    assert "nextstep-ingestion.timer" in installed
    assert "nextstep-embeddings.timer" in installed
    assert "nextstep-job-alerts.timer" in installed
    assert "nextstep-analytics.timer" in installed
    assert "nextstep-drift.timer" in installed
    assert "nextstep-ranking-train.timer" in installed


def test_scheduled_wrapper_skips_when_shared_lock_held(tmp_path):
    lock_path = tmp_path / "pipeline.lock"
    wrapper = REPO_ROOT / "scripts" / "run_scheduled_job.sh"
    env = os.environ.copy()
    env["NEXTSTEP_WRITE_LOCK_PATH"] = str(lock_path)
    # The wrapper should pass through a command when the lock is free.
    ok = subprocess.run(
        ["bash", str(wrapper), "true"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0, ok.stderr

    with file_lock(lock_path) as acquired:
        assert acquired
        skipped = subprocess.run(
            ["bash", str(wrapper), "true"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    assert skipped.returncode == 0
    assert "skipped_lock_held" in skipped.stdout


def test_scheduled_embedding_refuses_hash_fallback(db_session_factory, monkeypatch):
    with db_session_factory() as db:
        _add_job(db, 1)
        db.commit()
    monkeypatch.setattr(cli, "SessionLocal", db_session_factory)
    monkeypatch.setattr(embeddings_module, "_get_model", lambda: (None, None))
    result = CliRunner().invoke(cli.app, ["embed", "--require-semantic"])
    assert result.exit_code != 0
    assert "Semantic embedding" in str(result.exception)
    with db_session_factory() as db:
        assert db.query(JobEmbedding).count() == 0


def test_strict_rebuild_validates_before_replacing(db_session_factory, monkeypatch):
    import pytest

    with db_session_factory() as db:
        job = _add_job(db, 1)
        db.commit()
        vector = [1.0] + [0.0] * 383
        monkeypatch.setattr(
            embeddings_module, "embed_passages", lambda texts, **kwargs: [vector]
        )
        run_incremental_embeddings(db, require_semantic=True)
        for bad in ([], [[1.0]], [[0.0] * 384], [[float("nan")] * 384]):
            monkeypatch.setattr(
                embeddings_module,
                "embed_passages",
                lambda texts, bad=bad, **kwargs: bad,
            )
            with pytest.raises(ValueError, match="Invalid semantic"):
                run_incremental_embeddings(db, force=True, require_semantic=True)
            assert (
                db.query(JobEmbedding).filter_by(job_id=job.id).one().vector_json
                == vector
            )
