"""Training pipeline for the learned ranking model.

Data sources:
1. SearchServingLog rows from the last N days. Labels come from apply events
   (session-matched when the session id is available). These rows form ranked
   sessions and are evaluated on a time-based holdout.
2. Fallback apply events and job rows when no usable serving sessions exist.
3. Application funnel events and employer ratings when serve-time features are
   absent. These examples use a named job-attribute feature subset.

DS-03:
- Serve-time feature vectors logged in SearchServingLog.result_features are
  used first; legacy rows are rebuilt from logged query and scores.
- The last served sessions form a time-based holdout. The candidate model is
  compared with the similarity sort and the current model on precision@10,
  NDCG@10, and AUC before it may replace the saved model.
- Features that are absent or constant in training are excluded by name and
  recorded with the model and in the algorithm registry.

DS-04:
- Scheduled retraining uses only data after the last training date.
- Promotion also requires a drift check on label rate and feature means.
- The previous model and registry entry are kept for one-command rollback.
"""

import json
import logging
import os
import shutil
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ..db.models import (
    ApplicationFunnelEvent,
    EmployerCandidateRating,
    JobPost,
    SearchServingLog,
    UserAnalytics,
)
from ..ml.model_registry import (
    FEATURE_CONTRACT,
    FEATURE_CONTRACT_VERSION,
    load_algorithm_registry,
    record_ranking_train,
    replace_algorithm_entry,
    update_algorithm_registry,
)
from .ranking import (
    MODEL_PATH,
    RankingModel,
    extract_ranking_features,
)

logger = logging.getLogger(__name__)

FEATURE_NAMES = [spec.name for spec in FEATURE_CONTRACT]
FALLBACK_FEATURE_NAMES = ["recency_score", "has_salary"]
HOLDOUT_FRACTION = 0.2
EVAL_K = 10
BACKUP_SUFFIX = ".prev"


@dataclass
class RankingGroup:
    """One ranking list (a served search) or a flat fallback example group."""

    session_key: str
    timestamp: datetime
    job_ids: list[int]
    features: np.ndarray
    labels: np.ndarray
    source: str = "serving_log"
    logged_features: bool = False
    query: str = ""
    # How the negative examples were formed (DS-10): "clicked_not_applied",
    # "shown_not_applied", or "none" when no usable negatives exist.
    negatives_formed: str | None = None


def _build_result_dict(job: JobPost, score: float, query: str) -> dict[str, Any]:
    """Build the result dict that extract_ranking_features expects."""
    salary_range = None
    if job.salary_min or job.salary_max:
        low = job.salary_min or 0
        high = job.salary_max or low
        salary_range = f"KES {low:,} - {high:,}"
    return {
        "id": job.id,
        "title": job.title_raw or "",
        "description": job.description_clean or job.description_raw or "",
        "seniority": job.seniority or "",
        "location": job.location_raw if hasattr(job, "location_raw") else "",
        "salary_range": salary_range,
        "similarity_score": score * 100.0,
        "skills": [],
    }


def _logged_feature_vector(
    logged_map: dict, job_id: int
) -> tuple[np.ndarray | None, bool]:
    """Return a serve-time logged feature vector for a job, if present."""
    if not isinstance(logged_map, dict):
        return None, False
    raw = logged_map.get(str(job_id))
    if raw is None:
        raw = logged_map.get(job_id)
    if not isinstance(raw, (list, tuple)) or len(raw) != len(FEATURE_NAMES):
        return None, False
    try:
        vector = np.array([float(value) for value in raw], dtype=np.float32)
    except (TypeError, ValueError):
        return None, False
    return vector, True


def _log_user_context(filters: dict[str, Any]) -> dict[str, str]:
    context: dict[str, str] = {}
    if filters.get("location"):
        context["location"] = str(filters["location"])
    if filters.get("seniority"):
        context["seniority"] = str(filters["seniority"])
    return context


def _collect_serving_groups(
    db: Session,
    apply_job_ids: set[int],
    applies_by_session: dict[str, set[int]],
    cutoff: datetime,
) -> list[RankingGroup]:
    """Collect ranked search sessions with apply labels."""
    stmt = (
        select(SearchServingLog)
        .where(SearchServingLog.served_at > cutoff)
        .order_by(SearchServingLog.served_at.desc(), SearchServingLog.id.desc())
        .limit(5000)
    )
    log_rows = list(reversed(db.execute(stmt).scalars().all()))
    if not log_rows:
        return []

    all_job_ids: set[int] = set()
    for row in log_rows:
        for raw in row.result_job_ids or []:
            try:
                all_job_ids.add(int(raw))
            except (TypeError, ValueError):
                continue
    jobs_by_id: dict[int, JobPost] = {}
    if all_job_ids:
        jobs_by_id = {
            job.id: job
            for job in db.execute(select(JobPost).where(JobPost.id.in_(all_job_ids)))
            .scalars()
            .all()
        }

    groups: list[RankingGroup] = []
    for row in log_rows:
        raw_ids: list[int] = []
        for raw in row.result_job_ids or []:
            try:
                raw_ids.append(int(raw))
            except (TypeError, ValueError):
                continue
        if not raw_ids:
            continue
        scores = row.result_scores or []
        score_map = {
            job_id: float(scores[index]) if index < len(scores) else 0.0
            for index, job_id in enumerate(raw_ids)
        }
        if row.session_id and row.session_id in applies_by_session:
            relevant_ids = applies_by_session[row.session_id]
        else:
            relevant_ids = apply_job_ids
        query = row.query or ""
        user_context = _log_user_context(row.filters or {})
        logged_map = row.result_features or {}
        feature_rows: list[np.ndarray] = []
        job_ids: list[int] = []
        labels: list[int] = []
        logged_flags: list[bool] = []
        for job_id in raw_ids:
            job = jobs_by_id.get(job_id)
            if job is None:
                continue
            vector, logged = _logged_feature_vector(logged_map, job_id)
            if vector is None:
                result = _build_result_dict(job, score_map.get(job_id, 0.0), query)
                vector = extract_ranking_features(result, query, user_context)
                logged = False
            feature_rows.append(vector)
            job_ids.append(job_id)
            labels.append(1 if job_id in relevant_ids else 0)
            logged_flags.append(logged)
        if not job_ids:
            continue
        groups.append(
            RankingGroup(
                session_key=f"search:{row.id}",
                timestamp=row.served_at,
                job_ids=job_ids,
                features=np.array(feature_rows, dtype=np.float32),
                labels=np.array(labels, dtype=np.int32),
                source="serving_log",
                logged_features=bool(logged_flags and all(logged_flags)),
                query=query,
                negatives_formed="shown_not_applied",
            )
        )
    return groups


