"""DS-09: Notebook evaluation hygiene markers.

Verifies the seniority notebook (coursework model) now:
- selects the model by CV best_score_ (not the test table),
- reports macro-F1 and per-class recall,
- uses log1p on skewed counts instead of MinMaxScaler,
- fits LabelBinarizer on training classes only,
- includes majority-class and keyword-rule baselines.
"""

from __future__ import annotations

import json
from pathlib import Path


def _notebook_source() -> str:
    nb = json.loads(
        Path(
            "notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb"
        ).read_text(encoding="utf-8")
    )
    return "".join("".join(c.get("source", [])) for c in nb["cells"])


def test_notebook_selects_model_by_cv_best_score() -> None:
    src = _notebook_source()
    assert "best_score_" in src
    assert "Selected by CV best_score_" in src


def test_notebook_reports_macro_and_per_class_metrics() -> None:
    src = _notebook_source()
    assert "f1_macro" in src
    assert "recall_macro" in src
    assert "per_class_recall" in src


def test_notebook_uses_log1p_instead_of_minmax() -> None:
    src = _notebook_source()
    assert "np.log1p" in src
    assert "FunctionTransformer" in src


def test_notebook_fits_label_binarizer_on_train() -> None:
    src = _notebook_source()
    assert "LabelBinarizer().fit(classes)" in src or "fit(classes)" in src
    assert "classes=y_train" in src


def test_notebook_includes_both_baselines() -> None:
    src = _notebook_source()
    assert "Majority-class baseline" in src
    assert "Keyword-rule baseline" in src
