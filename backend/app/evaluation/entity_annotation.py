"""Review and correct benchmark entity labels (AUD-26).

Labels are append-only JSONL keyed by job id: a later review for the same job
replaces the earlier one. Descriptions are never written to disk.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Mapping, Sequence

from .entity_benchmark import read_jsonl, write_jsonl

REVIEW_ACTIONS = {"a", "e", "n", "s", "q"}
DESCRIPTION_PREVIEW = 1200


def locate_surface(
    title: str | None, description: str | None, value: str | None
) -> Dict[str, Any] | None:
    """Build an entity label with offsets, or ``None`` for no entity."""
    if not value:
        return None
    needle = value.strip()
    if not needle:
        return None
    for field, text in (("title", title), ("description", description)):
        if not text:
            continue
        match = re.search(re.escape(needle), text, flags=re.IGNORECASE)
        if match:
            return {
                "value": needle,
                "field": field,
                "start": match.start(),
                "end": match.end(),
            }
    return {"value": needle, "field": None, "start": None, "end": None}


def build_label(
    job_id: int,
    title: str | None,
    description: str | None,
    organization: str | None,
    location: str | None,
    *,
    annotator: str,
    text_hash: str,
    status: str = "reviewed",
    prefilled: bool = False,
    review_method: str | None = None,
) -> Dict[str, Any]:
    record = {
        "job_id": int(job_id),
        "text_sha256": text_hash,
        "status": status,
        "annotator": annotator,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "prefilled": prefilled,
        "organization": locate_surface(title, description, organization),
        "location": locate_surface(title, description, location),
    }
    if review_method:
        record["review_method"] = review_method
    return record


def latest_labels(records: Iterable[Mapping[str, Any]]) -> Dict[int, Dict[str, Any]]:
    latest: Dict[int, Dict[str, Any]] = {}
    for record in records:
        if record.get("job_id") is None:
            continue
        latest[int(record["job_id"])] = dict(record)
    return latest


def save_label(path: Path, record: Mapping[str, Any]) -> None:
    """Replace any earlier review for the job and rewrite the JSONL file."""
    records = read_jsonl(path)
    kept = [
        item for item in records if int(item.get("job_id", -1)) != int(record["job_id"])
    ]
    kept.append(dict(record))
    write_jsonl(path, kept)


def _preview(text: str | None, limit: int = DESCRIPTION_PREVIEW) -> str:
    if not text:
        return "(no description)"
    compact = text.strip()
    if len(compact) <= limit:
        return compact
    return compact[:limit] + "\n... [truncated]"


def _predicted(predictions: Mapping[str, Any], name: str) -> str | None:
    entity = predictions.get(name)
    return entity.get("value") if entity else None


def _evidence_preview(
    document: Mapping[str, Any], entity: Mapping[str, Any] | None
) -> str:
    if not isinstance(entity, Mapping):
        return ""
    snippet = ""
    field = entity.get("field")
    start, end = entity.get("start"), entity.get("end")
    if (
        field in ("title", "description")
        and isinstance(start, int)
        and isinstance(end, int)
        and not isinstance(start, bool)
        and not isinstance(end, bool)
        and 0 <= start < end
    ):
        text = document.get(field) or ""
        if end <= len(text):
            snippet = text[start:end]
    if not snippet:
        snippet = str(entity.get("evidence") or "")
    compact = " ".join(snippet.split())
    if len(compact) > 160:
        compact = compact[:157] + "..."
    return compact


def _value_key(value: Any) -> str:
    if not value:
        return ""
    return " ".join(str(value).split()).casefold()


def _echo_queue_context(
    document: Mapping[str, Any],
    row: Mapping[str, Any],
    prediction: Mapping[str, Any],
    echo: Callable[[str], None],
) -> None:
    issues = ", ".join(
        f"{issue.get('field')} {issue.get('type')}" for issue in row.get("issues") or []
    )
    echo(
        f"Queue: {row.get('status')} priority={row.get('priority')} "
        f"issues={issues or 'none'}"
    )
    fields = row.get("fields") or {}
    for field in ("organization", "location"):
        entity = prediction.get(field)
        evidence = _evidence_preview(document, entity)
        if evidence:
            source = (entity or {}).get("field") or "-"
            echo(f"  {field} evidence ({source}): {evidence}")
        reference = ((fields.get(field) or {}).get("reference") or {}).get("value")
        current = _predicted(prediction, field)
        if reference and _value_key(reference) != _value_key(current):
            echo(f"  {field} reference: {reference}")


def run_annotation_session(
    documents: Sequence[Mapping[str, Any]],
    existing_labels: Mapping[int, Mapping[str, Any]],
    predictions: Mapping[int, Mapping[str, Any]],
    path: Path,
    *,
    annotator: str,
    prompt: Callable[[str], str] = input,
    echo: Callable[[str], None] = print,
    queue: Mapping[int, Mapping[str, Any]] | None = None,
) -> Dict[str, int]:
    """Walk unlabelled benchmark docs; persist each review immediately."""
    reviewed = accepted = edited = marked_none = 0
    for index, document in enumerate(documents, start=1):
        job_id = int(document["job_id"])
        if job_id in existing_labels:
            continue
        prediction = predictions.get(job_id) or {}
        company = _predicted(prediction, "organization")
        place = _predicted(prediction, "location")
        echo("")
        echo(
            f"[{index}/{len(documents)}] job {job_id} "
            f"source={document.get('source')} shape={document.get('title_shape')}"
        )
        echo(f"Title: {document.get('title') or '(none)'}")
        echo(_preview(document.get("description")))
        echo(f"Predicted employer: {company or '-'}")
        echo(f"Predicted location: {place or '-'}")
        queue_row = (queue or {}).get(job_id)
        if queue_row:
            _echo_queue_context(document, queue_row, prediction, echo)
        while True:
            try:
                action = (
                    prompt("Action [a]ccept [e]dit [n]o-entity [s]kip [q]uit: ")
                    .strip()
                    .lower()
                )
            except EOFError:
                action = "q"
            if action in REVIEW_ACTIONS:
                break
            echo("Enter one of a, e, n, s, q.")
        if action == "q":
            break
        if action == "s":
            continue

        if action == "a":
            organization, location = company, place
            accepted += 1
            prefilled = True
        elif action == "n":
            organization, location = None, None
            marked_none += 1
            prefilled = False
        else:
            try:
                employer_input = prompt(f"Employer [{company or '-'}]: ").strip()
                location_input = prompt(f"Location [{place or '-'}]: ").strip()
            except EOFError:
                break
            organization = company if not employer_input else employer_input
            location = place if not location_input else location_input
            organization = None if organization == "-" else organization
            location = None if location == "-" else location
            edited += 1
            prefilled = False

        record = build_label(
            job_id,
            document.get("title"),
            document.get("description"),
            organization,
            location,
            annotator=annotator,
            text_hash=document.get("text_sha256") or "",
            prefilled=prefilled,
        )
        save_label(path, record)
        existing_labels[job_id] = record  # type: ignore[index]
        reviewed += 1

    echo("")
    echo(
        f"Saved {reviewed} review(s): {accepted} accepted, {edited} edited, "
        f"{marked_none} marked no-entity. File: {path}"
    )
    return {
        "reviewed": reviewed,
        "accepted": accepted,
        "edited": edited,
        "no_entity": marked_none,
    }
