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


def embed_query(text: str) -> list[float]:
    """Embed a search query with the e5 query prefix."""
    return embed_text(query_text(text))


def embed_passage(text: str) -> list[float]:
    """Embed one document with the e5 passage prefix."""
    return embed_text(passage_text(text))


def embed_passages(texts: list[str]) -> list[list[float]]:
    """Embed documents with the e5 passage prefix."""
    return generate_embeddings([passage_text(t) for t in texts])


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


def run_incremental_embeddings(
    db,
    batch_size: int = 100,
    model_name: str = _DEFAULT_MODEL_NAME,
    force: bool = False,
) -> dict:
    """Generate embeddings for jobs that don't yet have one for *model_name*.

    Queries ``JobPost`` rows whose id is not present in ``JobEmbedding``
    for the given model, generates vectors in batches, and persists them.

    DS-01: text goes through ``passage_text``, so the stored vectors match the
    prefixed query vectors used at search time. Existing vectors made without
    the prefix must be rebuilt: ``force=True`` deletes them for *model_name*
    first. Run it once after deploying the prefix change.

    Returns a summary dict suitable for ProcessingLog.
    """
    from sqlalchemy import delete, func, select

    from ..db.models import JobEmbedding, JobPost

    deleted = 0
    if force:
        deleted = int(
            db.execute(
                delete(JobEmbedding).where(JobEmbedding.model_name == model_name)
            ).rowcount
            or 0
        )
        db.commit()
        logger.info(
            "Force re-embed: deleted %d existing rows for %s", deleted, model_name
        )

    pending_q = (
        select(JobPost.id, JobPost.title_raw, JobPost.description_raw)
        .where(JobPost.description_raw.is_not(None))
        .order_by(JobPost.id)
    )
    if not force:
        embedded_sq = (
            select(JobEmbedding.job_id)
            .where(JobEmbedding.model_name == model_name)
            .correlate(None)
            .scalar_subquery()
        )
        pending_q = pending_q.where(JobPost.id.not_in(embedded_sq))

    total_pending = int(
        db.execute(select(func.count()).select_from(pending_q.subquery())).scalar() or 0
    )

    if total_pending == 0:
        logger.info("Incremental embeddings: nothing to process.")
        return {
            "status": "success",
            "processed": 0,
            "model": model_name,
            "replaced": deleted,
        }

    if batch_size <= 0:
        raise ValueError("batch_size must be > 0")

    processed = 0
    last_id = 0
    while True:
        # In incremental mode the pending set shrinks as we insert rows, so a
        # plain LIMIT works. In force mode every job stays pending, so page by
        # id to avoid looping over the same rows forever.
        run_q = pending_q
        if force:
            run_q = pending_q.where(JobPost.id > last_id)
        rows = db.execute(run_q.limit(batch_size)).all()
        if not rows:
            break

        ids = [r[0] for r in rows]
        last_id = ids[-1]
        texts = [f"{r[1] or ''} {r[2] or ''}".strip() for r in rows]

        vectors = embed_passages(texts)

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

    summary = {
        "status": "success",
        "processed": processed,
        "total_pending": total_pending,
        "model": model_name,
        "replaced": deleted,
    }
    logger.info("Incremental embeddings complete: %s", summary)
    return summary
