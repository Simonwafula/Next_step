import hashlib
import logging
import os
from datetime import datetime
from functools import lru_cache

import numpy as np

from .model_registry import (
    CANONICAL_EMBEDDING_DIM,
    CANONICAL_EMBEDDING_MODEL_HF,
    CANONICAL_EMBEDDING_MODEL_SHORT,
    CANONICAL_EMBEDDING_MODEL_VERSION,
    LEGACY_EMBEDDING_MODEL_ALIASES,
    get_active_embedding_model,
    set_hash_fallback_active,
)

logger = logging.getLogger(__name__)

# DS-01: e5 models are trained with an instruction prefix. Documents need
# "passage: " and queries need "query: ". Vectors made without the prefix do
# not line up with vectors made with it, so every call must use these helpers.
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


def query_text(text: str) -> str:
    """Return search query text with the e5 query prefix."""
    return f"{QUERY_PREFIX}{(text or '').strip()}"


def passage_text(text: str) -> str:
    """Return document text with the e5 passage prefix."""
    return f"{PASSAGE_PREFIX}{(text or '').strip()}"


# Global model instances (lazy loaded)
_tokenizer = None
_transformer_model = None
_use_transformers = True


def _get_model():
    """Lazy load transformer model for embeddings."""
    global _tokenizer, _transformer_model, _use_transformers
    if _use_transformers and os.getenv("NEXTSTEP_DISABLE_TRANSFORMERS") == "1":
        _use_transformers = False
        set_hash_fallback_active(True)
    if _tokenizer is None and _use_transformers:
        try:
            from transformers import AutoTokenizer, AutoModel

            # T-DS-981: use canonical model name from registry
            model_name = CANONICAL_EMBEDDING_MODEL_HF
            _tokenizer = AutoTokenizer.from_pretrained(model_name)
            _transformer_model = AutoModel.from_pretrained(model_name)
            _transformer_model.eval()
            set_hash_fallback_active(False)
            logger.info("Loaded transformer model: %s", model_name)
        except Exception as e:
            logger.warning(
                "Failed to load transformer model: %s. Falling back to hash-based embeddings.",
                e,
            )
            _use_transformers = False
            set_hash_fallback_active(True)
    return _tokenizer, _transformer_model


def _hash_to_vec(text: str, dim: int) -> np.ndarray:
    """Fallback: Deterministic embedding using hash (not semantically meaningful)."""
    h = hashlib.sha256((text or "").encode("utf-8")).digest()
    needed = (dim + len(h) - 1) // len(h)
    buf = (h * needed)[:dim]
    arr = np.frombuffer(buf, dtype=np.uint8).astype(np.float32)
    arr = (arr - 127.5) / 127.5
    return arr


def _mean_pooling(model_output, attention_mask):
    """Mean pooling for transformer outputs."""
    import torch

    token_embeddings = model_output.last_hidden_state
    input_mask_expanded = (
        attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    )
    return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(
        input_mask_expanded.sum(1), min=1e-9
    )


@lru_cache(maxsize=1000)
def embed_text(text: str) -> list[float]:
    """Generate embedding for text using transformers or hash fallback."""
    if not text:
        text = ""

    tokenizer, model = _get_model()
    if tokenizer is not None and model is not None:
        try:
            import torch

            # Tokenize
            inputs = tokenizer(
                text, return_tensors="pt", padding=True, truncation=True, max_length=512
            )

            # Generate embeddings
            with torch.no_grad():
                outputs = model(**inputs)
                embeddings = _mean_pooling(outputs, inputs["attention_mask"])

                # Normalize embeddings
                embeddings = torch.nn.functional.normalize(embeddings, p=2, dim=1)

            return embeddings[0].tolist()
        except Exception as e:
            logger.warning(f"Transformer encoding failed: {e}")

    # Fallback to hash-based (T-DS-985: degraded mode, not semantically meaningful)
    dim = CANONICAL_EMBEDDING_DIM
    vec = _hash_to_vec(text, dim)
    return vec.tolist()


