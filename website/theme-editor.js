/* Pass 132b: schema-driven theme editor for Settings > Appearance.
   Every role, group, page and choice comes from the server schema in GET /api/themes.
   Theme checks use /api/themes/validate (the old /api/themes/preview alias stays on the server).
   Preview values come back from the server check and are applied with CSSOM, never as raw CSS text. */

function themeNote(text, isError = false) {
  const n = document.getElementById('theme-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'settings-note' + (isError ? ' is-error' : '');
}

function themeUploadNote(text, isError = false) {
  const n = document.getElementById('theme-upload-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'settings-note' + (isError ? ' is-error' : '');
}

function themeClone(value) {
  return JSON.parse(JSON.stringify(value));
}

async function themeApi(path, body, method = 'POST') {
  const opts = { method: method, headers: {} };
  if (method !== 'GET') {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body || {});
  }
  const resp = await fetch(path, opts);
  let data = null;
  try { data = await resp.json(); } catch (e) { data = null; }
  if (!resp.ok || (data && data.ok === false)) {
    const errs = (data && data.errors) || [];
    const msg = (data && (data.error || (errs[0] && errs[0].message))) || ('The request failed (' + resp.status + ').');
    const err = new Error(msg);
    err.data = data;
    err.status = resp.status;
    throw err;
  }
  return data;
}

async function themeValidateDraft(draft) {
  try {
    const resp = await fetch('/api/themes/validate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ theme: draft })
    });
    let data = null;
    try { data = await resp.json(); } catch (e) { data = null; }
    if (data && typeof data === 'object') return data;
    return { ok: false, errors: [{ message: 'The theme check did not answer.' }] };
  } catch (e) {
    return { ok: false, errors: [{ message: e.message || 'The theme check failed.' }] };
  }
}

