"""DS-05: LMI growth and salary rules for small samples."""

from datetime import date, datetime, timedelta

from app.db.models import JobPost
from app.services.lmi import (
    calculate_growth_rates,
    get_weekly_insights,
    salary_midpoint,
)


def _counts(recent: int = 0, baseline: int = 0, prior_week: int = 0) -> list:
    """Build 35 daily rows.

    The baseline window is the same week one month (4 weeks) earlier.
    The prior_week window is the week just before the recent week.
    """
    values = [0] * 35

    def spread(lo: int, hi: int, total: int) -> None:
        if total <= 0:
            return
        base, extra = divmod(total, hi - lo + 1)
        for idx in range(lo, hi + 1):
            values[idx] = base + (1 if idx - lo < extra else 0)

    spread(0, 6, baseline)  # 28 to 34 days ago
    spread(21, 27, prior_week)  # 7 to 13 days ago
    spread(28, 34, recent)  # last 7 days

    today = date(2026, 12, 22)
    rows = []
    for idx, count in enumerate(values):
        if count:
            rows.append((today - timedelta(days=34 - idx), count))
    return rows


def test_counts_below_six_return_insufficient_data():
    for count in range(1, 6):
        recent_small = calculate_growth_rates(_counts(recent=count, baseline=12))
        assert recent_small["trend"] == "insufficient_data"

        baseline_small = calculate_growth_rates(_counts(recent=12, baseline=count))
        assert baseline_small["trend"] == "insufficient_data"


def test_growth_compares_same_week_one_month_earlier():
    # The prior week is large and must be ignored; baseline is 10, recent is 12.
    result = calculate_growth_rates(_counts(recent=12, baseline=10, prior_week=100))
    assert result["trend"] == "growing"
    assert result["weekly_growth"] == 20.0
    assert result["recent_count"] == 12
    assert result["baseline_count"] == 10


def test_small_change_is_stable():
    # 11 vs 10 is a 10% change, inside the trend band (old code called >5% a trend).
    result = calculate_growth_rates(_counts(recent=11, baseline=10, prior_week=10))
    assert result["trend"] == "stable"
    assert result["weekly_growth"] == 10.0


def test_decline_needs_more_than_ten_percent():
    result = calculate_growth_rates(_counts(recent=8, baseline=10, prior_week=10))
    assert result["trend"] == "declining"


def test_salary_midpoint_uses_both_bounds():
    assert salary_midpoint(50000.0, 70000.0) == 60000.0
    assert salary_midpoint(50000.0, None) == 50000.0
    assert salary_midpoint(None, 70000.0) == 70000.0
    assert salary_midpoint(None, None) is None


def test_weekly_insights_median_uses_midpoint(db_session_factory):
    db = db_session_factory()
    now = datetime.utcnow()
    rows = [
        (40000.0, 60000.0),  # midpoint 50,000
        (60000.0, 80000.0),  # midpoint 70,000
        (None, 90000.0),  # max only -> 90,000
        (100000.0, None),  # min only -> 100,000
    ]
    for idx, (salary_min, salary_max) in enumerate(rows):
        db.add(
            JobPost(
                source="test",
                url=f"https://example.test/jobs/lmi-{idx}",
                url_hash=f"hash-lmi-{idx}",
                title_raw=f"Role {idx}",
                first_seen=now,
                salary_min=salary_min,
                salary_max=salary_max,
            )
        )
    db.commit()

    result = get_weekly_insights(db)
    db.close()

    assert result["median_salary"] == 80000.0
    assert result["salary_coverage"] == "4/4 postings (100%)"
