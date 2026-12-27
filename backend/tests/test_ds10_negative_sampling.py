"""DS-10: Ranking trainer negatives must be clicked-but-not-applied jobs,
never every shown-but-never-clicked job. The trainer reports how negatives
were formed via RankingGroup.negatives_formed.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from app.db.models import UserAnalytics, JobPost, User
from app.services.ranking_trainer import _collect_fallback_group


def _make_user(db):
    user = User(
        uuid="user-neg",
        email="neg@test.local",
        hashed_password="hash",
        full_name="Neg User",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _make_jobs(db, n=5):
    jobs = []
    for i in range(n):
        job = JobPost(
            source="test",
            url=f"https://test.com/negjob/{i}",
            url_hash=f"neghash{i}",
            title_raw=f"Neg Engineer {i}",
            first_seen=datetime.utcnow() - timedelta(days=5),
            seniority="mid-level",
        )
        db.add(job)
        db.flush()
        jobs.append(job)
    return jobs


def _apply_event(user, job, session, when):
    return UserAnalytics(
        user_id=user.id,
        session_id=session,
        event_type="apply",
        event_data={"job_id": job.id},
        timestamp=when,
    )


def _click_event(user, job, session, when):
    return UserAnalytics(
        user_id=user.id,
        session_id=session,
        event_type="click",
        event_data={"job_id": job.id},
        timestamp=when,
    )


def test_fallback_uses_clicked_not_applied_as_negatives(db_session_factory):
    """Clicked-not-applied jobs are negatives; never-clicked jobs are not."""
    db = db_session_factory()
    user = _make_user(db)
    jobs = _make_jobs(db, 5)
    applied = jobs[0]  # positive
    clicked_not_applied = jobs[1]  # negative
    never_clicked = jobs[2]  # must NOT be a negative
    db.commit()

    now = datetime.utcnow()
    apply_events = [_apply_event(user, applied, "s1", now - timedelta(days=1))]
    db.add_all(
        [
            apply_events[0],
            _click_event(user, clicked_not_applied, "s2", now - timedelta(days=1)),
            # never_clicked has NO analytics event at all.
        ]
    )
    db.commit()

    group = _collect_fallback_group(db, apply_events, cutoff=now - timedelta(days=30))
    assert group is not None
    assert group.negatives_formed == "clicked_not_applied"

    applied_ids = {
        jid for jid, lab in zip(group.job_ids, group.labels.tolist()) if lab == 1
    }
    negative_ids = {
        jid for jid, lab in zip(group.job_ids, group.labels.tolist()) if lab == 0
    }
    assert applied.id in applied_ids
    assert clicked_not_applied.id in negative_ids
    assert never_clicked.id not in negative_ids
    assert never_clicked.id not in applied_ids
    db.close()


def test_fallback_no_clicks_adds_no_negatives(db_session_factory):
    """With no click events, shown-but-never-clicked rows add zero negatives."""
    db = db_session_factory()
    user = _make_user(db)
    jobs = _make_jobs(db, 3)
    applied = jobs[0]
    db.commit()

    now = datetime.utcnow()
    apply_events = [_apply_event(user, applied, "s1", now - timedelta(days=1))]
    db.add(apply_events[0])
    db.commit()

    group = _collect_fallback_group(db, apply_events, cutoff=now - timedelta(days=30))
    assert group is not None
    assert group.negatives_formed == "none"
    negative_ids = {
        jid for jid, lab in zip(group.job_ids, group.labels.tolist()) if lab == 0
    }
    assert negative_ids == set(), "no negatives when nothing was clicked"
    db.close()