const THEME_COLOR_RE = /^(#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?|rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(\s*,\s*(0|1|0?\.\d{1,3}))?\s*\))$/;
const THEME_LEN_RE = /^\d{1,4}(\.\d{1,2})?(px|rem)$/;
const THEME_ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;

function themePreviewCssValue(role, value, clean, schema) {
  const t = role.type;
  if (t === 'color') return (typeof value === 'string' && THEME_COLOR_RE.test(value)) ? value : null;
  if (t === 'length') return (typeof value === 'string' && THEME_LEN_RE.test(value)) ? value : null;
  if (t === 'number' || t === 'weight' || t === 'int') {
    return (typeof value === 'number' && Number.isFinite(value)) ? String(value) : null;
  }
  if (t === 'enum') {
    const choices = Array.isArray(role.choices) ? role.choices : [];
    if (typeof value !== 'string' || choices.indexOf(value) < 0) return null;
    if (String(role.name).indexOf('shadow.') === 0) {
      const shadows = (schema && schema.shadow_values) || {};
      return (typeof shadows[value] === 'string') ? shadows[value] : 'none';
    }
    return value;
  }
  if (t === 'font') {
    const stacks = (schema && schema.font_stacks) || {};
    if (typeof value !== 'string') return null;
    if (typeof stacks[value] === 'string') return stacks[value];
    if (THEME_ID_RE.test(value) && clean.assets && clean.assets[value] && clean.assets[value].kind === 'font') {
      return '"BubbaThemeFont-' + value + '", system-ui, sans-serif';
    }
    return null;
  }
  if (t === 'image') {
    if (value === '') return 'none';
    if (typeof value === 'string' && THEME_ID_RE.test(value) && clean.assets && clean.assets[value] && clean.assets[value].kind === 'image') {
      return 'url("/theme-assets/' + clean.id + '/' + value + '")';
    }
    return null;
  }
  return null;
}

function themeImageUrl(value, clean) {
  if (typeof value === 'string' && THEME_ID_RE.test(value) && clean.assets && clean.assets[value] && clean.assets[value].kind === 'image') {
    return 'url("/theme-assets/' + clean.id + '/' + value + '")';
  }
  return 'none';
}

function themePreviewImages(eff, clean, schema) {
  const targets = (schema && schema.image_targets) || {};
  const posRole = ((schema && schema.roles) || []).find((r) => Array.isArray(r.choices) && r.choices.indexOf('center') >= 0);
  const pos = (posRole && ['center', 'top', 'bottom', 'left', 'right'].indexOf(eff[posRole.name]) >= 0) ? eff[posRole.name] : 'center';
  const nodes = {
    wallpaper: document.body,
    header: document.querySelector('.topbar'),
    page: document.querySelector('main'),
    logo: document.querySelector('.brand-mark')
  };
  for (const r of ((schema && schema.roles) || [])) {
    if (r.type !== 'image') continue;
    const t = targets[r.name];
    const node = nodes[t];
    if (!node) continue;
    const css = themeImageUrl(eff[r.name], clean);
    node.style.backgroundImage = css;
    node.style.backgroundPosition = pos;
    if (t === 'wallpaper' || t === 'page' || t === 'header') node.style.backgroundSize = 'cover';
    if (t === 'logo' || t === 'header') node.style.backgroundRepeat = 'no-repeat';
    if (t === 'wallpaper') node.style.backgroundAttachment = 'scroll';
    if (t === 'logo') document.documentElement.classList.toggle('theme-preview-logo', css !== 'none');
  }
}

function themeClearPreviewFaces() {
  for (const face of (state.themePreviewFaces || [])) {
    try { document.fonts.delete(face); } catch (e) { /* optional */ }
  }
  state.themePreviewFaces = [];
}

async function themePreviewFonts(eff, clean, schema) {
  themeClearPreviewFaces();
  const stacks = (schema && schema.font_stacks) || {};
  const ids = [];
  for (const r of ((schema && schema.roles) || [])) {
    if (r.type !== 'font') continue;
    const v = eff[r.name];
    if (typeof v === 'string' && !stacks[v] && THEME_ID_RE.test(v)
        && clean.assets && clean.assets[v] && clean.assets[v].kind === 'font' && ids.indexOf(v) < 0) {
      ids.push(v);
    }
  }
  for (const aid of ids) {
    try {
      if (typeof FontFace === 'undefined') continue;
      const face = new FontFace('BubbaThemeFont-' + aid, 'url("/theme-assets/' + clean.id + '/' + aid + '")');
      await face.load();
      document.fonts.add(face);
      state.themePreviewFaces.push(face);
    } catch (e) { /* the font stays in the list even if the browser cannot draw it */ }
  }
}

function themeApplyPreview(clean) {
  const schema = state.themeSchema;
  if (!schema || !clean || !clean.modes) return;
  const mode = state.themeMode;
  const eff = Object.assign({}, clean.modes[mode] || {});
  // Pass 142b: a page override is previewed only while that page (or this
  // Settings editor) is the visible page. Otherwise the preview values would
  // leak to every other tab until the page is reloaded.
  const shownPage = (typeof themePageName === 'function') ? themePageName() : 'settings';
  const showPage = state.themePage && (shownPage === state.themePage || (shownPage === 'settings' && themeIsDirty()));
  if (showPage) {
    const cfg = (clean.pages || {})[state.themePage] || {};
    Object.assign(eff, cfg[mode] || {});
  }
  const root = document.documentElement;
  state.themePreviewVars = state.themePreviewVars || [];
  for (const r of schema.roles) {
    const cssVal = themePreviewCssValue(r, eff[r.name], clean, schema);
    if (cssVal !== null) {
      root.style.setProperty(r.css, cssVal);
      if (state.themePreviewVars.indexOf(r.css) < 0) state.themePreviewVars.push(r.css);
    }
  }
  root.setAttribute('data-theme', mode);
  themePreviewImages(eff, clean, schema);
  themePreviewFonts(eff, clean, schema);
}

function themeClearPreview() {
  if (state.themePreviewTimer) { clearTimeout(state.themePreviewTimer); state.themePreviewTimer = null; }
  const root = document.documentElement;
  for (const v of (state.themePreviewVars || [])) root.style.removeProperty(v);
  state.themePreviewVars = [];
  for (const node of [document.body, document.querySelector('.topbar'), document.querySelector('main'), document.querySelector('.brand-mark')]) {
    if (!node || !node.style) continue;
    node.style.backgroundImage = '';
    node.style.backgroundPosition = '';
    node.style.backgroundSize = '';
    node.style.backgroundRepeat = '';
    node.style.backgroundAttachment = '';
  }
  root.classList.remove('theme-preview-logo');
  themeClearPreviewFaces();
  try { applyTheme(themeChoice()); } catch (e) { /* optional */ }
  try { applyThemePage(); } catch (e) { /* optional */ }
}

function renderThemePreview(theme) {
  const box = document.getElementById('theme-preview');
  if (!box) return;
  box.textContent = '';
  if (!theme) { box.hidden = true; return; }
  box.hidden = false;
  const pageName = state.themePage ? ('page "' + state.themePage + '"') : 'all pages';
  box.append(el('p', { class: 'theme-preview-title' },
    'Live preview: ' + theme.name + ' · ' + state.themeMode + ' mode · ' + pageName +
    '. The page updates before you save. Press Save to keep it, or Revert.'));
}

function themeContrastRow(entry, kindClass, prefix) {
  const row = el('div', { class: 'theme-contrast-row ' + kindClass });
  const sw = el('span', { class: 'theme-swatch' });
  if (typeof entry.foreground === 'string' && THEME_COLOR_RE.test(entry.foreground)) sw.style.background = entry.foreground;
  const text = prefix + (entry.mode ? (entry.mode + ': ') : '') +
    (entry.role_label || entry.role || '') + ' ' + (entry.foreground || '') +
    ' on ' + (entry.on_label || entry.on || '') + ' ' + (entry.background || '') +
    ' is ' + entry.ratio + ':1; needs ' + entry.required + ':1.';
  row.append(sw, el('span', {}, text));
  return row;
}

function renderThemeContrast(result) {
  const box = document.getElementById('theme-contrast');
  if (!box) return;
  box.textContent = '';
  box.append(el('h4', {}, 'Contrast check'));
  if (!result) {
    box.append(el('p', { class: 'theme-contrast-note' }, 'Change a role to check contrast.'));
    return;
  }
  const errs = Array.isArray(result.errors) ? result.errors : [];
  const warns = (Array.isArray(result.warnings) ? result.warnings : []).filter((w) => w && w.code === 'contrast');
  const contrastErrs = errs.filter((e) => e && e.code === 'contrast');
  const otherErrs = errs.filter((e) => !e || e.code !== 'contrast');
  const pairs = result.contrast && typeof result.contrast === 'object' ? Object.keys(result.contrast).length : 0;
  if (contrastErrs.length === 0) {
    box.append(el('p', { class: 'theme-contrast-ok' },
      'No blocking contrast problems' + (pairs ? (' across ' + pairs + ' checked pairs') : '') +
      '. Text needs 4.5:1 and interface parts need 3:1.'));
  } else {
    box.append(el('p', { class: 'theme-contrast-row is-fail' }, contrastErrs.length + ' contrast pair(s) need a fix before saving.'));
    for (const e of contrastErrs) box.append(themeContrastRow(e, 'is-fail', ''));
  }
  if (warns.length) {
    box.append(el('p', { class: 'theme-contrast-note' }, 'State colour warnings (saving is still allowed):'));
    for (const w of warns) box.append(themeContrastRow(w, 'is-warn', 'Warning only: '));
  }
  if (otherErrs.length) {
    for (const e of otherErrs) {
      box.append(el('div', { class: 'theme-contrast-row is-fail' },
        el('span', {}, 'Cannot save yet: ' + ((e && e.message) || 'the theme has a problem.'))));
    }
  }
}

function renderThemeSelect() {
  const sel = document.getElementById('theme-select');
  if (!sel) return;
  sel.textContent = '';
  for (const t of (state.themeAll || [])) {
    sel.append(el('option', { value: t.id }, (t.name || t.id) + (t.builtin ? ' (built-in)' : '')));
  }
  if (state.themeEditingId) sel.value = state.themeEditingId;
}

function renderThemePages() {
  const sel = document.getElementById('theme-page-select');
  if (!sel) return;
  sel.textContent = '';
  sel.append(el('option', { value: '' }, 'All pages'));
  const pages = (state.themeSchema && state.themeSchema.pages) || [];
  for (const p of pages) {
    const label = String(p).charAt(0).toUpperCase() + String(p).slice(1);
    sel.append(el('option', { value: p }, label + ' page only'));
  }
  sel.value = state.themePage || '';
}

function renderImageRoleOptions() {
  const sel = document.getElementById('theme-image-role');
  if (!sel) return;
  const keep = sel.value;
  sel.textContent = '';
  const roles = (state.themeSchema && state.themeSchema.roles) || [];
  const targets = (state.themeSchema && state.themeSchema.image_targets) || {};
  for (const r of roles) {
    if (r.type !== 'image') continue;
    sel.append(el('option', { value: r.name }, r.label + (targets[r.name] ? '' : '')));
  }
  if (keep) sel.value = keep;
}

function renderThemeList() {
  const box = document.getElementById('theme-list');
  if (!box) return;
  box.textContent = '';
  const cur = themeChoice();
  const builtins = state.themeBuiltins || (state.themeAll || []).filter((t) => t.builtin);
  const users = state.customThemes || (state.themeAll || []).filter((t) => !t.builtin);
  if (!builtins.length && !users.length) {
    box.append(el('p', { class: 'theme-empty' }, 'No themes yet.'));
    return;
  }
  for (const t of builtins) {
    const edit = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Edit');
    const dup = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Duplicate');
    const use = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, cur === ('theme:' + t.id) || cur === t.id ? 'Active' : 'Use');
    edit.addEventListener('click', () => { loadThemeIntoEditor(t.id); });
    dup.addEventListener('click', () => { duplicateTheme(t.id); });
    use.addEventListener('click', async () => {
      await activateUploadedTheme({ id: t.id });
      renderThemeList();
      themeNote('Activated built-in theme ' + t.name + '.');
    });
    box.append(el('div', { class: 'theme-row theme-row-builtin', role: 'listitem' },
      el('strong', {}, t.name || t.id), edit, dup, use,
      el('span', { class: 'theme-row-meta' }, 'Built-in · ' + ((t.pages || []).length ? (t.pages.length + ' page override(s)') : 'all pages'))));
  }
  for (const t of users) {
    const row = el('div', { class: 'theme-row', role: 'listitem' });
    const nameInput = el('input', { type: 'text', class: 'theme-name-input', maxlength: '60', spellcheck: 'false', 'aria-label': 'Theme name' });
    nameInput.value = t.name || '';
    const edit = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Edit');
    const activate = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, cur === 'theme:' + t.id ? 'Active' : 'Activate');
    const rename = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Rename');
    const del = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Delete');
    edit.addEventListener('click', () => { loadThemeIntoEditor(t.id); });
    activate.addEventListener('click', async () => {
      await activateUploadedTheme({ id: t.id });
      renderThemeList();
      themeNote('Activated theme ' + t.name + '.');
      showToast('Theme applied.');
    });
    rename.addEventListener('click', async () => {
      try {
        const res = await themeApi('/api/themes/rename', { id: t.id, name: nameInput.value.trim() });
        state.customThemes = Array.isArray(res.themes) ? res.themes : state.customThemes;
        if (state.themeEditingId === t.id && res.theme) {
          state.themeEditingId = res.theme.id;
          state.themeDraft.name = res.theme.name;
          state.themeSaved.name = res.theme.name;
          renderThemeSelect();
          renderEditorState();
        }
        await themeLoadList();
        renderThemeList();
        themeNote(res.note || 'Theme renamed.');
      } catch (e) { themeNote(e.message || 'Rename failed.', true); }
    });
    del.addEventListener('click', () => {
      cwOpenConfirm({
        title: 'Delete theme ' + (t.name || t.id) + '?',
        text: 'Delete the saved theme "' + (t.name || t.id) + '"? This cannot be undone.',
        okLabel: 'Delete theme',
        onOk: async () => {
          try {
            const active = themeChoice() === 'theme:' + t.id || state.themeActive === t.id;
            const res = await themeApi('/api/themes/delete', { id: t.id });
            state.customThemes = Array.isArray(res.themes) ? res.themes : state.customThemes;
            if (active) {
              try { await themeApplyActive('system'); } catch (e) { applyTheme('system'); }
            }
            await themeLoadList();
            if (state.themeEditingId === t.id) await loadThemeIntoEditor('system');
            else { renderThemeList(); renderThemeSelect(); }
            themeNote(res.note || 'Theme deleted.');
            showToast('Theme deleted.');
          } catch (e) { themeNote(e.message || 'Delete failed.', true); }
        }
      });
    });
    row.append(nameInput, edit, activate, rename, del,
      el('span', { class: 'theme-row-meta' }, (t.basedOn || 'light') + ' base · ' + (t.assets || 0) + ' asset(s) · ' + ((t.pages || []).length ? (t.pages.length + ' page override(s)') : 'all pages')));
    box.append(row);
  }
}

