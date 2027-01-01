# Manager & Organizer Handbook (No Coding Required)

Welcome! This guide is written for **incubation managers, jury chairs, hackathon organizers, and program coordinators** who review applications every day and just want a fair, calm, trustworthy workflow.

---

## Your Daily Review Workflow in 5 Minutes

1. **Sign in** at `/manager/login` with your manager email and password.
2. **Check the Queue** at `/manager`. Use the **Filter status** dropdown to focus on what needs your attention:
   - **`ai_review`** — Needs a quick human check before scoring.
   - **`awaiting_decision`** — Scored by the rubric and ready for your Approve or Deny decision.
   - **`pending_ai_check`** — The AI screening service was temporarily offline; click **Re-run AI Check** when ready.
   - **`rubric_failed`** — The AI scorer returned unusable formatting 3 times; click **Re-run Rubric** (no invented score is ever saved).
   - **`revision_requested`** — You asked the applicant to rewrite flagged sections; waiting for them to resubmit.
   - **`approved` / `denied`** — Final decision locked and applicant emailed.

---

## How to Read the AI Detection Score (Fairly!)

> **Important:** The AI detection score is an **advisory signal**, never an automatic rejection.

- The portal checks **`problem_statement`** and **`solution_proposed`** separately (minimum **80 words** each) and takes the higher score.
- Below **`15%`**: the application flows automatically into Stage 2 rubric scoring.
- **`15%` or higher**: the application pauses in **`ai_review`** for **you** to decide:
  - **Request Revision** — sends the applicant a private, expiring link (72 hours by default) so they can rewrite the narrative in their own words and be re-checked cleanly.
  - **Continue to Rubric** — use this when a legitimate non-native English speaker or founder edited their draft with grammar tools and you still want to evaluate the idea itself.

Always remember: AI detectors can produce false positives on crisp, formal writing. **Humans stay in charge of every rejection or revision.**

---

## How the Rubric Score Works (Out of 100)

To keep evaluations fair and free from halo bias:

- The scorer **never sees** the applicant's name, email, or phone number.
- It must score **four exact criteria** with short written reasons:
  1. **Innovation** (`0–45`) — Novelty and real advantage over existing options
  2. **Scalability** (`0–25`) — Can this grow to more users and markets?
  3. **Economic Impact** (`0–20`) — Jobs, income, savings, and practical market value
  4. **Inclusivity & Diversity** (`0–10`) — Mix of team skills and who benefits
- The portal checks every number strictly and adds the total **in code** — the AI cannot hallucinate a total or follow hidden instructions inside an applicant's text.

---

## Approving, Denying, and Applicant Emails

- Opening an application lets you download the **pitch deck** and **consent letter** securely (protected behind your manager login — never publicly accessible URLs).
- Clicking **Approve Application** or **Deny Application** opens a confirmation box where you can add an internal note for your team.
- **Safety lock:** Once you confirm a decision, the application is **permanently locked**. Nobody can accidentally click twice or email an applicant both an approval and a denial.
- **Approval emails never leak rubric scores** or ambiguous words like "shortlisted" or "selected" — they clearly invite the founder to the next step.
- **If an email fails to send** (for example, temporary SMTP outage), the error appears right in the **Email Delivery Log** with a one-click **Retry** button.

---

## Quick Reviews from Telegram (Optional)

If your tech team enabled the Telegram bot, new applications ready for review arrive with three inline buttons: **Approve**, **Deny**, and **Request Revision** — ideal when you're walking between pitch sessions or managing a weekend hackathon.
