"""Tests for incremental dedup and embeddings refresh (T-601c)."""

import json

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import JobDedupeMap, JobEmbedding, JobPost
from app.ml.embeddings import _insert_embeddings, run_incremental_embeddings
from app.normalization.dedupe import run_incremental_dedup


def _add_job(db, job_id_hint, text, source="test"):
    """Helper to insert a JobPost with a description."""
    job = JobPost(
        source=source,
        url=f"https://example.com/job/{job_id_hint}",
        url_hash=f"hash-{job_id_hint}",
        title_raw=f"Job {job_id_hint}",
        description_raw=text,
    )
    db.add(job)
    db.flush()
    return job


# ---------------------------------------------------------------------------
# Incremental Dedup
# ---------------------------------------------------------------------------


class TestIncrementalDedup:
    def test_no_jobs_returns_zero(self, db_session_factory):
        db = db_session_factory()
        result = run_incremental_dedup(db)
        assert result["status"] == "success"
        assert result["processed"] == 0
        assert result["duplicates_found"] == 0
        db.close()

    def test_new_unique_jobs_get_self_mapped(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "Build scalable microservices with Python and FastAPI")
        _add_job(db, 2, "Design marketing campaigns for consumer products")
        db.commit()

        result = run_incremental_dedup(db)
        assert result["processed"] == 2

        maps = db.query(JobDedupeMap).all()
        assert len(maps) == 2
        # Unique jobs map to themselves
        for m in maps:
            assert m.job_id == m.canonical_job_id
            assert m.similarity_score == 1.0
        db.close()

    def test_duplicate_detected(self, db_session_factory):
        db = db_session_factory()
        text = "We are looking for a senior software engineer to build REST APIs using Python Flask. Must have 5 years experience with cloud infrastructure."
        _add_job(db, 1, text)
        _add_job(db, 2, text)  # exact duplicate
        db.commit()

        result = run_incremental_dedup(db)
        assert result["processed"] == 2
        assert result["duplicates_found"] >= 1

        # One of them should point to the other
        dupe_maps = (
            db.query(JobDedupeMap)
            .filter(JobDedupeMap.job_id != JobDedupeMap.canonical_job_id)
            .all()
        )
        assert len(dupe_maps) >= 1
        db.close()

    def test_incremental_skips_already_processed(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "Unique job about data science and machine learning")
        db.commit()

        # First run processes the job
        result1 = run_incremental_dedup(db)
        assert result1["processed"] == 1

        # Second run finds nothing new
        result2 = run_incremental_dedup(db)
        assert result2["processed"] == 0
        db.close()

    def test_incremental_processes_only_new(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "Frontend developer React TypeScript position")
        db.commit()
        run_incremental_dedup(db)

        # Add a new job
        _add_job(db, 2, "Backend developer Python Django position")
        db.commit()

        result = run_incremental_dedup(db)
        assert result["processed"] == 1
        assert result["baseline_size"] == 1
        db.close()

    def test_1000_new_jobs_with_batch_200_process_all_once(self, db_session_factory):
        """PIPE-02: keyset batching must not skip jobs as the pending set shrinks."""
        db = db_session_factory()
        for i in range(1000):
            _add_job(
                db,
                i,
                f"vacancy{i} role{i} task{i} duty{i} skill{i} place{i} "
                f"team{i} county{i * 7} grade{i * 13}",
            )
        db.commit()

        result = run_incremental_dedup(db, batch_size=200)
        assert result["processed"] == 1000
        assert db.query(JobDedupeMap).count() == 1000

        rerun = run_incremental_dedup(db, batch_size=200)
        assert rerun["processed"] == 0
        assert rerun["duplicates_found"] == 0
        db.close()

    def test_signatures_are_persisted_and_reused_across_runs(self, db_session_factory):
        db = db_session_factory()
        text = (
            "Senior accountant role preparing statutory returns, reconciling "
            "ledgers and supporting county audits with strong Excel skills."
        )
        _add_job(db, 1, text)
        db.commit()

        first = run_incremental_dedup(db)
        assert first["processed"] == 1
        assert first["baseline_signatures_computed"] == 0
        row = db.query(JobDedupeMap).filter_by(job_id=1).one()
        assert row.minhash_signature is not None
        assert len(row.minhash_signature) == 128 * 8
        saved = bytes(row.minhash_signature)

        # A later run loads the stored signature without re-hashing baseline text.
        _add_job(db, 2, text)
        db.commit()
        second = run_incremental_dedup(db)
        assert second["baseline_signatures_reused"] == 1
        assert second["baseline_signatures_computed"] == 0
        assert second["duplicates_found"] == 1
        row = db.query(JobDedupeMap).filter_by(job_id=1).one()
        assert bytes(row.minhash_signature) == saved
        duplicate = db.query(JobDedupeMap).filter_by(job_id=2).one()
        assert duplicate.canonical_job_id == 1
        assert duplicate.minhash_signature is not None
        db.close()

    def test_legacy_baseline_without_signature_is_backfilled(self, db_session_factory):
        db = db_session_factory()
        job = _add_job(db, 1, "Nurse position at county referral hospital")
        db.commit()
        db.add(
            JobDedupeMap(
                job_id=job.id,
                canonical_job_id=job.id,
                similarity_score=1.0,
                status="pending",
            )
        )
        db.commit()
        _add_job(db, 2, "Nurse position at county referral hospital")
        db.commit()

        result = run_incremental_dedup(db)
        assert result["baseline_signatures_computed"] == 1
        legacy = db.query(JobDedupeMap).filter_by(job_id=job.id).one()
        assert legacy.minhash_signature is not None
        assert result["duplicates_found"] == 1
        db.close()

    def test_baseline_limit_caps_lsh_history(self, db_session_factory):
        db = db_session_factory()
        text = "Warehouse supervisor managing stock, dispatch and safety checks."
        _add_job(db, 1, text)
        db.commit()
        run_incremental_dedup(db)

        _add_job(db, 2, text)
        db.commit()
        result = run_incremental_dedup(db, baseline_limit=0)
        assert result["processed"] == 1
        assert result["baseline_size"] == 1
        assert "baseline_size" in result
        db.close()