function themeIsBuiltin() {
  return !!(state.themeDraft && state.themeDraft.builtin);
}

function themeIsDirty() {
  try { return JSON.stringify(state.themeDraft) !== JSON.stringify(state.themeSaved); } catch (e) { return false; }
}

function themeRoleScope() {
  const draft = state.themeDraft;
  const mode = state.themeMode;
  const base = (draft.modes && draft.modes[mode]) || {};
  const pcfg = state.themePage && draft.pages ? draft.pages[state.themePage] : null;
  const ov = pcfg && pcfg[mode] && typeof pcfg[mode] === 'object' ? pcfg[mode] : null;
  return { base: base, ov: ov };
}

function themeReadRole(roleName) {
  const sc = themeRoleScope();
  const has = !!(sc.ov && Object.prototype.hasOwnProperty.call(sc.ov, roleName));
  return { value: has ? sc.ov[roleName] : sc.base[roleName], overridden: has, baseValue: sc.base[roleName] };
}

function themePageCfg() {
  state.themeDraft.pages = state.themeDraft.pages || {};
  const page = state.themePage;
  const cur = state.themeDraft.pages[page] || {};
  const cfg = {
    light: (cur.light && typeof cur.light === 'object') ? cur.light : {},
    dark: (cur.dark && typeof cur.dark === 'object') ? cur.dark : {},
    wallpaper: typeof cur.wallpaper === 'string' ? cur.wallpaper : ''
  };
  state.themeDraft.pages[page] = cfg;
  return cfg;
}

function themeCleanPage(page) {
  if (!page || !state.themeDraft || !state.themeDraft.pages) return;
  const cfg = state.themeDraft.pages[page];
  if (!cfg) return;
  const lightEmpty = !cfg.light || typeof cfg.light !== 'object' || Object.keys(cfg.light).length === 0;
  const darkEmpty = !cfg.dark || typeof cfg.dark !== 'object' || Object.keys(cfg.dark).length === 0;
  const wallEmpty = !cfg.wallpaper;
  if (lightEmpty && darkEmpty && wallEmpty) delete state.themeDraft.pages[page];
}

