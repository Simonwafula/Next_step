from __future__ import annotations

import logging
import os
import re
from datetime import date, datetime, UTC

import numpy as np
from datasketch import MinHash, MinHashLSH
from rapidfuzz import fuzz

from .companies import normalize_company_name

logger = logging.getLogger(__name__)

MINHASH_NUM_PERM = 128
DEFAULT_DEDUPE_POLICY = "flag"
AUTO_MERGE_POLICY = "auto_merge"
DEFAULT_AUTO_MERGE_THRESHOLD = 0.95

TITLE_PREFIX_PATTERNS = [
    r"^jobs?\s+at\s+",
    r"^vacancies\s+at\s+",
    r"^careers?\s+at\s+",
    r"^job opportunities\s+at\s+",
    r"^current opportunities\s+at\s+",
    r"^positions?\s+at\s+",
    r"^openings?\s+at\s+",
]


def normalize_title_key(title: str | None) -> str:
    if not title:
        return ""
    value = title.lower().strip()
    for pattern in TITLE_PREFIX_PATTERNS:
        value = re.sub(pattern, "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*\(.*?\)\s*$", "", value)
    value = re.sub(r"[^\w\s\-&+]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def normalize_company_key(company_name: str | None) -> str:
    return normalize_company_name(company_name or "").lower().strip()


def build_title_company_date_key(
    title: str | None,
    company_name: str | None,
    seen_at: datetime | date | None,
    url: str | None = None,
) -> str | None:
    title_key = normalize_title_key(title)
    company_key = normalize_company_key(company_name)
    if not title_key or not company_key or seen_at is None:
        return None
    # A day alone cannot distinguish two vacancies in the same role.
    if isinstance(seen_at, datetime):
        if seen_at.tzinfo:
            seen_at = seen_at.astimezone(UTC).replace(tzinfo=None)
    elif not url:
        return None
    return f"v2|{title_key}|{company_key}|{seen_at.isoformat()}|{url or ''}"


def get_shingles(text: str, k=5):
    """Generate k-shingles from text."""
    if not text:
        return set()
    text = re.sub(r"\s+", " ", text.lower().strip())
    return set(text[i : i + k] for i in range(len(text) - k + 1))


def create_minhash(text: str, num_perm=MINHASH_NUM_PERM):
    """Create a MinHash object from text shingles."""
    shingles = get_shingles(text)
    m = MinHash(num_perm=num_perm)
    for s in shingles:
        m.update(s.encode("utf8"))
    return m


def serialize_minhash(m: MinHash) -> bytes:
    """Encode MinHash permutations as little-endian uint64 bytes."""
    return np.asarray(m.hashvalues, dtype="<u8").tobytes()


def deserialize_minhash(blob: bytes, num_perm: int = MINHASH_NUM_PERM) -> MinHash:
    """Rebuild a MinHash object from persisted signature bytes."""
    expected = num_perm * 8
    if len(blob) != expected:
        raise ValueError(
            f"invalid MinHash signature: expected {expected} bytes, got {len(blob)}"
        )
    values = np.frombuffer(blob, dtype="<u8").astype(np.uint64, copy=True)
    return MinHash(num_perm=num_perm, hashvalues=values)


class Deduplicator:
    def __init__(self, threshold=0.8, num_perm=MINHASH_NUM_PERM):
        self.threshold = threshold
        self.num_perm = num_perm
        self.lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
        self.id_map = {}  # job_id -> minhash

    def add_minhash(self, job_id, m: MinHash):
        """Insert a precomputed MinHash into the LSH index."""
        self.lsh.insert(str(job_id), m)
        self.id_map[int(job_id)] = m

    def add_job(self, job_id, text):
        if not text:
            return None
        m = create_minhash(text, num_perm=self.num_perm)
        self.add_minhash(job_id, m)
        return m

    def find_duplicates(self, job_id, text=None, minhash: MinHash | None = None):
        """Find potential duplicates in the LSH index."""
        m = minhash
        if m is None:
            if not text:
                return []
            m = create_minhash(text, num_perm=self.num_perm)
        candidates = self.lsh.query(m)

        duplicates = []
        for cand_id in candidates:
            if cand_id == str(job_id):
                continue

            # Fuzzy validation
            # In a real scenario we'd fetch the candidate text
            # but for this module we assume it's external or pre-computed
            duplicates.append(
                {"job_id": int(cand_id), "score": self.id_map[int(cand_id)].jaccard(m)}
            )

        return sorted(duplicates, key=lambda x: x["score"], reverse=True)


def is_near_duplicate(text1: str, text2: str, threshold=0.9) -> bool:
    """Fuzzy string comparison for two job descriptions."""
    if not text1 or not text2:
        return False
    # Use token sort ratio for robustness against word ordering
    score = fuzz.token_sort_ratio(text1, text2) / 100.0
    return score >= threshold


# ---------------------------------------------------------------------------
# Incremental deduplication (T-601c, PIPE-02)
# ---------------------------------------------------------------------------


def resolve_dedupe_policy(duplicate_policy: str | None = None) -> str:
    """Resolve the duplicate-resolution policy (argument or env)."""
    raw = (
        duplicate_policy
        if duplicate_policy is not None
        else os.getenv("NEXTSTEP_DEDUPE_POLICY")
    )
    value = (raw or DEFAULT_DEDUPE_POLICY).strip().lower()
    if value in {"flag", "review", "pending"}:
        return DEFAULT_DEDUPE_POLICY
    if value in {"auto_merge", "merge", "collapse"}:
        return AUTO_MERGE_POLICY
    raise ValueError(
        "duplicate_policy must be 'flag' or 'auto_merge', got "
        f"{raw!r} (set NEXTSTEP_DEDUPE_POLICY)"
    )


def resolve_auto_merge_threshold(threshold: float | str | None = None) -> float:
    if threshold is None:
        raw = os.getenv("NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD")
        threshold = DEFAULT_AUTO_MERGE_THRESHOLD if raw in (None, "") else raw
    value = float(threshold)
    if not 0.0 <= value <= 1.0:
        raise ValueError(
            f"auto_merge_threshold must be between 0 and 1, got {threshold!r}"
        )
    return value


def resolve_baseline_limit(baseline_limit: int | str | None = None) -> int | None:
    if baseline_limit is None:
        raw = os.getenv("NEXTSTEP_DEDUPE_BASELINE_LIMIT")
        if raw in (None, ""):
            return None
        baseline_limit = raw
    if baseline_limit in (None, "", 0, "0"):
        return None
    value = int(baseline_limit)
    if value < 0:
        raise ValueError(
            f"baseline_limit must be >= 0 (0 = unbounded), got {baseline_limit!r}"
        )
    return value or None


def resolve_pending_duplicates(
    db,
    *,
    policy: str = DEFAULT_DEDUPE_POLICY,
    threshold: float = DEFAULT_AUTO_MERGE_THRESHOLD,
) -> int:
    """Apply an auto-merge policy to high-confidence pending duplicate rows.

    The default ``flag`` policy leaves rows ``pending`` for admin review. Under
    ``auto_merge``, pending duplicate pairs at or above *threshold* are marked
    ``merged`` and the duplicate job is deactivated; weaker candidates stay
    pending.
    """
    from sqlalchemy import select, update

    from ..db.models import JobDedupeMap, JobPost

    resolved_policy = resolve_dedupe_policy(policy)
    if resolved_policy != AUTO_MERGE_POLICY:
        return 0

    entries = (
        db.execute(
            select(JobDedupeMap)
            .where(JobDedupeMap.status == "pending")
            .where(JobDedupeMap.job_id != JobDedupeMap.canonical_job_id)
            .where(JobDedupeMap.similarity_score >= float(threshold))
            .order_by(JobDedupeMap.job_id)
        )
        .scalars()
        .all()
    )
    for entry in entries:
        entry.status = "merged"
        entry.reviewed_at = datetime.utcnow()
        db.execute(
            update(JobPost).where(JobPost.id == entry.job_id).values(is_active=False)
        )
    if entries:
        db.commit()
    return len(entries)


def run_incremental_dedup(
    db,
    batch_size: int = 500,
    *,
    duplicate_policy: str | None = None,
    auto_merge_threshold: float | None = None,
    baseline_limit: int | None = None,
) -> dict:
    """Find and record duplicates for jobs not yet in job_dedupe_map.

    Loads persisted MinHash signatures for the processed baseline (computing
    and storing any missing ones once), then processes new jobs in keyset
    batches ordered by ``JobPost.id``.  For each new job the best match (if
    any) is written to ``JobDedupeMap`` with its MinHash signature so later
    runs do not have to re-read or re-hash baseline descriptions.

    Duplicate resolution policy:
    - ``flag`` (default): duplicate pairs are recorded ``pending`` for admin
      review.
    - ``auto_merge``: duplicates at/above ``auto_merge_threshold`` (default
      0.95, env ``NEXTSTEP_DEDUPE_AUTO_MERGE_THRESHOLD``) are ``merged`` and
      the duplicate job is deactivated; weaker matches stay ``pending``. The
      policy also resolves eligible pre-existing ``pending`` rows.

    Returns a summary dict suitable for ProcessingLog.
    """
    from sqlalchemy import func, select, update

    from ..db.models import JobDedupeMap, JobPost, Organization

    if batch_size <= 0:
        raise ValueError("batch_size must be > 0")

    policy = resolve_dedupe_policy(duplicate_policy)
    threshold = resolve_auto_merge_threshold(auto_merge_threshold)
    limit = resolve_baseline_limit(baseline_limit)

    # IDs already processed
    already_done_sq = select(JobDedupeMap.job_id).correlate(None).scalar_subquery()
    max_new_id = db.execute(
        select(func.max(JobPost.id)).where(JobPost.id.not_in(already_done_sq))
    ).scalar()
    total_new = 0
    if max_new_id is not None:
        total_new = int(
            db.execute(
                select(func.count(JobPost.id)).where(
                    JobPost.id.not_in(already_done_sq),
                    JobPost.id <= max_new_id,
                )
            ).scalar()
            or 0
        )

    if total_new == 0:
        logger.info("Incremental dedup: nothing to process.")
        resolved_pending = resolve_pending_duplicates(
            db, policy=policy, threshold=threshold
        )
        return {
            "status": "success",
            "processed": 0,
            "duplicates_found": 0,
            "auto_merged": 0,
            "resolved_pending": resolved_pending,
            "baseline_size": 0,
            "baseline_signatures_reused": 0,
            "baseline_signatures_computed": 0,
            "policy": policy,
            "auto_merge_threshold": threshold,
        }

    new_jobs_q = (
        select(
            JobPost.id,
            JobPost.description_raw,
            JobPost.title_raw,
            JobPost.url,
            JobPost.first_seen,
            Organization.name,
        )
        .join(Organization, JobPost.org_id == Organization.id, isouter=True)
        .where(JobPost.id.not_in(already_done_sq))
        .order_by(JobPost.id)
    )

    # Build the LSH baseline and composite-key map from processed jobs.
    # Signatures are persisted in job_dedupe_map.minhash_signature; legacy
    # rows without one are hashed once and backfilled in place.
    dedup = Deduplicator(num_perm=MINHASH_NUM_PERM)
    seen_composite_keys: dict[str, int] = {}
    baseline_q = (
        select(
            JobPost.id,
            JobPost.title_raw,
            JobPost.url,
            JobPost.first_seen,
            Organization.name,
            JobDedupeMap.minhash_signature,
        )
        .join(JobDedupeMap, JobDedupeMap.job_id == JobPost.id)
        .join(Organization, JobPost.org_id == Organization.id, isouter=True)
        .order_by(JobPost.id.desc() if limit else JobPost.id)
    )
    if limit:
        baseline_q = baseline_q.limit(limit)
    baseline_rows = db.execute(baseline_q).all()
    if limit:
        baseline_rows = list(reversed(baseline_rows))

    signatures_reused = 0
    missing_signature_ids: list[int] = []
    for job_id, title_raw, url, first_seen, org_name, signature in baseline_rows:
        composite_key = build_title_company_date_key(
            title_raw, org_name, first_seen, url
        )
        if composite_key and composite_key not in seen_composite_keys:
            seen_composite_keys[composite_key] = job_id

        if signature:
            try:
                dedup.add_minhash(
                    job_id, deserialize_minhash(signature, MINHASH_NUM_PERM)
                )
                signatures_reused += 1
                continue
            except ValueError:
                pass
        missing_signature_ids.append(job_id)

    signatures_computed = 0
    for start in range(0, len(missing_signature_ids), 400):
        chunk = missing_signature_ids[start : start + 400]
        text_rows = db.execute(
            select(JobPost.id, JobPost.description_raw).where(JobPost.id.in_(chunk))
        ).all()
        for job_id, text in text_rows:
            if not text:
                continue
            m = create_minhash(text, num_perm=MINHASH_NUM_PERM)
            dedup.add_minhash(job_id, m)
            db.execute(
                update(JobDedupeMap)
                .where(JobDedupeMap.job_id == job_id)
                .values(minhash_signature=serialize_minhash(m))
            )
            signatures_computed += 1
    if signatures_computed:
        db.commit()
    if baseline_rows:
        logger.info(
            "Incremental dedup: loaded %d baseline jobs into LSH (%d signatures "
            "reused, %d computed).",
            len(baseline_rows),
            signatures_reused,
            signatures_computed,
        )

    processed = 0
    duplicates_found = 0
    auto_merged = 0
    # Keyset pagination on JobPost.id: commits insert dedupe rows which shrink
    # the pending set, so OFFSET would skip the next batch_size pending jobs.
    last_id = 0
    while True:
        rows = db.execute(
            new_jobs_q.where(
                JobPost.id > last_id,
                JobPost.id <= max_new_id,
            ).limit(batch_size)
        ).all()
        if not rows:
            break
        last_id = rows[-1][0]

        for job_id, text, title_raw, url, first_seen, org_name in rows:
            m = create_minhash(text, num_perm=MINHASH_NUM_PERM) if text else None
            signature = serialize_minhash(m) if m is not None else None
            composite_key = build_title_company_date_key(
                title_raw, org_name, first_seen, url
            )
            composite_match_id = (
                seen_composite_keys.get(composite_key) if composite_key else None
            )

            canonical_job_id = job_id
            similarity_score = 1.0
            if composite_match_id and composite_match_id != job_id:
                canonical_job_id = composite_match_id
            elif m is not None:
                matches = dedup.find_duplicates(job_id, minhash=m)
                if matches:
                    best = matches[0]
                    canonical_job_id = best["job_id"]
                    similarity_score = best["score"]

            status = "pending"
            if canonical_job_id != job_id:
                duplicates_found += 1
                if policy == AUTO_MERGE_POLICY and similarity_score >= threshold:
                    status = "merged"
                    auto_merged += 1

            db.add(
                JobDedupeMap(
                    job_id=job_id,
                    canonical_job_id=canonical_job_id,
                    similarity_score=similarity_score,
                    status=status,
                    minhash_signature=signature,
                )
            )
            if status == "merged":
                db.execute(
                    update(JobPost).where(JobPost.id == job_id).values(is_active=False)
                )

            if composite_key and composite_key not in seen_composite_keys:
                seen_composite_keys[composite_key] = job_id
            if m is not None:
                dedup.add_minhash(job_id, m)
            processed += 1

        db.commit()
        logger.info("Incremental dedup: %d / %d processed.", processed, total_new)

    resolved_pending = resolve_pending_duplicates(
        db, policy=policy, threshold=threshold
    )
    summary = {
        "status": "success",
        "processed": processed,
        "duplicates_found": duplicates_found,
        "auto_merged": auto_merged,
        "resolved_pending": resolved_pending,
        "baseline_size": len(baseline_rows),
        "baseline_signatures_reused": signatures_reused,
        "baseline_signatures_computed": signatures_computed,
        "policy": policy,
        "auto_merge_threshold": threshold,
    }
    logger.info("Incremental dedup complete: %s", summary)
    return summary
