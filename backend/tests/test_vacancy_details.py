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


def test_current_runinga_list_and_roundup():
    spider = SiteSpider("runinga", use_postgres=True)
    page = """<article class="post-card category-jobs-in-kenya">
    <h2 class="post-card__title"><a href="https://runinga.com/example/">Vacancies</a></h2></article>"""
    assert list(spider.parse_listings(page)) == [
        ("Vacancies", "https://runinga.com/example/")
    ]
    advert = """<article class="single-post"><div class="entry-content">
    <p>Several positions</p><h2>Application Requirements</h2><ul><li>Clearance</li></ul>
    <h2>How to Apply for Example Jobs</h2><p>Send your CV</p></div></article>"""
    vacancy = split_vacancy(spider.parse_content(advert))
    assert vacancy.text("required") == "Clearance"
    assert not vacancy.text("duties")


def test_current_publisher_boundaries_and_long_html():
    role = "<h2>Duties and Responsibilities</h2><p>Plan classes</p><p>Other Skills And Competencies</p><p>Excel</p>"
    raw = SiteSpider("brighter_monday", use_postgres=True).parse_content(
        f'<article class="job__details"><p>Share link</p><p>Job descriptions &amp; requirements</p>{role}{role}<p>Log In and Apply</p><p>Report Job</p></article>'
    )
    vacancy = split_vacancy(raw)
    assert "Share link" not in raw
    assert vacancy.text("duties") == "Plan classes"
    assert vacancy.text("skills") == "Excel"
    jobweb = SiteSpider("jobwebkenya", use_postgres=True).parse_content(
        """<div class="section single"><p>Resubmit your Resume Today</p><h2>Job Description</h2>
        <p>Requirements</p><p>Essential</p><p>CPA</p><p>Desirable</p><p>SQL</p>
        <p>Don't Keep Share!:</p><p>Tweet</p></div>"""
    )
    assert "Resume" not in jobweb
    vacancy = split_vacancy(jobweb)
    assert vacancy.text("required") == "CPA"
    assert vacancy.text("preferred") == "SQL"
    _, raw = _extract_page_content(
        "<article><h2>Job Purpose</h2><p>"
        + "Budgeting. " * 500
        + "</p><p>Academic Background</p><p>Degree</p><p>Work Experience</p><p>3 years</p>"
        "<p>Application Form</p><form>Upload CV</form></article>"
    )
    assert "Upload CV" not in raw
    assert split_vacancy(raw).text("required") == "Degree\n3 years"
    vacancy = split_vacancy("Mission Description\nManage operations\nProfile\nDiploma")
    assert vacancy.text("duties") == "Manage operations"
    assert vacancy.text("required") == "Diploma"


def test_expired_myjobmag_listing_is_preserved_for_research(
    monkeypatch, db_session_factory
):
    from types import SimpleNamespace
    from app.scrapers.vacancy import myjobmag_expiry_evidence

    closed = '<div id="expired-suggestion-jobs">Oops! It seems this job from Example has expired</div>'
    assert myjobmag_expiry_evidence(closed)
    assert myjobmag_expiry_evidence(closed.replace("from Example", ""))
    assert not myjobmag_expiry_evidence("<p>This job has expired</p>")
    spider = SiteSpider("myjobmag", use_postgres=True, max_pages=1)
    listing = '<li class="mag-b"><a href="/job/expired">Closed</a><a href="/job/current">Current</a></li>'

    def fetch(url):
        content = (
            listing
            if "page" in url
            else (closed if "expired" in url else "") + PAGE.format(body=OFFICE)
        )
        return SimpleNamespace(status_code=200, text=content)

    batch = []
    monkeypatch.setattr(spider, "fetch", fetch)
    persist = spider.db.batch_insert
    monkeypatch.setattr(spider.db, "connect", lambda: None)
    monkeypatch.setattr(
        spider.db, "batch_insert", lambda rows: batch.extend(rows) or len(rows)
    )
    assert spider.run() == 2
    assert [r[0] for r in batch] == ["Closed", "Current"]
    assert spider.stats["expired_observed"] == 1
    with db_session_factory() as db:
        spider.db.session = db
        assert persist(batch) == 2
        archived = db.query(JobPost).filter_by(title_raw="Closed").one()
        assert archived.is_active and archived.description_raw
        assert archived.expiry_evidence == "this job from Example has expired"
        detail = job_detail(archived.id, db)
        assert detail["publisher_expired"] and detail["apply_url"] is None
        assert [row["title"] for row in search_jobs(db)["results"]] == ["Current"]
        assert db.query(JobPost).filter(JobPost.is_active.is_(True)).count() == 2
        # Re-fetching an existing vacancy preserves its original evidence.
        before = batch[1]
        assert persist([(*before[:2], "new text", None, archived.expiry_evidence)]) == 0
        current = db.query(JobPost).filter_by(title_raw="Current").one()
        assert current.description_raw == before[2] and current.expiry_observed_at
        assert not search_jobs(db)["results"]


