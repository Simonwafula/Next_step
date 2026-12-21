import yaml

from app.db.models import IngestionState
from app.ingestion import runner


def _write_sources(tmp_path, sources):
    path = tmp_path / "sources.yaml"
    path.write_text(yaml.safe_dump({"sources": sources}), encoding="utf-8")
    return str(path)


def test_source_status_filtering():
    assert runner.is_source_enabled({"status": "Active"})
    assert runner.is_source_enabled({"status": "Verified (Active)"})
    assert runner.is_source_enabled({"status": "Verified"})
    assert runner.is_source_enabled({})
    assert not runner.is_source_enabled({"status": "Unverified"})
    assert not runner.is_source_enabled({"status": "Unverified (to crawl)"})
    assert not runner.is_source_enabled({"status": "Disabled"})


def test_runner_skips_unverified_and_records_degraded_status(
    db_session_factory, monkeypatch, tmp_path
):
    config = _write_sources(
        tmp_path,
        [
            {"name": "Active Source", "type": "gov_careers", "status": "Active"},
            {
                "name": "Verified Source",
                "type": "gov_careers",
                "status": "Verified (Active)",
            },
            {
                "name": "Unverified Source",
                "type": "gov_careers",
                "status": "Unverified (to crawl)",
            },
        ],
    )
    calls = []

    def fake_run_source(db, src, stats=None):
        name = src["name"]
        calls.append(name)
        if name == "Active Source":
            stats.update({"attempted": 2, "succeeded": 1, "failed": 1})
            return 1
        stats.update({"attempted": 1, "succeeded": 1, "failed": 0})
        return 2

    monkeypatch.setattr(runner, "_run_source", fake_run_source)
    db = db_session_factory()
    count = runner.run_all_sources(db, config_paths=[config])
    assert count == 3
    assert calls == ["Active Source", "Verified Source"]

    states = {state.source_key: state for state in db.query(IngestionState).all()}
    assert "Unverified Source" not in states
    assert states["Active Source"].status == "degraded"
    assert states["Active Source"].last_count == 1
    assert states["Active Source"].meta_json["last_run"]["failed"] == 1
    assert states["Verified Source"].status == "success"


def test_runner_records_error_when_all_fetches_fail_or_exception(
    db_session_factory, monkeypatch, tmp_path
):
    config = _write_sources(
        tmp_path,
        [
            {"name": "Broken Source", "type": "gov_careers", "status": "Active"},
            {"name": "Exception Source", "type": "gov_careers", "status": "Active"},
        ],
    )

    def fake_run_source(db, src, stats=None):
        name = src["name"]
        if name == "Broken Source":
            stats.update({"attempted": 1, "succeeded": 0, "failed": 1})
            return 0
        raise RuntimeError("boom")

    monkeypatch.setattr(runner, "_run_source", fake_run_source)
    db = db_session_factory()
    report = runner.run_incremental_sources(db, config_paths=[config])
    assert report["ingested"] == 0
    assert report["status"] == "error"

    states = {state.source_key: state for state in db.query(IngestionState).all()}
    assert states["Broken Source"].status == "error"
    assert states["Exception Source"].status == "error"
    assert states["Exception Source"].meta_json["last_run"]["exception"] == "boom"