def _collect_fallback_group(
    db: Session,
    apply_events: list[UserAnalytics],
    cutoff: datetime,
) -> RankingGroup | None:
    """Collect fallback examples from apply events and recent jobs."""
    feature_rows: list[np.ndarray] = []
    job_ids: list[int] = []
    labels: list[int] = []
    timestamps: list[datetime] = []
    applied_job_ids: set[int] = set()
    for event in apply_events:
        raw_job_id = (event.event_data or {}).get("job_id")
        if not raw_job_id:
            continue
        try:
            job_id = int(raw_job_id)
        except (TypeError, ValueError):
            continue
        job = db.execute(
            select(JobPost).where(JobPost.id == job_id)
        ).scalar_one_or_none()
        if not job:
            continue
        applied_job_ids.add(job_id)
        result = _build_result_dict(job, score=0.0, query="")
        feature_rows.append(extract_ranking_features(result, ""))
        job_ids.append(job_id)
        labels.append(1)
        if getattr(event, "timestamp", None):
            timestamps.append(event.timestamp)
    if not feature_rows:
        return None

    # DS-10: negatives are jobs the user clicked but did not apply to (they
    # saw the listing and rejected it). Never treat every non-applied job as a
    # negative — shown-but-never-clicked jobs must not add negatives.
    clicked_not_applied: set[int] = set()
    click_events = (
        db.execute(
            select(UserAnalytics).where(
                and_(
                    UserAnalytics.event_type == "click",
                    UserAnalytics.timestamp > cutoff,
                )
            )
        )
        .scalars()
        .all()
    )
    for event in click_events:
        raw_job_id = (event.event_data or {}).get("job_id")
        if not raw_job_id:
            continue
        try:
            job_id = int(raw_job_id)
        except (TypeError, ValueError):
            continue
        if job_id not in applied_job_ids:
            clicked_not_applied.add(job_id)

    negatives_formed = "clicked_not_applied" if clicked_not_applied else "none"
    for job_id in clicked_not_applied:
        job = db.execute(
            select(JobPost).where(JobPost.id == job_id)
        ).scalar_one_or_none()
        if not job:
            continue
        result = _build_result_dict(job, score=0.0, query="")
        feature_rows.append(extract_ranking_features(result, ""))
        job_ids.append(job.id)
        labels.append(0)

    return RankingGroup(
        session_key="fallback:job_attributes",
        timestamp=max(timestamps) if timestamps else datetime.utcnow(),
        job_ids=job_ids,
        features=np.array(feature_rows, dtype=np.float32),
        labels=np.array(labels, dtype=np.int32),
        source="fallback",
        logged_features=False,
        negatives_formed=negatives_formed,
    )


def _collect_funnel_group(db: Session, cutoff: datetime) -> RankingGroup | None:
    """Collect outcome examples from funnel events and employer ratings."""
    feature_rows: list[np.ndarray] = []
    job_ids: list[int] = []
    labels: list[int] = []
    timestamps: list[datetime] = []

    events = (
        db.execute(
            select(ApplicationFunnelEvent).where(
                and_(
                    ApplicationFunnelEvent.event_at > cutoff,
                    ApplicationFunnelEvent.stage.in_(["hired", "offered", "rejected"]),
                )
            )
        )
        .scalars()
        .all()
    )
    for event in events:
        job = db.execute(
            select(JobPost).where(JobPost.id == event.job_post_id)
        ).scalar_one_or_none()
        if not job:
            continue
        label: int | None = None
        if event.stage in ("hired", "offered"):
            label = 1
        elif event.stage == "rejected" and event.actor == "employer":
            label = 0
        if label is None:
            continue
        result = _build_result_dict(job, score=0.0, query="")
        feature_rows.append(extract_ranking_features(result, ""))
        job_ids.append(job.id)
        labels.append(label)
        timestamps.append(event.event_at)

    ratings = (
        db.execute(
            select(EmployerCandidateRating).where(
                EmployerCandidateRating.rated_at > cutoff
            )
        )
        .scalars()
        .all()
    )
    for rating in ratings:
        job = db.execute(
            select(JobPost).where(JobPost.id == rating.job_post_id)
        ).scalar_one_or_none()
        if not job:
            continue
        if rating.sentiment in ("strong_yes", "yes"):
            label = 1
        elif rating.sentiment in ("no", "strong_no"):
            label = 0
        else:
            continue
        result = _build_result_dict(job, score=0.0, query="")
        feature_rows.append(extract_ranking_features(result, ""))
        job_ids.append(job.id)
        labels.append(label)
        timestamps.append(rating.rated_at)

    if not feature_rows:
        return None
    return RankingGroup(
        session_key="outcomes:funnel",
        timestamp=max(timestamps) if timestamps else datetime.utcnow(),
        job_ids=job_ids,
        features=np.array(feature_rows, dtype=np.float32),
        labels=np.array(labels, dtype=np.int32),
        source="funnel",
        logged_features=False,
    )


