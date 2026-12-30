"""EXTRACT-05: deterministic extraction quality audit.

Fixtures are synthetic adverts with generic employers. They reproduce the stored
failure modes described in docs/vacancy-extraction-review.md (collapsed text,
empty requirements, retained boilerplate and CV promotion, publisher-only
skills, listing-only destinations) and clean positive controls.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from typer.testing import CliRunner

import cli
from app.db.models import Organization, JobEntities, JobPost, JobSkill, Skill
from app.normalization.text_segmentation import clean_description
from app.services.extraction_quality import (
    audit_database,
    check_application_destination,
    check_unsupported_evidence_spans,
    check_unsupported_skills,
    validate_job,
)

FRONT_OFFICE_RAW = """Front Office Assistant
Job Type: Full-time
Location: Nairobi
Responsibilities:
- Run reception and greet visitors
- Manage calls and correspondence
- Maintain confidential visitor records in the office database
- Coordinate purchasing, procurement and stock
Requirements:
- Bachelor's degree in a related field
- Two years as an administrative assistant
- Excellent oral and written communication
About Example Charity: Our HR team supports 20 counties.
Job alert: Create job alert to get jobs like this.
Professional CV writing service available from us.
Upload your CV and get matched to jobs.
Apply now through our recruitment partner site.
"""

RESERVATIONS_RAW = """Reservations Manager
Job Type: Full-time
Responsibilities:
- Lead reservations teams and manage complex travel bookings
- Work with partners and improve service levels
Requirements:
- At least seven years in a relevant travel role
- Experience with Tourplan or WETU reservation systems
- Sector qualification preferred
About Example Safari Company: Our sales and marketing team sells tours worldwide.
Apply through our recruitment partner site.
"""

HR_RAW = """Human Resources Officer
Job Type: Full-time
Responsibilities:
- Manage recruitment processes end to end
- Administer payroll and employee records
Requirements:
- Degree in human resources management
- Experience with talent acquisition
- Knowledge of labour law is an advantage
Posted 20 December 2026. Closing date 8 January 2027.
"""

MARKETING_RAW = """Digital Marketing Specialist
Job Type: Full-time
Responsibilities:
- Run social media campaigns
- Manage the content marketing calendar
Requirements:
- Experience with SEO and digital marketing
- Google Analytics is preferred
Posted 20 December 2026.
"""

SALES_RAW = """Sales Executive
Job Type: Full-time
Responsibilities:
- Develop new business and manage key accounts
Requirements:
- Proven sales experience in FMCG
- Account management skills
Posted 20 December 2026.
"""

INLINE_RAW = """Accountant
Requirements: CPA certification
Responsibilities:
- Prepare monthly reports
"""

ALTERNATIVE_RAW = """Finance Officer
Selection Criteria
- Bachelor's degree in finance
- Excel is an advantage
"""

PROSE_RAW = """Finance Officer
We need someone who must be able to work under pressure and minimum supervision.
Apply by email to the recruitment office.
"""

PREFERRED_RAW = """Travel Consultant
Requirements:
- At least seven years in travel
- Experience with Tourplan is an advantage.
"""

EXPERIENCE_RAW = """Clerk
Requirements:
- 2 years experience in admin
- 7 years experience in travel
"""

PUBLISHER_SOURCES = (
    "myjobmag.co.ke",
    "brightermonday.co.ke",
    "jobwebkenya.com",
    "runinga.com",
)


def _job(**fields) -> JobPost:
    base = {
        "id": 1,
        "source": "myjobmag.co.ke",
        "url": "https://example.test/job/1",
        "source_url": "https://www.myjobmag.co.ke/job/front-office-assistant-1",
        "title_raw": "Front Office Assistant",
        "description_raw": None,
        "description_clean": None,
        "requirements_raw": None,
        "application_url": None,
        "location_id": None,
        "tenure": None,
        "is_active": True,
    }
    base.update(fields)
    return JobPost(**base)


def _checks(result) -> set[str]:
    return {finding.check for finding in result.findings}


def _errors(result) -> set[str]:
    return {f.check for f in result.findings if f.severity == "error"}


def _control(raw: str, title: str, requirements: str | None, skills: list[str]):
    org = Organization(name="Example Organisation")
    job = _job(
        id=10,
        title_raw=title,
        description_raw=raw,
        description_clean=clean_description(raw),
        requirements_raw=requirements,
        location_id=3,
        tenure="full-time",
        application_url="https://jobs.example-careers.test/apply/role",
        source_url="https://www.myjobmag.co.ke/job/role-10",
    )
    job.organization = org
    skills_list = [{"name": name} for name in skills]
    return job, skills_list


def test_front_office_stored_failures_are_reported_with_reasons():
    job = _job(
        id=3991,
        title_raw="Front Office Assistant",
        description_raw=FRONT_OFFICE_RAW,
        description_clean=" ".join(FRONT_OFFICE_RAW.split()),
    )
    skills = [{"name": n} for n in ("communication", "hr", "logistics", "procurement")]
    result = validate_job(job, skills=skills)

    assert result.passed is False
    assert {
        "missing_requirements",
        "collapsed_description",
        "lost_bullet_lists",
        "publisher_boilerplate",
        "cv_promotion",
        "publisher_copy_skill",
        "unsupported_skill",
        "missing_employer",
        "missing_location",
        "missing_tenure",
        "listing_fallback_only",
    } <= _checks(result)

    copy_skill = next(f for f in result.findings if f.check == "publisher_copy_skill")
    assert "'hr'" in copy_skill.message
    assert copy_skill.recommendation
    assert result.score < 0.5


def test_reservations_stored_failures_flag_missing_requirements_and_copy_sales():
    job = _job(
        id=3990,
        title_raw="Reservations Manager",
        source_url="https://www.myjobmag.co.ke/job/reservations-manager-3990",
        description_raw=RESERVATIONS_RAW,
        description_clean=" ".join(RESERVATIONS_RAW.split()),
    )
    skills = [{"name": n} for n in ("sales", "marketing", "reservation systems")]
    result = validate_job(job, skills=skills)

    assert "missing_requirements" in _errors(result)
    copy_only = {
        f.evidence.lower() for f in result.findings if f.check == "publisher_copy_skill"
    }
    assert any("sales" in evidence for evidence in copy_only)
    assert any("marketing" in evidence for evidence in copy_only)
    unsupported = [f for f in result.findings if f.check == "unsupported_skill"]
    assert not any("reservation systems" in f.message for f in unsupported)


def test_inline_requirements_heading_is_reported_with_its_span():
    job = _job(
        title_raw="Accountant",
        description_raw=INLINE_RAW,
        description_clean=clean_description(INLINE_RAW),
    )
    result = validate_job(job)
    finding = next(f for f in result.findings if f.check == "missing_requirements")
    assert finding.severity == "error"
    assert INLINE_RAW[finding.span_start : finding.span_end].startswith("CPA")


def test_alternative_selection_criteria_heading_counts_as_requirements():
    job = _job(
        title_raw="Finance Officer",
        description_raw=ALTERNATIVE_RAW,
        description_clean=clean_description(ALTERNATIVE_RAW),
    )
    result = validate_job(job)
    finding = next(f for f in result.findings if f.check == "missing_requirements")
    assert "Selection Criteria" in finding.message


def test_prose_with_requirement_words_but_no_heading_is_not_flagged():
    job = _job(
        title_raw="Finance Officer",
        description_raw=PROSE_RAW,
        description_clean=clean_description(PROSE_RAW),
    )
    assert "missing_requirements" not in _checks(validate_job(job))


@pytest.mark.parametrize(
    ("raw", "title", "requirements", "skills"),
    [
        (
            HR_RAW,
            "Human Resources Officer",
            "Degree in human resources management\n"
            "Experience with talent acquisition\nKnowledge of labour law is an advantage",
            ["hr"],
        ),
        (
            MARKETING_RAW,
            "Digital Marketing Specialist",
            "Experience with SEO and digital marketing\nGoogle Analytics is preferred",
            ["marketing"],
        ),
        (
            SALES_RAW,
            "Sales Executive",
            "Proven sales experience in FMCG\nAccount management skills",
            ["sales"],
        ),
    ],
    ids=["hr", "marketing", "sales"],
)
def test_genuine_vacancy_controls_pass_without_errors(raw, title, requirements, skills):
    job, skill_list = _control(raw, title, requirements, skills)
    result = validate_job(job, skills=skill_list)
    assert result.passed is True, [f.to_dict() for f in result.findings]
    assert _errors(result) == set()
    assert result.criteria["required"] >= 1


def test_preferred_criterion_stored_without_its_wording_is_flagged():
    job = _job(
        title_raw="Travel Consultant",
        description_raw=PREFERRED_RAW,
        description_clean=clean_description(PREFERRED_RAW),
        requirements_raw="At least seven years in travel\nExperience with Tourplan",
    )
    result = validate_job(job)
    finding = next(
        f for f in result.findings if f.check == "preferred_stored_as_required"
    )
    assert "Tourplan is an advantage" in finding.evidence

    kept = _job(
        title_raw="Travel Consultant",
        description_raw=PREFERRED_RAW,
        description_clean=clean_description(PREFERRED_RAW),
        requirements_raw="At least seven years in travel\n"
        "Experience with Tourplan is an advantage.",
    )
    assert "preferred_stored_as_required" not in _checks(validate_job(kept))


def test_conflicting_experience_requirements_are_flagged():
    job = _job(
        title_raw="Clerk",
        description_raw=EXPERIENCE_RAW,
        description_clean=clean_description(EXPERIENCE_RAW),
        requirements_raw="2 years experience in admin\n7 years experience in travel",
    )
    result = validate_job(job)
    assert "inconsistent_experience" in _checks(result)


def test_unsupported_entity_evidence_is_reported():
    findings = check_unsupported_evidence_spans(
        {
            "employer": {"value": "Example Bank", "evidence": "Hiring team"},
            "location": {"value": "Nairobi", "evidence": ""},
        }
    )
    checks = {f.check for f in findings}
    assert checks == {"unsupported_entity_evidence", "missing_entity_evidence"}


def test_unsupported_skill_check_uses_role_sections_only():
    findings = check_unsupported_skills(
        FRONT_OFFICE_RAW, None, [{"name": "hr"}, {"name": "communication"}]
    )
    copy_only = [f for f in findings if f.check == "publisher_copy_skill"]
    assert [f.message for f in copy_only] == [
        "Skill 'hr' is supported only by company or site copy, "
        "not by duties or requirements."
    ]
    assert not any("communication" in f.message for f in findings)


def test_application_link_to_another_vacancy_is_flagged():
    job = _job(
        application_url="https://www.myjobmag.co.ke/apply-now/kiambu-accounts-officer-2"
    )
    findings = check_application_destination(job)
    assert [f.check for f in findings] == ["application_destination_mismatch"]


def test_application_link_for_the_same_vacancy_is_not_flagged():
    job = _job(
        application_url="https://www.myjobmag.co.ke/apply-now/front-office-assistant-1"
    )
    assert check_application_destination(job) == []


def test_listing_repeated_as_application_is_flagged():
    job = _job(
        application_url="https://www.myjobmag.co.ke/job/front-office-assistant-1"
    )
    findings = check_application_destination(job)
    assert [f.check for f in findings] == ["listing_fallback_only"]


def test_off_host_application_is_reported_as_unverified():
    job = _job(application_url="https://recruiter.example.test/apply/42")
    findings = check_application_destination(job)
    assert [f.check for f in findings] == ["application_destination_unverified"]
    assert findings[0].severity == "info"


def _insert_job(db, job_id: int, source: str, raw: str) -> None:
    db.add(
        JobPost(
            id=job_id,
            source=source,
            url=f"https://{source}/job/{job_id}",
            source_url=f"https://www.{source}/job/{job_id}",
            title_raw="Sales Executive",
            description_raw=raw,
            description_clean=clean_description(raw),
            requirements_raw="Proven sales experience in FMCG\nAccount management skills",
            location_id=3,
            tenure="full-time",
            application_url="https://jobs.example-careers.test/apply/role",
            is_active=True,
            processed_at=datetime(2026, 12, 29, 9, 0, 0),
        )
    )


@pytest.fixture()
def seeded_db(db_session_factory):
    db = db_session_factory()
    for index, source in enumerate(PUBLISHER_SOURCES, start=1):
        _insert_job(db, index, source, SALES_RAW)
    db.add(
        JobEntities(
            job_id=1,
            entities={"employer": {"value": "Example Co", "evidence": "Hiring team"}},
        )
    )
    skill = Skill(name="sales")
    db.add(skill)
    db.flush()
    db.add(JobSkill(job_post_id=1, skill_id=skill.id, confidence=0.7))
    db.commit()
    yield db
    db.close()


def test_audit_reports_every_known_publisher_separately(seeded_db):
    report = audit_database(seeded_db, limit=None)
    assert report["read_only"] is True
    assert report["rows_in"] == len(PUBLISHER_SOURCES)
    sources = [entry["source"] for entry in report["summary"]["by_source"]]
    assert sorted(sources) == sorted(PUBLISHER_SOURCES)
    for entry in report["summary"]["by_source"]:
        assert entry["total"] == 1
        assert 0.0 <= entry["average_score"] <= 1.0


def test_audit_filters_by_source_and_limit(seeded_db):
    only = audit_database(seeded_db, source="runinga.com", limit=None)
    assert only["rows_in"] == 1
    assert only["summary"]["by_source"][0]["source"] == "runinga.com"
    capped = audit_database(seeded_db, limit=2)
    assert capped["rows_in"] == 2


def test_audit_is_read_only_and_deterministic(seeded_db):
    before = [
        (j.id, j.description_clean, j.quality_score, j.processed_at)
        for j in seeded_db.query(JobPost).order_by(JobPost.id)
    ]
    first = audit_database(seeded_db, limit=None, include_jobs=True)
    second = audit_database(seeded_db, limit=None, include_jobs=True)
    after = [
        (j.id, j.description_clean, j.quality_score, j.processed_at)
        for j in seeded_db.query(JobPost).order_by(JobPost.id)
    ]
    assert first == second
    assert before == after


def test_audit_cli_prints_json_and_writes_no_rows(seeded_db, monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "SessionLocal", lambda: seeded_db)
    runner = CliRunner()
    result = runner.invoke(cli.app, ["quality-audit", "--source", "jobwebkenya.com"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["read_only"] is True
    assert payload["summary"]["by_source"][0]["source"] == "jobwebkenya.com"

    out = tmp_path / "audit.json"
    result = runner.invoke(cli.app, ["quality-audit", "--out", str(out), "--details"])
    assert result.exit_code == 0, result.output
    written = json.loads(out.read_text(encoding="utf-8"))
    assert len(written["jobs"]) == len(PUBLISHER_SOURCES)
