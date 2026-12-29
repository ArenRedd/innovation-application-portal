"""AI-text detection service + Innovation Project Application Portal.

Built on desklib/ai-text-detector-v1.01 (MIT) and styled with DESIGN.md.

Setup:
    pip install -r requirements.txt
    uvicorn ai_detector_api:app --port 8000

Then open:
    http://127.0.0.1:8000/
"""
from __future__ import annotations

import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

logger = logging.getLogger("ai_detector_api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

MODEL = "desklib/ai-text-detector-v1.01"
MIN_WORDS = 100      # short answers are unreliable
FLAG_AT = 0.94       # strict on purpose; re-tune on your own human-written samples

MAX_PPT_BYTES = 15 * 1024 * 1024      # 15 MB
MAX_CONSENT_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_PPT_EXTS = {".ppt", ".pptx", ".pdf"}
ALLOWED_CONSENT_EXTS = {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"}

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SUBMISSIONS_DIR = BASE_DIR / "submissions"
SUBMISSIONS_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Model setup (faithful to the original Desklib snippet)
# ---------------------------------------------------------------------------
tokenizer = None
model = None
model_error: Optional[str] = None
torch_module = None


def load_detector_model() -> None:
    """Load desklib/ai-text-detector-v1.01 unless explicitly skipped."""
    global tokenizer, model, model_error, torch_module

    if os.getenv("AI_DETECTOR_SKIP_LOAD") == "1":
        model_error = "Model loading skipped via AI_DETECTOR_SKIP_LOAD=1"
        logger.warning(model_error)
        return

    try:
        import torch
        from torch import nn

        # Compatibility shim for PyTorch builds where torch.jit.script was removed
        # while transformers' DeBERTa-v2 modeling file still decorates helpers with it.
        if not hasattr(torch.jit, "script"):
            torch.jit.script = lambda fn=None, *a, **kw: fn if fn is not None else (lambda f: f)

        from transformers import AutoConfig, AutoModel, AutoTokenizer, PreTrainedModel

        class DesklibAIDetectionModel(PreTrainedModel):
            config_class = AutoConfig

            def __init__(self, config):
                super().__init__(config)
                self.model = AutoModel.from_config(config)
                self.classifier = nn.Linear(config.hidden_size, 1)
                self.post_init()

            def forward(self, input_ids, attention_mask=None):
                hidden = self.model(input_ids, attention_mask=attention_mask)[0]
                mask = attention_mask.unsqueeze(-1).float()
                pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
                return self.classifier(pooled)

        logger.info("Loading AI detector model: %s", MODEL)
        tokenizer = AutoTokenizer.from_pretrained(MODEL)
        model = DesklibAIDetectionModel.from_pretrained(MODEL).eval()
        torch_module = torch
        model_error = None
        logger.info("AI detector model loaded successfully.")
    except Exception as exc:  # pragma: no cover - depends on local ML env
        tokenizer = None
        model = None
        torch_module = None
        model_error = str(exc)
        logger.warning(
            "AI detector model could not be loaded (%s). "
            "The application form UI will still run, and /detect will return 503.",
            model_error,
        )


load_detector_model()


def score_text(text: str) -> dict:
    """Score text using overlapping 768-token windows."""
    words = len(text.split())
    if words < MIN_WORDS:
        return {"verdict": "too_short", "words": words, "score": None}

    if model is None or tokenizer is None or torch_module is None:
        raise HTTPException(
            status_code=503,
            detail=f"AI detector model is not loaded: {model_error or 'unknown error'}",
        )

    # Long text is split into overlapping windows so nothing is cut off
    enc = tokenizer(
        text,
        truncation=True,
        max_length=768,
        stride=64,
        return_overflowing_tokens=True,
        padding=True,
        return_tensors="pt",
    )
    with torch_module.no_grad():
        logits = model(enc["input_ids"], enc["attention_mask"])
    probs = torch_module.sigmoid(logits).squeeze(-1)
    weights = enc["attention_mask"].sum(1).float()
    score = float((probs * weights).sum() / weights.sum())

    verdict = "review" if score >= FLAG_AT else "not_flagged"
    return {"verdict": verdict, "words": words, "score": round(score, 4)}


def sanitize_filename(name: str) -> str:
    base = Path(name or "file").name
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return safe or "upload"


async def save_upload(
    upload: UploadFile,
    target_dir: Path,
    allowed_exts: set[str],
    max_bytes: int,
    label: str,
) -> dict:
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in allowed_exts:
        allowed_list = ", ".join(sorted(allowed_exts))
        raise HTTPException(
            status_code=400,
            detail=f"{label}: unsupported file type '{ext or 'none'}'. Allowed: {allowed_list}",
        )

    content = await upload.read()
    size = len(content)
    if size == 0:
        raise HTTPException(status_code=400, detail=f"{label}: uploaded file is empty.")
    if size > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024))
        raise HTTPException(
            status_code=413,
            detail=f"{label}: file size exceeds {max_mb} MB limit.",
        )

    safe_name = sanitize_filename(upload.filename or f"{label}{ext}")
    out_path = target_dir / safe_name
    out_path.write_bytes(content)
    return {
        "original_filename": upload.filename,
        "saved_filename": safe_name,
        "size_bytes": size,
    }


# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------
app = FastAPI(title="Innovation Application Portal + AI Text Detector", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class Submission(BaseModel):
    text: str = Field(max_length=20000)


class BatchSubmission(BaseModel):
    fields: Dict[str, str]


@app.get("/")
def serve_home():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(index_path))


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": MODEL,
        "model_loaded": model is not None,
        "min_words": MIN_WORDS,
        "flag_at": FLAG_AT,
        "error": model_error,
    }


@app.post("/detect")
def detect(sub: Submission):
    return score_text(sub.text)


@app.post("/detect/batch")
def detect_batch(batch: BatchSubmission):
    field_results: Dict[str, dict] = {}
    combined_parts = []
    for key, value in batch.fields.items():
        clean = (value or "").strip()
        if not clean:
            continue
        field_results[key] = score_text(clean)
        combined_parts.append(clean)

    combined_text = "\n\n".join(combined_parts)
    combined_result = score_text(combined_text) if combined_text else {
        "verdict": "too_short",
        "words": 0,
        "score": None,
    }
    return {"fields": field_results, "combined": combined_result}


@app.post("/submit")
async def submit_application(
    # Details of the Project
    incubation_center: str = Form(...),
    mentor_name: str = Form(""),
    project_title: str = Form(...),
    product_name: str = Form(...),
    innovation_type: str = Form(...),
    sector: str = Form(...),
    sub_sector: str = Form(...),
    invention_or_upgrade: str = Form(...),
    problem_statement: str = Form(...),
    solution_proposed: str = Form(...),
    detailed_description: str = Form(...),
    project_scope: str = Form(...),
    project_need: str = Form(...),
    competitive_advantage: str = Form(...),
    social_environmental_impact: str = Form(...),
    collaboration: str = Form(...),
    tangible_benefits: str = Form(...),
    price_advantage: str = Form(...),
    total_project_cost: float = Form(...),
    target_dates: str = Form(...),
    # Project Milestone / Activity
    cost_rd_design: float = Form(...),
    cost_raw_materials: float = Form(...),
    cost_fabrication: float = Form(...),
    cost_ipr: float = Form(...),
    cost_testing: float = Form(...),
    cost_feasibility: float = Form(...),
    # Required files
    consent_letter: UploadFile = File(...),
    ppt_presentation: UploadFile = File(...),
):
    submission_id = f"APP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    submission_dir = SUBMISSIONS_DIR / submission_id
    submission_dir.mkdir(parents=True, exist_ok=True)

    consent_meta = await save_upload(
        consent_letter, submission_dir, ALLOWED_CONSENT_EXTS, MAX_CONSENT_BYTES, "Consent letter"
    )
    ppt_meta = await save_upload(
        ppt_presentation, submission_dir, ALLOWED_PPT_EXTS, MAX_PPT_BYTES, "PPT Presentation"
    )

    narratives = {
        "problem_statement": problem_statement.strip(),
        "solution_proposed": solution_proposed.strip(),
        "detailed_description": detailed_description.strip(),
        "project_scope": project_scope.strip(),
        "project_need": project_need.strip(),
        "competitive_advantage": competitive_advantage.strip(),
        "social_environmental_impact": social_environmental_impact.strip(),
        "collaboration": collaboration.strip(),
        "tangible_benefits": tangible_benefits.strip(),
        "price_advantage": price_advantage.strip(),
    }

    milestones = {
        "rd_design_consultancy": cost_rd_design,
        "raw_materials_consumables_spares": cost_raw_materials,
        "fabrication_poc_prototype": cost_fabrication,
        "ipr_patent_filing": cost_ipr,
        "market_research_testing_certification": cost_testing,
        "feasibility_commercialisation_consulting": cost_feasibility,
    }
    milestones_total = sum(milestones.values())

    # Run AI-text screening safely (if model is unavailable, record status without losing submission)
    ai_report: dict = {"model_loaded": model is not None, "fields": {}, "combined": None}
    combined_text = "\n\n".join(v for v in narratives.values() if v)
    if model is not None:
        for field_name, text in narratives.items():
            ai_report["fields"][field_name] = score_text(text)
        ai_report["combined"] = score_text(combined_text)
    else:
        ai_report["combined"] = {
            "verdict": "model_unavailable",
            "words": len(combined_text.split()),
            "score": None,
            "note": model_error,
        }

    record = {
        "submission_id": submission_id,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "details": {
            "incubation_center": incubation_center.strip(),
            "mentor_name": mentor_name.strip(),
            "project_title": project_title.strip(),
            "product_name": product_name.strip(),
            "innovation_type": innovation_type.strip(),
            "sector": sector.strip(),
            "sub_sector": sub_sector.strip(),
            "invention_or_upgrade": invention_or_upgrade.strip(),
            "target_dates": target_dates.strip(),
        },
        "narratives": narratives,
        "budget": {
            "declared_total": total_project_cost,
            "milestones_total": milestones_total,
            "difference": total_project_cost - milestones_total,
            "milestones": milestones,
        },
        "files": {
            "consent_letter": consent_meta,
            "ppt_presentation": ppt_meta,
        },
        "ai_detection": ai_report,
    }

    (submission_dir / "application.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return {
        "submission_id": submission_id,
        "saved_path": str(submission_dir.relative_to(BASE_DIR)),
        "budget_summary": {
            "declared_total": total_project_cost,
            "milestones_total": milestones_total,
            "difference": total_project_cost - milestones_total,
        },
        "files": record["files"],
        "ai_detection": ai_report,
    }