def generate_embeddings(
    texts: list[str], *, require_semantic: bool = False
) -> list[list[float]]:
    """Generate embeddings for a list of texts."""
    tokenizer, model = _get_model()
    if tokenizer is not None and model is not None:
        try:
            import torch

            # Tokenize batch
            inputs = tokenizer(
                texts,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512,
            )

            # Generate embeddings
            with torch.no_grad():
                outputs = model(**inputs)
                embeddings = _mean_pooling(outputs, inputs["attention_mask"])

                # Normalize embeddings
                embeddings = torch.nn.functional.normalize(embeddings, p=2, dim=1)

            return embeddings.tolist()
        except Exception as e:
            if require_semantic:
                raise RuntimeError("Semantic embedding batch failed") from e
            logger.warning(f"Batch encoding failed: {e}")

    if require_semantic:
        raise RuntimeError("Semantic embedding model unavailable")

    # Fallback to hash-based
    return [embed_text(t) for t in texts]


def embed_query(text: str) -> list[float]:
    """Embed a search query with the e5 query prefix."""
    return embed_text(query_text(text))


def embed_passage(text: str) -> list[float]:
    """Embed one document with the e5 passage prefix."""
    return embed_text(passage_text(text))


def embed_passages(
    texts: list[str], *, require_semantic: bool = False
) -> list[list[float]]:
    """Embed documents with the e5 passage prefix."""
    passages = [passage_text(t) for t in texts]
    if require_semantic:
        return generate_embeddings(passages, require_semantic=True)
    return generate_embeddings(passages)


def update_embeddings_model(db=None) -> dict:
    """Placeholder for updating embedding model; no-op for now.

    Returns a simple dict indicating success to satisfy callers in workflows.
    """
    return {"success": True, "message": "no-op in test environment"}


# ---------------------------------------------------------------------------
# Incremental embedding refresh (T-601c)
# ---------------------------------------------------------------------------


def _insert_embeddings(db, rows: list[dict]) -> None:
    """Insert embedding rows, ignoring duplicates already present.

    The unique ``(job_id, model_name)`` index makes concurrent refreshes safe:
    whichever worker commits first wins and the other becomes a no-op instead
    of failing the whole batch.
    """
    from ..db.models import JobEmbedding

    if not rows:
        return

    table = JobEmbedding.__table__
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        stmt = (
            pg_insert(table)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["job_id", "model_name"])
        )
        db.execute(stmt)
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        stmt = (
            sqlite_insert(table)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["job_id", "model_name"])
        )
        db.execute(stmt)
    else:
        for row in rows:
            db.add(JobEmbedding(**row))


def build_job_embedding_text(title: str | None, description: str | None) -> str:
    """Compose the embeddable text for a job from its title and description."""
    parts = [
        part.strip()
        for part in (title, description)
        if isinstance(part, str) and part.strip()
    ]
    return " ".join(parts)


def ensure_canonical_embedding_model(db):
    """Ensure the canonical embedding model is registered as the one active row."""
    from sqlalchemy import select

    from ..db.models import EmbeddingModel

    active = (
        db.execute(
            select(EmbeddingModel)
            .where(EmbeddingModel.is_active.is_(True))
            .order_by(EmbeddingModel.id)
        )
        .scalars()
        .first()
    )
    canonical = (
        db.execute(
            select(EmbeddingModel).where(
                EmbeddingModel.name == CANONICAL_EMBEDDING_MODEL_SHORT
            )
        )
        .scalars()
        .first()
    )
    now = datetime.utcnow()
    if canonical is None:
        if active is not None:
            active.is_active = False
            db.flush()
        canonical = EmbeddingModel(
            name=CANONICAL_EMBEDDING_MODEL_SHORT,
            version=CANONICAL_EMBEDDING_MODEL_VERSION,
            hf_model_id=CANONICAL_EMBEDDING_MODEL_HF,
            dimension=CANONICAL_EMBEDDING_DIM,
            is_active=True,
            notes=(
                "Canonical active embedding model (EMB-01). "
                "intfloat/e5-small-v2 via transformers; hash fallback is degraded."
            ),
            created_at=now,
            activated_at=now,
        )
        db.add(canonical)
        db.flush()
        return canonical

    if not canonical.is_active:
        if active is not None and active.id != canonical.id:
            active.is_active = False
            db.flush()
        canonical.is_active = True
        canonical.activated_at = now
        db.flush()
    return canonical


