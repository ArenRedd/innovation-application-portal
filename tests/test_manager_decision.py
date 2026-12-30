"""Tests for manager auth, CSRF, double decision lock, and revision resubmission."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import RevisionToken
from app.services.detector import detector_service
from tests.conftest import LONG_WORDS_90, login_manager, make_files, make_form_data


def test_manager_requires_auth_and_csrf(test_env):
    client = test_env["client"]
    assert client.get("/api/manager/applications").status_code == 401

    csrf = login_manager(client)
    assert client.get("/api/manager/applications").status_code == 200

    # Logout without CSRF fails
    assert client.post("/api/manager/logout").status_code == 403
    assert client.post("/api/manager/logout", headers={"X-CSRF-Token": csrf}).status_code == 200


def test_double_decision_click_prevented(test_env):
    client = test_env["client"]
    sub = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert sub.status_code == 201

    csrf = login_manager(client)
    apps = client.get("/api/manager/applications").json()["applications"]
    app_id = apps[0]["id"]

    first = client.post(
        f"/api/manager/applications/{app_id}/decision",
        headers={"X-CSRF-Token": csrf},
        json={"outcome": "approved"},
    )
    assert first.status_code == 200
    assert first.json()["status"] == "approved"

    second = client.post(
        f"/api/manager/applications/{app_id}/decision",
        headers={"X-CSRF-Token": csrf},
        json={"outcome": "denied"},
    )
    assert second.status_code == 409
    assert len(test_env["sent_emails"]) == 1


def test_revision_flow_and_expired_link(test_env):
    client = test_env["client"]
    detector_service._scorer_override = lambda _text: 0.25  # flagged -> ai_review
    sub = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert sub.json()["status"] == "ai_review"

    csrf = login_manager(client)
    app_id = client.get("/api/manager/applications").json()["applications"][0]["id"]

    rev_req = client.post(
        f"/api/manager/applications/{app_id}/request-revision",
        headers={"X-CSRF-Token": csrf},
        json={"manager_note": "Please rewrite in your own words."},
    )
    assert rev_req.status_code == 200
    token = rev_req.json()["revision_url"].split("/")[-1]

    # Now applicant submits revised text and detector gives 0.05 -> Stage 2
    detector_service._scorer_override = lambda _text: 0.05
    resub = client.post(
        f"/api/revisions/{token}",
        json={
            "problem_statement": LONG_WORDS_90,
            "solution_proposed": LONG_WORDS_90,
        },
    )
    assert resub.status_code == 200
    assert resub.json()["status"] == "awaiting_decision"

    # Reusing the same link fails with 410
    reuse = client.get(f"/api/revisions/{token}")
    assert reuse.status_code == 410

    # Expired link check
    rev_req2 = client.post(
        f"/api/manager/applications/{app_id}/request-revision",
        headers={"X-CSRF-Token": csrf},
        json={},
    )
    token2 = rev_req2.json()["revision_url"].split("/")[-1]
    db = test_env["db_factory"]()
    row = db.query(RevisionToken).order_by(RevisionToken.id.desc()).first()
    row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.commit()
    db.close()
    assert client.get(f"/api/revisions/{token2}").status_code == 410
