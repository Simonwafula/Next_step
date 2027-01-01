"""Prioritized review queue for ML-EVAL-01 entity labels.

The queue compares fresh extractor predictions with the frozen benchmark
pre-labels. Documents with evidence failures or value conflicts are marked
``needs_review`` and ordered first. Normalized agreements stay in the queue as
``agreement`` rows so a reviewer can explicitly accept them in bulk and focus
on genuine ambiguities.

Queue files contain job ids, values and offsets, never full descriptions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Sequence

from .entity_annotation import build_label, save_label
from .extraction_regression import entity_evidence_ok, normalize_text

ENTITY_FIELDS = ("organization", "location")
NEEDS_REVIEW = "needs_review"
AGREEMENT = "agreement"
PRIORITY_AGREEMENT = 9
_ISSUE_PRIORITY = {
    "missing_reference": 0,
    "evidence_error": 0,
    "value_conflict": 1,
    "missing_prediction": 1,
    "extra_prediction": 1,
}
_ENTITY_KEYS = ("value", "field", "start", "end", "confidence", "source")


def _as_by_job_id(
    records: Mapping[Any, Mapping[str, Any]] | Iterable[Mapping[str, Any]],
) -> Dict[int, Mapping[str, Any]]:
    if isinstance(records, Mapping):
        return {int(key): value for key, value in records.items() if value}
    return {
        int(record["job_id"]): record
        for record in records
        if record.get("job_id") is not None
    }


def _trim_entity(entity: Mapping[str, Any] | None) -> Dict[str, Any] | None:
    if not isinstance(entity, Mapping) or not entity.get("value"):
        return None
    return {
        key: entity[key]
        for key in _ENTITY_KEYS
        if key in entity and entity[key] is not None
    }


def _classify_field(
    field: str,
    document: Mapping[str, Any],
    current: Mapping[str, Any] | None,
    reference: Mapping[str, Any] | None,
    *,
    reference_available: bool,
) -> Dict[str, Any]:
    issues: List[str] = []
    evidence_ok: bool | None = None
    if current:
        evidence_ok = entity_evidence_ok(field, document, current)
        if not evidence_ok:
            issues.append("evidence_error")
    if not reference_available:
        issues.append("missing_reference")
        normalized_equal: bool | None = None
    else:
        current_value = normalize_text((current or {}).get("value"))
        reference_value = normalize_text((reference or {}).get("value"))
        normalized_equal = current_value == reference_value
        if current and reference:
            if current_value != reference_value:
                issues.append("value_conflict")
        elif current:
            issues.append("extra_prediction")
        elif reference:
            issues.append("missing_prediction")
    return {
        "current": _trim_entity(current),
        "reference": _trim_entity(reference),
        "normalized_equal": normalized_equal,
        "evidence_ok": evidence_ok,
        "issues": list(dict.fromkeys(issues)),
    }


def summarize_review_queue(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Return per-status, per-source and per-issue queue counts."""
    by_source: Dict[str, Dict[str, int]] = {}
    issue_counts: Dict[str, int] = {}
    needs_review = agreement = already_reviewed = 0
    for row in rows:
        source = str(row.get("source") or "unknown")
        bucket = by_source.setdefault(
            source,
            {"documents": 0, "needs_review": 0, "agreement": 0, "already_reviewed": 0},
        )
        bucket["documents"] += 1
        if row.get("status") == NEEDS_REVIEW:
            needs_review += 1
            bucket["needs_review"] += 1
        else:
            agreement += 1
            bucket["agreement"] += 1
        if row.get("already_reviewed"):
            already_reviewed += 1
            bucket["already_reviewed"] += 1
        for issue in row.get("issues") or []:
            key = f"{issue.get('field')}:{issue.get('type')}"
            issue_counts[key] = issue_counts.get(key, 0) + 1
    return {
        "documents": len(rows),
        "needs_review": needs_review,
        "agreement": agreement,
        "already_reviewed": already_reviewed,
        "by_source": dict(sorted(by_source.items())),
        "issue_counts": dict(sorted(issue_counts.items())),
    }