class TestDedupePolicyPIPE02:
    def test_auto_merge_merges_exact_and_keeps_near_duplicate_pending(
        self, db_session_factory
    ):
        db = db_session_factory()
        exact = (
            "Field officer role coordinating farmer training, input "
            "distribution, record keeping and monthly county reporting."
        )
        near = exact + " extra"
        _add_job(db, 1, exact)
        _add_job(db, 2, exact)
        _add_job(db, 3, exact + " unique tail one")
        _add_job(db, 4, near)
        db.commit()

        result = run_incremental_dedup(
            db,
            batch_size=2,
            duplicate_policy="auto_merge",
            auto_merge_threshold=1.0,
        )
        assert result["policy"] == "auto_merge"
        assert result["auto_merged"] >= 1

        maps = {row.job_id: row for row in db.query(JobDedupeMap).all()}
        assert maps[2].status == "merged"
        assert db.get(JobPost, 2).is_active is False
        # The near-duplicate pair is detected but below threshold -> pending.
        assert maps[4].canonical_job_id != 4
        assert maps[4].similarity_score < 1.0
        assert maps[4].status == "pending"
        assert db.get(JobPost, 4).is_active is True
        db.close()

    def test_auto_merge_resolves_existing_pending_rows(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "Driver job")
        _add_job(db, 2, "Driver job")
        db.commit()
        db.add_all(
            [
                JobDedupeMap(
                    job_id=1,
                    canonical_job_id=1,
                    similarity_score=1.0,
                    status="pending",
                ),
                JobDedupeMap(
                    job_id=2,
                    canonical_job_id=1,
                    similarity_score=1.0,
                    status="pending",
                ),
            ]
        )
        db.commit()

        flagged = run_incremental_dedup(db, duplicate_policy="flag")
        assert flagged["resolved_pending"] == 0
        assert db.get(JobDedupeMap, 2).status == "pending"

        resolved = run_incremental_dedup(db, duplicate_policy="auto_merge")
        assert resolved["processed"] == 0
        assert resolved["resolved_pending"] == 1
        entry = db.get(JobDedupeMap, 2)
        assert entry.status == "merged"
        assert entry.reviewed_at is not None
        assert db.get(JobPost, 2).is_active is False

        again = run_incremental_dedup(db, duplicate_policy="auto_merge")
        assert again["resolved_pending"] == 0
        db.close()

    def test_default_flag_policy_leaves_duplicates_pending(self, db_session_factory):
        db = db_session_factory()
        text = "Cashier role handling payments and daily reconciliation."
        _add_job(db, 1, text)
        _add_job(db, 2, text)
        db.commit()

        result = run_incremental_dedup(db, batch_size=1)
        assert result["policy"] == "flag"
        assert result["duplicates_found"] == 1
        assert db.get(JobDedupeMap, 2).status == "pending"
        assert db.get(JobPost, 2).is_active is True
        db.close()

    def test_invalid_policy_and_batch_size_are_rejected(self, db_session_factory):
        db = db_session_factory()
        with pytest.raises(ValueError):
            run_incremental_dedup(db, duplicate_policy="surprise")
        with pytest.raises(ValueError):
            run_incremental_dedup(db, batch_size=0)
        with pytest.raises(ValueError):
            run_incremental_dedup(db, auto_merge_threshold=1.5)
        db.close()

    def test_every_new_job_processed_across_batches(self, db_session_factory):
        """AUD-35: each committed batch shrinks the pending set, so an
        OFFSET-based loop skipped a batch after every commit."""
        db = db_session_factory()
        topics = ["nursing", "accounting", "welding", "teaching", "farming"]
        for i in range(7):
            _add_job(
                db,
                i,
                f"Vacancy {i}: {topics[i % 5]} role number {i} in county {i * 7}",
            )
        db.commit()

        result = run_incremental_dedup(db, batch_size=2)

        assert result["processed"] == 7
        assert db.query(JobDedupeMap).count() == 7
        assert run_incremental_dedup(db, batch_size=2)["processed"] == 0
        db.close()


