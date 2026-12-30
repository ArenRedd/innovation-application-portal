"""SQLAlchemy ORM models for the AIIC IVP application portal."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


VALID_STATUSES = (
    "submitted",
    "pending_ai_check",
    "ai_review",
    "revision_requested",
    "rubric_pending",
    "rubric_failed",
    "awaiting_decision",
    "approved",
    "denied",
)


class ManagerUser(Base):
    __tablename__ = "manager_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    sessions: Mapped[List["ManagerSession"]] = relationship(
        back_populates="manager", cascade="all, delete-orphan"
    )
    decisions: Mapped[List["Decision"]] = relationship(back_populates="manager")


class ManagerSession(Base):
    __tablename__ = "manager_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(128), nullable=False)
    manager_id: Mapped[int] = mapped_column(ForeignKey("manager_users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    manager: Mapped[ManagerUser] = relationship(back_populates="sessions")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="submitted", index=True, nullable=False)

    # Applicant details
    applicant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    applicant_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    applicant_phone: Mapped[str] = mapped_column(String(40), nullable=False)

    # Voucher
    voucher_type: Mapped[str] = mapped_column(String(1), nullable=False)  # "A" or "B"
    voucher_amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)  # 300000 or 700000

    # Project details
    incubation_center: Mapped[str] = mapped_column(String(255), nullable=False)
    mentor_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    project_title: Mapped[str] = mapped_column(String(300), nullable=False)
    product_name: Mapped[str] = mapped_column(String(300), nullable=False)
    innovation_type: Mapped[str] = mapped_column(String(120), nullable=False)
    sector: Mapped[str] = mapped_column(String(120), nullable=False)
    sub_sector: Mapped[str] = mapped_column(String(150), nullable=False)

    # Idea fields (no summary field)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    solution_proposed: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_description: Mapped[str] = mapped_column(Text, nullable=False)
    invention_or_upgrade: Mapped[str] = mapped_column(String(120), nullable=False)
    project_scope: Mapped[str] = mapped_column(Text, nullable=False)
    project_need: Mapped[str] = mapped_column(Text, nullable=False)
    competitive_advantage: Mapped[str] = mapped_column(Text, nullable=False)
    social_environmental_impact: Mapped[str] = mapped_column(Text, nullable=False)
    collaborations: Mapped[str] = mapped_column(Text, nullable=False)
    tangible_benefits: Mapped[str] = mapped_column(Text, nullable=False)
    price_advantage: Mapped[str] = mapped_column(Text, nullable=False)

    # Team (no caste or religion fields)
    team_size: Mapped[int] = mapped_column(Integer, nullable=False)
    team_diversity_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Budget in INR (total calculated server-side)
    budget_rd_design: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    budget_raw_materials: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    budget_fabrication: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    budget_ipr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    budget_testing_certification: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    budget_feasibility_commercialisation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    budget_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Timeline
    target_completion_date: Mapped[str] = mapped_column(String(120), nullable=False)

    # Cached latest AI score (ratio 0..1; None if unavailable)
    latest_ai_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    revision_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    team_members: Mapped[List["TeamMember"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="TeamMember.id"
    )
    files: Mapped[List["ApplicationFile"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="ApplicationFile.id"
    )
    ai_checks: Mapped[List["AICheckResult"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="AICheckResult.id.desc()"
    )
    rubric_results: Mapped[List["RubricResult"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="RubricResult.id.desc()"
    )
    revision_tokens: Mapped[List["RevisionToken"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="RevisionToken.id.desc()"
    )
    decision: Mapped[Optional["Decision"]] = relationship(
        back_populates="application", uselist=False, cascade="all, delete-orphan"
    )
    email_logs: Mapped[List["EmailLog"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="EmailLog.id.desc()"
    )


class TeamMember(Base):
    __tablename__ = "team_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(200), nullable=False)
    discipline: Mapped[str] = mapped_column(String(200), nullable=False)

    application: Mapped[Application] = relationship(back_populates="team_members")


class ApplicationFile(Base):
    __tablename__ = "application_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    file_kind: Mapped[str] = mapped_column(String(50), nullable=False)  # consent_letter | presentation
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    content_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="files")


class AICheckResult(Base):
    __tablename__ = "ai_check_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # completed | unavailable
    section_scores: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # max ratio 0..1
    flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="ai_checks")


class RubricResult(Base):
    __tablename__ = "rubric_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # completed | failed
    model_id: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innovation_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    innovation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scalability_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    scalability_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    economic_impact_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    economic_impact_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inclusivity_diversity_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    inclusivity_diversity_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    raw_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="rubric_results")


class RevisionToken(Base):
    __tablename__ = "revision_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    requested_fields: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    manager_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requested_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("manager_users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="revision_tokens")


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (UniqueConstraint("application_id", name="uq_decisions_application_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False
    )
    manager_id: Mapped[int] = mapped_column(
        ForeignKey("manager_users.id", ondelete="RESTRICT"), nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)  # approved | denied
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="decision")
    manager: Mapped[ManagerUser] = relationship(back_populates="decisions")


class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    email_type: Mapped[str] = mapped_column(String(40), nullable=False)  # approval | denial | revision_request
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # sent | failed
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="email_logs")
