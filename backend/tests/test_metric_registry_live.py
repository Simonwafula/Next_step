"""DS-15: metric registry reports live database and model values."""

from datetime import datetime

from app.db.models import JobPost, RoleSkillBaseline
from app.ml.model_registry import get_metric_registry


def test_metric_registry_reports_live_db_values(db_session_factory):
    db = db_session_factory()
    now = datetime.utcnow()
    for idx in range(4):
        db.add(
            JobPost(
                source="test",
                url=f"https://example.test/jobs/metric-{idx}",
                url_hash=f"hash-metric-{idx}",
                title_raw=f"Role {idx}",
                first_seen=now,
                salary_min=50000.0 if idx < 2 else None,
                salary_max=90000.0 if idx < 2 else None,
            )
        )
    db.add_all(
        [
            RoleSkillBaseline(
                role_family="data_analytics",
                skill_name="SQL",
                skill_share=0.5,
                low_confidence=False,
                count_total_jobs_used=20,
                updated_at=now,
            ),
            RoleSkillBaseline(
                role_family="finance",
                skill_name="Excel",
                skill_share=0.4,
                low_confidence=False,
                count_total_jobs_used=20,
                updated_at=now,
            ),
        ]
    )
    db.commit()

    result = get_metric_registry(db=db)
    db.close()

    assert result["salary_coverage_pct"] == 50.0
    assert result["role_families_with_baseline"] == 2
    assert isinstance(result["ranking_model_loaded"], bool)


def test_metric_registry_reports_ranking_model_state(tmp_path, monkeypatch):
    from app.services import ranking

    model_path = tmp_path / "ranking_model.pkl"
    monkeypatch.setattr(ranking, "MODEL_PATH", model_path)

    assert get_metric_registry(db=None)["ranking_model_loaded"] is False
    model_path.write_bytes(b"model")
    assert get_metric_registry(db=None)["ranking_model_loaded"] is True
