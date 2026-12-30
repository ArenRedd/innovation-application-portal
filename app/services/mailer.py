"""Stage 3: SMTP email delivery with exact AIIC templates and attempt logging."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Callable, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Application, EmailLog

logger = logging.getLogger("aiic.mailer")

INCUBATION_ADDRESS = "Arifa Knowledge, Esanur, Keelaiyur, Tamil Nadu 611103"


def format_ai_score_percent(score_ratio: Optional[float]) -> str:
    if score_ratio is None:
        return "N/A"
    return f"{round(score_ratio * 100, 1):.1f}"


def build_approval_email(application: Application) -> Tuple[str, str]:
    """Exact Approval template: NO rubric score, NO 'shortlisted' or 'selected'."""
    ai_score_pct = format_ai_score_percent(application.latest_ai_score)
    subject = "Your IVP application: next step"
    body = (
        f"Dear {application.applicant_name},\n\n"
        f'Your application "{application.project_title}" has been approved by the incubation manager.\n'
        f"AI detection score: {ai_score_pct}%\n\n"
        f"Please prepare a pitch and present it in person at the incubation center: "
        f"{INCUBATION_ADDRESS}. We will then take you through the next steps of the IVP procedure.\n\n"
        "Arifa Innovation & Incubation Council"
    )
    return subject, body


def build_denial_email(application: Application) -> Tuple[str, str]:
    """Exact Denial template."""
    subject = "Your IVP application"
    body = (
        f"Dear {application.applicant_name},\n\n"
        f'Thank you for applying with "{application.project_title}". '
        "We are sorry to tell you that your application has not been approved.\n\n"
        "Arifa Innovation & Incubation Council"
    )
    return subject, body


def build_revision_request_email(
    application: Application,
    revision_url: str,
    expires_hours: int,
    manager_note: Optional[str] = None,
) -> Tuple[str, str]:
    ai_score_pct = format_ai_score_percent(application.latest_ai_score)
    subject = "Action required: revise your IVP application"
    note_block = f"\nManager note:\n{manager_note.strip()}\n" if manager_note and manager_note.strip() else ""
    body = (
        f"Dear {application.applicant_name},\n\n"
        f'During review of your IVP application "{application.project_title}", the incubation manager '
        f"requested a revision of the checked narrative sections (AI detection score: {ai_score_pct}%).\n"
        f"{note_block}\n"
        f"Please submit your revised text using this secure link (valid for {expires_hours} hours):\n"
        f"{revision_url}\n\n"
        "Once submitted, your updated text will be checked again.\n\n"
        "Arifa Innovation & Incubation Council"
    )
    return subject, body


def _default_smtp_send(recipient: str, subject: str, body: str) -> None:
    if not settings.smtp_host:
        raise RuntimeError("SMTP_HOST is not configured in environment.")

    msg = EmailMessage()
    msg["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
        if settings.smtp_use_tls:
            server.starttls()
        if settings.smtp_username and settings.smtp_password:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(msg)


smtp_sender: Callable[[str, str, str], None] = _default_smtp_send


def send_and_log_email(
    db: Session,
    application: Application,
    *,
    email_type: str,
    subject: str,
    body: str,
    sender: Optional[Callable[[str, str, str], None]] = None,
) -> EmailLog:
    send_fn = sender or smtp_sender
    prior_attempts = (
        db.query(EmailLog)
        .filter(
            EmailLog.application_id == application.id,
            EmailLog.email_type == email_type,
        )
        .count()
    )
    attempt_number = prior_attempts + 1

    try:
        send_fn(application.applicant_email, subject, body)
        status = "sent"
        error_message = None
    except Exception as exc:
        logger.warning(
            "Email delivery failed (app=%s type=%s attempt=%d): %s",
            application.reference_code,
            email_type,
            attempt_number,
            exc,
        )
        status = "failed"
        error_message = str(exc)

    log = EmailLog(
        application_id=application.id,
        email_type=email_type,
        recipient_email=application.applicant_email,
        subject=subject,
        body=body,
        status=status,
        error_message=error_message,
        attempt_number=attempt_number,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log