def test_graduate_programs_and_alerts_exclude_confirmed_closures(db_session_factory):
    from datetime import datetime

    from app.api.routes import graduate_programs
    from app.services.job_alert_service import match_alert_jobs

    with db_session_factory() as db:
        for name, expiry in (("Closed", datetime.utcnow()), ("Current", None)):
            db.add(
                JobPost(
                    title_raw=f"Graduate Analyst {name}",
                    url=f"https://example.org/{name}",
                    source="test",
                    expiry_observed_at=expiry,
                )
            )
        db.commit()
        programs = graduate_programs(location=None, sector=None, db=db)
        matches = match_alert_jobs(db, query="Analyst")
        for group in (programs["graduate_programs"], matches):
            assert [item["title"] for item in group] == ["Graduate Analyst Current"]


@pytest.mark.parametrize(
    "raw",
    [
        "About us: Marketing services. Duties: Use Excel. Preferred skills: SQL. How to apply: Contact sales",
        "Requirements: SQL. Company profile: Marketing services. Duties: Use Excel. Method of application: Contact sales",
        "About us: Marketing services\nDuties: Use Excel\nPreferred skills: SQL\nHow to apply: Contact sales",
        "Company profile\nMarketing services\nDuties and Responsibilities\nUse Excel\nRequirements for Appointment\nSQL\nMethod of Application\nContact sales",
        "Job Description\nUse Excel\nWhat you’ll need\nSQL\nAbout Example Ltd: Marketing and sales",
    ],
)
def test_role_skill_boundaries_and_stale_links(db_session_factory, raw):
    from app.services.extraction_quality import check_unsupported_skills

    with db_session_factory() as db:
        job = JobPost(
            source="synthetic",
            title_raw="Analyst",
            url=URL,
            description_raw="Requirements\nMarketing and sales",
        )
        db.add(job)
        db.commit()
        assert process_job_posts(db)["processed"] == 1
        job.description_raw = raw
        db.commit()
        for _ in range(2):
            assert process_job_posts(db, only_unprocessed=False)["processed"] == 1
            current = db.query(JobEntities).one().skills
            names = {item["value"] for item in current}
            assert {"excel", "sql"} <= names
            assert not names & {"sales", "marketing"}
            for item in current:
                assert (
                    raw[item["start"] : item["end"]].lower() == item["evidence"].lower()
                )
            # Historical links survive reprocessing until EXTRACT-03 reconciliation.
            links = job_detail(job.id, db)["skills"]
            assert {"sales", "marketing", "excel", "sql"} <= {s["name"] for s in links}
            findings = check_unsupported_skills(raw, None, links)
            assert {
                f.evidence.lower()
                for f in findings
                if f.check == "publisher_copy_skill"
            } == {"sales", "marketing"}
            assert not any(f.check == "unsupported_skill" for f in findings)


