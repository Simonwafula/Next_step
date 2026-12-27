"""PIPE-06: pipeline audit fields and admin observability status."""

from datetime import datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.admin_routes import router as admin_router
from app.db.database import get_db
from app.db.models import (
    JobDedupeMap,
    JobEmbedding,
    JobPost,
    JobSkill,
    ProcessingLog,
    Skill,
    User,
)
from app.services.auth_service import get_current_user
from app.services.pipeline_observability import (
    collect_embedding_coverage,
    get_pipeline_status,
)
from app.services.pipeline_service import PipelineOptions, run_incremental_pipeline


def _job(suffix: str, *, active: bool = True, quality: float | None = 0.8):
    return JobPost(
        source="rss",
        url=f"https://example.com/jobs/observability-{suffix}",
        url_hash=f"hash-observability-{suffix}",
        title_raw="Junior Data Analyst",
        description_raw="We need SQL and Excel skills with 2 years experience.",
        quality_score=quality,
        is_active=active,
        first_seen=datetime.utcnow(),
        last_seen=datetime.utcnow(),
    )


def _pipeline_options(tmp_path, **overrides):
    defaults = dict(
        ingest_incremental=False,
        scrape_sites=False,
        post_process=False,
        dedupe=False,
        embed=False,
        analytics=False,
        strict=True,
        lock_path=str(tmp_path / "pipeline.lock"),
    )
    defaults.update(overrides)
    return PipelineOptions(**defaults)


def test_pipeline_processing_log_includes_audit_fields(db_session_factory, tmp_path):
    db = db_session_factory()
    db.add(_job("one"))
    db.commit()

    opts = _pipeline_options(
        tmp_path,
        post_process=True,
        post_process_limit=25,
        dedupe=True,
    )
    result = run_incremental_pipeline(db, opts=opts)
    assert result["status"] == "success"

    log = (
        db.query(ProcessingLog)
        .filter(ProcessingLog.process_type == "pipeline_incremental")
        .order_by(ProcessingLog.id.desc())
        .first()
    )
    assert log is not None
    details = log.results["details"]
    audit = details["audit"]
    assert audit == result["audit"]
    assert audit["run_id"] == result["run_id"]
    assert audit["status"] == "success"
    assert set(audit["stages"]) == {
        "ingest_incremental",
        "scrape_sites",
        "post_process",
        "dedupe",
        "embed",
        "analytics",
    }

    post = audit["stages"]["post_process"]
    assert post["status"] == "success"
    assert post["counts_in"] == 1
    assert post["counts_out"] == 1
    assert post["failures"] == 0
    assert post["duration_seconds"] >= 0

    dedupe = audit["stages"]["dedupe"]
    assert dedupe["status"] == "success"
    assert dedupe["counts_in"] == 1
    assert dedupe["details"]["duplicates_found"] == 0

    skipped = audit["stages"]["embed"]
    assert skipped["status"] == "skipped"
    assert skipped["counts_in"] is None
    assert skipped["counts_out"] is None
    assert skipped["duration_seconds"] == 0.0

    assert audit["failures"] == 0
    assert audit["duplicates"]["found_this_run"] == 0
    assert audit["duplicates"]["merged_this_run"] == 0
    assert "by_status" in audit["duplicates"]
    job = (
        db.query(JobPost)
        .filter(JobPost.url == "https://example.com/jobs/observability-one")
        .one()
    )
    assert audit["confidence"]["quality_score"]["count"] == 1
    assert audit["confidence"]["quality_score"]["avg"] == round(job.quality_score, 4)
    assert audit["confidence"]["skills"]["count"] >= 1

    embeddings = audit["embeddings"]
    assert embeddings["model"] == "e5-small-v2"
    assert embeddings["hf_model_id"] == "intfloat/e5-small-v2"
    assert embeddings["dimension"] == 384
    assert embeddings["mode"] in {"semantic", "hash_fallback"}
    assert isinstance(embeddings["degraded"], bool)
    assert embeddings["total_active_jobs"] == 1
    assert embeddings["embedded_active_jobs"] == 0
    assert embeddings["coverage_pct"] == 0.0

    models = audit["models"]
    assert models["ranking"]["version"]
    assert models["ranking"]["feature_contract_version"] == "v1"
    assert models["embeddings"]["dimension"] == 384
    assert models["feature_contract"]["version"] == "v1"
    db.close()


