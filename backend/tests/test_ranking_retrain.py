"""DS-04 tests: retraining window, drift bounds, backup, and rollback."""

import os
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from app.db.models import JobPost, SearchServingLog, User, UserAnalytics
from app.ml.model_registry import load_algorithm_registry, update_algorithm_registry
from app.services.ranking import RankingModel
from app.services.ranking_trainer import (
    evaluate_ranking_drift,
    format_retrain_report,
    retrain_ranking_model,
    rollback_ranking_model,
    train_ranking_model,
)


def _patch_paths(monkeypatch, tmp_path):
    model_path = tmp_path / "ranking_model.pkl"
    registry_path = tmp_path / "algorithm_registry.json"
    monkeypatch.setattr("app.services.ranking.MODEL_PATH", model_path)
    monkeypatch.setattr("app.services.ranking_trainer.MODEL_PATH", model_path)
    monkeypatch.setattr("app.ml.model_registry._REGISTRY_PATH", registry_path)
    return model_path, registry_path


def _create_jobs(db, prefix):
    jobs = []
    for index, title in enumerate(["Data Analyst", "Truck Driver", "Accountant"]):
        job = JobPost(
            source="test",
            url=f"https://test.com/{prefix}/{index}",
            url_hash=f"{prefix}-{index}",
            title_raw=title,
            description_clean=f"{title} role",
            first_seen=datetime.utcnow() - timedelta(days=5 + index),
            seniority="mid-level",
            salary_min=120000.0 if index == 0 else None,
        )
        db.add(job)
        db.flush()
        jobs.append(job)
    return jobs


