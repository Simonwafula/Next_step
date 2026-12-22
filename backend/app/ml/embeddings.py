import hashlib
import logging
import os
from functools import lru_cache

import numpy as np

from .model_registry import (
    CANONICAL_EMBEDDING_DIM,
    CANONICAL_EMBEDDING_MODEL_HF,
    set_hash_fallback_active,
)

logger = logging.getLogger(__name__)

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


def generate_embeddings(texts: list[str]) -> list[list[float]]:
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
            logger.warning(f"Batch encoding failed: {e}")

    # Fallback to hash-based
    return [embed_text(t) for t in texts]


def update_embeddings_model(db=None) -> dict:
    """Placeholder for updating embedding model; no-op for now.

    Returns a simple dict indicating success to satisfy callers in workflows.
    """
    return {"success": True, "message": "no-op in test environment"}


# ---------------------------------------------------------------------------
# Incremental embedding refresh (T-601c)
# ---------------------------------------------------------------------------

from .model_registry import CANONICAL_EMBEDDING_MODEL_SHORT as _DEFAULT_MODEL_NAME  # noqa: E402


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
    model_name: str = _DEFAULT_MODEL_NAME,
) -> dict:
    """Generate embeddings for jobs that don't yet have one for *model_name*.

    Queries ``JobPost`` rows whose id is not present in ``JobEmbedding``
    for the given model, generates vectors in batches, and persists them.

    Returns a summary dict suitable for ProcessingLog, including the
    post-run canonical embedding coverage (logged on every run, even when
    there was nothing pending).
    """
    from sqlalchemy import func, select

    from ..db.models import JobEmbedding, JobPost

    embedded_sq = (
        select(JobEmbedding.job_id)
        .where(JobEmbedding.model_name == model_name)
        .correlate(None)
        .scalar_subquery()
    )
    pending_q = (
        select(JobPost.id, JobPost.description_raw)
        .where(JobPost.description_raw.is_not(None))
        .where(JobPost.id.not_in(embedded_sq))
        .order_by(JobPost.id)
    )
    total_pending = int(
        db.execute(select(func.count()).select_from(pending_q.subquery())).scalar() or 0
    )

    if total_pending == 0:
        coverage = _embedding_coverage(db, model_name)
        processed = 0
        _log_embedding_coverage(
            coverage, processed=processed, total_pending=total_pending
        )
        summary = {
            "status": "success",
            "processed": processed,
            "total_pending": total_pending,
            "model": model_name,
            "coverage": coverage,
            "total_jobs": coverage["total_jobs"],
            "embedded_jobs": coverage["embedded_jobs"],
            "coverage_pct": coverage["coverage_pct"],
        }
        logger.info("Incremental embeddings: nothing to process.")
        return summary

    if batch_size <= 0:
        raise ValueError("batch_size must be > 0")

    processed = 0
    while True:
        # Don't use OFFSET-based pagination here: the pending set shrinks as we
        # insert new JobEmbedding rows, which would cause us to skip items.
        rows = db.execute(pending_q.limit(batch_size)).all()
        if not rows:
            break

        ids = [r[0] for r in rows]
        texts = [r[1] or "" for r in rows]

        vectors = generate_embeddings(texts)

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
        "model": model_name,
        "coverage": coverage,
        "total_jobs": coverage["total_jobs"],
        "embedded_jobs": coverage["embedded_jobs"],
        "coverage_pct": coverage["coverage_pct"],
    }
    logger.info("Incremental embeddings complete: %s", summary)
    return summary
