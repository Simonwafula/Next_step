"""AUD-22: company extraction for company-first (roundup) job titles."""

from datetime import datetime

import pytest

from app.db.models import JobPost, Organization
from app.normalization.company_ner import (
    extract_company_ner,
    is_roundup_title,
    match_known_company,
    ner_available,
)
from app.services.post_ingestion_processing_service import backfill_org_location

needs_model = pytest.mark.skipif(
    not ner_available(), reason="spaCy en_core_web_sm not installed"
)

KNOWN = [
    "Safaricom Kenya",
    "SBM Bank",
    "Absa Bank Limited",
    "AIC Kijabe Hospital",
    "HR",
]


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Safaricom Jobs 2026 – Explore Career Opportunities", "Safaricom Kenya"),
        ("SBM Bank Kenya Vacancies 2026 – 7 Job Opportunities", "SBM Bank"),
        ("Absa Bank Kenya Vacancies 2026: 6 Job Opportunities", "Absa Bank Limited"),
        ("11 AIC Kijabe Hospital Vacancies 2026", "AIC Kijabe Hospital"),
        ("HR MANAGER", None),  # denylisted short names never match
        ("Safaricomplex Jobs 2026", None),  # word boundary required
        ("Careers in Banking 2026", None),
        ("", None),
    ],
)  # fmt: skip
def test_match_known_company(title, expected):
    assert match_known_company(title, KNOWN) == expected


@pytest.mark.parametrize(
    ("title", "roundup"),
    [
        ("KCB Bank Kenya Vacancies 2026 – 2 Senior Management Posts", True),
        ("HEAD CHEF", False),
        ("Truck Driver at Powerstar Supermarket", False),
        ("Resort Manager – Shimoni, Kwale County", False),
    ],
)  # fmt: skip
def test_is_roundup_title(title, roundup):
    assert is_roundup_title(title) is roundup


@needs_model
@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Azam Media Kenya Jobs 2026: Customer Service Retention Supervisor", "Azam Media"),
        ("Java House Junior Baker Jobs 2026: 4 Positions Available in Nairobi", "Java House"),
        ("KEMRI Hiring in 6 Positions 2026: Research, Clinical and Laboratory Jobs", "KEMRI"),
        ("Kenyatta University Vacancies 2026: 7 Job Opportunities in Kenya", "Kenyatta University"),
        ("Engineers Board of Kenya (EBK) Graduate Engineers Internship 2026/2027", "Engineers Board of Kenya"),
        ("IFRC Jobs 2026 – 2 Job Vacancies in Nairobi, Kenya", "IFRC"),
        ("IEBC Vacancies 2026: 107 Job Opportunities in Kenya", "IEBC"),
        # Not roundups / no employer: never guessed.
        ("HEAD CHEF", None),
        ("Social Media Manager", None),
        ("33 Internship Opportunities in Nairobi 2026: Graduate Positions", None),
        ("Waiters and Waitresses Jobs in Westlands, Nairobi 2026", None),
    ],
)  # fmt: skip
def test_extract_company_ner(title, expected):
    assert extract_company_ner(title, "") == expected


def _job(db, n, title):
    db.add(
        JobPost(
            source="runinga.com",
            url=f"https://example.com/ner/{n}",
            title_raw=title,
            description_raw="",
            first_seen=datetime.utcnow(),
            last_seen=datetime.utcnow(),
        )
    )


def test_backfill_links_known_company_by_title_prefix(db_session_factory):
    db = db_session_factory()
    db.add(Organization(name="Safaricom Kenya", verified=False))
    _job(db, 1, "Safaricom Jobs 2026 – Explore Career Opportunities")
    db.commit()

    result = backfill_org_location(db, dry_run=False)

    assert result["orgs_linked"] == 1
    assert db.query(Organization).count() == 1  # reused, not duplicated
    job = db.query(JobPost).one()
    assert db.get(Organization, job.org_id).name == "Safaricom Kenya"


@needs_model
def test_backfill_links_ner_company_and_reuses_it(db_session_factory):
    db = db_session_factory()
    _job(db, 1, "Java House Junior Baker Jobs 2026: 4 Positions Available")
    _job(db, 2, "Java House Vacancies 2026 – Barista Roles")
    _job(db, 3, "HEAD CHEF")
    db.commit()

    result = backfill_org_location(db, dry_run=False)

    assert result["orgs_linked"] == 2
    assert [o.name for o in db.query(Organization).all()] == ["Java House"]
    assert db.query(JobPost).filter(JobPost.org_id.is_(None)).count() == 1
