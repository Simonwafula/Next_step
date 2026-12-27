"""AUD-18: company and location extraction for scraped job posts."""

from datetime import datetime

import pytest

from app.db.models import JobPost, Location, Organization
from app.normalization.companies import extract_company_from_title
from app.normalization.locations import extract_location_raw, normalize_location
from app.services.post_ingestion_processing_service import (
    backfill_org_location,
    process_job_posts,
)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Business Development Officer at Avyora Health Group Limited",
         "Avyora Health Group Limited"),
        ("Vacant Positions at Britam", "Britam"),
        ("Careers at Safaricom Kenya", "Safaricom Kenya"),
        ("Assistant Finance Officer Job at Ebukanga Technical and Vocational "
         "College – Kenya", "Ebukanga Technical and Vocational College"),
        ("Team Leader – Child Protection at Danish Refugee Council",
         "Danish Refugee Council"),
        ("Assistant Manager Credit Risk at DIB Bank Kenya Limited (DIBBKE)",
         "DIB Bank Kenya Limited (DIBBKE)"),
        ("Sales Rep at a leading FMCG company", None),
        ("Data Analyst at Our Client", None),
        ("Accountant at Confidential", None),
        ("HR MANAGER", None),
        ("Safaricom Jobs 2026 – Explore Career Opportunities", None),
        ("", None),
        (None, None),
    ],
)  # fmt: skip
def test_extract_company_from_title(title, expected):
    assert extract_company_from_title(title) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # A county must not be absorbed into a neighbouring town (AUD-28).
        ("Kiambu", ("Kiambu", "Kiambu", "Kenya")),
        ("Kiambu County", ("Kiambu", "Kiambu", "Kenya")),
        ("Murang'a", ("Murang'a", "Murang'a", "Kenya")),
        # A town records its county as the region.
        ("Thika", ("Thika", "Kiambu", "Kenya")),
        ("Eldoret", ("Eldoret", "Uasin Gishu", "Kenya")),
        ("Naivasha", ("Naivasha", "Nakuru", "Kenya")),
        ("Westlands, Nairobi", ("Westlands", "Nairobi", "Kenya")),
        ("Nairobi, Kenya", ("Nairobi", "Nairobi", "Kenya")),
        ("Remote", ("Remote", "Remote", "Kenya")),
        ("International", ("International", "International", None)),
    ],
)  # fmt: skip
def test_normalize_location_keeps_counties_and_town_regions(raw, expected):
    assert normalize_location(raw) == expected


@pytest.mark.parametrize(
    ("title", "description", "expected"),
    [
        ("Accountant at X", "Job Location: Nairobi, Kenya\nApply now", "Nairobi"),
        ("Accountant at X", "Duty Station: Kakuma", "Kakuma"),
        ("Accountant at X", "Location - Remote", "Remote"),
        ("Coordinator – Moyale at Save the Children", "", "Moyale"),
        ("Waiters Jobs in Westlands, Nairobi 2026", None, "Westlands"),
        # The employer name must not be read as a duty station.
        ("Careers at University of Nairobi", "", None),
        # Unlabelled mentions in free text are ignored.
        ("Accountant at X", "We serve clients from Mombasa to Kisumu.", None),
        # Labelled but unknown places are ignored rather than stored.
        ("Accountant at X", "Location: Head Office", None),
    ],
)  # fmt: skip
def test_extract_location_raw(title, description, expected):
    assert extract_location_raw(title, description) == expected


def _job(db, n, title, description="", org_id=None):
    job = JobPost(
        source="www.myjobmag.co.ke",
        url=f"https://example.com/jobs/{n}",
        url_hash=f"hash-aud18-{n}",
        title_raw=title,
        org_id=org_id,
        description_raw=description,
        first_seen=datetime.utcnow(),
        last_seen=datetime.utcnow(),
    )
    db.add(job)
    return job


def test_process_job_posts_links_org_and_location(db_session_factory):
    db = db_session_factory()
    db.add(Organization(name="BRITAM", verified=False))
    db.flush()
    _job(db, 1, "Vacant Positions at Britam", "Location: Nairobi")
    _job(db, 2, "Claims Officer at Britam", "Duty station: Nairobi CBD")
    _job(db, 3, "HR MANAGER", "Apply with CV")
    db.commit()

    result = process_job_posts(db, limit=10, only_unprocessed=True)

    assert result["orgs_linked"] == 2
    assert result["locations_linked"] == 2
    # Case-insensitive reuse: no duplicate Britam organization.
    assert db.query(Organization).count() == 1
    assert db.query(Location).count() == 1
    loc = db.query(Location).one()
    assert (loc.city, loc.country) == ("Nairobi", "Kenya")
    unlinked = db.query(JobPost).filter(JobPost.title_raw == "HR MANAGER").one()
    assert unlinked.org_id is None and unlinked.location_id is None


def test_existing_org_is_never_overwritten(db_session_factory):
    db = db_session_factory()
    org = Organization(name="Verified Employer", verified=True)
    db.add(org)
    db.flush()
    _job(db, 1, "Analyst at Someone Else", org_id=org.id)
    db.commit()

    backfill_org_location(db, dry_run=False)

    assert db.query(JobPost).one().org_id == org.id


def test_backfill_dry_run_writes_nothing(db_session_factory):
    db = db_session_factory()
    _job(db, 1, "Driver at Powerstar Supermarket", "Location: Eldoret")
    db.commit()

    result = backfill_org_location(db, dry_run=True)

    assert result == {
        "scanned": 1,
        "orgs_linked": 1,
        "locations_linked": 1,
        "dry_run": True,
    }
    assert db.query(Organization).count() == 0
    assert db.query(Location).count() == 0
    assert db.query(JobPost).one().org_id is None

    applied = backfill_org_location(db, dry_run=False)
    assert applied["orgs_linked"] == 1
    assert db.query(JobPost).one().org_id is not None
