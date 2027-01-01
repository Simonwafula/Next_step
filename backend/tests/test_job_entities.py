"""AUD-26: source-agnostic entity extraction and scraper persistence."""

from datetime import datetime

import pytest

from app.db.models import JobEntities, JobPost, Location, Organization
from app.normalization.companies import is_placeholder_company_name
from app.normalization.entities import (
    extract_company_detailed,
    extract_location_detailed,
)
from app.scrapers.postgres_db import PostgresJobDatabase
from app.scrapers.utils import extract_application_url
from app.services.post_ingestion_processing_service import process_job_posts


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Unknown", True),
        ("N/A", True),
        ("Why Work at Haco Industries Kenya Limited?", True),
        ("About Kenya Broadcasting Corporation (KBC)", True),
        ("a leading FMCG company", True),
        ("Our Client", True),
        ("Safaricom PLC", False),
        ("Equity Bank Kenya Limited", False),
        ("", True),
        (None, True),
    ],
)  # fmt: skip
def test_placeholder_company_names(raw, expected):
    assert is_placeholder_company_name(raw) is expected


@pytest.mark.parametrize(
    ("title", "description", "expected"),
    [
        ("Accountant", "Company: Equity Bank Kenya\nApply now", "Equity Bank Kenya"),
        ("Driver", "Employer: Safaricom PLC", "Safaricom PLC"),
        ("Nurse", "About The Nairobi Hospital\nWe are hiring.", "The Nairobi Hospital"),
        (
            "Teacher",
            "We are a leading school in Nairobi.",
            None,
        ),
        (
            "Sales Rep",
            "Our client is a regional distributor.",
            None,
        ),
        (
            "Coordinator",
            "potential.Working closely with local and international partners",
            None,
        ),
        (
            "HR Manager",
            "department heads.• Lead talent acquisition, including sourcing",
            None,
        ),
        (
            "Programme Officer",
            "exchange programs, entrepreneurship, school feeding, and "
            "sustainable farming",
            None,
        ),
        (
            "Coordinator",
            "\u00a0the Government Advertising Agency (GAA)",
            "Government Advertising Agency (GAA)",
        ),
        (
            "Coordinator",
            "The position reports to the Ministry of Health headquarters in "
            "Nairobi and involves a wide range of duties.",
            None,
        ),
        # Title pattern keeps precedence over description text.
        (
            "Data Analyst at Britam",
            "Company: Some Other Ltd",
            "Britam",
        ),
    ],
)  # fmt: skip
def test_extract_company_detailed(title, description, expected):
    result = extract_company_detailed(title, description)
    if expected is None:
        assert result is None
    else:
        assert result["value"] == expected
        assert result["confidence"] > 0
        assert result["evidence"]


@pytest.mark.parametrize(
    ("title", "description", "expected", "source"),
    [
        ("Accountant at X", "Job Location: Nairobi, Kenya", "Nairobi",
         "description_line"),
        ("Accountant at X", "Nairobi, Kenya\nAbout the role", "Nairobi",
         "description_place_line"),
        ("Coordinator", "The organisation is based in Nairobi.", "Nairobi",
         "location_phrase"),
        ("Field Officer", "GRACE operates in Kisii County.", "Kisii",
         "location_phrase"),
        ("Coordinator - Moyale at Save the Children", "", "Moyale", "title"),
        ("Accountant at X", "We serve clients from Mombasa to Kisumu.", None, None),
        ("Accountant at X", "Location: Head Office", None, None),
        # The employer name is not a duty station.
        ("Careers at University of Nairobi", "", None, None),
    ],
)  # fmt: skip
def test_extract_location_detailed(title, description, expected, source):
    result = extract_location_detailed(title, description)
    if expected is None:
        assert result is None
    else:
        assert result["value"] == expected
        assert result["source"] == source
        assert result["confidence"] > 0
        assert result["evidence"]


def _job(db, n, title, description="", org_id=None):
    job = JobPost(
        source="www.myjobmag.co.ke",
        url=f"https://example.com/jobs/aud26-{n}",
        url_hash=f"hash-aud26-{n}",
        title_raw=title,
        org_id=org_id,
        description_raw=description,
        first_seen=datetime.utcnow(),
        last_seen=datetime.utcnow(),
    )
    db.add(job)
    return job