def _seed_serving_sessions(db, prefix, anchor, count=12):
    user = User(
        uuid=f"{prefix}-user",
        email=f"{prefix}@test.local",
        hashed_password="hash",
        full_name="DS04 User",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    jobs = _create_jobs(db, prefix)
    for index in range(count):
        session_id = f"{prefix}-session-{index}"
        db.add(
            SearchServingLog(
                user_id=user.id,
                session_id=session_id,
                query="analyst",
                filters={},
                result_job_ids=[job.id for job in jobs],
                result_scores=[0.95, 0.10, 0.20],
                result_features={
                    str(jobs[0].id): [0.95, 1.0, 0.5, 0.8, 0.0, 0.0, 1.0, 0.0],
                    str(jobs[1].id): [0.10, 0.0, 0.0, 0.2, 0.0, 0.0, 0.0, 0.0],
                    str(jobs[2].id): [0.20, 0.0, 0.0, 0.4, 0.0, 0.0, 0.0, 0.0],
                },
                mode="standard",
                served_at=anchor + timedelta(hours=index),
            )
        )
        db.add(
            UserAnalytics(
                user_id=user.id,
                session_id=session_id,
                event_type="apply",
                event_data={"job_id": jobs[0].id},
                timestamp=anchor + timedelta(hours=index, minutes=1),
            )
        )
    db.commit()
    return jobs


def test_dry_run_prints_report_and_changes_nothing(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, registry_path = _patch_paths(monkeypatch, tmp_path)
    db = db_session_factory()
    _seed_serving_sessions(db, "ds04-dry", datetime.utcnow() - timedelta(hours=12))

    result = retrain_ranking_model(db, days_back=30, dry_run=True)

    assert result["dry_run"] is True
    assert result["promoted"] is False
    assert result["status"] == "dry_run"
    assert result["success"] is True
    assert result["data_window"]["source"] == "last_days"
    assert result["data_window"]["since"]
    counts = result["sample_counts"]
    assert counts["examples_total"] == 36
    assert counts["examples_positive"] == 12
    assert counts["examples_negative"] == 24
    assert counts["label_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert counts["sessions"] == 12
    assert result["gate"]["passed"] is True
    assert result["metrics"]["ndcg_at_10"] == pytest.approx(1.0)
    assert result["drift"]["passed"] is True
    assert result["drift"]["checks"]["label_rate"]["status"] == "pass"
    assert result["drift"]["checks"]["feature_distribution"]["status"] == "pass"
    assert result["drift"]["metrics"]["top_queries"]

    assert model_path.exists() is False
    assert registry_path.exists() is False
    assert (tmp_path / "ranking_model.prev.pkl").exists() is False
    assert (tmp_path / "ranking_model.prev.json").exists() is False

    report = "\n".join(format_retrain_report(result))
    assert "Data window:" in report
    assert "Sample counts:" in report
    assert "Gate result:" in report
    assert "Drift result:" in report
    assert "ndcg_at_10" in report
    db.close()


def test_retrain_promotes_and_rollback_restores_previous_model(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, _registry_path = _patch_paths(monkeypatch, tmp_path)
    db = db_session_factory()
    _seed_serving_sessions(db, "ds04-rollback", datetime.utcnow() - timedelta(hours=12))

    first = retrain_ranking_model(db, days_back=30, dry_run=False)
    assert first["success"] is True
    assert first["promoted"] is True
    assert first["status"] == "promoted"
    assert model_path.exists() is True
    first_bytes = model_path.read_bytes()
    first_entry = load_algorithm_registry()["algorithms"]["ranking"]
    backup_model = tmp_path / "ranking_model.prev.pkl"
    assert backup_model.exists() is False

    second = train_ranking_model(db, days_back=30)
    assert second["success"] is True
    assert second["promoted"] is True
    assert backup_model.exists() is True
    assert backup_model.read_bytes() == first_bytes
    assert (tmp_path / "ranking_model.prev.json").exists() is True

    rollback = rollback_ranking_model()
    assert rollback["success"] is True
    assert rollback["registry_restored"] is True
    assert model_path.read_bytes() == first_bytes
    restored = load_algorithm_registry()["algorithms"]["ranking"]
    assert restored["trained_at"] == first_entry["trained_at"]
    assert restored["eval_metrics"] == first_entry["eval_metrics"]
    db.close()


def test_failed_gate_leaves_production_unchanged(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, registry_path = _patch_paths(monkeypatch, tmp_path)
    model_path.write_bytes(b"old-production-model")
    db = db_session_factory()
    _seed_serving_sessions(db, "ds04-gate", datetime.utcnow() - timedelta(hours=12))

    monkeypatch.setattr(
        RankingModel,
        "score",
        lambda self, features: -np.asarray(features)[:, 0],
    )
    result = retrain_ranking_model(db, days_back=30, dry_run=False)

    assert result["success"] is False
    assert result["promoted"] is False
    assert result["status"] == "rejected_by_gate"
    assert result["drift"]["passed"] is True
    assert result["gate"]["passed"] is False
    assert model_path.read_bytes() == b"old-production-model"
    assert (tmp_path / "ranking_model.prev.pkl").exists() is False
    assert registry_path.exists() is False
    db.close()


def test_failed_drift_blocks_promotion_but_reports_gate(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, registry_path = _patch_paths(monkeypatch, tmp_path)
    model_path.write_bytes(b"old-production-model")
    monkeypatch.setenv("RANKING_LABEL_RATE_MAX", "0.10")
    db = db_session_factory()
    _seed_serving_sessions(db, "ds04-drift", datetime.utcnow() - timedelta(hours=12))

    result = retrain_ranking_model(db, days_back=30, dry_run=False)

    assert result["success"] is True
    assert result["promoted"] is False
    assert result["status"] == "blocked_by_drift"
    assert result["drift"]["passed"] is False
    assert result["drift"]["checks"]["label_rate"]["status"] == "fail"
    assert result["gate"]["passed"] is True
    assert result["metrics"]["ndcg_at_10"] == pytest.approx(1.0)
    assert model_path.read_bytes() == b"old-production-model"
    assert (tmp_path / "ranking_model.prev.pkl").exists() is False
    assert registry_path.exists() is False
    assert os.environ["RANKING_LABEL_RATE_MAX"] == "0.10"
    db.close()


def test_retrain_uses_only_data_after_last_training_date(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    _patch_paths(monkeypatch, tmp_path)
    db = db_session_factory()
    now = datetime.utcnow()
    _seed_serving_sessions(db, "ds04-old", now - timedelta(days=10))
    _seed_serving_sessions(db, "ds04-new", now - timedelta(days=2))
    last_trained_at = now - timedelta(days=5)
    update_algorithm_registry("ranking", {"trained_at": last_trained_at.isoformat()})

    result = retrain_ranking_model(db, days_back=30, dry_run=True, now=now)

    assert result["data_window"]["source"] == "after_last_training"
    assert result["data_window"]["since"] == last_trained_at.isoformat()
    assert result["data_window"]["last_trained_at"] == last_trained_at.isoformat()
    counts = result["sample_counts"]
    assert counts["sessions"] == 12
    assert counts["examples_total"] == 36
    assert counts["examples_positive"] == 12
    db.close()


def test_drift_check_flags_feature_shift():
    stats = {
        "label_rate": 0.2,
        "feature_means": {"semantic_similarity": 0.9, "has_salary": 0.1},
        "mean_result_count": 20,
        "top_queries": [{"query": "analyst", "count": 2}],
    }
    reference = {
        "label_rate": 0.2,
        "feature_means": {"semantic_similarity": 0.1, "has_salary": 0.1},
    }
    result = evaluate_ranking_drift(
        stats,
        reference,
        thresholds={
            "label_rate_min": 0.01,
            "label_rate_max": 0.9,
            "feature_mean_shift_max": 0.35,
        },
    )
    assert result["passed"] is False
    assert result["checks"]["label_rate"]["status"] == "pass"
    check = result["checks"]["feature_distribution"]
    assert check["status"] == "fail"
    assert check["offenders"] == ["semantic_similarity"]
    assert check["worst_feature"] == "semantic_similarity"


def test_rollback_without_backup_fails(tmp_path, monkeypatch):
    _patch_paths(monkeypatch, tmp_path)
    result = rollback_ranking_model()
    assert result["success"] is False
    assert "No previous" in result["error"]


def test_cli_train_ranking_dry_run_prints_report(monkeypatch):
    import cli as cli_module

    sample = {
        "success": True,
        "dry_run": True,
        "promoted": False,
        "status": "dry_run",
        "data_window": {
            "source": "last_days",
            "since": "2026-12-01T00:00:00",
            "until": "2026-12-22T00:00:00",
            "days_back": 30,
        },
        "sample_counts": {
            "examples_total": 10,
            "examples_positive": 2,
            "examples_negative": 8,
            "label_rate": 0.2,
            "sessions": 3,
        },
        "gate": {"passed": True, "reasons": []},
        "drift": {"passed": True, "checks": {}},
        "metrics": {"precision_at_10": 0.1, "ndcg_at_10": 1.0, "auc": 1.0},
        "model_path": "/tmp/model.pkl",
        "trained_at": None,
    }

    class FakeDb:
        def close(self):
            return None

    monkeypatch.setattr(cli_module, "SessionLocal", lambda: FakeDb())
    monkeypatch.setattr(
        cli_module,
        "retrain_ranking_model",
        lambda db, days_back=30, dry_run=False: sample,
    )
    runner = CliRunner()
    result = runner.invoke(cli_module.app, ["train-ranking", "--dry-run"])
    assert result.exit_code == 0
    assert "Data window:" in result.output
    assert "Sample counts:" in result.output
    assert "Gate result:" in result.output
    assert "Drift result:" in result.output


def test_systemd_templates_use_weekly_timer_and_live_user():
    root = Path(__file__).resolve().parents[2]
    service = (root / "deploy/systemd/nextstep-ranking-train.service").read_text()
    timer = (root / "deploy/systemd/nextstep-ranking-train.timer").read_text()
    drift = (root / "deploy/systemd/nextstep-drift.service").read_text()
    assert "User=nexts6451" in service
    assert "User=nexts6451" in drift
    assert "OnCalendar=Mon " in timer
    assert "weekly" in timer.lower()
