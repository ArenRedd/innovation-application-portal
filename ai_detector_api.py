"""Arifa Innovation & Incubation Council (AIIC) — IVP Application Backend.

Uvicorn entrypoint (keeps existing command working):
    uvicorn ai_detector_api:app --port 8000
"""
from __future__ import annotations

import logging
from threading import Thread

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.services.bootstrap import bootstrap_manager
from app.routes import manager, pages, public
from app.services.detector import detector_service
from app.services.notifications import register_telegram_webhook

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

# Initialize database tables and Stage 1 AI detector model
init_db()
bootstrap_manager()
detector_service.load_model()

app = FastAPI(title=settings.app_name, version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static assets (NOTE: applicant uploads live in settings.storage_dir, OUTSIDE static/)
if settings.static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(settings.static_dir)), name="static")

app.include_router(pages.router)
app.include_router(public.router)
app.include_router(manager.router)

@app.on_event("startup")
def startup_telegram():
    if settings.app_env == "production":
        Thread(target=register_telegram_webhook, daemon=True).start()
