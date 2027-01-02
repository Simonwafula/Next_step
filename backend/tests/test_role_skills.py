"""EXTRACT-04: role-section skills, excluded publisher copy and alternatives.

Fixtures are synthetic adverts with generic employers. They follow the layouts
described in docs/vacancy-extraction-review.md without copying any listing.
"""

from __future__ import annotations

import pytest

from app.normalization import skillner_adapter
from app.normalization.role_skills import extract_role_skills, split_sections
from app.normalization.skills import extract_skills_detailed

FRONT_OFFICE = """Front Office Assistant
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
- Familiarity with travel software is an advantage
About Example Charity: We run sales and marketing programmes in 20 counties.
Job alert: Create job alert to get jobs like this.
Upload your CV and get matched to jobs.
How to apply: Apply now through our recruitment partner site.
"""

FRONT_OFFICE_ROLE_ONLY = """Responsibilities:
- Run reception and greet visitors
- Manage calls and correspondence
- Maintain confidential visitor records in the office database
- Coordinate purchasing, procurement and stock
Requirements:
- Bachelor's degree in a related field
- Two years as an administrative assistant
- Excellent oral and written communication
- Familiarity with travel software is an advantage
"""

RESERVATIONS = """Reservations Manager
Full-time, Nairobi
Responsibilities:
Lead reservations teams and manage complex travel bookings.
Work with partners and improve service levels.
Requirements:
At least seven years in a relevant travel role, including leadership.
Knowledge of East African destinations.
Experience with Tourplan or WETU reservation systems.
Sector qualification preferred.
About Example Safari Company: Our sales and marketing team sells tours worldwide.
How to apply: Send your application through our recruitment partner site.
"""

HR_ADVERT = """Human Resources Officer
Responsibilities:
Manage recruitment processes end to end.
Administer payroll and employee records.
Requirements:
Degree in human resources management.
Experience with talent acquisition.
About Example Bank: Recruit candidates with ease.
"""

SALES_ADVERT = """Sales Executive
Responsibilities:
Develop new business and manage key accounts.
Requirements:
Proven sales experience in FMCG.
Account management skills.
About Example Distributors: We are a fast-growing marketing agency.
"""

MARKETING_ADVERT = """Digital Marketing Specialist
Responsibilities:
Run social media campaigns and content marketing.
Requirements:
Experience with SEO and digital marketing.
How to apply: Apply now.
"""

INLINE_HEADING = """Accountant
Requirements: Accounting degree and CPA certification.
Responsibilities: Prepare monthly reports.
"""

ALTERNATIVE_HEADING = """Finance Officer
Selection Criteria
Bachelor's degree in finance.
Excel proficiency is an advantage.
"""

COLLAPSED_HEADINGS = (
    "Customer Assistant. Responsibilities: Run reception and greet visitors. "
    "Requirements: Two years in customer service."
)

PROSE_ONLY = (
    "We need a data analyst who knows SQL and Power BI. Upload your CV for job alerts."
)

COMPANY_ONLY = "About Example Charity: We run sales and marketing programmes."


@pytest.fixture(autouse=True)
def _pattern_mode(monkeypatch):
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "patterns")


def _section_kinds(text):
    return [(s["kind"], s["heading"]) for s in split_sections(text)]


def test_publisher_and_company_copy_is_not_a_role_skill():
    role = extract_role_skills(FRONT_OFFICE)
    assert role["mode"] == "role_sections"
    skills = set(role["skills"])
    assert {"reception", "database management", "procurement"} <= skills
    assert "communication" in skills
    assert "sales" not in skills
    assert "marketing" not in skills

    excluded = {item["value"]: item for item in role["excluded"]}
    assert excluded["sales"]["reason"] == "publisher_or_company_copy"
    assert excluded["sales"]["section"] == "company"
    assert excluded["marketing"]["reason"] == "publisher_or_company_copy"