function renderPageWallpaperOptions() {
  const sel = document.getElementById('theme-page-wallpaper');
  const label = document.getElementById('theme-page-wallpaper-label');
  if (!sel) return;
  const show = !!state.themePage && !!state.themeDraft;
  if (label) label.hidden = !show;
  sel.hidden = !show;
  if (!show) return;
  const keep = sel.value;
  sel.textContent = '';
  sel.append(el('option', { value: '' }, 'None'));
  const assets = state.themeDraft.assets || {};
  for (const aid of Object.keys(assets)) {
    if (assets[aid] && assets[aid].kind === 'image') {
      sel.append(el('option', { value: aid }, 'Uploaded image (' + aid + ')'));
    }
  }
  const cur = state.themeDraft.pages && state.themeDraft.pages[state.themePage]
    ? String(state.themeDraft.pages[state.themePage].wallpaper || '') : '';
  if (cur && !assets[cur]) sel.append(el('option', { value: cur }, String(cur)));
  sel.value = cur || (keep && assets[keep] ? keep : '');
  sel.disabled = !!state.themeDraft.builtin;
}

function themeSetPageWallpaper(aid) {
  if (!state.themeDraft || themeIsBuiltin() || !state.themePage) return;
  themePushHistory();
  const cfg = themePageCfg();
  cfg.wallpaper = aid || '';
  themeCleanPage(state.themePage);
  themeAfterDraftChange();
}

function themePushHistory() {
  if (!state.themeDraft) return;
  state.themeHistory = state.themeHistory || [];
  state.themeHistory.push(themeClone(state.themeDraft));
  if (state.themeHistory.length > 50) state.themeHistory.shift();
  state.themeFuture = [];
}

function themeUndo() {
  if (!state.themeDraft || !(state.themeHistory || []).length) return;
  state.themeFuture = state.themeFuture || [];
  state.themeFuture.push(themeClone(state.themeDraft));
  state.themeDraft = state.themeHistory.pop();
  themeAfterDraftChange();
}

function themeRedo() {
  if (!state.themeDraft || !(state.themeFuture || []).length) return;
  state.themeHistory = state.themeHistory || [];
  state.themeHistory.push(themeClone(state.themeDraft));
  state.themeDraft = state.themeFuture.pop();
  themeAfterDraftChange();
}

function themeCommitRole(roleName, value) {
  if (!state.themeDraft || themeIsBuiltin()) return;
  themePushHistory();
  if (state.themePage) {
    const cfg = themePageCfg();
    cfg[state.themeMode][roleName] = value;
  } else {
    state.themeDraft.modes[state.themeMode][roleName] = value;
  }
  themeAfterDraftChange();
}

function themeResetRole(roleName) {
  if (!state.themeDraft || themeIsBuiltin()) return;
  themePushHistory();
  if (state.themePage) {
    const pcfg = state.themeDraft.pages ? state.themeDraft.pages[state.themePage] : null;
    if (pcfg && pcfg[state.themeMode]) delete pcfg[state.themeMode][roleName];
    themeCleanPage(state.themePage);
  } else if (state.themeBasedOn && state.themeBasedOn.modes) {
    state.themeDraft.modes[state.themeMode][roleName] = themeClone(state.themeBasedOn.modes[state.themeMode][roleName]);
  }
  themeAfterDraftChange();
}

function themePlainChoice(value) {
  const words = { none: 'None', subtle: 'Subtle', medium: 'Medium', strong: 'Strong',
    center: 'Center', top: 'Top', bottom: 'Bottom', left: 'Left', right: 'Right',
    sans: 'Sans', serif: 'Serif', mono: 'Mono' };
  return words[value] || String(value);
}

