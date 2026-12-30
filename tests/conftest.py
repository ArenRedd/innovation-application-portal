"""Shared pytest fixtures with isolated SQLite DB, temp storage, and mocked services."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["AI_DETECTOR_SKIP_LOAD"] = "1"
os.environ["COOKIE_SECURE"] = "false"

import ai_detector_api  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import ManagerUser  # noqa: E402
from app.security import hash_password, rate_limiter  # noqa: E402
from app.services import mailer, workflow  # noqa: E402
from app.services.detector import detector_service  # noqa: E402


LONG_WORDS_90 = " ".join(["innovation"] * 90)


def make_form_data(**overrides):
    data = {
        "applicant_name": "Priya Nair",
        "applicant_email": "priya@example.com",
        "applicant_phone": "+91 9876543210",
        "voucher_type": "A",
        "incubation_center": "Arifa Innovation & Incubation Council",
        "mentor_name": "Dr. Kumar",
        "project_title": "Solar Moisture Sensor",
        "product_name": "AgroSense Mini",
        "innovation_type": "Product",
        "sector": "Agriculture & Food Tech",
        "sub_sector": "Precision Irrigation",
        "problem_statement": LONG_WORDS_90,
        "solution_proposed": LONG_WORDS_90,
        "detailed_description": "Low-cost solar-powered soil moisture monitoring node.",
        "invention_or_upgrade": "Invention",
        "project_scope": "Field pilot across 15 farms in Nagapattinam.",
        "project_need": "Reduces irrigation water waste by 30 percent.",
        "competitive_advantage": "Zero grid power required and 40 percent cheaper.",
        "social_environmental_impact": "Saves groundwater and supports smallholders.",
        "collaborations": "Local agri cooperative",
        "tangible_benefits": "Lower pump electricity cost and higher yield.",
        "price_advantage": "INR 2,500 per node vs INR 4,500 imported.",
        "team_size": "2",
        "team_members_json": json.dumps([
            {"role": "Hardware Engineer", "discipline": "Electronics"},
            {"role": "Agronomy Lead", "discipline": "Agriculture"},
        ]),
        "team_diversity_description": "Multidisciplinary hardware and farming team.",
        "budget_rd_design": "50000",
        "budget_raw_materials": "40000",
        "budget_fabrication": "80000",
        "budget_ipr": "30000",
        "budget_testing_certification": "60000",
        "budget_feasibility_commercialisation": "40000",
        "target_completion_date": "2027-06-30",
    }
    data.update(overrides)
    return data


def make_files(ppt_bytes: bytes = b"%PDF-1.4 fake deck", ppt_name: str = "deck.pdf"):
    return {
        "consent_letter": ("consent.pdf", b"%PDF-1.4 consent", "application/pdf"),
        "ppt_presentation": (ppt_name, ppt_bytes, "application/pdf"),
    }


VALID_RUBRIC_JSON = json.dumps({
    "innovation": {"score": 38, "reason": "Strong novelty in low-power sensing. Clear edge over imports."},
    "scalability": {"score": 20, "reason": "Easy to manufacture locally. Applicable across farming regions."},
    "economic_impact": {"score": 16, "reason": "Reduces farmer input costs. Supports regional assembly jobs."},
    "inclusivity_diversity": {"score": 8, "reason": "Combines electronics and agronomy. Directly benefits smallholders."},
})


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings.storage_dir = (tmp_path / "private_storage").resolve()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    rate_limiter.reset()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    # Seed manager account
    db = SessionLocal()
    mgr = ManagerUser(
        email="manager@aiic.test",
        full_name="AIIC Manager",
        password_hash=hash_password("StrongPass123!"),
        is_active=True,
    )
    db.add(mgr)
    db.commit()
    db.close()

    # Default mock detector (10% clean) and mock SMTP + LLM
    sent_emails = []
    detector_service._scorer_override = lambda _text: 0.10
    monkeypatch.setattr(mailer, "smtp_sender", lambda to, subj, body: sent_emails.append((to, subj, body)))
    monkeypatch.setattr(workflow, "evaluate_application_rubric", lambda app, llm_call=None: {
        "status": "completed",
        "model_id": "mock-model",
        "prompt_version": "v1.0",
        "attempts": 1,
        "innovation_score": 38,
        "innovation_reason": "Novel sensor design.",
        "scalability_score": 20,
        "scalability_reason": "Scales across farms.",
        "economic_impact_score": 16,
        "economic_impact_reason": "Saves farmer costs.",
        "inclusivity_diversity_score": 8,
        "inclusivity_diversity_reason": "Multidisciplinary team.",
        "total_score": 82,
        "raw_response": VALID_RUBRIC_JSON,
        "error_message": None,
    })

    client = TestClient(ai_detector_api.app)
    yield {
        "client": client,
        "sent_emails": sent_emails,
        "storage_dir": settings.storage_dir,
        "db_factory": SessionLocal,
    }
    detector_service._scorer_override = None


def login_manager(client: TestClient) -> str:
    res = client.post(
        "/api/manager/login",
        json={"email": "manager@aiic.test", "password": "StrongPass123!"},
    )
    assert res.status_code == 200, res.text
    return res.json()["csrf_token"]
