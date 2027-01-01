## Summary

Describe what changed and **why** it helps organizers, applicants, or developers.

## Checklist

- [ ] No real applicant data, API keys, or SMTP credentials committed
- [ ] PII stripping & `<APPLICANT_DATA>` fencing preserved in `app/services/rubric.py`
- [ ] Atomic single-decision lock preserved in `app/services/workflow.py`
- [ ] Relevant tests added/updated in `tests/`
- [ ] Syntax check & `pytest -v` pass locally (or verified via CI)