function themeRoleControl(role, current, disabled, onCommit) {
  const box = el('div', { class: 'theme-role-input' });
  const commit = (value) => { if (!disabled) onCommit(value); };
  if (role.type === 'color') {
    const text = el('input', { type: 'text', spellcheck: 'false', autocomplete: 'off', 'aria-label': role.label + ' colour value' });
    text.value = String(current || '');
    if (disabled) text.disabled = true;
    const picker = el('input', { type: 'color', 'aria-label': role.label + ' colour picker' });
    picker.value = /^#[0-9a-fA-F]{6}/.test(String(current || '')) ? String(current).slice(0, 7) : '#000000';
    if (disabled) picker.disabled = true;
    picker.addEventListener('change', () => { text.value = picker.value; commit(picker.value); });
    text.addEventListener('change', () => {
      const v = text.value.trim();
      if (/^#[0-9a-fA-F]{6}/.test(v)) picker.value = v.slice(0, 7);
      commit(v);
    });
    box.append(picker, text);
    return box;
  }
  if (role.type === 'length') {
    const m = /^(\d{1,4}(?:\.\d{1,2})?)(px|rem)$/.exec(String(current || ''));
    const num = el('input', { type: 'number', step: '0.5', min: '0', 'aria-label': role.label + ' number' });
    num.value = m ? m[1] : '0';
    const units = Array.isArray(role.units) && role.units.length ? role.units : ['px', 'rem'];
    const unit = el('select', { 'aria-label': role.label + ' unit' });
    for (const u of units) unit.append(el('option', { value: u }, u));
    unit.value = m ? m[2] : units[0];
    if (disabled) { num.disabled = true; unit.disabled = true; }
    num.addEventListener('change', () => commit(String(num.value).trim() + unit.value));
    unit.addEventListener('change', () => commit(String(num.value).trim() + unit.value));
    box.append(num, unit);
    return box;
  }
  if (role.type === 'weight') {
    const sel = el('select', { 'aria-label': role.label });
    const min = Number(role.min || 100), max = Number(role.max || 900);
    for (let w = min; w <= max; w += 100) sel.append(el('option', { value: String(w) }, String(w)));
    sel.value = String(current);
    if (disabled) sel.disabled = true;
    sel.addEventListener('change', () => commit(Number(sel.value)));
    box.append(sel);
    return box;
  }
  if (role.type === 'number' || role.type === 'int') {
    const attrs = { type: 'number', 'aria-label': role.label };
    attrs.step = role.type === 'int' ? '1' : '0.05';
    if (role.min !== undefined) attrs.min = String(role.min);
    if (role.max !== undefined) attrs.max = String(role.max);
    const num = el('input', attrs);
    num.value = String(current);
    if (disabled) num.disabled = true;
    num.addEventListener('change', () => {
      const raw = String(num.value).trim();
      if (raw === '' || !Number.isFinite(Number(raw))) return;
      commit(role.type === 'int' ? Math.round(Number(raw)) : Number(raw));
    });
    box.append(num);
    return box;
  }
  if (role.type === 'enum') {
    const sel = el('select', { 'aria-label': role.label });
    for (const c of (Array.isArray(role.choices) ? role.choices : [])) sel.append(el('option', { value: c }, themePlainChoice(c)));
    sel.value = String(current);
    if (disabled) sel.disabled = true;
    sel.addEventListener('change', () => commit(sel.value));
    box.append(sel);
    return box;
  }
  if (role.type === 'font') {
    const sel = el('select', { 'aria-label': role.label });
    const choices = Array.isArray(role.choices) ? role.choices.slice() : [];
    for (const aid of Object.keys(state.themeDraft.assets || {})) {
      if (state.themeDraft.assets[aid] && state.themeDraft.assets[aid].kind === 'font') choices.push(aid);
    }
    if (String(current) && choices.indexOf(String(current)) < 0) choices.push(String(current));
    for (const c of choices) {
      const known = c === 'sans' || c === 'serif' || c === 'mono';
      sel.append(el('option', { value: c }, known ? themePlainChoice(c) : ('Uploaded font (' + c + ')')));
    }
    sel.value = String(current);
    if (disabled) sel.disabled = true;
    sel.addEventListener('change', () => commit(sel.value));
    box.append(sel);
    return box;
  }
  if (role.type === 'image') {
    const sel = el('select', { 'aria-label': role.label });
    sel.append(el('option', { value: '' }, 'None'));
    for (const aid of Object.keys(state.themeDraft.assets || {})) {
      if (state.themeDraft.assets[aid] && state.themeDraft.assets[aid].kind === 'image') {
        sel.append(el('option', { value: aid }, 'Uploaded image (' + aid + ')'));
      }
    }
    if (String(current) && !state.themeDraft.assets[String(current)]) sel.append(el('option', { value: String(current) }, String(current)));
    sel.value = String(current || '');
    if (disabled) sel.disabled = true;
    sel.addEventListener('change', () => commit(sel.value));
    box.append(sel);
    return box;
  }
  const raw = el('input', { type: 'text', spellcheck: 'false', 'aria-label': role.label });
  raw.value = String(current || '');
  if (disabled) raw.disabled = true;
  raw.addEventListener('change', () => commit(raw.value.trim()));
  box.append(raw);
  return box;
}

function themeRoleRow(role) {
  const draft = state.themeDraft;
  const read = themeReadRole(role.name);
  const styleMode = draft.builtin ? 'builtin' : 'edit';
  void styleMode;
  const flags = [];
  if (state.themePage && read.overridden) {
    flags.push(read.value !== read.baseValue ? 'Differs from all pages' : 'Same as all pages');
  }
  const based = state.themeBasedOn && state.themeBasedOn.modes && state.themeBasedOn.modes[state.themeMode]
    ? state.themeBasedOn.modes[state.themeMode][role.name] : null;
  if (based !== null && read.value !== based) flags.push('Changed from ' + (draft.basedOn || 'built-in'));
  const row = el('div', {
    class: 'theme-role-row' + ((state.themePage && read.overridden && read.value !== read.baseValue) ? ' is-override' : ''),
    role: 'listitem', dataset: { role: role.name }
  });
  const nameBox = el('div', { class: 'theme-role-name' },
    el('strong', {}, role.label),
    el('span', { class: 'theme-role-key' }, role.name));
  if (flags.length) nameBox.append(el('span', { class: 'theme-role-flag' }, flags.join(' · ')));
  const control = themeRoleControl(role, read.value, !!draft.builtin, (value) => themeCommitRole(role.name, value));
  let reset;
  if (state.themePage) {
    reset = el('button', { type: 'button', class: 'btn btn-ghost btn-xs theme-role-reset', title: 'Remove this page override so the all-pages value applies again' }, 'Clear override');
    reset.disabled = !!draft.builtin || !read.overridden;
  } else {
    reset = el('button', { type: 'button', class: 'btn btn-ghost btn-xs theme-role-reset', title: 'Reset this role to the built-in it is based on' }, 'Reset');
    reset.disabled = !!draft.builtin || based === null || read.value === based;
  }
  reset.addEventListener('click', () => themeResetRole(role.name));
  row.append(nameBox, control, reset);
  return row;
}

function renderRoleList() {
  const box = document.getElementById('theme-role-list');
  if (!box || !state.themeDraft || !state.themeSchema) return;
  box.textContent = '';
  const schema = state.themeSchema;
  const searchEl = document.getElementById('theme-role-search');
  const q = searchEl ? String(searchEl.value || '').trim().toLowerCase() : '';
  const pageRoles = state.themePage ? (schema.page_roles || []) : null;
  const shown = (schema.roles || []).filter((r) => {
    if (pageRoles && pageRoles.indexOf(r.name) < 0) return false;
    if (!q) return true;
    return String(r.label + ' ' + r.name + ' ' + r.group).toLowerCase().indexOf(q) >= 0;
  });
  if (!shown.length) {
    box.append(el('p', { class: 'theme-empty' }, 'No role matches that search on this page.'));
    return;
  }
  for (const group of (schema.groups || [])) {
    const inGroup = shown.filter((r) => r.group === group);
    if (!inGroup.length) continue;
    const wrap = el('div', { class: 'theme-role-group' });
    wrap.append(el('h4', {}, group + ' (' + inGroup.length + ')'));
    for (const r of inGroup) wrap.append(themeRoleRow(r));
    box.append(wrap);
  }
}

function renderEditorState() {
  const line = document.getElementById('theme-editor-state');
  const draft = state.themeDraft;
  const editable = !!draft && !draft.builtin;
  const dirty = !!draft && themeIsDirty();
  const save = document.getElementById('theme-save');
  const revert = document.getElementById('theme-revert');
  const undo = document.getElementById('theme-undo');
  const redo = document.getElementById('theme-redo');
  if (save) save.disabled = !editable || !dirty;
  if (revert) revert.disabled = !editable || !dirty;
  if (undo) undo.disabled = !editable || !(state.themeHistory || []).length;
  if (redo) redo.disabled = !editable || !(state.themeFuture || []).length;
  for (const id of ['theme-upload-font', 'theme-upload-image']) {
    const inp = document.getElementById(id);
    if (inp) inp.disabled = !editable;
  }
  if (line) {
    if (!draft) { line.textContent = 'Reading themes...'; return; }
    const pageName = state.themePage ? ('page "' + state.themePage + '" only') : 'all pages';
    let text = 'Editing "' + draft.name + '" (based on ' + (draft.basedOn || 'light') + ') · ' + state.themeMode +
      ' mode · ' + pageName + ' · ' + (dirty ? 'unsaved changes' : 'no unsaved changes') + '.';
    if (draft.builtin) text += ' Built-in themes are read-only. Press Duplicate to make your own copy.';
    line.textContent = text;
  }
}

function themeAfterDraftChange() {
  renderRoleList();
  renderEditorState();
  renderPageWallpaperOptions();
  renderThemePreview(state.themeDraft);
  themeSchedulePreview();
}

function themeSchedulePreview() {
  if (state.themePreviewTimer) clearTimeout(state.themePreviewTimer);
  state.themePreviewTimer = setTimeout(() => { state.themePreviewTimer = null; themeRunValidate(); }, 180);
}

async function themeRunValidate() {
  if (!state.themeDraft || !state.themeSchema) return;
  const token = (state.themeValidateToken || 0) + 1;
  state.themeValidateToken = token;
  const result = await themeValidateDraft(state.themeDraft);
  if (token !== state.themeValidateToken) return;
  state.themeValidation = result;
  renderThemeContrast(result);
  if (result && result.ok && result.theme) themeApplyPreview(result.theme);
}

async function themeLoadList() {
  const res = await fetchJson('/api/themes');
  state.themeSchema = res.schema || state.themeSchema;
  state.customThemes = Array.isArray(res.themes) ? res.themes : [];
  state.themeAll = Array.isArray(res.all) ? res.all : [];
  state.themeBuiltins = Array.isArray(res.builtin_themes) ? res.builtin_themes : [];
  state.themeActive = res.active || 'system';
  renderTopbarThemes();
  renderThemeSelect();
  renderImageRoleOptions();
  renderThemePages();
  renderThemeList();
  return res;
}

async function loadThemeIntoEditor(id, livePreview = true) {
  try {
    const res = await themeApi('/api/themes/read?id=' + encodeURIComponent(id), null, 'GET');
    if (!res || !res.theme) throw new Error('The theme could not be read.');
    themeClearPreview();
    state.themeEditingId = res.theme.id;
    state.themeDraft = themeClone(res.theme);
    state.themeSaved = themeClone(res.theme);
    state.themeHistory = [];
    state.themeFuture = [];
    state.themePage = '';
    state.themeBasedOn = null;
    state.themeValidation = null;
    if (res.theme.basedOn) {
      try {
        const b = await themeApi('/api/themes/read?id=' + encodeURIComponent(res.theme.basedOn), null, 'GET');
        if (b && b.theme) state.themeBasedOn = b.theme;
      } catch (e) { /* reset falls back to no based-on value */ }
    }
    const sel = document.getElementById('theme-select');
    if (sel) sel.value = res.theme.id;
    renderThemePages();
    renderImageRoleOptions();
    renderRoleList();
    renderEditorState();
    renderThemeContrast(null);
    themeSyncModeButtons();
    renderPageWallpaperOptions();
    renderThemePreview(state.themeDraft);
    renderThemeList();
    themeNote('');
    themeUploadNote('');
    if (livePreview !== false) themeRunValidate();
  } catch (e) {
    themeNote(e.message || 'Could not read that theme.', true);
  }
}

async function loadThemes() {
  try {
    await themeLoadList();
    const ids = (state.themeAll || []).map((t) => t.id);
    const want = (state.themeEditingId && ids.indexOf(state.themeEditingId) >= 0)
      ? state.themeEditingId
      : (ids.indexOf(state.themeActive) >= 0 ? state.themeActive : 'system');
    await loadThemeIntoEditor(want, false);
    themeClearPreview();
    const cur = themeChoice();
    if (themeCustomChoice(cur)) {
      const tid = cur.slice('theme:'.length);
      if (!ids.includes(tid)) {
        try { window.localStorage.setItem(THEME_KEY, 'system'); window.localStorage.removeItem(THEME_CUSTOM_KEY); } catch (e) { /* optional */ }
        applyTheme('system');
      } else {
        applyTheme(cur);
      }
    }
  } catch (e) {
    const box = document.getElementById('theme-list');
    if (box) box.textContent = 'Could not read themes: ' + (e.message || 'error');
  }
}

function themeSyncModeButtons() {
  for (const b of Array.from(document.querySelectorAll('.theme-mode-btn'))) {
    b.setAttribute('aria-pressed', b.dataset.mode === state.themeMode ? 'true' : 'false');
  }
}

function themeSetMode(mode) {
  if (mode !== 'light' && mode !== 'dark') return;
  state.themeMode = mode;
  themeSyncModeButtons();
  renderRoleList();
  renderEditorState();
  renderThemePreview(state.themeDraft);
  themeRunValidate();
}

function themeCopyOtherMode() {
  if (!state.themeDraft || themeIsBuiltin()) {
    themeNote('Built-in themes cannot be changed. Duplicate it first.', true);
    return;
  }
  const to = state.themeMode;
  const from = to === 'light' ? 'dark' : 'light';
  themePushHistory();
  if (state.themePage) {
    const cfg = themePageCfg();
    cfg[to] = themeClone(cfg[from] || {});
  } else {
    state.themeDraft.modes[to] = themeClone(state.themeDraft.modes[from]);
  }
  themeAfterDraftChange();
  themeNote('Copied the ' + from + ' set into the ' + to + ' set. Nothing is saved until you press Save.');
}

async function duplicateTheme(srcId) {
  const id = srcId || state.themeEditingId;
  if (!id) return;
  try {
    const res = await themeApi('/api/themes/duplicate', { id: id });
    await themeLoadList();
    if (res && res.theme && res.theme.id) await loadThemeIntoEditor(res.theme.id);
    themeNote((res && res.note) || 'Theme duplicated.');
    showToast('Theme duplicated. You are now editing the copy.');
  } catch (e) { themeNote(e.message || 'Duplicate failed.', true); }
}

async function themeSave() {
  if (!state.themeDraft || themeIsBuiltin()) return;
  const btn = document.getElementById('theme-save');
  if (btn) btn.disabled = true;
  try {
    const res = await themeApi('/api/themes/save', { theme: state.themeDraft });
    const saved = res.theme;
    themeClearPreview();
    state.themeEditingId = saved.id;
    state.themeDraft = themeClone(saved);
    state.themeSaved = themeClone(saved);
    state.themeHistory = [];
    state.themeFuture = [];
    await themeLoadList();
    await themeApplyActive(saved.id, res.css, state.themeMode);
    renderThemeSelect();
    renderRoleList();
    renderEditorState();
    renderThemeList();
    themeNote(res.note || 'Theme saved.');
    showToast('Theme saved and applied.');
    themeRunValidate();
  } catch (e) {
    renderThemeContrast(e.data || { ok: false, errors: [{ message: e.message || 'Save failed.' }] });
    themeNote(e.message || 'Save failed.', true);
    renderEditorState();
  }
}

function themeRevert() {
  if (!state.themeDraft || themeIsBuiltin()) return;
  state.themeDraft = themeClone(state.themeSaved);
  state.themeHistory = [];
  state.themeFuture = [];
  themeClearPreview();
  renderRoleList();
  renderEditorState();
  renderPageWallpaperOptions();
  renderThemePreview(state.themeDraft);
  themeNote('Reverted to the last saved version of this theme.');
  themeRunValidate();
}

function themeResetAll() {
  cwOpenConfirm({
    title: 'Reset everything to the System theme?',
    text: 'This sets the active theme back to the built-in System theme. Your saved themes stay in the list.',
    okLabel: 'Reset to System',
    onOk: async () => {
      try {
        themeClearPreview();
        const res = await themeApplyActive('system');
        await themeLoadList();
        await loadThemeIntoEditor('system');
        themeNote((res && res.note) || 'Active theme is now System.');
      } catch (e) { themeNote(e.message || 'Reset failed.', true); }
    }
  });
}

function themeFileExt(name) {
  const low = String(name || '').toLowerCase();
  const i = low.lastIndexOf('.');
  return i >= 0 ? low.slice(i + 1) : '';
}

function themeFileHead(file, count) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const bytes = new Uint8Array(reader.result || new ArrayBuffer(0));
      resolve(Array.from(bytes.slice(0, count)));
    };
    reader.onerror = () => reject(new Error('The file could not be read.'));
    reader.readAsArrayBuffer(file.slice(0, count));
  });
}