def _usable_active_jobs_query():
    from sqlalchemy import func, select

    from ..db.models import JobPost

    return select(JobPost.id).where(
        JobPost.is_active.is_(True),
        JobPost.description_raw.is_not(None),
        func.trim(JobPost.description_raw) != "",
    )


def embedding_coverage(db, model_name: str | None = None) -> dict:
    """Return canonical embedding coverage/counts for active jobs with usable text."""
    from sqlalchemy import distinct, func, select

    from ..db.models import JobEmbedding, JobPost

    metadata = get_active_embedding_model(db)
    active_model = model_name or metadata["name"]

    usable_sq = _usable_active_jobs_query().subquery()
    total_active_jobs = int(
        db.execute(
            select(func.count(JobPost.id)).where(JobPost.is_active.is_(True))
        ).scalar()
        or 0
    )
    usable_active_jobs = int(
        db.execute(select(func.count()).select_from(usable_sq)).scalar() or 0
    )
    embedded_usable = int(
        db.execute(
            select(func.count(distinct(JobEmbedding.job_id)))
            .select_from(JobEmbedding)
            .join(usable_sq, usable_sq.c.id == JobEmbedding.job_id)
            .where(JobEmbedding.model_name == active_model)
        ).scalar()
        or 0
    )
    total_model_rows = int(
        db.execute(
            select(func.count(JobEmbedding.id)).where(
                JobEmbedding.model_name == active_model
            )
        ).scalar()
        or 0
    )
    legacy_alias_rows = int(
        db.execute(
            select(func.count(JobEmbedding.id)).where(
                JobEmbedding.model_name.in_(LEGACY_EMBEDDING_MODEL_ALIASES)
            )
        ).scalar()
        or 0
    )
    rows_by_model = {
        str(name): int(count)
        for name, count in db.execute(
            select(JobEmbedding.model_name, func.count(JobEmbedding.id)).group_by(
                JobEmbedding.model_name
            )
        ).all()
    }
    missing_usable = max(usable_active_jobs - embedded_usable, 0)
    coverage_pct = (
        round((embedded_usable / usable_active_jobs) * 100.0, 2)
        if usable_active_jobs
        else 100.0
    )
    return {
        "model": {
            "name": active_model,
            "version": metadata.get("version"),
            "hf_model_id": metadata.get("hf_model_id"),
            "dimension": metadata.get("dimension"),
            "source": metadata.get("source"),
        },
        "total_active_jobs": total_active_jobs,
        "usable_active_jobs": usable_active_jobs,
        "embedded_usable_jobs": embedded_usable,
        "missing_usable_jobs": missing_usable,
        "model_rows_total": total_model_rows,
        "legacy_alias_rows": legacy_alias_rows,
        "rows_by_model": rows_by_model,
        "coverage_pct": coverage_pct,
    }


