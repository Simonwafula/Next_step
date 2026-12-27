"""Learned ranking module for job search results.

This is an optional enhancement: production search must continue to work even
when the learned model or training dependencies are unavailable.
"""

from __future__ import annotations

import hashlib
import pickle
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from ..ml.model_registry import (
    FEATURE_CONTRACT,
    FEATURE_CONTRACT_VERSION,
    FEATURE_DIM,
)

try:
    # Optional dependency: allow the app to run without scikit-learn installed.
    from sklearn.linear_model import LogisticRegression  # type: ignore
except (
    Exception
):  # pragma: no cover - exercised implicitly in environments without sklearn
    LogisticRegression = None  # type: ignore[assignment]

# Model persistence path
# Keep artifacts out of the package tree: store in backend/var/.
MODEL_PATH = Path(__file__).resolve().parents[2] / "var" / "ranking_model.pkl"

FEATURE_NAMES = [spec.name for spec in FEATURE_CONTRACT]


class RankingModel:
    """Lightweight learned-to-rank model using logistic regression."""

    def __init__(self):
        # Stored model may come from sklearn; keep type flexible for optional dependency.
        self.model: Any | None = None
        # T-DS-982: dimension sourced from canonical feature contract
        self.features_dim = FEATURE_DIM
        # DS-03: the model carries its named feature subset and contract version.
        self.feature_names: list[str] | None = None
        self.feature_indices: list[int] | None = None
        self.feature_contract_version: str | None = FEATURE_CONTRACT_VERSION
        self.metadata: dict[str, Any] = {}

    def _resolve_feature_indices(self) -> list[int] | None:
        if self.feature_names is None:
            self.feature_indices = None
            return None
        indices: list[int] = []
        for name in self.feature_names:
            if name not in FEATURE_NAMES:
                raise ValueError(f"Unknown ranking feature: {name}")
            indices.append(FEATURE_NAMES.index(name))
        self.feature_indices = indices
        return indices

    def load(self) -> bool:
        """Load trained model from disk. Returns True if loaded."""
        if not MODEL_PATH.exists():
            return False
        # L-02: verify the artifact against its SHA-256 sidecar when present.
        hash_path = MODEL_PATH.with_suffix(".sha256")
        try:
            raw = MODEL_PATH.read_bytes()
        except OSError:
            self.model = None
            return False
        if hash_path.exists():
            try:
                expected = hash_path.read_text().strip().split()[0]
            except OSError:
                expected = None
            if expected and hashlib.sha256(raw).hexdigest() != expected:
                self.model = None
                return False
        try:
            artifact = pickle.loads(raw)
        except Exception:
            self.model = None
            return False
        if isinstance(artifact, dict) and "model" in artifact:
            version = artifact.get("feature_contract_version")
            if version != FEATURE_CONTRACT_VERSION:
                self.model = None
                return False
            self.model = artifact["model"]
            self.feature_names = artifact.get("feature_names")
            self.feature_contract_version = version
            self.metadata = artifact.get("metadata") or {}
            try:
                self._resolve_feature_indices()
            except Exception:
                self.model = None
                return False
            return True
        # Legacy artifact: a plain sklearn model on all contract features.
        self.model = artifact
        self.feature_names = None
        self.feature_indices = None
        self.feature_contract_version = FEATURE_CONTRACT_VERSION
        self.metadata = {}
        return True

    def save(self) -> None:
        """Save trained model with its feature contract and metadata."""
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "model": self.model,
            "feature_names": self.feature_names,
            "feature_contract_version": self.feature_contract_version
            or FEATURE_CONTRACT_VERSION,
            "metadata": self.metadata,
        }
        with open(MODEL_PATH, "wb") as f:
            pickle.dump(payload, f)
        try:
            digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
            MODEL_PATH.with_suffix(".sha256").write_text(digest + "\n")
        except OSError:
            pass

    def train(self, features: np.ndarray, labels: np.ndarray) -> None:
        """Train the ranking model.

        The caller saves the model after validation (DS-03 gate). This method
        does not write the model file.

        Args:
            features: (N, features_dim) array of feature vectors
            labels: (N,) binary array (1=clicked/applied, 0=shown)
        """
        if LogisticRegression is None:
            raise RuntimeError(
                "scikit-learn is not installed; cannot train ranking model"
            )
        if self.feature_names is None and features.shape[1] == FEATURE_DIM:
            self.feature_names = list(FEATURE_NAMES)
        self._resolve_feature_indices()
        self.model = LogisticRegression(
            max_iter=1000, random_state=42, class_weight="balanced"
        )
        self.model.fit(features, labels)

    def _select_features(self, features: np.ndarray) -> np.ndarray:
        array = np.asarray(features)
        if array.ndim == 1:
            array = array.reshape(1, -1)
        if self.feature_indices is None:
            return array
        if array.shape[1] == FEATURE_DIM:
            return array[:, self.feature_indices]
        if array.shape[1] == len(self.feature_indices):
            return array
        raise ValueError(
            f"Feature matrix has {array.shape[1]} columns; expected "
            f"{FEATURE_DIM} or {len(self.feature_indices)}"
        )

    def score(self, features: np.ndarray) -> np.ndarray:
        """Score results using the trained model.

        Args:
            features: (N, features_dim) array

        Returns:
            (N,) array of relevance scores (probabilities)
        """
        if self.model is None:
            raise RuntimeError("Model not loaded. Call load() or train() first.")
        return self.model.predict_proba(self._select_features(features))[:, 1]


