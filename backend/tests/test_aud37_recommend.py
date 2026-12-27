"""AUD-37: recommendations use open, recent postings and two-period trends."""

from datetime import datetime, timedelta

from app.db.models import JobPost, JobSkill, Skill
from app.services import recommend
from app.services.recommend import (
    get_skills_for_role,
    get_trending_transitions,
    is_realistic_transition,
)

NOW = datetime.utcnow()


def _job(db, i, title, *, active=True, days_ago=5, skill=None):
    job = JobPost(
        source="test",
        url=f"https://example.test/rec/{i}",
        title_raw=title,
        first_seen=NOW - timedelta(days=days_ago),
        last_seen=NOW,
        is_active=active,
    )
    db.add(job)
    db.flush()
    if skill is not None:
        db.add(JobSkill(job_post_id=job.id, skill_id=skill.id, confidence=0.9))
    return job


def test_realistic_gate_uses_overlap_or_open_demand_only():
    assert is_realistic_transition(0.0, 0) is False
    assert is_realistic_transition(31.0, 0) is True
    assert is_realistic_transition(0.0, 6) is True


def test_closed_and_stale_postings_do_not_feed_skills(db_session_factory):
    db = db_session_factory()
    open_skill = Skill(name="Excel", aliases={})
    closed_skill = Skill(name="COBOL", aliases={})
    db.add_all([open_skill, closed_skill])
    db.flush()
    _job(db, 1, "Data Analyst", skill=open_skill)
    _job(db, 2, "Data Analyst", active=False, skill=closed_skill)
    _job(db, 3, "Data Analyst", days_ago=400, skill=closed_skill)
    db.commit()

    names = [name for name, _ in get_skills_for_role(db, "Data Analyst")]
    db.close()

    assert names == ["Excel"]


def test_trend_needs_two_sufficient_periods_and_growth(db_session_factory):
    db = db_session_factory()
    # Grew 3 -> 12: prior period too small to call a trend.
    for i in range(3):
        _job(db, f"thin-prior-{i}", "Thin Role", days_ago=40)
    for i in range(12):
        _job(db, f"thin-now-{i}", "Thin Role", days_ago=5)
    # Flat 8 -> 8: no growth.
    for i in range(8):
        _job(db, f"flat-prior-{i}", "Flat Role", days_ago=40)
        _job(db, f"flat-now-{i}", "Flat Role", days_ago=5)
    # Grew 6 -> 15: qualifies.
    for i in range(6):
        _job(db, f"grow-prior-{i}", "Growing Role", days_ago=40)
    for i in range(15):
        _job(db, f"grow-now-{i}", "Growing Role", days_ago=5)
    db.commit()

    trends = get_trending_transitions(db, days=30)
    db.close()

    roles = [item["role"].lower() for item in trends]
    assert "growing role" in roles
    assert "thin role" not in roles
    assert "flat role" not in roles
    growing = next(item for item in trends if item["role"].lower() == "growing role")
    assert growing["previous_postings"] == 6
    assert growing["recent_postings"] == 15
    assert growing["growth_pct"] == 150.0


def test_target_embeddings_are_cached_per_text(monkeypatch):
    calls = []

    def fake_embed(text):
        calls.append(text)
        return [1.0, 0.0]

    recommend._cached_passage.cache_clear()
    monkeypatch.setattr(recommend, "embed_passage", fake_embed)
    monkeypatch.setattr(recommend, "is_hash_fallback_active", lambda: False)
    for _ in range(3):
        recommend._passage_vector("finance Accountant")

    assert calls == ["finance Accountant"]
    recommend._cached_passage.cache_clear()


def test_weekly_insights_guard_small_samples(db_session_factory):
    from app.services.lmi import get_weekly_insights

    db = db_session_factory()
    _job(db, "lmi-solo", "Solo Role")
    db.add(
        JobPost(
            source="test",
            url="https://example.test/rec/lmi-usd",
            title_raw="Usd Role",
            first_seen=NOW - timedelta(days=2),
            last_seen=NOW,
            is_active=True,
            salary_min=9000.0,
            salary_max=9000.0,
            currency="USD",
        )
    )
    db.commit()

    result = get_weekly_insights(db)
    db.close()

    assert result["week_over_week_change"] is None
    assert result["week_over_week_status"] == "insufficient_data"
    assert result["median_salary"] is None


def test_weekly_median_excludes_other_currencies(db_session_factory):
    from app.services.lmi import get_weekly_insights

    db = db_session_factory()
    for i, (smin, currency) in enumerate(
        [(50000, "KES"), (60000, "KES"), (70000, "KES"), (900000, "USD")]
    ):
        db.add(
            JobPost(
                source="test",
                url=f"https://example.test/rec/cur-{i}",
                title_raw=f"Cur Role {i}",
                first_seen=NOW - timedelta(days=1),
                last_seen=NOW,
                is_active=True,
                salary_min=smin,
                salary_max=smin,
                currency=currency,
            )
        )
    db.commit()

    result = get_weekly_insights(db)
    db.close()

    assert result["median_salary"] == 60000
