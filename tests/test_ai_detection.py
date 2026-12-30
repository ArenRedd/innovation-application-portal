"""Tests for Stage 1 AI detection threshold (14.9% vs 15.0%), chunking, and unavailable state."""
from __future__ import annotations

from app.models import Application
from app.services.detector import detector_service
from tests.conftest import make_files, make_form_data


def test_score_14_9_percent_proceeds_to_stage2(test_env):
    client = test_env["client"]
    detector_service._scorer_override = lambda _text: 0.149

    res = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert res.status_code == 201, res.text
    assert res.json()["status"] == "awaiting_decision"

    db = test_env["db_factory"]()
    app_row = db.query(Application).filter_by(reference_code=res.json()["reference_code"]).first()
    assert app_row.latest_ai_score == 0.149
    assert app_row.ai_flagged is False
    db.close()


def test_score_15_0_percent_goes_to_ai_review(test_env):
    client = test_env["client"]
    detector_service._scorer_override = lambda _text: 0.15

    res = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert res.status_code == 201, res.text
    assert res.json()["status"] == "ai_review"

    db = test_env["db_factory"]()
    app_row = db.query(Application).filter_by(reference_code=res.json()["reference_code"]).first()
    assert app_row.latest_ai_score == 0.15
    assert app_row.ai_flagged is True
    assert len(app_row.rubric_results) == 0  # Rubric must NOT run automatically when flagged
    db.close()


def test_higher_section_score_is_used(test_env):
    client = test_env["client"]
    calls = {"n": 0}

    def varied(_text):
        calls["n"] += 1
        return 0.08 if calls["n"] == 1 else 0.19

    detector_service._scorer_override = varied
    res = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert res.status_code == 201
    assert res.json()["status"] == "ai_review"

    db = test_env["db_factory"]()
    app_row = db.query(Application).filter_by(reference_code=res.json()["reference_code"]).first()
    assert app_row.latest_ai_score == 0.19
    db.close()


def test_detector_unavailable_sets_pending_ai_check_without_invented_score(test_env):
    client = test_env["client"]
    detector_service._scorer_override = None
    detector_service.model = None
    detector_service.model_error = "Model offline for test"

    res = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert res.status_code == 201
    assert res.json()["status"] == "pending_ai_check"

    db = test_env["db_factory"]()
    app_row = db.query(Application).filter_by(reference_code=res.json()["reference_code"]).first()
    assert app_row.latest_ai_score is None
    assert app_row.ai_checks[0].status == "unavailable"
    db.close()


def test_long_text_chunking_weighted_average(test_env):
    seen = []

    def scorer(chunk: str) -> float:
        seen.append(len(chunk.split()))
        return 0.10 if len(seen) == 1 else 0.20

    detector_service._scorer_override = scorer
    long_text = " ".join(["word"] * 900)
    res = detector_service.score_text(long_text)
    assert res["chunks"] >= 2
    assert 0.10 < res["score"] < 0.20
