(() => {
  lucide.createIcons();
  document.getElementById('year').textContent = new Date().getFullYear();

  const API_BASE = window.location.origin.startsWith('http')
    ? ''
    : 'http://127.0.0.1:8000';
  const DRAFT_KEY = 'grantlab_application_draft_v1';
  const MIN_WORDS = 100;
  const MAX_PPT_BYTES = 15 * 1024 * 1024;
  const MAX_CONSENT_BYTES = 10 * 1024 * 1024;

  const form = document.getElementById('application-form');
  const apiStatusEl = document.getElementById('api-status');
  const apiStatusText = apiStatusEl.querySelector('span');
  const checkAllBtn = document.getElementById('check-all-btn');
  const batchSummary = document.getElementById('batch-summary');
  const submitBtn = document.getElementById('submit-btn');
  const clearDraftBtn = document.getElementById('clear-draft-btn');
  const formFeedback = document.getElementById('form-feedback');

  const detectableFields = [...document.querySelectorAll('textarea[data-detectable="true"]')];
  const milestoneInputs = [...document.querySelectorAll('.milestone-cost')];
  const totalProjectInput = document.getElementById('total_project_cost');

  const countWords = (text) => {
    const trimmed = (text || '').trim();
    return trimmed ? trimmed.split(/\s+/).length : 0;
  };

  const formatINR = (num) => {
    const safe = Number.isFinite(num) ? Math.round(num) : 0;
    return `INR ${safe.toLocaleString('en-IN')}`;
  };

  const formatMB = (bytes) => `${(bytes / (1024 * 1024)).toFixed(2)} MB`;

  // 1. Check backend health
  async function checkHealth() {
    try {
      const res = await fetch(`${API_BASE}/health`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.model_loaded) {
        apiStatusEl.className = 'header-status online';
        apiStatusText.textContent = 'Detector API online';
      } else {
        apiStatusEl.className = 'header-status degraded';
        apiStatusText.textContent = 'API online (model pending)';
      }
    } catch {
      apiStatusEl.className = 'header-status offline';
      apiStatusText.textContent = 'API offline — start uvicorn';
    }
  }

  // 2. Word counts
  function updateWordCounts() {
    let total = 0;
    detectableFields.forEach((el) => {
      const words = countWords(el.value);
      total += words;
      const badge = document.querySelector(`[data-count-for="${el.id}"]`);
      if (badge) {
        badge.textContent = `${words} word${words === 1 ? '' : 's'}`;
        badge.classList.toggle('ready', words >= MIN_WORDS);
      }
    });
    document.getElementById('stat-total-words').textContent = `${total} word${total === 1 ? '' : 's'}`;
  }

  // 3. Budget reconciliation
  function updateBudgetSummary() {
    const declared = Number(totalProjectInput.value) || 0;
    const allocated = milestoneInputs.reduce((sum, input) => sum + (Number(input.value) || 0), 0);
    const diff = declared - allocated;

    document.getElementById('summary-declared').textContent = formatINR(declared);
    document.getElementById('summary-allocated').textContent = formatINR(allocated);
    document.getElementById('summary-difference').textContent = formatINR(diff);

    const note = document.getElementById('summary-balance-note');
    if (declared === 0 && allocated === 0) {
      note.textContent = 'Enter costs to reconcile your budget.';
    } else if (diff === 0) {
      note.textContent = 'Balanced: milestone total matches total project cost.';
    } else if (diff > 0) {
      note.textContent = `${formatINR(diff)} unallocated across milestones.`;
    } else {
      note.textContent = `${formatINR(Math.abs(diff))} over declared project cost.`;
    }
  }

  // 4. File validation
  function validateFileInput(inputEl, maxBytes, statusEl) {
    const file = inputEl.files && inputEl.files[0];
    if (!file) {
      statusEl.textContent = 'No file selected';
      statusEl.className = 'file-status';
      inputEl.classList.remove('invalid');
      return true;
    }
    if (file.size > maxBytes) {
      statusEl.textContent = `Too large (${formatMB(file.size)}). Max allowed is ${Math.round(maxBytes / (1024 * 1024))} MB.`;
      statusEl.className = 'file-status err';
      inputEl.classList.add('invalid');
      return false;
    }
    statusEl.textContent = `Selected: ${file.name} (${formatMB(file.size)})`;
    statusEl.className = 'file-status ok';
    inputEl.classList.remove('invalid');
    return true;
  }

  const consentInput = document.getElementById('consent_letter');
  const consentStatus = document.getElementById('consent_letter_status');
  const pptInput = document.getElementById('ppt_presentation');
  const pptStatus = document.getElementById('ppt_presentation_status');

  consentInput.addEventListener('change', () => validateFileInput(consentInput, MAX_CONSENT_BYTES, consentStatus));
  pptInput.addEventListener('change', () => validateFileInput(pptInput, MAX_PPT_BYTES, pptStatus));

  // 5. Render AI detection result
  function renderDetectionResult(fieldId, data, isError = false) {
    const box = document.getElementById(`result-${fieldId}`);
    if (!box) return;
    box.hidden = false;

    if (isError) {
      box.className = 'detect-result verdict-error';
      box.innerHTML = `<span class="badge">Error</span><span>${escapeHtml(data)}</span>`;
      return;
    }

    const verdict = data.verdict || 'unknown';
    box.className = `detect-result verdict-${verdict}`;
    const scoreText = data.score === null || data.score === undefined ? 'N/A' : Number(data.score).toFixed(4);
    const labelMap = {
      not_flagged: 'Not Flagged',
      review: 'Flagged for Review',
      too_short: `Too Short (< ${MIN_WORDS} words)`,
    };
    const label = labelMap[verdict] || verdict;
    box.innerHTML = `
      <span class="badge">${escapeHtml(label)}</span>
      <span>Words: <strong>${data.words}</strong></span>
      <span>Score: <strong>${scoreText}</strong></span>
    `;
  }

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    }[ch]));
  }

  async function detectSingleField(fieldId, btn) {
    const textarea = document.getElementById(fieldId);
    if (!textarea) return;
    const text = textarea.value.trim();
    if (!text) {
      renderDetectionResult(fieldId, 'Enter text before running AI check.', true);
      return;
    }

    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Checking...';
    }
    try {
      const res = await fetch(`${API_BASE}/detect`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `Request failed (${res.status})`);
      }
      renderDetectionResult(fieldId, data);
    } catch (err) {
      renderDetectionResult(fieldId, err.message || 'Unable to reach detector API.', true);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = 'Check AI';
      }
    }
  }

  document.querySelectorAll('[data-detect-btn]').forEach((btn) => {
    btn.addEventListener('click', () => detectSingleField(btn.dataset.detectBtn, btn));
  });

  // 6. Batch AI detection
  checkAllBtn.addEventListener('click', async () => {
    const fields = {};
    detectableFields.forEach((el) => {
      if (el.value.trim()) {
        fields[el.id] = el.value.trim();
      }
    });

    if (Object.keys(fields).length === 0) {
      batchSummary.hidden = false;
      batchSummary.textContent = 'Fill at least one narrative field before running batch AI check.';
      return;
    }

    checkAllBtn.disabled = true;
    batchSummary.hidden = false;
    batchSummary.textContent = 'Running AI-text detection across narrative fields...';

    try {
      const res = await fetch(`${API_BASE}/detect/batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fields }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);

      let flaggedCount = 0;
      Object.entries(data.fields).forEach(([key, result]) => {
        renderDetectionResult(key, result);
        if (result.verdict === 'review') flaggedCount += 1;
      });

      const agg = data.combined;
      const aggScore = agg.score === null ? 'N/A' : Number(agg.score).toFixed(4);
      batchSummary.innerHTML = `
        Combined verdict: <strong>${escapeHtml(agg.verdict.toUpperCase())}</strong>
        &nbsp;|&nbsp; Words: <strong>${agg.words}</strong>
        &nbsp;|&nbsp; Score: <strong>${aggScore}</strong>
        &nbsp;|&nbsp; Flagged fields: <strong>${flaggedCount}</strong>
      `;
    } catch (err) {
      batchSummary.textContent = `Batch check failed: ${err.message || 'Unable to reach detector API.'}`;
    } finally {
      checkAllBtn.disabled = false;
    }
  });

  // 7. Draft persistence (text/number/select/radio only)
  function saveDraft() {
    const payload = {};
    form.querySelectorAll('input, select, textarea').forEach((el) => {
      if (!el.name || el.type === 'file') return;
      if (el.type === 'radio') {
        if (el.checked) payload[el.name] = el.value;
      } else {
        payload[el.name] = el.value;
      }
    });
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(payload));
    } catch {
      // Ignore storage quota issues
    }
  }

  function loadDraft() {
    try {
      const raw = localStorage.getItem(DRAFT_KEY);
      if (!raw) return;
      const payload = JSON.parse(raw);
      Object.entries(payload).forEach(([name, value]) => {
        const els = form.querySelectorAll(`[name="${name}"]`);
        els.forEach((el) => {
          if (el.type === 'radio') {
            el.checked = el.value === value;
          } else if (el.type !== 'file') {
            el.value = value;
          }
        });
      });
    } catch {
      // Ignore invalid draft JSON
    }
  }

  form.addEventListener('input', (e) => {
    e.target.classList.remove('invalid');
    updateWordCounts();
    updateBudgetSummary();
    saveDraft();
  });

  clearDraftBtn.addEventListener('click', () => {
    localStorage.removeItem(DRAFT_KEY);
    form.reset();
    consentStatus.textContent = 'No file selected';
    consentStatus.className = 'file-status';
    pptStatus.textContent = 'No file selected';
    pptStatus.className = 'file-status';
    document.querySelectorAll('.detect-result').forEach((el) => { el.hidden = true; });
    batchSummary.hidden = true;
    formFeedback.hidden = true;
    updateWordCounts();
    updateBudgetSummary();
  });

  // 8. Form validation & submission to POST /submit
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    formFeedback.hidden = true;

    let firstInvalid = null;
    const missing = [];

    form.querySelectorAll('[required]').forEach((el) => {
      if (el.type === 'radio') {
        const checked = form.querySelector(`input[name="${el.name}"]:checked`);
        if (!checked && !missing.includes(el.name)) {
          missing.push('Invention or upgrade selection');
          if (!firstInvalid) firstInvalid = el;
        }
        return;
      }
      if (el.type === 'file') {
        if (!el.files || !el.files.length) {
          el.classList.add('invalid');
          missing.push(el.name.replace(/_/g, ' '));
          if (!firstInvalid) firstInvalid = el;
        }
        return;
      }
      if (!el.value.trim()) {
        el.classList.add('invalid');
        missing.push(el.name.replace(/_/g, ' '));
        if (!firstInvalid) firstInvalid = el;
      }
    });

    const consentOk = validateFileInput(consentInput, MAX_CONSENT_BYTES, consentStatus);
    const pptOk = validateFileInput(pptInput, MAX_PPT_BYTES, pptStatus);

    if (!consentOk || !pptOk || missing.length > 0) {
      formFeedback.hidden = false;
      formFeedback.className = 'form-feedback error';
      const msgs = [];
      if (missing.length > 0) msgs.push(`Missing required fields (${missing.length}): ${missing.slice(0, 6).join(', ')}${missing.length > 6 ? '...' : ''}.`);
      if (!consentOk) msgs.push('Consent letter exceeds 10 MB limit.');
      if (!pptOk) msgs.push('PPT Presentation exceeds 15 MB limit.');
      formFeedback.innerHTML = `<h3>Please fix the form before submitting</h3><p>${escapeHtml(msgs.join(' '))}</p>`;
      if (firstInvalid) firstInvalid.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    submitBtn.disabled = true;
    const origText = submitBtn.querySelector('span').textContent;
    submitBtn.querySelector('span').textContent = 'Submitting...';

    try {
      const formData = new FormData(form);
      const res = await fetch(`${API_BASE}/submit`, {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Submission failed (${res.status})`);

      formFeedback.hidden = false;
      formFeedback.className = 'form-feedback';
      const ai = data.ai_detection?.combined || {};
      const aiScore = ai.score === null || ai.score === undefined ? 'N/A' : Number(ai.score).toFixed(4);
      formFeedback.innerHTML = `
        <h3>Application submitted successfully</h3>
        <p>Submission ID: <strong>${escapeHtml(data.submission_id)}</strong></p>
        <p>Milestone Total: <strong>${formatINR(data.budget_summary.milestones_total)}</strong> (Declared: ${formatINR(data.budget_summary.declared_total)})</p>
        <p>AI Screening: <strong>${escapeHtml(String(ai.verdict || 'unavailable').toUpperCase())}</strong> &nbsp;|&nbsp; Words: ${ai.words ?? 0} &nbsp;|&nbsp; Score: ${aiScore}</p>
        <p>Saved to: <code>${escapeHtml(data.saved_path)}</code></p>
      `;
      localStorage.removeItem(DRAFT_KEY);
    } catch (err) {
      formFeedback.hidden = false;
      formFeedback.className = 'form-feedback error';
      formFeedback.innerHTML = `<h3>Submission error</h3><p>${escapeHtml(err.message || 'Could not reach server.')}</p>`;
    } finally {
      submitBtn.disabled = false;
      submitBtn.querySelector('span').textContent = origText;
    }
  });

  // 9. Mobile nav active section highlighting
  const sections = [...document.querySelectorAll('main section[id]')];
  const mobileLinks = [...document.querySelectorAll('.mobile-nav a')];
  const linkByTarget = new Map(mobileLinks.map((link) => [link.getAttribute('href').slice(1), link]));

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        mobileLinks.forEach((link) => link.classList.remove('active'));
        const active = linkByTarget.get(entry.target.id);
        if (active) active.classList.add('active');
      });
    },
    { rootMargin: '-35% 0px -55% 0px', threshold: 0 }
  );
  sections.forEach((s) => observer.observe(s));

  // Init
  loadDraft();
  updateWordCounts();
  updateBudgetSummary();
  checkHealth();
})();
