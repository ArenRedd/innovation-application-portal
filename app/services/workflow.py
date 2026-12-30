"""Orchestrates Stage 1 (AI check), Stage 2 (Rubric), Revision, and Stage 3 (Decision)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AICheckResult,
    Application,
    Decision,
    ManagerUser,
    RevisionToken,
    RubricResult,
)
from app.security import generate_token, hash_token
from app.services.detector import (
    DesklibDetectorService,
    DetectorUnavailableError,
    detector_service as default_detector,
)
from app.services.mailer import (
    build_approval_email,
    build_denial_email,
    build_revision_request_email,
    send_and_log_email,
)
from app.services.notifications import notify_manager_channels
from app.services.rubric import evaluate_application_rubric


def run_stage1_ai_check(
    db: Session,
    application: Application,
    *,
    detector: Optional[DesklibDetectorService] = None,
    llm_call: Optional[Callable[[list[dict], str], str]] = None,
    auto_run_rubric: bool = True,
) -> AICheckResult:
    """Run Stage 1 AI detection on configured fields.

    - Score < 15% (0.15): proceed to Stage 2 rubric evaluation
    - Score >= 15% (0.15): mark `ai_review` for manager action
    - Detector unavailable: mark `pending_ai_check` (never invent a score)
    """
    det = detector or default_detector
    checked_fields: Dict[str, str] = {}
    for field_name in settings.ai_checked_fields:
        checked_fields[field_name] = getattr(application, field_name, "") or ""

    attempt_num = (
        db.query(AICheckResult)
        .filter(AICheckResult.application_id == application.id)
        .count()
        + 1
    )

    try:
        report = det.check_sections(checked_fields)
    except DetectorUnavailableError as exc:
        ai_result = AICheckResult(
            application_id=application.id,
            attempt_number=attempt_num,
            model_name=det.model_name,
            status="unavailable",
            section_scores={},
            overall_score=None,
            flagged=False,
            error_message=str(exc),
        )
        application.status = "pending_ai_check"
        application.latest_ai_score = None
        application.ai_flagged = False
        db.add(ai_result)
        db.commit()
        db.refresh(ai_result)
        return ai_result

    ai_result = AICheckResult(
        application_id=application.id,
        attempt_number=attempt_num,
        model_name=report["model_name"],
        status="completed",
        section_scores=report["sections"],
        overall_score=report["overall_score"],
        flagged=report["flagged"],
        error_message=None,
    )
    application.latest_ai_score = report["overall_score"]
    application.ai_flagged = report["flagged"]
    db.add(ai_result)

    if report["flagged"]:
        application.status = "ai_review"
        db.commit()
        db.refresh(ai_result)
        notify_manager_channels(db, application)
        return ai_result

    application.status = "rubric_pending"
    db.commit()
    db.refresh(ai_result)

    if auto_run_rubric:
        run_stage2_rubric(db, application, llm_call=llm_call)
    return ai_result


def run_stage2_rubric(
    db: Session,
    application: Application,
    *,
    llm_call: Optional[Callable[[list[dict], str], str]] = None,
) -> RubricResult:
    """Run Stage 2 LLM rubric scoring; moves to awaiting_decision or rubric_failed."""
    application.status = "rubric_pending"
    db.commit()

    outcome = evaluate_application_rubric(application, llm_call=llm_call)
    rubric = RubricResult(
        application_id=application.id,
        status=outcome["status"],
        model_id=outcome["model_id"],
        prompt_version=outcome["prompt_version"],
        attempts=outcome["attempts"],
        innovation_score=outcome["innovation_score"],
        innovation_reason=outcome["innovation_reason"],
        scalability_score=outcome["scalability_score"],
        scalability_reason=outcome["scalability_reason"],
        economic_impact_score=outcome["economic_impact_score"],
        economic_impact_reason=outcome["economic_impact_reason"],
        inclusivity_diversity_score=outcome["inclusivity_diversity_score"],
        inclusivity_diversity_reason=outcome["inclusivity_diversity_reason"],
        total_score=outcome["total_score"],
        raw_response=outcome["raw_response"],
        error_message=outcome["error_message"],
    )
    db.add(rubric)
    application.status = "awaiting_decision" if outcome["status"] == "completed" else "rubric_failed"
    db.commit()
    db.refresh(rubric)
    notify_manager_channels(db, application)
    return rubric


def request_revision(
    db: Session,
    application: Application,
    manager: ManagerUser,
    *,
    manager_note: Optional[str] = None,
    sender: Optional[Callable[[str, str, str], None]] = None,
) -> tuple[RevisionToken, str, object]:
    if application.decision is not None:
        raise HTTPException(status_code=409, detail="Application already has a final decision.")

    raw_token = generate_token(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.revision_token_ttl_hours)

    rev = RevisionToken(
        application_id=application.id,
        token_hash=hash_token(raw_token),
        requested_fields=list(settings.ai_checked_fields),
        manager_note=(manager_note or "").strip() or None,
        requested_by_id=manager.id,
        expires_at=expires_at,
    )
    application.status = "revision_requested"
    db.add(rev)
    db.commit()
    db.refresh(rev)

    revision_url = f"{settings.app_base_url}/revision/{raw_token}"
    subject, body = build_revision_request_email(
        application, revision_url, settings.revision_token_ttl_hours, rev.manager_note
    )
    email_log = send_and_log_email(
        db,
        application,
        email_type="revision_request",
        subject=subject,
        body=body,
        sender=sender,
    )
    return rev, revision_url, email_log


def record_decision(
    db: Session,
    application: Application,
    manager: ManagerUser,
    outcome: str,
    note: Optional[str] = None,
    *,
    sender: Optional[Callable[[str, str, str], None]] = None,
) -> tuple[Decision, object]:
    """Atomically record a single manager decision (cannot be sent twice) and email applicant."""
    if outcome not in {"approved", "denied"}:
        raise HTTPException(status_code=400, detail="Outcome must be 'approved' or 'denied'.")

    # Atomic status transition prevents concurrent double-clicks from succeeding twice
    res = db.execute(
        update(Application)
        .where(Application.id == application.id)
        .where(Application.status.notin_(["approved", "denied"]))
        .values(status=outcome, updated_at=datetime.now(timezone.utc))
    )
    if res.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A final decision has already been recorded for this application.",
        )

    existing = db.query(Decision).filter(Decision.application_id == application.id).first()
    if existing:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A final decision has already been recorded for this application.",
        )

    decision = Decision(
        application_id=application.id,
        manager_id=manager.id,
        outcome=outcome,
        note=(note or "").strip() or None,
    )
    db.add(decision)
    db.commit()
    db.refresh(decision)
    db.refresh(application)

    if outcome == "approved":
        subject, body = build_approval_email(application)
        email_type = "approval"
    else:
        subject, body = build_denial_email(application)
        email_type = "denial"

    email_log = send_and_log_email(
        db,
        application,
        email_type=email_type,
        subject=subject,
        body=body,
        sender=sender,
    )
    return decision, email_log
