"""DS-03 tests: ranker serve-time features, time holdout, metrics, and gate."""

import logging
import pickle
from datetime import datetime, timedelta

import numpy as np
import pytest

from app.db.models import JobPost, SearchServingLog, User, UserAnalytics
from app.ml.model_registry import load_algorithm_registry
from app.services.ranking import RankingModel
from app.services.ranking_trainer import train_ranking_model
from app.services.search import log_search_serving


def _patch_paths(monkeypatch, tmp_path):
    model_path = tmp_path / "ranking_model.pkl"
    registry_path = tmp_path / "algorithm_registry.json"
    monkeypatch.setattr("app.services.ranking.MODEL_PATH", model_path)
    monkeypatch.setattr("app.services.ranking_trainer.MODEL_PATH", model_path)
    monkeypatch.setattr("app.ml.model_registry._REGISTRY_PATH", registry_path)
    return model_path, registry_path


def _create_jobs(db, prefix):
    jobs = []
    for index, (title, description, salary) in enumerate(
        [
            ("Data Analyst", "data analyst role", 120000.0),
            ("Truck Driver", "driver role", None),
            ("Accountant", "accounts role", None),
        ]
    ):
        job = JobPost(
            source="test",
            url=f"https://test.com/{prefix}/{index}",
            url_hash=f"{prefix}-{index}",
            title_raw=title,
            description_clean=description,
            first_seen=datetime.utcnow() - timedelta(days=5 + index),
            seniority="mid-level",
            salary_min=salary,
        )
        db.add(job)
        db.flush()
        jobs.append(job)
    return jobs