function themeFileB64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const s = String(reader.result || '');
      const i = s.indexOf(',');
      resolve(i >= 0 ? s.slice(i + 1) : '');
    };
    reader.onerror = () => reject(new Error('The file could not be read.'));
    reader.readAsDataURL(file);
  });
}

async function themeUploadAsset(kind, file) {
  if (!state.themeDraft || !file) return;
  if (themeIsBuiltin()) {
    const msg = 'Built-in themes cannot be changed. Duplicate it first.';
    themeUploadNote(msg, true); themeNote(msg, true);
    return;
  }
  const name = file.name || '';
  const ext = themeFileExt(name);
  // Pass 142b: refuse a wrong file type or content in the page first, so the
  // user gets the same plain message without a failed request in the console.
  if (kind === 'image') {
    if (ext === 'svg') {
      themeUploadNote('SVG images are not allowed. Use PNG, JPEG or WebP.', true);
      themeNote('SVG images are not allowed. Use PNG, JPEG or WebP.', true);
      return;
    }
    if (ext !== 'png' && ext !== 'jpg' && ext !== 'jpeg' && ext !== 'webp') {
      themeUploadNote('Images must be PNG, JPEG or WebP files.', true);
      themeNote('Images must be PNG, JPEG or WebP files.', true);
      return;
    }
  } else {
    if (ext === 'svg') {
      const msg = 'SVG files are not allowed. Use PNG, JPEG or WebP for images and WOFF2 for fonts.';
      themeUploadNote(msg, true); themeNote(msg, true);
      return;
    }
    if (ext !== 'woff2') {
      themeUploadNote('Fonts must be WOFF2 files (.woff2).', true);
      themeNote('Fonts must be WOFF2 files (.woff2).', true);
      return;
    }
  }
  themeUploadNote('Uploading ' + name + '...');
  try {
    const head = await themeFileHead(file, 12);
    let magicOk = false;
    if (kind === 'font') {
      magicOk = head.length >= 4 && head[0] === 0x77 && head[1] === 0x4f && head[2] === 0x46 && head[3] === 0x32;
    } else if (ext === 'png') {
      magicOk = head.length >= 8 && head[0] === 137 && head[1] === 80 && head[2] === 78 && head[3] === 71 && head[4] === 13 && head[5] === 10 && head[6] === 26 && head[7] === 10;
    } else if (ext === 'jpg' || ext === 'jpeg') {
      magicOk = head.length >= 3 && head[0] === 255 && head[1] === 216 && head[2] === 255;
    } else if (ext === 'webp') {
      magicOk = head.length >= 12 && head[0] === 82 && head[1] === 73 && head[2] === 70 && head[3] === 70 && head[8] === 87 && head[9] === 69 && head[10] === 66 && head[11] === 80;
    }
    if (!magicOk) {
      const bad = kind === 'font' ? 'That file is not a real WOFF2 font.' : ('That file is not a real ' + ext.toUpperCase() + ' image.');
      themeUploadNote(bad, true);
      themeNote(bad, true);
      return;
    }
    const b64 = await themeFileB64(file);
    const res = await themeApi('/api/themes/upload-asset', { id: state.themeDraft.id, kind: kind, name: name, data_b64: b64 });
    // The server saves the uploaded file into the theme at once. Keep the saved
    // baseline equal to the server state, and apply the chosen role to the draft
    // only so Undo and Revert stay true to the server copy. History is pushed
    // after the server accepts the file, so an undo never drops the asset.
    if (res.theme) {
      state.themeSaved = themeClone(res.theme);
      state.themeDraft.assets = themeClone(res.theme.assets || {});
    }
    let note = '';
    const assetId = res.asset && res.asset.id ? res.asset.id : '';
    if (kind === 'image' && state.themePage) {
      note = 'Uploaded image ' + name + '. Image roles apply to all pages, so no page role was changed. Pick it under Page wallpaper for this page, or switch to All pages.';
    } else {
      if (kind === 'image' && assetId) {
        const sel = document.getElementById('theme-image-role');
        const roleName = sel && sel.value ? sel.value : '';
        if (roleName) {
          themePushHistory();
          state.themeDraft.modes[state.themeMode][roleName] = assetId;
        }
      }
      note = kind === 'image'
        ? ('Uploaded image ' + name + ' and set it on the chosen image role. The file is saved to the theme at once; press Save to keep the role change.')
        : ('Uploaded font ' + name + '. The file is saved to the theme at once. Pick it in the Interface font or Code font role, then press Save.');
    }
    if (Array.isArray(res.themes)) state.customThemes = res.themes;
    themeAfterDraftChange();
    renderThemeList();
    renderPageWallpaperOptions();
    themeUploadNote(note);
    themeNote(res.note || 'Uploaded.');
  } catch (e) {
    themeUploadNote(e.message || 'The file was refused.', true);
    themeNote(e.message || 'The file was refused.', true);
  }
}