def _build_examples(
    db: Session,
    days_back: int = 30,
    min_positives: int = 10,
    since: datetime | None = None,
) -> tuple[list[RankingGroup], str] | None:
    now = datetime.utcnow()
    cutoff = since if since is not None else now - timedelta(days=days_back)
    stmt_apply = (
        select(UserAnalytics)
        .where(
            and_(
                UserAnalytics.event_type == "apply",
                UserAnalytics.timestamp > cutoff,
            )
        )
        .order_by(UserAnalytics.timestamp.desc())
    )
    apply_events = list(db.execute(stmt_apply).scalars().all())
    if len(apply_events) < min_positives:
        logger.warning(
            "Insufficient apply events: %s < %s", len(apply_events), min_positives
        )
        return None

    apply_job_ids: set[int] = set()
    applies_by_session: dict[str, set[int]] = {}
    for event in apply_events:
        raw_job_id = (event.event_data or {}).get("job_id")
        if not raw_job_id:
            continue
        try:
            job_id = int(raw_job_id)
        except (TypeError, ValueError):
            continue
        apply_job_ids.add(job_id)
        if event.session_id:
            applies_by_session.setdefault(event.session_id, set()).add(job_id)

    serving_groups = _collect_serving_groups(
        db, apply_job_ids, applies_by_session, cutoff
    )
    serving_positives = sum(int(g.labels.sum()) for g in serving_groups)
    serving_negatives = sum(int((g.labels == 0).sum()) for g in serving_groups)
    if serving_positives >= min_positives and serving_negatives > 0:
        feature_source = (
            "serve_time_log"
            if all(g.logged_features for g in serving_groups)
            else "logged_query_scores"
        )
        return serving_groups, feature_source

    logger.info(
        "SearchServingLog has insufficient coverage (%s positives); "
        "using job-attribute fallback",
        serving_positives,
    )
    groups: list[RankingGroup] = []
    fallback = _collect_fallback_group(db, apply_events, cutoff)
    if fallback:
        groups.append(fallback)
    funnel = _collect_funnel_group(db, cutoff)
    if funnel:
        groups.append(funnel)
    positives = sum(int(g.labels.sum()) for g in groups)
    if positives < min_positives:
        logger.warning("Still insufficient positives after fallback: %s", positives)
        return None
    return groups, "job_attributes"


def collect_training_data(
    db: Session, days_back: int = 30, min_positives: int = 10
) -> tuple[np.ndarray, np.ndarray] | None:
    """Collect training features and labels.

    Returns (features, labels) or None when data is insufficient.
    """
    built = _build_examples(db, days_back=days_back, min_positives=min_positives)
    if built is None:
        return None
    groups, _feature_source = built
    X = np.vstack([group.features for group in groups]).astype(np.float32)
    y = np.hstack([group.labels for group in groups]).astype(np.int32)
    logger.info(
        "Collected %s positive and %s negative examples",
        int(y.sum()),
        int(len(y) - y.sum()),
    )
    return X, y


def _precision_at_k(ranked_ids: list[int], relevant_ids: set[int], k: int) -> float:
    if k <= 0 or not ranked_ids:
        return 0.0
    hits = sum(1 for job_id in ranked_ids[:k] if job_id in relevant_ids)
    return hits / float(k)


def _ndcg_at_k(ranked_ids: list[int], relevant_ids: set[int], k: int) -> float:
    if k <= 0 or not relevant_ids:
        return 0.0
    dcg = 0.0
    for index, job_id in enumerate(ranked_ids[:k], start=1):
        if job_id in relevant_ids:
            dcg += 1.0 / np.log2(index + 1.0)
    ideal_hits = min(len(relevant_ids), k)
    ideal_dcg = sum(1.0 / np.log2(i + 1.0) for i in range(1, ideal_hits + 1))
    return float(dcg / ideal_dcg) if ideal_dcg > 0 else 0.0


def _roc_auc(
    labels: list[int] | np.ndarray, scores: list[float] | np.ndarray
) -> float | None:
    labels_arr = np.asarray(labels)
    scores_arr = np.asarray(scores, dtype=float)
    positives = scores_arr[labels_arr == 1]
    negatives = scores_arr[labels_arr == 0]
    if len(positives) == 0 or len(negatives) == 0:
        return None
    wins = 0.0
    for pos in positives:
        wins += float((pos > negatives).sum()) + 0.5 * float((pos == negatives).sum())
    return round(wins / (len(positives) * len(negatives)), 4)


def _ranking_metrics(
    groups: list[RankingGroup],
    scorer: Callable[[np.ndarray], np.ndarray],
    k: int = EVAL_K,
) -> dict[str, Any]:
    precisions: list[float] = []
    ndcgs: list[float] = []
    all_labels: list[np.ndarray] = []
    all_scores: list[np.ndarray] = []
    evaluated = 0
    for group in groups:
        if len(group.job_ids) == 0:
            continue
        scores = np.asarray(scorer(group.features), dtype=float).reshape(-1)
        if len(scores) != len(group.job_ids):
            raise ValueError("Ranker score count does not match candidate count")
        all_labels.append(group.labels)
        all_scores.append(scores)
        relevant = {
            group.job_ids[index]
            for index in range(len(group.job_ids))
            if int(group.labels[index]) == 1
        }
        if not relevant:
            continue
        evaluated += 1
        order = np.argsort(-scores, kind="stable")
        ranked_ids = [group.job_ids[int(index)] for index in order]
        precisions.append(_precision_at_k(ranked_ids, relevant, k))
        ndcgs.append(_ndcg_at_k(ranked_ids, relevant, k))
    metrics: dict[str, Any] = {
        "k": k,
        "precision_at_10": round(float(np.mean(precisions)), 4) if precisions else None,
        "ndcg_at_10": round(float(np.mean(ndcgs)), 4) if ndcgs else None,
        "auc": None,
        "holdout_sessions": len(groups),
        "evaluated_sessions": evaluated,
        "holdout_examples": int(sum(len(group.labels) for group in groups)),
    }
    if all_labels:
        labels_concat = np.concatenate(all_labels)
        scores_concat = np.concatenate(all_scores)
        metrics["auc"] = _roc_auc(labels_concat, scores_concat)
    return metrics


