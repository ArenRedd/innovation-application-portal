"""Environment-driven configuration for the AIIC IVP application portal."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw.strip())


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return float(raw.strip())


def _get_list(name: str, default: str) -> List[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class Settings:
    app_name: str = field(
        default_factory=lambda: os.getenv(
            "APP_NAME", "Arifa Innovation & Incubation Council — IVP Portal"
        )
    )
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    app_base_url: str = field(
        default_factory=lambda: os.getenv("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    )
    cors_origins: List[str] = field(
        default_factory=lambda: _get_list(
            "CORS_ORIGINS", "https://arenredd.github.io,http://127.0.0.1:8000,http://localhost:8000"
        )
    )
    secret_key: str = field(
        default_factory=lambda: os.getenv("SECRET_KEY", "dev-only-change-secret-key-in-env")
    )

    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'aiic_ivp.db'}")
    )
    static_dir: Path = field(default_factory=lambda: BASE_DIR / "static")
    storage_dir: Path = field(
        default_factory=lambda: Path(os.getenv("STORAGE_DIR", str(BASE_DIR / "storage"))).resolve()
    )

    max_ppt_mb: int = field(default_factory=lambda: _get_int("MAX_PPT_MB", 15))
    max_consent_mb: int = field(default_factory=lambda: _get_int("MAX_CONSENT_MB", 10))

    session_cookie_name: str = field(
        default_factory=lambda: os.getenv("SESSION_COOKIE_NAME", "aiic_session")
    )
    csrf_cookie_name: str = field(
        default_factory=lambda: os.getenv("CSRF_COOKIE_NAME", "aiic_csrf")
    )
    session_max_age_seconds: int = field(
        default_factory=lambda: _get_int("SESSION_MAX_AGE_SECONDS", 43200)
    )
    cookie_secure: bool = field(default_factory=lambda: _get_bool("COOKIE_SECURE", False))

    submit_rate_limit: int = field(default_factory=lambda: _get_int("SUBMIT_RATE_LIMIT", 10))
    submit_rate_window_seconds: int = field(
        default_factory=lambda: _get_int("SUBMIT_RATE_WINDOW_SECONDS", 3600)
    )
    login_rate_limit: int = field(default_factory=lambda: _get_int("LOGIN_RATE_LIMIT", 10))
    login_rate_window_seconds: int = field(
        default_factory=lambda: _get_int("LOGIN_RATE_WINDOW_SECONDS", 900)
    )

    # Stage 1: AI detector
    ai_detector_backend: str = field(default_factory=lambda: os.getenv("AI_DETECTOR_BACKEND", "torch"))
    ai_detector_model: str = field(
        default_factory=lambda: os.getenv("AI_DETECTOR_MODEL", "desklib/ai-text-detector-v1.01")
    )
    ai_detector_skip_load: bool = field(
        default_factory=lambda: _get_bool("AI_DETECTOR_SKIP_LOAD", False)
    )
    ai_checked_fields: List[str] = field(
        default_factory=lambda: _get_list("AI_CHECKED_FIELDS", "problem_statement,solution_proposed")
    )
    ai_min_words: int = field(default_factory=lambda: _get_int("AI_MIN_WORDS", 80))
    ai_flag_threshold: float = field(default_factory=lambda: _get_float("AI_FLAG_THRESHOLD", 0.15))
    ai_max_tokens: int = field(default_factory=lambda: _get_int("AI_MAX_TOKENS", 768))
    ai_token_stride: int = field(default_factory=lambda: _get_int("AI_TOKEN_STRIDE", 64))
    revision_token_ttl_hours: int = field(
        default_factory=lambda: _get_int("REVISION_TOKEN_TTL_HOURS", 72)
    )

    # Stage 2: Rubric LLM (OpenAI-compatible)
    llm_base_url: str = field(
        default_factory=lambda: os.getenv("LLM_BASE_URL", "https://integrate.api.nvidia.com/v1").rstrip("/")
    )
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
    )
    llm_timeout_seconds: int = field(default_factory=lambda: _get_int("LLM_TIMEOUT_SECONDS", 60))
    llm_prompt_version: str = field(default_factory=lambda: os.getenv("LLM_PROMPT_VERSION", "v1.0"))

    # Stage 3: SMTP Email
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: _get_int("SMTP_PORT", 587))
    smtp_username: str = field(default_factory=lambda: os.getenv("SMTP_USERNAME", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    smtp_from_email: str = field(
        default_factory=lambda: os.getenv("SMTP_FROM_EMAIL", "noreply@aiic.example.com")
    )
    smtp_from_name: str = field(
        default_factory=lambda: os.getenv("SMTP_FROM_NAME", "Arifa Innovation & Incubation Council")
    )
    smtp_use_tls: bool = field(default_factory=lambda: _get_bool("SMTP_USE_TLS", True))

    # Optional testing-phase manager notification channels
    manager_notify_email: str = field(default_factory=lambda: os.getenv("MANAGER_NOTIFY_EMAIL", "").strip())
    telegram_bot_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", "").strip())
    telegram_chat_id: str = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", "").strip())
    telegram_webhook_secret: str = field(
        default_factory=lambda: os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()
    )

    @property
    def max_ppt_bytes(self) -> int:
        return self.max_ppt_mb * 1024 * 1024

    @property
    def max_consent_bytes(self) -> int:
        return self.max_consent_mb * 1024 * 1024


settings = Settings()
