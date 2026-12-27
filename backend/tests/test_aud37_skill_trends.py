"""AUD-37: skill trends recompute only the recent window unless a full rebuild is asked."""

from datetime import datetime

from sqlalchemy import select

from app.db.models import (
    JobEntities,
    JobPost,
    SkillTrendsMonthly,
    TitleNorm,
)
from app.services.analytics import aggregate_skill_trends

NOW = datetime(2026, 12, 15)


def _seed(db):
    title_norm = TitleNorm(family="finance", canonical_title="Accountant", aliases={})
    db.add(title_norm)
    db.flush()
    for i, (first_seen, skills) in enumerate(
        [
            (datetime(2026, 4, 10), ["Excel"]),
            (datetime(2026, 12, 3), ["Excel", "SQL"]),
            (datetime(2026, 12, 5), ["SQL"]),
        ]
    ):
        job = JobPost(
            source="test",
            url=f"https://example.test/trend/{i}",
            title_raw=f"Accountant {i}",
            title_norm_id=title_norm.id,
            first_seen=first_seen,
            last_seen=first_seen,
            is_active=True,
        )
        db.add(job)
        db.flush()
        db.add(JobEntities(job_id=job.id, skills=[{"value": s} for s in skills]))
    db.commit()


def test_incremental_run_keeps_older_months_and_refreshes_window(db_session_factory):
    db = db_session_factory()
    _seed(db)
    db.add(
        SkillTrendsMonthly(
            skill="Legacy",
            title_norm="finance",
            month=datetime(2026, 4, 1),
            count=99,
            share=0.99,
        )
    )
    db.add(
        SkillTrendsMonthly(
            skill="Stale",
            title_norm="finance",
            month=datetime(2026, 12, 1),
            count=50,
            share=0.5,
        )
    )
    db.commit()

    result = aggregate_skill_trends(db, now=NOW, months_back=2)
    rows = db.execute(select(SkillTrendsMonthly)).scalars().all()
    db.close()

    assert result["window_start"] == "2026-10-01"
    by_key = {(r.skill, r.month.month): r for r in rows}
    assert ("Legacy", 4) in by_key and by_key[("Legacy", 4)].count == 99
    assert ("Stale", 12) not in by_key
    assert by_key[("Excel", 12)].count == 1
    assert by_key[("SQL", 12)].count == 2
    assert round(by_key[("SQL", 12)].share, 2) == 0.67


def test_full_rebuild_replaces_everything(db_session_factory):
    db = db_session_factory()
    _seed(db)
    db.add(
        SkillTrendsMonthly(
            skill="Legacy",
            title_norm="finance",
            month=datetime(2026, 4, 1),
            count=99,
            share=0.99,
        )
    )
    db.commit()

    result = aggregate_skill_trends(db, full=True, now=NOW)
    skills = {r.skill for r in db.execute(select(SkillTrendsMonthly)).scalars().all()}
    db.close()

    assert result["window_start"] is None
    assert "Legacy" not in skills
    assert {"Excel", "SQL"} <= skills