def test_full_page_extraction_still_tags_company_copy():
    full = extract_skills_detailed(FRONT_OFFICE)
    assert "sales" in full
    assert "marketing" in full


def test_same_extractor_on_full_page_and_role_sections_agrees():
    full_role = extract_role_skills(FRONT_OFFICE)["skills"]
    role_only = extract_role_skills(FRONT_OFFICE_ROLE_ONLY)["skills"]
    assert set(full_role) == set(role_only)
    assert set(full_role) >= {"reception", "database management", "communication"}


def test_reception_database_and_travel_software_are_covered():
    skills = extract_role_skills(FRONT_OFFICE)["skills"]
    assert skills["reception"]["criterion"] == "duty"
    assert skills["database management"]["section"] == "duties"
    assert skills["travel reservation software"]["criterion"] == "preferred"


def test_alternatives_are_preserved_for_travel_software():
    skills = extract_role_skills(RESERVATIONS)["skills"]
    travel = skills["travel reservation software"]
    assert travel["alternatives"] == ["tourplan", "wetu"]
    assert travel["criterion"] == "required"
    assert "reservation systems" in skills
    assert "sales" not in skills
    assert "marketing" not in skills


def test_reservations_company_copy_is_reported_as_excluded():
    excluded = {item["value"] for item in extract_role_skills(RESERVATIONS)["excluded"]}
    assert {"sales", "marketing"} <= excluded


def test_evidence_and_offsets_point_at_source_text():
    for text in (FRONT_OFFICE, RESERVATIONS, HR_ADVERT, SALES_ADVERT):
        for name, entry in extract_role_skills(text)["skills"].items():
            assert entry["evidence"], name
            assert entry["start"] is not None, name
            assert text[entry["start"] : entry["end"]].lower() == (
                entry["evidence"].lower()
            ), name


def test_hr_positive_control_keeps_role_skill():
    skills = extract_role_skills(HR_ADVERT)["skills"]
    assert "hr" in skills
    assert skills["hr"]["criterion"] == "required"
    assert "marketing" not in skills


def test_sales_positive_control_keeps_role_skill():
    skills = extract_role_skills(SALES_ADVERT)["skills"]
    assert "sales" in skills
    assert "marketing" not in skills


def test_marketing_positive_control_keeps_role_skill():
    skills = extract_role_skills(MARKETING_ADVERT)["skills"]
    assert "marketing" in skills


def test_inline_requirements_heading_is_its_own_section():
    assert _section_kinds(INLINE_HEADING) == [
        ("unlabelled", None),
        ("requirements", "Requirements"),
        ("duties", "Responsibilities"),
    ]
    skills = extract_role_skills(INLINE_HEADING)["skills"]
    assert skills["accounting"]["section"] == "requirements"
    assert skills["accounting"]["criterion"] == "required"


def test_alternative_heading_selection_criteria_is_requirements():
    assert ("requirements", "Selection Criteria") in _section_kinds(ALTERNATIVE_HEADING)
    skills = extract_role_skills(ALTERNATIVE_HEADING)["skills"]
    assert skills["finance"]["criterion"] == "required"
    assert skills["excel"]["criterion"] == "preferred"


def test_glued_headings_after_sentence_end_are_split():
    assert _section_kinds(COLLAPSED_HEADINGS) == [
        ("unlabelled", None),
        ("duties", "Responsibilities"),
        ("requirements", "Requirements"),
    ]
    skills = extract_role_skills(COLLAPSED_HEADINGS)["skills"]
    assert skills["reception"]["section"] == "duties"
    assert skills["customer service"]["section"] == "requirements"


def test_prose_only_advert_uses_fallback_and_drops_boilerplate():
    role = extract_role_skills(PROSE_ONLY)
    assert role["mode"] == "unlabelled_fallback"
    assert {"sql", "power bi"} <= set(role["skills"])
    assert "customer service" not in role["skills"]