def test_inline_headings_keep_preference_and_repeated_word_offsets():
    from app.normalization.role_skills import extract_role_skills
    from app.services.extraction_quality import criteria_summary

    raw = "About the role: Use Excel\nSkills: Skills assessment\nPreferred skills: SQL"
    vacancy = split_vacancy(raw)
    assert vacancy.text("overview") == "Use Excel"
    assert vacancy.groups["skills"][0]["start"] == raw.index("Skills assessment")
    assert vacancy.text("preferred") == "SQL"
    role = extract_role_skills(raw)["skills"]
    assert role["sql"]["criterion"] == "preferred"
    assert "excel" in role
    assert criteria_summary("Preferred skills: SQL") == {"required": 0, "preferred": 1}
    assert criteria_summary("About the role: Use Excel") == {
        "required": 0,
        "preferred": 0,
    }


def test_same_line_sections_preserve_offsets_and_plain_prose():
    from app.normalization.role_skills import extract_role_skills

    raw = "About us: Marketing.  Duties & Responsibilities: Use Excel.\tWhat you’ll need: SQL. Preferred: Python. How to apply: Contact sales"
    vacancy = split_vacancy(raw)
    assert vacancy.text("duties") == "Use Excel."
    assert vacancy.text("required") == "SQL."
    assert vacancy.text("preferred") == "Python."
    for items in vacancy.groups.values():
        for item in items:
            assert raw[item["start"] : item["end"]] == item["value"]
    skills = extract_role_skills(raw)["skills"]
    assert skills["python"]["criterion"] == "preferred"
    assert skills["excel"]["criterion"] == "duty"
    assert skills["sql"]["criterion"] == "required"
    assert not {"marketing", "sales"} & skills.keys()
    prose = "Document requirements: SQL. Skills improve with practice."
    assert split_vacancy("Duties: " + prose).text("duties") == prose


def test_expiry_recheck_cli_is_bounded_and_repeatable(monkeypatch, db_session_factory):
    import json
    import httpx
    import cli
    from typer.testing import CliRunner
    from app.scrapers import expiry

    urls = [
        URL,
        URL + "2",
        URL + "3",
        URL + "4",
        URL + "5",
        "https://www.myjobmag.co.ke.example.org/job/6",
        URL + "7",
        URL + "8",
        URL + "9",
    ]
    with db_session_factory() as db:
        for index, url in enumerate(urls, 1):
            db.add(
                JobPost(
                    id=index,
                    title_raw="Analyst",
                    source="fixture",
                    url=url,
                    description_raw="Original text",
                )
            )
        db.commit()

    checked = []
    banner = '<div id="expired-suggestion-jobs">This job has expired</div>'

    def publisher(request):
        url = str(request.url)
        checked.append(url)
        if url == urls[1]:
            return httpx.Response(302, headers={"Location": urls[0]})
        if url == urls[2]:
            return httpx.Response(200, text="This job has expired")
        if url == urls[3]:
            raise httpx.ReadTimeout("timeout")
        if url == urls[4]:
            return httpx.Response(200, text=banner + " " * 100)
        if url == urls[6]:
            return httpx.Response(429)
        return httpx.Response(200, text=banner)

    client = httpx.Client
    monkeypatch.setattr(
        expiry.httpx,
        "Client",
        lambda **kw: client(transport=httpx.MockTransport(publisher), **kw),
    )
    monkeypatch.setattr(expiry, "sleep", lambda _: None)
    monkeypatch.setattr(expiry, "MAX_BYTES", 100)
    monkeypatch.setattr(cli, "SessionLocal", db_session_factory)
    runner = CliRunner()

    def invoke(*args):
        result = runner.invoke(cli.app, ["recheck-expiry", *args])
        assert result.exit_code == 0, result.output
        return json.loads(result.output)

    trial = invoke("1", "1", "2", "3", "4", "5", "6", "7", "8")
    assert trial["dry_run"] and not trial["updated"]
    assert checked == urls[:5] + [urls[6]]
    assert trial["statuses"] == {
        "1": "expired",
        "2": "http_302",
        "3": "unconfirmed",
        "4": "fetch_failed",
        "5": "oversize",
        "6": "unsupported",
        "7": "http_429",
        "8": "not_checked",
    }
    assert invoke("1", "--apply")["updated"] == [1]
    assert invoke("1", "--apply")["statuses"] == {"1": "ineligible"}
    assert checked.count(URL) == 2
    with db_session_factory() as db:
        job = db.get(JobPost, 1)
        assert job.expiry_evidence == "This job has expired" and job.expiry_observed_at
        assert job.is_active and job.description_raw == "Original text"
        assert db.query(JobPost).filter(JobPost.available_to_seekers()).count() == 8
    with pytest.raises(ValueError):
        expiry.recheck_expiry(db_session_factory, list(range(1, 62)))


