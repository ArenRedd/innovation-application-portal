# Customization & Self-Hosting Guide

Adapt this portal for **any** university incubator, startup competition, grant program, fellowship, or hackathon in under 30 minutes.

---

## 1. Change Your Program Branding & Tracks

- **Public pages:** Edit copy, dates, benefits, and logo wordmark inside `static/ivp.html` and `static/index.html` (zero build step — refresh your browser to see changes immediately).
- **App name & emails:** Update `APP_NAME`, `SMTP_FROM_NAME`, and `SMTP_FROM_EMAIL` in `.env`, and update `INCUBATION_ADDRESS` plus wording in `app/services/mailer.py`.
- **Grant / Voucher tracks:** Edit `VOUCHER_AMOUNTS` in `app/schemas.py` and keep `config/program.example.json` in sync as your team's reference sheet.

---

## 2. Tune AI Detection Rules

All screening rules live in `.env` — no Python edits required:

| Variable | Default | What it controls |
| :--- | :--- | :--- |
| `AI_CHECKED_FIELDS` | `problem_statement,solution_proposed` | Comma-separated form fields screened by Stage 1 |
| `AI_MIN_WORDS` | `80` | Minimum words required per field before scoring |
| `AI_FLAG_THRESHOLD` | `0.15` | Score (`0.0–1.0`) above which a submission pauses for `ai_review` |
| `AI_DETECTOR_BACKEND` | `torch` | Use `onnx` for lean CPU hosting (no PyTorch) or `torch` for `desklib/ai-text-detector-v1.01` |
| `AI_DETECTOR_SKIP_LOAD` | `0` | Set to `1` to run locally without downloading any ML weights |
| `REVISION_TOKEN_TTL_HOURS` | `72` | How long applicant revision links remain valid |

---

## 3. Adjust Rubric Criteria or Swap Your LLM Provider

The evaluator supports **any OpenAI-compatible `/chat/completions` API** (NVIDIA NIM, Groq, OpenAI, OpenRouter, Together, vLLM, or local Ollama):

```env
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=your-key-here
LLM_MODEL=llama-3.3-70b-versatile
LLM_PROMPT_VERSION=v1.0
```

To change criteria names or point caps from `45 / 25 / 20 / 10`:
1. Mirror your target schema in `config/rubric.example.json`.
2. Update `SYSTEM_PROMPT` & `EXPECTED_KEYS` in `app/services/rubric.py`.
3. Update the bounds inside `RubricPayload` in `app/schemas.py` and display labels in `static/manager-detail.html`.
4. Run `pytest -v` (`tests/test_rubric.py` confirms strict key/range enforcement!).

---

## 4. Choose Your Database & Hosting Setup

- **Easiest self-host (single campus / cohort):**
  ```bash
  cp .env.example .env
  docker compose up --build -d
  docker compose exec portal python scripts/create_manager.py
  ```
- **High-volume cohort with PostgreSQL:**
  ```bash
  docker compose --profile postgres up --build -d
  # Set DATABASE_URL=postgresql+psycopg://portal:<password>@postgres:5432/innovation_portal in .env
  ```
- **Free-tier cloud split (default blueprint in repo):**
  - Static frontend (`static/`) → **GitHub Pages** via `.github/workflows/pages.yml`
  - FastAPI backend + compact INT8 ONNX detector → **Render** via `render.yaml`
  - Transactional email → **Brevo** (or any SMTP relay: Gmail App Password, SES, Postmark, Resend SMTP)