def _split_time_groups(
    groups: list[RankingGroup], holdout_fraction: float = HOLDOUT_FRACTION
) -> tuple[list[RankingGroup], list[RankingGroup]]:
    """Split sessions by time. Holdout is the most recent sessions."""
    ordered = sorted(groups, key=lambda group: (group.timestamp, group.session_key))
    total = len(ordered)
    if total < 2:
        return ordered, []
    n_holdout = max(1, int(round(total * holdout_fraction)))
    n_holdout = min(n_holdout, total - 1)
    # Keep at least one relevant session in the holdout so the gate can score it.
    positive_positions = [
        index for index, group in enumerate(ordered) if bool((group.labels == 1).any())
    ]
    if positive_positions:
        last_positive = positive_positions[-1]
        n_holdout = max(n_holdout, total - last_positive)
        n_holdout = min(n_holdout, total - 1)
    return ordered[:-n_holdout], ordered[-n_holdout:]


def _select_feature_names(train_groups: list[RankingGroup]) -> list[str]:
    """Keep only features that vary in the training split."""
    matrix = np.vstack([group.features for group in train_groups])
    varying = [
        FEATURE_NAMES[index]
        for index in range(matrix.shape[1])
        if float(matrix[:, index].min()) != float(matrix[:, index].max())
    ]
    if not varying:
        return list(FALLBACK_FEATURE_NAMES)
    return varying


