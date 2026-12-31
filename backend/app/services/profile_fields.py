"""Validation for editable profile fields (TODO-F02).

Every field the dashboard form can save is cleaned here before it reaches the
database. Errors carry a user-facing message, so the API can return one clear
line per problem without echoing raw input back.
"""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import urlsplit

from .cv_import_service import ALLOWED_EXPERIENCE_LEVELS, safe_http_url

EXPERIENCE_LABELS: dict[str, str] = {
    "entry": "Entry level",
    "junior": "Junior",
    "mid": "Mid-level",
    "senior": "Senior",
    "lead": "Lead",
    "executive": "Executive",
    "director": "Director",
}
MAX_LOCATIONS = 10
MAX_LOCATION_LENGTH = 80
MAX_CERTIFICATIONS = 20
MAX_CERTIFICATION_LENGTH = 120
MAX_SKILLS = 100
MAX_SKILL_NAME_LENGTH = 60
MAX_SALARY = 100_000_000
SALARY_CURRENCIES = frozenset({"KES", "USD"})

_KENYA_LOCAL_RE = re.compile(r"^0[17]\d{8}$")
_KENYA_INTL_RE = re.compile(r"^254[17]\d{8}$")
_INTL_RE = re.compile(r"^\+\d{8,15}$")


class ProfileFieldError(ValueError):
    """A user-facing validation failure for one profile field."""


def _clean_text(value: Any, label: str, max_length: int) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    if not text:
        return None
    if len(text) > max_length:
        raise ProfileFieldError(f"{label} must be {max_length} characters or fewer.")
    return text


def normalize_phone(value: Any) -> str | None:
    """Return the number in +country format, or None when cleared."""
    if value is None:
        return None
    compact = re.sub(r"[\s\-().]", "", str(value))
    if not compact:
        return None
    if compact.startswith("+"):
        if _INTL_RE.match(compact):
            return compact
    elif _KENYA_LOCAL_RE.match(compact):
        return "+254" + compact[1:]
    elif _KENYA_INTL_RE.match(compact):
        return "+" + compact
    raise ProfileFieldError(
        "Phone number must be a Kenyan mobile number such as 0712 345 678 "
        "or +254 712 345 678."
    )


def clean_url(value: Any, label: str, *, host: str | None = None) -> str | None:
    """Return an http(s) URL, or None when cleared.

    A missing scheme is treated as https. ``host`` restricts the link to that
    domain (and its subdomains), for example ``linkedin.com``.
    """
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = "https://" + raw
    url = safe_http_url(raw)
    message = f"{label} must be a full web address, for example https://example.com."
    if url is None:
        raise ProfileFieldError(message)
    parts = urlsplit(url)
    try:
        parts.port
    except ValueError:
        raise ProfileFieldError(message) from None
    hostname = (parts.hostname or "").lower()
    if "." not in hostname:
        raise ProfileFieldError(message)
    if host and hostname != host and not hostname.endswith("." + host):
        raise ProfileFieldError(f"{label} must be a {host} link.")
    return url


def clean_experience(value: Any) -> str | None:
    if value is None:
        return None
    level = str(value).strip().lower()
    if not level:
        return None
    if level not in ALLOWED_EXPERIENCE_LEVELS:
        raise ProfileFieldError(
            "Choose an experience level from the list: "
            + ", ".join(EXPERIENCE_LABELS[key] for key in EXPERIENCE_LABELS)
            + "."
        )
    return level