def test_pipeline_audit_records_stage_failures(
    db_session_factory, tmp_path, monkeypatch
):
    import app.services.pipeline_service as pipeline_service

    report = {
        "status": "degraded",
        "ingested": 3,
        "total_sources": 2,
        "successful_sources": ["good"],
        "degraded_sources": [],
        "failed_sources": ["bad"],
        "duration_seconds": 0.1,
        "results": {
            "good": {"status": "success", "inserted": 3},
            "bad": {"status": "error", "inserted": 0, "error": "HTTP 429"},
        },
    }
    monkeypatch.setattr(
        pipeline_service,
        "run_incremental_sources",
        lambda db: report,
    )

    db = db_session_factory()
    opts = _pipeline_options(
        tmp_path,
        ingest_incremental=True,
        strict=False,
    )
    result = run_incremental_pipeline(db, opts=opts)
    assert result["status"] == "degraded"

    audit = result["audit"]
    assert audit["failures"] == 1
    ingest = audit["stages"]["ingest_incremental"]
    assert ingest["status"] == "degraded"
    assert ingest["counts_in"] == 2
    assert ingest["counts_out"] == 3
    assert ingest["failures"] == 1
    assert ingest["degraded"] == 0
    assert ingest["details"]["successful_sources"] == 1
    db.close()


def _status_fixture(db_session_factory):
    db = db_session_factory()
    embedded = _job("embedded", quality=0.8)
    missing = _job("missing", quality=0.4)
    archived = _job("archived", active=False, quality=0.1)
    db.add_all([embedded, missing, archived])
    db.commit()

    db.add_all(
        [
            JobEmbedding(
                job_id=embedded.id,
                model_name="e5-small-v2",
                vector_json=[0.1, 0.2],
            ),
            JobEmbedding(
                job_id=missing.id,
                model_name="intfloat/e5-small-v2",
                vector_json=[0.1, 0.2],
            ),
            JobDedupeMap(
                job_id=missing.id,
                canonical_job_id=embedded.id,
                similarity_score=0.99,
                status="pending",
            ),
        ]
    )
    skill = Skill(name="SQL")
    db.add(skill)
    db.commit()
    db.add(JobSkill(job_post_id=embedded.id, skill_id=skill.id, confidence=0.9))
    db.commit()

    now = datetime.utcnow()
    ok_audit = {
        "run_id": "run-ok",
        "status": "success",
        "stages": {},
        "embeddings": {"model": "e5-small-v2", "run_processed": 1},
    }
    db.add_all(
        [
            ProcessingLog(
                process_type="pipeline_incremental",
                results={
                    "status": "success",
                    "run_id": "run-ok",
                    "details": {
                        "run_id": "run-ok",
                        "steps": {},
                        "audit": ok_audit,
                    },
                },
                processed_at=now - timedelta(hours=2),
            ),
            ProcessingLog(
                process_type="pipeline_incremental",
                results={
                    "status": "error",
                    "run_id": "run-bad",
                    "message": "postgresql://user:topsecret@host/db password=hunter2",
                    "details": {
                        "run_id": "run-bad",
                        "steps": {
                            "post_process": {
                                "status": "error",
                                "error": "could not connect password=hunter2",
                            }
                        },
                    },
                },
                processed_at=now - timedelta(hours=1),
            ),
            ProcessingLog(
                process_type="monitoring",
                results={"status": "success", "message": "ok"},
                processed_at=now - timedelta(hours=3),
            ),
        ]
    )
    db.commit()
    return db, embedded, missing, skill


