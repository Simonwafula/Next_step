"""Field-level extraction evaluation and regression gate (T-209).

Evaluates the current extractors against a frozen labelled fixture set and
reports per-field precision, recall, F1, coverage, evidence support, boundary
accuracy and missing fields, overall and by source. A saved baseline turns the
report into a gate: any field or source whose metric drops past the tolerance
fails.

The evaluator also accepts ML-EVAL-01 benchmark labels. Only fields present in
a label's ``gold`` mapping are scored, so entity-only labels do not penalise
skills or requirements the label set did not cover.

Fields:
- organization and location: one value or none, compared case-insensitively.
- skills: set of canonical skill names from role sections, with evidence.
- requirements: text of the requirements sections, compared as a set of lines.

Evidence support checks that every predicted value has evidence containing the
value, and, when offsets are present, that the source span contains the
evidence. Missing fields count labelled values with no prediction, including
an absent requirements section.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from ..normalization.entities import extract_job_entities
from ..normalization.role_skills import extract_role_skills, split_sections
from .entity_annotation import latest_labels

FIELDS = ("organization", "location", "skills", "requirements")
REQUIREMENT_KINDS = frozenset({"requirements", "role"})
SET_FIELDS = frozenset({"skills", "requirements"})
DEFAULT_TOLERANCE = 0.02
GATE_METRICS = ("precision", "recall", "f1", "coverage", "evidence_support")


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split()).casefold()


def _requirement_lines(text: str | None) -> List[str]:
    return [
        " ".join(line.split()) for line in (text or "").splitlines() if line.strip()
    ]


def predict_document(document: Mapping[str, Any]) -> Dict[str, Any]:
    """Run the production extractors on one fixture document."""
    title = document.get("title") or ""
    description = document.get("description") or ""
    company, place = extract_job_entities(title, description)
    role = extract_role_skills(description)
    sections = [
        section
        for section in split_sections(description)
        if section["kind"] in REQUIREMENT_KINDS
    ]
    requirements = [
        {
            "value": "\n".join(_requirement_lines(description[s["start"] : s["end"]])),
            "start": s["start"],
            "end": s["end"],
            "field": "description",
        }
        for s in sections
    ]
    return {
        "organization": _entity_value(company),
        "location": _entity_value(place),
        "skills": [
            {
                "value": name,
                "evidence": entry["evidence"],
                "start": entry["start"],
                "end": entry["end"],
                "field": "description",
            }
            for name, entry in sorted(role["skills"].items())
        ],
        "requirements": requirements,
    }


def _entity_value(entity: Mapping[str, Any] | None) -> Dict[str, Any] | None:
    if not entity or not entity.get("value"):
        return None
    return {
        "value": entity["value"],
        "evidence": entity.get("evidence", ""),
        "start": entity.get("start"),
        "end": entity.get("end"),
        "field": entity.get("field"),
    }


def _label_value(value: Any) -> str:
    if isinstance(value, Mapping):
        value = value.get("value")
    if value is None:
        return ""
    return str(value).strip()


def build_label_documents(
    documents: Sequence[Mapping[str, Any]],
    label_records: Iterable[Mapping[str, Any]],
    *,
    allow_prelabels: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Attach ML-EVAL-01 entity labels to benchmark documents.

    Reviewed labels have ``status: "reviewed"`` and carry organization and
    location values or ``None``. Pre-labels (missing status or
    ``status: "predicted"``) are rejected unless ``allow_prelabels`` is set,
    because scoring them measures self-consistency, not model accuracy.
    """
    by_job = latest_labels(label_records)
    labels = [
        record
        for job_id, record in sorted(by_job.items())
        if str(record.get("status") or "predicted").lower() != "skipped"
    ]
    statuses = sorted(
        {str(record.get("status") or "predicted").lower() for record in labels}
    )
    prelabel_statuses = [status for status in statuses if status != "reviewed"]
    if prelabel_statuses and not allow_prelabels:
        raise ValueError(
            "labels contain pre-labels ("
            + ", ".join(prelabel_statuses)
            + "); review them with ner-annotate or pass --allow-prelabels "
            "for self-consistency scoring only"
        )

    documents_by_id = {int(doc["job_id"]): doc for doc in documents}
    if not labels:
        raise ValueError("labels file has no label records")

    fixtures: List[Dict[str, Any]] = []
    stale = 0
    for job_id, record in sorted(by_job.items()):
        document = documents_by_id.get(job_id)
        if document is None:
            continue
        status = str(record.get("status") or "predicted").lower()
        if status == "skipped":
            continue
        label_hash = record.get("text_sha256")
        document_hash = document.get("text_sha256")
        if label_hash and document_hash and label_hash != document_hash:
            stale += 1
            continue
        gold: Dict[str, Any] = {
            "organization": _label_value(record.get("organization")),
            "location": _label_value(record.get("location")),
        }
        for field in ("skills", "requirements"):
            if field in record:
                gold[field] = record[field]
        fixtures.append({**document, "gold": gold, "label_status": status})

    if not fixtures:
        raise ValueError("no usable labels match the benchmark documents")

    labelled_ids = {int(item["job_id"]) for item in fixtures}
    gold_fields = sorted({field for item in fixtures for field in item["gold"]})
    metadata = {
        "label_statuses": statuses,
        "reviewed": bool(statuses) and not prelabel_statuses,
        "labelled_documents": len(fixtures),
        "unlabelled_documents": sum(
            1 for doc in documents if int(doc["job_id"]) not in labelled_ids
        ),
        "stale_labels_skipped": stale,
        "gold_fields": gold_fields,
    }
    return fixtures, metadata