def test_company_only_text_yields_no_skills():
    role = extract_role_skills(COMPANY_ONLY)
    assert role["skills"] == {}
    excluded = {item["value"]: item["reason"] for item in role["excluded"]}
    assert excluded["sales"] == "publisher_or_company_copy"
    assert excluded["marketing"] == "publisher_or_company_copy"


def test_empty_input_is_reported_as_none():
    assert extract_role_skills("") == {"skills": {}, "excluded": [], "mode": "none"}
    assert extract_role_skills(None)["mode"] == "none"


def test_extraction_is_deterministic():
    assert extract_role_skills(RESERVATIONS) == extract_role_skills(RESERVATIONS)


@pytest.mark.parametrize(
    "term", ["receptionist", "front desk", "front office operations"]
)
def test_merged_reception_aliases_keep_the_full_evidence(term):
    text = f"Responsibilities\nSupport {term} during busy shifts."
    skill = extract_skills_detailed(text)["reception"]
    assert text[skill["start"] : skill["end"]] == term


def test_database_management_has_a_single_canonical_tag():
    skills = extract_skills_detailed("Database management")
    assert set(skills) & {"databases", "database management"} == {"database management"}


def _require_skillner():
    if not skillner_adapter._ensure_skillner_context():
        pytest.skip("SkillNER is not available")


def test_hybrid_skill_offsets_match_original_source(monkeypatch):
    _require_skillner()
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "hybrid")
    text = (
        "Requirements:\n"
        "- 7+ years of experience leading teams\n"
        "- Tourism training is an advantage\n"
        "- Working knowledge of SQL and Excel"
    )

    detailed = extract_skills_detailed(text)

    assert detailed
    for name, entry in detailed.items():
        assert entry["start"] is not None, name
        assert (
            text[entry["start"] : entry["end"]].lower() == entry["evidence"].lower()
        ), name


def test_hybrid_role_skill_offsets_point_at_source_text(monkeypatch):
    _require_skillner()
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "hybrid")
    text = (
        "Requirements:\n"
        "- 7+ years of experience leading teams\n"
        "- Tourism training is an advantage\n"
        "- Experience with Tourplan or WETU reservation systems"
    )

    role = extract_role_skills(text)

    assert role["skills"]
    for name, entry in role["skills"].items():
        assert entry["start"] is not None, name
        assert (
            text[entry["start"] : entry["end"]].lower() == entry["evidence"].lower()
        ), name


def test_hybrid_publisher_copy_keeps_skillner_offsets(monkeypatch):
    _require_skillner()
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "hybrid")

    role = extract_role_skills(RESERVATIONS)

    assert "sales" not in role["skills"]
    assert "marketing" not in role["skills"]
    excluded = {item["value"]: item for item in role["excluded"]}
    assert excluded["sales"]["reason"] == "publisher_or_company_copy"
    assert excluded["sales"]["section"] == "company"
    assert excluded["marketing"]["reason"] == "publisher_or_company_copy"


def test_hybrid_sql_aliases_collapse_to_one_canonical_skill(monkeypatch):
    _require_skillner()
    monkeypatch.setenv("SKILL_EXTRACTOR_MODE", "hybrid")

    detailed = extract_skills_detailed("Preferred skills\nSQL")

    assert "sql" in detailed
    assert not [name for name in detailed if name.startswith("sql (")]


def test_roundup_duties_resume_after_employer_copy():
    from app.normalization.vacancy import split_vacancy

    text = (
        "Why work at: Marketing services.\n"
        "Job Responsibilities and Professional Areas\n"
        "Provide leadership for the team.\n"
        "Application Requirements\nSubmit a curriculum vitae."
    )
    assert split_vacancy(text).text("duties") == "Provide leadership for the team."
    skills = extract_role_skills(text)["skills"]
    assert skills["leadership"]["criterion"] == "duty"
    assert not {"marketing", "teaching"}.intersection(skills)
