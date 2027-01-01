# Innovation Application Portal — System Architecture

> Companion document to the interactive explorer in [`static/architecture.html`](static/architecture.html) (live at [arenredd.github.io/innovation-application-portal/architecture.html](https://arenredd.github.io/innovation-application-portal/architecture.html)).

## 1. Component Map (9 Components)

| Component | Module / Path | Role |
| --- | --- | --- |
| **Applicant Browser** | Public user agent | Submits proposals (`/` -> `/apply`), uploads decks/consent PDFs, completes `/revision/{token}` updates |
| **Editorial Web UI** | `static/*.html`, `app.js`, `styles.css` | Zero-build Editorial Paper & Vermilion multi-page UI (served via GitHub Pages or FastAPI `/static`) |
| **FastAPI Core API** | `ai_detector_api.py`, `app/routes/*` | CORS, CSRF cookies, bcrypt sessions, IP rate limits, server-side budget math, health & `/detect` routes |
| **DB & Private Disk** | `app/database.py`, `app/storage.py` | SQLite/PostgreSQL metadata plus isolated `STORAGE_DIR` uploads kept strictly outside `/static` |
| **Stage 1: AI Detector** | `app/services/detector.py` | Dual backend (`desklib/ai-text-detector-v1.01` PyTorch or compact ONNX DistilBERT INT8), chunked word-weighted scoring |
| **Stage 2: Rubric Engine** | `app/services/rubric.py` | Strips all applicant PII, fences prose in `<APPLICANT_DATA>`, validates strict `45/25/20/10` JSON with 2 retries |
| **LLM Evaluator API** | `LLM_BASE_URL` (OpenAI-compatible) | Calls NVIDIA NIM, Groq, OpenAI, or Ollama at `temperature=0` |
| **Stage 3: Workflow Lock** | `app/services/workflow.py` | Manages `ai_review` pauses, SHA-256 expiring revision tokens, and atomic single-decision SQL locks |
| **SMTP & Telegram Bot** | `app/services/mailer.py`, `notifications.py` | Sends exact Approval/Denial/Revision templates with retry logs and optional Telegram inline action buttons |

## 2. Core Pipeline Guarantees

1. **Advisory AI Screening (`<15%` pass / `>=15%` pause):** Never auto-rejects; flags pause for human review (`Request Revision` or `Continue to Rubric`).
2. **Bias-Reduced Rubric (`45/25/20/10`):** Zero applicant PII sent to LLM; totals always summed server-side.
3. **Race-Safe Decisions & Clean Emails:** Atomic SQL lock guarantees at most one final decision and email thread per applicant.
