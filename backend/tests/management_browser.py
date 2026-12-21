"""Exercise the real API and management page on disposable SQLite only."""

import json
import os
import shutil
import socket
import tempfile
import threading
import time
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
            ["1", "1", "0", "0", "1", "0"]
        )
        expect(page.locator("#reconciliation")).to_contain_text("Postings indexed: 1")
        for width in (320, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            folder = os.getenv("MANAGEMENT_PREVIEW_DIR")
            if folder and width in (390, 1440):
                output = Path(folder)
                output.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=output / f"manager-{width}.png", full_page=True)
        page.get_by_text("Companies hiring", exact=True).first.click()
        expect(page.locator("#metric-hiring p")).to_be_visible()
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
        expect(page.locator("#audit")).to_be_hidden()
        expect(page.locator("#metric-merged")).to_have_count(0)
        sign_in("admin")
        expect(page.locator("#admin")).to_be_visible()
        expect(page.locator("#auditLink")).to_be_visible()
        page.click("#logout")
        page.wait_for_url("**/index.html")
        assert not errors, errors
        browser.close()


def run():
    from app.core.config import settings
    from app.db.database import SessionLocal
    from app.db.models import JobPost, Organization, User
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
        db.add(
            JobPost(
                title_raw="Analyst",
                source="fixture",
                url="https://example.org/job",
                organization=Organization(name="Example"),
            )
        )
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