def _dedupe_names(items: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def clean_locations(value: Any) -> list[str] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ProfileFieldError("Preferred locations must be a list.")
    cleaned: list[str] = []
    for raw in value:
        text = _clean_text(raw, "Each preferred location", MAX_LOCATION_LENGTH)
        if text:
            cleaned.append(text)
    cleaned = _dedupe_names(cleaned)
    if len(cleaned) > MAX_LOCATIONS:
        raise ProfileFieldError(f"Add at most {MAX_LOCATIONS} preferred locations.")
    return cleaned


def clean_certifications(value: Any) -> list[str] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ProfileFieldError("Certifications must be a list.")
    cleaned: list[str] = []
    for raw in value:
        text = _clean_text(raw, "Each certification", MAX_CERTIFICATION_LENGTH)
        if text:
            cleaned.append(text)
    cleaned = _dedupe_names(cleaned)
    if len(cleaned) > MAX_CERTIFICATIONS:
        raise ProfileFieldError(f"Add at most {MAX_CERTIFICATIONS} certifications.")
    return cleaned


def clean_skills(value: Any) -> dict[str, float] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ProfileFieldError("Skills must be a list of skill names.")
    if len(value) > MAX_SKILLS:
        raise ProfileFieldError(f"Add at most {MAX_SKILLS} skills.")
    cleaned: dict[str, float] = {}
    for raw_name, raw_rating in value.items():
        name = _clean_text(raw_name, "Each skill", MAX_SKILL_NAME_LENGTH)
        if not name:
            continue
        try:
            rating = float(raw_rating)
        except (TypeError, ValueError):
            rating = 0.7
        cleaned[name] = round(max(0.0, min(1.0, rating)), 2)
    return cleaned


def _salary_number(value: Any, label: str) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ProfileFieldError(f"{label} must be a number.")
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            raise ProfileFieldError(f"{label} is too large.") from None
    else:
        text = str(value).strip().replace(",", "").replace(" ", "")
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            raise ProfileFieldError(f"{label} must be a number.") from None
    if not math.isfinite(number) or number < 0 or number > MAX_SALARY:
        raise ProfileFieldError(f"{label} must be between 0 and {MAX_SALARY:,}.")
    return int(round(number))


def clean_salary(value: Any) -> dict[str, Any] | None:
    """Return {min, max, currency} with only the keys the seeker set."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ProfileFieldError("Salary expectations must be a minimum and maximum.")
    minimum = _salary_number(value.get("min"), "Minimum salary")
    maximum = _salary_number(value.get("max"), "Maximum salary")
    if minimum is None and maximum is None:
        return {}
    if minimum is not None and maximum is not None and maximum < minimum:
        raise ProfileFieldError("Maximum salary must be at least the minimum salary.")
    currency = str(value.get("currency") or "KES").strip().upper()
    if currency not in SALARY_CURRENCIES:
        raise ProfileFieldError("Salary currency must be KES or USD.")
    cleaned: dict[str, Any] = {"currency": currency}
    if minimum is not None:
        cleaned["min"] = minimum
    if maximum is not None:
        cleaned["max"] = maximum
    return cleaned


def validate_profile_update(data: dict[str, Any]) -> dict[str, Any]:
    """Clean every field present in ``data``; absent keys stay absent.

    ``None`` and empty strings clear a field. Phone and full name are returned
    for the user record, everything else for the profile record.
    """
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key == "full_name":
            name = _clean_text(value, "Full name", 255)
            if not name:
                raise ProfileFieldError("Please enter your full name.")
            cleaned[key] = name
        elif key == "phone":
            cleaned[key] = normalize_phone(value)
        elif key == "current_role":
            cleaned[key] = _clean_text(value, "Current or target role", 255)
        elif key == "experience_level":
            cleaned[key] = clean_experience(value)
        elif key == "education":
            cleaned[key] = _clean_text(value, "Education", 5000)
        elif key == "career_goals":
            cleaned[key] = _clean_text(value, "Career goals", 5000)
        elif key == "skills":
            cleaned[key] = clean_skills(value)
        elif key == "preferred_locations":
            cleaned[key] = clean_locations(value)
        elif key == "certifications":
            cleaned[key] = clean_certifications(value)
        elif key == "salary_expectations":
            cleaned[key] = clean_salary(value)
        elif key == "linkedin_url":
            cleaned[key] = clean_url(value, "LinkedIn URL", host="linkedin.com")
        elif key == "portfolio_url":
            cleaned[key] = clean_url(value, "Portfolio URL")
        else:
            raise ProfileFieldError(f"Unknown profile field: {key}.")
    return cleaned