def test_expiry_recheck_protects_concurrent_edits(monkeypatch, db_session_factory):
    from app.scrapers import expiry

    with db_session_factory() as db:
        db.add(JobPost(id=1, title_raw="Analyst", source="fixture", url=URL))
        db.commit()

    def change_url(client, url):
        with db_session_factory() as db:
            db.get(JobPost, 1).url = URL + "-replacement"
            db.commit()
        return "expired", "This job has expired"

    monkeypatch.setattr(expiry, "_check_page", change_url)
    result = expiry.recheck_expiry(db_session_factory, [1], apply=True)
    assert result["statuses"] == {1: "changed_since_read"}
    assert not result["updated"]
    with db_session_factory() as db:
        assert db.get(JobPost, 1).expiry_observed_at is None


def test_directory_redirect_is_not_expiry(monkeypatch, db_session_factory):
    import httpx
    from app.scrapers import expiry
    from app.services.job_links import destination

    root = expiry.BM_ORIGIN
    listing = root + "/listings/"
    targets = {
        "a": "/listings/new",
        "new": "/jobs",
        "b": "https://example.org/jobs",
        "c": "/jobs?filter=all",
        "d": "/listings/d",
        "e": "/jobs",
        "f": "/jobs",
    }

    def publisher(request):
        assert request.url.host == "www.brightermonday.co.ke"
        name = request.url.path.split("/")[-1]
        if name == "jobs":
            return httpx.Response(200)
        return httpx.Response(
            302 if name == "e" else 301, headers={"Location": targets[name]}
        )

    client = httpx.Client
    monkeypatch.setattr(
        expiry.httpx,
        "Client",
        lambda **kw: client(transport=httpx.MockTransport(publisher), **kw),
    )
    monkeypatch.setattr(expiry, "sleep", lambda _: None)
    ids = list(range(1, 7))
    with db_session_factory() as db:
        for i, name in enumerate("abcdef", 1):
            db.add(
                JobPost(
                    id=i,
                    title_raw="Analyst",
                    source="fixture",
                    url=listing + name,
                    application_url="https://example.org/form" if i == 6 else None,
                )
            )
        db.commit()
    assert expiry.recheck_expiry(db_session_factory, ids)["updated"] == []
    result = expiry.recheck_expiry(db_session_factory, ids, apply=True)
    assert result["updated"] == [1]
    assert result["statuses"][6] == "ineligible"
    assert not expiry.recheck_expiry(db_session_factory, ids, apply=True)["updated"]
    with db_session_factory() as db:
        job = db.get(JobPost, 1)
        assert job.directory_observed_at and job.is_active and not job.expiry_evidence
        assert destination(job) == (None, None)
        detail = job_detail(1, db)
        assert detail["listing_redirected"] and not detail["publisher_expired"]
        assert not detail["apply_url"]
        assert db.query(JobPost).filter(JobPost.available_to_seekers()).count() == 5
        job.application_url = "https://example.org/recovered"
        db.commit()
        assert destination(job) == (job.application_url, "apply")
        assert not job_detail(1, db)["listing_redirected"]
        assert db.query(JobPost).filter(JobPost.available_to_seekers()).count() == 6
