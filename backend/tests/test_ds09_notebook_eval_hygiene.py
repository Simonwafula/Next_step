"""DS-09: notebook evaluation hygiene guards.

The notebook must:
- select the best model by CV best_score_, not by the test-set table;
- report macro-F1 and per-class recall alongside weighted scores;
- include majority-class and keyword-rule baselines;
- compress skewed counts with log1p instead of MinMaxScaler;
- fit LabelBinarizer on training classes only.
"""

import json
from pathlib import Path

NOTEBOOK = Path(
    "notebooks/csa821_assignment_1_nextstep_kenya_seniority_classification.ipynb"
)


def _source() -> str:
    nb = json.loads(NOTEBOOK.read_text())
    return "\n".join("".join(cell["source"]) for cell in nb["cells"])


def test_notebook_selects_best_model_by_cv_score() -> None:
    src = _source()
    assert "max(cv_scores, key=cv_scores.get)" in src
    assert "CV best_score_ (selection basis)" in src
    # The test table must not drive model selection.
    assert "best_model_name = results_df.iloc[0]" not in src
    assert "not by the test table" in src


def test_notebook_reports_macro_and_per_class_metrics() -> None:
    src = _source()
    assert '"f1_macro"' in src
    assert '"recall_macro"' in src
    assert '"per_class_recall"' in src


def test_notebook_has_baselines() -> None:
    src = _source()
    assert "DummyClassifier" in src
    assert "majority" in src.lower()
    assert "keyword_rule_baseline" in src


def test_notebook_uses_log1p_not_minmax_on_numeric() -> None:
    src = _source()
    assert "np.log1p" in src
    assert "FunctionTransformer(np.log1p" in src
    # MinMaxScaler must not be the numeric scaler.
    assert "MinMaxScaler()" not in src


def test_notebook_fits_labelbinarizer_on_train() -> None:
    src = _source()
    assert "LabelBinarizer().fit(classes)" in src
    assert "classes=y_train" in src
