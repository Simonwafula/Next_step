from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db.models import JobPost, TitleNorm
from ..normalization.titles import normalize_title

# DS-02: salary estimates come from stored salary rows. The hand-set bands stay
# only as a last fallback when the corpus has no salary data at all.
MIN_SAMPLE = 8  # rows needed for a role + seniority band to stand on its own
SHRINK_PRIOR = 8  # pseudo-rows at the global median used for shrinkage
HIGH_CONFIDENCE_SAMPLE = 30
DEFAULT_CURRENCY = "KES"
HEURISTIC_CONFIDENCE = 0.25


@dataclass(frozen=True)
class SalaryBand:
    minimum: int
    maximum: int


class MarketSalarySample:
    """Stored salary rows for one currency.

    Load it once per request and reuse it for every job card.
    """

    def __init__(self, currency: str, rows: list[tuple[str, str | None, float]]):
        # rows: (family, seniority, salary value)
        self.currency = currency
        self._rows = rows
        self._cache: dict[tuple[str | None, str | None], list[float]] = {}

    def __bool__(self) -> bool:
        return bool(self._rows)

    def values(
        self, family: str | None = None, seniority: str | None = None
    ) -> list[float]:
        key = (family, seniority)
        if key not in self._cache:
            self._cache[key] = [
                value
                for row_family, row_seniority, value in self._rows
                if (family is None or row_family == family)
                and (seniority is None or row_seniority == seniority)
            ]
        return self._cache[key]


def _salary_value(salary_min: float | None, salary_max: float | None) -> float | None:
    """Midpoint when both bounds exist; otherwise the one bound that is stored.

    AUD-37: max-only postings are valid salary evidence, so they are not dropped.
    """
    if salary_min is None and salary_max is None:
        return None
    if salary_min is None:
        return float(salary_max)
    if salary_max is not None and salary_max >= salary_min:
        return (float(salary_min) + float(salary_max)) / 2
    return float(salary_min)


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * q
    lower = int(pos)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = pos - lower
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction)


def _confidence_for_sample(n: int) -> float:
    if n <= 0:
        return 0.0
    scaled = min(n, HIGH_CONFIDENCE_SAMPLE) / HIGH_CONFIDENCE_SAMPLE
    return round(min(0.95, 0.35 + 0.6 * scaled), 2)