def _gold_set(field: str, gold: Any) -> set[str]:
    if gold is None:
        return set()
    if field == "requirements":
        if isinstance(gold, str):
            return {normalize_text(x) for x in _requirement_lines(gold) if x.strip()}
        lines: List[str] = []
        for item in gold if isinstance(gold, Iterable) else [gold]:
            lines.extend(_requirement_lines(str(item)))
        return {normalize_text(x) for x in lines if x.strip()}
    if isinstance(gold, str):
        return {normalize_text(gold)} if gold.strip() else set()
    return {normalize_text(item) for item in gold if normalize_text(item)}


def _predicted_evidence(
    field: str, prediction: Mapping[str, Any]
) -> List[Tuple[str, str, Any, Any, Any]]:
    """Return (value, evidence, start, end, source_field) items for a field."""
    if field in SET_FIELDS:
        return [
            (
                item.get("value", ""),
                item.get("evidence", ""),
                item.get("start"),
                item.get("end"),
                item.get("field"),
            )
            for item in prediction.get(field) or []
        ]
    item = prediction.get(field)
    if not item:
        return []
    return [
        (
            item.get("value", ""),
            item.get("evidence", ""),
            item.get("start"),
            item.get("end"),
            item.get("field"),
        )
    ]


def _source_contains(document: Mapping[str, Any], needle: str) -> bool:
    for key in ("description", "title"):
        text = document.get(key) or ""
        if normalize_text(needle) in normalize_text(text):
            return True
    return False


def _offsets_in_document(
    document: Mapping[str, Any],
    start: Any,
    end: Any,
    source_field: Any = None,
) -> Tuple[bool, str]:
    """Return whether offsets are valid in one source field and its span."""
    if not isinstance(start, int) or not isinstance(end, int):
        return False, ""
    keys = ("description", "title")
    if source_field in ("description", "title"):
        keys = (source_field,)
    for key in keys:
        text = document.get(key) or ""
        if 0 <= start <= end <= len(text):
            return True, text[start:end]
    return False, ""


