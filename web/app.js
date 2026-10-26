// PrintAble frontend: settings (color mode and profile) and the design wizard's step flow.
// API calls, generated measurement fields and downloads arrive in later build steps.
(() => {
  'use strict';

  const root = document.documentElement;
  const THEME_KEY = 'printable-theme';
  const PROFILE_KEY = 'printable-profile';

  // Storage can throw in private windows or with blocked site data.
  const storage = {
    get(key) {
      try { return localStorage.getItem(key); } catch { return null; }
    },
    set(key, value) {
      try { localStorage.setItem(key, value); return true; } catch { return false; }
    },
    remove(key) {
      try { localStorage.removeItem(key); return true; } catch { return false; }
    },
  };

  // ---------------------------------------------------------------
  // Profile. Kept only in this browser. The wizard sends it with a
  // description to POST /api/interpret (build step 6) when allowed.
  // ---------------------------------------------------------------
  const PROFILE_TEXT_FIELDS = ['conditions', 'history', 'difficulties', 'notes'];

  function loadProfile() {
    const raw = storage.get(PROFILE_KEY);
    if (!raw) return null;
    try {
      const profile = JSON.parse(raw);
      return profile && typeof profile === 'object' ? profile : null;
    } catch {
      return null;
    }
  }

  // What the AI may read: the saved profile, only if the person allowed it.
  function profileForAI() {
    const profile = loadProfile();
    return profile && profile.useForDesign ? profile : null;
  }

  // ---------------------------------------------------------------
  // Settings page: color mode and the profile form.
  // ---------------------------------------------------------------
  function initThemeChoice(fieldset) {
    const saved = storage.get(THEME_KEY);
    const current = saved === 'light' || saved === 'dark' ? saved : 'system';
    const input = fieldset.querySelector(`input[value="${current}"]`);
    if (input) input.checked = true;

    fieldset.addEventListener('change', (event) => {
      const value = event.target.value;
      if (value === 'light' || value === 'dark') {
        root.dataset.theme = value;
        storage.set(THEME_KEY, value);
      } else {
        delete root.dataset.theme;
        storage.remove(THEME_KEY);
      }
    });
  }

  function initProfileForm(form) {
    const status = form.querySelector('#profile-status');
    const deleteButton = form.querySelector('[data-profile-delete]');

    function say(message, tone = 'ok') {
      status.dataset.tone = tone;
      status.textContent = message;
    }

    function fill(profile) {
      form.reset();
      if (!profile) return;
      PROFILE_TEXT_FIELDS.forEach((name) => {
        if (typeof profile[name] === 'string') form.elements[name].value = profile[name];
      });
      ['hand', 'grip'].forEach((name) => {
        const input = form.querySelector(`input[name="${name}"][value="${profile[name]}"]`);
        if (input) input.checked = true;
      });
      const challenges = Array.isArray(profile.challenges) ? profile.challenges : [];
      form.querySelectorAll('input[name="challenges"]').forEach((input) => {
        input.checked = challenges.includes(input.value);
      });
      form.elements.useForDesign.checked = profile.useForDesign !== false;
    }

    function read() {
      const profile = {};
      PROFILE_TEXT_FIELDS.forEach((name) => { profile[name] = form.elements[name].value.trim(); });
      profile.hand = form.querySelector('input[name="hand"]:checked')?.value || '';
      profile.grip = form.querySelector('input[name="grip"]:checked')?.value || '';
      profile.challenges = Array.from(form.querySelectorAll('input[name="challenges"]:checked'))
        .map((input) => input.value);
      profile.useForDesign = form.elements.useForDesign.checked;
      profile.savedAt = new Date().toISOString();
      return profile;
    }

    fill(loadProfile());

    form.addEventListener('submit', (event) => {
      event.preventDefault();
      if (storage.set(PROFILE_KEY, JSON.stringify(read()))) {
        say('Profile saved on this device.');
      } else {
        say("Your profile couldn't be saved. This browser may be blocking site storage, for example in a private window.", 'error');
      }
    });

    deleteButton.addEventListener('click', () => {
      storage.remove(PROFILE_KEY);
      fill(null);
      say('Profile deleted from this device.');
    });
  }

  // ---------------------------------------------------------------
  // Design engine (server/main.py): device specs, generation, downloads
  // ---------------------------------------------------------------
  const MM_PER_INCH = 25.4;
  const UNITS_KEY = 'printable-units';
  let devicesPromise = null;
  let viewerModule = null;

  function fetchJSON(url, options) {
    return fetch(url, options).then((response) => {
      if (!response.ok) throw new Error(`${url} answered ${response.status}`);
      return response.json();
    });
  }

  function loadDevices() {
    if (!devicesPromise) {
      devicesPromise = fetchJSON('/api/devices').catch((err) => {
        devicesPromise = null;
        throw err;
      });
    }
    return devicesPromise;
  }

  function generateDesign(device, params) {
    return fetchJSON('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device, params, units: 'mm' }),
    });
  }

  function base64ToBytes(base64) {
    const binary = atob(base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    return bytes;
  }

  function downloadSTL(result) {
    const blob = new Blob([base64ToBytes(result.stl_base64)], { type: 'model/stl' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = result.filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // The Three.js viewer is an ES module, loaded only when a page needs it.
  function loadViewer() {
    if (!viewerModule) viewerModule = import('./viewer.js');
    return viewerModule;
  }

  function watchTheme(callback) {
    new MutationObserver(callback).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', callback);
  }

  // Every status is a mark and a word, never color alone.
  const STATUS_INFO = {
    failed: { mark: '✕', word: 'Failed', cls: 'failed' },
    needs_attention: { mark: '⚠︎', word: 'Needs attention', cls: 'attention' },
    adjusted: { mark: '⚙︎', word: 'Adjusted', cls: 'adjusted' },
    passed: { mark: '✓', word: 'Passed', cls: 'passed' },
  };
  const STATUS_ORDER = Object.keys(STATUS_INFO);

  function plural(count, word) {
    return `${count} ${word}${count === 1 ? '' : 's'}`;
  }

  function renderChecks(container, checks) {
    const count = (status) => checks.filter((c) => c.status === status).length;
    const summary = document.createElement('p');
    summary.className = 'checks__summary';
    if (count('failed')) {
      summary.textContent = `${plural(count('failed'), 'check')} failed. Fix ${count('failed') === 1 ? 'it' : 'them'} to download your file.`;
    } else if (count('needs_attention')) {
      summary.textContent = `Ready to download. ${plural(count('needs_attention'), 'check')} need${count('needs_attention') === 1 ? 's' : ''} your attention first.`;
    } else {
      summary.textContent = 'All checks passed. Your file is ready.';
    }

    const list = document.createElement('ul');
    list.className = 'checks';
    const sorted = [...checks].sort((a, b) => STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status));
    sorted.forEach((check) => {
      const info = STATUS_INFO[check.status] || STATUS_INFO.needs_attention;
      const item = document.createElement('li');
      item.className = `check check--${info.cls}`;
      const mark = document.createElement('span');
      mark.className = `mark mark--${info.cls}`;
      mark.setAttribute('aria-hidden', 'true');
      mark.textContent = info.mark;
      const body = document.createElement('div');
      const head = document.createElement('p');
      head.className = 'check__head';
      const name = document.createElement('strong');
      name.textContent = check.name;
      const word = document.createElement('span');
      word.className = 'check__status';
      word.textContent = info.word;
      head.append(name, ' ', word);
      const message = document.createElement('p');
      message.className = 'check__msg';
      message.textContent = check.message;
      body.append(head, message);
      item.append(mark, body);
      list.append(item);
    });
    container.replaceChildren(summary, list);
  }

  // ---------------------------------------------------------------
  // Parameter fields, generated from the specs in GET /api/devices.
  // Values are kept in millimetres; inches exist only in the form.
  // ---------------------------------------------------------------
  function displayValue(mm, units) {
    const value = units === 'in' ? mm / MM_PER_INCH : mm;
    return units === 'in' ? Math.round(value * 1000) / 1000 : Math.round(value * 100) / 100;
  }

  function rangeMessage(param, units) {
    const unit = units === 'in' ? 'in' : 'mm';
    const min = displayValue(param.min, units);
    const max = displayValue(param.max, units);
    return `${param.label} must be between ${min} and ${max} ${unit}. ${param.fix_hint || ''}`.trim();
  }

  // ctx: { value(id), set(id, value, field), invalid(id, isInvalid), units() }
  function createField(param, prefix, ctx, { compact = false } = {}) {
    const fieldId = `${prefix}-${param.id}`;

    if (param.kind === 'choice') {
      const fieldset = document.createElement('fieldset');
      fieldset.className = 'choice param';
      const legend = document.createElement('legend');
      legend.textContent = param.label;
      fieldset.append(legend);
      if (!compact) {
        const help = document.createElement('p');
        help.className = 'field__help';
        help.textContent = param.help;
        fieldset.append(help);
      }
      const list = document.createElement('div');
      list.className = 'choice__list choice__list--row';
      const inputs = param.choices.map((choice) => {
        const item = document.createElement('div');
        item.className = 'choice__item';
        const input = document.createElement('input');
        input.type = 'radio';
        input.name = fieldId;
        input.id = `${fieldId}-${choice.value}`;
        input.value = choice.value;
        const label = document.createElement('label');
        label.htmlFor = input.id;
        const name = document.createElement('span');
        name.className = 'choice__name';
        name.textContent = choice.label;
        label.append(name);
        item.append(input, label);
        list.append(item);
        input.addEventListener('change', () => ctx.set(param.id, choice.value, field));
        return input;
      });
      fieldset.append(list);
      const field = {
        id: param.id,
        el: fieldset,
        update() { inputs.forEach((input) => { input.checked = input.value === ctx.value(param.id); }); },
        validate() { return true; },
        focus() { (inputs.find((i) => i.checked) || inputs[0]).focus(); },
      };
      field.update();
      return field;
    }

    const units = ctx.units();
    const wrap = document.createElement('div');
    wrap.className = 'param';
    const label = document.createElement('label');
    label.className = 'field__label';
    label.htmlFor = fieldId;
    label.id = `${fieldId}-label`;
    label.textContent = param.label;
    wrap.append(label);

    const described = [];
    if (!compact) {
      const help = document.createElement('p');
      help.className = 'field__help';
      help.id = `${fieldId}-help`;
      help.textContent = `${param.help} `;
      const guide = document.createElement('a');
      guide.href = param.guide;
      guide.textContent = 'How to measure';
      help.append(guide);
      wrap.append(help);
      described.push(help.id);
    }

    const row = document.createElement('div');
    row.className = 'param__inputs';
    const slider = document.createElement('input');
    slider.type = 'range';
    slider.className = 'param__slider';
    slider.setAttribute('aria-labelledby', label.id);
    const numberWrap = document.createElement('div');
    numberWrap.className = 'param__number';
    const number = document.createElement('input');
    number.type = 'number';
    number.className = 'input';
    number.id = fieldId;
    number.inputMode = 'decimal';
    const unit = document.createElement('span');
    unit.className = 'param__unit';
    unit.textContent = units === 'in' ? 'in' : 'mm';
    numberWrap.append(number, unit);
    row.append(slider, numberWrap);
    wrap.append(row);

    const error = document.createElement('p');
    error.className = 'param__error';
    error.id = `${fieldId}-error`;
    wrap.append(error);

    const min = displayValue(param.min, units);
    const max = displayValue(param.max, units);
    const step = units === 'in' ? 0.01 : param.step;
    [slider, number].forEach((input) => {
      input.min = String(min);
      input.max = String(max);
      input.step = String(step);
    });
    if (described.length) number.setAttribute('aria-describedby', described.join(' '));

    function showError(message) {
      error.textContent = message;
      if (message) {
        number.setAttribute('aria-invalid', 'true');
        number.setAttribute('aria-describedby', [...described, error.id].join(' '));
      } else {
        number.removeAttribute('aria-invalid');
        if (described.length) number.setAttribute('aria-describedby', described.join(' '));
        else number.removeAttribute('aria-describedby');
      }
    }

    function commit(display) {
      const mm = units === 'in' ? display * MM_PER_INCH : display;
      ctx.set(param.id, Math.round(mm * 100) / 100, field);
    }

    function check() {
      const raw = number.value.trim();
      const value = Number(raw);
      if (raw === '' || !Number.isFinite(value)) {
        showError(`${param.label} needs a number. ${param.fix_hint || ''}`.trim());
        ctx.invalid(param.id, true);
        return false;
      }
      if (value < min - 1e-9 || value > max + 1e-9) {
        showError(rangeMessage(param, units));
        ctx.invalid(param.id, true);
        return false;
      }
      showError('');
      ctx.invalid(param.id, false);
      return true;
    }

    slider.addEventListener('input', () => {
      number.value = slider.value;
      showError('');
      ctx.invalid(param.id, false);
      commit(Number(slider.value));
    });
    number.addEventListener('input', () => {
      if (check()) {
        slider.value = number.value;
        commit(Number(number.value));
      }
    });

    const field = {
      id: param.id,
      el: wrap,
      update() {
        const value = displayValue(ctx.value(param.id), units);
        number.value = String(value);
        slider.value = String(value);
        showError('');
      },
      validate: check,
      focus() { number.focus(); },
    };
    field.update();
    return field;
  }

  // ---------------------------------------------------------------
  // Design wizard: one step per screen, progress 1 to 4.
  // Without script every step shows in order, so nothing is lost.
  // ---------------------------------------------------------------
  function initWizard(wizard) {
    const steps = Array.from(wizard.querySelectorAll('[data-step]'));
    const progress = Array.from(wizard.querySelectorAll('[data-progress-step]'));
    const status = wizard.querySelector('#wizard-status');
    const form = wizard.querySelector('#describe-form');
    const description = wizard.querySelector('#description');
    const error = wizard.querySelector('#describe-error');
    const measureFields = wizard.querySelector('#measure-fields');
    const adjustFields = wizard.querySelector('#adjust-fields');
    const measureError = wizard.querySelector('#measure-error');
    const generateButton = wizard.querySelector('[data-wizard-generate]');
    const checksBox = wizard.querySelector('#checks');
    const previewStatus = wizard.querySelector('#preview-status');
    const sizeLine = wizard.querySelector('[data-size-line]');
    const summary = wizard.querySelector('#design-summary');
    const suggestBox = wizard.querySelector('[data-suggest-box]');
    const suggestResult = wizard.querySelector('[data-suggest-result]');
    const stage = wizard.querySelector('#viewer-stage');
    const placeholder = wizard.querySelector('[data-viewer-placeholder]');
    const viewerMessage = wizard.querySelector('[data-viewer-message]');

    const savedUnits = storage.get(UNITS_KEY);
    const state = {
      step: 0,
      device: null,
      spec: null,
      params: {},
      invalid: new Set(),
      units: savedUnits === 'in' ? 'in' : 'mm',
      fields: [],
      result: null,
      requestId: 0,
      viewer: null,
      viewerReady: null,
      presetParams: null,
      regenTimer: null,
    };

    const ctx = {
      value: (id) => state.params[id],
      units: () => state.units,
      invalid(id, isInvalid) {
        if (isInvalid) state.invalid.add(id);
        else state.invalid.delete(id);
      },
      set(id, value, source) {
        state.params[id] = value;
        state.invalid.delete(id);
        state.fields.forEach((f) => { if (f.id === id && f !== source) f.update(); });
        if (state.step === 2) scheduleRegenerate();
      },
    };

    function showStep(index, { focus = true } = {}) {
      state.step = index;
      steps.forEach((step, i) => { step.hidden = i !== index; });
      progress.forEach((item, i) => {
        const done = i < index;
        if (i === index) item.setAttribute('aria-current', 'step');
        else item.removeAttribute('aria-current');
        item.classList.toggle('is-done', done);
        const doneLabel = item.querySelector('[data-progress-done]');
        if (doneLabel) doneLabel.textContent = done ? ', done' : '';
      });

      const label = progress[index].querySelector('.progress__label').textContent;
      status.textContent = `Step ${index + 1} of ${steps.length}: ${label}`;

      if (focus) {
        const title = steps[index].querySelector('.wizard-step__title');
        title.focus({ preventScroll: true });
        wizard.scrollIntoView({ block: 'start' });
      }
    }

    function setError(message, field) {
      error.replaceChildren();
      if (description) {
        description.removeAttribute('aria-invalid');
        description.setAttribute('aria-describedby', 'description-help');
      }
      if (!message) return;

      const mark = document.createElement('span');
      mark.className = 'form-error__mark';
      mark.setAttribute('aria-hidden', 'true');
      mark.textContent = '✕';
      const text = document.createElement('span');
      text.textContent = message;
      error.append(mark, text);

      if (field === description) {
        description.setAttribute('aria-invalid', 'true');
        description.setAttribute('aria-describedby', 'description-help describe-error');
      }
      if (field) field.focus();
    }

    function setDevice(input) {
      if (state.device !== input.value) {
        state.device = input.value;
        state.spec = null;
        state.result = null;
      }
      wizard.querySelectorAll('[data-device-name]').forEach((el) => {
        el.textContent = input.dataset.name;
      });
    }

    // -- Step 2: fields built from the device spec ------------------
    function renderFields() {
      const spec = state.spec;
      state.fields = [];
      const groups = [
        { title: 'Your measurements', params: spec.params.filter((p) => p.fit_critical && p.id !== 'clearance') },
        { title: 'Size and comfort', params: spec.params.filter((p) => !p.fit_critical) },
        { title: 'Print fit', params: spec.params.filter((p) => p.id === 'clearance') },
      ].filter((g) => g.params.length);

      const sections = groups.map((group) => {
        const section = document.createElement('section');
        section.className = 'params__group';
        const heading = document.createElement('h3');
        heading.textContent = group.title;
        section.append(heading);
        group.params.forEach((param) => {
          const field = createField(param, 'm', ctx);
          state.fields.push(field);
          section.append(field.el);
        });
        return section;
      });
      measureFields.replaceChildren(...sections);

      const compact = groups.flatMap((g) => g.params).map((param) => {
        const field = createField(param, 'a', ctx, { compact: true });
        state.fields.push(field);
        return field.el;
      });
      adjustFields.replaceChildren(...compact);
      suggestBox.hidden = !loadProfile();
      suggestResult.replaceChildren();
    }

    function showLoadError() {
      const box = document.createElement('div');
      box.className = 'notice';
      box.setAttribute('role', 'alert');
      const title = document.createElement('p');
      title.innerHTML = "<strong>The design engine isn't responding.</strong>";
      const body = document.createElement('p');
      body.textContent = 'Make sure the PrintAble server is running (see the README), then try again.';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'btn btn--secondary';
      retry.textContent = 'Try again';
      retry.addEventListener('click', () => prepareDevice());
      box.append(title, body, retry);
      measureFields.replaceChildren(box);
    }

    async function prepareDevice() {
      if (state.spec && state.spec.id === state.device && !state.presetParams) return;
      measureFields.innerHTML = '<p class="notice" role="status">Loading the measurements…</p>';
      try {
        const data = await loadDevices();
        const spec = data.devices.find((d) => d.id === state.device);
        if (!spec) throw new Error(`Unknown device ${state.device}`);
        state.spec = spec;
        state.params = Object.fromEntries(spec.params.map((p) => [p.id, p.default]));
        if (state.presetParams) Object.assign(state.params, state.presetParams);
        state.presetParams = null;
        state.invalid.clear();
        renderFields();
      } catch {
        showLoadError();
      }
    }

    function setMeasureError(message) {
      measureError.replaceChildren();
      if (!message) return;
      const mark = document.createElement('span');
      mark.className = 'form-error__mark';
      mark.setAttribute('aria-hidden', 'true');
      mark.textContent = '✕';
      const text = document.createElement('span');
      text.textContent = message;
      measureError.append(mark, text);
    }

    // Units: millimetres or inches, shown in every field
    wizard.querySelectorAll('input[name="units"]').forEach((input) => {
      input.checked = input.value === state.units;
      input.addEventListener('change', () => {
        state.units = input.value;
        storage.set(UNITS_KEY, input.value);
        if (state.spec) renderFields();
        renderSummary();
      });
    });

    // Profile suggestions: fixed rules on the server, comfort sizes only.
    // Only the grip, hand and checkbox answers are sent, never the free text.
    let undoParams = null;
    wizard.querySelector('[data-suggest-apply]').addEventListener('click', async () => {
      const profile = loadProfile();
      if (!profile || !state.spec) return;
      suggestResult.textContent = 'Working out sizes…';
      try {
        const data = await fetchJSON('/api/suggest', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            device: state.device,
            profile: { grip: profile.grip, hand: profile.hand, challenges: profile.challenges },
            params: state.params,
          }),
        });
        if (!data.reasons.length) {
          suggestResult.textContent = 'Your sizes already suit your profile, so nothing changed.';
          return;
        }
        undoParams = { ...state.params };
        Object.entries(data.params).forEach(([id, value]) => ctx.set(id, value, null));
        const intro = document.createElement('p');
        intro.innerHTML = '<strong>Sizes changed from your profile:</strong>';
        const list = document.createElement('ul');
        list.className = 'checklist';
        data.reasons.forEach((r) => {
          const item = document.createElement('li');
          const param = state.spec.params.find((p) => p.id === r.id);
          const show = (v) => (param.kind === 'length'
            ? `${displayValue(v, state.units)} ${state.units}`
            : (param.choices.find((c) => c.value === v) || {}).label);
          item.textContent = `${r.label}: ${show(r.from)} to ${show(r.to)}. ${r.reason}`;
          list.append(item);
        });
        const undo = document.createElement('button');
        undo.type = 'button';
        undo.className = 'btn btn--secondary';
        undo.textContent = 'Undo these changes';
        undo.addEventListener('click', () => {
          if (!undoParams) return;
          Object.entries(undoParams).forEach(([id, value]) => ctx.set(id, value, null));
          undoParams = null;
          suggestResult.textContent = 'Changes undone.';
        });
        suggestResult.replaceChildren(intro, list, undo);
      } catch {
        suggestResult.textContent = "Suggestions aren't available right now. You can still set every size yourself.";
      }
    });

    generateButton.addEventListener('click', () => {
      if (!state.spec) return;
      const fields = state.fields.filter((f) => measureFields.contains(f.el));
      const bad = fields.filter((f) => !f.validate());
      if (bad.length) {
        setMeasureError(`${plural(bad.length, 'measurement')} need${bad.length === 1 ? 's' : ''} fixing first. Each one says what to change.`);
        bad[0].focus();
        return;
      }
      setMeasureError('');
      showStep(2);
      regenerate();
    });

    // -- Step 3: viewer, checks and download ------------------------
    function ensureViewer() {
      if (!state.viewerReady) {
        state.viewerReady = loadViewer()
          .then((mod) => {
            state.viewer = new mod.PlateViewer(stage, { plateSize: 200 });
            placeholder.hidden = true;
            watchTheme(() => state.viewer.applyTheme());
            return state.viewer;
          })
          .catch(() => {
            viewerMessage.textContent = "The 3D preview couldn't load. Your checks and download still work.";
            return null;
          });
      }
      return state.viewerReady;
    }

    function scheduleRegenerate() {
      clearTimeout(state.regenTimer);
      state.regenTimer = setTimeout(() => {
        if (state.invalid.size) {
          previewStatus.textContent = 'Fix the highlighted size to update the preview.';
          return;
        }
        regenerate();
      }, 500);
    }

    function updateDownloads() {
      const ok = Boolean(state.result && state.result.ok && state.result.stl_base64);
      wizard.querySelectorAll('[data-download]').forEach((button) => {
        button.setAttribute('aria-disabled', ok ? 'false' : 'true');
      });
      wizard.querySelectorAll('[data-download-reason]').forEach((reason) => {
        if (ok) reason.textContent = `Ready: ${state.result.filename}`;
        else if (state.result) reason.textContent = 'Download is blocked until the failed checks are fixed.';
        else reason.textContent = 'Download unlocks once your tool is generated and passes every blocking check.';
      });
    }

    function renderSummary() {
      if (!summary || !state.spec) return;
      const rows = state.spec.params.map((param) => {
        const value = state.params[param.id];
        const shown = param.kind === 'length'
          ? `${displayValue(value, state.units)} ${state.units}`
          : (param.choices.find((c) => c.value === value) || {}).label;
        const row = document.createElement('div');
        const dt = document.createElement('dt');
        dt.textContent = param.label;
        const dd = document.createElement('dd');
        dd.textContent = shown;
        row.append(dt, dd);
        return row;
      });
      summary.replaceChildren(...rows);
    }

    async function regenerate() {
      const requestId = ++state.requestId;
      ensureViewer();
      previewStatus.textContent = 'Updating your design…';
      wizard.classList.add('is-regenerating');
      try {
        const result = await generateDesign(state.device, state.params);
        if (requestId !== state.requestId) return; // a newer change is on its way
        state.result = result;
        renderChecks(checksBox, result.checks);
        updateDownloads();
        renderSummary();
        if (result.size_mm) {
          const [x, y, z] = result.size_mm;
          sizeLine.textContent = state.units === 'in'
            ? `Size: ${displayValue(x, 'in')} × ${displayValue(y, 'in')} × ${displayValue(z, 'in')} in.`
            : `Size: ${x} × ${y} × ${z} mm.`;
        }
        if (result.stl_base64) {
          previewStatus.textContent = 'Preview updated.';
          const viewer = await ensureViewer();
          if (viewer && requestId === state.requestId) {
            viewer.load(base64ToBytes(result.stl_base64).buffer, `your ${state.spec.name.toLowerCase()}`);
          }
        } else {
          previewStatus.textContent = 'This design has a problem, so the preview shows your last working version. See the checks.';
        }
      } catch {
        if (requestId !== state.requestId) return;
        previewStatus.textContent = "The design engine isn't responding. Make sure the PrintAble server is running, then change a size to try again.";
      } finally {
        if (requestId === state.requestId) wizard.classList.remove('is-regenerating');
      }
    }

    wizard.querySelectorAll('[data-view]').forEach((button) => {
      button.addEventListener('click', async () => {
        const viewer = await ensureViewer();
        if (!viewer) return;
        const action = button.dataset.view;
        if (action === 'left') viewer.turn(-20);
        else if (action === 'right') viewer.turn(20);
        else if (action === 'in') viewer.zoom(0.8);
        else if (action === 'out') viewer.zoom(1.25);
        else viewer.resetView();
      });
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const chosen = form.querySelector('input[name="device"]:checked');
      const text = description.value.trim();

      if (chosen) {
        setError('');
        setDevice(chosen);
        showStep(1);
        prepareDevice();
        return;
      }

      if (text) {
        // Build step 6 sends { description: text, profile: profileForAI() } to POST /api/interpret.
        setError(
          "Describing a difficulty isn't connected yet. Choose a tool to keep going.",
          form.querySelector('input[name="device"]'),
        );
        return;
      }

      setError("Describe what's hard, or choose a tool to continue.", description);
    });

    form.addEventListener('change', (event) => {
      if (event.target.name === 'device') setError('');
    });

    wizard.addEventListener('click', (event) => {
      const button = event.target.closest('button');
      if (!button) return;

      if (button.hasAttribute('data-wizard-next') && state.step < steps.length - 1) {
        showStep(state.step + 1);
      } else if (button.hasAttribute('data-wizard-back') && state.step > 0) {
        showStep(state.step - 1);
      } else if (button.hasAttribute('data-download')) {
        if (button.getAttribute('aria-disabled') === 'true') {
          const reason = document.getElementById(button.getAttribute('aria-describedby'));
          if (reason) status.textContent = reason.textContent;
        } else {
          downloadSTL(state.result);
          status.textContent = `Downloading ${state.result.filename}.`;
        }
      }
    });

    // Home links arrive as design.html?device=<id>; Library "Customize" as ?preset=<id>.
    const query = new URLSearchParams(window.location.search);
    const selectDevice = (id) => {
      const match = Array.from(form.querySelectorAll('input[name="device"]')).find((input) => input.value === id);
      if (match) {
        match.checked = true;
        setDevice(match);
      }
      return match;
    };

    showStep(0, { focus: false });

    if (query.get('preset')) {
      fetchJSON('/api/library')
        .then((data) => {
          const preset = data.presets.find((p) => p.id === query.get('preset'));
          if (!preset || !selectDevice(preset.device)) return;
          state.presetParams = preset.params;
          showStep(1, { focus: false });
          prepareDevice();
          status.textContent = `Customizing the preset: ${preset.name}.`;
        })
        .catch(() => {});
    } else if (query.get('device')) {
      selectDevice(query.get('device'));
    }
  }

  // ---------------------------------------------------------------
  // AI helper chat. Until the AI is connected (build steps 6 and 7,
  // POST /api/chat with { messages, profile: profileForAI() }), each
  // message gets a reply that points to the five tools.
  // ---------------------------------------------------------------
  function initHelper(helper) {
    const chat = helper.querySelector('#chat');
    const form = helper.querySelector('#chat-form');
    const input = helper.querySelector('#chat-input');
    const error = helper.querySelector('#chat-error');
    const offlineReply = helper.querySelector('#helper-offline-reply');

    function addMessage(text) {
      const item = document.createElement('li');
      item.className = 'chat__msg chat__msg--you';
      const who = document.createElement('p');
      who.className = 'chat__who';
      who.textContent = 'You';
      const body = document.createElement('p');
      body.textContent = text;
      item.append(who, body);
      chat.append(item);
    }

    function send() {
      const text = input.value.trim();
      error.replaceChildren();
      input.removeAttribute('aria-invalid');
      if (!text) {
        error.textContent = 'Type or speak a message first.';
        input.setAttribute('aria-invalid', 'true');
        input.focus();
        return;
      }
      addMessage(text);
      chat.append(offlineReply.content.cloneNode(true));
      input.value = '';
      chat.lastElementChild.scrollIntoView({ block: 'nearest' });
    }

    form.addEventListener('submit', (event) => {
      event.preventDefault();
      send();
    });

    // Enter sends; Shift and Enter makes a new line.
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        send();
      }
    });

    helper.querySelectorAll('[data-suggest]').forEach((chip) => {
      chip.addEventListener('click', () => {
        input.value = chip.textContent.trim();
        input.focus();
      });
    });
  }

  // ---------------------------------------------------------------
  // Library: presets from GET /api/library, each built by the same
  // engine as the wizard, with a rendered thumbnail and a download.
  // ---------------------------------------------------------------
  async function initLibrary(grid) {
    let devices;
    let presets;
    try {
      [devices, presets] = await Promise.all([loadDevices(), fetchJSON('/api/library')]);
    } catch {
      grid.innerHTML = '<div class="notice" role="alert"><p><strong>The design engine isn’t responding.</strong></p>'
        + '<p>Make sure the PrintAble server is running (see the README), then reload this page.</p></div>';
      return;
    }
    const specs = Object.fromEntries(devices.devices.map((d) => [d.id, d]));
    const results = new Map();

    const cards = presets.presets.map((preset) => {
      const spec = specs[preset.device];
      const card = document.createElement('article');
      card.className = 'preset';
      card.setAttribute('aria-labelledby', `preset-${preset.id}`);

      const thumb = document.createElement('div');
      thumb.className = 'preset__thumb';
      thumb.innerHTML = '<p class="muted">Loading preview…</p>';

      const body = document.createElement('div');
      body.className = 'preset__body';
      const device = document.createElement('p');
      device.className = 'preset__device';
      device.textContent = preset.device_name;
      const name = document.createElement('h2');
      name.className = 'preset__name';
      name.id = `preset-${preset.id}`;
      name.textContent = preset.name;
      const use = document.createElement('p');
      use.textContent = preset.use_case;

      const dims = document.createElement('dl');
      dims.className = 'summary preset__dims';
      spec.params.filter((p) => p.kind === 'length' && p.id !== 'clearance' && p.id !== 'edge_radius')
        .slice(0, 4)
        .forEach((p) => {
          const row = document.createElement('div');
          const dt = document.createElement('dt');
          dt.textContent = p.label;
          const dd = document.createElement('dd');
          dd.textContent = `${preset.params[p.id]} mm`;
          row.append(dt, dd);
          dims.append(row);
        });

      const note = document.createElement('p');
      note.className = 'muted';
      note.textContent = preset.verified
        ? 'Sizes checked against real objects.'
        : 'Starting sizes, not yet checked against real objects. Measure yours before printing.';

      const actions = document.createElement('div');
      actions.className = 'actions';
      const customize = document.createElement('a');
      customize.className = 'btn btn--secondary';
      customize.href = `design.html?preset=${encodeURIComponent(preset.id)}`;
      customize.textContent = 'Customize';
      const download = document.createElement('button');
      download.type = 'button';
      download.className = 'btn btn--secondary';
      download.textContent = 'Download print file';
      const status = document.createElement('p');
      status.className = 'preset__status';
      status.setAttribute('aria-live', 'polite');
      download.addEventListener('click', async () => {
        status.textContent = 'Preparing the file…';
        try {
          const result = results.get(preset.id) || await generateDesign(preset.device, preset.params);
          results.set(preset.id, result);
          if (!result.ok) {
            status.textContent = 'This preset didn’t pass its checks, so it can’t be downloaded.';
            return;
          }
          downloadSTL(result);
          status.textContent = `Downloading ${result.filename}.`;
        } catch {
          status.textContent = 'The design engine isn’t responding. Try again in a moment.';
        }
      });
      actions.append(customize, download);

      body.append(device, name, use, dims, note, actions, status);
      card.append(thumb, body);
      return { card, thumb, preset };
    });
    grid.replaceChildren(...cards.map((c) => c.card));

    // Thumbnails one at a time, so the engine and the browser aren't flooded
    let viewer = null;
    try {
      viewer = await loadViewer();
    } catch {
      viewer = null;
    }
    for (const { thumb, preset } of cards) {
      try {
        const result = await generateDesign(preset.device, preset.params);
        results.set(preset.id, result);
        if (!viewer || !result.stl_base64) throw new Error('no preview');
        const img = document.createElement('img');
        img.src = viewer.renderThumbnail(base64ToBytes(result.stl_base64).buffer);
        const [x, y, z] = result.size_mm;
        img.alt = `3D preview of the ${preset.name.toLowerCase()}, ${x} by ${y} by ${z} millimeters.`;
        thumb.replaceChildren(img);
      } catch {
        thumb.innerHTML = '<p class="muted">Preview unavailable.</p>';
      }
    }
  }

  // Say whether the AI will read the saved profile (design wizard and AI helper).
  function initProfileNote(note) {
    if (profileForAI()) {
      note.innerHTML = 'Your saved profile will be shared with the AI to tailor its suggestions. <a href="settings.html#profile">Change this in Settings</a>.';
    } else if (loadProfile()) {
      note.innerHTML = 'You have a saved profile, but the AI won’t read it. <a href="settings.html#profile">Change this in Settings</a>.';
    }
  }

  // ---------------------------------------------------------------
  // Voice typing: a "Voice" button under every text box, using
  // the browser's own speech recognition. Where the browser has none
  // (Firefox, for example), no button appears and typing works as usual.
  // ---------------------------------------------------------------
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let stopActiveVoice = null; // only one box listens at a time

  const VOICE_ERRORS = {
    'not-allowed': 'Microphone access is blocked. Allow the microphone for this site in your browser settings, then try again.',
    'service-not-allowed': 'Microphone access is blocked. Allow the microphone for this site in your browser settings, then try again.',
    'no-speech': "We didn't hear anything. Press Voice and try again.",
    'audio-capture': 'No microphone was found. Check that one is connected, then try again.',
    network: 'Voice typing needs an internet connection in this browser.',
    'language-not-supported': "Voice typing doesn't support your language in this browser.",
  };

  function joinText(before, spoken) {
    let words = spoken.replace(/\s+/g, ' ').trim();
    if (!words) return before;
    // Speech arrives in lower case; start a new sentence with a capital.
    if (!before || /[.!?]$/.test(before)) words = words.charAt(0).toUpperCase() + words.slice(1);
    return before ? `${before} ${words}` : words;
  }

  const MIC_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1"/><path d="M12 18v4"/><path d="M8 22h8"/></svg>';
  const STOP_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect class="voice__stop" x="6" y="6" width="12" height="12" rx="1"/></svg>';

  function initVoiceTyping(field) {
    const name = field.labels && field.labels[0] ? field.labels[0].textContent.trim() : 'this box';

    const wrap = document.createElement('div');
    wrap.className = 'voice';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'voice__button';
    const buttonText = document.createElement('span');
    const buttonContext = document.createElement('span');
    buttonContext.className = 'visually-hidden';
    const buttonIcon = document.createElement('span');
    buttonIcon.className = 'voice__icon';
    button.append(buttonText, buttonContext, buttonIcon);
    const status = document.createElement('p');
    status.className = 'voice__status';
    status.setAttribute('aria-live', 'polite');
    wrap.append(button, status);
    field.insertAdjacentElement('afterend', wrap);

    let recognition = null;

    function setListening(on) {
      button.classList.toggle('is-listening', on);
      buttonText.textContent = on ? 'Stop' : 'Voice';
      buttonContext.textContent = on ? ` voice typing for: ${name}` : ` typing for: ${name}`;
      buttonIcon.innerHTML = on ? STOP_ICON : MIC_ICON;
    }

    setListening(false);

    button.addEventListener('click', () => {
      if (recognition) {
        recognition.stop();
        return;
      }
      if (stopActiveVoice) stopActiveVoice();

      const before = field.value.trimEnd();
      let heard = '';
      let failed = false;

      recognition = new SpeechRecognition();
      recognition.lang = navigator.language || 'en-US';
      recognition.continuous = true;
      recognition.interimResults = true;

      recognition.onstart = () => {
        setListening(true);
        status.textContent = "Listening. Your browser's speech service is turning what you say into text. Press Stop when you're done.";
      };

      // Show words as they arrive; only finished phrases are kept.
      recognition.onresult = (event) => {
        let pending = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const result = event.results[i];
          if (result.isFinal) heard += ` ${result[0].transcript}`;
          else pending += ` ${result[0].transcript}`;
        }
        field.value = joinText(before, heard + pending);
        field.dispatchEvent(new Event('input', { bubbles: true }));
      };

      recognition.onerror = (event) => {
        if (event.error === 'aborted') return;
        failed = true;
        status.textContent = VOICE_ERRORS[event.error] || 'Voice typing stopped. Please try again.';
      };

      recognition.onend = () => {
        field.value = joinText(before, heard);
        field.dispatchEvent(new Event('input', { bubbles: true }));
        recognition = null;
        stopActiveVoice = null;
        setListening(false);
        if (!failed) {
          status.textContent = heard.trim() ? 'Added what you said. Check it and edit anything that came out wrong.' : '';
        }
      };

      stopActiveVoice = () => { if (recognition) recognition.stop(); };

      try {
        recognition.start();
      } catch {
        recognition = null;
        stopActiveVoice = null;
        status.textContent = "Voice typing couldn't start. Please try again.";
      }
    });
  }

  if (SpeechRecognition) {
    document.querySelectorAll('textarea, input.input[type="text"]').forEach(initVoiceTyping);
  }

  const themeChoice = document.querySelector('[data-theme-choice]');
  if (themeChoice) initThemeChoice(themeChoice);

  const profileForm = document.querySelector('#profile-form');
  if (profileForm) initProfileForm(profileForm);

  const wizard = document.querySelector('[data-wizard]');
  if (wizard) initWizard(wizard);

  const helper = document.querySelector('[data-helper]');
  if (helper) initHelper(helper);

  const library = document.querySelector('[data-library]');
  if (library) initLibrary(library);

  document.querySelectorAll('[data-profile-note]').forEach(initProfileNote);
})();