def _token_overlap(text_a: str, text_b: str) -> float:
    """Jaccard token overlap between two strings, clamped to [0, 1]."""
    tokens_a = set(text_a.lower().split())
    tokens_b = set(text_b.lower().split())
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _recency_score(first_seen: Any) -> float:
    """Normalised recency in [0, 1] — 1.0 = today, 0.0 = 180+ days old."""
    if first_seen is None:
        return 0.5  # Unknown: neutral
    if isinstance(first_seen, str):
        try:
            first_seen = datetime.fromisoformat(first_seen)
        except ValueError:
            return 0.5
    age_days = max(0, (datetime.utcnow() - first_seen).days)
    return max(0.0, 1.0 - age_days / 180.0)


def extract_ranking_features(
    result: dict[str, Any],
    query: str,
    user_context: dict[str, Any] | None = None,
) -> np.ndarray:
    """Extract feature vector for a single search result.

    Features (8-dim):
    0. semantic_similarity  — normalised similarity_score from retrieval
    1. title_keyword_match  — Jaccard overlap between query tokens and title
    2. desc_keyword_match   — Jaccard overlap between query tokens and description
    3. recency_score        — normalised posting age (1.0 = today, 0.0 = 180d+)
    4. seniority_match      — 1 if user seniority matches job seniority band
    5. location_match       — 1 if user preferred location appears in job location
    6. has_salary           — 1 if salary information is present
    7. skill_overlap        — Jaccard overlap between user skills and job skills
    """
    ctx = user_context or {}
    q_lower = (query or "").lower()
    title = (result.get("title") or "").lower()
    description = (result.get("description") or "").lower()
    seniority = (result.get("seniority") or "").lower()
    location = (result.get("location") or "").lower()

    # Feature 0: semantic similarity normalised to [0, 1]
    sim_raw = result.get("similarity_score") or 0.0
    sim = min(1.0, float(sim_raw) / 100.0)

    # Feature 1: title keyword match (Jaccard)
    title_match = _token_overlap(q_lower, title) if q_lower else 0.0

    # Feature 2: description keyword match (Jaccard)
    desc_match = (
        _token_overlap(q_lower, description) if q_lower and description else 0.0
    )

    # Feature 3: recency
    recency = _recency_score(result.get("first_seen"))

    # Feature 4: seniority match
    user_seniority = ctx.get("seniority", "").lower()
    seniority_match = 1.0 if user_seniority and user_seniority in seniority else 0.0

    # Feature 5: location match
    user_location = ctx.get("location", "").lower()
    location_match = 1.0 if user_location and user_location in location else 0.0

    # Feature 6: has salary
    has_salary = (
        1.0 if (result.get("salary_range") or result.get("salary_min")) else 0.0
    )

    # Feature 7: skill overlap (Jaccard between user skill set and job skill list)
    user_skills: set[str] = {s.lower() for s in ctx.get("skills", []) if s}
    job_skills_raw = result.get("skills") or []
    job_skills: set[str] = set()
    for sk in job_skills_raw:
        if isinstance(sk, dict):
            v = sk.get("value") or sk.get("name") or ""
            job_skills.add(str(v).lower())
        elif sk:
            job_skills.add(str(sk).lower())
    if user_skills and job_skills:
        skill_overlap = len(user_skills & job_skills) / len(user_skills | job_skills)
    else:
        skill_overlap = 0.0

    return np.array(
        [
            sim,
            title_match,
            desc_match,
            recency,
            seniority_match,
            location_match,
            has_salary,
            skill_overlap,
        ],
        dtype=np.float32,
    )


def rank_results(
    results: list[dict[str, Any]],
    query: str,
    user_context: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Re-rank search results using learned model with heuristic fallback.

    Args:
        results: List of job result dicts
        query: User search query
        user_context: Optional user preferences (seniority, location)

    Returns:
        Re-ordered list of results
    """
    if not results:
        return results

    # Extract features for all results
    features = np.array(
        [extract_ranking_features(r, query, user_context) for r in results]
    )

    # Try learned ranking
    ranker = RankingModel()
    if ranker.load():
        try:
            scores = ranker.score(features)
            ranked_indices = sorted(
                range(len(results)),
                key=lambda i: (
                    float(scores[i]),
                    float(results[i].get("source_quality_score") or 0.0),
                    1.0
                    if str(results[i].get("quality_tag") or "") == "High confidence"
                    else 0.0,
                    -len(results[i].get("data_quality_issues") or []),
                ),
                reverse=True,
            )
            return [results[int(i)] for i in ranked_indices]
        except Exception:
            pass  # Fall through to heuristic

    # Fallback: blend retrieval quality with source/data-quality signals.
    def _fallback_score(
        item: dict[str, Any],
    ) -> tuple[float, float, float, float, float]:
        return (
            float(item.get("similarity_score") or 0.0),
            float(item.get("source_quality_score") or 0.0),
            1.0 if str(item.get("quality_tag") or "") == "High confidence" else 0.0,
            -float(len(item.get("data_quality_issues") or [])),
            _recency_score(item.get("first_seen")),
        )

    return sorted(
        results,
        key=_fallback_score,
        reverse=True,
    )
