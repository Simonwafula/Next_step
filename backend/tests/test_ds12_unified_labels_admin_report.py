"""DS-12: one seniority label set and an admin-only model report.

Checks:
- the notebook uses the canonical 7-label production set (and maps its 4
  legacy labels with the same aliases the backend uses);
- the metric registry exposes each algorithm's stored trained_at and
  eval_metrics, so the admin-only report shows the training record.
"""

import json
from pathlib import Path

import pytest

from app.ml.model_registry import get_metric_registry, record_ranking_train
from app.normalization.extractors import SENIORITY_LABELS

NOTEBOOK = Path(
    "notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb"
)


def _notebook_code_source() -> str:
    nb = json.loads(NOTEBOOK.read_text())
    return "\n".join(
        "".join(cell["source"]) for cell in nb["cells"] if cell["cell_type"] == "code"
    )


def _notebook_source() -> str:
    nb = json.loads(NOTEBOOK.read_text())
    return "\n".join("".join(cell["source"]) for cell in nb["cells"])


def test_notebook_uses_canonical_seven_label_set() -> None:
    import ast

    tree = ast.parse(_notebook_code_source())
    notebook_labels = None
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and any(
                isinstance(t, ast.Name) and t.id == "SENIORITY_LABELS"
                for t in node.targets
            )
            and isinstance(node.value, (ast.List, ast.Tuple))
        ):
            notebook_labels = [e.value for e in node.value.elts]
    assert notebook_labels == SENIORITY_LABELS


def test_notebook_legacy_labels_map_into_canonical_set() -> None:
    src = _notebook_source()
    assert "LEGACY_SENIORITY_MAP" in src
    # The four dataset labels the notebook ships must map into the set.
    for legacy in ("entry", "mid-level", "senior", "executive"):
        assert f'"{legacy}":' in src or f"'{legacy}':" in src
    assert "notna().all()" in src
    assert "<= set(SENIORITY_LABELS)" in src


def test_metric_registry_exposes_stored_training_record(tmp_path, monkeypatch) -> None:
    from datetime import datetime, timezone

    monkeypatch.setattr(
        "app.ml.model_registry._REGISTRY_PATH",
        tmp_path / "algorithm_registry.json",
    )
    record_ranking_train(
        datetime.now(timezone.utc),
        {"ndcg@10": 0.61, "precision@10": 0.72},
        feature_names=["cosine_similarity"],
        feature_contract_version="ds-03",
        training_window="2026-12-01/2026-12-21",
        drift={"score_shift": 0.02},
    )
    snapshot = get_metric_registry()
    ranking = snapshot["algorithms"]["ranking"]
    assert ranking["trained_at"]
    assert ranking["eval_metrics"]["ndcg@10"] == pytest.approx(0.61)
    assert ranking["feature_names"] == ["cosine_similarity"]
    assert ranking["drift"] == {"score_shift": 0.02}
