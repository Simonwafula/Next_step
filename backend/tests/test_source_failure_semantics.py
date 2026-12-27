from __future__ import annotations

from datetime import datetime

import pytest
import yaml

from app.db.models import IngestionState, JobPost, ProcessingLog
from app.ingestion import runner
from app.ingestion.connectors import rss as rss_connector
from app.scrapers import main as scraper_main
from app.scrapers.scraper import SiteSpider
from app.services import pipeline_service
from app.services.pipeline_service import PipelineOptions, run_incremental_pipeline


def _write_sources_config(tmp_path, sources: list[dict]) -> str:
    path = tmp_path / "sources.yaml"
    path.write_text(yaml.safe_dump({"sources": sources}), encoding="utf-8")
    return str(path)


class _FakeResponse:
    def __init__(self, status_code: int, text: str = ""):
        self.status_code = status_code
        self.text = text

    def json(self):
        return {}


def test_run_incremental_sources_reports_partial_and_all_failures(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    config_path = _write_sources_config(
        tmp_path,
        [
            {"name": "Good Feed", "type": "rss", "url": "https://good.example/feed"},
            {"name": "Bad Feed", "type": "rss", "url": "https://bad.example/feed"},
        ],
    )

    def fake_ingest_rss(db, **src):
        if "bad" in src.get("url", ""):
            raise RuntimeError("connector exploded")
        return 3

    monkeypatch.setattr(runner, "ingest_rss", fake_ingest_rss)
    report = runner.run_incremental_sources(db, config_paths=[config_path])

    assert report["status"] == "degraded"
    assert report["ingested"] == 3
    assert report["successful_sources"] == ["Good Feed"]
    assert report["failed_sources"] == ["Bad Feed"]
    assert report["duration_seconds"] >= 0
    good = report["results"]["Good Feed"]
    bad = report["results"]["Bad Feed"]
    assert good["status"] == "success"
    assert good["inserted"] == 3
    assert good["duration_seconds"] >= 0
    assert good["pages"] == 0
    assert good["http_status"] is None
    assert bad["status"] == "error"
    assert bad["inserted"] == 0
    assert "connector exploded" in bad["error"]
    assert bad["duration_seconds"] >= 0

    states = {state.source_key: state for state in db.query(IngestionState).all()}
    assert states["Good Feed"].status == "success"
    assert states["Good Feed"].last_count == 3
    assert states["Bad Feed"].status == "error"
    assert states["Bad Feed"].last_count == 0
    assert states["Bad Feed"].meta_json["last_run"]["error"]

    # When every source fails the aggregate status is error.
    monkeypatch.setattr(
        runner,
        "ingest_rss",
        lambda db, **src: (_ for _ in ()).throw(RuntimeError("still down")),
    )
    failed_report = runner.run_incremental_sources(db, config_paths=[config_path])
    assert failed_report["status"] == "error"
    assert failed_report["ingested"] == 0
    assert len(failed_report["failed_sources"]) == 2
    db.close()


def test_connector_http_429_is_recorded_with_status(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    config_path = _write_sources_config(
        tmp_path,
        [
            {
                "name": "Rate Limited",
                "type": "rss",
                "url": "https://limited.example/feed",
            }
        ],
    )
    monkeypatch.setattr(
        rss_connector.httpx,
        "get",
        lambda *a, **k: _FakeResponse(429),
    )
    report = runner.run_incremental_sources(db, config_paths=[config_path])
    assert report["status"] == "error"
    entry = report["results"]["Rate Limited"]
    assert entry["status"] == "error"
    assert entry["http_status"] == 429
    assert entry["pages"] == 1
    assert "429" in entry["error"]
    assert any(err["status"] == 429 for err in entry["http_errors"])
    db.close()


class _FakeSpiderDB:
    def connect(self):
        return None

    def close(self):
        return None

    def batch_insert(self, rows):
        return len(rows)


def _listing_html(title: str = "Data Analyst", href: str = "/listings/1") -> str:
    return f"<html><body><a href='{href}' title='{title}'>{title}</a></body></html>"


def test_scraper_partial_detail_429_is_degraded_and_visible(monkeypatch):
    spider = SiteSpider("brighter_monday", use_postgres=False, max_pages=1)
    spider.db = _FakeSpiderDB()

    def fake_fetch(url: str):
        if "/listings/" in url:
            return _FakeResponse(429, "")
        return _FakeResponse(200, _listing_html())

    spider.fetch = fake_fetch  # type: ignore[method-assign]
    monkeypatch.setattr(scraper_main, "SiteSpider", lambda *a, **k: spider)

    result = scraper_main.scrape_site("brighter_monday")
    assert result["status"] == "degraded"
    assert result["inserted"] == 1
    assert result["pages"] == 1
    assert result["http_status"] == 429
    assert result["duration_seconds"] >= 0
    assert "detail" in (result["error"] or "").lower()
    assert result["stats"]["detail_failures"] == 1


def test_scraper_listing_429_is_site_error_and_aggregate_degraded(monkeypatch):
    spider = SiteSpider("brighter_monday", use_postgres=False)
    spider.db = _FakeSpiderDB()
    spider.fetch = lambda url: _FakeResponse(429, "")  # type: ignore[method-assign]
    monkeypatch.setattr(scraper_main, "SiteSpider", lambda *a, **k: spider)
    failed = scraper_main.scrape_site("brighter_monday")
    assert failed["status"] == "error"
    assert failed["http_status"] == 429
    assert failed["pages"] == 0
    assert "429" in (failed["error"] or "")

    monkeypatch.setattr(scraper_main, "SITES", {"good": {}, "bad": {}})

    def fake_scrape_site(site_name, **kwargs):
        if site_name == "bad":
            return {
                "site": "bad",
                "status": "degraded",
                "inserted": 0,
                "pages": 0,
                "duration_seconds": 0.1,
                "http_status": 429,
                "error": "HTTP 429",
                "stats": {},
            }
        return {
            "site": "good",
            "status": "success",
            "inserted": 2,
            "pages": 1,
            "duration_seconds": 0.2,
            "http_status": 200,
            "error": None,
            "stats": {},
        }

    monkeypatch.setattr(scraper_main, "scrape_site", fake_scrape_site)
    summary = scraper_main.scrape_all_sites()
    assert summary["status"] == "degraded"
    assert summary["successful_sites"] == ["good"]
    assert summary["degraded_sites"] == ["bad"]
    assert summary["failed_sites"] == []
    assert summary["results"]["bad"]["http_status"] == 429
    assert summary["inserted_total"] == 2
    assert summary["duration_seconds"] >= 0


def test_pipeline_source_failure_is_logged_and_fails_strict(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    report = {
        "status": "error",
        "ingested": 0,
        "total_sources": 1,
        "successful_sources": [],
        "degraded_sources": [],
        "failed_sources": ["Bad Feed"],
        "duration_seconds": 0.1,
        "results": {
            "Bad Feed": {
                "source": "Bad Feed",
                "status": "error",
                "inserted": 0,
                "duration_seconds": 0.1,
                "pages": 1,
                "http_status": 429,
                "error": "HTTP 429",
            }
        },
    }
    monkeypatch.setattr(pipeline_service, "run_incremental_sources", lambda db: report)
    opts = PipelineOptions(
        ingest_incremental=True,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        lock_path=str(tmp_path / "pipeline.lock"),
    )
    with pytest.raises(RuntimeError) as excinfo:
        run_incremental_pipeline(db, opts=opts)
    assert "pipeline_incremental failed" in str(excinfo.value)

    log = (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "pipeline_incremental")
        .order_by(ProcessingLog.id.desc())
        .first()
    )
    assert log is not None
    assert log.results["status"] == "error"
    step = log.results["details"]["steps"]["ingest_incremental"]
    assert step["status"] == "error"
    assert "Bad Feed" in step["result"]["failed_sources"]
    assert step["result"]["results"]["Bad Feed"]["http_status"] == 429
    db.close()


def test_pipeline_partial_failure_degrades_and_later_stages_run(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    calls: list[str] = []

    monkeypatch.setattr(
        pipeline_service,
        "run_incremental_sources",
        lambda db: {
            "status": "degraded",
            "ingested": 1,
            "failed_sources": ["Bad Feed"],
            "degraded_sources": [],
            "successful_sources": ["Good Feed"],
            "results": {
                "Bad Feed": {
                    "status": "error",
                    "error": "HTTP 429",
                    "http_status": 429,
                }
            },
        },
    )
    monkeypatch.setattr(
        pipeline_service,
        "scrape_all_sites",
        lambda **kwargs: {
            "status": "degraded",
            "inserted_total": 1,
            "failed_sites": [],
            "degraded_sites": ["jobsite"],
            "results": {
                "jobsite": {
                    "status": "degraded",
                    "error": "1 detail page fetch(es) failed (last HTTP 429)",
                    "http_status": 429,
                }
            },
        },
    )

    def fake_process(db, **kwargs):
        calls.append("post_process")
        return {"status": "success", "processed": 2, "failed": 0}

    monkeypatch.setattr(pipeline_service, "process_job_posts", fake_process)
    opts = PipelineOptions(
        ingest_incremental=True,
        scrape_sites=True,
        post_process=True,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        lock_path=str(tmp_path / "pipeline.lock"),
    )
    result = run_incremental_pipeline(db, opts=opts)
    assert result["status"] == "degraded"
    assert calls == ["post_process"]
    assert result["steps"]["ingest_incremental"]["status"] == "degraded"
    assert result["steps"]["scrape_sites"]["status"] == "degraded"
    assert result["steps"]["post_process"]["status"] == "success"

    log = (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "pipeline_incremental")
        .order_by(ProcessingLog.id.desc())
        .first()
    )
    assert log.results["status"] == "degraded"
    scrape_step = log.results["details"]["steps"]["scrape_sites"]
    assert scrape_step["status"] == "degraded"
    assert scrape_step["result"]["results"]["jobsite"]["http_status"] == 429
    db.close()


def test_pipeline_strict_degraded_policy_can_fail(
    db_session_factory, tmp_path, monkeypatch
):
    db = db_session_factory()
    monkeypatch.setattr(
        pipeline_service,
        "run_incremental_sources",
        lambda db: {
            "status": "degraded",
            "ingested": 0,
            "failed_sources": ["Bad Feed"],
            "results": {"Bad Feed": {"status": "error", "error": "HTTP 429"}},
        },
    )
    opts = PipelineOptions(
        ingest_incremental=True,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        strict_degraded=True,
        lock_path=str(tmp_path / "pipeline.lock"),
    )
    with pytest.raises(RuntimeError):
        run_incremental_pipeline(db, opts=opts)
    db.close()


def test_process_job_posts_isolates_one_malformed_job(db_session_factory, monkeypatch):
    from app.services import post_ingestion_processing_service as service

    db = db_session_factory()

    def flaky_normalize(title):
        if title == "Malformed Job":
            raise RuntimeError("malformed title fixture")
        return ("data_analyst", "Data Analyst")

    # Stub the expensive extraction calls so the 2,000-row savepoint regression
    # stays fast while still exercising the per-job transaction boundaries.
    monkeypatch.setattr(service, "normalize_title", flaky_normalize)
    monkeypatch.setattr(service, "extract_skills_detailed", lambda text: {})
    monkeypatch.setattr(service, "extract_education_detailed", lambda text: {})
    monkeypatch.setattr(service, "extract_experience_years_detailed", lambda text: {})
    monkeypatch.setattr(service, "classify_seniority_detailed", lambda title, years: {})
    monkeypatch.setattr(service, "extract_task_statements", lambda text: [])
    monkeypatch.setattr(
        service,
        "link_org_and_location",
        lambda db, job, oc, lc, **kwargs: (False, False, None, None),
    )
    for i in range(1999):
        db.add(
            JobPost(
                source="rss",
                url=f"https://example.com/jobs/good-{i}",
                url_hash=f"good-{i}",
                title_raw=f"Data Analyst {i}",
                description_raw="SQL and Excel skills required.",
                first_seen=datetime.utcnow(),
                last_seen=datetime.utcnow(),
            )
        )
    bad = JobPost(
        source="rss",
        url="https://example.com/jobs/bad",
        url_hash="bad",
        title_raw="Malformed Job",
        description_raw="SQL and Excel skills required.",
        first_seen=datetime.utcnow(),
        last_seen=datetime.utcnow(),
    )
    db.add(bad)
    db.commit()
    bad_id = bad.id

    result = service.process_job_posts(
        db, source="rss", limit=2500, only_unprocessed=True, dry_run=False
    )
    assert result["status"] == "degraded"
    assert result["processed"] == 1999
    assert result["failed"] == 1
    assert result["failures"][0]["job_id"] == bad_id
    assert "malformed title fixture" in result["failures"][0]["error"]

    db.expire_all()
    assert db.query(JobPost).filter(JobPost.processed_at.is_not(None)).count() == 1999
    assert db.get(JobPost, bad_id).processed_at is None
    db.close()


def test_process_job_posts_all_failed_returns_error(db_session_factory, monkeypatch):
    from app.services import post_ingestion_processing_service as service

    db = db_session_factory()
    monkeypatch.setattr(
        service,
        "normalize_title",
        lambda title: (_ for _ in ()).throw(RuntimeError("all bad")),
    )
    for i in range(2):
        db.add(
            JobPost(
                source="rss",
                url=f"https://example.com/jobs/bad-{i}",
                url_hash=f"bad-{i}",
                title_raw=f"Bad {i}",
                description_raw="SQL and Excel",
            )
        )
    db.commit()
    result = service.process_job_posts(db, limit=10, only_unprocessed=True)
    assert result["status"] == "error"
    assert result["processed"] == 0
    assert result["failed"] == 2
    assert db.query(JobPost).filter(JobPost.processed_at.is_not(None)).count() == 0
    db.close()