def _seed_serving_sessions(
    db,
    jobs,
    *,
    logged_features=True,
    scores=None,
):
    user = User(
        uuid="ds03-user",
        email="ds03@test.local",
        hashed_password="hash",
        full_name="DS03 User",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    now = datetime.utcnow()
    for index in range(12):
        session_id = f"ds03-session-{index}"
        if logged_features:
            result_features = {
                str(jobs[0].id): [0.95, 1.0, 0.5, 0.8, 0.0, 0.0, 1.0, 0.0],
                str(jobs[1].id): [0.10, 0.0, 0.0, 0.2, 0.0, 0.0, 0.0, 0.0],
                str(jobs[2].id): [0.20, 0.0, 0.0, 0.4, 0.0, 0.0, 0.0, 0.0],
            }
        else:
            result_features = {}
        row_scores = scores if scores is not None else [0.95, 0.10, 0.20]
        db.add(
            SearchServingLog(
                user_id=user.id,
                session_id=session_id,
                query="analyst",
                filters={},
                result_job_ids=[job.id for job in jobs],
                result_scores=row_scores,
                result_features=result_features,
                mode="standard",
                served_at=now - timedelta(hours=12 - index),
            )
        )
        db.add(
            UserAnalytics(
                user_id=user.id,
                session_id=session_id,
                event_type="apply",
                event_data={"job_id": jobs[0].id},
                timestamp=now - timedelta(hours=12 - index) + timedelta(minutes=1),
            )
        )
    db.commit()
    return user


def test_trainer_uses_serve_time_features_and_logs_metrics(
    db_session_factory, tmp_path, monkeypatch, caplog
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, _registry_path = _patch_paths(monkeypatch, tmp_path)
    db = db_session_factory()
    jobs = _create_jobs(db, "ds03-serve")
    _seed_serving_sessions(db, jobs, logged_features=True)

    caplog.set_level(logging.INFO, logger="app.services.ranking_trainer")
    result = train_ranking_model(db, days_back=30)

    assert result["success"] is True
    assert model_path.exists()
    assert result["feature_source"] == "serve_time_log"
    assert "semantic_similarity" in result["feature_names"]
    assert "seniority_match" in result["metrics"]["excluded_features"]
    metrics = result["metrics"]
    assert metrics["precision_at_10"] == pytest.approx(0.1)
    assert metrics["ndcg_at_10"] == pytest.approx(1.0)
    assert metrics["auc"] == pytest.approx(1.0)
    assert metrics["evaluated_sessions"] >= 1
    assert "similarity_sort" in metrics["baselines"]
    assert metrics["gate_passed"] is True
    assert metrics["feature_contract_version"]
    assert metrics["training_window"]["holdout_start"] is not None
    assert any("Ranker holdout metrics" in record.message for record in caplog.records)

    registry = load_algorithm_registry()
    ranking = registry["algorithms"]["ranking"]
    assert ranking["trained_at"] is not None
    assert ranking["eval_metrics"]["ndcg_at_10"] == pytest.approx(1.0)
    assert ranking["feature_names"] == result["feature_names"]

    loaded = RankingModel()
    assert loaded.load() is True
    assert (
        loaded.metadata["feature_contract_version"]
        == metrics["feature_contract_version"]
    )
    db.close()


def test_bad_model_is_rejected_and_old_file_stays(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, registry_path = _patch_paths(monkeypatch, tmp_path)
    model_path.write_bytes(b"old-good-model-bytes")
    db = db_session_factory()
    jobs = _create_jobs(db, "ds03-bad")
    _seed_serving_sessions(db, jobs, logged_features=True)

    # Deliberately invert scores so relevant jobs rank last.
    monkeypatch.setattr(
        RankingModel,
        "score",
        lambda self, features: -np.asarray(features)[:, 0],
    )
    result = train_ranking_model(db, days_back=30)

    assert result["success"] is False
    assert "rejected" in result["error"].lower()
    assert result["gate"]["passed"] is False
    assert (
        result["metrics"]["ndcg_at_10"]
        < result["metrics"]["baselines"]["similarity_sort"]["ndcg_at_10"]
    )
    assert model_path.read_bytes() == b"old-good-model-bytes"
    assert registry_path.exists() is False
    db.close()


def test_absent_serve_time_features_use_named_subset(
    db_session_factory, tmp_path, monkeypatch
):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, _registry_path = _patch_paths(monkeypatch, tmp_path)
    db = db_session_factory()
    jobs = _create_jobs(db, "ds03-legacy")
    _seed_serving_sessions(
        db,
        jobs,
        logged_features=False,
        scores=[0.0, 0.0, 0.0],
    )

    result = train_ranking_model(db, days_back=30)

    assert result["success"] is True
    assert model_path.exists()
    assert result["feature_source"] == "logged_query_scores"
    assert "semantic_similarity" not in result["feature_names"]
    assert "semantic_similarity" in result["metrics"]["excluded_features"]
    assert result["metrics"]["feature_names"] == result["feature_names"]
    registry = load_algorithm_registry()
    assert registry["algorithms"]["ranking"]["feature_names"] == result["feature_names"]
    db.close()


def test_fallback_uses_job_attribute_subset(db_session_factory, tmp_path, monkeypatch):
    pytest.importorskip("sklearn", reason="scikit-learn not installed")
    model_path, _registry_path = _patch_paths(monkeypatch, tmp_path)
    db = db_session_factory()
    user = User(
        uuid="ds03-fallback-user",
        email="ds03-fallback@test.local",
        hashed_password="hash",
        full_name="DS03 Fallback",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    jobs = []
    for index in range(15):
        job = JobPost(
            source="test",
            url=f"https://test.com/ds03-fallback/{index}",
            url_hash=f"ds03-fallback-{index}",
            title_raw=f"Engineer {index}",
            first_seen=datetime.utcnow() - timedelta(days=5 + (index % 4)),
            seniority="mid-level",
        )
        db.add(job)
        db.flush()
        jobs.append(job)
    for index in range(12):
        db.add(
            UserAnalytics(
                user_id=user.id,
                session_id=f"fallback-session-{index}",
                event_type="apply",
                event_data={"job_id": jobs[index].id},
                timestamp=datetime.utcnow() - timedelta(days=2),
            )
        )
    # DS-10: negatives come from clicked-but-not-applied jobs. Click the
    # remaining jobs so the fallback has both classes.
    for index in range(12, 15):
        db.add(
            UserAnalytics(
                user_id=user.id,
                session_id=f"fallback-click-{index}",
                event_type="click",
                event_data={"job_id": jobs[index].id},
                timestamp=datetime.utcnow() - timedelta(days=2),
            )
        )
    db.commit()

    result = train_ranking_model(db, days_back=30)

    assert result["success"] is False
    assert result["promoted"] is False
    assert result["feature_names"] == ["recency_score", "has_salary"]
    assert result["feature_source"] == "job_attributes_fallback"
    metrics = result["metrics"]
    assert metrics["holdout_evaluated"] is False
    assert metrics["gate_passed"] is False
    assert metrics["gate_reasons"] == result["gate"]["reasons"]
    assert metrics["dataset_stats"]["negatives_formed"] == {"clicked_not_applied": 1}
    assert "semantic_similarity" in metrics["excluded_features"]
    assert not model_path.exists()
    assert not _registry_path.exists()
    db.close()


def test_log_search_serving_stores_feature_vectors(db_session_factory):
    db = db_session_factory()
    results = [
        {
            "id": 10,
            "title": "Data Analyst",
            "similarity_score": 85.0,
            "seniority": "mid",
            "location": "Nairobi",
            "skills": ["Python"],
        }
    ]
    log_search_serving(
        db,
        query="analyst",
        filters={},
        results=results,
        mode="standard",
    )
    row = db.query(SearchServingLog).first()
    assert "10" in row.result_features
    vector = row.result_features["10"]
    assert len(vector) == 8
    assert vector[0] == pytest.approx(0.85)
    assert vector[1] > 0.0
    db.close()


def test_ranking_model_rejects_contract_mismatch(tmp_path, monkeypatch):
    model_path = tmp_path / "ranking_model.pkl"
    monkeypatch.setattr("app.services.ranking.MODEL_PATH", model_path)
    with open(model_path, "wb") as f:
        pickle.dump(
            {
                "model": object(),
                "feature_names": ["semantic_similarity"],
                "feature_contract_version": "v0-mismatch",
                "metadata": {},
            },
            f,
        )
    model = RankingModel()
    assert model.load() is False
    assert model.model is None