def _evidence_ok(
    field: str,
    document: Mapping[str, Any],
    value: str,
    evidence: str,
    start: Any,
    end: Any,
    source_field: Any = None,
) -> bool:
    if field == "requirements":
        text = document.get("description") or ""
        if isinstance(start, int) and isinstance(end, int):
            valid, span = _offsets_in_document(document, start, end, source_field)
            return valid and normalize_text(value) in normalize_text(span)
        return normalize_text(value) in normalize_text(text)
    if field in ("organization", "location"):
        if not evidence or normalize_text(value) not in normalize_text(evidence):
            return False
        has_offsets = isinstance(start, int) and isinstance(end, int)
        if has_offsets:
            valid, span = _offsets_in_document(document, start, end, source_field)
            return valid and normalize_text(value) in normalize_text(span)
        return _source_contains(document, evidence)
    # Skills: the matched source snippet supports the canonical skill name.
    if not evidence or not _source_contains(document, evidence):
        return False
    if isinstance(start, int) and isinstance(end, int):
        valid, span = _offsets_in_document(document, start, end, source_field)
        return valid and normalize_text(evidence) in normalize_text(span)
    return True


def _gold_scalar(gold: Any) -> str:
    if isinstance(gold, Mapping):
        gold = gold.get("value")
    return normalize_text(gold)


def _field_outcome(
    field: str, document: Mapping[str, Any], gold: Any, prediction: Mapping[str, Any]
) -> Dict[str, Any]:
    predicted = prediction.get(field)
    items = _predicted_evidence(field, prediction)
    evidence_ok = all(
        _evidence_ok(field, document, value, evidence, start, end, source_field)
        for value, evidence, start, end, source_field in items
    )

    if field in SET_FIELDS:
        gold_set = _gold_set(field, gold)
        if field == "requirements":
            lines: List[str] = []
            for item in items:
                lines.extend(_requirement_lines(item[0]))
            pred_set = {normalize_text(line) for line in lines if line.strip()}
        else:
            pred_set = {normalize_text(item[0]) for item in items}
        gold_set.discard("")
        pred_set.discard("")
        tp = len(gold_set & pred_set)
        gold_n = len(gold_set)
        pred_n = len(pred_set)
        missing = sorted(gold_set - pred_set)
        extra = sorted(pred_set - gold_set)
    else:
        gold_value = _gold_scalar(gold)
        pred_value = normalize_text((predicted or {}).get("value"))
        tp = int(bool(gold_value and pred_value and gold_value == pred_value))
        gold_n = int(bool(gold_value))
        pred_n = int(bool(pred_value))
        missing = [gold_value] if gold_value and not tp else []
        extra = [pred_value] if pred_value and not tp else []

    return {
        "tp": tp,
        "gold": gold_n,
        "predicted": pred_n,
        "missing": missing,
        "extra": extra,
        "missing_field": bool(gold_n and not pred_n),
        "boundary_ok": not missing and not extra,
        "evidence_ok": evidence_ok,
        "has_evidence_item": bool(items),
        "job_id": document.get("job_id"),
        "source": document.get("source") or "unknown",
    }


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def _aggregate(outcomes: Sequence[Dict[str, Any]], field: str) -> Dict[str, Any]:
    if not outcomes:
        return {
            "documents": 0,
            "gold": 0,
            "predicted": 0,
            "tp": 0,
            "missing_fields": 0,
            "coverage": 0.0,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "evidence_support": 0.0,
            "boundary_accuracy": 0.0,
        }
    tp = sum(o["tp"] for o in outcomes)
    gold = sum(o["gold"] for o in outcomes)
    predicted = sum(o["predicted"] for o in outcomes)
    prec = _ratio(tp, predicted)
    rec = _ratio(tp, gold)
    f1 = round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0
    eligible = sum(1 for o in outcomes if o["gold"] > 0)
    result = {
        "documents": len(outcomes),
        "gold": gold,
        "predicted": predicted,
        "tp": tp,
        "missing_fields": sum(1 for o in outcomes if o["missing_field"]),
        "coverage": _ratio(
            sum(1 for o in outcomes if o["gold"] > 0 and o["predicted"] > 0),
            eligible,
        ),
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "evidence_support": _ratio(
            sum(1 for o in outcomes if o["evidence_ok"] and o["has_evidence_item"]),
            sum(1 for o in outcomes if o["predicted"] > 0),
        ),
        "boundary_accuracy": _ratio(
            sum(1 for o in outcomes if o["boundary_ok"]), len(outcomes)
        ),
    }
    return result