def _evaluate_gate(
    candidate_metrics: dict[str, Any], baselines: dict[str, dict[str, Any]]
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    candidate_ndcg = candidate_metrics.get("ndcg_at_10")
    if candidate_ndcg is None:
        reasons.append("holdout has no relevant sessions to score")
        return False, reasons
    for name, metrics in baselines.items():
        baseline_ndcg = (metrics or {}).get("ndcg_at_10")
        if baseline_ndcg is None:
            continue
        if float(candidate_ndcg) + 1e-9 < float(baseline_ndcg):
            reasons.append(
                f"candidate ndcg_at_10 {candidate_ndcg} is worse than "
                f"{name} {baseline_ndcg}"
            )
    return not reasons, reasons


def _failure(error: str, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "success": False,
        "error": error,
        "trained_at": None,
    }
    payload.update(extra)
    return payload


def _training_window(
    days_back: int,
    holdout_fraction: float,
    now: datetime,
    train_groups: list[RankingGroup],
    holdout_groups: list[RankingGroup],
) -> dict[str, Any]:
    def _bounds(groups: list[RankingGroup]) -> tuple[str | None, str | None]:
        if not groups:
            return None, None
        stamps = [group.timestamp for group in groups]
        return min(stamps).isoformat(), max(stamps).isoformat()

    train_start, train_end = _bounds(train_groups)
    holdout_start, holdout_end = _bounds(holdout_groups)
    return {
        "days_back": days_back,
        "query_start": (now - timedelta(days=days_back)).isoformat(),
        "query_end": now.isoformat(),
        "train_start": train_start,
        "train_end": train_end,
        "holdout_start": holdout_start,
        "holdout_end": holdout_end,
        "holdout_fraction": holdout_fraction,
    }


def _train_with_holdout(
    groups: list[RankingGroup],
    feature_source: str,
    days_back: int,
    holdout_fraction: float,
    dry_run: bool = False,
) -> dict[str, Any]:
    now = datetime.utcnow()
    train_groups, holdout_groups = _split_time_groups(groups, holdout_fraction)
    if not train_groups:
        return _failure("Insufficient training data after time holdout")
    y_train = np.hstack([group.labels for group in train_groups]).astype(np.int32)
    examples_total = int(sum(len(group.labels) for group in groups))
    examples_positive = int(sum(int(group.labels.sum()) for group in groups))
    examples_negative = examples_total - examples_positive
    base_counts = {
        "examples_total": examples_total,
        "examples_positive": examples_positive,
        "examples_negative": examples_negative,
    }
    dataset_stats = _dataset_stats(groups)
    if len(np.unique(y_train)) < 2:
        return _failure(
            "Insufficient training labels after time holdout (one class)",
            **base_counts,
        )

    subset_names = _select_feature_names(train_groups)
    indices = [FEATURE_NAMES.index(name) for name in subset_names]
    X_train = np.vstack([group.features for group in train_groups])[:, indices].astype(
        np.float32
    )
    excluded = [name for name in FEATURE_NAMES if name not in subset_names]

    candidate = RankingModel()
    candidate.feature_names = list(subset_names)
    candidate.feature_indices = indices
    candidate.feature_contract_version = FEATURE_CONTRACT_VERSION
    try:
        candidate.train(X_train, y_train)
    except Exception as exc:
        return _failure(f"Model training failed: {exc}", **base_counts)

    try:
        candidate_metrics = _ranking_metrics(holdout_groups, candidate.score, EVAL_K)
    except Exception as exc:
        return _failure(f"Ranking gate evaluation failed: {exc}", **base_counts)

    similarity_metrics = _ranking_metrics(
        holdout_groups, lambda features: features[:, 0], EVAL_K
    )
    baselines: dict[str, dict[str, Any]] = {"similarity_sort": similarity_metrics}
    current_model = RankingModel()
    if current_model.load():
        try:
            baselines["current_model"] = _ranking_metrics(
                holdout_groups, current_model.score, EVAL_K
            )
        except Exception as exc:
            logger.warning("Could not evaluate current ranking model: %s", exc)

    gate_ok, gate_reasons = _evaluate_gate(candidate_metrics, baselines)
    window = _training_window(
        days_back, holdout_fraction, now, train_groups, holdout_groups
    )
    metrics_record: dict[str, Any] = {
        **candidate_metrics,
        "baselines": baselines,
        "gate_passed": gate_ok,
        "gate_reasons": gate_reasons,
        "feature_names": list(subset_names),
        "excluded_features": excluded,
        "feature_source": feature_source,
        "feature_contract_version": FEATURE_CONTRACT_VERSION,
        "training_window": window,
        "dataset_stats": dataset_stats,
        **base_counts,
    }
    logger.info("Ranker holdout metrics: %s", metrics_record)
    if not gate_ok:
        logger.warning("Ranking model rejected by gate: %s", "; ".join(gate_reasons))
        return _failure(
            "Model rejected by gate: " + "; ".join(gate_reasons),
            metrics=metrics_record,
            feature_names=list(subset_names),
            feature_source=feature_source,
            gate={"passed": False, "reasons": gate_reasons},
            promoted=False,
            dry_run=dry_run,
            **base_counts,
        )

    if dry_run:
        logger.info(
            "Ranker candidate evaluated in dry run: examples=%s ndcg_at_10=%s",
            examples_total,
            candidate_metrics.get("ndcg_at_10"),
        )
        return {
            "success": True,
            **base_counts,
            "model_path": str(MODEL_PATH),
            "trained_at": None,
            "metrics": metrics_record,
            "feature_names": list(subset_names),
            "feature_source": feature_source,
            "gate": {"passed": True, "reasons": []},
            "promoted": False,
            "dry_run": True,
        }

    trained_at = datetime.utcnow()
    candidate.metadata = {
        "feature_contract_version": FEATURE_CONTRACT_VERSION,
        "feature_names": list(subset_names),
        "feature_source": feature_source,
        "training_window": window,
        "trained_at": trained_at.isoformat(),
        "label_rate": dataset_stats["label_rate"],
        "feature_means": dataset_stats["feature_means"],
        "dataset_stats": dataset_stats,
    }
    _backup_current_model()
    candidate.save()
    record_ranking_train(
        trained_at,
        metrics_record,
        feature_names=list(subset_names),
        feature_contract_version=FEATURE_CONTRACT_VERSION,
        training_window=window,
    )
    logger.info(
        "Ranking model promoted: examples=%s, positives=%s, ndcg_at_10=%s",
        examples_total,
        examples_positive,
        candidate_metrics.get("ndcg_at_10"),
    )
    return {
        "success": True,
        **base_counts,
        "model_path": str(MODEL_PATH),
        "trained_at": trained_at.isoformat(),
        "metrics": metrics_record,
        "feature_names": list(subset_names),
        "feature_source": feature_source,
        "gate": {"passed": True, "reasons": []},
        "promoted": True,
        "dry_run": False,
    }


def _train_fallback(
    groups: list[RankingGroup], days_back: int, dry_run: bool = False
) -> dict[str, Any]:
    now = datetime.utcnow()
    X_full = np.vstack([group.features for group in groups]).astype(np.float32)
    y = np.hstack([group.labels for group in groups]).astype(np.int32)
    examples_total = int(len(y))
    examples_positive = int(y.sum())
    examples_negative = examples_total - examples_positive
    base_counts = {
        "examples_total": examples_total,
        "examples_positive": examples_positive,
        "examples_negative": examples_negative,
    }
    dataset_stats = _dataset_stats(groups)
    if len(np.unique(y)) < 2:
        return _failure("Insufficient training data (one class)", **base_counts)

    subset_names = list(FALLBACK_FEATURE_NAMES)
    indices = [FEATURE_NAMES.index(name) for name in subset_names]
    X_train = X_full[:, indices]
    candidate = RankingModel()
    candidate.feature_names = subset_names
    candidate.feature_indices = indices
    candidate.feature_contract_version = FEATURE_CONTRACT_VERSION
    try:
        candidate.train(X_train, y)
    except Exception as exc:
        return _failure(f"Model training failed: {exc}", **base_counts)

    trained_at = datetime.utcnow()
    window = _training_window(days_back, HOLDOUT_FRACTION, now, groups, [])
    metrics_record = {
        "k": EVAL_K,
        "precision_at_10": None,
        "ndcg_at_10": None,
        "auc": None,
        "holdout_sessions": 0,
        "evaluated_sessions": 0,
        "holdout_examples": 0,
        "baselines": {},
        "gate_passed": True,
        "gate_reasons": [],
        "holdout_evaluated": False,
        "feature_names": subset_names,
        "excluded_features": [
            name for name in FEATURE_NAMES if name not in subset_names
        ],
        "feature_source": "job_attributes_fallback",
        "feature_contract_version": FEATURE_CONTRACT_VERSION,
        "training_window": window,
        "dataset_stats": dataset_stats,
        **base_counts,
    }
    logger.info("Ranker fallback metrics: %s", metrics_record)
    if dry_run:
        return {
            "success": True,
            **base_counts,
            "model_path": str(MODEL_PATH),
            "trained_at": None,
            "metrics": metrics_record,
            "feature_names": subset_names,
            "feature_source": "job_attributes_fallback",
            "gate": {"passed": True, "reasons": [], "evaluated": False},
            "promoted": False,
            "dry_run": True,
        }
    candidate.metadata = {
        "feature_contract_version": FEATURE_CONTRACT_VERSION,
        "feature_names": subset_names,
        "feature_source": "job_attributes_fallback",
        "training_window": window,
        "trained_at": trained_at.isoformat(),
        "label_rate": dataset_stats["label_rate"],
        "feature_means": dataset_stats["feature_means"],
        "dataset_stats": dataset_stats,
        "note": "No serve-time sessions available; trained on job attributes only.",
    }
    _backup_current_model()
    candidate.save()
    record_ranking_train(
        trained_at,
        metrics_record,
        feature_names=subset_names,
        feature_contract_version=FEATURE_CONTRACT_VERSION,
        training_window=window,
    )
    return {
        "success": True,
        **base_counts,
        "model_path": str(MODEL_PATH),
        "trained_at": trained_at.isoformat(),
        "metrics": metrics_record,
        "feature_names": subset_names,
        "feature_source": "job_attributes_fallback",
        "gate": {"passed": True, "reasons": [], "evaluated": False},
        "promoted": True,
        "dry_run": False,
    }


def train_ranking_model(
    db: Session,
    days_back: int = 30,
    holdout_fraction: float = HOLDOUT_FRACTION,
    since: datetime | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Train, evaluate, gate, and save the ranking model.

    Returns a dict with:
    - success: bool
    - trained_at: ISO timestamp or None
    - model_path, examples_total/positive/negative
    - metrics: precision@10, NDCG@10, AUC, baselines, feature subset, window
    - error: reason when training or promotion fails
    - promoted/dry_run: whether the model file changed
    """
    logger.info("Training ranking model on %s days of data", days_back)
    built = _build_examples(db, days_back=days_back, since=since)
    if built is None:
        return _failure("Insufficient training data")
    groups, feature_source = built
    serving_groups = [group for group in groups if group.source == "serving_log"]
    if serving_groups:
        return _train_with_holdout(
            serving_groups,
            feature_source,
            days_back,
            holdout_fraction,
            dry_run=dry_run,
        )
    return _train_fallback(groups, days_back, dry_run=dry_run)


def _parse_iso_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _last_training_time() -> datetime | None:
    """Return the last promoted training time from the registry or model file."""
    registry = load_algorithm_registry()
    ranking = (registry.get("algorithms") or {}).get("ranking") or {}
    trained_at = _parse_iso_datetime(ranking.get("trained_at"))
    if trained_at is not None:
        return trained_at
    model = RankingModel()
    if model.load() and model.metadata:
        return _parse_iso_datetime(model.metadata.get("trained_at"))
    return None


def _dataset_stats(groups: list[RankingGroup]) -> dict[str, Any]:
    """Summarise sample counts, label rate, features, and query mix."""
    if not groups:
        return {
            "sessions": 0,
            "serving_sessions": 0,
            "examples_total": 0,
            "examples_positive": 0,
            "examples_negative": 0,
            "label_rate": None,
            "feature_means": {},
            "feature_min": {},
            "feature_max": {},
            "mean_result_count": None,
            "top_queries": [],
        }
    matrix = np.vstack([group.features for group in groups]).astype(np.float32)
    labels = np.hstack([group.labels for group in groups]).astype(np.int32)
    total = int(len(labels))
    positives = int(labels.sum())
    feature_means = {
        FEATURE_NAMES[index]: round(float(matrix[:, index].mean()), 4)
        for index in range(matrix.shape[1])
    }
    feature_min = {
        FEATURE_NAMES[index]: round(float(matrix[:, index].min()), 4)
        for index in range(matrix.shape[1])
    }
    feature_max = {
        FEATURE_NAMES[index]: round(float(matrix[:, index].max()), 4)
        for index in range(matrix.shape[1])
    }
    serving_groups = [
        group for group in groups if group.source == "serving_log" and group.job_ids
    ]
    mean_result_count = None
    top_queries: list[dict[str, Any]] = []
    if serving_groups:
        mean_result_count = round(
            float(np.mean([len(group.job_ids) for group in serving_groups])), 2
        )
        query_counts = Counter(group.query for group in serving_groups if group.query)
        top_queries = [
            {"query": query, "count": count}
            for query, count in query_counts.most_common(5)
        ]
    return {
        "sessions": len(groups),
        "serving_sessions": len(serving_groups),
        "examples_total": total,
        "examples_positive": positives,
        "examples_negative": total - positives,
        "label_rate": round(positives / total, 4) if total else None,
        "feature_means": feature_means,
        "feature_min": feature_min,
        "feature_max": feature_max,
        "mean_result_count": mean_result_count,
        "top_queries": top_queries,
    }


def _read_ranking_drift_thresholds() -> dict[str, float]:
    return {
        "label_rate_min": float(os.getenv("RANKING_LABEL_RATE_MIN", "0.01")),
        "label_rate_max": float(os.getenv("RANKING_LABEL_RATE_MAX", "0.90")),
        "feature_mean_shift_max": float(
            os.getenv("RANKING_FEATURE_MEAN_SHIFT_MAX", "0.35")
        ),
    }


def evaluate_ranking_drift(
    stats: dict[str, Any],
    reference: dict[str, Any] | None = None,
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    """DS-04: Check label rate and feature shifts against set bounds."""
    bounds = thresholds or _read_ranking_drift_thresholds()
    checks: dict[str, Any] = {}
    label_rate = stats.get("label_rate")
    if label_rate is None:
        checks["label_rate"] = {
            "status": "fail",
            "reason": "insufficient_data",
            "actual": None,
            "min": bounds["label_rate_min"],
            "max": bounds["label_rate_max"],
        }
    else:
        passed = (
            bounds["label_rate_min"] <= float(label_rate) <= bounds["label_rate_max"]
        )
        checks["label_rate"] = {
            "status": "pass" if passed else "fail",
            "actual": label_rate,
            "min": bounds["label_rate_min"],
            "max": bounds["label_rate_max"],
        }

    feature_means = stats.get("feature_means") or {}
    reference_means = (reference or {}).get("feature_means") or {}
    max_shift = bounds["feature_mean_shift_max"]
    if not reference_means:
        checks["feature_distribution"] = {
            "status": "pass",
            "reason": "no_reference",
            "max_shift": None,
            "threshold": max_shift,
            "offenders": [],
        }
    else:
        shifts = {
            name: round(abs(float(mean) - float(reference_means[name])), 4)
            for name, mean in feature_means.items()
            if name in reference_means
        }
        offenders = sorted(
            name for name, shift in shifts.items() if shift > max_shift + 1e-9
        )
        worst_name = max(shifts, key=shifts.get) if shifts else None
        checks["feature_distribution"] = {
            "status": "fail" if offenders else "pass",
            "actual_max_shift": shifts.get(worst_name) if worst_name else None,
            "worst_feature": worst_name,
            "threshold": max_shift,
            "offenders": offenders,
        }

    return {
        "passed": all(check["status"] == "pass" for check in checks.values()),
        "checks": checks,
        "thresholds": bounds,
        "reference": {
            "has_feature_means": bool(reference_means),
            "label_rate": (reference or {}).get("label_rate"),
            "trained_at": (reference or {}).get("trained_at"),
        },
        "metrics": {
            "label_rate": label_rate,
            "feature_means": feature_means,
            "mean_result_count": stats.get("mean_result_count"),
            "top_queries": stats.get("top_queries", []),
        },
    }


def _ranking_drift_reference() -> dict[str, Any] | None:
    """Read feature and label reference values from the current model."""
    model = RankingModel()
    if model.load() and model.metadata:
        metadata = model.metadata
        stats = metadata.get("dataset_stats") or {}
        reference: dict[str, Any] = {
            "trained_at": metadata.get("trained_at"),
            "label_rate": metadata.get("label_rate", stats.get("label_rate")),
            "feature_means": metadata.get("feature_means")
            or stats.get("feature_means"),
        }
        if reference["label_rate"] is not None or reference["feature_means"]:
            return reference
    registry = load_algorithm_registry()
    ranking = (registry.get("algorithms") or {}).get("ranking") or {}
    metrics = ranking.get("eval_metrics") or {}
    stats = metrics.get("dataset_stats") or {}
    if stats:
        return {
            "trained_at": ranking.get("trained_at"),
            "label_rate": stats.get("label_rate"),
            "feature_means": stats.get("feature_means"),
        }
    return None


def _backup_current_model() -> bool:
    """DS-04: Keep the last good model and ranking registry entry."""
    from .ranking import MODEL_PATH as current_model_path

    current = Path(current_model_path)
    if not current.exists():
        return False
    backup_model = current.with_name(f"{current.stem}{BACKUP_SUFFIX}{current.suffix}")
    backup_meta = current.with_name(f"{current.stem}{BACKUP_SUFFIX}.json")
    backup_model.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(current, backup_model)
    registry = load_algorithm_registry()
    entry = (registry.get("algorithms") or {}).get("ranking") or {}
    with open(backup_meta, "w") as f:
        json.dump({"ranking": entry}, f, indent=2, default=str)
    return True


def rollback_ranking_model() -> dict[str, Any]:
    """DS-04: Restore the last good ranking model with one command."""
    from .ranking import MODEL_PATH as current_model_path

    current = Path(current_model_path)
    backup_model = current.with_name(f"{current.stem}{BACKUP_SUFFIX}{current.suffix}")
    backup_meta = current.with_name(f"{current.stem}{BACKUP_SUFFIX}.json")
    if not backup_model.exists():
        return {
            "success": False,
            "error": "No previous ranking model found for rollback.",
        }
    current.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(backup_model, current)
    registry_restored = False
    if backup_meta.exists():
        try:
            with open(backup_meta) as f:
                payload = json.load(f)
            entry = payload.get("ranking")
            if isinstance(entry, dict) and entry:
                replace_algorithm_entry("ranking", entry)
                registry_restored = True
        except Exception as exc:
            logger.warning("Could not restore algorithm registry: %s", exc)
    return {
        "success": True,
        "model_path": str(current),
        "backup_path": str(backup_model),
        "registry_restored": registry_restored,
    }


def retrain_ranking_model(
    db: Session,
    days_back: int = 30,
    holdout_fraction: float = HOLDOUT_FRACTION,
    dry_run: bool = False,
    now: datetime | None = None,
    use_last_trained_at: bool = True,
    min_positives: int = 10,
) -> dict[str, Any]:
    """DS-04: Retrain on data after the last training date, with drift gate.

    Promotion requires the DS-03 gate and the drift check. A dry run reports
    the window, sample counts, gate result, and drift result, but changes
    nothing on disk.
    """
    current_time = now or datetime.utcnow()
    last_trained_at = _last_training_time() if use_last_trained_at else None
    since = (
        last_trained_at
        if last_trained_at is not None and last_trained_at < current_time
        else None
    )
    cutoff = since if since is not None else current_time - timedelta(days=days_back)
    data_window = {
        "source": "after_last_training" if since is not None else "last_days",
        "since": cutoff.isoformat(),
        "until": current_time.isoformat(),
        "days_back": days_back,
        "last_trained_at": last_trained_at.isoformat()
        if last_trained_at is not None
        else None,
    }
    built = _build_examples(
        db, days_back=days_back, min_positives=min_positives, since=since
    )
    if built is None:
        return {
            "success": False,
            "dry_run": dry_run,
            "promoted": False,
            "status": "insufficient_data",
            "error": "Insufficient training data in the data window",
            "data_window": data_window,
            "sample_counts": {
                "sessions": 0,
                "serving_sessions": 0,
                "examples_total": 0,
                "examples_positive": 0,
                "examples_negative": 0,
                "label_rate": None,
                "new_labels": 0,
            },
            "drift": {
                "passed": False,
                "checks": {},
                "reason": "insufficient_data",
            },
            "gate": {
                "passed": False,
                "reasons": ["insufficient training data"],
                "evaluated": False,
            },
            "metrics": {},
            "feature_names": [],
            "feature_source": None,
        }

    groups, feature_source = built
    stats = _dataset_stats(groups)
    reference = _ranking_drift_reference()
    drift = evaluate_ranking_drift(stats, reference)
    sample_counts = {
        "sessions": stats["sessions"],
        "serving_sessions": stats["serving_sessions"],
        "examples_total": stats["examples_total"],
        "examples_positive": stats["examples_positive"],
        "examples_negative": stats["examples_negative"],
        "label_rate": stats["label_rate"],
        "new_labels": stats["examples_positive"],
    }
    min_new_labels = int(os.getenv("RANKING_MIN_NEW_LABELS", "200"))
    promote = (not dry_run) and drift["passed"]
    serving_groups = [group for group in groups if group.source == "serving_log"]
    if serving_groups:
        train_result = _train_with_holdout(
            serving_groups,
            feature_source,
            days_back,
            holdout_fraction,
            dry_run=not promote,
        )
    else:
        train_result = _train_fallback(groups, days_back, dry_run=not promote)

    gate = train_result.get("gate") or {
        "passed": bool(train_result.get("success")),
        "reasons": [train_result["error"]] if train_result.get("error") else [],
        "evaluated": bool(train_result.get("metrics")),
    }
    promoted = bool(train_result.get("promoted"))
    if promoted:
        status = "promoted"
    elif dry_run:
        status = "dry_run"
    elif not drift["passed"]:
        status = "blocked_by_drift"
    elif not gate.get("passed"):
        status = "rejected_by_gate"
    else:
        status = "not_promoted"

    if promoted:
        update_algorithm_registry(
            "ranking",
            {
                "last_drift": drift,
                "last_retrain_at": datetime.utcnow().isoformat(),
                "data_window": data_window,
                "sample_counts": sample_counts,
            },
        )

    return {
        "success": bool(train_result.get("success")),
        "dry_run": dry_run,
        "promoted": promoted,
        "status": status,
        "error": train_result.get("error"),
        "data_window": data_window,
        "sample_counts": {**sample_counts, "min_new_labels_threshold": min_new_labels},
        "drift": drift,
        "gate": gate,
        "metrics": train_result.get("metrics", {}),
        "feature_names": train_result.get("feature_names", []),
        "feature_source": train_result.get("feature_source", feature_source),
        "model_path": train_result.get("model_path"),
        "trained_at": train_result.get("trained_at"),
    }


def format_retrain_report(result: dict[str, Any]) -> list[str]:
    """Format the DS-04 dry-run/retrain report for the CLI."""
    window = result.get("data_window") or {}
    counts = result.get("sample_counts") or {}
    gate = result.get("gate") or {}
    drift = result.get("drift") or {}
    lines = [
        "Data window: source={source} since={since} until={until} days_back={days_back}".format(
            source=window.get("source"),
            since=window.get("since"),
            until=window.get("until"),
            days_back=window.get("days_back"),
        ),
        (
            "Sample counts: examples={total} positive={positive} negative={negative} "
            "label_rate={rate} sessions={sessions}"
        ).format(
            total=counts.get("examples_total", 0),
            positive=counts.get("examples_positive", 0),
            negative=counts.get("examples_negative", 0),
            rate=counts.get("label_rate"),
            sessions=counts.get("sessions", 0),
        ),
        ("Gate result: passed={passed} reasons={reasons}").format(
            passed=bool(gate.get("passed")),
            reasons=gate.get("reasons") or [],
        ),
        ("Drift result: passed={passed} checks={checks}").format(
            passed=bool(drift.get("passed")),
            checks=drift.get("checks") or {},
        ),
        "Status: {status} dry_run={dry_run} promoted={promoted}".format(
            status=result.get("status"),
            dry_run=bool(result.get("dry_run")),
            promoted=bool(result.get("promoted")),
        ),
    ]
    metrics = result.get("metrics") or {}
    if metrics:
        lines.append(
            "Gate metrics: precision_at_10={p} ndcg_at_10={n} auc={a} "
            "feature_names={f}".format(
                p=metrics.get("precision_at_10"),
                n=metrics.get("ndcg_at_10"),
                a=metrics.get("auc"),
                f=metrics.get("feature_names"),
            )
        )
    if result.get("model_path"):
        lines.append(
            "Model: {path} trained_at={trained_at}".format(
                path=result.get("model_path"), trained_at=result.get("trained_at")
            )
        )
    if result.get("error"):
        lines.append(f"Error: {result['error']}")
    return lines


def get_model_info() -> dict[str, Any]:
    """Return info about the current model file."""
    if not MODEL_PATH.exists():
        return {"exists": False, "path": str(MODEL_PATH), "size_bytes": None}
    stat = MODEL_PATH.stat()
    return {
        "exists": True,
        "path": str(MODEL_PATH),
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
    }
