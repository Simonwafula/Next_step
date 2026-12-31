"""Run with PYTHONPATH=backend python backend/tests/seeker_browser.py in a test venv."""

import os
import re
import shutil
import socket
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import expect, sync_playwright


def check_checkout(page, origin):
    """Exercise Next Step with synthetic responses. No network calls to Paystack."""
    import hashlib
    import hmac
    import json
    from datetime import timedelta
    from unittest.mock import patch

    from app.core.config import settings
    from app.db.database import SessionLocal
    from app.db.models import PaymentOrder, User, UserNotification
    from app.services import paystack_service

    hosted = "https://checkout.paystack.com/synthetic"
    callback = origin + "/payment-callback.html"
    charge = {}
    responses = iter(["failed", "success"])

    def provider(method, path, **kwargs):
        if method == "POST":
            assert path == "initialize"
            order = kwargs["json"]
            assert set(order["channels"]) == {"card", "mobile_money"}
            assert order["callback_url"] == callback
            charge.update(
                id=123,
                domain="test",
                reference=order["reference"],
                metadata=json.loads(order["metadata"]),
                currency=order["currency"],
                amount=int(order["amount"]),
            )
            return {"reference": order["reference"], "authorization_url": hosted}
        assert method == "GET" and path == "verify/" + charge["reference"]
        charge["status"] = next(responses)
        return charge.copy()

    page.route(
        hosted,
        lambda route: route.fulfill(
            body="Synthetic checkout", content_type="text/html"
        ),
    )
    with (
        patch.object(settings, "PAYSTACK_SECRET_KEY", "sk_test_synthetic"),
        patch.object(settings, "PAYSTACK_WEBHOOK_SECRET", ""),
        patch.object(settings, "PAYSTACK_CALLBACK_URL", callback),
        patch.object(paystack_service, "_request", provider),
    ):
        page.click('[data-tab="profile"]')
        page.click("#upgradeBtn")
        page.wait_for_url(hosted)
        page.goto(charge["metadata"]["cancel_action"])
        title = page.locator("#paymentTitle")
        expect(title).to_have_text("Checkout cancelled")
        page.click("#retryBtn")
        expect(title).to_have_text("Payment unsuccessful")
        with SessionLocal() as db:
            assert db.query(User).one().subscription_tier == "basic"
        page.click("#retryBtn")
        expect(title).to_have_text("Payment successful")
        body = json.dumps({"event": "charge.success", "data": charge}).encode()
        signature = hmac.new(
            settings.PAYSTACK_SECRET_KEY.encode(), body, hashlib.sha512
        ).hexdigest()
        for _ in range(2):
            response = page.request.post(
                origin + "/api/payments/webhooks/paystack",
                data=body,
                headers={
                    "x-paystack-signature": signature,
                    "Content-Type": "application/json",
                },
            )
            assert response.json() == {"status": "duplicate"}
        page.goto(callback + "?reference=" + charge["reference"])
        expect(title).to_have_text("Payment successful")
        with SessionLocal() as db:
            user = db.query(User).one()
            order = db.query(PaymentOrder).one()
            assert order.status == "fulfilled"
            assert abs(
                user.subscription_expires - order.fulfilled_at - timedelta(days=30)
            ) < timedelta(seconds=5)
            notice = (
                db.query(UserNotification).filter_by(type="subscription_upgrade").one()
            )
            assert notice.data["order_ref"] == order.order_ref


