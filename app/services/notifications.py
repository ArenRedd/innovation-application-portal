"""Optional testing-phase manager notification channels (Brevo email & Telegram).

Includes interactive Telegram inline buttons (Approve / Deny / Request Revision)
so the manager can test decisions directly from Telegram while the main dashboard
is not yet connected.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Application, ManagerUser
from app.services.mailer import format_ai_score_percent, smtp_sender

logger = logging.getLogger("aiic.notify")


def _clip(text: str, limit: int = 320) -> str:
    clean = " ".join((text or "").split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def build_manager_review_message(application: Application) -> tuple[str, str]:
    ai_pct = format_ai_score_percent(application.latest_ai_score)
    flag_tag = " [ADVISORY REVIEW FLAG]" if application.ai_flagged else ""
    rubric = application.rubric_results[0] if application.rubric_results else None

    if rubric and rubric.status == "completed":
        rubric_block = (
            f"Rubric Total: {rubric.total_score}/100 (Model: {rubric.model_id})\n"
            f"- Innovation: {rubric.innovation_score}/45 — {rubric.innovation_reason}\n"
            f"- Scalability: {rubric.scalability_score}/25 — {rubric.scalability_reason}\n"
            f"- Economic Impact: {rubric.economic_impact_score}/20 — {rubric.economic_impact_reason}\n"
            f"- Inclusivity & Diversity: {rubric.inclusivity_diversity_score}/10 — {rubric.inclusivity_diversity_reason}"
        )
    elif rubric and rubric.status == "failed":
        rubric_block = f"Rubric: FAILED after {rubric.attempts} attempts ({rubric.error_message})"
    else:
        rubric_block = f"Rubric: Not run yet (status: {application.status})"

    detail_url = f"{settings.app_base_url}/manager/applications/{application.id}"
    subject = f"[AIIC IVP Review] {application.project_title} ({application.reference_code})"
    body = (
        f"New IVP Application Ready for Testing Review\n"
        f"Ref: {application.reference_code} | Status: {application.status}\n"
        f"Applicant: {application.applicant_name} ({application.applicant_email})\n"
        f"Voucher: {application.voucher_type} (INR {application.voucher_amount_inr:,}) | "
        f"Budget Total: INR {application.budget_total:,}\n"
        f"Sector: {application.sector} / {application.sub_sector}\n\n"
        f"Problem: {_clip(application.problem_statement)}\n"
        f"Solution: {_clip(application.solution_proposed)}\n\n"
        f"AI Detection Score: {ai_pct}%{flag_tag}\n\n"
        f"{rubric_block}\n\n"
        f"Open protected review & Approve/Deny page:\n{detail_url}"
    )
    return subject, body


def build_telegram_reply_markup(application_id: int) -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "✅ Approve", "callback_data": f"approve:{application_id}"},
                {"text": "❌ Deny", "callback_data": f"deny:{application_id}"},
            ],
            [
                {"text": "✏️ Request Revision", "callback_data": f"revise:{application_id}"},
            ],
        ]
    }


def notify_manager_channels(
    db: Session,
    application: Application,
    *,
    email_sender: Optional[Callable[[str, str, str], None]] = None,
) -> None:
    """Best-effort manager alert over configured testing channels (never blocks submission)."""
    _ = db
    if not settings.manager_notify_email and not (settings.telegram_bot_token and settings.telegram_chat_id):
        return

    subject, body = build_manager_review_message(application)

    if settings.manager_notify_email:
        try:
            send_fn = email_sender or smtp_sender
            send_fn(settings.manager_notify_email, subject, body)
        except Exception as exc:
            logger.warning("Manager email notification failed for %s: %s", application.reference_code, exc)

    if settings.telegram_bot_token and settings.telegram_chat_id:
        try:
            url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
            payload: Dict[str, Any] = {
                "chat_id": settings.telegram_chat_id,
                "text": f"{subject}\n\n{body}"[:4000],
            }
            if application.decision is None:
                payload["reply_markup"] = build_telegram_reply_markup(application.id)
            with httpx.Client(timeout=15) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
        except Exception as exc:
            logger.warning("Telegram notification failed for %s: %s", application.reference_code, type(exc).__name__)


def _get_acting_manager(db: Session) -> ManagerUser:
    mgr = db.query(ManagerUser).filter(ManagerUser.is_active.is_(True)).order_by(ManagerUser.id.asc()).first()
    if not mgr:
        raise HTTPException(
            status_code=500,
            detail="No active manager user exists. Run scripts/create_manager.py first.",
        )
    return mgr


def handle_telegram_callback(
    db: Session,
    *,
    chat_id: str,
    callback_data: str,
) -> Dict[str, Any]:
    """Process an Approve / Deny / Request Revision button tap from Telegram."""
    from app.services.workflow import record_decision, request_revision

    if not settings.telegram_chat_id or str(chat_id) != str(settings.telegram_chat_id):
        return {"ok": False, "toast": "Unauthorized Telegram chat."}

    try:
        action, app_id_str = callback_data.split(":", 1)
        app_id = int(app_id_str)
    except ValueError:
        return {"ok": False, "toast": "Invalid button action."}

    application = db.query(Application).filter(Application.id == app_id).first()
    if not application:
        return {"ok": False, "toast": "Application not found."}

    manager = _get_acting_manager(db)

    try:
        if action == "approve":
            decision, email_log = record_decision(
                db, application, manager, "approved", note="Approved via Telegram testing bot"
            )
            return {
                "ok": True,
                "toast": f"Approved! Email status: {email_log.status}",
                "status_line": f"\n\n✅ APPROVED via Telegram (email: {email_log.status}) at {decision.decided_at.isoformat()}",
                "clear_buttons": True,
            }
        if action == "deny":
            decision, email_log = record_decision(
                db, application, manager, "denied", note="Denied via Telegram testing bot"
            )
            return {
                "ok": True,
                "toast": f"Denied. Email status: {email_log.status}",
                "status_line": f"\n\n❌ DENIED via Telegram (email: {email_log.status}) at {decision.decided_at.isoformat()}",
                "clear_buttons": True,
            }
        if action == "revise":
            rev, _url, email_log = request_revision(
                db, application, manager, manager_note="Revision requested via Telegram testing bot"
            )
            return {
                "ok": True,
                "toast": f"Revision link sent (email: {email_log.status})",
                "status_line": f"\n\n✏️ REVISION REQUESTED (expires {rev.expires_at.isoformat()}, email: {email_log.status})",
                "clear_buttons": False,
            }
        return {"ok": False, "toast": f"Unknown action: {action}"}
    except HTTPException as exc:
        return {"ok": False, "toast": str(exc.detail)}

def register_telegram_webhook() -> None:
    """Register the webhook on every service start; no polling process needed."""
    if not (settings.telegram_bot_token and settings.telegram_webhook_secret):
        return
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{settings.telegram_bot_token}/setWebhook",
            json={"url": f"{settings.app_base_url}/api/telegram/webhook",
                  "secret_token": settings.telegram_webhook_secret,
                  "allowed_updates": ["message", "callback_query"]},
            timeout=15,
        )
        response.raise_for_status()
        if not response.json().get("ok"):
            raise RuntimeError("Registration rejected")
        logger.info("Telegram webhook registered")
    except Exception as exc:
        logger.warning("Telegram webhook registration failed: %s", type(exc).__name__)
