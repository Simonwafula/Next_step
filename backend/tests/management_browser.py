"""Exercise the real API and management page on disposable SQLite only."""

import json
import os
import shutil
import socket
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import expect, sync_playwright


def check(origin, tokens):
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
        page = browser.new_page()
        page.set_default_timeout(6000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("https://**", lambda route: route.abort())
        page.goto(origin + "/management.html")
        expect(page.locator("#notice")).to_contain_text("Sign in")
        expect(page.locator("#workspace")).to_be_hidden()

        def sign_in(role):
            page.evaluate(
                "(data) => localStorage.setItem('nextstep_auth', JSON.stringify(data))",
                tokens[role],
            )
            page.reload()

        sign_in("ordinary")
        expect(page.locator("#notice")).to_contain_text("does not have")
        sign_in("manager")
        expect(page.locator("#role")).to_contain_text("Manager")
        bearer = {"Authorization": "Bearer " + tokens["manager"]["access_token"]}
        me = page.request.get(origin + "/api/auth/me", headers=bearer).json()
        assert me["can_view_management"] and not me["is_admin"]
        response = page.request.get(origin + "/api/admin/overview", headers=bearer)
        assert response.status == 403
        expect(page.locator("#admin")).to_be_hidden()
        expect(page.locator("#coverage progress")).to_have_count(4)
        expect(page.locator("#inventory .metric strong")).to_have_text(
            ["18", "17", "1", "3", "28", "2"]
        )
        expect(page.locator("#reconciliation")).to_contain_text("Postings indexed: 30")
        for width in (320, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            folder = os.getenv("MANAGEMENT_PREVIEW_DIR")
            if folder and width in (390, 1440):
                output = Path(folder)
                output.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=output / f"manager-{width}.png", full_page=True)
        page.get_by_role("link", name="Companies hiring", exact=True).click()
        expect(page.locator("#metric-hiring p")).to_be_visible()
        company_journey(page)
        posting_journey(page)
        role_journey(page)
        requirement_journey(page)
        market_journey(page)
        page.click("#auditLink")
        expect(page.locator("#auditLink")).to_have_attribute("aria-current", "location")
        page.route(
            "**/api/management/overview", lambda r: r.fulfill(status=503, json={})
        )
        page.click("#refresh")
        expect(page.locator("#notice")).to_contain_text("could not be loaded")
        expect(page.locator("#inventory .metric")).to_have_count(0)
        page.unroute("**/api/management/overview")
        page.click("#retry")
        expect(page.locator("#workspace")).to_be_visible()
        sign_in("viewer")
        expect(page.locator("#role")).to_contain_text("Viewer")
        expect(page.locator("#auditLink")).to_be_hidden()
        expect(page.locator("#companiesLink")).to_be_hidden()
        expect(page.locator("#vacanciesLink")).to_be_hidden()
        expect(page.locator("#rolesLink")).to_be_hidden()
        expect(page.locator("#requirementsLink")).to_be_hidden()
        expect(page.locator("#marketLink")).to_be_hidden()
        page.goto(origin + "/management.html#market")
        expect(page.locator("#market")).to_be_hidden()
        page.goto(origin + "/management.html#requirement?kind=skill&name=Excel")
        expect(page.locator("#requirement")).to_be_hidden()
        page.goto(origin + "/management.html#occupation/1")
        expect(page.locator("#occupation")).to_be_hidden()
        page.goto(origin + "/management.html#posting/1")
        expect(page.locator("#posting")).to_be_hidden()
        page.goto(origin + "/management.html#companies")
        expect(page.locator("#companies")).to_be_hidden()
        expect(page.locator("#audit")).to_be_hidden()
        expect(page.locator("#metric-merged")).to_have_count(0)
        sign_in("admin")
        expect(page.locator("#admin")).to_be_visible()
        expect(page.locator("#auditLink")).to_be_visible()
        page.click("#logout")
        page.wait_for_url("**/index.html")
        assert not errors, errors
        browser.close()


def preview(page, name):
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        folder = os.getenv("MANAGEMENT_PREVIEW_DIR")
        if folder and width in (390, 1440):
            path = Path(folder) / f"{name}-{width}.png"
            page.screenshot(path=path, full_page=True)


def market_journey(page):
    page.click("#marketLink")
    report = page.locator("#marketData")
    expect(report.locator(".history-chart strong")).to_have_count(12)
    page.fill('#marketFilters [name="sector"]', "Energy")
    page.click("#marketFilters .primary")
    page.wait_for_function("location.hash.includes('sector=Energy')")
    expect(report.locator(".market-grid")).to_contain_text("Excel")
    preview(page, "labour-market")
    count = int(report.locator(".metric strong").first.inner_text())
    assert count > 0
    report.get_by_role("link", name="View recent adverts").click()
    expect(page.locator("#postingList .vacancy-row")).to_have_count(count)
    expect(page.locator('#postingFilters [name="sector"]')).to_have_value("Energy")
    page.go_back()
    report.get_by_role("table", name="Skills").locator("a").last.click()
    expect(page.locator("#postingList .vacancy-row")).to_have_count(count)
    expect(page.locator('#postingFilters [name="skill"]')).to_have_value("Excel")
    page.go_back()
    page.fill('#marketFilters [name="through"]', "2020-01")
    expect(report.locator(".history-chart strong")).to_have_count(12)
    expect(page.locator('#marketFilters [name="through"]')).to_have_value("2020-01")
    page.click("#marketFilters .primary")
    expect(report).to_contain_text("no matching adverts")
    page.click("#resetMarket")
    expect(report.locator(".market-grid")).to_contain_text("Excel")
    page.get_by_role("link", name="Overview", exact=True).click()


def requirement_journey(page):
    page.click("#requirementsLink")
    rows = page.locator("#requirementList .company-row")
    expect(rows).to_have_count(1)
    rows.get_by_role("link", name="Excel").click()
    profile = page.locator("#requirementDetails")
    expect(profile.locator("h1")).to_have_text("Excel")
    expect(profile.locator(".history-chart strong")).to_have_count(12)
    expect(profile.locator(".profile-stats strong")).to_have_text(
        ["12", "1", "3", "14"]
    )
    preview(page, "skill")
    profile.get_by_role("link", name="Data Analyst").click()
    expect(page.locator("#postingList .vacancy-row")).to_have_count(4)
    expect(page.locator('#postingFilters [name="skill"]')).to_have_value("Excel")
    page.go_back()
    page.click("#backToRequirements")
    page.select_option('#requirementFilters [name="kind"]', "education")
    page.click("#requirementFilters .primary")
    rows.get_by_role("link", name="Bachelor's degree").click()
    expect(profile.locator("h1")).to_have_text("Bachelor's degree")
    preview(page, "qualification")
    profile.get_by_role("link", name="Excel").click()
    expect(page.locator("#postingList .vacancy-row")).to_have_count(12)
    page.get_by_role("link", name="Overview", exact=True).click()


def role_journey(page):
    page.get_by_role("link", name="Browse active roles").click()
    rows = page.locator("#roleList .company-row")
    expect(rows).to_have_count(3)
    preview(page, "occupations")
    page.fill('#roleFilters [name="family"]', "data")
    page.click("#roleFilters .primary")
    expect(rows).to_have_count(1)
    rows.first.locator("a").click()
    profile = page.locator("#roleDetails")
    expect(profile.locator("h1")).to_have_text("Data Analyst")
    expect(profile.locator(".history-chart strong")).to_have_count(12)
    expect(profile).to_contain_text("Acacia Energy")
    expect(profile).to_contain_text("Excel")
    preview(page, "occupation")
    profile.get_by_role("link", name="Accountant", exact=True).click()
    expect(profile.locator("h1")).to_have_text("Accountant")
    page.go_back()
    expect(profile.locator("h1")).to_have_text("Data Analyst")
    profile.get_by_role("link", name="View active vacancies").click()
    expect(page.locator("#postingList .vacancy-row")).to_have_count(4)
    page.go_back()
    profile.get_by_role("link", name="KES", exact=True).click()
    expect(page.locator("#postingList .vacancy-row")).to_have_count(5)
    page.go_back()
    page.click("#backToRoles")
    expect(rows).to_have_count(1)
    expect(page.locator('#roleFilters [name="family"]')).to_have_value("data")
    page.get_by_role("link", name="Overview", exact=True).click()


def posting_journey(page):
    page.get_by_role("link", name="Browse active vacancies").click()
    rows = page.locator("#postingList .vacancy-row")
    expect(rows).to_have_count(15)
    expect(page.locator("#postingList")).to_contain_text("1–15 of 28")
    page.locator("#postingList button").first.click()
    expect(rows).to_have_count(13)
    page.fill('#postingFilters [name="q"]', "analyst")
    page.click("#postingFilters summary")
    page.fill('#postingFilters [name="currency"]', "KES")
    page.click("#postingFilters .primary")
    expect(rows).to_have_count(4)
    preview(page, "vacancies")
    rows.first.locator("a").click()
    detail = page.locator("#postingDetails")
    expect(detail).to_contain_text("Bachelor's degree")
    expect(detail).to_contain_text("Excel")
    expect(
        detail.get_by_role("link", name="Application destination")
    ).to_have_attribute("href", "https://example.org/apply/0")
    detail.get_by_text("Original description").click()
    expect(detail).to_contain_text("<em>monthly</em>")
    expect(detail.locator("em")).to_have_count(0)
    preview(page, "posting")
    detail.get_by_role("link", name="Explore Data Analyst demand").click()
    expect(page.locator("#roleDetails h1")).to_have_text("Data Analyst")
    page.go_back()
    page.click("#backToPostings")
    expect(rows).to_have_count(4)
    expect(page.locator('#postingFilters [name="currency"]')).to_have_value("KES")
    page.click("#postingFilters [data-clear]")
    expect(page.locator("#postingList")).to_contain_text("1–15 of 30")
    page.get_by_role("link", name="Overview", exact=True).click()


def company_journey(page):
    page.get_by_role("link", name="Browse companies hiring").click()
    rows = page.locator(".company-row")
    expect(rows).to_have_count(15)
    expect(page.locator(".pager").first).to_contain_text("1–15 of 17")
    page.get_by_role("button", name="Next").first.click()
    expect(rows).to_have_count(2)
    page.fill('#companyFilters [name="q"]', "unlisted")
    page.click("#companyFilters .primary")
    expect(page.locator("#companyList")).to_contain_text("No companies found")
    page.click("#clearCompanies")
    expect(rows).to_have_count(15)
    page.fill('#companyFilters [name="sector"]', "Energy")
    page.fill('#companyFilters [name="location"]', "Nairobi")
    page.click("#companyFilters .primary")
    expect(rows).to_have_count(1)
    preview(page, "directory")
    page.get_by_role("link", name="Acacia Energy").click()
    expect(page.locator(".history-chart strong")).to_have_count(12)
    expect(page.locator(".breakdown")).to_contain_text("Excel")
    expect(page.locator("#companyDetails")).not_to_contain_text("growth")
    jobs = page.locator(".vacancy-row")
    expect(jobs).to_have_count(10)
    expect(jobs.first).to_contain_text("KES")
    page.select_option("#vacancyState", "inactive")
    expect(jobs).to_have_count(2)
    preview(page, "company")
    page.click("#backToCompanies")
    expect(rows).to_have_count(1)
    expect(page.locator('#companyFilters [name="sector"]')).to_have_value("Energy")
    page.click("#clearCompanies")
    expect(rows).to_have_count(15)
    page.get_by_role("button", name="Next").first.click()
    page.get_by_role("link", name="Dormant Ltd").click()
    expect(page.locator("#companyDetails")).to_contain_text("No retained vacancies")
    page.go_back()
    expect(rows).to_have_count(3)
    page.get_by_role("link", name="Overview", exact=True).click()


def run():
    from app.core.config import settings
    from app.db.database import SessionLocal
    from app.db.models import (
        EmployerAccount,
        JobPost,
        JobSkill,
        Location,
        Organization,
        Skill,
        TitleAdjacency,
        TitleNorm,
        User,
    )
    from app.main import app
    from app.services.auth_service import auth_service

    tokens = {}
    assignments = {}
    with SessionLocal() as db:
        for role in ("admin", "manager", "viewer", "ordinary"):
            user = User(
                email=f"{role}@example.org",
                full_name=role,
                hashed_password="!",
                is_verified=True,
            )
            db.add(user)
            db.flush()
            tokens[role] = {
                "access_token": auth_service.create_access_token({"sub": user.id}),
                "user": {"id": user.id},
            }
            if role in {"manager", "viewer"}:
                assignments[user.uuid] = role
        company = Organization(name="Acacia Energy", verified=True, sector="Energy")
        city = Location(city="Nairobi")
        skill = Skill(name="Excel")
        db.add_all([company, city, skill])
        db.flush()
        db.add(EmployerAccount(org_id=company.id, plan="growth", is_verified=True))
        titles = [
            TitleNorm(canonical_title="Data Analyst", family="Data"),
            TitleNorm(canonical_title="Energy Engineer", family="Engineering"),
            TitleNorm(canonical_title="Accountant", family="Finance"),
        ]
        db.add_all(titles)
        db.add(
            TitleAdjacency(
                title_a="Data Analyst", title_b="Accountant", similarity=0.73
            )
        )
        for i in range(14):
            job = JobPost(
                title_raw=["Data Analyst", "Energy Engineer", "Accountant"][i % 3],
                title_norm=titles[i % 3],
                source="Company website",
                url=f"https://example.org/acacia/{i}",
                org_id=company.id,
                location_id=city.id,
                is_active=i < 12,
                description_raw="Check <em>monthly</em> reports.",
                description_clean="Check monthly reports.",
                application_url=f"https://example.org/apply/{i}",
                seniority="Junior",
                salary_min=55000,
                salary_max=90000,
                currency="KES",
                first_seen=datetime.utcnow() - timedelta(days=i * 21),
                education="Bachelor's degree",
            )
            db.add(job)
            db.flush()
            db.add(JobSkill(job_post_id=job.id, skill_id=skill.id))
        for i in range(16):
            db.add(
                JobPost(
                    title_raw="Coordinator",
                    source="Fixture",
                    url=f"https://example.org/{i}",
                    organization=Organization(
                        name=f"Sample Logistics {i:02}", sector="Transport"
                    ),
                )
            )
        db.add(Organization(name="Dormant Ltd"))
        db.commit()
    settings.ADMIN_EMAILS = "admin@example.org"
    settings.MANAGEMENT_ROLES = json.dumps(assignments)
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    app.mount("/", StaticFiles(directory=frontend, html=True))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            check(f"http://127.0.0.1:{sock.getsockname()[1]}", tokens)
        finally:
            server.should_exit = True
            worker.join(timeout=5)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        os.environ.update(
            DATABASE_URL=f"sqlite:///{root}/management.sqlite",
            APP_ENV="dev",
            AUTH_COOKIE_SECURE="false",
            AUTH_COOKIE_DOMAIN="",
            NEXTSTEP_DISABLE_TRANSFORMERS="1",
        )
        run()
