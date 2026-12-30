# Arifa Innovation & Incubation Council (AIIC) — IVP Application Portal

Backend and editorial web portal for the **Innovation Voucher Program (IVP)** of **Arifa Innovation & Incubation Council (AIIC)**, built with FastAPI, SQLAlchemy (SQLite by default, PostgreSQL-ready), `desklib/ai-text-detector-v1.01`, an OpenAI-compatible rubric evaluator, and SMTP notifications.

Styled with the **Editorial Paper & Vermilion** design system documented in `DESIGN.md`.

## Pages & Routes

| Path | Purpose |
| :--- | :--- |
| `/` | IVP overview page (benefits, Voucher A/B, who AIIC is, why AIIC offers IVP) |
| `/apply` | IVP application form (Applicant, Voucher A/B, Project, Idea, Team, Budget, Target Date, Consent Letter, PPT/PPTX/PDF up to 15 MB) |
| `/revision/{token}` | Secure, expiring link for applicants to revise flagged narrative sections |
| `/manager/login` | Login-protected incubation manager sign-in |
| `/manager` | Manager dashboard with status filters & application queue |
| `/manager/applications/{id}` | Full detail view, protected file downloads, AI screening actions, rubric breakdown, Approve/Deny confirmation, email retry log |
| `/health` | Service & AI detector status |
| `/detect` | Direct AI-text detector endpoint (preserved) |

## Setup

1. **Create a virtual environment and install dependencies:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Set `SECRET_KEY`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (default example: `nvidia/nemotron-3.5-super-vl-120b-a12b`), and `SMTP_*` values.

   > For PostgreSQL in production, change `DATABASE_URL` in `.env` to `postgresql+psycopg://user:password@host/dbname`.

3. **Create an incubation manager account (bcrypt-hashed password):**
   ```bash
   python scripts/create_manager.py
   ```

4. **Run the server:**
   ```bash
   uvicorn ai_detector_api:app --port 8000
   ```
   To run without downloading/loading the PyTorch AI detector model (applications are safely queued as `pending_ai_check`):
   ```bash
   AI_DETECTOR_SKIP_LOAD=1 uvicorn ai_detector_api:app --port 8000
   ```

## Workflow Stages

- **Stage 1 (AI Detection):** Checks `AI_CHECKED_FIELDS` (`problem_statement,solution_proposed` by default) separately using `desklib/ai-text-detector-v1.01` with the `torch.jit.script` compatibility shim. Requires at least `80` words per field, chunks long text with word-weighted averaging, and sets the overall score to the higher section score.
  - `< 15%` → Stage 2 rubric evaluation
  - `≥ 15%` → `ai_review` (manager chooses **Request revision** or **Continue to rubric**)
  - Detector unavailable → `pending_ai_check` (never invents a score)
- **Stage 2 (Rubric Evaluation):** Calls the OpenAI-compatible API (`temperature=0`), strips all applicant PII, validates strict JSON keys and integer ranges (`45/25/20/10`), calculates the total out of 100 in code, and retries twice on invalid output before marking `rubric_failed`.
- **Stage 3 (Manager Decision & Email):** Atomic single-decision lock prevents double clicks. Sends exact Approval (no rubric score, no "shortlisted"/"selected") or Denial email and logs every attempt with retry support.

## Running Tests

Tests isolate the database and upload directory and mock the LLM & SMTP:
```bash
pytest -v
```