# ---------------------------------------------------------------------------
# Incremental Embeddings
# ---------------------------------------------------------------------------


class TestIncrementalEmbeddings:
    def test_no_jobs_returns_zero(self, db_session_factory):
        db = db_session_factory()
        result = run_incremental_embeddings(db)
        assert result["status"] == "success"
        assert result["processed"] == 0
        db.close()

    def test_embeds_new_jobs(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "Software engineering role building APIs")
        _add_job(db, 2, "Marketing manager for growth team")
        db.commit()

        result = run_incremental_embeddings(db)
        assert result["processed"] == 2
        assert result["model"] == "e5-small-v2"

        embeddings = db.query(JobEmbedding).all()
        assert len(embeddings) == 2
        for emb in embeddings:
            assert emb.model_name == "e5-small-v2"
            vec = (
                json.loads(emb.vector_json)
                if isinstance(emb.vector_json, str)
                else emb.vector_json
            )
            assert isinstance(vec, list)
            assert len(vec) > 0
        db.close()

    def test_batching_does_not_skip_pending_rows(self, db_session_factory):
        db = db_session_factory()
        for i in range(1, 6):
            _add_job(db, i, f"Job {i} description about Python and data {i}")
        db.commit()

        result = run_incremental_embeddings(db, batch_size=2)
        assert result["processed"] == 5

        assert db.query(JobEmbedding).count() == 5
        db.close()

    def test_incremental_skips_already_embedded(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "Data analyst role with SQL and Python")
        db.commit()

        result1 = run_incremental_embeddings(db)
        assert result1["processed"] == 1

        result2 = run_incremental_embeddings(db)
        assert result2["processed"] == 0
        db.close()

    def test_incremental_processes_only_new(self, db_session_factory):
        db = db_session_factory()
        _add_job(db, 1, "DevOps engineer managing CI/CD pipelines")
        db.commit()
        run_incremental_embeddings(db)

        _add_job(db, 2, "Product manager for SaaS platform")
        db.commit()

        result = run_incremental_embeddings(db)
        assert result["processed"] == 1

        total_embeddings = db.query(JobEmbedding).count()
        assert total_embeddings == 2
        db.close()

    def test_skips_null_descriptions(self, db_session_factory):
        db = db_session_factory()
        job = JobPost(
            source="test",
            url="https://example.com/job/no-desc",
            url_hash="hash-no-desc",
            title_raw="No Description Job",
            description_raw=None,
        )
        db.add(job)
        db.commit()

        result = run_incremental_embeddings(db)
        assert result["processed"] == 0
        db.close()

    def test_duplicate_job_model_embedding_is_rejected(self, db_session_factory):
        db = db_session_factory()
        job = _add_job(db, 1, "Data analyst role with SQL and Python")
        db.commit()
        db.add(
            JobEmbedding(
                job_id=job.id,
                model_name="e5-small-v2",
                vector_json=[0.1, 0.2],
            )
        )
        db.commit()

        db.add(
            JobEmbedding(
                job_id=job.id,
                model_name="e5-small-v2",
                vector_json=[0.3, 0.4],
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        assert db.query(JobEmbedding).count() == 1
        db.close()

    def test_duplicate_embedding_insert_is_ignored(self, db_session_factory):
        db = db_session_factory()
        job = _add_job(db, 1, "Data analyst role with SQL and Python")
        db.commit()
        existing = JobEmbedding(
            job_id=job.id,
            model_name="e5-small-v2",
            vector_json=[0.1, 0.2],
        )
        db.add(existing)
        db.commit()

        _insert_embeddings(
            db,
            [
                {
                    "job_id": job.id,
                    "model_name": "e5-small-v2",
                    "vector_json": [0.9, 0.8],
                }
            ],
        )
        db.commit()
        rows = db.query(JobEmbedding).all()
        assert len(rows) == 1
        assert rows[0].id == existing.id
        db.close()