def evaluate_fixtures(
    documents: Sequence[Mapping[str, Any]],
    predictions: Mapping[int, Mapping[str, Any]] | None = None,
) -> Dict[str, Any]:
    """Evaluate extracted fields against gold labels, overall and by source.

    A field absent from a document's ``gold`` mapping is not scored for that
    document, so ML-EVAL-01 entity-only labels do not penalise unlabelled
    skills or requirements.
    """
    by_field: Dict[str, List[Dict[str, Any]]] = {field: [] for field in FIELDS}
    by_source: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    failures: List[Dict[str, Any]] = []

    for document in documents:
        job_id = int(document["job_id"])
        source = str(document.get("source") or "unknown")
        prediction = (
            predictions.get(job_id)
            if predictions is not None
            else predict_document(document)
        ) or {}
        gold = document.get("gold")
        if not isinstance(gold, Mapping):
            gold = {}
        source_bucket = by_source.setdefault(source, {field: [] for field in FIELDS})
        for field in FIELDS:
            if field not in gold:
                continue
            outcome = _field_outcome(field, document, gold.get(field), prediction)
            by_field[field].append(outcome)
            source_bucket[field].append(outcome)
            if outcome["missing"] or outcome["extra"] or not outcome["evidence_ok"]:
                failures.append(
                    {
                        "job_id": job_id,
                        "source": source,
                        "field": field,
                        "missing": outcome["missing"],
                        "extra": outcome["extra"],
                        "evidence_ok": outcome["evidence_ok"],
                    }
                )

    report: Dict[str, Any] = {
        "documents": len(documents),
        "fields": {field: _aggregate(by_field[field], field) for field in FIELDS},
        "by_source": {
            source: {field: _aggregate(bucket[field], field) for field in FIELDS}
            for source, bucket in sorted(by_source.items())
        },
        "failures": failures,
    }
    return report


def _collect_regressions(
    before_fields: Mapping[str, Any],
    after_fields: Mapping[str, Any],
    tolerance: float,
    source: str | None = None,
) -> List[Dict[str, Any]]:
    regressions: List[Dict[str, Any]] = []
    for field in FIELDS:
        before = before_fields.get(field) or {}
        after = after_fields.get(field) or {}
        if not before:
            continue
        metrics = list(GATE_METRICS)
        if "boundary_accuracy" in before:
            metrics.append("boundary_accuracy")
        for metric in metrics:
            if metric not in before:
                continue
            try:
                baseline_value = float(before[metric])
                current_value = float(after.get(metric, 0.0))
            except (TypeError, ValueError):
                continue
            drop = round(baseline_value - current_value, 4)
            if drop > tolerance:
                regressions.append(
                    {
                        "source": source,
                        "field": field,
                        "metric": metric,
                        "baseline": before[metric],
                        "current": after.get(metric, 0.0),
                        "drop": drop,
                    }
                )
    return regressions


def compare_to_baseline(
    baseline: Mapping[str, Any],
    current: Mapping[str, Any],
    tolerance: float = DEFAULT_TOLERANCE,
) -> Dict[str, Any]:
    """Fail when any field's or source's metrics drop more than ``tolerance``."""
    regressions = _collect_regressions(
        baseline.get("fields") or {},
        current.get("fields") or {},
        tolerance,
    )
    baseline_sources = baseline.get("by_source") or {}
    current_sources = current.get("by_source") or {}
    for source in sorted(baseline_sources):
        regressions.extend(
            _collect_regressions(
                baseline_sources.get(source) or {},
                current_sources.get(source) or {},
                tolerance,
                source=source,
            )
        )
    return {
        "status": "fail" if regressions else "pass",
        "tolerance": tolerance,
        "regressions": regressions,
    }
