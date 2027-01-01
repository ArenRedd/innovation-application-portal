# Security Policy

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities.

Instead, report potential issues privately through **GitHub Security Advisories** ("Report a vulnerability" in the repository Security tab) or email the maintainers directly. Include:

- A clear description of the vulnerability and impact
- Steps to reproduce or a minimal proof of concept
- Affected route, module, or configuration

We aim to acknowledge reports within **48 hours** and share a remediation timeline within **5 business days**.

## Built-In Security & Fairness Controls

This portal handles sensitive applicant proposals, attachments, and review decisions. By design, it enforces:

- **Data-minimised Rubric Evaluation:** Applicant name, email, and phone fields are not sent to the external LLM evaluator; free text is sent as written (`app/services/rubric.py`).
- **Prompt-Injection Fencing:** Applicant narratives are wrapped inside `<APPLICANT_DATA>` delimiters and validated against strict exact-key Pydantic schemas (`45 / 25 / 20 / 10`), with totals computed in server-side Python — never trusted from the model.
- **Atomic Single-Decision Locking:** SQL conditional updates prevent concurrent double-clicks or Telegram/dashboard races from emailing an applicant twice.
- **Isolated File Storage:** Uploaded PPT/PPTX/PDF pitch decks and consent letters are stored **outside** `/static` and served strictly behind authenticated manager endpoints.
- **Expiring Revision Tokens:** Applicant revision links use cryptographically random tokens stored as SHA-256 hashes with configurable expiration (`REVISION_TOKEN_TTL_HOURS`).
- **Session, CSRF & Rate Limiting:** bcrypt-hashed manager passwords, HttpOnly session cookies, CSRF header validation, and per-IP rate limits on login and submission endpoints.
- **Webhook Verification:** Telegram webhook callbacks verify the configured secret token header before accepting updates.

## Production Hardening Checklist

- Generate a strong random `SECRET_KEY` (never use the dev fallback).
- Set `COOKIE_SECURE=true` behind HTTPS.
- Restrict `CORS_ORIGINS` to your exact frontend domain(s).
- Use PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`) for multi-worker deployments.
- Back up both the database and the `STORAGE_DIR` upload volume regularly.
