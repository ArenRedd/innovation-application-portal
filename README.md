# Innovation Project Application Portal + AI Text Detector

A complete project application portal styled with the **Editorial Paper & Vermilion** theme (`DESIGN.md`) and connected directly to the `desklib/ai-text-detector-v1.01` FastAPI backend (`ai_detector_api.py`).

## What's Included

- `ai_detector_api.py` — FastAPI server hosting both the AI-text detector (`/detect`, `/detect/batch`, `/health`), application submission endpoint (`/submit`), and the frontend UI (`/`).
- `static/index.html` — Complete application form covering all required **Details of the Project** fields, file uploads (including **15 MB max PPT Presentation**), and all 6 **Project Milestone / Activity** budget rows.
- `static/styles.css` — Theme implementation following `DESIGN.md` (`#f3f0e9` warm paper, `#151515` ink, `#e8362e` vermilion red, `Manrope` + `DM Mono` + `Georgia italic`, sharp `1px` borders, zero drop shadows).
- `static/app.js` — Live word counters, per-field and batch AI checks, `localStorage` draft auto-save, 15 MB PPT validation, live milestone budget reconciliation, and `multipart/form-data` submission.
- `DESIGN.md` — Reusable design system guide.
- `requirements.txt` — Python dependencies (includes `python-multipart` for file uploads).

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the server (loads `desklib/ai-text-detector-v1.01` on first launch):**
   ```bash
   uvicorn ai_detector_api:app --port 8000 --reload
   ```

3. **Open the application form:**
   ```
   http://127.0.0.1:8000/
   ```

> **Tip (UI-only testing):** If you want to preview and test the form submission without downloading the PyTorch model first, set:
> ```bash
> AI_DETECTOR_SKIP_LOAD=1 uvicorn ai_detector_api:app --port 8000
> ```

## API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the application form UI |
| `GET` | `/health` | Returns server & model loading status |
| `POST` | `/detect` | Scores a single narrative (`{"text": "..."}`) |
| `POST` | `/detect/batch` | Scores multiple narrative fields + combined text |
| `POST` | `/submit` | Validates uploads, saves JSON + files under `submissions/<ID>/`, and runs AI screening |

## Submitted Data

Each completed submission is stored locally in:
```text
submissions/APP-YYYYMMDD-XXXXXXXX/
├── application.json
├── <consent_letter_file>
└── <ppt_presentation_file>
```
