"""DS-01: every embedding call must use the e5 instruction prefix.

e5 models expect "query: " on search text and "passage: " on document text.
Mixing prefixed and unprefixed text weakens the similarity scores.
"""

import math
from types import SimpleNamespace

from app.ml import embeddings
from app.services import ai_service as ai_service_module
from app.services.search import search_jobs


def test_prefix_helpers_add_the_expected_prefix():
    assert embeddings.query_text("Data Analyst") == "query: Data Analyst"
    assert embeddings.passage_text("We need a nurse") == "passage: We need a nurse"
    assert embeddings.query_text("  nurse  ") == "query: nurse"
    assert embeddings.query_text(None) == "query: "
    assert embeddings.passage_text("") == "passage: "


def test_embed_query_prefixes_text(monkeypatch):
    seen = []

    def fake_embed_text(text):
        seen.append(text)
        return [0.0, 1.0]

    monkeypatch.setattr(embeddings, "embed_text", fake_embed_text)

    assert embeddings.embed_query("accountant") == [0.0, 1.0]
    assert seen == ["query: accountant"]


def test_embed_passages_prefixes_every_text(monkeypatch):
    seen = []

    def fake_generate(texts):
        seen.extend(texts)
        return [[0.0] for _ in texts]

    monkeypatch.setattr(embeddings, "generate_embeddings", fake_generate)

    assert embeddings.embed_passages(["alpha", "beta"]) == [[0.0], [0.0]]
    assert seen == ["passage: alpha", "passage: beta"]


def test_search_embeds_query_with_prefix(db_session_factory, monkeypatch):
    seen = []

    def fake_embed_text(text):
        seen.append(text)
        return [0.0] * embeddings.CANONICAL_EMBEDDING_DIM

    monkeypatch.setattr(embeddings, "embed_text", fake_embed_text)
    monkeypatch.setattr("app.services.search.is_hash_fallback_active", lambda: False)

    db = db_session_factory()
    try:
        search_jobs(db, q="data analyst")
    finally:
        db.close()

    assert seen == ["query: data analyst"]


def test_job_embedding_uses_passage_prefix(monkeypatch):
    seen = []

    def fake_embed_text(text):
        seen.append(text)
        return [0.0] * embeddings.CANONICAL_EMBEDDING_DIM

    monkeypatch.setattr(embeddings, "embed_text", fake_embed_text)
    monkeypatch.setattr(
        ai_service_module.AIService,
        "_get_embedding_model",
        lambda self: "internal_hash_embedder",
    )

    service = ai_service_module.AIService()
    job = SimpleNamespace(
        title_raw="Nurse",
        description_raw="Provide patient care.",
        requirements_raw="Diploma in nursing.",
    )
    vector = service.generate_job_embedding(job)

    assert len(vector) == embeddings.CANONICAL_EMBEDDING_DIM
    assert len(seen) == 1
    assert seen[0].startswith("passage: Nurse")
    assert "Provide patient care." in seen[0]


def test_force_rebuild_replaces_vectors_once(db_session_factory, monkeypatch):
    from sqlalchemy import func, select

    from app.db.models import JobEmbedding, JobPost

    monkeypatch.setenv("NEXTSTEP_DISABLE_TRANSFORMERS", "1")
    db = db_session_factory()
    try:
        for index in (1, 2):
            db.add(
                JobPost(
                    title_raw=f"Role {index}",
                    url=f"https://example.test/{index}",
                    description_raw="Some duties.",
                    source="test",
                )
            )
        db.commit()

        first = embeddings.run_incremental_embeddings(db, batch_size=1)
        rebuilt = embeddings.run_incremental_embeddings(db, batch_size=1, force=True)
        count = db.execute(select(func.count()).select_from(JobEmbedding)).scalar()
    finally:
        db.close()

    assert first["processed"] == 2
    assert rebuilt["processed"] == 2
    assert rebuilt["replaced"] == 2
    assert count == 2


def test_query_and_passage_vectors_line_up(monkeypatch):
    """Both sides must treat the text the same way, or similarity drops."""

    def fake_embed_text(text):
        body = text.split(": ", 1)[-1].lower()
        # Tiny semantic stand-in: one axis per known word.
        return [
            1.0 if "nurse" in body else 0.0,
            1.0 if "driver" in body else 0.0,
        ]

    monkeypatch.setattr(embeddings, "embed_text", fake_embed_text)
    monkeypatch.setattr(
        embeddings,
        "generate_embeddings",
        lambda texts: [fake_embed_text(t) for t in texts],
    )

    query = embeddings.embed_query("nurse")
    nurse_job = embeddings.embed_passages(["staff nurse wanted"])[0]
    driver_job = embeddings.embed_passages(["driver wanted"])[0]

    def cos(a, b):
        return sum(x * y for x, y in zip(a, b)) / (
            math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0
        )

    assert cos(query, nurse_job) > cos(query, driver_job)


def test_job_embedding_degraded_returns_none_on_model_failure(monkeypatch):
    """A hard embedding failure must surface as None, not a silent zero vector."""

    def boom(self):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(
        ai_service_module.AIService, "_get_embedding_model", boom
    )

    service = ai_service_module.AIService()
    job = SimpleNamespace(
        title_raw="Nurse", description_raw="Provide patient care.", requirements_raw=""
    )
    assert service.generate_job_embedding(job) is None


def test_query_embedding_degraded_returns_none_on_model_failure(monkeypatch):
    """A hard embedding failure must surface as None, not a silent zero vector."""

    def boom(self):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(
        ai_service_module.AIService, "_get_embedding_model", boom
    )

    service = ai_service_module.AIService()
    assert service.generate_query_embedding("data analyst") is None


def test_calculate_job_match_score_degraded_on_error(monkeypatch):
    """A calculation failure must return degraded=True instead of a neutral score."""

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(
        ai_service_module.AIService, "_match_experience_level", boom
    )

    service = ai_service_module.AIService()
    profile = SimpleNamespace(
        skills={},
        preferred_locations=["Nairobi"],
        experience_level="mid",
        salary_expectations=None,
        current_role=None,
        career_goals=None,
        education=None,
    )
    job = SimpleNamespace(
        title_raw="Data Analyst",
        description_raw="Analyze data.",
        requirements_raw="SQL.",
        seniority="mid",
        salary_min=None,
        salary_max=None,
    )
    scores = service.calculate_job_match_score(
        profile, job, user_keywords=["sql"]
    )
    assert scores["degraded"] is True
    assert scores["fit_score"] == 0.0
    assert scores["error"]
