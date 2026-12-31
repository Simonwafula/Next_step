"""TODO-F03: real job-alert delivery, idempotence, and notification center."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from typer.testing import CliRunner

from app.api.user_routes import router as user_router
from app.core.config import settings
from app.db.database import _HybridSession, get_db
from app.db.models import (
    JobAlert,
    JobAlertDelivery,
    JobPost,
    ProcessingLog,
    User,
    UserNotification,
)
from app.services.auth_service import get_current_user
from app.services.job_alert_service import (
    FREQUENCY_WINDOWS,
    build_unsubscribe_url,
    normalize_delivery_methods,
    normalize_frequency,
    process_job_alerts,
)
from app.services.job_alert_tokens import (
    create_unsubscribe_token,
    verify_unsubscribe_token,
)


def _create_user(
    db_session_factory,
    *,
    email="seeker@example.com",
    whatsapp_number=None,
) -> int:
    db = db_session_factory()
    user = User(
        uuid=f"alert-user-{email}",
        email=email,
        hashed_password="not-used",
        full_name="Alert Seeker",
        whatsapp_number=whatsapp_number,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def _create_alert(
    db_session_factory,
    user_id: int,
    *,
    name="Data roles",
    query="data analyst",
    frequency="daily",
    delivery_methods=None,
    is_active=True,
) -> int:
    db = db_session_factory()
    alert = JobAlert(
        delivery_opted_in_at=datetime.utcnow(),
        user_id=user_id,
        name=name,
        query=query,
        filters={"location": "Nairobi"},
        frequency=frequency,
        delivery_methods=["email"] if delivery_methods is None else delivery_methods,
        is_active=is_active,
    )
    db.add(alert)
    db.commit()
    alert_id = alert.id
    db.close()
    return alert_id


def _create_job(db_session_factory, title: str, *, first_seen: datetime) -> int:
    db = db_session_factory()
    job = JobPost(
        source="test",
        url=f"https://example.org/jobs/{title.lower().replace(' ', '-')}",
        title_raw=title,
        first_seen=first_seen,
        is_active=True,
    )
    db.add(job)
    db.commit()
    job_id = job.id
    db.close()
    return job_id


def _job_payload(job_id: int, title: str, first_seen: datetime) -> dict:
    return {
        "id": job_id,
        "title": title,
        "organization": "Acme",
        "location": "Nairobi",
        "url": f"https://example.org/jobs/{job_id}",
        "first_seen": first_seen.isoformat(),
    }


def _create_test_app(db_session_factory, current_user_id: int) -> FastAPI:
    app = FastAPI()
    app.include_router(user_router, prefix="/api/users")

    def override_get_db():
        db = db_session_factory()
        try:
            yield _HybridSession(db)
        finally:
            db.close()

    async def override_get_current_user():
        db = db_session_factory()
        try:
            return db.execute(
                select(User).where(User.id == current_user_id)
            ).scalar_one()
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


def test_first_run_creates_one_notification_and_email_and_reruns_are_idempotent(
    db_session_factory, monkeypatch
):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory)
    alert_id = _create_alert(db_session_factory, user_id)
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=1)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(hours=1))
    sent_emails: list[tuple[str, str, str]] = []

    def fake_search_jobs(*_args, **_kwargs):
        return {"results": [job]}

    def fake_send_email(to_address, subject, body):
        sent_emails.append((to_address, subject, body))
        return True

    monkeypatch.setattr("app.services.search.search_jobs", fake_search_jobs)

    result = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=fake_send_email,
        email_enabled=True,
    )
    assert result["status"] == "completed"
    assert result["notifications_created"] == 1
    assert result["jobs_alerted"] == 1
    assert result["emails_sent"] == 1
    assert len(sent_emails) == 1
    recipient, subject, body = sent_emails[0]
    assert recipient == "seeker@example.com"
    assert "1 new job" in subject
    assert "Data Analyst" in body
    assert "unsubscribe?token=" in body
    assert build_unsubscribe_url(alert_id, user_id) in body

    db = db_session_factory()
    notifications = (
        db.execute(select(UserNotification).where(UserNotification.user_id == user_id))
        .scalars()
        .all()
    )
    assert len(notifications) == 1
    notification = notifications[0]
    assert notification.delivered_via == ["in_app", "email"]
    assert notification.delivery_status == {"in_app": "sent", "email": "sent"}
    assert notification.data["alert_id"] == alert_id
    assert notification.data["job_ids"] == [job_id]
    deliveries = db.execute(select(JobAlertDelivery)).scalars().all()
    assert len(deliveries) == 1
    assert deliveries[0].alert_id == alert_id
    assert deliveries[0].job_post_id == job_id
    assert deliveries[0].notification_id == notification.id
    alert = db.get(JobAlert, alert_id)
    assert alert.last_triggered == now
    assert alert.last_jobs_count == 1
    assert alert.jobs_found_total == 1
    db.close()

    # A rerun inside the frequency window does no work.
    rerun = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now + timedelta(minutes=15),
        email_sender=fake_send_email,
        email_enabled=True,
    )
    assert rerun["alerts_skipped_not_due"] == 1
    assert rerun["notifications_created"] == 0
    assert rerun["emails_sent"] == 0
    assert len(sent_emails) == 1

    # Even after the window, the per-alert/job ledger prevents a second email.
    db = db_session_factory()
    alert = db.get(JobAlert, alert_id)
    alert.last_triggered = now - timedelta(days=2)
    db.commit()
    db.close()
    ledger_rerun = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=fake_send_email,
        email_enabled=True,
    )
    assert ledger_rerun["notifications_created"] == 0
    assert ledger_rerun["emails_sent"] == 0
    assert len(sent_emails) == 1

    db = db_session_factory()
    assert len(db.execute(select(UserNotification)).scalars().all()) == 1
    assert len(db.execute(select(JobAlertDelivery)).scalars().all()) == 1
    db.close()


def test_smtp_unconfigured_keeps_in_app_and_records_honest_status(
    db_session_factory, monkeypatch
):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory)
    _create_alert(db_session_factory, user_id)
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=1)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(hours=1))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [job]},
    )
    monkeypatch.setattr(settings, "SMTP_USER", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")

    def fail_if_called(*_args, **_kwargs):  # pragma: no cover - must not run
        raise AssertionError("email sender must not be called without SMTP config")

    monkeypatch.setattr("app.services.job_alert_service.send_email", fail_if_called)

    result = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
    )
    assert result["notifications_created"] == 1
    assert result["emails_sent"] == 0
    assert result["emails_skipped_not_configured"] == 1

    db = db_session_factory()
    notification = db.execute(select(UserNotification)).scalar_one()
    assert notification.delivered_via == ["in_app"]
    assert notification.delivery_status["in_app"] == "sent"
    assert notification.delivery_status["email"] == "not_configured"
    db.close()


def test_frequency_windows_gate_delivery_then_allow_new_jobs(
    db_session_factory, monkeypatch
):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory)
    _create_alert(db_session_factory, user_id, frequency="daily")
    first_job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=2)
    )
    second_seen = now + timedelta(hours=12)
    second_job_id = _create_job(
        db_session_factory, "BI Analyst", first_seen=second_seen
    )
    jobs = [_job_payload(first_job_id, "Data Analyst", now - timedelta(hours=2))]
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": jobs},
    )
    sent: list[str] = []

    def fake_send(to_address, subject, body):
        sent.append(subject)
        return True

    result = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=fake_send,
        email_enabled=True,
    )
    assert result["jobs_alerted"] == 1
    assert result["emails_sent"] == 1

    jobs.append(_job_payload(second_job_id, "BI Analyst", second_seen))

    # 12h later: daily alert is not due.
    not_due = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now + timedelta(hours=12),
        email_sender=fake_send,
        email_enabled=True,
    )
    assert not_due["alerts_skipped_not_due"] == 1
    assert not_due["notifications_created"] == 0

    # 25h later: due again; only the new job is delivered, old job is in ledger.
    due = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now + timedelta(hours=25),
        email_sender=fake_send,
        email_enabled=True,
    )
    assert due["notifications_created"] == 1
    assert due["jobs_alerted"] == 1
    assert due["emails_sent"] == 1
    assert len(sent) == 2

    db = db_session_factory()
    notifications = (
        db.execute(select(UserNotification).order_by(UserNotification.id.asc()))
        .scalars()
        .all()
    )
    assert len(notifications) == 2
    assert notifications[1].data["job_ids"] == [second_job_id]
    deliveries = db.execute(select(JobAlertDelivery)).scalars().all()
    assert {delivery.job_post_id for delivery in deliveries} == {
        first_job_id,
        second_job_id,
    }
    db.close()


def test_paused_and_deleted_alerts_stop_delivery(db_session_factory, monkeypatch):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory)
    paused_alert_id = _create_alert(
        db_session_factory, user_id, name="Paused", is_active=False
    )
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=1)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(hours=1))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [job]},
    )

    paused = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=lambda *_args: True,
        email_enabled=True,
    )
    assert paused["alerts_considered"] == 0
    assert paused["notifications_created"] == 0

    # Delete the paused alert's ledger (none) and confirm delivery still skips it.
    db = db_session_factory()
    alert = db.get(JobAlert, paused_alert_id)
    assert alert.is_active is False
    db.delete(alert)
    db.commit()
    db.close()

    active_alert_id = _create_alert(db_session_factory, user_id, name="Active")
    active_result = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=lambda *_args: True,
        email_enabled=True,
    )
    assert active_result["notifications_created"] == 1
    assert active_result["jobs_alerted"] == 1

    db = db_session_factory()
    alert = db.get(JobAlert, active_alert_id)
    alert.is_active = False
    db.commit()
    db.close()
    # Simulate a later due window; paused alert still does not deliver.
    db = db_session_factory()
    alert = db.get(JobAlert, active_alert_id)
    alert.last_triggered = now - timedelta(days=3)
    db.commit()
    db.close()
    stopped = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=lambda *_args: True,
        email_enabled=True,
    )
    assert stopped["notifications_created"] == 0
    assert stopped["emails_sent"] == 0


def test_whatsapp_legacy_method_reports_not_configured_without_false_claim(
    db_session_factory, monkeypatch
):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory, whatsapp_number="+254700000000")
    _create_alert(
        db_session_factory,
        user_id,
        delivery_methods=["whatsapp"],
    )
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=1)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(hours=1))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [job]},
    )
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "")
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_FROM", "")

    result = process_job_alerts("daily", session_factory=db_session_factory, now=now)
    assert result["notifications_created"] == 1
    assert result["whatsapp_sent"] == 0
    assert result["whatsapp_skipped_not_configured"] == 1

    db = db_session_factory()
    notification = db.execute(select(UserNotification)).scalar_one()
    assert notification.delivered_via == ["in_app"]
    assert notification.delivery_status["whatsapp"] == "not_configured"
    db.close()


def test_alert_api_validation_pause_resume_and_signed_unsubscribe(
    db_session_factory,
):
    user_id = _create_user(db_session_factory)
    other_user_id = _create_user(db_session_factory, email="other@example.com")
    app = _create_test_app(db_session_factory, user_id)

    with TestClient(app) as client:
        bad_frequency = client.post(
            "/api/users/job-alerts",
            json={
                "name": "Bad",
                "query": "analyst",
                "frequency": "hourly",
                "delivery_methods": ["email"],
            },
        )
        assert bad_frequency.status_code == 422

        bad_method = client.post(
            "/api/users/job-alerts",
            json={
                "name": "Bad",
                "query": "analyst",
                "frequency": "daily",
                "delivery_methods": ["whatsapp"],
            },
        )
        assert bad_method.status_code == 422

        created = client.post(
            "/api/users/job-alerts",
            json={
                "name": "Valid",
                "query": "analyst",
                "frequency": "immediate",
                "delivery_methods": ["email"],
                "email_opt_in": True,
            },
        )
        assert created.status_code == 200
        alert_id = created.json()["id"]

        paused = client.post(f"/api/users/job-alerts/{alert_id}/pause")
        assert paused.status_code == 200
        assert paused.json()["is_active"] is False

        resumed = client.post(f"/api/users/job-alerts/{alert_id}/resume")
        assert resumed.status_code == 200
        assert resumed.json()["is_active"] is True

        with db_session_factory() as db:
            assert db.get(JobAlert, alert_id).delivery_opted_in_at is not None
        token = create_unsubscribe_token(alert_id, user_id)
        unsubscribed = client.get(
            "/api/users/job-alerts/unsubscribe", params={"token": token}
        )
        assert unsubscribed.status_code == 200
        assert unsubscribed.json()["is_active"] is False
        with db_session_factory() as db:
            assert db.get(JobAlert, alert_id).delivery_methods == []
            assert db.get(JobAlert, alert_id).delivery_opted_in_at is None

        invalid = client.get(
            "/api/users/job-alerts/unsubscribe", params={"token": "not-a-token"}
        )
        assert invalid.status_code == 400

        wrong_user_token = create_unsubscribe_token(alert_id, other_user_id)
        wrong_user = client.get(
            "/api/users/job-alerts/unsubscribe",
            params={"token": wrong_user_token},
        )
        assert wrong_user.status_code == 404

        other_app = _create_test_app(db_session_factory, other_user_id)
        with TestClient(other_app) as other_client:
            other_pause = other_client.post(f"/api/users/job-alerts/{alert_id}/pause")
            assert other_pause.status_code == 404

    db = db_session_factory()
    alert = db.get(JobAlert, alert_id)
    assert alert.is_active is False
    db.close()


def test_delete_alert_removes_delivery_ledger_and_notifications_read_state(
    db_session_factory, monkeypatch
):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory)
    alert_id = _create_alert(db_session_factory, user_id)
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=1)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(hours=1))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [job]},
    )
    process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=lambda *_args: True,
        email_enabled=True,
    )

    app = _create_test_app(db_session_factory, user_id)
    with TestClient(app) as client:
        listing = client.get("/api/users/notifications")
        assert listing.status_code == 200
        notes = listing.json()["notifications"]
        assert len(notes) == 1
        assert notes[0]["delivered_via"] == ["in_app", "email"]
        assert notes[0]["delivery_status"]["email"] == "sent"
        assert notes[0]["is_read"] is False
        notification_id = notes[0]["id"]

        marked = client.put(f"/api/users/notifications/{notification_id}/read")
        assert marked.status_code == 200
        assert (
            client.get("/api/users/notifications").json()["notifications"][0]["is_read"]
            is True
        )

        db = db_session_factory()
        db.add(
            UserNotification(
                user_id=user_id,
                type="job_alert",
                title="Second",
                message="Second notification",
                data={},
                delivered_via=["in_app"],
                delivery_status={"in_app": "sent"},
            )
        )
        db.commit()
        db.close()

        mark_all = client.put("/api/users/notifications/mark-all-read")
        assert mark_all.status_code == 200
        notes = client.get("/api/users/notifications").json()["notifications"]
        assert all(note["is_read"] for note in notes)

        deleted = client.delete(f"/api/users/job-alerts/{alert_id}")
        assert deleted.status_code == 200

    db = db_session_factory()
    assert db.get(JobAlert, alert_id) is None
    assert db.execute(select(JobAlertDelivery)).scalars().all() == []
    db.close()

    # A deleted alert stops producing notifications on later timer runs.
    later_job = _job_payload(job_id, "Data Analyst", now + timedelta(hours=1))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [later_job]},
    )
    after_delete = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now + timedelta(hours=2),
        email_sender=lambda *_args: True,
        email_enabled=True,
    )
    assert after_delete["alerts_considered"] == 0
    assert after_delete["notifications_created"] == 0
    assert after_delete["emails_sent"] == 0


def test_email_delivery_failure_is_recorded_without_duplicate_notification(
    db_session_factory, monkeypatch
):
    now = datetime(2026, 12, 29, 12, 0, 0)
    user_id = _create_user(db_session_factory)
    _create_alert(db_session_factory, user_id)
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(hours=1)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(hours=1))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [job]},
    )
    calls: list[str] = []

    def failing_send(to_address, subject, body):
        calls.append(to_address)
        return False

    result = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_sender=failing_send,
        email_enabled=True,
    )
    assert result["notifications_created"] == 1
    assert result["emails_failed"] == 1
    assert result["emails_sent"] == 0
    assert calls == ["seeker@example.com"]

    db = db_session_factory()
    notification = db.execute(select(UserNotification)).scalar_one()
    assert notification.delivered_via == ["in_app"]
    assert notification.delivery_status == {
        "in_app": "sent",
        "email": "failed",
    }
    db.close()


def test_cli_job_alerts_runs_under_lock_and_logs_processing_event(
    db_session_factory, monkeypatch
):
    import cli as cli_module

    now = datetime.utcnow()
    user_id = _create_user(db_session_factory)
    _create_alert(db_session_factory, user_id, name="CLI alert")
    job_id = _create_job(
        db_session_factory, "Data Analyst", first_seen=now - timedelta(minutes=5)
    )
    job = _job_payload(job_id, "Data Analyst", now - timedelta(minutes=5))
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_args, **_kwargs: {"results": [job]},
    )
    monkeypatch.setattr(settings, "SMTP_USER", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(cli_module, "SessionLocal", db_session_factory)

    runner = CliRunner()
    result = runner.invoke(cli_module.app, ["job-alerts", "--frequency", "daily"])
    assert result.exit_code == 0, result.output
    assert "Job alerts: 1 notifications" in result.output
    assert "emails skipped" in result.output

    db = db_session_factory()
    notifications = db.execute(select(UserNotification)).scalars().all()
    assert len(notifications) == 1
    assert notifications[0].delivery_status["email"] == "not_configured"
    logs = (
        db.execute(
            select(ProcessingLog).where(ProcessingLog.process_type == "job_alerts")
        )
        .scalars()
        .all()
    )
    assert len(logs) == 1
    assert logs[0].results["status"] == "completed"
    db.close()

    invalid = runner.invoke(cli_module.app, ["job-alerts", "--frequency", "hourly"])
    assert invalid.exit_code == 1
    assert "Invalid frequency" in invalid.output


def test_normalizers_and_unsubscribe_token_are_strict(monkeypatch):
    assert normalize_frequency("Daily") == "daily"
    assert normalize_frequency(" immediate ") == "immediate"
    assert normalize_frequency("weekly") == "weekly"
    with pytest.raises(ValueError):
        normalize_frequency("hourly")
    assert FREQUENCY_WINDOWS["immediate"] == timedelta(hours=1)
    assert normalize_delivery_methods(["email", "email"]) == ["email"]
    assert normalize_delivery_methods(["email", "whatsapp"]) == ["email", "whatsapp"]
    with pytest.raises(ValueError):
        normalize_delivery_methods(["sms"])
    with pytest.raises(ValueError):
        normalize_delivery_methods(["whatsapp"], allowed=("email",))

    token = create_unsubscribe_token(7, 11)
    assert verify_unsubscribe_token(token) == (7, 11)
    assert verify_unsubscribe_token("7.11.deadbeef") is None
    assert verify_unsubscribe_token("7.11") is None
    tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert verify_unsubscribe_token(tampered) is None
    assert verify_unsubscribe_token("7.11.ñ") is None


def test_notification_center_and_alert_ui_contracts():
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    dashboard_html = (frontend / "dashboard.html").read_text(encoding="utf-8")
    dashboard_js = (frontend / "js" / "dashboard-ui.js").read_text(encoding="utf-8")
    index_html = (frontend / "index.html").read_text(encoding="utf-8")
    main_js = (frontend / "js" / "main.js").read_text(encoding="utf-8")
    css = (frontend / "styles" / "seeker.css").read_text(encoding="utf-8")

    assert "onclick=" not in dashboard_html
    assert "onclick=" not in index_html
    assert 'id="markAllNotificationsRead"' in dashboard_html
    assert 'id="notificationStatus"' in dashboard_html
    assert "/users/notifications/${notificationId}/read" in dashboard_js
    assert "/users/notifications/mark-all-read" in dashboard_js
    assert "js-notification-read" in dashboard_js
    assert "delivery_status" in dashboard_js
    assert "not_configured" in dashboard_js

    assert 'value="immediate"' in index_html
    assert 'id="jobAlertEmail"' in index_html
    assert "WhatsApp alerts are not available" in index_html
    assert "js-toggle-alert" in main_js
    assert "/pause" in main_js and "/resume" in main_js
    assert "delivery_methods" in main_js
    assert ".notification-row" in css


def test_explicit_email_only_and_withdrawal(db_session_factory, monkeypatch):
    owner = _create_user(db_session_factory)
    other = _create_user(db_session_factory, email="other@example.org")
    legacy = _create_alert(db_session_factory, owner)
    with db_session_factory() as db:
        db.get(JobAlert, legacy).delivery_opted_in_at = None
        db.commit()
    now = datetime.utcnow()
    jid = _create_job(db_session_factory, "Data Analyst", first_seen=now)
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_a, **_k: [_job_payload(jid, "Data Analyst", now)],
    )
    sent = []
    with TestClient(_create_test_app(db_session_factory, owner)) as client:
        saved = client.post(
            "/api/users/job-alerts", json={"name": "Default", "query": "data"}
        ).json()["id"]
        assert all(
            not a["delivery_methods"]
            for a in client.get("/api/users/job-alerts").json()["alerts"]
        )
        endpoint = f"/api/users/job-alerts/{saved}/email"
        with TestClient(_create_test_app(db_session_factory, other)) as stranger:
            assert stranger.put(endpoint, json={"enabled": True}).status_code == 404
        assert client.put(endpoint, json={"enabled": "yes"}).status_code == 422
        assert client.put(endpoint, json={"enabled": True}).status_code == 200
        result = process_job_alerts(
            session_factory=db_session_factory,
            now=now,
            email_sender=lambda *a: sent.append(a) or True,
        )
        assert result["notifications_created"] == 2 and len(sent) == 1
        assert "Default" in sent[0][1]
        assert client.put(endpoint, json={"enabled": False}).status_code == 200
        with db_session_factory() as db:
            assert db.get(JobAlert, saved).delivery_opted_in_at is None


@pytest.mark.parametrize("failed_commit", [1, 2])
def test_failed_commit_cannot_repeat_a_send(
    db_session_factory, monkeypatch, failed_commit
):
    now = datetime.utcnow()
    uid = _create_user(db_session_factory)
    _create_alert(db_session_factory, uid)
    jid = _create_job(db_session_factory, "Analyst", first_seen=now)
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_a, **_k: [_job_payload(jid, "Analyst", now)],
    )
    sent = []

    def send(*args):
        sent.append(args)
        return True

    with db_session_factory() as db:
        commit = db.commit
        calls = 0

        def fail_once():
            nonlocal calls
            calls += 1
            if calls == failed_commit:
                raise RuntimeError("simulated database outage")
            commit()

        monkeypatch.setattr(db, "commit", fail_once)
        result = process_job_alerts(db=db, now=now, email_sender=send)
        assert result["alerts_failed"] == 1
        assert len(sent) == failed_commit - 1
    process_job_alerts(session_factory=db_session_factory, now=now, email_sender=send)
    assert len(sent) == 1
    with db_session_factory() as db:
        assert (
            db.query(JobAlertDelivery).count()
            == db.query(UserNotification).count()
            == 1
        )
        assert db.query(UserNotification).one().delivery_status["email"] == (
            "unknown" if failed_commit == 2 else "sent"
        )


def test_overlap_claims_one_notification_before_email(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db.models import Base

    engine = create_engine(f"sqlite:///{tmp_path}/overlap.sqlite")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    now = datetime.utcnow()
    uid = _create_user(factory)
    _create_alert(factory, uid)
    jid = _create_job(factory, "Analyst", first_seen=now)
    ready = Barrier(2, timeout=30)
    sent = []

    def search(*args, **kwargs):
        ready.wait()
        return [_job_payload(jid, "Analyst", now)]

    def send(*args):
        with factory() as db:
            assert db.query(JobAlertDelivery).count() == 1
        sent.append(args)
        return True

    monkeypatch.setattr("app.services.search.search_jobs", search)

    def run():
        return process_job_alerts(session_factory=factory, now=now, email_sender=send)

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(lambda _: run(), range(2)))
    assert sum(result["notifications_created"] for result in results) == 1
    assert len(sent) == 1
    with factory() as db:
        assert (
            db.query(JobAlertDelivery).count()
            == db.query(UserNotification).count()
            == 1
        )
    engine.dispose()


def test_verified_deletion_is_manual_scoped_and_reversible(
    db_session_factory, monkeypatch
):
    owner = _create_user(db_session_factory)
    other = _create_user(db_session_factory, email="other@example.org")
    alert_id = _create_alert(db_session_factory, owner)
    other_alert = _create_alert(db_session_factory, other)
    url = "/api/users/me/deletion-request"
    queue = "/api/users/admin/deletion-requests"
    with TestClient(_create_test_app(db_session_factory, owner)) as client:
        assert client.get(url).json() == {"pending": False}
        assert client.post(url, json={"confirm": False}).status_code == 422
        assert client.get(queue).status_code == 403
        with db_session_factory() as db:
            db.get(User, owner).is_verified = False
            db.commit()
        assert client.post(url, json={"confirm": True}).status_code == 403
        with db_session_factory() as db:
            db.get(User, owner).is_verified = True
            db.commit()
        for _ in range(2):
            assert client.post(url, json={"confirm": True}).json() == {"pending": True}
        assert client.get(url).json() == {"pending": True}
        assert (
            client.post(f"/api/users/job-alerts/{alert_id}/resume").status_code == 409
        )
        assert (
            client.post(
                "/api/users/job-alerts", json={"name": "Jobs", "query": "sales"}
            ).status_code
            == 409
        )
        with TestClient(_create_test_app(db_session_factory, other)) as second:
            assert second.get(url).json() == {"pending": False}
            assert second.delete(url).json() == {"pending": False}
            monkeypatch.setattr(
                "app.services.auth_service.is_admin_user", lambda u: u.id == other
            )
            requests = second.get(queue).json()["requests"]
            assert len(requests) == 1 and requests[0]["user_id"] == owner
            assert set(requests[0]) == {"user_id", "requested_at"}
        assert client.delete(url).json() == {"pending": False}
        with db_session_factory() as db:
            assert db.get(User, owner).is_active
            assert db.get(JobAlert, other_alert).is_active
            assert not db.get(JobAlert, alert_id).is_active
            assert db.get(JobAlert, alert_id).delivery_opted_in_at is None
            assert db.get(JobAlert, alert_id).delivery_methods == []


def test_unverified_account_never_receives_alert_email(db_session_factory, monkeypatch):
    now = datetime.utcnow()
    owner = _create_user(db_session_factory)
    _create_alert(db_session_factory, owner)
    with db_session_factory() as db:
        db.get(User, owner).is_verified = False
        db.commit()
    jid = _create_job(db_session_factory, "Analyst", first_seen=now)
    monkeypatch.setattr(
        "app.services.search.search_jobs",
        lambda *_a, **_k: [_job_payload(jid, "Analyst", now)],
    )
    result = process_job_alerts(
        session_factory=db_session_factory,
        now=now,
        email_sender=lambda *_: pytest.fail(
            "Attempted delivery to an unverified account"
        ),
    )
    assert result["notifications_created"] == 1
    with db_session_factory() as db:
        note = db.query(UserNotification).one()
        assert note.delivery_status == {"in_app": "sent", "email": "unverified"}