async function themeImportZip(file) {
  if (!file) return;
  try {
    themeNote('Importing zip pack ' + file.name + '...');
    const zipHead = await themeFileHead(file, 4);
    const zipOk = zipHead.length >= 4 && zipHead[0] === 0x50 && zipHead[1] === 0x4b
      && ((zipHead[2] === 0x03 && zipHead[3] === 0x04) || (zipHead[2] === 0x05 && zipHead[3] === 0x06));
    if (!zipOk) throw new Error('That file is not a valid zip pack.');
    const b64 = await themeFileB64(file);
    const res = await themeApi('/api/themes/import', { zip_b64: b64 });
    await themeLoadList();
    if (res && res.theme && res.theme.id) await loadThemeIntoEditor(res.theme.id);
    themeNote(res.note || 'Imported theme.');
    showToast('Theme imported.');
  } catch (e) { themeNote(e.message || 'The pack was refused.', true); }
}

async function themeImportFolder(files) {
  try {
    const arr = Array.from(files || []);
    if (!arr.length) return;
    const map = {};
    for (const f of arr) {
      let rel = String(f.webkitRelativePath || f.name || '').replace(/\\/g, '/');
      const parts = rel.split('/');
      if (parts.length > 1) rel = parts.slice(1).join('/');
      if (!rel) continue;
      if (rel.split('/').some((seg) => !seg || seg.charAt(0) === '.')) continue;
      map[rel] = await themeFileB64(f);
    }
    if (!Object.keys(map).length) throw new Error('That folder had no files to import.');
    themeNote('Importing folder pack (' + Object.keys(map).length + ' file(s))...');
    const res = await themeApi('/api/themes/import', { files: map });
    await themeLoadList();
    if (res && res.theme && res.theme.id) await loadThemeIntoEditor(res.theme.id);
    themeNote(res.note || 'Imported theme.');
    showToast('Theme imported.');
  } catch (e) { themeNote(e.message || 'The folder pack was refused.', true); }
}

