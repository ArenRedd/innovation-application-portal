"""Pydantic validation schemas for the AIIC IVP application portal."""
from __future__ import annotations

import re
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

VOUCHER_AMOUNTS: Dict[str, int] = {
    "A": 300_000,
    "B": 700_000,
}

RUBRIC_LIMITS: Dict[str, int] = {
    "innovation": 45,
    "scalability": 25,
    "economic_impact": 20,
    "inclusivity_diversity": 10,
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def word_count(text: str) -> int:
    stripped = (text or "").strip()
    return len(stripped.split()) if stripped else 0


class TeamMemberInput(BaseModel):
    role: str = Field(min_length=1, max_length=200)
    discipline: str = Field(min_length=1, max_length=200)

    @field_validator("role", "discipline")
    @classmethod
    def strip_required(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s


class RubricCriterion(BaseModel):
    score: int
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("score", mode="before")
    @classmethod
    def require_strict_int(cls, v):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("Score must be an integer.")
        return v

    @field_validator("reason")
    @classmethod
    def strip_and_limit_sentences(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Reason cannot be empty.")
        return s


class RubricPayload(BaseModel):
    innovation: RubricCriterion
    scalability: RubricCriterion
    economic_impact: RubricCriterion
    inclusivity_diversity: RubricCriterion

    @field_validator("innovation")
    @classmethod
    def check_innovation(cls, v: RubricCriterion) -> RubricCriterion:
        if not (0 <= v.score <= RUBRIC_LIMITS["innovation"]):
            raise ValueError(f"innovation score must be between 0 and {RUBRIC_LIMITS['innovation']}")
        return v

    @field_validator("scalability")
    @classmethod
    def check_scalability(cls, v: RubricCriterion) -> RubricCriterion:
        if not (0 <= v.score <= RUBRIC_LIMITS["scalability"]):
            raise ValueError(f"scalability score must be between 0 and {RUBRIC_LIMITS['scalability']}")
        return v

    @field_validator("economic_impact")
    @classmethod
    def check_economic_impact(cls, v: RubricCriterion) -> RubricCriterion:
        if not (0 <= v.score <= RUBRIC_LIMITS["economic_impact"]):
            raise ValueError(
                f"economic_impact score must be between 0 and {RUBRIC_LIMITS['economic_impact']}"
            )
        return v

    @field_validator("inclusivity_diversity")
    @classmethod
    def check_inclusivity_diversity(cls, v: RubricCriterion) -> RubricCriterion:
        if not (0 <= v.score <= RUBRIC_LIMITS["inclusivity_diversity"]):
            raise ValueError(
                "inclusivity_diversity score must be between 0 and "
                f"{RUBRIC_LIMITS['inclusivity_diversity']}"
            )
        return v


class ManagerLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=255)


class DecisionRequest(BaseModel):
    outcome: Literal["approved", "denied"]
    note: Optional[str] = Field(default=None, max_length=2000)


class RevisionRequestPayload(BaseModel):
    manager_note: Optional[str] = Field(default=None, max_length=2000)


class DetectSubmission(BaseModel):
    text: str = Field(max_length=20000)


class DetectBatchSubmission(BaseModel):
    fields: Dict[str, str]