def test_pipeline_status_reports_coverage_and_last_success(
    db_session_factory, monkeypatch
):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-super-secret")
    db, _, _, _ = _status_fixture(db_session_factory)

    status = get_pipeline_status(db)
    assert status["status"] == "degraded"  # latest pipeline run errored
    assert status["pipeline"]["latest"]["run_id"] == "run-bad"
    assert status["pipeline"]["latest"]["status"] == "error"
    assert status["pipeline"]["last_success"]["run_id"] == "run-ok"
    assert status["pipeline"]["last_audit"]["run_id"] == "run-ok"
    assert status["last_successful_runs"]["pipeline_incremental"]["run_id"] == "run-ok"
    assert status["last_successful_runs"]["monitoring"]["status"] == "success"

    embeddings = status["embeddings"]
    assert embeddings["model"] == "e5-small-v2"
    assert embeddings["dimension"] == 384
    assert embeddings["total_active_jobs"] == 2
    assert embeddings["jobs_with_text"] == 2
    assert embeddings["embedded_active_jobs"] == 1
    assert embeddings["missing_embedded_jobs"] == 1
    assert embeddings["incompatible_rows"] == 1
    assert embeddings["rows_by_model"] == {
        "e5-small-v2": 1,
        "intfloat/e5-small-v2": 1,
    }
    assert embeddings["coverage_pct"] == 50.0
    assert embeddings["mode"] in {"semantic", "hash_fallback"}
    assert isinstance(embeddings["degraded"], bool)

    assert status["models"]["ranking"]["version"]
    assert status["models"]["embeddings"]["dimension"] == 384
    assert status["models"]["feature_contract"]["version"] == "v1"

    dedupe = status["dedupe"]
    assert dedupe["pending"] == 1
    assert dedupe["duplicate_links"] == 1

    confidence = status["confidence"]
    assert confidence["quality_score"]["count"] == 2
    assert confidence["quality_score"]["avg"] == 0.6
    assert confidence["skills"]["count"] == 1
    assert confidence["skills"]["avg"] == 0.9
    db.close()


def test_embedding_coverage_marks_hash_fallback_degraded(
    db_session_factory, monkeypatch
):
    monkeypatch.setenv("NEXTSTEP_DISABLE_TRANSFORMERS", "1")
    db = db_session_factory()
    db.add(_job("degraded"))
    db.commit()
    coverage = collect_embedding_coverage(db)
    assert coverage["degraded"] is True
    assert coverage["mode"] == "hash_fallback"
    assert coverage["coverage_pct"] == 0.0
    db.close()


@pytest.fixture()
def admin_client(db_session_factory, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ADMIN_EMAILS", "admin@test.local")
    db = db_session_factory()
    admin = User(
        uuid="pipe06-admin",
        email="admin@test.local",
        hashed_password="not-used",
        full_name="Pipe06 Admin",
        is_active=True,
        is_verified=True,
        subscription_tier="enterprise",
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    db.close()

    application = FastAPI()
    application.include_router(admin_router)

    def override_get_db():
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    async def override_get_current_user():
        return admin

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_current_user] = override_get_current_user
    with TestClient(application) as client:
        yield client, db_session_factory


def test_admin_pipeline_status_endpoint_hides_secrets(admin_client, monkeypatch):
    client, factory = admin_client
    monkeypatch.setenv("GEMINI_API_KEY", "sk-super-secret")
    db, _, _, _ = _status_fixture(factory)
    db.close()

    resp = client.get("/api/admin/pipeline/status")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["pipeline"]["latest"]["run_id"] == "run-bad"
    assert body["pipeline"]["last_success"]["run_id"] == "run-ok"
    assert body["last_successful_runs"]["pipeline_incremental"]["run_id"] == "run-ok"
    assert body["embeddings"]["dimension"] == 384
    assert body["models"]["feature_contract"]["version"] == "v1"
    for fragment in (
        "hunter2",
        "topsecret",
        "postgresql://",
        "sk-super-secret",
        "model_path",
        "GEMINI_API_KEY",
    ):
        assert fragment not in resp.text


def test_admin_pipeline_status_requires_authentication(db_session_factory):
    application = FastAPI()
    application.include_router(admin_router)

    def override_get_db():
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_db] = override_get_db
    with TestClient(application) as client:
        assert client.get("/api/admin/pipeline/status").status_code == 401
