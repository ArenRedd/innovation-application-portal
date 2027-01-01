# Contributing to the Innovation Application Portal

Thank you for helping make open-source incubation and competition management fairer, calmer, and easier to run for everyone!

Whether you write Python every day or manage a campus incubator without touching code, there is a meaningful way to contribute.

---

## For Non-Technical Organizers & Managers

You do **not** need to know how to code to improve this platform:

- Open an **[Adopter Question / Feedback](.github/ISSUE_TEMPLATE/adopter_question.yml)** issue to share what slowed down your review cycle.
- Suggest clearer wording in `docs/MANAGER_GUIDE.md` or better default email templates.
- Propose rubric templates for other domains (hackathons, student clubs, CSR grants, climate accelerators) under `config/`.
- Report confusing labels, missing dashboard filters, or accessibility issues.

---

## For Developers

### 1. Local Setup

```bash
git clone https://github.com/ArenRedd/innovation-application-portal.git
cd innovation-application-portal

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Optional: skip downloading the PyTorch detector during fast UI/backend work
AI_DETECTOR_SKIP_LOAD=1 uvicorn ai_detector_api:app --reload --port 8000
```

### 2. Project Layout Cheat Sheet

| Path | Responsibility |
| :--- | :--- |
| `ai_detector_api.py` | FastAPI app entrypoint, CORS, static mount, router wiring |
| `app/config.py` | Environment-driven settings (thresholds, rubric LLM, SMTP, Telegram) |
| `app/models.py` / `app/schemas.py` | SQLAlchemy ORM models & strict Pydantic validators |
| `app/routes/` | `pages.py` (HTML), `public.py` (submission, `/detect`, revisions), `manager.py` (protected dashboard & decisions) |
| `app/services/detector.py` | Stage 1 AI detection (PyTorch DeBERTa-v2 & compact ONNX DistilBERT backends) |
| `app/services/rubric.py` | Stage 2 PII-stripped LLM rubric evaluation (`45/25/20/10`) with retry logic |
| `app/services/workflow.py` | Stage transitions, expiring revision tokens & atomic single-decision lock |
| `app/services/mailer.py` | Exact Approval, Denial & Revision email builders + retry logging |
| `app/services/notifications.py` | Optional Telegram & manager review email alerts |
| `static/` | Editorial Paper & Vermilion multi-page UI (zero build step) |
| `config/` | Declarative reference rubric & program configuration templates |
| `tests/` | Isolated pytest suite (mocked LLM & SMTP, temporary DB/storage) |

### 3. Code & Pull Request Guidelines

1. Create a focused branch (`feat/...`, `fix/...`, or `docs/...`).
2. Never hardcode API keys, SMTP passwords, applicant data, or organization-specific secrets.
3. Keep applicant text treated as **untrusted data** — preserve PII stripping and `<APPLICANT_DATA>` prompt fencing in `app/services/rubric.py`.
4. Never weaken the single-decision atomic lock in `app/services/workflow.py`.
5. Add or update unit tests in `tests/` and verify before opening a PR:

```bash
python3 -m py_compile ai_detector_api.py app/*.py app/routes/*.py app/services/*.py scripts/*.py
pytest -v
```

### 4. High-Impact Areas Looking for Contributors

- Pluggable rubric JSON loader reading `config/rubric.json` at runtime
- Multi-reviewer consensus scoring & blinded reviewer queues
- CSV / Excel / PDF shortlist export for selection committees
- Internationalization (i18n) for regional incubators & universities
- Webhook integrations for Slack, Discord, and Microsoft Teams alongside Telegram
