"""Predictions from the production extractor, shared with the live pipeline."""

from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Sequence

from ..normalization.company_ner import ner_available
from ..normalization.entities import extract_job_entities

MODEL_VERSION = "aud26-rules+known-org+spacy-en_core_web_sm"


def _entity(entity: Mapping[str, Any] | None) -> Dict[str, Any] | None:
    if not entity or not entity.get("value"):
        return None
    return {
        "value": entity["value"],
        "field": entity.get("field"),
        "start": entity.get("start"),
        "end": entity.get("end"),
        "confidence": entity.get("confidence"),
        "source": entity.get("source"),
    }


def predict_document(
    title: str | None,
    description: str | None,
    *,
    known_orgs: Sequence[str] = (),
) -> Dict[str, Any]:
    company, place = extract_job_entities(title, description, known_orgs=known_orgs)
    return {
        "organization": _entity(company),
        "location": _entity(place),
    }


def predict_benchmark(
    documents: Iterable[Mapping[str, Any]],
    *,
    known_orgs: Sequence[str] = (),
) -> list[Dict[str, Any]]:
    version = MODEL_VERSION if ner_available() else MODEL_VERSION + " (spacy off)"
    predictions = []
    for document in documents:
        predictions.append(
            {
                "job_id": int(document["job_id"]),
                "model_version": version,
                "text_sha256": document.get("text_sha256"),
                **predict_document(
                    document.get("title"),
                    document.get("description"),
                    known_orgs=known_orgs,
                ),
            }
        )
    return predictions
