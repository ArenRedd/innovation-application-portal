"""Tests for database persistence, form validation, server budget calculation, and uploads."""
from __future__ import annotations

from app.config import settings
from app.models import Application, ApplicationFile, TeamMember
from tests.conftest import make_files, make_form_data


def test_valid_submission_persists_db_and_private_files(test_env):
    client = test_env["client"]
    res = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["voucher_amount_inr"] == 300_000
    assert body["budget_total"] == 300_000  # 50+40+80+30+60+40k computed server-side
    assert body["status"] == "awaiting_decision"

    db = test_env["db_factory"]()
    app_row = db.query(Application).filter_by(reference_code=body["reference_code"]).first()
    assert app_row is not None
    assert len(db.query(TeamMember).filter_by(application_id=app_row.id).all()) == 2
    files = db.query(ApplicationFile).filter_by(application_id=app_row.id).all()
    assert len(files) == 2
    for f in files:
        # Renamed with UUID and stored outside static/
        assert f.stored_filename != f.original_filename
        stored_path = test_env["storage_dir"] / f.stored_filename
        assert stored_path.is_file()
        assert settings.static_dir not in stored_path.parents
    db.close()


def test_oversized_ppt_rejected(test_env):
    client = test_env["client"]
    big_bytes = b"0" * (15 * 1024 * 1024 + 1)
    res = client.post(
        "/api/applications",
        data=make_form_data(),
        files=make_files(ppt_bytes=big_bytes, ppt_name="huge.pptx"),
    )
    assert res.status_code == 413
    assert "15 MB" in res.json()["detail"]


def test_invalid_file_extension_rejected(test_env):
    client = test_env["client"]
    res = client.post(
        "/api/applications",
        data=make_form_data(),
        files=make_files(ppt_bytes=b"abc", ppt_name="malware.exe"),
    )
    assert res.status_code == 400
    assert "unsupported file type" in res.json()["detail"].lower()


def test_min_80_words_enforced(test_env):
    client = test_env["client"]
    res = client.post(
        "/api/applications",
        data=make_form_data(problem_statement="too short answer"),
        files=make_files(),
    )
    assert res.status_code == 400
    assert "80 words" in res.json()["detail"]
