"""Protected manager routes: auth, dashboard, detail, files, retries, decisions, emails."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Application, ApplicationFile, EmailLog, ManagerSession, ManagerUser
from app.schemas import DecisionRequest, ManagerLoginRequest, RevisionRequestPayload
from app.security import (
    client_ip,
    create_manager_session,
    delete_manager_session,
    rate_limiter,
    require_manager_session,
    verify_csrf,
    verify_password,
)
from app.services.mailer import (
    build_approval_email,
    build_denial_email,
    send_and_log_email,
)
from app.services.workflow import (
    record_decision,
    request_revision,
    run_stage1_ai_check,
    run_stage2_rubric,
)
from app.storage import resolve_stored_file

router = APIRouter(prefix="/api/manager", tags=["manager"])


def _serialize_summary(app_row: Application) -> dict:
    latest_rubric = app_row.rubric_results[0] if app_row.rubric_results else None
    return {
        "id": app_row.id,
        "reference_code": app_row.reference_code,
        "status": app_row.status,
        "applicant_name": app_row.applicant_name,
        "applicant_email": app_row.applicant_email,
        "project_title": app_row.project_title,
        "product_name": app_row.product_name,
        "voucher_type": app_row.voucher_type,
        "voucher_amount_inr": app_row.voucher_amount_inr,
        "sector": app_row.sector,
        "budget_total": app_row.budget_total,
        "latest_ai_score": app_row.latest_ai_score,
        "latest_ai_score_percent": (
            round(app_row.latest_ai_score * 100, 1)
            if app_row.latest_ai_score is not None
            else None
        ),
        "ai_flagged": app_row.ai_flagged,
        "rubric_total": latest_rubric.total_score if latest_rubric and latest_rubric.status == "completed" else None,
        "created_at": app_row.created_at.isoformat(),
    }


def _serialize_detail(app_row: Application) -> dict:
    latest_ai = app_row.ai_checks[0] if app_row.ai_checks else None
    latest_rubric = app_row.rubric_results[0] if app_row.rubric_results else None
    return {
        "id": app_row.id,
        "reference_code": app_row.reference_code,
        "status": app_row.status,
        "created_at": app_row.created_at.isoformat(),
        "updated_at": app_row.updated_at.isoformat(),
        "revision_count": app_row.revision_count,
        "applicant": {
            "name": app_row.applicant_name,
            "email": app_row.applicant_email,
            "phone": app_row.applicant_phone,
        },
        "voucher": {
            "type": app_row.voucher_type,
            "amount_inr": app_row.voucher_amount_inr,
        },
        "project": {
            "incubation_center": app_row.incubation_center,
            "mentor_name": app_row.mentor_name,
            "project_title": app_row.project_title,
            "product_name": app_row.product_name,
            "innovation_type": app_row.innovation_type,
            "sector": app_row.sector,
            "sub_sector": app_row.sub_sector,
            "target_completion_date": app_row.target_completion_date,
        },
        "idea": {
            "problem_statement": app_row.problem_statement,
            "solution_proposed": app_row.solution_proposed,
            "detailed_description": app_row.detailed_description,
            "invention_or_upgrade": app_row.invention_or_upgrade,
            "project_scope": app_row.project_scope,
            "project_need": app_row.project_need,
            "competitive_advantage": app_row.competitive_advantage,
            "social_environmental_impact": app_row.social_environmental_impact,
            "collaborations": app_row.collaborations,
            "tangible_benefits": app_row.tangible_benefits,
            "price_advantage": app_row.price_advantage,
        },
        "team": {
            "team_size": app_row.team_size,
            "diversity_description": app_row.team_diversity_description,
            "members": [
                {"id": m.id, "role": m.role, "discipline": m.discipline}
                for m in app_row.team_members
            ],
        },
        "budget": {
            "rd_design": app_row.budget_rd_design,
            "raw_materials": app_row.budget_raw_materials,
            "fabrication": app_row.budget_fabrication,
            "ipr": app_row.budget_ipr,
            "testing_certification": app_row.budget_testing_certification,
            "feasibility_commercialisation": app_row.budget_feasibility_commercialisation,
            "total": app_row.budget_total,
        },
        "files": [
            {
                "id": f.id,
                "file_kind": f.file_kind,
                "original_filename": f.original_filename,
                "size_bytes": f.size_bytes,
                "download_url": f"/api/manager/applications/{app_row.id}/files/{f.id}",
            }
            for f in app_row.files
        ],
        "ai_flag_threshold_percent": round(settings.ai_flag_threshold * 100, 1),
        "latest_ai_score": app_row.latest_ai_score,
        "latest_ai_score_percent": (
            round(app_row.latest_ai_score * 100, 1)
            if app_row.latest_ai_score is not None
            else None
        ),
        "ai_flagged": app_row.ai_flagged,
        "ai_check": (
            {
                "id": latest_ai.id,
                "attempt_number": latest_ai.attempt_number,
                "model_name": latest_ai.model_name,
                "status": latest_ai.status,
                "section_scores": latest_ai.section_scores,
                "overall_score": latest_ai.overall_score,
                "overall_score_percent": (
                    round(latest_ai.overall_score * 100, 1)
                    if latest_ai.overall_score is not None
                    else None
                ),
                "flagged": latest_ai.flagged,
                "error_message": latest_ai.error_message,
                "checked_at": latest_ai.checked_at.isoformat(),
            }
            if latest_ai
            else None
        ),
        "rubric": (
            {
                "id": latest_rubric.id,
                "status": latest_rubric.status,
                "model_id": latest_rubric.model_id,
                "prompt_version": latest_rubric.prompt_version,
                "attempts": latest_rubric.attempts,
                "innovation": {
                    "score": latest_rubric.innovation_score,
                    "max": 45,
                    "reason": latest_rubric.innovation_reason,
                },
                "scalability": {
                    "score": latest_rubric.scalability_score,
                    "max": 25,
                    "reason": latest_rubric.scalability_reason,
                },
                "economic_impact": {
                    "score": latest_rubric.economic_impact_score,
                    "max": 20,
                    "reason": latest_rubric.economic_impact_reason,
                },
                "inclusivity_diversity": {
                    "score": latest_rubric.inclusivity_diversity_score,
                    "max": 10,
                    "reason": latest_rubric.inclusivity_diversity_reason,
                },
                "total_score": latest_rubric.total_score,
                "error_message": latest_rubric.error_message,
                "evaluated_at": latest_rubric.evaluated_at.isoformat(),
            }
            if latest_rubric
            else None
        ),
        "decision": (
            {
                "outcome": app_row.decision.outcome,
                "note": app_row.decision.note,
                "decided_at": app_row.decision.decided_at.isoformat(),
                "manager_name": app_row.decision.manager.full_name,
                "manager_email": app_row.decision.manager.email,
            }
            if app_row.decision
            else None
        ),
        "email_logs": [
            {
                "id": log.id,
                "email_type": log.email_type,
                "recipient_email": log.recipient_email,
                "subject": log.subject,
                "status": log.status,
                "error_message": log.error_message,
                "attempt_number": log.attempt_number,
                "sent_at": log.sent_at.isoformat(),
            }
            for log in app_row.email_logs
        ],
    }


@router.post("/login")
def manager_login(
    payload: ManagerLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    rate_limiter.check(
        f"login:{client_ip(request)}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
    )
    email = payload.email.strip().lower()
    manager = db.query(ManagerUser).filter(ManagerUser.email == email).first()
    if not manager or not manager.is_active or not verify_password(payload.password, manager.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    _, csrf_token = create_manager_session(db, manager, response)
    return {
        "manager": {"id": manager.id, "email": manager.email, "full_name": manager.full_name},
        "csrf_token": csrf_token,
    }


@router.post("/logout")
def manager_logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(verify_csrf),
):
    delete_manager_session(db, request, response)
    return {"status": "logged_out"}


@router.get("/me")
def manager_me(sess: ManagerSession = Depends(require_manager_session)):
    return {
        "manager": {
            "id": sess.manager.id,
            "email": sess.manager.email,
            "full_name": sess.manager.full_name,
        },
        "csrf_token": sess.csrf_token,
    }


@router.get("/applications")
def list_applications(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(require_manager_session),
):
    q = db.query(Application).order_by(Application.created_at.desc())
    if status and status != "all":
        q = q.filter(Application.status == status)
    apps = q.all()
    counts_raw = db.query(Application.status).all()
    counts = {}
    for (st,) in counts_raw:
        counts[st] = counts.get(st, 0) + 1
    return {"applications": [_serialize_summary(a) for a in apps], "counts": counts}


@router.get("/applications/{app_id}")
def get_application_detail(
    app_id: int,
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(require_manager_session),
):
    app_row = db.query(Application).filter(Application.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found.")
    return _serialize_detail(app_row)


@router.get("/applications/{app_id}/files/{file_id}")
def download_application_file(
    app_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(require_manager_session),
):
    file_row = (
        db.query(ApplicationFile)
        .filter(ApplicationFile.id == file_id, ApplicationFile.application_id == app_id)
        .first()
    )
    if not file_row:
        raise HTTPException(status_code=404, detail="File not found.")
    path = resolve_stored_file(file_row.stored_filename)
    return FileResponse(
        path=str(path),
        filename=file_row.original_filename,
        media_type=file_row.content_type or "application/octet-stream",
    )


@router.post("/applications/{app_id}/retry-ai")
def retry_ai_check(
    app_id: int,
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(verify_csrf),
):
    app_row = db.query(Application).filter(Application.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found.")
    if app_row.decision is not None:
        raise HTTPException(status_code=409, detail="Application already has a final decision.")
    run_stage1_ai_check(db, app_row)
    db.refresh(app_row)
    return _serialize_detail(app_row)


@router.post("/applications/{app_id}/continue-to-rubric")
def continue_to_rubric(
    app_id: int,
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(verify_csrf),
):
    app_row = db.query(Application).filter(Application.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found.")
    if app_row.decision is not None:
        raise HTTPException(status_code=409, detail="Application already has a final decision.")
    run_stage2_rubric(db, app_row)
    db.refresh(app_row)
    return _serialize_detail(app_row)


@router.post("/applications/{app_id}/request-revision")
def manager_request_revision(
    app_id: int,
    payload: RevisionRequestPayload,
    db: Session = Depends(get_db),
    sess: ManagerSession = Depends(verify_csrf),
):
    app_row = db.query(Application).filter(Application.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found.")
    rev, revision_url, email_log = request_revision(
        db, app_row, sess.manager, manager_note=payload.manager_note
    )
    db.refresh(app_row)
    return {
        "application": _serialize_detail(app_row),
        "revision_expires_at": rev.expires_at.isoformat(),
        "revision_url": revision_url,
        "email_status": email_log.status,
    }


@router.post("/applications/{app_id}/decision")
def make_decision(
    app_id: int,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    sess: ManagerSession = Depends(verify_csrf),
):
    app_row = db.query(Application).filter(Application.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found.")
    record_decision(db, app_row, sess.manager, payload.outcome, note=payload.note)
    db.refresh(app_row)
    return _serialize_detail(app_row)


@router.post("/applications/{app_id}/retry-email/{log_id}")
def retry_email(
    app_id: int,
    log_id: int,
    db: Session = Depends(get_db),
    _sess: ManagerSession = Depends(verify_csrf),
):
    app_row = db.query(Application).filter(Application.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found.")
    old_log = (
        db.query(EmailLog)
        .filter(EmailLog.id == log_id, EmailLog.application_id == app_id)
        .first()
    )
    if not old_log:
        raise HTTPException(status_code=404, detail="Email log entry not found.")

    if old_log.email_type == "approval":
        subject, body = build_approval_email(app_row)
    elif old_log.email_type == "denial":
        subject, body = build_denial_email(app_row)
    else:
        subject, body = old_log.subject, old_log.body

    new_log = send_and_log_email(
        db,
        app_row,
        email_type=old_log.email_type,
        subject=subject,
        body=body,
    )
    db.refresh(app_row)
    return {"email_log_id": new_log.id, "status": new_log.status, "application": _serialize_detail(app_row)}
