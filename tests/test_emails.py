"""Tests for exact Approval/Denial email wording and SMTP failure retry."""
from __future__ import annotations

from app.services import mailer
from tests.conftest import login_manager, make_files, make_form_data


def test_approval_email_exact_template_and_forbidden_words(test_env):
    client = test_env["client"]
    client.post("/api/applications", data=make_form_data(), files=make_files())
    csrf = login_manager(client)
    app_id = client.get("/api/manager/applications").json()["applications"][0]["id"]

    res = client.post(
        f"/api/manager/applications/{app_id}/decision",
        headers={"X-CSRF-Token": csrf},
        json={"outcome": "approved"},
    )
    assert res.status_code == 200
    to, subject, body = test_env["sent_emails"][0]
    assert to == "priya@example.com"
    assert subject == "Your IVP application: next step"
    assert 'Your application "Solar Moisture Sensor" has been approved by the incubation manager.' in body
    assert "AI detection score: 10.0%" in body
    assert "Arifa Knowledge, Esanur, Keelaiyur, Tamil Nadu 611103" in body
    assert "Arifa Innovation & Incubation Council" in body
    assert "shortlisted" not in body.lower()
    assert "selected" not in body.lower()
    assert "82" not in body  # Must NOT include rubric score


def test_denial_email_exact_template(test_env):
    client = test_env["client"]
    client.post("/api/applications", data=make_form_data(), files=make_files())
    csrf = login_manager(client)
    app_id = client.get("/api/manager/applications").json()["applications"][0]["id"]

    res = client.post(
        f"/api/manager/applications/{app_id}/decision",
        headers={"X-CSRF-Token": csrf},
        json={"outcome": "denied"},
    )
    assert res.status_code == 200
    to, subject, body = test_env["sent_emails"][0]
    assert to == "priya@example.com"
    assert subject == "Your IVP application"
    assert 'Thank you for applying with "Solar Moisture Sensor".' in body
    assert "We are sorry to tell you that your application has not been approved." in body
    assert "Arifa Innovation & Incubation Council" in body


def test_email_failure_logged_and_retryable(test_env, monkeypatch):
    client = test_env["client"]
    client.post("/api/applications", data=make_form_data(), files=make_files())
    csrf = login_manager(client)
    app_id = client.get("/api/manager/applications").json()["applications"][0]["id"]

    def failing_smtp(_to, _subj, _body):
        raise RuntimeError("SMTP connection refused")

    monkeypatch.setattr(mailer, "smtp_sender", failing_smtp)
    res = client.post(
        f"/api/manager/applications/{app_id}/decision",
        headers={"X-CSRF-Token": csrf},
        json={"outcome": "denied"},
    )
    assert res.status_code == 200
    log = res.json()["email_logs"][0]
    assert log["status"] == "failed"

    # Now restore working SMTP and retry
    sent = []
    monkeypatch.setattr(mailer, "smtp_sender", lambda to, s, b: sent.append((to, s, b)))
    retry = client.post(
        f"/api/manager/applications/{app_id}/retry-email/{log['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert retry.status_code == 200
    assert retry.json()["status"] == "sent"
    assert len(sent) == 1