def test_pipeline_links_entities_from_description(db_session_factory):
    db = db_session_factory()
    _job(
        db,
        1,
        "Accountant",
        "Company: Equity Bank Kenya\nLocation: Nairobi, Kenya",
    )
    db.commit()

    result = process_job_posts(db, limit=10, only_unprocessed=True)

    assert result["orgs_linked"] == 1
    assert result["locations_linked"] == 1
    job = db.query(JobPost).one()
    assert job.org_id is not None
    assert job.location_id is not None
    assert db.query(Organization).one().name == "Equity Bank Kenya"
    loc = db.query(Location).one()
    assert (loc.city, loc.country) == ("Nairobi", "Kenya")

    entities = db.query(JobEntities).one()
    payload = entities.entities["entities"]
    assert payload["organization"]["value"] == "Equity Bank Kenya"
    assert payload["location"]["value"] == "Nairobi"


def test_pipeline_replaces_placeholder_org_but_keeps_verified(db_session_factory):
    db = db_session_factory()
    placeholder = Organization(name="Unknown", verified=False)
    verified = Organization(name="Verified Employer", verified=True)
    db.add_all([placeholder, verified])
    db.flush()
    _job(db, 1, "Jobs at Old Mutual Kenya", "", org_id=placeholder.id)
    _job(db, 2, "Analyst at Someone Else", "", org_id=verified.id)
    db.commit()

    process_job_posts(db, limit=10, only_unprocessed=True)

    jobs = db.query(JobPost).order_by(JobPost.id).all()
    assert jobs[0].org_id != placeholder.id
    assert jobs[1].org_id == verified.id
    assert db.query(Organization).filter(Organization.name == "Unknown").count() == 1


def test_batch_insert_stores_application_url_and_no_guessed_org(
    db_session_factory,
):
    session = db_session_factory()
    saver = PostgresJobDatabase()
    saver.session = session

    inserted = saver.batch_insert(
        [
            (
                "Accountant",
                "https://example.com/jobs/42",
                "Company: Equity Bank Kenya\nLocation: Nairobi",
                "https://ats.example.com/apply/42",
            )
        ]
    )

    assert inserted == 1
    job = session.query(JobPost).one()
    assert job.url == "https://example.com/jobs/42"
    assert job.source_url == job.url
    assert job.application_url == "https://ats.example.com/apply/42"
    assert job.org_id is None
    assert session.query(Organization).count() == 0


def test_batch_insert_keeps_listing_only_rows(db_session_factory):
    with db_session_factory() as session:
        saver = PostgresJobDatabase()
        saver.session = session
        url = "https://example.com/jobs/43"
        assert saver.batch_insert([("Analyst", url, "Location: Nairobi")]) == 1
        job = session.query(JobPost).one()
        assert job.source_url == url
        assert job.application_url is None
        assert job.description_raw == "Location: Nairobi"
        assert job.org_id is None


def test_application_url_prefers_apply_over_share_links():
    html = """
    <html><body>
      <div class="nav"><a href="https://facebook.com/share.php">Share</a></div>
      <article class="job">
        <a href="/apply/77">Apply for this job</a>
        <a href="https://linkedin.com/shareArticle?url=x">Share on LinkedIn</a>
        <a href="https://example.com/jobs/77">Apply via listing</a>
      </article>
    </body></html>
    """
    assert (
        extract_application_url(html, "https://example.com/jobs/77", "article.job")
        == "https://example.com/apply/77"
    )


def test_application_url_ignores_same_page_and_missing_links():
    html = '<a href="https://example.com/jobs/1">Apply</a>'
    assert extract_application_url(html, "https://example.com/jobs/1") is None
    assert extract_application_url("", "https://example.com/jobs/1") is None


def test_location_evidence_always_supports_its_value():
    """AUD-29: no location may be stored with evidence that omits it."""
    description = "Location: Nairobi " + "branch office details " * 12 + "\n"
    entity = extract_location_detailed("Accountant at X", description)

    assert entity is not None
    assert entity["value"] == "Nairobi"
    assert "nairobi" in entity["evidence"].lower()
    assert entity["source"] != "text"


def test_location_without_supporting_text_is_dropped():
    """AUD-29: an entity whose value cannot be located is not returned."""
    description = "Location: Nairobi " + "branch office details " * 12
    entity = extract_location_detailed("Accountant at X", description)

    assert entity is None or "nairobi" in entity["evidence"].lower()


def test_location_evidence_span_uses_the_selected_description_occurrence():
    title = "Territory Sales Manager (Nairobi)"
    description = (
        "Our teams cover Nairobi and surrounding counties with a long "
        "description that is deliberately longer than the evidence line limit "
        "so it cannot be chosen as the supporting line.\n"
        "Location: Nairobi, covering an assigned territory\n"
        "Apply now."
    )

    entity = extract_location_detailed(title, description)

    assert entity["field"] == "description"
    assert entity["source"] == "description_line"
    assert entity["evidence"] == "Location: Nairobi, covering an assigned territory"
    assert description[entity["start"] : entity["end"]] == "Nairobi"
    assert entity["start"] == description.lower().rfind("nairobi")