def check_browser(origin):
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=shutil.which("google-chrome")
        )
        page = browser.new_page(viewport={"width": 390, "height": 650})
        page.set_default_timeout(30000)
        expect.set_options(timeout=30000)
        page.route("https://**", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(origin)
        expect(page.get_by_text("Data Analyst", exact=True).first).to_be_visible()

        def check_widths():
            for width in (320, 768, 1024, 1440, 390):
                page.set_viewport_size({"width": width, "height": 650})
                assert page.evaluate("document.documentElement.scrollWidth") <= width

        check_widths()
        for query in ("economics degree, Excel, Nakuru", "Data Analyst, Excel, Nakuru"):
            page.fill("#searchInput", query)
            page.click('#searchForm button[type="submit"]')
            expect(page.locator(".reason")).to_have_text(
                "Lists Excel · based in Nakuru"
            )
            expect(page.locator(".result-meta")).to_contain_text(
                "First seen by NextStep"
            )
        for query in ("accounting degree", "Auditor"):
            page.fill("#searchInput", query)
            page.click('#searchForm button[type="submit"]')
            cards = page.locator("#resultsGrid > *")
            expect(cards).to_have_count(3)
            for title, label, target in (
                ("Auditor A", "Apply", "https://example.org/form"),
                ("Auditor B", "View listing", "https://example.org/b"),
            ):
                card = cards.filter(has_text=title)
                link = card.locator(".result-actions a")
                expect(link).to_contain_text(label)
                response = page.request.get(
                    link.evaluate("el => el.href"), max_redirects=0
                )
                assert response.status == 307
                assert response.headers["location"] == target
            expect(
                cards.filter(has_text="Auditor C").locator(".result-actions a")
            ).to_have_count(0)
            expect(
                cards.filter(has_text="Auditor A").locator(".result-title a")
            ).to_have_attribute("href", re.compile(r"job-detail\.html\?id=\d+"))
            expect(
                cards.filter(has_text="Auditor A").locator(".result-meta")
            ).to_contain_text("Posted ")
            check_widths()
        page.click("#clearSearch")
        expect(page.get_by_text("Latest openings", exact=True)).to_be_visible()
        page.click(".menu-toggle")
        expect(page.locator("#siteNav")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#siteNav")).to_be_hidden()
        page.click("#filterToggle")
        expect(page.locator("#resultsFilters")).to_be_visible()
        page.click("#filterToggle")
        expect(page.locator("#resultsFilters")).to_be_hidden()
        page.click('[data-auth-open="signin"]')
        expect(page.locator("#signinEmail")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#authModal")).to_be_hidden()
        page.click('[data-auth-open="signup"]')
        page.fill("#signupName", "Test Seeker")
        page.fill("#signupEmail", "Seeker@example.org")
        page.fill("#signupPassword", "sample-password-1")
        page.fill("#signupSkills", "SQL, Excel")
        page.fill("#signupLocation", "Nakuru")
        page.click("#signupForm button")
        page.wait_for_url("**/dashboard.html")
        page.click('[data-tab="profile"]')
        expect(page.locator("#profileLocations")).to_have_value("Nakuru")
        expect(page.locator("#profileSkillsInput")).to_have_value("SQL, Excel")
        expect(page.locator(".tab-label")).to_have_count(5)
        for label in page.locator(".tab-label").all():
            expect(label).to_be_visible()
        check_widths()
        page.fill("#profileFullName", "Updated Seeker")
        page.fill("#profileCurrentRole", "Analyst")
        page.fill("#profilePhone", "0712345678")
        page.fill("#profileLocations", "Nakuru, Nairobi")
        page.fill("#profilePortfolio", "https://example.org/work")
        page.fill("#profileCertifications", "CPA, CIPD")
        page.select_option("#profileExperience", "lead")
        page.select_option("#profileSalaryCurrency", "USD")
        page.fill("#profileSalaryMin", "1234")
        page.fill("#profileSalaryMax", "1800")
        page.click("#profileSaveBtn")
        expect(page.locator("#profileSaveStatus")).to_have_text("Saved")
        expect(page.locator("#profileFullName")).to_have_value("Updated Seeker")
        page.reload()
        page.click('[data-tab="profile"]')
        for key, expected in {
            "Phone": "+254712345678",
            "Locations": "Nakuru, Nairobi",
            "Portfolio": "https://example.org/work",
            "Certifications": "CPA, CIPD",
            "Experience": "lead",
            "SalaryCurrency": "USD",
            "SalaryMin": "1234",
            "SalaryMax": "1800",
        }.items():
            expect(page.locator("#profile" + key)).to_have_value(expected)
        expect(page.locator("#deletionStatus")).to_contain_text("Verify your account")
        from app.db.database import SessionLocal
        from app.db.models import User
        from app.services.job_alert_service import process_job_alerts

        with SessionLocal() as db:
            db.query(User).one().is_verified = True
            db.commit()
        page.click("#dashboardSignOut")
        page.wait_for_url("**/index.html")
        page.reload()
        assert page.request.get(origin + "/api/auth/me").status == 401
        page.click('[data-auth-open="signin"]')
        page.fill("#signinEmail", "SEEKER@example.org")
        page.fill("#signinPassword", "sample-password-1")
        page.click("#signinForm button")
        page.wait_for_url("**/dashboard.html")
        expect(page.locator("#profileFullName")).to_have_value("Updated Seeker")
        expect(page.locator("#profileCurrentRole")).to_have_value("Analyst")
        # Simulate an expired browser token. The server still holds a valid
        # refresh cookie and the client must renew before loading the page.
        page.evaluate("""() => {
            const auth = JSON.parse(localStorage.getItem('nextstep_auth'));
            auth.access_token = 'expired';
            localStorage.setItem('nextstep_auth', JSON.stringify(auth));
        }""")
        with page.expect_response("**/api/auth/refresh") as renewed:
            page.goto(origin)
        assert renewed.value.ok
        expect(page.locator("#logoutBtn")).to_be_visible()
        check_widths()
        page.fill("#searchInput", "Analyst")
        page.click('#searchForm button[type="submit"]')
        expect(page.locator(".result-match")).to_be_visible()
        page.click(".js-save-job")
        expect(page.locator(".js-save-job")).to_have_text("Saved")
        page.click(".js-track-job")
        expect(page.locator(".js-track-job")).to_have_text("Tracked")
        page.click("#saveSearchAlertBtn")
        expect(page.locator("#jobAlertEmail")).not_to_be_checked()
        page.fill("#jobAlertQuery", "zzznosuchvacancy")
        page.click("#jobAlertPreviewBtn")
        expect(page.locator("#jobAlertPreview .alert-preview-empty")).to_be_visible()
        page.fill("#jobAlertQuery", "Analyst")
        page.click("#jobAlertPreviewBtn")
        expect(page.locator("#jobAlertPreview")).to_contain_text("1 matching job")
        expect(page.locator("#jobAlertPreview .alert-preview-item")).to_have_count(1)
        expect(page.locator("#jobAlertPreview .alert-preview-item")).to_contain_text(
            "Data Analyst"
        )
        assert page.request.get(origin + "/api/users/job-alerts").json()["total"] == 0
        page.click('#jobAlertForm button[type="submit"]')
        expect(page.locator("#jobAlertStatus")).to_have_text("Job alert created.")
        expect(page.locator("#jobAlertsList")).to_contain_text("In-app only")
        page.click(".js-toggle-alert")
        expect(page.locator(".js-toggle-alert")).to_have_text("Resume")
        page.click(".js-toggle-alert")
        expect(page.locator(".js-toggle-alert")).to_have_text("Pause")
        page.click(".js-alert-email")
        expect(page.locator(".js-alert-email")).to_have_text("Unsubscribe from email")
        page.click(".js-alert-email")
        expect(page.locator(".js-alert-email")).to_have_text("Email me matches")
        assert process_job_alerts(email_enabled=False)["notifications_created"] == 1
        assert process_job_alerts(email_enabled=False)["notifications_created"] == 0
        page.goto(origin + "/dashboard.html#profile")
        page.click('[data-tab="profile"]')
        expect(page.locator("#notificationsList")).to_contain_text("Data Analyst")
        page.locator(".js-notification-read").first.click()
        expect(page.locator("#notificationStatus")).to_contain_text("marked as read")
        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#deletionAction")
        expect(page.locator("#deletionAction")).to_have_text(
            "Withdraw deletion request"
        )
        page.reload()
        page.click('[data-tab="profile"]')
        expect(page.locator("#deletionAction")).to_have_text(
            "Withdraw deletion request"
        )
        page.click("#deletionAction")
        expect(page.locator("#deletionStatus")).to_contain_text("Request withdrawn")
        assert not page.request.get(origin + "/api/users/job-alerts").json()["alerts"][
            0
        ]["is_active"]
        page.goto(origin + "/dashboard.html#applications")
        page.locator("#appliedStage select").select_option("interview")
        expect(page.locator("#interviewStage select")).to_have_value("interview")
        check_widths()
        check_checkout(page, origin)
        page.goto(origin + "/?q=Analyst")
        expect(page.locator("#searchInput")).to_have_value("Analyst")
        page.click("#clearSearch")
        expect(page.locator("#searchInput")).to_have_value("")
        expect(page.get_by_text("Latest openings", exact=True)).to_be_visible()
        page.click("#logoutBtn")
        expect(page.locator("#logoutBtn")).to_be_hidden()
        page.reload()
        assert page.request.get(origin + "/api/auth/profile").status == 401
        page.click('[data-auth-open="signin"]')
        page.locator('[data-auth-tab="reset"]').first.click()
        page.fill("#resetEmail", "seeker@example.org")
        with page.expect_response("**/api/auth/forgot-password") as reset:
            page.click("#resetRequestForm button")
        token = reset.value.json()["reset_token"]
        page.goto(origin + "/reset.html?token=" + token)
        expect(page.locator("#token")).to_have_value(token)
        page.fill("#password", "new-sample-password-2")
        page.click("#resetForm button")
        expect(page.locator("#resetStatus")).to_contain_text("Password updated")
        assert not errors, errors
        browser.close()


def run():
    from app.db.database import SessionLocal
    from app.db.models import JobEntities, JobPost, Location
    from app.main import app

    with SessionLocal() as db:
        location = Location(raw="Nakuru", region="Nakuru")
        db.add(location)
        db.flush()
        db.add(
            JobPost(
                title_raw="Data Analyst",
                url="https://example.org/vacancy",
                source="test",
                description_raw="SQL and Excel",
                location_id=location.id,
                seniority="entry",
                is_active=True,
            )
        )
        for name, url, application in (
            ("A", "https://example.org/a", "https://example.org/form"),
            ("B", "https://example.org/b", "https://example.org/b"),
            ("C", "unavailable", None),
        ):
            job = JobPost(
                title_raw=f"Auditor {name}",
                source="test",
                url=url,
                application_url=application,
            )
            db.add(job)
            db.flush()
            if name == "A":
                db.add(
                    JobEntities(job_id=job.id, entities={"posted_date": "2026-02-12"})
                )
        db.commit()

    frontend = Path(__file__).resolve().parents[2] / "frontend"
    app.mount("/", StaticFiles(directory=frontend, html=True))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            check_browser(f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(
            DATABASE_URL=f"sqlite:///{folder}/test.sqlite",
            AUTH_COOKIE_SECURE="false",
            AUTH_COOKIE_DOMAIN="",
            NEXTSTEP_DISABLE_TRANSFORMERS="1",
            APP_ENV="dev",
            # Several dashboard reloads in seconds exceed the default global limit.
            RATE_LIMIT_PER_MINUTE="240",
            SMTP_USER="",
            SMTP_PASSWORD="",
        )
        run()
