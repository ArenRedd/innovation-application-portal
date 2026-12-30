"""Tests for Stage 2 LLM rubric validation, PII stripping, and retry behavior."""
from __future__ import annotations

import json

from app.models import Application
from app.services.rubric import build_sanitized_project_payload, evaluate_application_rubric
from tests.conftest import VALID_RUBRIC_JSON, make_files, make_form_data


def _create_app(test_env):
    client = test_env["client"]
    res = client.post("/api/applications", data=make_form_data(), files=make_files())
    assert res.status_code == 201
    db = test_env["db_factory"]()
    app_row = db.query(Application).filter_by(reference_code=res.json()["reference_code"]).first()
    _ = list(app_row.team_members)
    return db, app_row


def test_pii_stripped_from_rubric_payload(test_env):
    db, app_row = _create_app(test_env)
    payload = build_sanitized_project_payload(app_row)
    serialized = json.dumps(payload)
    assert "Priya Nair" not in serialized
    assert "priya@example.com" not in serialized
    assert "9876543210" not in serialized
    assert payload["team"]["member_count"] == 2
    db.close()


def test_bad_llm_json_retries_twice_then_fails(test_env):
    db, app_row = _create_app(test_env)
    attempts = {"count": 0}

    def bad_llm(_messages, _model_id):
        attempts["count"] += 1
        return "not json at all {broken"

    result = evaluate_application_rubric(app_row, llm_call=bad_llm)
    assert attempts["count"] == 3  # initial + 2 retries
    assert result["status"] == "failed"
    assert result["attempts"] == 3
    assert result["total_score"] is None
    db.close()


def test_out_of_range_score_rejected_then_succeeds_on_retry(test_env):
    db, app_row = _create_app(test_env)
    responses = [
        json.dumps({
            "innovation": {"score": 99, "reason": "Too high."},  # invalid > 45
            "scalability": {"score": 20, "reason": "Ok."},
            "economic_impact": {"score": 15, "reason": "Ok."},
            "inclusivity_diversity": {"score": 8, "reason": "Ok."},
        }),
        VALID_RUBRIC_JSON,
    ]

    def flaky_llm(_messages, _model_id):
        return responses.pop(0)

    result = evaluate_application_rubric(app_row, llm_call=flaky_llm)
    assert result["status"] == "completed"
    assert result["attempts"] == 2
    assert result["total_score"] == 82  # 38 + 20 + 16 + 8 computed in code
    db.close()