def test_location_phrase_evidence_span_stays_in_description():
    title = "Systems Engineer Job at NTT Ltd - Nairobi, Kenya"
    description = "The role is based in Nairobi."

    entity = extract_location_detailed(title, description)

    assert entity["source"] == "location_phrase"
    assert entity["field"] == "description"
    assert description[entity["start"] : entity["end"]] == "Nairobi"
    assert entity["evidence"] == "based in Nairobi"


def test_location_short_line_evidence_span_stays_in_description():
    title = "Chief Executive Officer at Machakos County Public Service Board"
    description = "Machakos, Kenya\nAbout the employer"

    entity = extract_location_detailed(title, description)

    assert entity["source"] == "description_place_line"
    assert entity["field"] == "description"
    assert description[entity["start"] : entity["end"]] == "Machakos"
    assert entity["evidence"] == "Machakos, Kenya"


def test_title_location_evidence_span_stays_in_title():
    title = "Coordinator - Moyale at Save the Children"

    entity = extract_location_detailed(title, "")

    assert entity["field"] == "title"
    assert entity["source"] == "title"
    assert title[entity["start"] : entity["end"]] == "Moyale"
    assert entity["evidence"] in title


def test_company_labelled_evidence_span_uses_description_occurrence():
    title = "Example Bank Accountant"
    description = (
        "We serve Example Bank clients across the region.\nEmployer: Example Bank\n"
    )

    entity = extract_company_detailed(title, description)

    assert entity["field"] == "description"
    assert entity["evidence"] == "Employer: Example Bank"
    assert description[entity["start"] : entity["end"]] == "Example Bank"
    assert entity["start"] == description.rfind("Example Bank")


def test_company_title_evidence_tolerates_normalised_whitespace():
    title = "Manager  at  Equity  Bank"

    entity = extract_company_detailed(title)

    assert entity["value"] == "Equity Bank"
    assert entity["field"] == "title"
    assert " ".join(title[entity["start"] : entity["end"]].split()) == "Equity Bank"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Logistics Clerk Job at Metrotrans Investment Limited Kenya 2026",
         "Metrotrans Investment Limited"),
        ("Manager at Equity Bank Kenya - 2026", "Equity Bank Kenya"),
        ("Driver at Safaricom Kenya", "Safaricom Kenya"),
    ],
)  # fmt: skip
def test_title_company_drops_listing_metadata(title, expected):
    """AUD-30: the posting year and country are not part of the employer."""
    entity = extract_company_detailed(title)

    assert entity is not None
    assert entity["value"] == expected


def test_multi_employer_roundup_has_no_single_employer():
    """AUD-30: a count-led roundup must not pick one of its employers."""
    title = (
        "10 Government Agencies with Open Job and Internship Opportunities "
        "in Kenya – December 2026"
    )
    description = (
        "The Government Advertising Agency (GAA) has published a collection "
        "of announcements.\nCompany: Public Service Commission"
    )

    assert extract_company_detailed(title, description) is None


def test_single_employer_roundup_still_resolves():
    """AUD-30: the multi-employer guard must not hide a real roundup employer."""
    title = (
        "Kenya Revenue Authority (KRA) Industrial Attachment and Internship "
        "Programme 2026"
    )
    entity = extract_company_detailed(title, "", known_orgs=["Kenya Revenue Authority"])

    assert entity is not None
    assert entity["value"] == "Kenya Revenue Authority"


RELATED_JOB_SIDEBAR = (
    '<aside class="related"><a href="https://other.example.org/jobs/2">'
    "Apply for Accountant Job at Other Ltd</a></aside>"
)


def test_application_url_ignores_other_jobs_outside_content():
    html = f'<article class="job">Send your CV to hr</article>{RELATED_JOB_SIDEBAR}'

    assert (
        extract_application_url(html, "https://example.com/jobs/1", "article.job")
        is None
    )


def test_application_url_accepts_bare_apply_button_outside_content():
    html = (
        f'<article class="job">Details</article>{RELATED_JOB_SIDEBAR}'
        '<div class="cta"><a href="https://ats.example.com/j/1">Apply Now</a></div>'
    )

    assert (
        extract_application_url(html, "https://example.com/jobs/1", "article.job")
        == "https://ats.example.com/j/1"
    )


def test_application_url_is_bare_only_when_content_block_is_missing():
    html = f'<div class="other">x</div>{RELATED_JOB_SIDEBAR}'

    assert (
        extract_application_url(html, "https://example.com/jobs/1", "article.job")
        is None
    )
