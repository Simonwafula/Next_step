"""Frozen, stratified benchmark sampling for job entity extraction (AUD-26).

The manifest stores job ids, source, title and a text hash, never the full
description. Descriptions stay in the database; the hash detects drift so a
reviewed benchmark cannot silently point at changed text.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from sqlalchemy.orm import Session

from ..db.models import JobPost
from ..normalization.companies import extract_company_from_title
from ..normalization.company_ner import is_roundup_title

BENCHMARK_VERSION = "ner-benchmark-v1"
DEFAULT_SIZE = 150
DEFAULT_SEED = 20261210


class BenchmarkDriftError(RuntimeError):
    """Raised when a benchmark job's text no longer matches its hash."""


def text_sha256(title: str | None, description: str | None) -> str:
    payload = f"{title or ''}\x00{description or ''}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def title_shape(title: str | None) -> str:
    """Coarse title class used to keep the benchmark balanced."""
    if not title:
        return "plain"
    if extract_company_from_title(title):
        return "at_pattern"
    if is_roundup_title(title):
        return "roundup"
    return "plain"


def _allocate(
    groups: Mapping[tuple[str, str], Sequence[Any]], size: int
) -> Dict[Any, int]:
    total = sum(len(items) for items in groups.values())
    if total == 0:
        return {}
    target = min(size, total)
    raw = {key: target * len(items) / total for key, items in groups.items()}
    allocation = {
        key: min(len(groups[key]), max(1, math.floor(value)))
        for key, value in raw.items()
    }
    if sum(allocation.values()) > target:
        for key in sorted(allocation, key=lambda k: (-allocation[k], raw[k])):
            while sum(allocation.values()) > target and allocation[key] > 1:
                allocation[key] -= 1
            if sum(allocation.values()) <= target:
                break
    else:
        remainders = sorted(raw, key=lambda k: (-(raw[k] - math.floor(raw[k])), k))
        while sum(allocation.values()) < target:
            progressed = False
            for key in remainders:
                if allocation[key] < len(groups[key]):
                    allocation[key] += 1
                    progressed = True
                    if sum(allocation.values()) >= target:
                        break
            if not progressed:
                break
    return allocation


def sample_benchmark(
    db: Session,
    *,
    size: int = DEFAULT_SIZE,
    seed: int = DEFAULT_SEED,
) -> List[Dict[str, Any]]:
    """Return a deterministic, source- and shape-stratified manifest."""
    rows = (
        db.query(
            JobPost.id,
            JobPost.source,
            JobPost.title_raw,
            JobPost.description_raw,
            JobPost.first_seen,
        )
        .filter(JobPost.is_active.is_(True))
        .order_by(JobPost.id.asc())
        .all()
    )
    groups: Dict[tuple[str, str], List[Any]] = {}
    for row in rows:
        source = (row.source or "unknown").strip() or "unknown"
        groups.setdefault((source, title_shape(row.title_raw)), []).append(row)

    rng = random.Random(seed)
    allocation = _allocate(groups, size)
    sampled_at = datetime.now(timezone.utc).isoformat()
    manifest: List[Dict[str, Any]] = []
    for key in sorted(groups):
        source, shape = key
        pool = groups[key]
        take = allocation.get(key, 0)
        if not take:
            continue
        for row in rng.sample(pool, take):
            manifest.append(
                {
                    "job_id": int(row.id),
                    "source": source,
                    "title": row.title_raw,
                    "title_shape": shape,
                    "description_chars": len(row.description_raw or ""),
                    "text_sha256": text_sha256(row.title_raw, row.description_raw),
                    "first_seen": row.first_seen.isoformat()
                    if row.first_seen
                    else None,
                    "sampled_at": sampled_at,
                    "benchmark_version": BENCHMARK_VERSION,
                    "seed": seed,
                }
            )
    manifest.sort(
        key=lambda item: (item["source"], item["title_shape"], item["job_id"])
    )
    return manifest


def load_documents(
    db: Session,
    manifest: Iterable[Mapping[str, Any]],
    *,
    allow_drift: bool = False,
) -> List[Dict[str, Any]]:
    """Load benchmark texts from the database and verify their hashes."""
    records = list(manifest)
    ids = [int(item["job_id"]) for item in records if item.get("job_id") is not None]
    rows = (
        db.query(JobPost.id, JobPost.title_raw, JobPost.description_raw)
        .filter(JobPost.id.in_(ids))
        .all()
        if ids
        else []
    )
    by_id = {int(row.id): row for row in rows}
    documents: List[Dict[str, Any]] = []
    drifted: List[int] = []
    for item in records:
        job_id = int(item["job_id"])
        row = by_id.get(job_id)
        if row is None:
            drifted.append(job_id)
            continue
        digest = text_sha256(row.title_raw, row.description_raw)
        if item.get("text_sha256") and digest != item["text_sha256"]:
            drifted.append(job_id)
        documents.append(
            {
                **item,
                "title": row.title_raw,
                "description": row.description_raw,
                "text_sha256": digest,
            }
        )
    if drifted and not allow_drift:
        raise BenchmarkDriftError(
            "benchmark text changed or job missing for ids: "
            + ", ".join(str(job_id) for job_id in drifted[:10])
        )
    return documents


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    records = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def write_jsonl(path: Path, records: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    os.replace(temporary, path)
