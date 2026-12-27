"""FE-01: public job detail, auth callback, dashboard and career tool audit fixes."""

import shutil
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import api_router
from app.db.database import get_db
from app.db.models import (
    JobEntities,
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleNorm,
)

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
NODE = shutil.which("node")


def _detail_app(db_session_factory):
    app = FastAPI()
    app.include_router(api_router, prefix="/api")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return app


def _seed_job(db_session_factory):
    db = db_session_factory()
    org = Organization(name="R&D <Lab>", sector="Research & Development")
    loc = Location(city="Nairobi", region="Nairobi", country="Kenya", raw="Nairobi")
    title = TitleNorm(family="data analyst", canonical_title="Data Analyst", aliases={})
    skill = Skill(name="Excel")
    db.add_all([org, loc, title, skill])
    db.flush()
    job = JobPost(
        source="fixture",
        url="https://example.org/job/1",
        source_url="https://example.org/listing/1",
        application_url="https://example.org/apply/1",
        title_raw="Data & Analytics Lead",
        first_seen=datetime(2026, 1, 20),
        last_seen=datetime(2026, 1, 21),
        org_id=org.id,
        location_id=loc.id,
        title_norm_id=title.id,
        description_raw="Paragraph <script>alert(1)</script>",
        requirements_raw="Excel\nSQL",
        salary_min=100000,
        salary_max=200000,
        currency="KES",
        seniority="mid",
        tenure="full-time",
    )
    db.add(job)
    db.flush()
    db.add_all(
        [
            JobSkill(job_post_id=job.id, skill_id=skill.id, confidence=0.9),
            JobEntities(
                job_id=job.id,
                entities={"datePosted": "2026-01-15T00:15:00+03:00"},
            ),
        ]
    )
    db.commit()
    job_id = job.id
    db.close()
    return job_id