def backfill_canonical_embeddings(
    db,
    *,
    apply: bool = False,
    batch_size: int = 100,
    limit: int | None = None,
) -> dict:
    """Reconcile embedding identity and backfill active jobs under the canonical model.

    Dry-run by default: reports legacy alias rows and missing canonical
    embeddings without writing. With ``apply=True`` it ensures the canonical
    metadata row is active, removes legacy alias rows, and embeds pending active
    jobs (up to ``limit`` if provided) under the active model id.
    """
    from sqlalchemy import delete, func, select

    from ..db.models import JobEmbedding

    if batch_size <= 0:
        raise ValueError("batch_size must be > 0")
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")

    metadata = get_active_embedding_model(db)
    canonical_name = metadata["name"]
    before = embedding_coverage(db, canonical_name)

    legacy_rows_before = int(
        db.execute(
            select(func.count(JobEmbedding.id)).where(
                JobEmbedding.model_name.in_(LEGACY_EMBEDDING_MODEL_ALIASES)
            )
        ).scalar()
        or 0
    )
    legacy_job_ids = [
        int(job_id)
        for job_id in db.execute(
            select(JobEmbedding.job_id)
            .where(JobEmbedding.model_name.in_(LEGACY_EMBEDDING_MODEL_ALIASES))
            .distinct()
        )
        .scalars()
        .all()
    ]

    result: dict = {
        "status": "dry_run" if not apply else "success",
        "applied": bool(apply),
        "model": canonical_name,
        "model_version": metadata.get("version"),
        "batch_size": batch_size,
        "limit": limit,
        "legacy_alias_rows_found": legacy_rows_before,
        "legacy_alias_job_ids": legacy_job_ids,
        "legacy_alias_rows_deleted": 0,
        "processed": 0,
        "remaining_usable_missing": before["missing_usable_jobs"],
        "before": before,
        "after": before,
        "dry_run": not apply,
    }
    if not apply:
        return result

    ensure_canonical_embedding_model(db)
    if legacy_rows_before:
        deleted = db.execute(
            delete(JobEmbedding).where(
                JobEmbedding.model_name.in_(LEGACY_EMBEDDING_MODEL_ALIASES)
            )
        )
        result["legacy_alias_rows_deleted"] = int(deleted.rowcount or 0)
    db.commit()
    metadata = get_active_embedding_model(db)
    canonical_name = metadata["name"]

    embed_summary = run_incremental_embeddings(
        db,
        batch_size=batch_size,
        model_name=canonical_name,
        active_only=True,
        max_jobs=limit,
    )
    result["processed"] = int(embed_summary.get("processed", 0))
    result["remaining_usable_missing"] = int(embed_summary.get("remaining", 0))
    result["embed_summary"] = embed_summary
    result["model"] = canonical_name
    result["model_version"] = metadata.get("version")
    result["after"] = embedding_coverage(db, canonical_name)
    result["remaining_usable_missing"] = result["after"]["missing_usable_jobs"]
    result["coverage_pct"] = result["after"]["coverage_pct"]
    return result


def _embedding_coverage(db, model_name: str) -> dict:
    """Compute coverage of active jobs by embeddings for *model_name*."""
    from sqlalchemy import func, select

    from ..db.models import JobEmbedding, JobPost

    total_jobs = int(db.execute(select(func.count(JobPost.id))).scalar() or 0)
    jobs_with_text = int(
        db.execute(
            select(func.count(JobPost.id)).where(JobPost.description_raw.is_not(None))
        ).scalar()
        or 0
    )
    embedded_jobs = int(
        db.execute(
            select(func.count(func.distinct(JobEmbedding.job_id)))
            .select_from(JobEmbedding)
            .join(JobPost, JobPost.id == JobEmbedding.job_id)
            .where(JobEmbedding.model_name == model_name)
        ).scalar()
        or 0
    )
    coverage_pct = round((embedded_jobs / total_jobs) * 100.0, 1) if total_jobs else 0.0
    return {
        "model": model_name,
        "total_jobs": total_jobs,
        "embedded_jobs": embedded_jobs,
        "missing_jobs": max(total_jobs - embedded_jobs, 0),
        "jobs_with_text": jobs_with_text,
        "jobs_without_text": max(total_jobs - jobs_with_text, 0),
        "coverage_pct": coverage_pct,
    }


def _log_embedding_coverage(
    coverage: dict,
    *,
    processed: int,
    total_pending: int,
) -> None:
    logger.info(
        "Embedding coverage: model=%s covered=%d/%d (%.1f%%) "
        "missing=%d without_text=%d processed=%d pending_before=%d",
        coverage["model"],
        coverage["embedded_jobs"],
        coverage["total_jobs"],
        coverage["coverage_pct"],
        coverage["missing_jobs"],
        coverage["jobs_without_text"],
        processed,
        total_pending,
    )