class SalaryService:
    def __init__(self):
        self._seniority_bands = {
            "entry": SalaryBand(50000, 90000),
            "junior": SalaryBand(60000, 120000),
            "mid": SalaryBand(90000, 180000),
            "intermediate": SalaryBand(90000, 180000),
            "senior": SalaryBand(150000, 300000),
            "lead": SalaryBand(220000, 420000),
            "executive": SalaryBand(300000, 600000),
            "director": SalaryBand(300000, 600000),
        }

        self._title_multipliers = {
            "data scientist": 1.25,
            "data engineer": 1.2,
            "software engineer": 1.2,
            "software developer": 1.2,
            "product manager": 1.2,
            "accountant": 0.9,
            "sales": 0.85,
        }

        self._location_multipliers = {
            "nairobi": 1.15,
            "remote": 1.1,
            "mombasa": 1.0,
            "kisumu": 1.0,
            "kenya": 1.0,
        }

    def load_market_sample(
        self, db: Session, currency: str = DEFAULT_CURRENCY
    ) -> MarketSalarySample:
        """Load stored salary rows for one currency, grouped by role and level."""
        currency_code = (currency or DEFAULT_CURRENCY).upper()
        currency_col = func.upper(func.coalesce(JobPost.currency, DEFAULT_CURRENCY))
        stmt = (
            select(
                TitleNorm.family,
                JobPost.seniority,
                JobPost.salary_min,
                JobPost.salary_max,
            )
            .select_from(JobPost)
            .join(TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True)
            .where(
                or_(JobPost.salary_min.is_not(None), JobPost.salary_max.is_not(None))
            )
            .where(currency_col == currency_code)
        )
        rows: list[tuple[str, str | None, float]] = []
        for family, seniority, salary_min, salary_max in db.execute(stmt).all():
            value = _salary_value(salary_min, salary_max)
            if value is None:
                continue
            family_key = (family or "other").strip().lower()
            level_key = (seniority or "").strip().lower() or None
            rows.append((family_key, level_key, value))
        return MarketSalarySample(currency_code, rows)

    def estimate_salary_range(
        self,
        title: str | None,
        seniority: str | None,
        location_text: str | None,
        currency: str = DEFAULT_CURRENCY,
        role_family: str | None = None,
        db: Session | None = None,
        market: MarketSalarySample | None = None,
    ) -> dict[str, int | float | str | bool | None]:
        currency_code = (currency or DEFAULT_CURRENCY).upper()
        if market is not None and market.currency != currency_code:
            market = None
        if market is None and db is not None:
            market = self.load_market_sample(db, currency_code)

        if market:
            data_estimate = self._from_market(
                market, title, seniority, role_family, currency_code
            )
            if data_estimate is not None:
                return data_estimate

        return self._heuristic_estimate(title, seniority, location_text, currency_code)

    def _from_market(
        self,
        market: MarketSalarySample,
        title: str | None,
        seniority: str | None,
        role_family: str | None,
        currency: str,
    ) -> dict[str, int | float | str | bool | None] | None:
        all_values = market.values()
        if not all_values:
            return None

        family = self._resolve_family(title, role_family)
        level = (seniority or "").strip().lower() or None
        group = market.values(family, level) if family else []
        global_median = _percentile(all_values, 0.5)

        if len(group) >= MIN_SAMPLE:
            sample = group
            method = "market_data"
        elif group:
            sample = group
            method = "role_seniority_shrunk"
        else:
            family_values = market.values(family) if family else []
            if family_values:
                sample = family_values
                method = "role_family_shrunk"
            else:
                sample = all_values
                method = "global"

        sample_size = len(sample)
        low = _percentile(sample, 0.25)
        mid = _percentile(sample, 0.5)
        high = _percentile(sample, 0.75)

        if method != "global" and len(group) < MIN_SAMPLE:
            # Shrink a small role + seniority sample toward the global median.
            weight = sample_size / (sample_size + SHRINK_PRIOR)
            low = weight * low + (1 - weight) * global_median
            mid = weight * mid + (1 - weight) * global_median
            high = weight * high + (1 - weight) * global_median

        minimum = int(round(min(low, high), -2))
        maximum = int(round(max(low, high), -2))
        return {
            "min": minimum,
            "max": max(maximum, minimum),
            "median": int(round(mid, -2)),
            "currency": currency,
            "estimated": True,
            "confidence": _confidence_for_sample(sample_size),
            "low_confidence": sample_size < MIN_SAMPLE,
            "sample_size": sample_size,
            "method": method,
        }

    def _heuristic_estimate(
        self,
        title: str | None,
        seniority: str | None,
        location_text: str | None,
        currency: str,
    ) -> dict[str, int | float | str | bool | None]:
        level_key = (seniority or "mid").strip().lower()
        base_band = self._seniority_bands.get(
            level_key,
            self._seniority_bands["mid"],
        )

        title_lower = (title or "").lower()
        title_multiplier = self._pick_title_multiplier(title_lower)

        location_lower = (location_text or "").lower()
        location_multiplier = self._pick_location_multiplier(location_lower)

        multiplier = title_multiplier * location_multiplier

        estimated_min = int(round(base_band.minimum * multiplier, -3))
        estimated_max = int(round(base_band.maximum * multiplier, -3))
        minimum = max(estimated_min, 30000)
        maximum = max(estimated_max, estimated_min)

        return {
            "min": minimum,
            "max": maximum,
            "median": int(round((minimum + maximum) / 2, -3)),
            "currency": currency,
            "estimated": True,
            "confidence": HEURISTIC_CONFIDENCE,
            "low_confidence": True,
            "sample_size": 0,
            "method": "heuristic",
        }

    def format_salary_range(
        self,
        minimum: int,
        maximum: int,
        currency: str = DEFAULT_CURRENCY,
    ) -> str:
        return f"{currency} {minimum:,.0f} - {maximum:,.0f}"

    def _resolve_family(self, title: str | None, role_family: str | None) -> str | None:
        if role_family:
            return role_family.strip().lower() or None
        if not title:
            return None
        family, _canonical = normalize_title(title)
        if family and family != "other":
            return family
        key = title.strip().lower().replace(" ", "_")
        return key or None

    def _pick_title_multiplier(self, title_lower: str) -> float:
        for role_key, multiplier in self._title_multipliers.items():
            if role_key in title_lower:
                return multiplier
        return 1.0

    def _pick_location_multiplier(self, location_lower: str) -> float:
        for location_key, multiplier in self._location_multipliers.items():
            if location_key in location_lower:
                return multiplier
        return 1.0


salary_service = SalaryService()