def test_public_job_detail_exposes_publisher_date_and_safe_actions(db_session_factory):
    job_id = _seed_job(db_session_factory)
    app = _detail_app(db_session_factory)

    with TestClient(app) as client:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200, response.text
        payload = response.json()

        assert payload["id"] == job_id
        assert payload["posted_at"] == "2026-01-15"
        assert payload["first_seen"].startswith("2026-01-20")
        assert payload["action"] == "apply"
        assert payload["apply_url"] == f"/r/apply/{job_id}"
        assert payload["source_url"] == "https://example.org/listing/1"
        assert payload["application_url"] == "https://example.org/apply/1"
        assert payload["organization"]["sector"] == "Research & Development"
        assert payload["skills"] == [{"name": "Excel", "confidence": 0.9}]

        # A copied listing URL is not an application form.
        db = db_session_factory()
        job = db.get(JobPost, job_id)
        job.application_url = "https://example.org/listing/1"
        db.commit()
        db.close()
        listing = client.get(f"/api/jobs/{job_id}").json()
        assert listing["action"] == "listing"
        assert listing["application_url"] is None
        assert listing["apply_url"] == f"/r/apply/{job_id}"

        # No usable destination: no redirect target at all.
        db = db_session_factory()
        job = db.get(JobPost, job_id)
        job.application_url = None
        job.source_url = None
        job.url = "javascript:alert(1)"
        db.commit()
        db.close()
        missing = client.get(f"/api/jobs/{job_id}").json()
        assert missing["action"] is None
        assert missing["apply_url"] is None
        assert missing["source_url"] is None

        assert client.get("/api/jobs/999999").status_code == 404


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_job_detail_and_auth_callback_ui_behaviour():
    import subprocess

    script = FRONTEND.parent / "backend" / "tests" / "frontend_audit_ui.cjs"
    out = subprocess.run(
        [NODE, str(script)],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert "frontend audit UI checks passed" in out.stdout


def test_auth_callback_honors_safe_next_and_uses_external_script():
    html = (FRONTEND / "auth-callback.html").read_text(encoding="utf-8")
    assert "js/auth-callback.js" in html
    assert "<script>" not in html
    assert 'name="robots" content="noindex"' in html

    script = (FRONTEND / "js" / "auth-callback.js").read_text(encoding="utf-8")
    assert "safeLocalDestination" in script
    assert "nextstep_auth_next" in script
    assert "/admin.html" in script
    assert "/management.html" in script
    assert "/dashboard.html" in script
    assert "sessionStorage.removeItem(nextKey)" in script

    main_js = (FRONTEND / "js" / "main.js").read_text(encoding="utf-8")
    assert "nextstep_auth_next" in main_js
    assert "params.get('auth')" in main_js
    assert "authView === 'signin' || authView === 'signup' || next" in main_js


def test_job_detail_page_has_no_inline_handlers_and_loads_shared_helpers():
    html = (FRONTEND / "job-detail.html").read_text(encoding="utf-8")
    assert "onclick=" not in html
    for asset in ("js/sanitize.js", "js/session.js", "js/job-detail.js"):
        assert asset in html
    assert html.index("js/sanitize.js") < html.index("js/job-detail.js")
    assert html.index("js/session.js") < html.index("js/job-detail.js")
    script = (FRONTEND / "js" / "job-detail.js").read_text(encoding="utf-8")
    assert "posted_at" in script
    assert "First seen by NextStep" in script
    assert "job.apply_url" in script
    assert 'role="status"' in html or "data-auth-open" in html


def test_dashboard_upgrade_button_uses_checkout_and_no_inline_handlers():
    html = (FRONTEND / "dashboard.html").read_text(encoding="utf-8")
    js = (FRONTEND / "js" / "dashboard-ui.js").read_text(encoding="utf-8")
    assert "onclick=" not in html
    assert 'id="upgradeBtn"' in html
    assert "Upgrade to Professional" in html
    assert 'id="upgradeMessage"' in html
    assert 'aria-pressed="true"' in html
    assert "/users/subscription/checkout" in js
    assert "plan_code: 'professional_monthly'" in js
    assert "provider: 'paystack'" in js
    assert "index.html#results" not in js
    assert "data-edit-profile" in js
    assert "data-dashboard-action" in js
    assert (
        "const lastTab = localStorage.getItem('dashboard_active_tab') || 'market-fit';"
        in js
    )


def test_career_tools_expose_provenance_auth_header_and_plan_details():
    for page, script in (
        ("skills-gap-scan.html", "skills-gap-scan.js"),
        ("career-pathways.html", "career-pathways.js"),
    ):
        html = (FRONTEND / page).read_text(encoding="utf-8")
        js = (FRONTEND / "js" / script).read_text(encoding="utf-8")
        assert "data-auth-guest" in html
        assert "data-auth-user" in html
        assert "/users/subscription/plans" in js
        assert "intelligence_provenance" in js
        assert "provider: 'paystack'" in js
        assert "Upgrade to Professional" in js

    skills_html = (FRONTEND / "skills-gap-scan.html").read_text(encoding="utf-8")
    assert 'id="scanProvenance"' in skills_html
    skills_js = (FRONTEND / "js" / "skills-gap-scan.js").read_text(encoding="utf-8")
    assert "salary_sample_size" in skills_js

    pathways_html = (FRONTEND / "career-pathways.html").read_text(encoding="utf-8")
    assert 'value="data-scientist"' in pathways_html
    assert 'id="pathwayProvenance"' in pathways_html
    pathways_js = (FRONTEND / "js" / "career-pathways.js").read_text(encoding="utf-8")
    assert "market_data" in pathways_js


def test_navigation_toggles_guest_and_user_header_actions():
    nav = (FRONTEND / "js" / "navigation.js").read_text(encoding="utf-8")
    assert "data-auth-guest" in nav
    assert "data-auth-user" in nav


def test_payment_callback_has_metadata_reference_retry_and_support():
    html = (FRONTEND / "payment-callback.html").read_text(encoding="utf-8")
    assert '<meta name="description"' in html
    assert (
        '<link rel="canonical" href="https://nextstep.co.ke/payment-callback.html">'
        in html
    )
    assert 'property="og:url"' in html
    assert 'id="retryBtn"' in html
    assert 'id="paymentReference"' in html
    assert "hello@nextstep.co.ke" in html
    assert "js/payment-callback.js" in html
    js = (FRONTEND / "js/payment-callback.js").read_text(encoding="utf-8")
    assert "checkStatus(" in js
    assert "/payments/paystack/status" in js
    assert "params.get('reference')" in js
    assert "js/navigation.js" in html


def test_beta_admin_requires_admin_session_and_has_no_inline_handlers():
    html = (FRONTEND / "beta-admin.html").read_text(encoding="utf-8")
    assert "onclick=" not in html
    assert "onchange=" not in html
    assert "onkeyup=" not in html
    assert 'src="js/session.js"' in html
    assert "adminSession.requestJson" in html
    assert "Authorization: `Bearer ${auth.access_token}`" in html
    assert "/auth/me" in html
    assert "is_admin" in html
    assert "data-admin-refresh" in html
    assert "data-admin-bulk" in html
    assert "adminRequest('/beta/stats')" in html
    assert "adminRequest('/beta/users?limit=50')" in html


def test_beta_signup_page_restores_submit_button_and_reports_server_message():
    html = (FRONTEND / "beta.html").read_text(encoding="utf-8")
    assert "finally {" in html
    assert "submitBtn.disabled = false;" in html
    assert "submitBtn.textContent = '🚀 Join Beta Program';" in html
    assert "data.message" in html
    assert "spots_remaining" in html
    assert "instant access" not in html
    assert 'role="status"' in html
    assert 'role="alert"' in html


def test_error_and_private_pages_have_safe_navigation_and_noindex():
    access = (FRONTEND / "403.html").read_text(encoding="utf-8")
    assert 'href="/?auth=signin"' in access
    assert 'href="/?signin"' not in access
    for name in (
        "403.html",
        "404.html",
        "500.html",
        "dashboard.html",
        "admin.html",
        "beta-admin.html",
        "management.html",
        "reset.html",
        "auth-callback.html",
        "payment-callback.html",
    ):
        html = (FRONTEND / name).read_text(encoding="utf-8")
        assert '<meta name="robots" content="noindex">' in html, name
        assert '<meta name="description"' in html, name


def test_career_tool_upgrade_errors_stay_visible_and_ladder_shows_salary_provenance():
    pathways_js = (FRONTEND / "js" / "career-pathways.js").read_text(encoding="utf-8")
    assert "pathwayUpgradeError" in pathways_js
    assert "salary_sample_size" in pathways_js
    assert "salary_low_confidence" in pathways_js
    assert "limited salary data" in pathways_js

    skills_js = (FRONTEND / "js" / "skills-gap-scan.js").read_text(encoding="utf-8")
    assert "upgradeError" in skills_js
    # session/requestJson must be defined before getAuth uses them
    assert skills_js.index("const session =") < skills_js.index("const getAuth")
    assert "salary_sample_size" in skills_js


def test_search_cards_link_titles_to_public_job_detail():
    main_js = (FRONTEND / "js" / "main.js").read_text(encoding="utf-8")
    assert "job-detail.html?id=" in main_js
    assert "result-title" in main_js
    seeker = (FRONTEND / "styles" / "seeker.css").read_text(encoding="utf-8")
    assert ".result-card .result-title a" in seeker
