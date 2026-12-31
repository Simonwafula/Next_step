"""Quality drift comparison between two extraction audit reports (ML-EVAL-12).

Reads JSON produced by ``quality-audit`` (or ``per_source_report``) for a
reference period and a current period, then reports sources whose finding rates
rose past a threshold. Pure function over saved reports: no database access.

Rates are finding counts divided by jobs audited. Several findings of one kind
can occur on the same job, so a rate can exceed 1.0. Sources with fewer than
``min_total`` jobs in either report are not compared, which avoids alerts from
small samples.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Tuple

DEFAULT_MAX_RISE = 0.10
DEFAULT_MIN_TOTAL = 20

METRIC_CHECKS: Dict[str, Tuple[str, ...]] = {
    "missing_requirements": ("missing_requirements",),
    "lost_line_breaks": ("collapsed_description", "lost_bullet_lists"),
    "boilerplate": ("publisher_boilerplate", "cv_promotion"),
    "publisher_copy_skills": ("publisher_copy_skill",),
    "unsupported_skills": ("unsupported_skill",),
    "location_gaps": ("missing_location", "location_not_linked"),
    "employer_gaps": ("missing_employer", "employer_not_linked"),
    "preferred_stored_as_required": ("preferred_stored_as_required",),
}

UNAVAILABLE_METRICS: Dict[str, str] = {
    "ambiguous_skills": "quality-audit does not classify ambiguous domain skills (AUD-31).",
    "ranking_quality": "quality-audit does not measure ranking; use the ranking gates.",
}


def _by_source(report: Mapping[str, Any]) -> List[Mapping[str, Any]]:
    summary = report.get("summary", report)
    return list(summary.get("by_source", []))


def metric_rates(report: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Per-source total and finding rate for every metric, plus failed_rate."""
    rates: Dict[str, Dict[str, Any]] = {}
    for entry in _by_source(report):
        total = int(entry.get("total", 0))
        checks = entry.get("checks", {}) or {}
        values: Dict[str, float] = {}
        for metric, names in METRIC_CHECKS.items():
            count = sum(int(checks.get(name, {}).get("count", 0)) for name in names)
            values[metric] = round(count / total, 4) if total else 0.0
        failed = int(entry.get("failed", 0))
        values["failed_rate"] = round(failed / total, 4) if total else 0.0
        rates[str(entry["source"])] = {"total": total, "rates": values}
    return rates


def compare_reports(
    reference: Mapping[str, Any],
    current: Mapping[str, Any],
    *,
    max_rise: float = DEFAULT_MAX_RISE,
    min_total: int = DEFAULT_MIN_TOTAL,
) -> Dict[str, Any]:
    """Alert on sources whose rates rose by more than ``max_rise`` (absolute)."""
    ref = metric_rates(reference)
    cur = metric_rates(current)

    alerts: List[Dict[str, Any]] = []
    compared: List[str] = []
    insufficient: List[Dict[str, Any]] = []
    no_baseline: List[str] = []

    for source in sorted(cur):
        if source not in ref:
            no_baseline.append(source)
            continue
        ref_total = ref[source]["total"]
        cur_total = cur[source]["total"]
        if ref_total < min_total or cur_total < min_total:
            insufficient.append(
                {
                    "source": source,
                    "reference_total": ref_total,
                    "current_total": cur_total,
                }
            )
            continue
        compared.append(source)
        for metric in (*METRIC_CHECKS, "failed_rate"):
            before = ref[source]["rates"][metric]
            after = cur[source]["rates"][metric]
            rise = round(after - before, 4)
            if rise > max_rise:
                alerts.append(
                    {
                        "source": source,
                        "metric": metric,
                        "reference_rate": before,
                        "current_rate": after,
                        "rise": rise,
                        "current_total": cur_total,
                    }
                )

    return {
        "status": "alert" if alerts else "ok",
        "thresholds": {"max_rise": max_rise, "min_total": min_total},
        "alerts": alerts,
        "sources_compared": compared,
        "insufficient_sample": insufficient,
        "no_baseline": no_baseline,
        "unavailable": [
            {"metric": metric, "reason": reason}
            for metric, reason in sorted(UNAVAILABLE_METRICS.items())
        ],
    }