def build_review_queue(
    documents: Sequence[Mapping[str, Any]],
    predictions: Mapping[Any, Mapping[str, Any]] | Iterable[Mapping[str, Any]],
    reference_predictions: Mapping[Any, Mapping[str, Any]]
    | Iterable[Mapping[str, Any]],
    existing_labels: Mapping[int, Mapping[str, Any]] | None = None,
) -> Dict[str, Any]:
    """Classify benchmark documents and return a sorted queue payload."""
    current_by_id = _as_by_job_id(predictions)
    reference_by_id = _as_by_job_id(reference_predictions)
    reviewed_ids = {int(job_id) for job_id in (existing_labels or {})}
    rows: List[Dict[str, Any]] = []
    for document in documents:
        job_id = int(document["job_id"])
        current = current_by_id.get(job_id) or {}
        reference_available = job_id in reference_by_id
        reference = reference_by_id.get(job_id) or {}
        fields = {
            field: _classify_field(
                field,
                document,
                current.get(field),
                reference.get(field) if reference_available else None,
                reference_available=reference_available,
            )
            for field in ENTITY_FIELDS
        }
        issues = [
            {"field": field, "type": issue}
            for field in ENTITY_FIELDS
            for issue in fields[field]["issues"]
        ]
        issue_types = [issue["type"] for issue in issues]
        priority = min(
            (_ISSUE_PRIORITY[issue] for issue in issue_types),
            default=PRIORITY_AGREEMENT,
        )
        rows.append(
            {
                "job_id": job_id,
                "source": document.get("source") or "unknown",
                "shape": document.get("title_shape"),
                "text_sha256": document.get("text_sha256") or "",
                "status": NEEDS_REVIEW if issues else AGREEMENT,
                "priority": priority,
                "issues": issues,
                "fields": fields,
                "already_reviewed": job_id in reviewed_ids,
            }
        )
    rows.sort(key=lambda row: (row["priority"], row["source"], int(row["job_id"])))
    return {"summary": summarize_review_queue(rows), "rows": rows}


def queue_prediction_map(
    queue_rows: Iterable[Mapping[str, Any]],
) -> Dict[int, Dict[str, Any]]:
    """Build the current-prediction mapping carried by queue rows."""
    predictions: Dict[int, Dict[str, Any]] = {}
    for row in queue_rows:
        fields = row.get("fields") or {}
        predictions[int(row["job_id"])] = {
            field: (fields.get(field) or {}).get("current") for field in ENTITY_FIELDS
        }
    return predictions


def accept_queue_agreements(
    documents: Sequence[Mapping[str, Any]],
    queue_rows: Iterable[Mapping[str, Any]],
    path: Path,
    existing_labels: Dict[int, Mapping[str, Any]],
    *,
    annotator: str,
    echo: Callable[[str], None] = print,
) -> Dict[str, int]:
    """Explicitly accept deterministic agreement rows from a review queue."""
    docs_by_id = {int(document["job_id"]): document for document in documents}
    accepted = skipped = 0
    for row in queue_rows:
        if row.get("status") != AGREEMENT:
            continue
        job_id = int(row["job_id"])
        document = docs_by_id.get(job_id)
        row_hash = row.get("text_sha256")
        document_hash = (document or {}).get("text_sha256")
        if (
            job_id in existing_labels
            or document is None
            or (row_hash and document_hash and row_hash != document_hash)
        ):
            skipped += 1
            continue
        fields = row.get("fields") or {}
        organization = ((fields.get("organization") or {}).get("current") or {}).get(
            "value"
        )
        location = ((fields.get("location") or {}).get("current") or {}).get("value")
        record = build_label(
            job_id,
            document.get("title"),
            document.get("description"),
            organization,
            location,
            annotator=annotator,
            text_hash=document.get("text_sha256") or "",
            prefilled=True,
            review_method="queue_agreement",
        )
        save_label(path, record)
        existing_labels[job_id] = record
        accepted += 1
    echo(
        f"Accepted {accepted} queue agreement(s) as reviewed "
        f"({skipped} skipped). File: {path}"
    )
    return {"accepted": accepted, "skipped": skipped}
