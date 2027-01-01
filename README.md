# Innovation Application Portal

![License: MIT](https://img.shields.io/badge/License-MIT-111827?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![AI Screening](https://img.shields.io/badge/Stage%201-AI%20Detection%20(ONNX%20%2F%20PyTorch)-f59e0b?style=flat-square)
![Rubric](https://img.shields.io/badge/Stage%202-Strict%20Rubric%2045%2F25%2F20%2F10-ef4444?style=flat-square)
![Docker](https://img.shields.io/badge/Self--Host-Docker%20Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
[![CI](https://github.com/ArenRedd/innovation-application-portal/actions/workflows/ci.yml/badge.svg)](https://github.com/ArenRedd/innovation-application-portal/actions/workflows/ci.yml)
[![Interactive Architecture](https://img.shields.io/badge/Interactive-Architecture-8b5cf6?style=flat-square)](https://arenredd.github.io/innovation-application-portal/architecture.html)

**An open-source application, AI-screening, rubric-scoring, and applicant-email platform built for incubation centers, hackathons, startup competitions, and grant organizers.**

> Originally built for **Arifa Innovation & Incubation Council's Innovation Voucher Program (IVP)** — structured so any campus incubator, accelerator, or community organizer can self-host, customize, and run a fair selection cycle without paying for expensive enterprise SaaS.

**Live Portal:** [arenredd.github.io/innovation-application-portal](https://arenredd.github.io/innovation-application-portal/) · **Interactive Architecture:** [architecture.html](https://arenredd.github.io/innovation-application-portal/architecture.html) · **Manager Handbook:** [docs/MANAGER_GUIDE.md](docs/MANAGER_GUIDE.md)

---

## The Problem (Why Running a Cohort Hurts So Much)

If you have ever helped run an **incubation cohort, startup pitch contest, college hackathon, or grant round**, you already know how fast things break down after you open the application form:

- **You drown in scattered submissions.** A hundred Google Form rows turn into 400 downloaded PDFs, broken Drive links, missing consent letters, and endless email attachments named `final_pitch_v3_REAL.pptx`.
- **Generic AI copy drowns out real builders.** Honest teams who spent weeks talking to farmers, clinics, or customers sit buried beside polished, copy-pasted LLM essays that look convincing at a midnight skim.
- **Scoring drifts with fatigue and bias.** Entry #4 gets evaluated carefully with a fresh cup of coffee. Entry #187 gets skimmed in 40 seconds by someone who recognizes the founder's name or college. Nobody remembers *why* a team got a 68 vs an 82.
- **One bad click creates real damage.** Two organizers reply to the same founder with conflicting decisions. An internal rubric score accidentally slips into an approval email. A rejected email fails silently in spam and the team never hears back.

---

## The Solution — Built for Both Managers & Developers

This platform brings the **entire lifecycle under one open-source roof**: receiving applications, storing pitch decks privately, screening narratives for AI-generated text (*as a fair advisory check — never a blind auto-reject*), evaluating proposals blindly against strict rubric rules, locking human approval/denial decisions, and emailing every applicant reliably.

| What **Non-Tech Managers & Jury Chairs** Get | What **Developers & Self-Hosters** Get |
| :--- | :--- |
| Clean, calm dashboard showing status, AI score, and rubric score at a glance | FastAPI + SQLAlchemy backend (SQLite out of the box, PostgreSQL-ready) |
| **No auto-rejections:** flagged essays pause so humans choose *Request Revision* or *Continue to Rubric* | Dual AI detector: lean CPU **ONNX DistilBERT INT8** (free tier) or full **Desklib DeBERTa-v2** (PyTorch) |
| Clear 4-part rubric breakdown (`45 / 25 / 20 / 10`) with 2-sentence written reasons | Contact fields withheld from the LLM, `<APPLICANT_DATA>` prompt-injection fencing & strict Pydantic schema checks |
| One-click **Approve / Deny** lock (no accidental double emails!) + **Retry** button on failed emails | Atomic SQL conditional `UPDATE` prevents race conditions across dashboard + Telegram buttons |
| Private, expiring link lets applicants rewrite flagged narratives without re-uploading everything | OpenAI-compatible LLM adapter (NVIDIA NIM, Groq, OpenAI, Ollama) + any SMTP relay (Brevo, SES, Gmail) |
| Optional **Telegram buttons** to approve, deny, or request revisions between pitch sessions | **Docker Compose**, **Render + GitHub Pages** blueprint, zero-build editorial UI & **pytest** suite |

---

## See It in Action

<p align="center">
  <img src="docs/demo.gif" alt="Innovation Application Portal walkthrough: landing page, application form, manager queue, AI screening, rubric evaluation, and interactive architecture explorer" width="840" />
</p>

*Walkthrough recorded from the real Editorial Paper & Vermilion pages (`/` → `/apply` → `/manager` → `/manager/applications/{id}` → `architecture.html`).*

---

## System Architecture

> **Interactive Explorer:** Click the diagram below to open the [live interactive architecture explorer](https://arenredd.github.io/innovation-application-portal/architecture.html) (`static/architecture.html` — click through all 4 scenarios across **Free-Tier Cloud** and **Self-Host Docker** modes), or read [`architecture.md`](architecture.md).

<p align="center">
  <a href="https://arenredd.github.io/innovation-application-portal/architecture.html">
    <img src="docs/architecture.svg" alt="9-component architecture diagram of Innovation Application Portal" width="100%" />
  </a>
</p>

---

## How the 3-Stage Trust Pipeline Works

### Stage 1 — Advisory AI Text Screening (Fairness First)
- Checks configurable narrative fields (`problem_statement` and `solution_proposed` by default) **separately**, requiring at least **80 words** per section.
- Uses chunked, word-weighted averaging so long proposals aren't truncated unfairly, and keeps the higher section score.
- **`< 15%`** → moves automatically to Stage 2 rubric evaluation.
- **`≥ 15%`** → pauses safely in **`ai_review`** for a human manager to choose **Request Revision** (sends a secure 72-hour link!) or **Continue to Rubric**.
- **Detector offline?** Queues safely as `pending_ai_check` — **never invents a fake score**.

### Stage 2 — Blind, Strict Rubric Evaluation (`45 / 25 / 20 / 10 = 100`)
- **Data minimisation:** Applicant name, email, and phone fields are not sent to the LLM. Personal details typed into free-text answers are still sent.
- **Prompt-injection hardened:** Every word the applicant wrote is wrapped inside `<APPLICANT_DATA>` delimiters and treated strictly as untrusted data.
- **Exact rule enforcement:** The evaluator must return valid JSON matching four exact keys and integer ranges:
  - **Innovation** (`0–45`) — Novelty and advantage over existing solutions
  - **Scalability** (`0–25`) — Ability to grow to more users and markets
  - **Economic Impact** (`0–20`) — Jobs, income, savings, and practical market value
  - **Inclusivity & Diversity** (`0–10`) — Mix of team skills and who benefits
- **Totals are calculated in Python, never trusted from the AI.** Malformed outputs retry twice before safely marking `rubric_failed`.

### Stage 3 — Atomic Human Decision & Applicant Email
- Managers download pitch decks and consent letters securely behind login (`storage/` lives **outside** `/static`).
- An **atomic single-decision database lock** guarantees one final outcome per application — even if two people click at the same moment or someone taps a Telegram button twice.
- Approval emails stay clear and respectful (**no leaked rubric scores**, no ambiguous *"shortlisted"* / *"selected"* wording), and every SMTP attempt is recorded with a **one-click Retry** if mail delivery ever hiccups.

---

## Who Can Reuse This Open-Source Platform?

- **University & College Incubation Centers** running semester cohorts or prototype grant funds
- **Startup Pitch Competitions & Accelerators** screening hundreds of slide decks fairly
- **Hackathon & Ideathon Organizers** filtering submissions before live judging rounds
- **CSR Foundations & Innovation Grants** needing auditable rubrics, revision trails, and clean email logs

---

## Quick Start

### Option A — Docker Compose (Fastest Self-Host, ~2 Minutes)

```bash
git clone https://github.com/ArenRedd/innovation-application-portal.git
cd innovation-application-portal

cp .env.example .env
# Edit .env with SECRET_KEY, LLM_API_KEY, SMTP_* (and optional Telegram bot settings)

docker compose up --build -d
docker compose exec portal python scripts/create_manager.py
```

Open **`http://127.0.0.1:8000`** for the public portal and **`http://127.0.0.1:8000/manager/login`** for the manager dashboard.

> To use PostgreSQL, set `POSTGRES_PASSWORD` and `DOCKER_DATABASE_URL=postgresql+psycopg://portal:<password>@postgres:5432/innovation_portal` in `.env`, then run `docker compose --profile postgres up --build -d`.

### Option B — Local Python Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
python scripts/create_manager.py

# Run with the AI detector disabled for fast local UI/workflow development:
AI_DETECTOR_SKIP_LOAD=1 uvicorn ai_detector_api:app --reload --port 8000
```

### Option C — Free-Tier Cloud Split (Included Blueprint)

- **Static UI (`static/`)** → deployed automatically to **GitHub Pages** via [`.github/workflows/pages.yml`](.github/workflows/pages.yml)
- **FastAPI API + ONNX INT8 detector** → one-click **Render** blueprint in [`render.yaml`](render.yaml)
- **Emails** → **Brevo** (or any SMTP relay)

---

## Guides & Customization

| Audience | Guide |
| :--- | :--- |
| **Managers & Non-Tech Organizers** | [docs/MANAGER_GUIDE.md](docs/MANAGER_GUIDE.md) — Plain-English daily review workflow, reading AI scores fairly, approving & retrying emails |
| **Adapting for Your Own Program** | [docs/CUSTOMIZATION_GUIDE.md](docs/CUSTOMIZATION_GUIDE.md) — Branding, rubric weights, AI threshold tuning, swapping LLM/SMTP/DB |
| **Reference Config Templates** | [config/rubric.example.json](config/rubric.example.json) · [config/program.example.json](config/program.example.json) |
| **Architecture Deep Dive** | [architecture.md](architecture.md) · [Interactive Explorer](https://arenredd.github.io/innovation-application-portal/architecture.html) |
| **Design System** | [DESIGN.md](DESIGN.md) — Editorial Paper & Vermilion tokens & layout rules |
| **Security Policy** | [SECURITY.md](SECURITY.md) — Responsible disclosure & built-in safeguards |

---

## Project Structure

```text
innovation-application-portal/
├── ai_detector_api.py             # FastAPI entrypoint, CORS, static mount & startup hooks
├── app/
│   ├── config.py                  # Environment-driven config (AI, LLM, SMTP, DB, Telegram)
│   ├── database.py / models.py    # SQLAlchemy 2 ORM (SQLite default, PostgreSQL-ready)
│   ├── schemas.py / security.py   # Strict Pydantic validators, bcrypt sessions, CSRF, rate limits
│   ├── storage.py                 # Isolated upload storage kept strictly outside /static
│   ├── routes/
│   │   ├── pages.py               # HTML routes (/, /apply, /revision/{token}, /manager/*)
│   │   ├── public.py              # Submission API, /detect, /detect/batch, /health
│   │   └── manager.py             # Protected queue, downloads, retries, decisions & email logs
│   └── services/
│       ├── detector.py            # Stage 1: PyTorch DeBERTa-v2 & lean ONNX INT8 backends
│       ├── rubric.py              # Stage 2: Zero-PII LLM evaluator (45/25/20/10) + retry loop
│       ├── workflow.py            # Stage transitions, SHA-256 revision tokens & atomic SQL lock
│       ├── mailer.py              # Exact Approval / Denial / Revision SMTP mailer & retry log
│       └── notifications.py       # Optional manager email & interactive Telegram bot alerts
├── config/
│   ├── program.example.json       # Reference program/track/threshold profile for adopters
│   └── rubric.example.json        # Reference 45/25/20/10 rubric schema
├── docs/
│   ├── architecture.svg           # Animated 9-component dark-grid architecture banner
│   ├── demo.gif                   # Live portal + manager console + architecture walkthrough
│   ├── CUSTOMIZATION_GUIDE.md     # Adapting this portal for any incubator or hackathon
│   └── MANAGER_GUIDE.md           # Plain-English handbook for non-technical organizers
├── scripts/                       # Manager CLI creator, ONNX model downloader, Telegram bot runner
├── static/                        # Zero-build Editorial Paper & Vermilion web UI (+ architecture.html)
├── tests/                         # Isolated pytest suite covering all 3 pipeline stages
├── .github/
│   ├── ISSUE_TEMPLATE/            # Bug, feature, and non-technical adopter question forms
│   └── workflows/                 # ci.yml (syntax + pytest) & pages.yml (GitHub Pages deploy)
├── architecture.html              # Interactive architecture explorer (repo root mirror)
├── architecture.md                # Companion architecture documentation
├── Dockerfile & docker-compose.yml # One-command self-hosting (+ optional Postgres profile)
├── render.yaml                    # Free-tier Render deployment blueprint
├── CONTRIBUTING.md                # Contributor guide for both organizers and developers
├── CODE_OF_CONDUCT.md             # Welcoming open-source community standards
├── SECURITY.md                    # Security policy & production hardening checklist
└── LICENSE                        # MIT License
```

---

## Limitations

- AI-text detectors make mistakes. Treat the score as a prompt for human review, never as proof.
- LLM rubric scores are advisory; people make every final decision.
- Docker uses the compact detector. The larger DeBERTa model needs `requirements.txt` and extra setup.
- Review your data protection obligations before collecting real applications.

---

## Running Tests

Tests isolate the database and upload directory and mock both the LLM and SMTP server:

```bash
python3 -m py_compile ai_detector_api.py app/*.py app/routes/*.py app/services/*.py scripts/*.py
pytest -v
```

---

## Contributing & Community

This project is actively built to be **open, transparent, and useful to every organizer**. Contributions from both **developers** and **non-technical program managers** are genuinely welcome — start with [CONTRIBUTING.md](CONTRIBUTING.md).

High-impact areas looking for contributors:
- Runtime JSON rubric loader wired directly to `config/rubric.json`
- Multi-reviewer blind scoring & consensus views
- CSV / Excel / PDF shortlist export for jury meetings
- Slack / Discord / Microsoft Teams action webhooks alongside Telegram

---

## Infrastructure

We are applying to the BlueServers free server program. If approved, BlueServers will be acknowledged here as our infrastructure partner.

---

## License

Released under the [MIT License](LICENSE) — fork it, customize it, and run your next fair cohort with less stress.
