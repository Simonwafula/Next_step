"""Synthetic adverts covering both reviewed MyJobMag layouts and generic blocks."""

import pytest

from app.api.routes import job_detail
from app.db.models import JobEntities, JobPost
from app.ingestion.connectors.gov_careers import _extract_page_content
from app.normalization.skills import extract_skills_detailed
from app.normalization.vacancy import split_vacancy
from app.scrapers.scraper import SiteSpider
from app.services.guest_search import Preferences, match_reason
from app.services.post_ingestion_processing_service import process_job_posts
from app.services.search import search_jobs

URL = "https://www.myjobmag.co.ke/job/synthetic"
PAGE = """
<div><b>Posted:</b> Dec 26, 2026</div>
<div><b>Expires:</b> Jan 8, 2027</div>
<li id="printable">
<p>Never pay for recruitment. <a href="/help">Read more</a></p>
<p>We provide HR, marketing and sales services.</p>
<p class="read-learn-more"><a href="/jobs-at/example">View All Jobs at Example Ltd</a></p>
<h2 id="job77">Vacancy</h2>
<ul class="job-key-info">
<li><span class="jkey-title">Job Type</span><span class="jkey-info">Full Time</span></li>
<li><span class="jkey-title">Qualification</span><span class="jkey-info">BA/BSc/HND</span></li>
<li><span class="jkey-title">Location</span><span class="jkey-info">Nairobi</span></li>
</ul>
<div class="job-details">{body}</div>
<p>Check your CV for free</p>
<h2>Method of Application</h2>
<div><a href="/apply-now/77">Example Ltd on careers.example.org</a></div>
</li><aside><a href="/apply-now/15">Apply now</a></aside>
"""
OFFICE = """
<p><strong>Key Duties and Responsibilities</strong></p>
<ul><li>Manage the <b>reception</b> desk</li><li>Monitor inventory</li></ul>
<p>Key Skills and Personal Attributes</p>
<ul><li>Communication</li><li>Use databases</li><li>Use databases</li></ul>
<p>EDUCATION AND EXPERIENCE:</p>
<ul><li>Bachelor's degree</li><li>2 years in administration</li></ul>
"""
TRAVEL = """
<p>The role</p><ul><li>Handle travel bookings</li></ul>
<p>What you’ll need</p>
<ul><li>7+ years of experience leading teams</li>
<li>Tourplan or equivalent and WETU</li><li>Tourism training is an advantage</li></ul>
"""


@pytest.mark.parametrize("body,years,count", [(OFFICE, 2, 2), (TRAVEL, 7, 1)])
def test_scrape_process_and_serve(db_session_factory, body, years, count):
    spider = SiteSpider("myjobmag", use_postgres=True)
    page = PAGE.format(body=body)
    raw = spider.parse_content(page)
    link = spider.parse_application_url(page, URL)
    assert link == "https://www.myjobmag.co.ke/apply-now/77"
    assert "sales" in extract_skills_detailed(page)
    with db_session_factory() as db:
        spider.db.session = db
        row = ("Coordinator", URL, raw, link)
        assert spider.db.batch_insert([row]) == 1
        assert process_job_posts(db)["processed"] == 1
        job = db.query(JobPost).one()
        detail = job_detail(job.id, db)
        assert detail["organization"]["name"] == "Example Ltd"
        assert detail["location"]["city"] == "Nairobi"
        assert detail["tenure"] == "Full Time"
        assert detail["posted_at"] == "2026-12-26"
        assert detail["closing_date"] == "2027-01-08"
        assert detail["experience_years"] == years
        assert detail["action"] == "apply"
        assert detail["safety_notice"].startswith("Never pay")
        assert "Never pay" not in detail["description"]
        assert "CV" not in detail["description"]
        assert detail["requirements"] and detail["requirements"] == job.requirements_raw
        entity = db.query(JobEntities).one()
        data = entity.entities
        assert len(data["tasks"]) == count
        assert [task["value"] for task in data["tasks"]] == detail["sections"]["duties"]
        for item in [*data["tasks"], *entity.skills, entity.experience]:
            assert item["confidence"] > 0
            assert raw[item["start"] : item["end"]].lower() == item["evidence"].lower()
        skills = {item["name"] for item in detail["skills"]}
        assert not skills & {"hr", "marketing", "sales", "logistics"}
        if body == TRAVEL:
            assert {"tourplan", "wetu", "leadership"} <= skills
            assert "or equivalent" in job.requirements_raw
            assert detail["sections"]["preferred"] == [
                "Tourism training is an advantage"
            ]
            assert not detail["education"]
            assert search_jobs(db, q="Tourplan")["results"][0]["id"] == job.id
        else:
            assert detail["sections"]["skills"] == ["Communication", "Use databases"]
            assert detail["education"] == "Bachelor"
            assert {"reception", "databases", "communication"} <= skills
        assert spider.db.batch_insert([row]) == 0
        assert process_job_posts(db)["processed"] == 0


