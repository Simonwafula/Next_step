"""Entity-level precision/recall for job posts (AUD-26).

One employer and one location are expected per post, so matching is simple:
a prediction is correct when its normalized value equals the labelled value.
Span accuracy and overlap are reported separately for annotation quality.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Mapping

ENTITY_TYPES = ("organization", "location")

_NORMALIZE = re.compile(r"[\s\u00a0]+")
_PUNCTUATION = re.compile(
    r"^[\s.,;:!?()\[\]{}\"'`|/\\\u2013\u2014-]+|[\s.,;:!?()\[\]{}\"'`|/\\\u2013\u2014-]+$"
)


def normalize_value(value: str | None) -> str:
    """Casefold and strip punctuation so surface variants compare equal."""
    if not value:
        return ""
    text = _NORMALIZE.sub(" ", str(value)).strip().casefold()
    text = _PUNCTUATION.sub("", text)
    return _NORMALIZE.sub(" ", text).strip()


def _field(entity: Mapping[str, Any] | None) -> str | None:
    if not entity:
        return None
    return entity.get("field")


def _span(entity: Mapping[str, Any] | None) -> tuple[int, int] | None:
    if not entity:
        return None
    start, end = entity.get("start"), entity.get("end")
    if isinstance(start, int) and isinstance(end, int) and end > start:
        return start, end
    return None


def _matches(gold: Mapping[str, Any], pred: Mapping[str, Any]) -> bool:
    return normalize_value(gold.get("value")) == normalize_value(pred.get("value"))


def _spans_match(gold: Mapping[str, Any], pred: Mapping[str, Any]) -> tuple[bool, bool]:
    """Return (exact_span_match, overlapping_span_match)."""
    gold_span, pred_span = _span(gold), _span(pred)
    if gold_span is None or pred_span is None:
        return False, False
    if _field(gold) != _field(pred):
        return False, False
    exact = gold_span == pred_span
    overlap = gold_span[0] < pred_span[1] and pred_span[0] < gold_span[1]
    return exact, overlap


def _empty_counts() -> Dict[str, int]:
    return {
        "gold": 0,
        "predicted": 0,
        "true_positive": 0,
        "false_positive": 0,
        "false_negative": 0,
        "span_exact": 0,
        "span_overlap": 0,
    }


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def evaluate(
    labels: Iterable[Mapping[str, Any]],
    predictions: Mapping[int, Mapping[str, Any]],
) -> Dict[str, Any]:
    """Compare labelled docs with predictions keyed by job id.

    A label item carries ``job_id`` plus an ``organization``/``location`` value
    or ``None``. Prediction items use the same shape. Docs without a label are
    not evaluated; a labelled doc without a prediction counts as a miss.
    """
    per_type = {name: _empty_counts() for name in ENTITY_TYPES}
    docs = 0
    no_entity_gold = 0
    no_entity_predicted = 0
    no_entity_correct = 0
    missing_predictions = 0

    for label in labels:
        job_id = label.get("job_id")
        if job_id is None:
            continue
        docs += 1
        prediction = predictions.get(int(job_id)) or {}
        if not prediction:
            missing_predictions += 1

        all_absent = True
        for name in ENTITY_TYPES:
            gold = label.get(name)
            pred = prediction.get(name)
            counts = per_type[name]
            if gold:
                counts["gold"] += 1
                all_absent = False
            if pred:
                counts["predicted"] += 1
            if gold and pred:
                if _matches(gold, pred):
                    counts["true_positive"] += 1
                    exact, overlap = _spans_match(gold, pred)
                    counts["span_exact"] += int(exact)
                    counts["span_overlap"] += int(overlap)
                else:
                    counts["false_positive"] += 1
                    counts["false_negative"] += 1
            elif pred and not gold:
                counts["false_positive"] += 1
            elif gold and not pred:
                counts["false_negative"] += 1

        if all_absent:
            no_entity_gold += 1
            if not any(prediction.get(name) for name in ENTITY_TYPES):
                no_entity_predicted += 1
                no_entity_correct += 1

    report: Dict[str, Any] = {
        "documents": docs,
        "missing_predictions": missing_predictions,
        "no_entity": {
            "gold": no_entity_gold,
            "predicted": no_entity_predicted,
            "correct": no_entity_correct,
            "accuracy": _ratio(no_entity_correct, no_entity_gold),
        },
        "entities": {},
    }
    for name, counts in per_type.items():
        precision = _ratio(counts["true_positive"], counts["predicted"])
        recall = _ratio(counts["true_positive"], counts["gold"])
        f1 = (
            round(2 * precision * recall / (precision + recall), 4)
            if precision + recall
            else 0.0
        )
        report["entities"][name] = {
            **counts,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "span_exact_rate": _ratio(counts["span_exact"], counts["true_positive"]),
            "span_overlap_rate": _ratio(
                counts["span_overlap"], counts["true_positive"]
            ),
        }
    return report


def format_report(report: Mapping[str, Any], *, source: str = "") -> str:
    """Render a compact text report suitable for the CLI."""
    lines = []
    if source:
        lines.append(source)
    lines.append(f"documents: {report.get('documents', 0)}")
    if report.get("missing_predictions"):
        lines.append(f"docs without predictions: {report['missing_predictions']}")
    for name in ENTITY_TYPES:
        data = report["entities"][name]
        lines.append(
            f"{name}: P={data['precision']:.3f} R={data['recall']:.3f} "
            f"F1={data['f1']:.3f} "
            f"(tp={data['true_positive']} fp={data['false_positive']} "
            f"fn={data['false_negative']} predicted={data['predicted']})"
        )
        if data["true_positive"]:
            lines.append(
                f"  span exact={data['span_exact_rate']:.3f} "
                f"overlap={data['span_overlap_rate']:.3f}"
            )
    no_entity = report["no_entity"]
    lines.append(
        "no-entity docs: "
        f"{no_entity['correct']}/{no_entity['gold']} correct "
        f"({no_entity['accuracy']:.3f})"
    )
    return "\n".join(lines)
