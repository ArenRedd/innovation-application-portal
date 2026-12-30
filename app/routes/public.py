"""Public API endpoints: form submission, revision resubmission, health, and /detect."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Dict, List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Application, ApplicationFile, RevisionToken, TeamMember
from app.schemas import (
    EMAIL_RE,
    VOUCHER_AMOUNTS,
    DetectBatchSubmission,
    DetectSubmission,
    TeamMemberInput,
    word_count,
)
from app.security import client_ip, hash_token, rate_limiter
from app.services.detector import DetectorUnavailableError, detector_service
from app.services.workflow import run_stage1_ai_check
from app.storage import (
    ALLOWED_CONSENT_EXTS,
    ALLOWED_PPT_EXTS,
    delete_stored_file,
    validate_and_store_upload,
)

router = APIRouter(tags=["public"])


def _require_non_empty(value: str, label: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail=f"{label} is required.")
    return cleaned


def _parse_non_negative_int(value: str, label: str) -> int:
    raw = (value or "").strip()
    if raw == "":
        raise HTTPException(status_code=400, detail=f"{label} is required.")
    try:
        parsed = int(float(raw))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{label} must be a valid integer INR amount.") from exc
    if float(raw) != float(parsed):
        raise HTTPException(status_code=400, detail=f"{label} must be a whole INR amount.")
    if parsed < 0:
        raise HTTPException(status_code=400, detail=f"{label} cannot be negative.")
    return parsed


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.get("/health")
def health():
    return {
        "status": "ok",
        "model": detector_service.model_name,
        "model_loaded": detector_service.is_loaded,
        "checked_fields": settings.ai_checked_fields,
        "min_words": detector_service.min_words,
        "flag_threshold": detector_service.flag_threshold,
        "error": detector_service.model_error,
    }


@router.get("/api/config/public")
def public_config():
    return {
        "app_name": settings.app_name,
        "checked_fields": settings.ai_checked_fields,
        "ai_min_words": settings.ai_min_words,
        "ai_flag_threshold_percent": round(settings.ai_flag_threshold * 100, 1),
        "max_ppt_mb": settings.max_ppt_mb,
        "max_consent_mb": settings.max_consent_mb,
        "vouchers": VOUCHER_AMOUNTS,
    }


@router.post("/detect")
def detect(sub: DetectSubmission):
    try:
        return detector_service.score_text(sub.text)
    except DetectorUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"AI detector model is not loaded: {exc}") from exc


@router.post("/detect/batch")
def detect_batch(batch: DetectBatchSubmission):
    field_results: Dict[str, dict] = {}
    combined_parts: List[str] = []
    try:
        for key, value in batch.fields.items():
            clean = (value or "").strip()
            if not clean:
                continue
            field_results[key] = detector_service.score_text(clean)
            combined_parts.append(clean)
        combined_text = "\n\n".join(combined_parts)
        combined_result = (
            detector_service.score_text(combined_text)
            if combined_text
            else {"verdict": "too_short", "words": 0, "score": None, "score_percent": None}
        )
    except DetectorUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"AI detector model is not loaded: {exc}") from exc

    return {"fields": field_results, "combined": combined_result}


@router.post("/api/applications", status_code=201)
async def submit_application(
    request: Request,
    db: Session = Depends(get_db),
    # Applicant
    applicant_name: str = Form(...),
    applicant_email: str = Form(...),
    applicant_phone: str = Form(...),
    # Voucher
    voucher_type: str = Form(...),
    # Project
    incubation_center: str = Form(...),
    mentor_name: str = Form(""),
    project_title: str = Form(...),
    product_name: str = Form(...),
    innovation_type: str = Form(...),
    sector: str = Form(...),
    sub_sector: str = Form(...),
    # Idea (no summary field)
    problem_statement: str = Form(...),
    solution_proposed: str = Form(...),
    detailed_description: str = Form(...),
    invention_or_upgrade: str = Form(...),
    project_scope: str = Form(...),
    project_need: str = Form(...),
    competitive_advantage: str = Form(...),
    social_environmental_impact: str = Form(...),
    collaborations: str = Form(...),
    tangible_benefits: str = Form(...),
    price_advantage: str = Form(...),
    # Team (no caste or religion)
    team_size: str = Form(...),
    team_members_json: str = Form(...),
    team_diversity_description: str = Form(""),
    # Budget in INR (total computed server-side)
    budget_rd_design: str = Form(...),
    budget_raw_materials: str = Form(...),
    budget_fabrication: str = Form(...),
    budget_ipr: str = Form(...),
    budget_testing_certification: str = Form(...),
    budget_feasibility_commercialisation: str = Form(...),
    # Timeline
    target_completion_date: str = Form(...),
    # Files
    consent_letter: UploadFile = File(...),
    ppt_presentation: UploadFile = File(...),
):
    rate_limiter.check(
        f"submit:{client_ip(request)}",
        settings.submit_rate_limit,
        settings.submit_rate_window_seconds,
    )

    # Validate applicant & voucher
    a_name = _require_non_empty(applicant_name, "Applicant name")
    a_email = _require_non_empty(applicant_email, "Applicant email").lower()
    if not EMAIL_RE.match(a_email):
        raise HTTPException(status_code=400, detail="Please enter a valid applicant email address.")
    a_phone = _require_non_empty(applicant_phone, "Applicant phone")

    v_type = _require_non_empty(voucher_type, "Voucher type").upper()
    if v_type not in VOUCHER_AMOUNTS:
        raise HTTPException(status_code=400, detail="Voucher type must be 'A' or 'B'.")

    # Validate project & idea fields
    inc_center = _require_non_empty(incubation_center, "Incubation center")
    p_title = _require_non_empty(project_title, "Project title")
    prod_name = _require_non_empty(product_name, "Product name")
    innov_type = _require_non_empty(innovation_type, "Innovation type")
    sec = _require_non_empty(sector, "Sector")
    sub_sec = _require_non_empty(sub_sector, "Sub sector")

    prob_stmt = _require_non_empty(problem_statement, "Problem statement")
    sol_prop = _require_non_empty(solution_proposed, "Proposed solution")
    det_desc = _require_non_empty(detailed_description, "Detailed description")
    inv_upg = _require_non_empty(invention_or_upgrade, "Invention or upgrade")
    scope = _require_non_empty(project_scope, "Scope of the project")
    need = _require_non_empty(project_need, "Need of this project")
    comp_adv = _require_non_empty(competitive_advantage, "Competitive and technical advantage")
    soc_env = _require_non_empty(social_environmental_impact, "Social and environmental impact")
    collab = _require_non_empty(collaborations, "Collaborations")
    tangible = _require_non_empty(tangible_benefits, "Tangible benefits")
    price_adv = _require_non_empty(price_advantage, "Price advantage")
    target_date = _require_non_empty(target_completion_date, "Target completion date")

    # Enforce minimum word count on every AI-checked section
    field_map = {
        "problem_statement": prob_stmt,
        "solution_proposed": sol_prop,
        "detailed_description": det_desc,
        "project_scope": scope,
        "project_need": need,
        "competitive_advantage": comp_adv,
        "social_environmental_impact": soc_env,
        "collaborations": collab,
        "tangible_benefits": tangible,
        "price_advantage": price_adv,
    }
    for fname in settings.ai_checked_fields:
        text_val = field_map.get(fname, "")
        wc = word_count(text_val)
        if wc < settings.ai_min_words:
            pretty = fname.replace("_", " ").title()
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{pretty} must be at least {settings.ai_min_words} words "
                    f"(currently {wc} words)."
                ),
            )

    # Validate team
    parsed_team_size = _parse_non_negative_int(team_size, "Number of team members")
    if parsed_team_size < 1 or parsed_team_size > 50:
        raise HTTPException(status_code=400, detail="Number of team members must be between 1 and 50.")
    try:
        raw_members = json.loads(team_members_json)
        if not isinstance(raw_members, list):
            raise ValueError("Team members must be a list.")
        members = [TeamMemberInput.model_validate(item) for item in raw_members]
    except (json.JSONDecodeError, ValueError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid team members data: {exc}") from exc

    if len(members) != parsed_team_size:
        raise HTTPException(
            status_code=400,
            detail=f"Expected {parsed_team_size} team member entries, received {len(members)}.",
        )

    # Validate budget & compute total strictly on the server
    b_rd = _parse_non_negative_int(budget_rd_design, "R&D and design budget")
    b_raw = _parse_non_negative_int(budget_raw_materials, "Raw materials budget")
    b_fab = _parse_non_negative_int(budget_fabrication, "Fabrication and prototype budget")
    b_ipr = _parse_non_negative_int(budget_ipr, "IPR and patents budget")
    b_test = _parse_non_negative_int(budget_testing_certification, "Market research/testing budget")
    b_feas = _parse_non_negative_int(
        budget_feasibility_commercialisation, "Feasibility/commercialisation budget"
    )
    budget_total = b_rd + b_raw + b_fab + b_ipr + b_test + b_feas

    # Validate and store uploads outside public static directory
    saved_files_to_cleanup: List[str] = []
    try:
        c_orig, c_stored, c_size, c_mime = await validate_and_store_upload(
            consent_letter,
            allowed_exts=ALLOWED_CONSENT_EXTS,
            max_bytes=settings.max_consent_bytes,
            label="Knowledge Partner consent letter",
        )
        saved_files_to_cleanup.append(c_stored)

        p_orig, p_stored, p_size, p_mime = await validate_and_store_upload(
            ppt_presentation,
            allowed_exts=ALLOWED_PPT_EXTS,
            max_bytes=settings.max_ppt_bytes,
            label="PPT presentation",
        )
        saved_files_to_cleanup.append(p_stored)

        ref_code = f"AIIC-IVP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        app_row = Application(
            reference_code=ref_code,
            status="submitted",
            applicant_name=a_name,
            applicant_email=a_email,
            applicant_phone=a_phone,
            voucher_type=v_type,
            voucher_amount_inr=VOUCHER_AMOUNTS[v_type],
            incubation_center=inc_center,
            mentor_name=(mentor_name or "").strip() or None,
            project_title=p_title,
            product_name=prod_name,
            innovation_type=innov_type,
            sector=sec,
            sub_sector=sub_sec,
            problem_statement=prob_stmt,
            solution_proposed=sol_prop,
            detailed_description=det_desc,
            invention_or_upgrade=inv_upg,
            project_scope=scope,
            project_need=need,
            competitive_advantage=comp_adv,
            social_environmental_impact=soc_env,
            collaborations=collab,
            tangible_benefits=tangible,
            price_advantage=price_adv,
            team_size=parsed_team_size,
            team_diversity_description=(team_diversity_description or "").strip() or None,
            budget_rd_design=b_rd,
            budget_raw_materials=b_raw,
            budget_fabrication=b_fab,
            budget_ipr=b_ipr,
            budget_testing_certification=b_test,
            budget_feasibility_commercialisation=b_feas,
            budget_total=budget_total,
            target_completion_date=target_date,
        )
        db.add(app_row)
        db.flush()

        for member in members:
            db.add(
                TeamMember(
                    application_id=app_row.id,
                    role=member.role,
                    discipline=member.discipline,
                )
            )

        db.add(
            ApplicationFile(
                application_id=app_row.id,
                file_kind="consent_letter",
                original_filename=c_orig,
                stored_filename=c_stored,
                content_type=c_mime,
                size_bytes=c_size,
            )
        )
        db.add(
            ApplicationFile(
                application_id=app_row.id,
                file_kind="presentation",
                original_filename=p_orig,
                stored_filename=p_stored,
                content_type=p_mime,
                size_bytes=p_size,
            )
        )
        db.commit()
        db.refresh(app_row)
    except Exception:
        db.rollback()
        for fname in saved_files_to_cleanup:
            delete_stored_file(fname)
        raise

    # Run Stage 1 AI detection (and Stage 2 automatically if below threshold)
    run_stage1_ai_check(db, app_row)
    db.refresh(app_row)

    return {
        "reference_code": app_row.reference_code,
        "status": app_row.status,
        "voucher_type": app_row.voucher_type,
        "voucher_amount_inr": app_row.voucher_amount_inr,
        "budget_total": app_row.budget_total,
        "message": (
            "Application submitted successfully. Your proposal has been logged with "
            "Arifa Innovation & Incubation Council."
        ),
    }


@router.get("/api/revisions/{token}")
def get_revision_details(token: str, db: Session = Depends(get_db)):
    token_h = hash_token(token)
    rev = db.query(RevisionToken).filter(RevisionToken.token_hash == token_h).first()
    if not rev:
        raise HTTPException(status_code=404, detail="Revision link is invalid.")
    if rev.used_at is not None:
        raise HTTPException(status_code=410, detail="This revision link has already been used.")
    if _as_utc(rev.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="This revision link has expired.")

    application = rev.application
    field_values = {
        fname: getattr(application, fname, "")
        for fname in rev.requested_fields
    }
    return {
        "reference_code": application.reference_code,
        "project_title": application.project_title,
        "manager_note": rev.manager_note,
        "requested_fields": rev.requested_fields,
        "field_values": field_values,
        "ai_min_words": settings.ai_min_words,
        "expires_at": _as_utc(rev.expires_at).isoformat(),
    }


@router.post("/api/revisions/{token}")
async def submit_revision(
    token: str,
    request: Request,
    db: Session = Depends(get_db),
):
    rate_limiter.check(
        f"revision:{client_ip(request)}",
        settings.submit_rate_limit,
        settings.submit_rate_window_seconds,
    )
    token_h = hash_token(token)
    rev = db.query(RevisionToken).filter(RevisionToken.token_hash == token_h).first()
    if not rev:
        raise HTTPException(status_code=404, detail="Revision link is invalid.")
    if rev.used_at is not None:
        raise HTTPException(status_code=410, detail="This revision link has already been used.")
    if _as_utc(rev.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="This revision link has expired.")

    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object.")

    application = rev.application
    for fname in rev.requested_fields:
        new_text = (body.get(fname) or "").strip()
        wc = word_count(new_text)
        if wc < settings.ai_min_words:
            pretty = fname.replace("_", " ").title()
            raise HTTPException(
                status_code=400,
                detail=f"{pretty} must be at least {settings.ai_min_words} words (currently {wc} words).",
            )
        setattr(application, fname, new_text)

    rev.used_at = datetime.now(timezone.utc)
    application.revision_count += 1
    db.commit()
    db.refresh(application)

    # Re-run Stage 1 AI detection on the resubmitted text
    run_stage1_ai_check(db, application)
    db.refresh(application)

    return {
        "reference_code": application.reference_code,
        "status": application.status,
        "message": "Your revised sections have been submitted and re-checked.",
    }


@router.post("/api/telegram/webhook")
async def telegram_webhook(request: Request, db: Session = Depends(get_db)):
    """Optional webhook endpoint for 24/7 Telegram inline buttons on Render."""
    import hmac
    import httpx
    from app.services.notifications import handle_telegram_callback

    if not settings.telegram_webhook_secret:
        raise HTTPException(status_code=503, detail="TELEGRAM_WEBHOOK_SECRET is not configured.")
    secret_hdr = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret_hdr, settings.telegram_webhook_secret):
        raise HTTPException(status_code=403, detail="Invalid Telegram webhook secret.")

    upd = await request.json()
    cq = upd.get("callback_query")
    if not cq:
        message = upd.get("message") or {}
        chat = message.get("chat") or {}
        if settings.telegram_bot_token and chat.get("type") == "private" and str(message.get("text", "")).split(" ", 1)[0].split("@", 1)[0] == "/start":
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    await client.post(
                        f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage",
                        json={"chat_id": chat["id"], "text": f"Your Telegram chat ID is: {chat['id']}. Enter it in Render as TELEGRAM_CHAT_ID."},
                    )
            except httpx.HTTPError:
                pass
        return {"ok": True}

    msg = cq.get("message") or {}
    chat_id = str((msg.get("chat") or {}).get("id", ""))
    cb_data = cq.get("data", "")
    cb_id = cq["id"]

    result = handle_telegram_callback(db, chat_id=chat_id, callback_data=cb_data)
    if settings.telegram_bot_token:
        api_base = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
        with httpx.Client(timeout=15) as client:
            client.post(
                f"{api_base}/answerCallbackQuery",
                json={"callback_query_id": cb_id, "text": result["toast"], "show_alert": not result["ok"]},
            )
            if result.get("status_line") and msg.get("message_id"):
                edit_payload = {
                    "chat_id": chat_id,
                    "message_id": msg["message_id"],
                    "text": (msg.get("text") or "") + result["status_line"],
                }
                if result.get("clear_buttons"):
                    edit_payload["reply_markup"] = {"inline_keyboard": []}
                client.post(f"{api_base}/editMessageText", json=edit_payload)

    return {"ok": True, "result": result["toast"]}