@pytest.mark.parametrize(
    "before,after",
    [
        ("job77", "job76"),
        ("Method of Application", "Related Jobs"),
        ("/apply-now/77", "https://example.org/apply-now/77"),
        ("/apply-now/77", "/apply-now/77?next=other"),
        (
            "<li id=",
            '<link rel="canonical" href="https://www.myjobmag.co.ke/job/other"><li id=',
        ),
        ("<h2 id=", '<h2 id="job76">Second job</h2><h2 id='),
    ],
)
def test_link_must_belong_to_this_advert(before, after):
    spider = SiteSpider("myjobmag", use_postgres=True)
    html = PAGE.format(body=TRAVEL).replace(before, after)
    assert spider.parse_application_url(html, URL) is None


@pytest.mark.parametrize(
    "source,tag,css",
    [
        ("brighter_monday", "article", "job__details"),
        ("jobwebkenya", "div", "section single"),
        ("runinga", "article", "vce-single"),
        ("gov", None, None),
    ],
)
def test_role_sections_on_other_sources(db_session_factory, source, tag, css):
    raw = "About us\nWe provide marketing services\nResponsibilities\nLead HR and sales teams\nMinimum qualifications\nExcel\nPreferred skills\nSQL\nHow to apply\nContact finance"
    if tag:
        html = "".join(f"<p>{line}</p>" for line in raw.splitlines())
        html = f'<{tag} class="{css}"><div class="entry-content">{html}</div></{tag}>'
        assert SiteSpider(source, use_postgres=True).parse_content(html) == raw
    else:
        html = (
            "<main>"
            + "".join(f"<p>{line}</p>" for line in raw.splitlines())
            + "</main>"
        )
        assert _extract_page_content(html)[1] == raw
    with db_session_factory() as db:
        job = JobPost(
            source=source, title_raw="Coordinator", url=URL, description_raw=raw
        )
        db.add(job)
        db.commit()
        assert process_job_posts(db)["processed"] == 1
        data = job_detail(job.id, db)
        assert data["sections"]["preferred"] == ["SQL"]
        assert data["sections"]["required"] == ["Excel"]
        assert data["description"] == "Lead HR and sales teams"
        assert {s["name"] for s in data["skills"]} == {"hr", "sales", "excel", "sql"}
        assert not search_jobs(db, q="marketing")["results"]
        assert not match_reason(job, None, Preferences("marketing", (), None))
        assert not data["closing_date"] and not data["posted_at"]
        assert data["action"] == "listing"


def test_no_headings_no_invented_criteria():
    assert (
        split_vacancy(
            "We discuss requirements with the customer.\nNo other information."
        )
        is None
    )
    parsed = split_vacancy("Job description\n• General information only")
    assert not parsed.requirements() and "duties" not in parsed.groups


def test_coverage_counts_conflicts_and_does_not_export_raw_text():
    from app.evaluation.vacancy_coverage import coverage

    base = dict(
        source="myjobmag.co.ke",
        title_raw="Coordinator",
        description_raw="Experience3 yearsLocationNairobiJob FieldEducation",
        missing_location=True,
        missing_requirements=True,
    )
    rows = [
        base,
        dict(base, title_raw="Coordinator in Kisumu"),
        dict(base, missing_location=False, description_raw="Requirements\n• Excel"),
    ]
    assert coverage(rows) == {
        "myjobmag.co.ke": {
            "processed": 3,
            "blank_requirements": 3,
            "review_sections": 1,
            "no_recoverable_criteria": 2,
            "review_nairobi": 1,
            "location_conflict_or_unknown": 1,
        }
    }


def test_required_experience_and_preferred_education_keep_their_context():
    parsed = split_vacancy(
        "Requirements\nExperience: 3 years\nPreferred qualifications\nMaster's degree"
    )
    assert parsed.text("required") == "Experience: 3 years"
    assert parsed.text("preferred") == "Master's degree"
    assert "Master" not in parsed.masked("required")
