"""Optional testing-phase manager notification channels (Brevo email & Telegram).

Because the production manager dashboard may not yet be accessible during testing,
this module sends a compact review card containing:
- Applied idea summary (project title, voucher, budget, problem & solution excerpt)
- Stage 1 AI detection score (flagged if >= threshold)
- Stage 2 AI-evaluated rubric breakdown and total
- Direct link to the built-in login-protected manager detail page
"""
from __future__ import annotations

import logging
from typing import Callable, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Application
from app.services.mailer import format_ai_score_percent, smtp_sender

logger = logging.getLogger("aiic.notify")


def _clip(text: str, limit: int = 320) -> str:
    clean = " ".join((text or "").split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def build_manager_review_message(application: Application) -> tuple[str, str]:
    ai_pct = format_ai_score_percent(application.latest_ai_score)
    flag_tag = " [FLAGGED >= 15%]" if application.ai_flagged else ""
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
            with httpx.Client(timeout=15) as client:
                resp = client.post(
                    url,
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "text": f"{subject}\n\n{body}"[:4000],
                    },
                )
                resp.raise_for_status()
        except Exception as exc:
            logger.warning("Telegram notification failed for %s: %s", application.reference_code, exc)