def run_incremental_embeddings(
    db,
    batch_size: int = 100,
    model_name: str | None = None,
    force: bool = False,
    active_only: bool = True,
    max_jobs: int | None = None,
    require_semantic: bool = False,
) -> dict:
    """Generate embeddings for jobs that don't yet have one for *model_name*.

    Queries active ``JobPost`` rows with usable descriptions whose id is not
    present in ``JobEmbedding`` for the given canonical model, generates vectors
    in batches, and persists them.

    DS-01: text goes through ``passage_text``, so the stored vectors match the
    prefixed query vectors used at search time. Existing vectors made without
    the prefix must be rebuilt: ``force=True`` replaces them in batches for *model_name*. Run it once after deploying the prefix change.

    Returns a summary dict suitable for ProcessingLog.
    """
    from sqlalchemy import delete, func, select

    from ..db.models import JobEmbedding, JobPost

    if batch_size <= 0:
        raise ValueError("batch_size must be > 0")
    if max_jobs is not None and max_jobs <= 0:
        raise ValueError("max_jobs must be > 0")

    metadata = get_active_embedding_model(db)
    model_name = model_name or metadata["name"]

    embedded_sq = (
        select(JobEmbedding.job_id)
        .where(JobEmbedding.model_name == model_name)
        .correlate(None)
        .scalar_subquery()
    )
    pending_q = (
        select(
            JobPost.id,
            JobPost.title_raw,
            func.coalesce(JobPost.description_clean, JobPost.description_raw),
            JobPost.requirements_raw,
        )
        .where(JobPost.description_raw.is_not(None))
        .where(func.trim(JobPost.description_raw) != "")
        .order_by(JobPost.id)
    )
    if not force:
        pending_q = pending_q.where(JobPost.id.not_in(embedded_sq))
    if active_only:
        pending_q = pending_q.where(JobPost.is_active.is_(True))
    total_pending = int(
        db.execute(select(func.count()).select_from(pending_q.subquery())).scalar() or 0
    )

    deleted = 0
    last_id = None
    processed = 0
    while processed < total_pending and (max_jobs is None or processed < max_jobs):
        fetch_limit = batch_size
        if max_jobs is not None:
            fetch_limit = min(batch_size, max_jobs - processed)
            if fetch_limit <= 0:
                break
        # Don't use OFFSET-based pagination here: the pending set shrinks as we
        # insert new JobEmbedding rows, which would cause us to skip items.
        page = pending_q
        if last_id is not None:
            page = page.where(JobPost.id > last_id)
        rows = db.execute(page.limit(fetch_limit)).all()
        if not rows:
            break

        ids = [r[0] for r in rows]
        texts = [
            build_job_embedding_text(r[1], build_job_embedding_text(r[2], r[3]))
            for r in rows
        ]

        vectors = embed_passages(texts, require_semantic=require_semantic)
        if require_semantic:
            batch = np.asarray(vectors)
            if (
                batch.shape != (len(ids), CANONICAL_EMBEDDING_DIM)
                or not np.isfinite(batch).all()
                or not np.allclose(np.linalg.norm(batch, axis=1), 1, atol=1e-4)
            ):
                raise ValueError("Invalid semantic embedding batch")
        last_id = ids[-1]
        if force:
            deleted += db.execute(
                delete(JobEmbedding).where(
                    JobEmbedding.model_name == model_name, JobEmbedding.job_id.in_(ids)
                )
            ).rowcount

        _insert_embeddings(
            db,
            [
                {
                    "job_id": job_id,
                    "model_name": model_name,
                    # Store as a JSON array (list[float]) so consumers can use it
                    # directly without needing json.loads(...).
                    "vector_json": vec,
                }
                for job_id, vec in zip(ids, vectors)
            ],
        )

        db.commit()
        processed += len(ids)
        logger.info(
            "Incremental embeddings: %d / %d processed.", processed, total_pending
        )

    coverage = _embedding_coverage(db, model_name)
    _log_embedding_coverage(coverage, processed=processed, total_pending=total_pending)
    summary = {
        "status": "success",
        "processed": processed,
        "total_pending": total_pending,
        "coverage": coverage,
        "total_jobs": coverage["total_jobs"],
        "embedded_jobs": coverage["embedded_jobs"],
        "coverage_pct": coverage["coverage_pct"],
        "remaining": max(total_pending - processed, 0),
        "model": model_name,
        "replaced": deleted,
    }
    logger.info("Incremental embeddings complete: %s", summary)
    return summary