async function themeDownloadExample() {
  try {
    const resp = await fetch('/api/themes/export?id=sepia');
    if (!resp.ok) {
      let msg = 'The example theme did not download.';
      try { const d = await resp.json(); msg = d.error || msg; } catch (e) { /* keep plain text */ }
      throw new Error(msg);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'bubba-example-theme.zip';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    themeNote('Downloaded the example theme pack (based on Sepia). Edit theme.json in it, then import the pack.');
  } catch (e) { themeNote(e.message || 'The example theme did not download.', true); }
}

async function themeExport() {
  const id = state.themeEditingId;
  if (!id) return;
  try {
    const name = (state.themeDraft && state.themeDraft.name) || id;
    const resp = await fetch('/api/themes/export?id=' + encodeURIComponent(id));
    if (!resp.ok) {
      let msg = 'Export failed.';
      try { const d = await resp.json(); msg = d.error || msg; } catch (e) { /* keep plain text */ }
      throw new Error(msg);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = (String(name).replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^-+|-+$/g, '') || 'theme') + '.zip';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    themeNote(themeIsDirty()
      ? ('Exported the saved version of ' + name + '. Press Save first to include unsaved edits.')
      : ('Exported ' + name + ' as a zip pack.'));
  } catch (e) { themeNote(e.message || 'Export failed.', true); }
}

function initThemes() {
  if (state.themeUiReady) return;
  const first = document.getElementById('theme-editor');
  if (!first) return;
  state.themeUiReady = true;
  const pageMode = (document.documentElement && document.documentElement.getAttribute('data-theme')) === 'dark' ? 'dark' : 'light';
  state.themeMode = state.themeMode || pageMode;
  themeSyncModeButtons();
  state.themePage = state.themePage || '';
  state.themeHistory = state.themeHistory || [];
  state.themeFuture = state.themeFuture || [];
  const on = (id, evt, fn) => {
    const node = document.getElementById(id);
    if (node) node.addEventListener(evt, fn);
  };
  on('theme-select', 'change', (ev) => { loadThemeIntoEditor(ev.target.value); });
  on('theme-duplicate', 'click', () => { duplicateTheme(state.themeEditingId); });
  on('theme-reset-all', 'click', () => { themeResetAll(); });
  on('theme-save', 'click', () => { themeSave(); });
  on('theme-revert', 'click', () => { themeRevert(); });
  on('theme-undo', 'click', () => { themeUndo(); });
  on('theme-redo', 'click', () => { themeRedo(); });
  on('theme-copy-mode', 'click', () => { themeCopyOtherMode(); });
  on('theme-mode-light', 'click', () => { themeSetMode('light'); });
  on('theme-mode-dark', 'click', () => { themeSetMode('dark'); });
  on('theme-page-select', 'change', (ev) => {
    const v = String(ev.target.value || '');
    const pages = (state.themeSchema && state.themeSchema.pages) || [];
    state.themePage = (v && pages.indexOf(v) >= 0) ? v : '';
    renderRoleList();
    renderEditorState();
    renderPageWallpaperOptions();
    renderThemePreview(state.themeDraft);
    themeRunValidate();
  });
  on('theme-page-wallpaper', 'change', (ev) => {
    themeSetPageWallpaper(String(ev.target.value || ''));
  });
  on('theme-role-search', 'input', () => { renderRoleList(); });
  on('theme-export', 'click', () => { themeExport(); });
  on('theme-example', 'click', () => { themeDownloadExample(); });
  on('theme-upload-font', 'change', (ev) => {
    const f = ev.target.files && ev.target.files[0];
    ev.target.value = '';
    if (f) themeUploadAsset('font', f);
  });
  on('theme-upload-image', 'change', (ev) => {
    const f = ev.target.files && ev.target.files[0];
    ev.target.value = '';
    if (f) themeUploadAsset('image', f);
  });
  on('theme-upload-file', 'change', (ev) => {
    const f = ev.target.files && ev.target.files[0];
    ev.target.value = '';
    if (f) themeImportZip(f);
  });
  on('theme-import-folder', 'change', (ev) => {
    const files = Array.from(ev.target.files || []);
    ev.target.value = '';
    if (files.length) themeImportFolder(files);
  });
  window.addEventListener('hashchange', () => { if (!themeIsDirty()) { themeClearPreview(); return; }
    if (state.themeDraft && state.themeValidation && state.themeValidation.ok && state.themeValidation.theme) {
      themeApplyPreview(state.themeValidation.theme);
    }
  });
  renderImageRoleOptions();
  // Pass 138b: Advanced section starts closed, opens on click, and the open or
  // closed state is saved per user on the server so it survives reload and restart.
  const adv = document.getElementById('theme-advanced');
  if (adv) {
    fetchJson('/api/themes/editor-prefs').then((res) => {
      adv.open = !!(res && res.advanced_open);
    }).catch(() => { adv.open = false; });
    adv.addEventListener('toggle', () => {
      fetchJson('/api/themes/editor-prefs', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ advanced_open: !!adv.open })
      }).catch(() => { /* the choice still holds on this page */ });
    });
  }
}
