(() => {
  lucide.createIcons();
  document.getElementById('year').textContent = new Date().getFullYear();

  const DRAFT_KEY = 'aiic_ivp_draft_v2';
  const MAX_PPT_BYTES = 15 * 1024 * 1024;
  const MAX_CONSENT_BYTES = 10 * 1024 * 1024;

  const form = document.getElementById('application-form');
  const apiStatusEl = document.getElementById('api-status');
  const apiStatusText = apiStatusEl.querySelector('span');
  const teamSizeInput = document.getElementById('team_size');
  const teamContainer = document.getElementById('team-members-container');
  const milestoneInputs = [...document.querySelectorAll('.milestone-cost')];
  const consentInput = document.getElementById('consent_letter');
  const consentStatus = document.getElementById('consent_letter_status');
  const pptInput = document.getElementById('ppt_presentation');
  const pptStatus = document.getElementById('ppt_presentation_status');
  const submitBtn = document.getElementById('submit-btn');
  const clearDraftBtn = document.getElementById('clear-draft-btn');
  const formFeedback = document.getElementById('form-feedback');

  const countWords = (text) => {
    const trimmed = (text || '').trim();
    return trimmed ? trimmed.split(/\s+/).length : 0;
  };
  const fmtINR = (n) => `INR ${Math.round(Number(n) || 0).toLocaleString('en-IN')}`;
  const fmtMB = (b) => `${(b / (1024 * 1024)).toFixed(2)} MB`;
  const escapeHtml = (s) =>
    String(s ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));

  async function checkHealth() {
    try {
      const res = await fetch('/health');
      if (!res.ok) throw new Error();
      const data = await res.json();
      apiStatusEl.className = data.model_loaded ? 'header-status online' : 'header-status degraded';
      apiStatusText.textContent = data.model_loaded
        ? 'AIIC portal online (AI detector ready)'
        : 'AIIC portal online (AI check queued)';
    } catch {
      apiStatusEl.className = 'header-status offline';
      apiStatusText.textContent = 'Server offline';
    }
  }

  function renderTeamRows(savedMembers = []) {
    const count = Math.max(1, Math.min(50, parseInt(teamSizeInput.value, 10) || 1));
    const current = [];
    teamContainer.querySelectorAll('.team-row').forEach((row) => {
      current.push({
        role: row.querySelector('.team-role').value,
        discipline: row.querySelector('.team-discipline').value,
      });
    });

    const source = savedMembers.length ? savedMembers : current;
    teamContainer.innerHTML = '';
    for (let i = 0; i < count; i += 1) {
      const m = source[i] || { role: '', discipline: '' };
      const row = document.createElement('div');
      row.className = 'team-row';
      row.innerHTML = `
        <span class="capability-index">${String(i + 1).padStart(2, '0')}</span>
        <div>
          <label for="tm-role-${i}">Member ${i + 1} Role <span class="req">*</span></label>
          <input id="tm-role-${i}" class="team-role" type="text" required placeholder="e.g. Hardware Lead" />
        </div>
        <div>
          <label for="tm-disc-${i}">Discipline <span class="req">*</span></label>
          <input id="tm-disc-${i}" class="team-discipline" type="text" required placeholder="e.g. Mechanical Engineering" />
        </div>
      `;
      row.querySelector('.team-role').value = m.role || '';
      row.querySelector('.team-discipline').value = m.discipline || '';
      teamContainer.appendChild(row);
    }
    document.getElementById('summary-team').textContent = String(count);
  }

  function collectTeamMembers() {
    const members = [];
    teamContainer.querySelectorAll('.team-row').forEach((row) => {
      members.push({
        role: row.querySelector('.team-role').value.trim(),
        discipline: row.querySelector('.team-discipline').value.trim(),
      });
    });
    return members;
  }

  function updateWordCounts() {
    document.querySelectorAll('textarea').forEach((ta) => {
      const words = countWords(ta.value);
      const minW = parseInt(ta.dataset.minWords || '0', 10);
      const badge = document.querySelector(`[data-count-for="${ta.id}"]`);
      if (!badge) return;
      if (minW > 0) {
        badge.textContent = `${words} word${words === 1 ? '' : 's'} (min ${minW})`;
        badge.classList.toggle('ready', words >= minW);
      } else {
        badge.textContent = `${words} word${words === 1 ? '' : 's'}`;
      }
    });
  }

  function updateSummary() {
    const total = milestoneInputs.reduce((sum, el) => sum + (Number(el.value) || 0), 0);
    document.getElementById('summary-total').textContent = fmtINR(total);
    const chosen = form.querySelector('input[name="voucher_type"]:checked');
    document.getElementById('summary-voucher').textContent = chosen
      ? (chosen.value === 'A' ? 'A (INR 3,00,000)' : 'B (INR 7,00,000)')
      : 'Not selected';
  }

  function validateFile(inputEl, maxBytes, statusEl) {
    const file = inputEl.files && inputEl.files[0];
    if (!file) {
      statusEl.textContent = 'No file selected';
      statusEl.className = 'file-status';
      inputEl.classList.remove('invalid');
      return true;
    }
    if (file.size > maxBytes) {
      statusEl.textContent = `Too large (${fmtMB(file.size)}). Max is ${Math.round(maxBytes / (1024 * 1024))} MB.`;
      statusEl.className = 'file-status err';
      inputEl.classList.add('invalid');
      return false;
    }
    statusEl.textContent = `Selected: ${file.name} (${fmtMB(file.size)})`;
    statusEl.className = 'file-status ok';
    inputEl.classList.remove('invalid');
    return true;
  }

  function saveDraft() {
    const data = {};
    form.querySelectorAll('input, select, textarea').forEach((el) => {
      if (!el.name || el.type === 'file') return;
      if (el.type === 'radio') {
        if (el.checked) data[el.name] = el.value;
      } else {
        data[el.name] = el.value;
      }
    });
    data._team_members = collectTeamMembers();
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(data));
    } catch {
      // Ignore storage errors
    }
  }

  function loadDraft() {
    try {
      const raw = localStorage.getItem(DRAFT_KEY);
      if (!raw) { renderTeamRows(); return; }
      const data = JSON.parse(raw);
      Object.entries(data).forEach(([k, v]) => {
        if (k === '_team_members') return;
        form.querySelectorAll(`[name="${k}"]`).forEach((el) => {
          if (el.type === 'radio') el.checked = el.value === v;
          else if (el.type !== 'file') el.value = v;
        });
      });
      renderTeamRows(Array.isArray(data._team_members) ? data._team_members : []);
    } catch {
      renderTeamRows();
    }
  }

  teamSizeInput.addEventListener('change', () => { renderTeamRows(); saveDraft(); });
  consentInput.addEventListener('change', () => validateFile(consentInput, MAX_CONSENT_BYTES, consentStatus));
  pptInput.addEventListener('change', () => validateFile(pptInput, MAX_PPT_BYTES, pptStatus));

  form.addEventListener('input', (e) => {
    e.target.classList.remove('invalid');
    updateWordCounts();
    updateSummary();
    saveDraft();
  });

  clearDraftBtn.addEventListener('click', () => {
    localStorage.removeItem(DRAFT_KEY);
    form.reset();
    teamSizeInput.value = '2';
    renderTeamRows([]);
    consentStatus.textContent = 'No file selected';
    consentStatus.className = 'file-status';
    pptStatus.textContent = 'No file selected';
    pptStatus.className = 'file-status';
    formFeedback.hidden = true;
    updateWordCounts();
    updateSummary();
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    formFeedback.hidden = true;

    const consentOk = validateFile(consentInput, MAX_CONSENT_BYTES, consentStatus);
    const pptOk = validateFile(pptInput, MAX_PPT_BYTES, pptStatus);
    if (!consentOk || !pptOk) {
      formFeedback.hidden = false;
      formFeedback.className = 'form-feedback error';
      formFeedback.innerHTML = '<h3>File validation failed</h3><p>Check file sizes (Consent letter max 10 MB, PPT deck max 15 MB).</p>';
      return;
    }

    const members = collectTeamMembers();
    const formData = new FormData(form);
    formData.set('team_members_json', JSON.stringify(members));

    submitBtn.disabled = true;
    const orig = submitBtn.querySelector('span').textContent;
    submitBtn.querySelector('span').textContent = 'Submitting...';

    try {
      const res = await fetch('/api/applications', {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Submission failed (${res.status})`);

      localStorage.removeItem(DRAFT_KEY);
      formFeedback.hidden = false;
      formFeedback.className = 'form-feedback';
      formFeedback.innerHTML = `
        <h3>Application Submitted</h3>
        <p>Reference Code: <strong>${escapeHtml(data.reference_code)}</strong></p>
        <p>Voucher: <strong>${escapeHtml(data.voucher_type)} (${fmtINR(data.voucher_amount_inr)})</strong></p>
        <p>Server-Calculated Budget Total: <strong>${fmtINR(data.budget_total)}</strong></p>
        <p>Current Status: <strong>${escapeHtml(data.status)}</strong></p>
        <p>${escapeHtml(data.message)}</p>
      `;
    } catch (err) {
      formFeedback.hidden = false;
      formFeedback.className = 'form-feedback error';
      formFeedback.innerHTML = `<h3>Submission Error</h3><p>${escapeHtml(err.message || 'Unable to submit application.')}</p>`;
    } finally {
      submitBtn.disabled = false;
      submitBtn.querySelector('span').textContent = orig;
    }
  });

  loadDraft();
  updateWordCounts();
  updateSummary();
  checkHealth();
})();
