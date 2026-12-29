'use strict';

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const MODEL_INFO = {
  'bubba-4b': { label: 'Bubba 4B', ctx: '32k', mode: 'Mode A', group: 'main-4k', role: 'Main brain + MTP head (separate file)' },
  'bubba-slot': { label: 'Drafter slot · 0.8B', ctx: '4k', mode: 'Mode A', group: 'main-4k', role: 'Router; MTP head drafts tokens' },
  'bubba-4b-256k': { label: 'Bubba 4B · 256k', ctx: '256k', mode: 'Mode D/E', group: 'main-256k', role: 'Long-context reading, q8_0 KV' },
  'bubba-slot-256k': { label: 'Slot router · 0.8B', ctx: '4k', mode: 'Mode D', group: 'main-256k', role: 'Router only at 256k' },
  'bubba-4b-coding': { label: 'Bubba 4B · coding plain', ctx: '32k', mode: 'Mode B', group: 'coding-short', role: 'Plain 4B beside Ornith' },
  'bubba-9b': { label: 'Bubba 9B (Ornith)', ctx: '32k', mode: 'Mode B', group: 'coding-short', role: 'Heavy coding swap-in, MTP on' },
  'bubba-9b-long': { label: 'Bubba 9B (Ornith) · long', ctx: '256k', mode: 'Mode C', group: 'ornith-long', role: 'Long coding alone, MTP off' }
};
const MODEL_ORDER = ['bubba-4b', 'bubba-slot', 'bubba-4b-256k', 'bubba-slot-256k', 'bubba-4b-coding', 'bubba-9b', 'bubba-9b-long'];
// Pass 118: helper slots stay on the Models page but are not chat picks.
const HELPER_MODEL_IDS = ['bubba-slot', 'bubba-slot-256k'];
const ADD_MODEL_VALUE = '__add_model__';
const SOURCE_PRESETS_FALLBACK = [
  { id: 'file', label: 'File on this PC (a GGUF)', kind: 'local' },
  { id: 'folder', label: 'Folder of GGUFs', kind: 'local' },
  { id: 'lm-studio', label: 'LM Studio (port 1234)', kind: 'endpoint', base_url: 'http://127.0.0.1:1234/v1' },
  { id: 'ollama', label: 'Ollama (port 11434)', kind: 'endpoint', base_url: 'http://127.0.0.1:11434/v1' },
  { id: 'llama-server', label: 'llama-server (try 9931 then 8080)', kind: 'endpoint', base_url: 'http://127.0.0.1:9931/v1' },
  { id: 'vllm', label: 'vLLM (port 8000)', kind: 'endpoint', base_url: 'http://127.0.0.1:8000/v1' },
          {
          id: 'remote', label: 'Remote compatible API endpoint', kind: 'endpoint', base_url: '' }
];
const SERVICE_META = {
  memory: {
    title: 'Memory', sub: 'port 8084 · six tiers + graph',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="square" aria-hidden="true"><rect x="4" y="4" width="16" height="16"/><path d="M4 9.3h16M4 14.6h16M9 4v5.3M15 14.6V20"/></svg>',
    desc: 'Stores facts, episodes and links. Embed and rerank models load on demand.'
  },
  jspace: {
    title: 'J-Space', sub: 'port 8087 · JSON workspaces',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="square" aria-hidden="true"><rect x="4" y="4" width="6" height="6"/><rect x="14" y="14" width="6" height="6"/><path d="M10 7h6.5v7M7.5 10v7H14"/></svg>',
    desc: 'Saved multi-step workspaces the model can write to and read back.'
  },
  graph: {
    title: 'Graph', sub: 'port 8088 · SQLite notes',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="6" cy="17" r="2.2"/><circle cx="12" cy="6" r="2.2"/><circle cx="18" cy="16" r="2.2"/><path d="m7.5 15 3.2-6.9M13.4 7.6l3.3 6.6M8.2 17h7.6"/></svg>',
    desc: 'Linked notes and lexical Graph RAG. Zero model weights.'
  }
};

const TABS = ['overview', 'chat', 'coding', 'models', 'agents', 'settings'];
function tabElement(id) {
  if (id === 'overview') return document.getElementById('tab-overview') || document.getElementById('home-link');
  return document.getElementById('tab-' + id);
}
const LEGACY_PAGES = { folders: 'page-folders', finetune: 'page-finetune', benchmarks: 'page-benchmarks', services: 'page-services', graph: 'page-graph' };
const DEFAULT_TAB = 'overview';
const THEME_KEY = 'bubba-theme';
const THEME_CUSTOM_KEY = 'bubba-theme-custom';
const THEME_CHOICES = ['system', 'light', 'dark'];
const THEME_COLOR_VARS = {
  paper: '--paper', sheet: '--sheet', field: '--field', ink: '--ink', inkSurface: '--ink-surface',
  onInk: '--on-ink', muted: '--muted', dim: '--dim', accent: '--vermilion',
  accentStrong: '--vermilion-deep', onAccent: '--on-accent', pine: '--pine', danger: '--danger',
  line: '--line', lineStrong: '--line-strong', topbar: '--topbar-bg', assistant: '--assistant-bg',
  codeBg: '--cm-bg', codeFg: '--cm-fg'
};
const THEME_STYLE_VARS = {
  radius: { var: '--theme-radius', unit: 'px' },
  borderWidth: { var: '--theme-border', unit: 'px' },
  headingFont: { var: '--theme-heading', map: { serif: 'var(--serif)', sans: 'var(--sans)', mono: 'var(--mono)' } }
};

function themeCustomChoice(choice) {
  return typeof choice === 'string' && choice.indexOf('theme:') === 0;
}

function themeChoice() {
  try {
    const v = window.localStorage.getItem(THEME_KEY);
    if (THEME_CHOICES.includes(v) || themeCustomChoice(v)) return v;
  } catch (e) { /* storage is optional */ }
  // A fresh browser has no saved choice: use the server's stored active theme and mode.
  try {
    const root = document.documentElement;
    const id = root ? String(root.getAttribute('data-theme-active') || '') : '';
    const mode = root ? String(root.getAttribute('data-theme-mode') || '') : '';
    if (id === 'light' || id === 'dark') return id;
    if (id === 'system') return (mode === 'light' || mode === 'dark') ? mode : 'system';
    if (id) return 'theme:' + id;
  } catch (e) { /* optional */ }
  return 'system';
}

function themeResolved(choice) {
  if (choice === 'light' || choice === 'dark') return choice;
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  } catch (e) {
    return 'light';
  }
}

function clearCustomThemeVars() {
  const root = document.documentElement;
  if (!root || !root.style) return;
  Object.values(THEME_COLOR_VARS).forEach((v) => root.style.removeProperty(v));
  Object.values(THEME_STYLE_VARS).forEach((s) => root.style.removeProperty(s.var));
}

function themeActiveModeFromPage() {
  try {
    const root = document.documentElement;
    const m = root ? String(root.getAttribute('data-theme-mode') || '') : '';
    return (m === 'light' || m === 'dark') ? m : '';
  } catch (e) { return ''; }
}

function applyTheme(choice) {
  const picked = (THEME_CHOICES.includes(choice) || themeCustomChoice(choice)) ? choice : 'system';
  let resolved;
  if (themeCustomChoice(picked)) {
    clearCustomThemeVars();
    resolved = themeActiveModeFromPage() || themeResolved('system');
  } else {
    clearCustomThemeVars();
    resolved = themeResolved(picked);
  }
  document.documentElement.setAttribute('data-theme', resolved);
  document.documentElement.setAttribute('data-theme-choice', picked);
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) meta.setAttribute('content', resolved === 'dark' ? 'dark' : 'light');
  $$('.theme-btn').forEach((btn) => {
    btn.setAttribute('aria-pressed', btn.dataset.themeChoice === picked ? 'true' : 'false');
  });
}

function themePageName() {
  try {
    let hash = String(window.location.hash || '').replace(/^#/, '').split(/[/?]/)[0];
    const legacy = { folders: 'settings', finetune: 'settings', benchmarks: 'settings', services: 'settings', graph: 'settings' };
    if (hash) hash = legacy[hash] || hash;
    return ['overview', 'chat', 'coding', 'models', 'agents', 'settings'].includes(hash) ? hash : 'overview';
  } catch (e) { return 'overview'; }
}

function applyThemePage() {
  try { document.documentElement.setAttribute('data-page', themePageName()); } catch (e) { /* optional */ }
}

function themeSwapHeadCss(href, id, mode) {
  if (!/^\/theme-css\/[0-9a-f]{64}\.css$/.test(String(href || ''))) return;
  const m = (mode === 'light' || mode === 'dark' || mode === 'system') ? mode : 'light';
  try {
    const root = document.documentElement;
    if (root) { root.setAttribute('data-theme-active', id); root.setAttribute('data-theme-mode', m); }
  } catch (e) { /* optional */ }
  const old = document.querySelector('head link[data-theme-active]');
  if (old) {
    old.href = href;
    old.setAttribute('data-theme-active', id);
    old.setAttribute('data-theme-mode', m);
    return;
  }
  const link = document.createElement('link');
  link.rel = 'stylesheet'; link.href = href; link.setAttribute('data-theme-active', id);
  link.setAttribute('data-theme-mode', m);
  document.head.append(link);
}

function themeApplyActive(id, cssHint, mode) {
  let wantMode = mode;
  if (!wantMode) {
    if (id === 'light' || id === 'dark') wantMode = id;
    else if (id === 'system') wantMode = 'system';
    else wantMode = themeActiveModeFromPage() || 'light';
  }
  return fetchJson('/api/themes/active', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: id, mode: wantMode })
  }).then((res) => {
    const href = (res && res.css) || cssHint || '';
    const savedMode = (res && res.mode) || wantMode;
    if (href) themeSwapHeadCss(href, id, savedMode);
    const choice = (id === 'system' || id === 'light' || id === 'dark') ? id : ('theme:' + id);
    try { window.localStorage.setItem(THEME_KEY, choice); window.localStorage.removeItem(THEME_CUSTOM_KEY); } catch (e) { /* storage is optional */ }
    applyTheme(choice);
    try { state.themeActive = id; } catch (e) { /* optional */ }
    if (typeof renderTopbarThemes === 'function') renderTopbarThemes();
    if (typeof renderThemeList === 'function') renderThemeList();
    return res;
  });
}

function activateUploadedTheme(theme) {
  if (!theme || !theme.id) return null;
  try {
    return themeApplyActive(theme.id, theme.css).catch((e) => {
      if (typeof themeNote === 'function') themeNote((e && e.message) || 'Could not activate theme.', true);
    });
  } catch (e) { return null; }
}

function initTheme() {
  applyTheme(themeChoice());
  applyThemePage();
  window.addEventListener('hashchange', applyThemePage);
  const pick = $('#theme-pick');
  if (pick) {
    pick.addEventListener('click', (ev) => {
      const btn = ev.target.closest('.theme-btn');
      if (!btn) return;
      const raw = btn.dataset.themeChoice;
      const picked = (THEME_CHOICES.includes(raw) || themeCustomChoice(raw)) ? raw : 'system';
      if (themeCustomChoice(picked)) {
        activateUploadedTheme({ id: picked.slice('theme:'.length) });
        return;
      }
      try { window.localStorage.setItem(THEME_KEY, picked); } catch (e) { /* storage is optional */ }
      applyTheme(picked);
      try { Promise.resolve(themeApplyActive(picked)).catch(() => { /* local choice still stands */ }); } catch (e) { /* optional */ }
    });
  }
  try {
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = () => { if (themeChoice() === 'system') applyTheme('system'); };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange);
  } catch (e) { /* matchMedia is optional */ }
  window.addEventListener('storage', (ev) => {
    if (ev.key === THEME_KEY || ev.key === THEME_CUSTOM_KEY) applyTheme(themeChoice());
  });
}

function openSettingsPage(hashName) {
  const id = LEGACY_PAGES[hashName] || hashName;
  const det = document.getElementById(id);
  if (!det) return;
  state.settingsPage = id;
  det.open = true;
  try { det.scrollIntoView({ block: 'start', behavior: 'instant' }); } catch (e) { /* scroll is optional */ }
}
document.addEventListener('toggle', (ev) => {
  const det = ev.target;
  if (!det || !det.classList || !det.classList.contains('settings-page')) return;
  if (det.open) state.settingsPage = det.id;
}, true);

const state = {
  status: null,
  history: [],
  chatId: null,
  chatPin: null,
  chatVotes: {},
  chatChats: [],
  chatStream: null,
  chatHandoff: false,
  busy: false,
  unloadArmed: false,
  unloadTimer: null,
  toastTimer: null,
  activeTab: null,
  settingsPage: null,
  folders: null,
  commands: [],
  mcpServers: [],
  mcpSelected: null,
  mcpConfigFile: '',
  mcpTest: {},
  endpoints: [],
  endpointModels: [],
  localModels: [],
  modelSources: null,
  swapAppId: null,
  modelAdd: { tab: 'chat', pending: null, lastTest: null, returnSwap: null, busy: false },
  browserKey: null,
  ftOptions: null,
  ftRuns: [],
  ftSelected: null,
  ftDetail: null,
  ftSuggest: null,
  ftLoaded: false,
  ftBrowsePath: null,
  ftExport: null,
  bmOptions: null,
  bmFull: null,
  bmRuns: [],
  bmLoaded: false,
  bmChecked: {},
  bmStarting: false,
  bmOptsBusy: false,
  bmOptsAt: 0,
  pb: null,
  pbPick: 'all',
  pbRunsBusy: false,
  pbStartBusy: false,
  pbControlBusy: false,
  pbControlNote: '',
  pbLoaded: false,
  dgJudgeBusy: false,
  fd: { data: null, busy: false, kind: '', message: '', messageError: false, keyBusy: false, note: '', noteError: false },
  siteClosing: false,
  siteClosed: false,
  agents: [],
  agentModels: { local: [], endpoints: [] },
  agentReasoningChoices: ['auto', 'low', 'medium', 'high', 'ultra', 'bubba'],
  rolePresets: [],
  customThemes: [],
  themePending: null,
  agentSelected: null,
  agentChats: {},
  agentAbort: null,
  agentTurnId: '',
  agentsLoaded: false,
  settings: null,
  usage: null,
  usageWindow: '1d'
};

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k === 'html') node.innerHTML = v; // trusted constants only
    else if (k === 'dataset') Object.assign(node.dataset, v);
    else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
    else if (k in node && k !== 'list') node[k] = v;
    else node.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.appendChild(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

function fmtBytes(n) {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
  let v = Number(n);
  if (v < 1024) return `${v} B`;
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB`;
  if (v < 1024 * 1024 * 1024) return `${(v / (1024 * 1024)).toFixed(1)} MB`;
  return `${(v / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}
function fmtNum(n) {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
  return Number(n).toLocaleString('en-US');
}
function fmtMs(n) {
  if (n === null || n === undefined) return '';
  return `${Number(n).toFixed(n < 10 ? 2 : 0)} ms`;
}
function showToast(msg, isError = false) {
  const t = $('#toast');
  t.textContent = msg;
  t.className = 'toast show' + (isError ? ' error' : '');
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => { t.className = 'toast'; }, 3400);
}

/* COMMANDS-CORE-START */
function cmdMenuQuery(value) {
  const v = String(value || '');
  if (!v.startsWith('/')) return null;
  const rest = v.slice(1);
  if (/\s/.test(rest)) return null;
  return rest.toLowerCase();
}
function cmdFilter(list, query) {
  const q = String(query || '').toLowerCase();
  const rows = (list || []).filter(c => c && typeof c.name === 'string' && c.name.toLowerCase().includes(q));
  rows.sort((a, b) => {
    const ap = a.name.toLowerCase().startsWith(q) ? 0 : 1;
    const bp = b.name.toLowerCase().startsWith(q) ? 0 : 1;
    return ap - bp || a.name.localeCompare(b.name);
  });
  return rows;
}
function cmdFillText(cmd, args) {
  const inst = String((cmd && cmd.instructions) || '').trim();
  const a = String(args || '').trim();
  if (!a) return inst;
  return inst ? (inst + '\n\n' + a) : a;
}
function cmdLeading(text) {
  const t = String(text || '').trim();
  if (!t.startsWith('/')) return null;
  const m = /^\/([A-Za-z][A-Za-z0-9_-]*)(?:\s+([\s\S]*))?$/.exec(t);
  if (!m) return null;
  return { name: m[1].toLowerCase(), args: (m[2] || '').trim() };
}
function cmdLeadingMatch(commands, text) {
  const lead = cmdLeading(text);
  if (!lead) return null;
  const cmd = (commands || []).find(c => c && String(c.name || '').toLowerCase() === lead.name);
  if (!cmd) return null;
  return { cmd, name: cmd.name, args: lead.args };
}
function cmdAfterClear(picks) {
  const p = picks || {};
  return {
    chatId: null, chatPin: null, chatVotes: {}, history: [],
    picks: {
      model: p.model === undefined ? 'auto' : p.model,
      reasoning: p.reasoning === undefined ? 'auto' : p.reasoning,
      tool: p.tool === undefined ? 'auto' : p.tool,
      project_id: p.project_id === undefined ? '' : p.project_id,
      acceptance: p.acceptance === undefined ? 'ask' : p.acceptance
    }
  };
}
function cmdKeyResult(key, ctx) {
  const value = String((ctx && ctx.value) || '');
  const list = (ctx && ctx.commands) || [];
  const q = cmdMenuQuery(value);
  const matches = q === null ? [] : cmdFilter(list, q);
  const active = matches.length ? Math.max(0, Math.min(matches.length - 1, Number(ctx.active) || 0)) : -1;
  if (key === 'Escape') return { handled: true, close: true };
  if (key === 'ArrowDown') return { handled: true, active: matches.length ? (active + 1) % matches.length : -1 };
  if (key === 'ArrowUp') return { handled: true, active: matches.length ? (active - 1 + matches.length) % matches.length : -1 };
  if (key === 'Tab') {
    if (!matches.length || active < 0) return { handled: true };
    const c = matches[active];
    const lead = cmdLeading(value);
    const args = lead && lead.name === c.name ? lead.args : '';
    return { handled: true, close: true, complete: '/' + c.name + (args ? ' ' + args : ' ') };
  }
  if (key === 'Enter') {
    if (!matches.length || active < 0) return { handled: false };
    const c = matches[active];
    const lead = cmdLeading(value);
    const args = lead && lead.name === c.name ? lead.args : '';
    if (c.kind === 'skill') {
      return { handled: true, close: true, skill: { id: c.id || c.name, name: c.name } };
    }
    if (c.kind === 'action') {
      if ((c.name === 'model' || c.name === 'rename') && !args) {
        return { handled: true, close: true, complete: '/' + c.name + ' ' };
      }
      return { handled: true, close: true, run: { name: c.name, args } };
    }
    return { handled: true, close: true, fill: cmdFillText(c, args), command: c.name };
  }
  return { handled: false };
}
function cmdMenuList(commands, skills) {
  const cmds = (commands || []).map(c => Object.assign({}, c));
  const sk = (skills || []).filter(s => s && s.id && s.enabled !== false).map(s => ({
    name: s.id, id: s.id, kind: 'skill', hint: s.description || '', badge: 'Skills',
    label: s.name || s.id, custom: false, instructions: ''
  }));
  return cmds.concat(sk);
}
/* COMMANDS-CORE-END */

const CMD_TARGETS = {
  chat: { input: 'chat-input', menu: 'chat-cmd-menu', edit: 'chat-cmd-edit', toggle: 'chat-cmd-edit-toggle',
          name: 'chat-cmd-name', hint: 'chat-cmd-hint', instructions: 'chat-cmd-instructions',
          save: 'chat-cmd-save', del: 'chat-cmd-delete', badge: 'chat-cmd-badge', note: 'chat-cmd-note',
          picked: 'chat-skills-picked' },
  coding: { input: 'cw-chat-input', menu: 'cw-cmd-menu', edit: 'cw-cmd-edit', toggle: 'cw-cmd-edit-toggle',
            name: 'cw-cmd-name', hint: 'cw-cmd-hint', instructions: 'cw-cmd-instructions',
            save: 'cw-cmd-save', del: 'cw-cmd-delete', badge: 'cw-cmd-badge', note: 'cw-cmd-note',
            picked: 'cw-skills-picked' }
};
const CMD_UI = {
  chat: { open: false, active: 0, matches: [] },
  coding: { open: false, active: 0, matches: [] }
};

function cmdEl(tab, key) {
  const id = CMD_TARGETS[tab] && CMD_TARGETS[tab][key];
  return id ? document.getElementById(id) : null;
}
function cmdClose(tab) {
  const st = CMD_UI[tab];
  if (!st) return;
  st.open = false;
  st.matches = [];
  st.active = 0;
  const menu = cmdEl(tab, 'menu');
  if (menu) { menu.hidden = true; menu.textContent = ''; }
}
function cmdRenderMenu(tab) {
  const st = CMD_UI[tab];
  const menu = cmdEl(tab, 'menu');
  if (!st || !menu) return;
  menu.textContent = '';
  if (!st.open) { menu.hidden = true; return; }
  menu.hidden = false;
  if (!st.matches.length) {
    menu.append(el('p', { class: 'cmd-none' }, 'no commands match'));
    return;
  }
  st.matches.forEach((c, i) => {
    const btn = el('button', {
      type: 'button', class: 'cmd-item' + (i === st.active ? ' is-active' : ''),
      role: 'option', 'aria-selected': i === st.active ? 'true' : 'false'
    },
      el('span', { class: 'cmd-name' }, '/' + c.name),
      el('span', { class: 'cmd-hint' }, c.hint || ''),
      c.kind === 'skill' ? el('span', { class: 'cmd-badge' }, 'Skills') : (c.custom ? el('span', { class: 'cmd-badge' }, 'Custom') : null)
    );
    btn.addEventListener('mousedown', (ev) => ev.preventDefault());
    btn.addEventListener('click', () => cmdRunAction(tab, c.name, cmdArgsFromValue(tab, c.name), c));
    menu.append(btn);
  });
}
function cmdArgsFromValue(tab, name) {
  const input = cmdEl(tab, 'input');
  const lead = input ? cmdLeading(input.value) : null;
  return lead && lead.name === name ? lead.args : '';
}
function cmdInputChanged(tab) {
  const st = CMD_UI[tab];
  const input = cmdEl(tab, 'input');
  if (!st || !input) return;
  const q = cmdMenuQuery(input.value);
  if (q === null) { cmdClose(tab); return; }
  st.open = true;
  st.matches = cmdFilter(menuCommandsAndSkills(), q);
  if (st.active >= st.matches.length || st.active < 0) st.active = st.matches.length ? 0 : -1;
  cmdRenderMenu(tab);
}
function cmdKeyDown(tab, ev) {
  const st = CMD_UI[tab];
  const input = cmdEl(tab, 'input');
  if (!st || !st.open || !input) return false;
  const res = cmdKeyResult(ev.key, { value: input.value, commands: menuCommandsAndSkills(), active: st.active });
  if (!res.handled) return false;
  ev.preventDefault();
  ev.stopPropagation();
  if (res.close) cmdClose(tab);
  if (res.active !== undefined && st.open) { st.active = res.active; cmdRenderMenu(tab); }
  if (res.complete !== undefined) { input.value = res.complete; cmdClose(tab); input.focus(); }
  if (res.fill !== undefined) { input.value = res.fill; cmdClose(tab); input.focus(); }
  if (res.skill) { input.value = ''; attachSkill(tab, res.skill.id); }
  if (res.run) cmdRunAction(tab, res.run.name, res.run.args);
  return true;
}
function cmdShowNote(tab, text, isError = false) {
  const note = cmdEl(tab, 'note');
  if (note) { note.textContent = text; note.className = 'cmd-note' + (isError ? ' is-error' : ''); }
}
function menuCommandsAndSkills() {
  return cmdMenuList(state.commands || [], state.skills || []);
}
function pickedSkills(tab) {
  if (tab === 'chat') {
    if (!Array.isArray(state.chatSkills)) state.chatSkills = [];
    return state.chatSkills;
  }
  if (!Array.isArray(CW.skillsPicked)) CW.skillsPicked = [];
  return CW.skillsPicked;
}
function renderPickedSkills(tab) {
  const box = cmdEl(tab, 'picked');
  if (!box) return;
  const list = pickedSkills(tab);
  const kept = list.filter(id => {
    const s = (state.skills || []).find(x => x.id === id);
    return s && s.enabled !== false;
  });
  if (tab === 'chat') state.chatSkills = kept; else CW.skillsPicked = kept;
  box.textContent = '';
  box.hidden = kept.length === 0;
  if (!kept.length) return;
  box.append(el('span', { class: 'composer-skills-label' }, 'Skills:'));
  for (const id of kept) {
    const s = (state.skills || []).find(x => x.id === id);
    const x = el('button', { type: 'button', class: 'composer-skill-x', title: 'Remove this skill from the next message', 'aria-label': 'Remove skill ' + (s ? s.name : id) }, '\u00d7');
    x.addEventListener('click', () => removeSkill(tab, id));
    box.append(el('span', { class: 'composer-skill-chip' }, (s ? s.name : id), x));
  }
}
function attachSkill(tab, id) {
  const s = (state.skills || []).find(x => x.id === id);
  if (!s || s.enabled === false) { showToast('That skill is disabled or not found.', true); return; }
  const list = pickedSkills(tab);
  if (list.includes(id)) { showToast('Skill already attached: ' + s.name); return; }
  list.push(id);
  renderPickedSkills(tab);
  showToast('Skill attached: ' + s.name);
}
function removeSkill(tab, id) {
  const list = pickedSkills(tab);
  const i = list.indexOf(id);
  if (i >= 0) list.splice(i, 1);
  renderPickedSkills(tab);
}
function clearPickedSkills(tab) {
  if (tab === 'chat') state.chatSkills = []; else CW.skillsPicked = [];
  renderPickedSkills(tab);
}
function cmdHelp(tab) {
  const box = tab === 'chat' ? $('#chat-messages') : document.getElementById('cw-chat-messages');
  if (!box) return;
  hideEmptyIn(box);
  const lines = menuCommandsAndSkills().map(c => '/' + c.name + ' — ' + (c.hint || '') +
    (c.kind === 'skill' ? ' (Skills)' : (c.custom ? ' (Custom)' : '')));
  box.append(el('div', { class: 'msg assistant cmd-help' },
    el('div', { class: 'msg-role' }, 'Commands'),
    el('div', { class: 'msg-bubble' }, lines.join('\n'))));
  scrollBox(box);
}
async function cmdRename(tab, title) {
  const chatId = tab === 'chat' ? state.chatId : CW.chatId;
  if (!chatId) { showToast('Send a message first, then rename the chat.', true); return; }
  try {
    const body = { chat_id: chatId, title, tab };
    if (tab === 'coding' && CW.current) body.project_id = CW.current.id;
    const res = await fetchJson('/api/chat/rename', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    showToast('Renamed to: ' + (res.title || title));
    if (tab === 'chat') { await loadChatHist(false); await loadChatList(); }
    else { await loadCwHist(false); }
  } catch (e) {
    showToast(e.message || 'Rename failed', true);
  }
}
function cmdSetModel(tab, value) {
  const modelSel = document.getElementById(tab === 'chat' ? 'chat-model' : 'cw-chat-model');
  if (!modelSel) return false;
  const want = String(value || '').trim().toLowerCase();
  if (!want) return false;
  const opts = Array.from(modelSel.options);
  let hit = opts.find(o => o.value.toLowerCase() === want);
  if (!hit) hit = opts.find(o => o.value !== 'auto' && o.value.toLowerCase().endsWith(':' + want));
  if (!hit) hit = opts.find(o => o.value !== 'auto' && o.textContent.toLowerCase().includes(want));
  if (!hit) { showToast('Model not found: ' + value, true); return false; }
  modelSel.value = hit.value;
  if (tab === 'chat') updateChatModelNote();
  else if (typeof cwUpdateModeBadge === 'function') cwUpdateModeBadge();
  showToast('Model set to ' + hit.textContent);
  return true;
}
function cmdRunAction(tab, name, args, cmdObj) {
  const cmd = cmdObj || menuCommandsAndSkills().find(c => c.name === name);
  if (!cmd) return false;
  const input = cmdEl(tab, 'input');
  cmdClose(tab);
  if (cmd.kind === 'skill') {
    if (input) input.value = '';
    attachSkill(tab, cmd.id || cmd.name);
    return true;
  }
  if (cmd.kind === 'action') {
    if (name === 'new') {
      if (input) input.value = '';
      if (tab === 'chat') startNewChat(); else cwNewCodingChat();
      return true;
    }
    if (name === 'clear') {
      if (input) input.value = '';
      if (tab === 'chat') clearChatKeepPicks(); else cwClearCodingChat();
      return true;
    }
    if (name === 'model') {
      const ok = cmdSetModel(tab, args);
      if (ok && input) input.value = '';
      return ok;
    }
    if (name === 'rename') {
      if (!args) { if (input) { input.value = '/rename '; input.focus(); } return true; }
      if (input) input.value = '';
      cmdRename(tab, args);
      return true;
    }
    if (name === 'help') {
      if (input) input.value = '';
      cmdHelp(tab);
      return true;
    }
    return true;
  }
  if (input) {
    input.value = cmdFillText(cmd, args);
    input.focus();
    try { input.setSelectionRange(input.value.length, input.value.length); } catch (e) { /* ok */ }
  }
  return true;
}
function handleLeadingCommand(tab, text) {
  const hit = cmdLeadingMatch(menuCommandsAndSkills(), text);
  if (!hit) return false;
  const cmd = hit.cmd;
  if (cmd.kind === 'skill') {
    const input = cmdEl(tab, 'input');
    if (input) input.value = hit.args || '';
    attachSkill(tab, cmd.id || cmd.name);
    return true;
  }
  if (cmd.kind === 'action' && (hit.name === 'model' || hit.name === 'rename') && !hit.args) {
    const input = cmdEl(tab, 'input');
    if (input) { input.value = '/' + hit.name + ' '; input.focus(); }
    cmdClose(tab);
    return true;
  }
  cmdRunAction(tab, cmd.name, hit.args, cmd);
  return true;
}
async function loadCommands() {
  try {
    const res = await fetchJson('/api/commands');
    state.commands = Array.isArray(res.commands) ? res.commands : [];
    for (const tab of ['chat', 'coding']) {
      if (CMD_UI[tab].open) cmdInputChanged(tab);
    }
    cmdSyncEditFromName('chat');
    cmdSyncEditFromName('coding');
  } catch (e) {
    state.commands = [];
  }
}
async function loadSkills() {
  try {
    const res = await fetchJson('/api/skills');
    state.skills = Array.isArray(res.skills) ? res.skills : [];
    state.skillsMaxAttach = res.max_attach || 3;
    state.skillsDir = res.dir || 'website/data/skills';
  } catch (e) {
    state.skills = [];
  }
  if (typeof renderSkillsList === 'function') renderSkillsList();
  if (typeof renderSkillEditor === 'function') renderSkillEditor();
  for (const tab of ['chat', 'coding']) {
    if (CMD_UI[tab].open) cmdInputChanged(tab);
    renderPickedSkills(tab);
  }
}
function cmdSyncEditFromName(tab) {
  const nameEl = cmdEl(tab, 'name');
  if (!nameEl) return;
  const name = nameEl.value.trim().toLowerCase();
  const cmd = (state.commands || []).find(c => c.name === name);
  const badge = cmdEl(tab, 'badge');
  const del = cmdEl(tab, 'del');
  if (cmd) {
    const hintEl = cmdEl(tab, 'hint');
    const instEl = cmdEl(tab, 'instructions');
    if (hintEl && document.activeElement !== hintEl) hintEl.value = cmd.hint || '';
    if (instEl && document.activeElement !== instEl) instEl.value = cmd.instructions || '';
  }
  if (badge) badge.hidden = !(cmd && cmd.custom);
  if (del) del.disabled = !(cmd && cmd.custom);
}
function cmdBindEdit(tab) {
  const toggle = cmdEl(tab, 'toggle');
  const panel = cmdEl(tab, 'edit');
  if (!toggle || !panel) return;
  toggle.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    toggle.setAttribute('aria-expanded', panel.hidden ? 'false' : 'true');
    if (!panel.hidden) {
      const nameEl = cmdEl(tab, 'name');
      if (nameEl) { cmdSyncEditFromName(tab); nameEl.focus(); }
    }
  });
  const nameEl = cmdEl(tab, 'name');
  if (nameEl) nameEl.addEventListener('input', () => {
    const hintEl = cmdEl(tab, 'hint');
    const instEl = cmdEl(tab, 'instructions');
    const cmd = (state.commands || []).find(c => c.name === nameEl.value.trim().toLowerCase());
    if (hintEl) hintEl.value = cmd ? (cmd.hint || '') : '';
    if (instEl) instEl.value = cmd ? (cmd.instructions || '') : '';
    cmdSyncEditFromName(tab);
  });
  const save = cmdEl(tab, 'save');
  if (save) save.addEventListener('click', async () => {
    const body = {
      name: nameEl ? nameEl.value.trim().toLowerCase() : '',
      hint: (cmdEl(tab, 'hint') || {}).value || '',
      instructions: (cmdEl(tab, 'instructions') || {}).value || ''
    };
    try {
      await fetchJson('/api/commands', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      await loadCommands();
      cmdSyncEditFromName(tab);
      cmdShowNote(tab, 'Command saved.');
      showToast('Command saved: /' + body.name);
    } catch (e) {
      cmdShowNote(tab, e.message || 'Could not save the command', true);
      showToast(e.message || 'Could not save the command', true);
    }
  });
  const del = cmdEl(tab, 'del');
  if (del) del.addEventListener('click', async () => {
    const name = nameEl ? nameEl.value.trim().toLowerCase() : '';
    try {
      await fetchJson('/api/commands/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name }) });
      await loadCommands();
      if (cmdEl(tab, 'hint')) cmdEl(tab, 'hint').value = '';
      if (cmdEl(tab, 'instructions')) cmdEl(tab, 'instructions').value = '';
      cmdSyncEditFromName(tab);
      cmdShowNote(tab, 'Command deleted.');
      showToast('Command deleted: /' + name);
    } catch (e) {
      cmdShowNote(tab, e.message || 'Could not delete the command', true);
      showToast(e.message || 'Could not delete the command', true);
    }
  });
  cmdSyncEditFromName(tab);
}
function initCommandsFor(tab) {
  const input = cmdEl(tab, 'input');
  if (input) {
    input.addEventListener('input', () => cmdInputChanged(tab));
    input.addEventListener('keyup', (ev) => {
      if (ev.key === 'Escape') { cmdClose(tab); return; }
      if (['ArrowDown', 'ArrowUp', 'Enter', 'Tab'].includes(ev.key)) return;
      cmdInputChanged(tab);
    });
    input.addEventListener('blur', () => { setTimeout(() => cmdClose(tab), 140); });
  }
  cmdBindEdit(tab);
}

/* ---------------- Endpoints and model pickers ---------------- */

function modelPlainName(id) {
  const info = MODEL_INFO[id];
  if (info && info.label) {
    return info.label.replace(' · coding plain', ' coding').replace(' (Ornith)', '');
  }
  return id;
}
function populateModelSelects() {
  const userModels = ((state.modelSources && state.modelSources.local_models) || [])
    .filter(m => m.id);
  const userIds = new Set(userModels.map(m => m.id));
  const userNames = new Set(userModels.map(m => m.name).filter(Boolean));
  const localIds = ((state.localModels && state.localModels.length)
    ? state.localModels.slice()
    : ['bubba-4b', 'bubba-4b-256k', 'bubba-4b-coding', 'bubba-9b', 'bubba-9b-long'])
    .filter(id => !HELPER_MODEL_IDS.includes(id) && !userIds.has(id) && !userNames.has(id));
  const endpoints = state.endpoints || [];
  for (const [selId, defaultModel] of [['chat-model', 'auto'], ['cw-chat-model', 'bubba-4b-coding']]) {
    const sel = document.getElementById(selId);
    if (!sel) continue;
    const cur = sel.dataset.prev && sel.dataset.prev !== ADD_MODEL_VALUE
      ? sel.value : (sel.value && sel.value !== ADD_MODEL_VALUE ? sel.value : (sel.dataset.prev || defaultModel || 'auto'));
    sel.textContent = '';
    sel.append(el('option', { value: 'auto' }, 'Auto'));
    const loc = el('optgroup', { label: 'Local models' });
    for (const id of localIds) loc.append(el('option', { value: id }, modelPlainName(id) + ctxSuffixForSelect(id)));
    sel.append(loc);
    if (userModels.length) {
      const ugrp = el('optgroup', { label: 'Your local GGUF models' });
      for (const m of userModels) ugrp.append(el('option', { value: m.id }, (m.name || m.id) + ctxSuffixForSelect(m.id)));
      sel.append(ugrp);
    }
    for (const ep of endpoints) {
      if (!ep.models || !ep.models.length) continue;
      const grp = el('optgroup', { label: 'Endpoint · ' + ep.name });
      for (const m of ep.models) {
        grp.append(el('option', { value: 'endpoint:' + ep.id + ':' + m }, m + ctxSuffixForSelect('endpoint:' + ep.id + ':' + m)));
      }
      sel.append(grp);
    }
    sel.append(el('option', { value: ADD_MODEL_VALUE }, 'Add Model...'));
    const vals = Array.from(sel.options).map(o => o.value);
    const pick = vals.includes(cur) ? cur : (vals.includes(defaultModel) ? defaultModel : 'auto');
    sel.value = pick;
    sel.dataset.prev = pick;
    modelSearchSync(selId);
  }
}
async function loadEndpoints() {
  try {
    const [ep, models, sources] = await Promise.all([
      fetchJson('/api/endpoints'),
      fetchJson('/api/models').catch(() => null),
      fetchJson('/api/model-sources').catch(() => null)
    ]);
    state.endpoints = Array.isArray(ep.endpoints) ? ep.endpoints : [];
    state.endpointModels = Array.isArray(ep.models) ? ep.models : [];
    if (sources && sources.ok) state.modelSources = sources;
    const swap = models && models.llama_swap ? models.llama_swap : null;
    const rows = swap && Array.isArray(swap.models) ? swap.models : [];
    state.localModels = rows.map(m => m.id).filter(Boolean);
    populateModelSelects();
    renderEndpoints();
    renderModelSourcesPage();
    updateChatEmptyNote();
    loadContextLimits();
  } catch (e) {
    state.endpoints = [];
    renderEndpoints();
  }
}
function renderEndpoints() {
  const box = $('#endpoints-list');
  if (!box) return;
  box.textContent = '';
  const rows = state.endpoints || [];
  if (!rows.length) {
    box.append(el('p', { class: 'cmd-none' }, 'No endpoints yet. Add a name, base URL and model id below.'));
    return;
  }
  for (const ep of rows) {
    const keyText = ep.has_key ? ('key set (' + (ep.key_hint || 'saved') + ')') : 'no key';
    const editBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button' }, 'Edit');
    editBtn.addEventListener('click', () => {
      $('#ep-id').value = ep.id;
      $('#ep-name').value = ep.name || '';
      $('#ep-url').value = ep.base_url || '';
      $('#ep-key').value = '';
      $('#ep-key').placeholder = ep.has_key ? 'Leave empty to keep the saved key' : 'Optional API key';
      $('#ep-model').value = (ep.models || [])[0] || '';
      if ($('#ep-tools')) $('#ep-tools').value = (ep.tools_manual && (ep.tools === 'yes' || ep.tools === 'no')) ? ep.tools : 'unknown';
      $('#ep-models').textContent = '';
      $('#ep-models').hidden = true;
      $('#ep-note').textContent = 'Editing ' + ep.name + '. Key is never shown back.';
      $('#ep-note').className = 'serving-note';
    });
    const delBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button' }, 'Remove');
    delBtn.addEventListener('click', async () => {
      try {
        const res = await fetchJson('/api/endpoints/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: ep.id }) });
        const action = res.front_door_action || {};
        showToast('Endpoint removed: ' + ep.name + (action.notice ? ' ' + action.notice : ''));
        await loadEndpoints();
        await loadStatus(true);
      } catch (e) { showToast(e.message || 'Could not remove endpoint', true); }
    });
    box.append(el('div', { class: 'endpoint-row' },
      el('strong', {}, ep.name || ep.id),
      el('span', { class: 'endpoint-url' }, ep.base_url || ''),
      el('span', { class: 'endpoint-models-text' }, (ep.models || []).join(', ') + ' · ' + keyText),
      el('span', { class: 'endpoint-acts' }, editBtn, delBtn)));
  }
}
function initEndpoints() {
  const form = $('#endpoint-form');
  if (!form) return;
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const note = $('#ep-note');
    const body = {
      name: $('#ep-name').value.trim(),
      base_url: $('#ep-url').value.trim(),
      key: $('#ep-key').value.trim(),
      models: []
    };
    const epTools = ($('#ep-tools') || {}).value || 'unknown';
    if (epTools === 'yes' || epTools === 'no') { body.tools = epTools; body.tools_manual = true; }
    const id = $('#ep-id').value.trim();
    if (id) body.id = id;
    const boxes = $$('#ep-models input[type="checkbox"]');
    if (boxes.length) {
      for (const b of boxes) if (b.checked) body.models.push(b.value);
    } else {
      const single = $('#ep-model').value.trim();
      if (single) body.models = single.split(',').map(x => x.trim()).filter(Boolean);
    }
    try {
      const res = await fetchJson('/api/endpoints', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      $('#ep-id').value = '';
      $('#ep-name').value = '';
      $('#ep-url').value = '';
      $('#ep-key').value = '';
      $('#ep-model').value = '';
      if ($('#ep-tools')) $('#ep-tools').value = 'unknown';
      $('#ep-models').textContent = '';
      $('#ep-models').hidden = true;
      const action = res.front_door_action || {};
      note.textContent = 'Saved endpoint ' + ((res.endpoint || {}).name || body.name) + '. Its models are in both Model pickers now.' + (action.notice ? ' ' + action.notice : '');
      note.className = 'serving-note';
      await loadEndpoints();
      await loadStatus(true);
    } catch (e) {
      note.textContent = e.message || 'Could not save the endpoint';
      note.className = 'serving-note is-error';
      showToast(e.message || 'Could not save the endpoint', true);
    }
  });
  $('#ep-new').addEventListener('click', () => {
    $('#ep-id').value = '';
    $('#ep-name').value = '';
    $('#ep-url').value = '';
    $('#ep-key').value = '';
    $('#ep-key').placeholder = 'Optional API key';
    $('#ep-model').value = '';
    if ($('#ep-tools')) $('#ep-tools').value = 'unknown';
    $('#ep-models').textContent = '';
    $('#ep-models').hidden = true;
    $('#ep-note').textContent = '';
    $('#ep-note').className = 'serving-note';
  });
  $('#ep-fetch').addEventListener('click', async () => {
    const note = $('#ep-note');
    const body = { base_url: $('#ep-url').value.trim(), key: $('#ep-key').value.trim() };
    if ($('#ep-id').value.trim()) body.id = $('#ep-id').value.trim();
    try {
      const res = await fetchJson('/api/endpoints/models', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const models = Array.isArray(res.models) ? res.models : [];
      const box = $('#ep-models');
      box.textContent = '';
      if (!models.length) {
        box.hidden = true;
        note.textContent = 'The endpoint returned no models.';
        note.className = 'serving-note is-error';
        return;
      }
      for (const m of models) {
        const cb = el('input', { type: 'checkbox', value: m, checked: true });
        box.append(el('label', {}, cb, m));
      }
      box.hidden = false;
      if (models.length) $('#ep-model').value = models[0];
      note.textContent = models.length + ' model(s) fetched. Check the ones to keep, then Save endpoint.';
      note.className = 'serving-note';
    } catch (e) {
      note.textContent = e.message || 'Could not fetch the model list';
      note.className = 'serving-note is-error';
      showToast(e.message || 'Could not fetch the model list', true);
    }
  });
}

/* ---------------- Pass 131a: Add Model pop-up and Settings > Models ---------------- */

function fitPillLabel(pill) {
  if (pill === 'fits') return 'Fits';
  if (pill === 'may-be-slow') return 'May be slow';
  if (pill === 'will-not-fit') return 'Will not fit';
  return 'Memory unknown';
}
function fitPillClass(pill) {
  if (pill === 'fits') return 'pill-ok';
  if (pill === 'may-be-slow') return 'pill-warn';
  if (pill === 'will-not-fit') return 'pill-bad';
  return 'pill';
}
function showModelFitPill(tab, pill, title) {
  const node = tab === 'chat' ? $('#chat-model-fit') : $('#cw-chat-model-fit');
  if (!node) return;
  node.textContent = fitPillLabel(pill);
  node.className = 'fit-pill pill ' + fitPillClass(pill);
  node.title = title || '';
  node.dataset.pill = pill || 'unknown';
  node.hidden = false;
}
function sourcePresets() {
  return (state.modelSources && state.modelSources.presets) || SOURCE_PRESETS_FALLBACK;
}
function updateModelAddFields(forceUrl) {
  const sel = $('#ma-source');
  if (!sel) return;
  const preset = sourcePresets().find(p => p.id === sel.value) || sourcePresets()[0];
  const isLocal = preset.kind === 'local';
  const isFolder = preset.id === 'folder';
  const isEndpoint = !isLocal;
  const show = (id, on) => { const n = document.getElementById(id); if (n) n.hidden = !on; };
  show('ma-path-row', isLocal);
  show('ma-name-row', isLocal && !isFolder);
  show('ma-url-row', isEndpoint);
  show('ma-model-row', isEndpoint);
  show('ma-key-row', isEndpoint);
  const scan = $('#ma-scan'); if (scan) scan.hidden = !isFolder;
  const test = $('#ma-test'); if (test) test.hidden = !isEndpoint;
  const saveBtn = $('#ma-save'); if (saveBtn) saveBtn.textContent = isFolder ? 'Scan folder' : 'Save';
  const pathLabel = $('#ma-path-row');
  if (pathLabel) pathLabel.firstChild.textContent = isFolder ? 'Folder path on this PC' : 'Model file path on this PC';
  const url = $('#ma-url');
  if (url && (forceUrl || !url.value)) url.value = preset.base_url || '';
  const preview = $('#ma-preview'); if (preview) { preview.hidden = true; preview.textContent = ''; }
  const warn = $('#ma-running-warning'); if (warn) warn.hidden = true;
  state.modelAdd.pending = null;
  state.modelAdd.lastTest = null;
  state.modelAdd.busy = false;
  const note = $('#ma-note'); if (note) { note.textContent = ''; note.className = 'serving-note'; }
}
function openModelAddPopup(tab, opts) {
  const pop = $('#model-add-popup');
  if (!pop) return;
  state.modelAdd.tab = (tab === 'coding' || tab === 'swap' || tab === 'agents') ? tab : 'chat';
  state.modelAdd.returnSwap = (tab === 'swap' && opts && opts.returnSwap) ? opts.returnSwap : null;
  const sel = $('#ma-source');
  if (sel) {
    const cur = sel.value;
    sel.textContent = '';
    for (const p of sourcePresets()) sel.append(el('option', { value: p.id }, p.label));
    sel.value = Array.from(sel.options).some(o => o.value === cur) ? cur : sourcePresets()[0].id;
  }
  for (const id of ['ma-path', 'ma-name', 'ma-model', 'ma-key', 'ma-context']) {
    const n = document.getElementById(id);
    if (n) n.value = '';
  }
  const url = $('#ma-url'); if (url) url.value = '';
  const tools = $('#ma-tools'); if (tools) tools.value = 'yes';
  updateModelAddFields();
  state.modelAdd.opener = (document.activeElement && !pop.contains(document.activeElement))
    ? document.activeElement : null;
  pop.hidden = false;
  const first = $('#ma-source'); if (first) { try { first.focus(); } catch (e) { /* ok */ } }
}
function closeModelAddPopup() {
  const pop = $('#model-add-popup');
  const opener = state.modelAdd.opener;
  if (pop) pop.hidden = true;
  state.modelAdd.pending = null;
  state.modelAdd.returnSwap = null;
  state.modelAdd.opener = null;
  if (opener && document.contains(opener) && typeof opener.focus === 'function') {
    try { opener.focus({ preventScroll: true }); } catch (e) { try { opener.focus(); } catch (e2) { /* ok */ } }
  }
}
async function modelAddPickForAgents(label, value) {
  try {
    const res = await fetchJson('/api/agents');
    state.agentModels = res.models || state.agentModels || { local: [], endpoints: [] };
  } catch (e) { /* keep the old list */ }
  const sel = document.getElementById('agents-model');
  if (sel) {
    fillAgentModelSelect(sel, value || 'auto');
    const reasonSel = document.getElementById('agents-reasoning');
    if (reasonSel) loadAgentReasoning('auto');
  }
  showToast('Model added: ' + (label || value));
}
function setModelAddBusyUi(on) {
  for (const sel of ['#ma-save', '#ma-test', '#ma-scan']) { const b = $(sel); if (b) b.disabled = !!on; }
  for (const b of document.querySelectorAll('#ma-preview button')) b.disabled = !!on;
}
async function modelAddTestConnection() {
  if (state.modelAdd.busy) return;
  state.modelAdd.busy = true; setModelAddBusyUi(true);
  try { return await _modelAddTestConnection(); } finally { state.modelAdd.busy = false; setModelAddBusyUi(false); }
}
async function _modelAddTestConnection() {
  const note = $('#ma-note');
  const body = {
    base_url: $('#ma-url').value.trim(),
    model_id: $('#ma-model').value.trim(),
    key: $('#ma-key').value.trim(),
    tools: $('#ma-tools').value,
    tools_manual: true,
    probe_tools: false
  };
  note.textContent = 'Testing connection...';
  note.className = 'serving-note';
  try {
    const res = await fetchJson('/api/endpoints/test', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    state.modelAdd.lastTest = res;
    note.textContent = (res.status_text || res.status || 'Test finished') + (res.models && res.models.length ? ' Models: ' + res.models.join(', ') : '');
    note.className = 'serving-note' + (res.status === 'reachable' ? '' : ' is-error');
  } catch (e) {
    note.textContent = e.message || 'Could not test the connection';
    note.className = 'serving-note is-error';
  }
}
async function modelAddScanFolder() {
  if (state.modelAdd.busy) return;
  state.modelAdd.busy = true; setModelAddBusyUi(true);
  try { return await _modelAddScanFolder(); } finally { state.modelAdd.busy = false; setModelAddBusyUi(false); }
}
async function _modelAddScanFolder() {
  const note = $('#ma-note');
  const preview = $('#ma-preview');
  const folder = $('#ma-path').value.trim();
  if (!folder) { note.textContent = 'Type a folder path first.'; note.className = 'serving-note is-error'; return; }
  note.textContent = 'Scanning the folder...';
  note.className = 'serving-note';
  preview.textContent = '';
  preview.hidden = true;
  try {
    const res = await fetchJson('/api/model-sources/scan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ folder }) });
    const rows = Array.isArray(res.models) ? res.models : [];
    if (!rows.length) {
      note.textContent = 'No chat GGUFs were found in that folder.';
      note.className = 'serving-note is-error';
      return;
    }
    preview.hidden = false;
    preview.append(el('p', { class: 'preview-head' }, rows.length + ' model(s) found. Check the list before adding.'));
    for (const row of rows) {
      const ctx = row.default_context || 8192;
      const pill = row.fit_pill || 'unknown';
      const rowName = row.name || String(row.path || '').split(/[\\/]/).pop().replace(/\.gguf$/i, '');
      const addBtn = el('button', { class: 'btn btn-primary btn-xs', type: 'button' }, 'Add this model');
      addBtn.addEventListener('click', () => addLocalFromPopup(row.path, ctx, $('#ma-tools').value === 'yes', false, row.mmproj || null, rowName));
      preview.append(el('div', { class: 'preview-row' },
        el('div', {}, el('strong', {}, row.name || row.path), el('div', { class: 'preview-path' }, row.path)),
        el('span', { class: 'preview-meta' }, (row.size_text || '') + ' · ctx ' + (row.context_length || '?') + (row.quant ? ' · ' + row.quant : '') + (row.mmproj ? ' · vision' : '')),
        el('span', { class: 'fit-pill pill ' + fitPillClass(pill), title: (row.fit || {}).text || '' }, fitPillLabel(pill)),
        addBtn));
    }
    note.textContent = 'Preview ready. Nothing is added until you press Add this model.';
    note.className = 'serving-note';
  } catch (e) {
    note.textContent = e.message || 'Could not scan the folder';
    note.className = 'serving-note is-error';
  }
}
async function addLocalFromPopup(path, context, tools, unloadFirst, mmproj, nameOverride) {
  if (state.modelAdd.busy) return;
  state.modelAdd.busy = true; setModelAddBusyUi(true);
  try { return await _addLocalFromPopup(path, context, tools, unloadFirst, mmproj, nameOverride); } finally { state.modelAdd.busy = false; setModelAddBusyUi(false); }
}
async function _addLocalFromPopup(path, context, tools, unloadFirst, mmproj, nameOverride) {
  const note = $('#ma-note');
  const warn = $('#ma-running-warning');
  const body = { path, context, tools: !!tools };
  if (mmproj) body.mmproj = mmproj;
  const name = nameOverride || (($('#ma-name') || {}).value ? $('#ma-name').value.trim() : '');
  if (name) body.name = name;
  if (unloadFirst) body.unload_first = true;
  note.textContent = 'Saving the model...';
  note.className = 'serving-note';
  try {
    const res = await fetchJson('/api/model-sources/local', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const id = res.added_id || (res.model || {}).id;
    const fit = res.fit || res.model && res.model.fit || {};
    const tab = state.modelAdd.tab;
    const swapApp = state.modelAdd.returnSwap;
    closeModelAddPopup();
    showToast('Model added: ' + (id || path));
    await loadEndpoints();
    if (swapApp) { openSwapDialog(swapApp, id ? 'local:' + id : ''); return; }
    if (tab === 'agents') { await modelAddPickForAgents(id || path, id || 'auto'); return; }
    const sel = document.getElementById(tab === 'chat' ? 'chat-model' : 'cw-chat-model');
    if (sel && id) {
      const vals = Array.from(sel.options).map(o => o.value);
      if (vals.includes(id)) { sel.value = id; sel.dataset.prev = id; }
    }
    showModelFitPill(tab, fit.pill || 'unknown', fit.text || '');
    if (tab === 'chat' && typeof updateChatModelNote === 'function') updateChatModelNote();
    if (tab === 'coding' && typeof cwUpdateModeBadge === 'function') cwUpdateModeBadge();
    if (window.savePrefsSoon) savePrefsSoon(tab);
  } catch (e) {
    const data = e && e.data ? e.data : null;
    if (data && data.needs_unload) {
      state.modelAdd.pending = { path, context, tools, mmproj };
      $('#ma-running-text').textContent = data.message || 'A model is loaded right now. Adding a model reloads llama-swap, which stops the running model.';
      warn.hidden = false;
      note.textContent = 'Pick one of the two choices above.';
      note.className = 'serving-note';
      return;
    }
    note.textContent = e.message || 'Could not add the model';
    note.className = 'serving-note is-error';
  }
}
async function modelAddSaveEndpoint() {
  const note = $('#ma-note');
  const base = $('#ma-url').value.trim();
  const model = $('#ma-model').value.trim();
  if (!base) { note.textContent = 'Type the base address first.'; note.className = 'serving-note is-error'; return; }
  if (!model) { note.textContent = 'Type the model id first.'; note.className = 'serving-note is-error'; return; }
  const preset = sourcePresets().find(p => p.id === ($('#ma-source') || {}).value) || {};
  const nameIn = $('#ma-name') && !$('#ma-name-row').hidden ? $('#ma-name').value.trim() : '';
  const test = state.modelAdd.lastTest;
  const body = {
    name: nameIn || (preset.id === 'remote' ? 'Remote endpoint' : (preset.label || 'Endpoint').replace(/\s*\(.*\)$/, '')) + ' · ' + model,
    base_url: base, key: $('#ma-key').value.trim(), models: [model], model_id: model,
    tools: $('#ma-tools').value, tools_manual: true
  };
  if (test && test.status) {
    body.status = test.status;
    body.status_text = test.status_text || '';
    if (test.tools_probe) body.tools_probe = test.tools_probe;
  }
  try {
    const res = await fetchJson('/api/endpoints', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const ep = res.endpoint || {};
    const value = 'endpoint:' + ep.id + ':' + ((ep.models || [model])[0] || model);
    const tab = state.modelAdd.tab;
    const swapApp = state.modelAdd.returnSwap;
    closeModelAddPopup();
    showToast('Endpoint saved: ' + (ep.name || body.name));
    await loadEndpoints();
    if (swapApp) { openSwapDialog(swapApp, value); return; }
    if (tab === 'agents') { await modelAddPickForAgents(model, value); return; }
    const sel = document.getElementById(tab === 'chat' ? 'chat-model' : 'cw-chat-model');
    if (sel) {
      const vals = Array.from(sel.options).map(o => o.value);
      if (vals.includes(value)) { sel.value = value; sel.dataset.prev = value; }
    }
    showModelFitPill(tab, 'unknown', 'Fit is not measured for an endpoint. The model runs on its own server.');
    if (tab === 'chat' && typeof updateChatModelNote === 'function') updateChatModelNote();
    if (tab === 'coding' && typeof cwUpdateModeBadge === 'function') cwUpdateModeBadge();
    if (window.savePrefsSoon) savePrefsSoon(tab);
  } catch (e) {
    note.textContent = e.message || 'Could not save the endpoint';
    note.className = 'serving-note is-error';
  }
}
function initModelAddPopup() {
  const pop = $('#model-add-popup');
  if (!pop) return;
  const close = $('#model-add-close'); if (close) close.addEventListener('click', closeModelAddPopup);
  pop.addEventListener('click', (ev) => { if (ev.target === pop) closeModelAddPopup(); });
  pop.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); closeModelAddPopup(); return; }
    if (ev.key !== 'Tab') return;
    const items = Array.from(pop.querySelectorAll('button, select, input, textarea, a[href]'))
      .filter(n => !n.disabled && !n.hidden && n.offsetParent !== null);
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1];
    if (ev.shiftKey && (document.activeElement === first || !pop.contains(document.activeElement))) {
      ev.preventDefault(); last.focus();
    } else if (!ev.shiftKey && (document.activeElement === last || !pop.contains(document.activeElement))) {
      ev.preventDefault(); first.focus();
    }
  });
  const src = $('#ma-source'); if (src) src.addEventListener('change', () => updateModelAddFields(true));
  const test = $('#ma-test'); if (test) test.addEventListener('click', modelAddTestConnection);
  const scan = $('#ma-scan'); if (scan) scan.addEventListener('click', modelAddScanFolder);
  const form = $('#model-add-form');
  if (form) form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const preset = sourcePresets().find(p => p.id === ($('#ma-source') || {}).value) || sourcePresets()[0];
    if (preset.kind === 'local') {
      if (preset.id === 'folder') { await modelAddScanFolder(); return; }
      const path = $('#ma-path').value.trim();
      if (!path) { const note = $('#ma-note'); note.textContent = 'Type the model file path first.'; note.className = 'serving-note is-error'; return; }
      const ctxRaw = $('#ma-context').value.trim();
      await addLocalFromPopup(path, ctxRaw === '' ? null : Number(ctxRaw), $('#ma-tools').value === 'yes', false, null);
    } else {
      await modelAddSaveEndpoint();
    }
  });
  const unload = $('#ma-unload-add');
  if (unload) unload.addEventListener('click', async () => {
    const p = state.modelAdd.pending;
    if (!p) return;
    await addLocalFromPopup(p.path, p.context, p.tools, true, p.mmproj);
  });
  const keep = $('#ma-keep');
  if (keep) keep.addEventListener('click', () => {
    const warn = $('#ma-running-warning'); if (warn) warn.hidden = true;
    const note = $('#ma-note');
    if (note) { note.textContent = 'Kept the current model. Add this model later when nothing is loaded.'; note.className = 'serving-note'; }
    state.modelAdd.pending = null;
  });
  const more = $('#ma-more-settings');
  if (more) more.addEventListener('click', (ev) => {
    ev.preventDefault();
    closeModelAddPopup();
    selectTab('settings', { historyMode: 'push' });
    openSettingsPage('page-models');
    loadEndpoints();
  });
}
function renderModelSourcesPage() {
  const mapBox = $('#model-map-list');
  const localBox = $('#model-sources-local');
  const epBox = $('#model-sources-endpoints');
  const ms = state.modelSources;
  if (!mapBox && !localBox && !epBox) return;
  const sources = ms || { chat_models: [], map: {}, local: [], pairs: [], endpoints: [] };
  if (mapBox) {
    mapBox.textContent = '';
    const apps = sources.chat_models || [];
    const map = sources.map || {};
    const pairs = sources.pairs || [];
    for (const appId of apps) {
      const cur = map[appId] || { kind: 'shipped', model: appId };
      const sel = el('select', { 'aria-label': 'Target model for ' + appId });
      sel.append(el('option', { value: 'shipped' }, 'Shipped · ' + modelPlainName(appId)));
      const locals = pairs.filter(p => p.kind === 'local');
      if (locals.length) {
        const g = el('optgroup', { label: 'Local GGUF models' });
        for (const p of locals) g.append(el('option', { value: 'local:' + p.id }, swapOptionLabel(p)));
        sel.append(g);
      }
      const eps = pairs.filter(p => p.kind === 'endpoint');
      if (eps.length) {
        const g = el('optgroup', { label: 'Endpoint models' });
        for (const p of eps) g.append(el('option', { value: 'endpoint:' + p.endpoint_id + ':' + p.model }, swapOptionLabel(p)));
        sel.append(g);
      }
      let want = 'shipped';
      if (cur.kind === 'local') want = 'local:' + cur.model;
      else if (cur.kind === 'endpoint') want = 'endpoint:' + cur.endpoint_id + ':' + cur.model;
      sel.value = Array.from(sel.options).some(o => o.value === want) ? want : 'shipped';
      sel.addEventListener('change', async () => {
        const note = $('#model-map-note');
        const val = sel.value;
        let body = { app_id: appId, kind: 'shipped' };
        if (val.startsWith('local:')) body = { app_id: appId, kind: 'local', model: val.slice(6) };
        else if (val.startsWith('endpoint:')) {
          const rest = val.slice(9);
          const i = rest.indexOf(':');
          body = { app_id: appId, kind: 'endpoint', endpoint_id: rest.slice(0, i), model: rest.slice(i + 1) };
        }
        try {
          const res = await fetchJson('/api/model-sources/map', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
          state.modelSources = res;
          const action = res.front_door_action || {};
          let notice = action.notice || 'Saved.';
          if (res.map_warning && notice.indexOf(res.map_warning) < 0) notice += ' ' + res.map_warning;
          if (body.kind !== 'shipped') notice += ' Chat and coding use this swap on the next message.';
          if (note) { note.textContent = notice; note.className = 'settings-note' + (res.map_warning ? ' is-error' : ''); }
          const modelsNote = $('#models-swap-note');
          if (modelsNote) { modelsNote.textContent = notice; modelsNote.className = 'serving-note' + (res.map_warning ? ' is-error' : ''); modelsNote.hidden = false; }
          renderModelSourcesPage();
          await loadStatus(true);
        } catch (e) {
          if (note) { note.textContent = e.message || 'Could not save the mapping'; note.className = 'settings-note is-error'; }
        }
      });
      const det = (sources.map_details || {})[appId] || null;
      const rowEl = el('div', { class: 'map-row' }, el('strong', {}, appId), sel);
      if (det) {
        const infoTxt = det.kind === 'local' ? 'Swapped to ' + det.name + ' (local GGUF)' : 'Swapped to ' + det.name + ' (endpoint)';
        const idTxt = (det.exposed_id && det.exposed_id !== appId)
          ? ' · served as ' + det.exposed_id + (det.alias ? ' (alias ' + det.alias + ')' : '')
          : '';
        rowEl.append(el('span', { class: 'source-meta' }, infoTxt + idTxt + ' · ' + (det.tools_label || ('tools ' + (det.tools || 'unknown')))));
        if (det.id_note) rowEl.append(el('span', { class: 'map-warning', role: 'note' }, det.id_note));
        if (det.warning) rowEl.append(el('span', { class: 'map-warning', role: 'status' }, det.warning));
        if (det.tools === 'no') rowEl.append(el('span', { class: 'map-warning', role: 'note' }, det.tools_note || 'This model cannot call tools.'));
      } else {
        rowEl.append(el('span', { class: 'source-meta' }, 'Shipped model'));
      }
      mapBox.append(rowEl);
    }
    if (!apps.length) mapBox.append(el('p', { class: 'footnote' }, 'No app model names were found.'));
  }
  if (localBox) {
    localBox.textContent = '';
    const rows = sources.local || [];
    if (!rows.length) localBox.append(el('p', { class: 'footnote' }, 'No local GGUF models added yet. Use Add Model at the bottom of a Model picker.'));
    for (const row of rows) {
      const fit = row.fit || {};
      const del = el('button', { class: 'btn btn-ghost btn-xs', type: 'button' }, 'Remove');
      del.addEventListener('click', async () => {
        try {
          const res = await fetchJson('/api/model-sources/local/remove', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: row.id }) });
          const action = res.front_door_action || {};
          showToast('Local model removed: ' + (row.name || row.id) + (action.notice ? ' ' + action.notice : ''));
          await loadEndpoints();
          await loadStatus(true);
        } catch (e) { showToast(e.message || 'Could not remove the model', true); }
      });
      localBox.append(el('div', { class: 'source-row' },
        el('strong', {}, row.name || row.id),
        el('code', {}, row.id),
        el('span', { class: 'source-meta' }, 'ctx ' + (row.context || '?') + (row.quant ? ' · ' + row.quant : '') + ' · tools ' + (row.tools ? 'yes' : 'no')),
        el('span', { class: 'fit-pill pill ' + fitPillClass(row.fit_pill || fit.pill), title: fit.text || '' }, fitPillLabel(row.fit_pill || fit.pill)),
        el('span', { class: 'source-path' }, row.path || ''), del));
    }
  }
  if (epBox) {
    epBox.textContent = '';
    const rows = sources.endpoints || state.endpoints || [];
    if (!rows.length) epBox.append(el('p', { class: 'footnote' }, 'No endpoints saved yet.'));
    for (const ep of rows) {
      const del = el('button', { class: 'btn btn-ghost btn-xs', type: 'button' }, 'Remove');
      del.addEventListener('click', async () => {
        try {
          const res = await fetchJson('/api/endpoints/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: ep.id }) });
          const action = res.front_door_action || {};
          showToast('Endpoint removed: ' + (ep.name || ep.id) + (action.notice ? ' ' + action.notice : ''));
          await loadEndpoints();
          await loadStatus(true);
        } catch (e) { showToast(e.message || 'Could not remove the endpoint', true); }
      });
      epBox.append(el('div', { class: 'source-row' },
        el('strong', {}, ep.name || ep.id),
        el('span', { class: 'source-meta' }, (ep.base_url || '') + ' · ' + ((ep.models || []).join(', ')) + ' · ' + (ep.status || 'untested') + ' · tools ' + (ep.tools || 'unknown') + (ep.has_key ? ' · ' + (ep.key_hint || 'key set') : '')),
        del));
    }
  }
}

function sentenceCase(text) {
  const s = String(text == null ? '' : text);
  return s.replace(/^(\s*)([a-z])/, (m, sp, ch) => sp + ch.toUpperCase());
}

function emptySendPrompt(input) {
  showToast('Type a message first.', true);
  if (input && typeof input.focus === 'function') input.focus();
}

async function fetchJson(url, options = {}, timeoutMs = 0) {
  let timer = null;
  let ctrl = null;
  const opts = { ...options };
  if (timeoutMs > 0 && !opts.signal) {
    ctrl = new AbortController();
    opts.signal = ctrl.signal;
    timer = setTimeout(() => { ctrl.timedOut = true; ctrl.abort(); }, timeoutMs);
  } else if (timeoutMs > 0 && opts.signal) {
    const ext = opts.signal;
    ctrl = new AbortController();
    opts.signal = ctrl.signal;
    if (ext.aborted) ctrl.abort();
    else ext.addEventListener('abort', () => ctrl.abort(), { once: true });
    timer = setTimeout(() => { ctrl.timedOut = true; ctrl.abort(); }, timeoutMs);
  }
  let r;
  try {
    r = await fetch(url, opts);
  } catch (e) {
    if (e && e.name === 'AbortError') {
      if (ctrl && ctrl.timedOut) throw new Error(`Request timed out after ${Math.round(timeoutMs / 1000)} s`);
      throw e;
    }
    throw e;
  } finally {
    if (timer) clearTimeout(timer);
  }
  let data = null;
  try { data = await r.json(); } catch (e) { data = null; }
  if (!r.ok) {
    const msg = sentenceCase(data && data.error ? data.error : `Request failed (HTTP ${r.status})`);
    const err = new Error(msg);
    err.status = r.status;
    err.data = data;
    if (data && (data.details || data.raw)) err.details = data.details || data.raw;
    if (data && data.next_step) err.nextStep = data.next_step;
    if (data && data.error_kind) err.errorKind = data.error_kind;
    throw err;
  }
  return data;
}

function detectMode(runningIds) {
  const r = new Set(runningIds || []);
  const has = (...ids) => ids.every(id => r.has(id));
  if (!r.size) return { name: 'Idle', sub: 'No models loaded' };
  if (r.has('bubba-9b-long')) return { name: 'Mode C', sub: 'Bubba 9B alone, long context' };
  if (has('bubba-9b', 'bubba-4b-coding')) return { name: 'Mode B', sub: 'Bubba 4B + Bubba 9B short' };
  if (has('bubba-4b-256k', 'bubba-slot-256k')) return { name: 'Mode D', sub: 'Bubba 4B 256k + slot router' };
  if (r.has('bubba-4b-256k')) return { name: 'Mode E', sub: 'Bubba 4B alone at 256k' };
  if (has('bubba-4b', 'bubba-slot')) return { name: 'Mode A', sub: 'Bubba 4B + drafter slot' };
  if (r.has('bubba-4b')) return { name: 'Mode A', sub: 'Bubba 4B loaded (slot not loaded)' };
  return { name: 'Custom', sub: Array.from(r).join(', ') };
}

function setPill(node, text, cls) {
  node.textContent = text;
  node.className = 'pill ' + cls;
}

/* ---------------- Tabs ---------------- */

function tabFromHash() {
  const raw = location.hash.replace(/^#/, '').toLowerCase();
  return (TABS.includes(raw) || LEGACY_PAGES[raw]) ? raw : null;
}

function selectTab(name, { historyMode = 'none', focus = null, scrollTop = false } = {}) {
  const legacy = LEGACY_PAGES[name] ? name : null;
  if (legacy) name = 'settings';
  if (!TABS.includes(name)) name = DEFAULT_TAB;
  state.activeTab = name;
  for (const id of TABS) {
    const tab = tabElement(id);
    const panel = document.getElementById(id);
    const on = id === name;
    if (tab) {
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
      tab.tabIndex = on ? 0 : -1;
    }
    if (panel) panel.hidden = !on;
  }
  if (legacy) openSettingsPage(legacy);
  if (name === 'chat' || name === 'coding') { if (typeof fdSurfaceOpened === 'function') fdSurfaceOpened(name); }
  if (name === 'coding' && typeof cwOnShow === 'function') cwOnShow();
  if ((name === 'chat' || name === 'coding') && typeof browserRefresh === 'function') browserRefresh(name);
  if (name === 'agents' && typeof loadAgents === 'function') loadAgents();
  if (name === 'models' && typeof loadStatus === 'function') loadStatus(true);
  if (name === 'settings') {
    if (typeof loadSettings === 'function') loadSettings(($('#settings-search') || {}).value || '');
    if (typeof loadUsage === 'function') loadUsage();
  }
  const skip = $('.skip-link');
  if (skip) skip.setAttribute('href', '#' + name);
  const want = '#' + name;
  if (historyMode === 'push') history.pushState({ tab: name }, '', want);
  else if (historyMode === 'replace') history.replaceState({ tab: name }, '', want);
  if (scrollTop) window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
  if (focus === 'tab') {
    const tab = tabElement(name);
    if (tab) tab.focus({ preventScroll: true });
  } else if (focus === 'panel') {
    const panel = document.getElementById(name);
    if (panel) panel.focus({ preventScroll: true });
  }
}

function syncTabFromHash() {
  const raw = tabFromHash();
  const legacy = raw && LEGACY_PAGES[raw] ? raw : null;
  const name = legacy ? 'settings' : (raw || DEFAULT_TAB);
  const before = document.activeElement;
  if (!legacy && state.activeTab === name && location.hash === '#' + name) {
    const panel = document.getElementById(name);
    if (panel && document.activeElement === panel) {
      const tab = tabElement(name);
      if (tab) tab.focus({ preventScroll: true });
    }
    return;
  }
  selectTab(legacy || name, { scrollTop: !legacy });
  if (legacy) openSettingsPage(legacy);
  if (!raw) history.replaceState({ tab: name }, '', location.pathname + location.search);
  const lost = before && before !== document.body && (
    before.closest('[hidden]') ||
    (before.getAttribute('role') === 'tab' && before.getAttribute('aria-selected') !== 'true')
  );
  if (lost) {
    const tab = tabElement(name);
    if (tab) tab.focus({ preventScroll: true });
  }
}

function initTabs() {
  const tablist = $('.tabs[role="tablist"]');
  if (!tablist) return;

  tablist.addEventListener('keydown', (ev) => {
    const current = ev.target.closest('[role="tab"]');
    if (!current) return;
    const idx = TABS.indexOf(current.id === 'home-link' ? 'overview' : current.id.replace(/^tab-/, ''));
    if (idx < 0) return;
    let next = null;
    if (ev.key === 'ArrowRight') next = (idx + 1) % TABS.length;
    else if (ev.key === 'ArrowLeft') next = (idx - 1 + TABS.length) % TABS.length;
    else if (ev.key === 'Home') next = 0;
    else if (ev.key === 'End') next = TABS.length - 1;
    else if (ev.key === ' ' || ev.key === 'Spacebar') next = idx;
    if (next === null) return;
    ev.preventDefault();
    const name = TABS[next];
    selectTab(name, {
      historyMode: state.activeTab === name ? 'none' : 'push',
      focus: 'tab',
      scrollTop: true
    });
  });

  document.addEventListener('click', (ev) => {
    const link = ev.target.closest('a[href^="#"]');
    if (!link) return;
    if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    const name = (link.getAttribute('href') || '').slice(1).toLowerCase();
    if (!TABS.includes(name) && !LEGACY_PAGES[name]) return;
    ev.preventDefault();
    const isSkip = link.classList.contains('skip-link');
    if (LEGACY_PAGES[name]) {
      selectTab('settings', { historyMode: 'none', focus: 'tab' });
      openSettingsPage(name);
      history.pushState({ tab: 'settings' }, '', '#' + name);
      return;
    }
    selectTab(name, {
      historyMode: state.activeTab === name ? 'none' : 'push',
      focus: isSkip ? 'panel' : 'tab',
      scrollTop: true
    });
  });

  window.addEventListener('popstate', syncTabFromHash);
  window.addEventListener('hashchange', syncTabFromHash);
  syncTabFromHash();
  // Pass 118: first Tab must start at the top of the page, not on the overview panel.
  const ae = document.activeElement;
  if (ae && ae.classList && ae.classList.contains('tab-panel')) ae.blur();
}

/* ---------------- Status rendering ---------------- */

async function loadStatus(force = false, keepFdMessage = false) {
  if (state.siteClosed) return;
  try {
    const wantMs = state.activeTab === 'models';
    const [s, fd, ms] = await Promise.all([
      fetchJson('/api/status' + (force ? '?fresh=1' : '')),
      fetchJson('/api/llama-swap/status').catch(() => null),
      wantMs ? fetchJson('/api/model-sources').catch(() => null) : Promise.resolve(null)
    ]);
    state.status = s;
    if (ms && ms.ok) state.modelSources = ms;
    if (fd && fd.front_door) state.fd.data = fd.front_door;
    if (!keepFdMessage && !state.fd.busy) {
      state.fd.message = '';
      state.fd.messageError = false;
    }
    renderStatus(s);
    renderFrontDoor();
  } catch (e) {
    setPill($('#status-pill'), 'STATUS UNAVAILABLE', 'pill-bad');
    $('#hero-swap-state').textContent = 'status API unreachable';
    $('#hero-gpu').textContent = 'GPU state unavailable';
    $('#hero-ram').textContent = 'RAM state unavailable';
    state.fd.data = null;
    renderFrontDoor();
  }
}

function renderStatus(s) {
  const swap = s.llama_swap || {};
  const services = s.services || {};
  const keys = ['memory', 'jspace', 'graph'];
  const onlineCount = keys.filter(k => services[k] && services[k].online).length;
  const runningIds = swap.running_ids || ((swap.running || []).map(r => r.model));
  const models = swap.models || [];
  const mode = detectMode(runningIds);
  const gpu = (s.system && s.system.gpu) || {};
  const ram = (s.system && s.system.ram) || {};
  const limitGb = ram.limit_gb || 19.2;
  const ramTotalGb = ram.total_gb || 32;

  const pill = $('#status-pill');
  if (swap.online && onlineCount === keys.length) setPill(pill, 'ALL SYSTEMS ONLINE', 'pill-ok');
  else if (swap.online || onlineCount > 0) setPill(pill, `${onlineCount + (swap.online ? 1 : 0)}/4 ONLINE`, 'pill-warn');
  else setPill(pill, 'STACK OFFLINE', 'pill-bad');

  $('#refresh-time').textContent = `Last refresh: ${s.time || '—'}`;

  const swapDot = $('#hero-swap-dot');
  swapDot.className = 'dot ' + (swap.online ? 'online' : 'offline');
  $('#hero-swap-state').textContent = swap.online
    ? `llama-swap online · ${runningIds.length} loaded`
    : 'llama-swap offline (port 8080)';

  const gpuOk = gpu.used_mib !== null && gpu.used_mib !== undefined;
  $('#hero-gpu-dot').className = 'dot ' + (gpuOk ? 'online' : 'offline');
  $('#hero-gpu').textContent = gpuOk ? `GPU ${fmtNum(gpu.used_mib)} / ${fmtNum(gpu.total_mib)} MiB` : 'GPU telemetry unavailable';
  const ramOk = ram.used_gb !== null && ram.used_gb !== undefined;
  $('#hero-ram-dot').className = 'dot ' + (ramOk ? 'online' : 'offline');
  $('#hero-ram').textContent = ramOk ? `RAM ${ram.used_gb} / ${ramTotalGb} GB` : 'RAM telemetry unavailable';

  $('#hero-mode').textContent = mode.name;
  $('#hero-mode-sub').textContent = mode.sub;
  const activeLetter = { 'Mode A': 'A', 'Mode B': 'B', 'Mode C': 'C', 'Mode D': 'D', 'Mode E': 'D' }[mode.name];
  $$('.plate-row').forEach(row => row.classList.toggle('is-active', row.dataset.mode === activeLetter));

  if (gpuOk) {
    $('#metric-gpu').textContent = `${fmtNum(gpu.used_mib)} MiB`;
    const gpuTotal = gpu.total_mib || 12288;
    const pct = Math.min(100, (gpu.used_mib / gpuTotal) * 100);
    $('#gpu-bar').style.width = pct.toFixed(1) + '%';
    const markMib = mode.name === 'Mode C' ? gpuTotal : 11250;
    const gpuMark = $('#gpu-mark');
    if (gpuMark) {
      gpuMark.style.left = Math.min(100, (markMib / gpuTotal) * 100).toFixed(2) + '%';
      gpuMark.title = `${fmtNum(markMib)} MiB working mark`;
    }
    const mark = markMib - gpu.used_mib;
    $('#gpu-text').textContent = `${fmtNum(gpu.free_mib)} MiB free · ${mark >= 0 ? mark + ' under' : Math.abs(mark) + ' over'} ${fmtNum(markMib)} mark${mode.name === 'Mode C' ? ' (card total)' : ''}`;
  } else {
    $('#metric-gpu').textContent = '—';
    $('#gpu-text').textContent = gpu.error ? `nvidia-smi: ${gpu.error}` : 'Telemetry unavailable';
  }
  if (ramOk) {
    $('#metric-ram').textContent = `${ram.used_gb} GB`;
    const pct = Math.min(100, (ram.used_gb / ramTotalGb) * 100);
    const bar = $('#ram-bar');
    bar.style.width = pct.toFixed(1) + '%';
    bar.className = 'bar-fill ram-fill';
    const ramMark = $('#ram-mark');
    if (ramMark) {
      const limitPct = Math.min(100, (limitGb / ramTotalGb) * 100).toFixed(1);
      ramMark.style.left = limitPct + '%';
      ramMark.title = `${limitPct}% of ${ramTotalGb} GB = ${limitGb} GB limit`;
    }
    const margin = (limitGb - ram.used_gb).toFixed(2);
    $('#ram-text').textContent = `${ramTotalGb} GB total · ${margin >= 0 ? margin + ' GB under' : Math.abs(margin).toFixed(2) + ' GB over'} ${limitGb} GB limit`;
  } else {
    $('#metric-ram').textContent = '—';
    $('#ram-text').textContent = 'RAM telemetry unavailable';
  }
  $('#metric-models').textContent = `${runningIds.length} / ${models.length}`;
  $('#models-text').textContent = swap.online
    ? (runningIds.length ? `Running: ${runningIds.join(', ')}` : 'No models loaded · front ready')
    : 'llama-swap is not running';
  $('#metric-mode').textContent = mode.name;
  $('#mode-text').textContent = mode.sub;

  renderModels(swap, models, runningIds);
  renderServices(services);
}

function swapOptionLabel(p) {
  const tools = p.tools === 'no' ? ' · tools: no' : (p.tools === 'yes' ? ' · tools: yes' : '');
  let extra = '';
  if (p.kind === 'local') {
    const ctxTxt = ctxSuffixForSelect(p.id);
    extra = ctxTxt ? ctxTxt : (p.context ? ' · ctx ' + p.context : '');
  } else if (p.kind === 'endpoint') {
    if (p.status === 'reachable') extra = ' · endpoint reachable';
    else if (p.status === 'unreachable') extra = ' · endpoint did not answer';
    else if (p.status === 'key_rejected') extra = ' · key refused';
    else if (p.status === 'untested') extra = ' · not tested';
    extra += ctxSuffixForSelect('endpoint:' + p.endpoint_id + ':' + p.model);
  }
  return (p.label || p.id || p.model || '') + tools + extra;
}
function openSwapDialog(appId, preselect) {
  const dlg = $('#swap-dialog');
  if (!dlg) return;
  state.swapAppId = appId;
  const sources = state.modelSources || {};
  const map = sources.map || {};
  const cur = map[appId] || { kind: 'shipped', model: appId };
  const detail = (sources.map_details || {})[appId] || null;
  const shippedInfo = MODEL_INFO[appId] || { label: appId };
  const shippedLabel = shippedInfo.label || appId;
  const title = $('#swap-title');
  if (title) title.textContent = 'Swap ' + appId;
  const curEl = $('#swap-current');
  if (curEl) {
    curEl.textContent = detail
      ? 'In use now: ' + (detail.name || detail.label) + ' (' + (detail.kind === 'local' ? 'local GGUF' : 'endpoint') + '). Shipped model: ' + shippedLabel + '.'
      : 'In use now: the shipped model ' + shippedLabel + '.';
  }
  const sel = $('#swap-target');
  if (!sel) return;
  const swapSearch = document.getElementById('swap-target-filter');
  if (swapSearch) swapSearch.value = '';
  sel.textContent = '';
  sel.append(el('option', { value: 'shipped' }, 'Swap back to shipped · ' + shippedLabel));
  const locals = (sources.pairs || []).filter(p => p.kind === 'local');
  if (locals.length) {
    const g = el('optgroup', { label: 'Local GGUF models' });
    for (const p of locals) g.append(el('option', { value: 'local:' + p.id }, swapOptionLabel(p)));
    sel.append(g);
  }
  const eps = (sources.pairs || []).filter(p => p.kind === 'endpoint');
  if (eps.length) {
    const g = el('optgroup', { label: 'Endpoint models' });
    for (const p of eps) g.append(el('option', { value: 'endpoint:' + p.endpoint_id + ':' + p.model }, swapOptionLabel(p)));
    sel.append(g);
  }
  let want = 'shipped';
  if (cur.kind === 'local') want = 'local:' + cur.model;
  else if (cur.kind === 'endpoint') want = 'endpoint:' + cur.endpoint_id + ':' + cur.model;
  const vals = Array.from(sel.options).map(o => o.value);
  const pickedNew = !!(preselect && vals.includes(preselect));
  if (pickedNew) want = preselect;
  sel.value = vals.includes(want) ? want : 'shipped';
  modelSearchSync('swap-target');
  const note = $('#swap-note');
  if (note) {
    note.textContent = pickedNew ? 'Picked the model you just added. Press Save swap to use it.'
      : (detail && detail.warning ? detail.warning : '');
    note.className = 'serving-note' + (!pickedNew && detail && detail.warning ? ' is-error' : '');
  }
  const back = $('#swap-back');
  if (back) back.disabled = cur.kind === 'shipped';
  if (typeof dlg.showModal === 'function') { if (!dlg.open) dlg.showModal(); }
}
function closeSwapDialog() {
  const dlg = $('#swap-dialog');
  if (dlg && dlg.open && typeof dlg.close === 'function') dlg.close();
  state.swapAppId = null;
}
async function swapApply(appId, body, clear) {
  const note = $('#swap-note');
  if (note) { note.textContent = clear ? 'Putting the shipped model back...' : 'Saving the swap...'; note.className = 'serving-note'; }
  try {
    const url = clear ? '/api/model-sources/map/clear' : '/api/model-sources/map';
    const res = await fetchJson(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(clear ? { app_id: appId } : body) });
    state.modelSources = res;
    const action = res.front_door_action || {};
    let notice = action.notice || 'Saved.';
    if (res.map_warning && notice.indexOf(res.map_warning) < 0) notice += ' ' + res.map_warning;
    if (!clear) notice += ' Chat and coding use this swap on the next message.';
    const modelsNote = $('#models-swap-note');
    if (modelsNote) { modelsNote.textContent = notice; modelsNote.className = 'serving-note' + (res.map_warning ? ' is-error' : ''); modelsNote.hidden = false; }
    const setNote = $('#model-map-note');
    if (setNote) { setNote.textContent = notice; setNote.className = 'settings-note' + (res.map_warning ? ' is-error' : ''); }
    showToast(notice);
    if (note) { note.textContent = notice; note.className = 'serving-note' + (res.map_warning ? ' is-error' : ''); }
    await loadEndpoints();
    await loadStatus(true);
    closeSwapDialog();
  } catch (e) {
    if (note) { note.textContent = e.message || 'Could not save the swap'; note.className = 'serving-note is-error'; }
    showToast(e.message || 'Could not save the swap', true);
  }
}
function bindSwapDialog() {
  const dlg = $('#swap-dialog');
  if (!dlg) return;
  const form = $('#swap-form');
  if (form) form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const appId = state.swapAppId;
    if (!appId) return;
    const sel = $('#swap-target');
    const val = sel ? sel.value : 'shipped';
    if (val === 'shipped') { await swapApply(appId, null, true); return; }
    let body = { app_id: appId, kind: 'shipped' };
    if (val.startsWith('local:')) body = { app_id: appId, kind: 'local', model: val.slice(6) };
    else if (val.startsWith('endpoint:')) {
      const rest = val.slice(9);
      const i = rest.indexOf(':');
      body = { app_id: appId, kind: 'endpoint', endpoint_id: rest.slice(0, i), model: rest.slice(i + 1) };
    }
    await swapApply(appId, body, false);
  });
  const back = $('#swap-back');
  if (back) back.addEventListener('click', async () => { if (state.swapAppId) await swapApply(state.swapAppId, null, true); });
  const cancel = $('#swap-cancel');
  if (cancel) cancel.addEventListener('click', closeSwapDialog);
  const addBtn = $('#swap-add');
  if (addBtn) addBtn.addEventListener('click', () => {
    const appId = state.swapAppId;
    if (!appId) return;
    closeSwapDialog();
    openModelAddPopup('swap', { returnSwap: appId });
  });
  dlg.addEventListener('click', (ev) => { if (ev.target === dlg) closeSwapDialog(); });
  dlg.addEventListener('close', () => { state.swapAppId = null; });
}

function editorInsideHasFocus(root) {
  const a = document.activeElement;
  return !!(root && a && root.contains(a) && /^(INPUT|SELECT|TEXTAREA)$/.test(a.tagName));
}
function editorDirtyInside(root) {
  if (!root) return false;
  if (editorInsideHasFocus(root)) return true;
  for (const inp of root.querySelectorAll('input, textarea')) {
    if (inp.dataset && inp.dataset.dirty === '1') return true;
  }
  return false;
}
function renderModels(swap, models, runningIds) {
  const grid = $('#models-grid');
  const summary = $('#models-summary');
  const modelSig = JSON.stringify([
    !!(swap && swap.online), (models || []).map(m => [m && m.id, m && m.status, m && m.name]),
    runningIds || [], state.modelSources && state.modelSources.map_details,
    state.contextLimits && state.contextLimits.targets
      ? state.contextLimits.targets.map(t => [t.key, t.max, t.context, t.user_set, t.source_text])
      : null
  ]);
  if (grid.children.length && editorDirtyInside(grid)) return;
  if (renderModels._sig === modelSig && grid.children.length) return;
  renderModels._sig = modelSig;
  grid.textContent = '';
  summary.textContent = '';
  const mapDetails = (state.modelSources && state.modelSources.map_details) || {};
  // Pass 140: hide exposed target duplicates and mode ids from the generic grid;
  // swapped slots show the exposed id plus the slot alias on their own card.
  const exposedDup = new Set();
  for (const [app, det] of Object.entries(mapDetails)) {
    if (det && det.exposed_id && det.exposed_id !== app) exposedDup.add(det.exposed_id);
  }
  const shownModels = (models || []).filter(m => {
    if (!m || !m.id) return false;
    if (/^bubba-[abcd]$/.test(m.id)) return false;
    const lm = (m.meta && m.meta.llamaswap) || {};
    if (lm.type === 'alias') return false;
    if (exposedDup.has(m.id)) return false;
    return true;
  });
  const byId = {};
  for (const m of shownModels) byId[m.id] = m;
  const ids = MODEL_ORDER.filter(id => byId[id]).concat(shownModels.map(m => m.id).filter(id => !MODEL_ORDER.includes(id)));
  const runningSet = new Set(runningIds);

  if (!swap.online) {
    summary.append(
      el('span', { class: 'summary-tag' }, el('i', { class: 'dot offline' }), 'front door not running'),
      el('span', { class: 'summary-tag' }, 'expected at 127.0.0.1:8080')
    );
    grid.append(el('article', { class: 'model-card' },
      el('div', { class: 'model-top' }, el('div', {}, el('div', { class: 'model-id' }, 'llama-swap'), el('div', { class: 'model-name' }, 'Front door not running'))),
      el('p', { class: 'model-role' }, 'Press Start serving in the Serving box above to see all seven model IDs and their live status here.')
    ));
  } else {
    summary.append(
      el('span', { class: 'summary-tag' }, el('i', { class: 'dot online' }), 'front online'),
      el('span', { class: 'summary-tag' }, `${shownModels.length} models`),
      el('span', { class: 'summary-tag' }, `${runningIds.length} loaded`),
      el('span', { class: 'summary-tag' }, swap.health && swap.health.http_status ? `health ${swap.health.http_status} · ${fmtMs(swap.health.elapsed_ms)}` : 'health ok')
    );
    if (!shownModels.length) {
      grid.append(el('article', { class: 'model-card' }, el('p', { class: 'model-role' }, 'llama-swap returned no models.')));
    }
  }

  const mappedCount = Object.keys(mapDetails).length;
  if (swap.online && mappedCount) summary.append(el('span', { class: 'summary-tag' }, `${mappedCount} swapped`));
  for (const id of ids) {
    const m = byId[id] || { id, name: id, status: 'unloaded' };
    const info = MODEL_INFO[id] || { label: m.name || id, ctx: null, mode: null, group: m.group || null, role: '' };
    const detail = mapDetails[id] || null;
    const statusRaw = String(m.status || 'unloaded').toLowerCase();
    const isReady = statusRaw === 'ready' || statusRaw === 'loaded';
    const isLoading = statusRaw === 'loading' || statusRaw === 'starting';
    const dotCls = isReady ? 'ready' : isLoading ? 'loading' : 'idle';
    const shownName = detail ? (detail.name || info.label) : (m.name || info.label);
    const exposedId = (detail && detail.exposed_id) ? detail.exposed_id : id;
    const hasAlias = !!(detail && exposedId !== id);
    const card = el('article', { class: 'model-card' + (isReady ? ' ready' : isLoading ? ' loading' : '') },
      el('div', { class: 'model-top' },
        el('div', {},
          el('div', { class: 'model-id' }, exposedId),
          hasAlias ? el('div', { class: 'model-alias', 'data-alias': id }, 'alias: ' + id) : null,
          el('div', { class: 'model-name' }, shownName)
        ),
        el('span', { class: 'status-pill ' + (isReady ? 'ready' : isLoading ? 'loading' : '') },
          el('i', { class: 'dot ' + dotCls }), statusRaw)
      )
    );
    const meta = el('div', { class: 'model-meta' });
    if (detail) {
      meta.append(el('span', { class: 'meta-tag swap-tag' }, detail.kind === 'local' ? 'swapped · local GGUF' : 'swapped · endpoint'));
      if (hasAlias) meta.append(el('span', { class: 'meta-tag swap-tag' }, 'alias ' + id));
      if (detail.kind === 'local') {
        if (detail.context) meta.append(el('span', { class: 'meta-tag' }, `ctx ${detail.context}`));
        if (detail.quant) meta.append(el('span', { class: 'meta-tag' }, String(detail.quant)));
        if (detail.size_text) meta.append(el('span', { class: 'meta-tag' }, detail.size_text));
        if (detail.vision) meta.append(el('span', { class: 'meta-tag' }, 'vision'));
      } else {
        if (detail.model) meta.append(el('span', { class: 'meta-tag' }, 'model ' + detail.model));
        const st = detail.status || 'untested';
        const stText = st === 'reachable' ? 'endpoint reachable' : st === 'unreachable' ? 'endpoint did not answer' : st === 'key_rejected' ? 'key refused' : 'endpoint not tested';
        meta.append(el('span', { class: 'meta-tag' }, stText));
      }
      meta.append(el('span', { class: 'meta-tag' }, 'tools ' + (detail.tools || 'unknown')));
    } else {
      if (info.ctx) meta.append(el('span', { class: 'meta-tag' }, `ctx ${info.ctx}`));
      if (info.mode) meta.append(el('span', { class: 'meta-tag mode' }, info.mode));
      if (info.group) meta.append(el('span', { class: 'meta-tag' }, info.group));
    }
    const ctxMaxTxt = contextMaxForApp(id);
    if (ctxMaxTxt) meta.append(el('span', { class: 'meta-tag ctx-max' }, ctxMaxTxt));
    if (runningSet.has(id)) meta.append(el('span', { class: 'meta-tag' }, 'running now'));
    card.append(meta);
    card.append(el('div', { class: 'model-ctx-slot', 'data-ctx-slot': 'front:' + id }));
    if (detail) {
      if (detail.kind === 'endpoint' && detail.base_url) card.append(el('p', { class: 'model-role model-swap-source' }, detail.base_url));
      if (detail.id_note) card.append(el('p', { class: 'model-swap-warning', role: 'note' }, detail.id_note));
      if (detail.warning) card.append(el('p', { class: 'model-swap-warning', role: 'status' }, detail.warning));
      if (detail.tools === 'no') card.append(el('p', { class: 'model-tools-note', role: 'note' }, detail.tools_note || 'This model cannot call tools. Tool use is turned off for replies with this model.'));
      card.append(el('p', { class: 'model-role' }, 'Was: ' + (info.label || info.role || id) + '. Chat and coding use this swapped model on the next message.'));
    } else if (info.role) {
      card.append(el('p', { class: 'model-role' }, info.role));
      if (info.tools === false) card.append(el('p', { class: 'model-tools-note', role: 'note' }, 'This model cannot call tools.'));
    }
    const actions = el('div', { class: 'model-actions' });
    const swapBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button', 'aria-label': 'Swap ' + id + ' to a local GGUF or endpoint model' }, 'Swap');
    swapBtn.addEventListener('click', () => openSwapDialog(id));
    actions.append(swapBtn);
    if (detail) {
      const backBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button', 'aria-label': 'Swap ' + id + ' back to the shipped model' }, 'Swap back');
      backBtn.addEventListener('click', () => swapApply(id, null, true));
      actions.append(backBtn);
    }
    card.append(actions);
    grid.append(card);
  }

  fillModelContextControls();
  renderModeModels();
  const unload = $('#unload-btn');
  unload.disabled = !(swap.online && runningIds.length);
  unload.title = unload.disabled ? 'No models are loaded, so there is nothing to unload.' : 'Unload every loaded model from llama-swap';
  if (!state.unloadArmed) unload.textContent = 'Unload llama-swap models';
}

function renderServices(services) {
  const grid = $('#services-grid');
  grid.textContent = '';
  for (const key of ['memory', 'jspace', 'graph']) {
    const meta = SERVICE_META[key];
    const svc = services[key] || { online: false };
    const stats = svc.stats || {};
    const tools = svc.tools || [];
    const card = el('article', { class: 'service-card ' + key },
      el('div', { class: 'service-head' },
        el('div', { class: 'service-icon', html: meta.icon }),
        el('div', {},
          el('div', { class: 'service-title' }, meta.title),
          el('div', { class: 'service-sub' }, meta.sub)
        ),
        el('span', { class: 'service-state status-pill ' + (svc.online ? 'ready' : '') },
          el('i', { class: 'dot ' + (svc.online ? 'online' : 'offline') }), svc.online ? 'online' : 'offline')
      ),
      el('p', { class: 'service-desc' }, meta.desc)
    );
    const statGrid = el('div', { class: 'service-stats' });
    const boxes = [];
    if (key === 'memory') {
      const c = stats.counts || {};
      boxes.push(['Facts', fmtNum(c.facts)], ['Episodes', fmtNum(c.episodes)],
        ['Chunks', fmtNum(c.chunks)], ['DB size', fmtBytes(stats.db_bytes)]);
    } else if (key === 'jspace') {
      boxes.push(['Workspaces', fmtNum(stats.workspaces)], ['Steps', fmtNum(stats.total_steps)],
        ['Data', fmtBytes(stats.data_bytes)], ['Requests', fmtNum(stats.request_count)]);
    } else {
      boxes.push(['Notes', fmtNum(stats.notes)], ['Links', fmtNum(stats.links)],
        ['Searches', fmtNum(stats.searches)], ['DB size', fmtBytes(stats.database_bytes)]);
    }
    for (const [label, value] of boxes) {
      statGrid.append(el('div', { class: 'stat-box' }, el('span', {}, label), el('strong', {}, value)));
    }
    card.append(statGrid);
    if (tools.length) {
      const toolWrap = el('div', { class: 'service-tools' });
      for (const t of tools) toolWrap.append(el('span', { class: 'tool-tag' }, t));
      card.append(toolWrap);
    }
    const details = [];
    if (svc.online) {
      details.push(`health ${svc.health_status || 200}${svc.health_elapsed_ms != null ? ' · ' + fmtMs(svc.health_elapsed_ms) : ''}`);
      if (key === 'memory') {
        const mgr = stats.manager || {};
        const raw = mgr.loaded || mgr.loaded_names || mgr.loaded_models || (Array.isArray(mgr.children) ? mgr.children.map(x => x.name || x.alias || x) : []);
        const loaded = Array.isArray(raw) ? raw : (raw && typeof raw === 'object' ? Object.keys(raw) : []);
        if (loaded.length) details.push(`models loaded: ${loaded.join(', ')}`); else if (mgr && typeof mgr === 'object' && Object.prototype.hasOwnProperty.call(mgr, 'gpu_pair_loaded')) details.push('memory models idle');
      }
      if (stats.database) details.push(stats.database);
      else if (stats.data_dir) details.push(stats.data_dir);
      if (stats.model_weights) details.push('weights: none');
    } else {
      details.push(svc.error || 'service not running');
      details.push(svc.url || '');
    }
    card.append(el('p', { class: 'service-foot' }, details.join(' · ')));
    grid.append(card);
  }
}

/* ---------------- Graph rendering ---------------- */

async function loadGraph() {
  if (state.siteClosed) return;
  try {
    const g = await fetchJson('/api/graph');
    renderGraph(g);
  } catch (e) {
    $('#graph-summary').textContent = 'Graph read failed: ' + e.message;
    $('#graph-path').textContent = '';
    $('#graph-notes').textContent = '';
  }
}

function renderGraph(g) {
  const summary = $('#graph-summary');
  const pathWrap = $('#graph-path');
  const notesWrap = $('#graph-notes');
  summary.textContent = '';
  pathWrap.textContent = '';
  notesWrap.textContent = '';
  if (!g || g.available === false) {
    summary.append(el('span', { class: 'summary-tag' }, el('i', { class: 'dot offline' }), 'graph database not found'));
    notesWrap.append(el('p', { class: 'graph-empty' }, g && g.message ? g.message : 'No graph data yet. Add notes with the graph service on port 8088.'));
    return;
  }
  summary.append(
    el('span', { class: 'summary-tag' }, el('i', { class: 'dot online' }), 'read-only snapshot'),
    el('span', { class: 'summary-tag' }, `${fmtNum(g.note_count)} notes`),
    el('span', { class: 'summary-tag' }, `${fmtNum(g.link_count)} links`),
    el('span', { class: 'summary-tag' }, fmtBytes(g.database_bytes)),
    el('span', { class: 'summary-tag' }, g.database || 'graph/graph.db')
  );
  const notesById = {};
  for (const n of (g.notes || [])) notesById[n.id] = n;
  const path = g.two_hop_path;
  if (path && path.titles && path.titles.length > 1) {
    const ids = path.node_ids || [];
    path.steps.forEach((step, i) => {
      const nodeId = ids[i];
      const note = notesById[nodeId] || {};
      pathWrap.append(el('div', { class: 'graph-node hop-' + i },
        el('div', { class: 'graph-hop' }, `HOP ${i}`),
        el('div', { class: 'graph-title' }, path.titles[i]),
        el('div', { class: 'graph-text' }, note.text || step.from || '')
      ));
      pathWrap.append(el('div', { class: 'graph-arrow' },
        el('span', {}, step.relation),
        el('span', { class: 'arrow-line' }, '──▶')
      ));
    });
    const lastIdx = path.titles.length - 1;
    const lastNote = notesById[ids[lastIdx]] || {};
    pathWrap.append(el('div', { class: 'graph-node hop-' + lastIdx },
      el('div', { class: 'graph-hop' }, `HOP ${lastIdx} · END`),
      el('div', { class: 'graph-title' }, path.titles[lastIdx]),
      el('div', { class: 'graph-text' }, lastNote.text || '')
    ));
  } else {
    pathWrap.append(el('p', { class: 'graph-empty' }, 'No linked path with two or more notes yet.'));
  }
  for (const n of (g.notes || [])) {
    const card = el('div', { class: 'note-card' },
      el('div', { class: 'note-title' }, n.title),
      el('div', { class: 'note-text' }, n.text)
    );
    if (Array.isArray(n.tags) && n.tags.length) {
      const tagWrap = el('div', { class: 'note-tags' });
      for (const t of n.tags) tagWrap.append(el('span', { class: 'tool-tag' }, t));
      card.append(tagWrap);
    }
    notesWrap.append(card);
  }
}

/* ---------------- Folders and setup ---------------- */

async function loadFolders() {
  if (state.siteClosed) return;
  try {
    const data = await fetchJson('/api/paths');
    state.folders = data;
    renderFolders(data);
  } catch (e) {
    $('#folders-summary').textContent = 'Could not read folders: ' + e.message;
    $('#folders-list').textContent = '';
  }
}

function folderStateText(f) {
  if (!f.exists) return 'Folder not found';
  if (!f.is_dir) return 'Path is not a folder';
  if (!f.writable) return 'Folder is not writable';
  return 'Folder exists and is writable';
}

function renderFolders(data) {
  const summary = $('#folders-summary');
  const list = $('#folders-list');
  summary.textContent = '';
  list.textContent = '';
  summary.append(
    el('span', { class: 'summary-tag' }, el('i', { class: 'dot online' }), 'saved in config/paths.json'),
    el('span', { class: 'summary-tag' }, 'main folder: ' + (data.root || '—'))
  );
  const order = data.keys || [];
  const folders = data.folders || {};
  for (const key of order) {
    const f = folders[key];
    if (!f) continue;
    const input = el('input', { class: 'folder-input', type: 'text', value: f.path || '', spellcheck: false, 'aria-label': f.label + ' path' });
    const valText = (key === 'root' && String(f.value || '') === '.') ? '. = the install folder' : (f.value || '');
    const stateLine = el('div', { class: 'folder-state' },
      el('span', { class: f.exists && f.is_dir && f.writable ? 'ok' : 'bad' }, folderStateText(f)),
      ' · ' + valText
    );
    const row = el('div', { class: 'folder-row', dataset: { key } },
      el('div', { class: 'folder-name' }, el('strong', {}, f.label), el('small', {}, key === 'root' ? 'main folder' : 'folder')),
      input,
      el('div', { class: 'folder-actions' },
        el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => openBrowser(key) }, 'Browse'),
        el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: () => saveFolder(key, input, stateLine) }, 'Save')
      ),
      stateLine
    );
    list.append(row);
  }
}

async function saveFolder(key, input, stateLine) {
  const value = input.value.trim();
  if (!value) { showToast('Type a folder path first.', true); return; }
  stateLine.textContent = 'Checking folder...';
  try {
    const res = await fetchJson('/api/paths', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key, path: value })
    });
    state.folders = res;
    renderFolders(res);
    showToast(res.note || 'Folder saved.');
  } catch (e) {
    stateLine.textContent = '';
    stateLine.append(el('span', { class: 'bad' }, e.message || 'Could not save folder'));
    showToast(e.message || 'Could not save folder', true);
  }
}

function openBrowser(key) {
  state.browserKey = key;
  const f = (state.folders && state.folders.folders || {})[key];
  const start = f ? f.path : '';
  $('#folder-browser').hidden = false;
  browseTo(start);
}

function browseTo(path) {
  const box = $('#folder-browser');
  const url = '/api/paths/browse' + (path ? '?path=' + encodeURIComponent(path) : '');
  fetchJson(url).then(data => renderBrowser(data)).catch(e => {
    box.textContent = '';
    box.append(el('p', { class: 'folder-state' }, el('span', { class: 'bad' }, e.message || 'Could not open folder')));
  });
}

function renderBrowser(data) {
  const box = $('#folder-browser');
  box.textContent = '';
  const input = el('input', { type: 'text', value: data.path || '', spellcheck: false, 'aria-label': 'Folder path' });
  const go = () => browseTo(input.value.trim());
  const head = el('div', { class: 'folder-browser-head' },
    el('strong', {}, 'Pick a folder for ' + ((state.folders && state.folders.folders && state.folders.folders[state.browserKey] || {}).label || state.browserKey)),
    input,
    el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: go }, 'Open'),
    data.parent ? el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => browseTo(data.parent) }, 'Up one level') : null,
    el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: () => {
      const row = $('.folder-row[data-key="' + state.browserKey + '"]');
      if (row) { const inp = row.querySelector('.folder-input'); if (inp) inp.value = data.path; }
      box.hidden = true;
      showToast('Folder picked. Press Save to store it.');
    } }, 'Use this folder'),
    el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => { box.hidden = true; } }, 'Close')
  );
  box.append(head);
  const list = el('div', { class: 'folder-browser-list' });
  for (const d of (data.drives || [])) {
    list.append(el('button', { type: 'button', onclick: () => browseTo(d) }, 'Drive ' + d));
  }
  for (const f of (data.folders || [])) {
    list.append(el('button', { type: 'button', onclick: () => browseTo(f.path) }, f.name + '/'));
  }
  if (!(data.folders || []).length) list.append(el('span', { class: 'folder-state' }, 'No subfolders here.'));
  box.append(list);
}


/* ---------------- Pass 142e: safe Markdown replies, copy buttons, model search ---------------- */

const MD_LINK_RE = /^(https?:\/\/|mailto:)/i;

function mdSafeUrl(raw) {
  const u = String(raw || '').trim();
  if (!u) return '';
  if (/[\u0000-\u001f\u007f\s]/.test(u)) return '';
  return MD_LINK_RE.test(u) ? u : '';
}

function mdStripTags(text) {
  return String(text == null ? '' : text).replace(/<[^>]*>/g, '');
}

function mdInlineNodes(text, depth) {
  const out = [];
  const s = String(text == null ? '' : text);
  const d = depth || 0;
  let i = 0;
  let buf = '';
  const flush = () => { if (buf) { out.push(document.createTextNode(buf)); buf = ''; } };
  while (i < s.length) {
    const ch = s[i];
    if (ch === '`') {
      const m = /^(`+)/.exec(s.slice(i));
      const ticks = m[1];
      const end = s.indexOf(ticks, i + ticks.length);
      if (end > i) {
        flush();
        out.push(el('code', { class: 'md-inline-code' }, s.slice(i + ticks.length, end)));
        i = end + ticks.length;
        continue;
      }
    }
    if (ch === '[' && d < 3) {
      const close = s.indexOf('](', i + 1);
      if (close > i) {
        const endParen = s.indexOf(')', close + 2);
        if (endParen > close) {
          const rawUrl = s.slice(close + 2, endParen).trim();
          const url = mdSafeUrl(rawUrl);
          flush();
          if (url) {
            const a = el('a', { href: url, target: '_blank', rel: 'noopener noreferrer', class: 'md-link' });
            for (const n of mdInlineNodes(s.slice(i + 1, close), d + 1)) a.appendChild(n);
            if (!a.childNodes.length) a.textContent = url;
            out.push(a);
          } else {
            out.push(document.createTextNode(mdStripTags(s.slice(i + 1, close)) + ' (link not allowed)'));
          }
          i = endParen + 1;
          continue;
        }
      }
    }
    if ((ch === '*' || ch === '_') && d < 3) {
      const two = s.slice(i, i + 2);
      const uOpen = (i === 0 || /[\s(\[{>*~]/.test(s[i - 1] || ''));
      const uClose = (pos) => pos + 2 >= s.length || !/[A-Za-z0-9]/.test(s[pos + 2] || '');
      if (two === '**' || (two === '__' && uOpen)) {
        const end = s.indexOf(two, i + 2);
        if (end > i + 2 && (two === '**' || uClose(end))) {
          flush();
          out.push(el('strong', {}, ...mdInlineNodes(s.slice(i + 2, end), d + 1)));
          i = end + 2;
          continue;
        }
      }
      if (ch === '*' || (ch === '_' && uOpen)) {
        const end = s.indexOf(ch, i + 1);
        if (end > i + 1 && (ch === '*' || (end + 1 >= s.length || !/[A-Za-z0-9]/.test(s[end + 1] || '')))) {
          flush();
          out.push(el('em', {}, ...mdInlineNodes(s.slice(i + 1, end), d + 1)));
          i = end + 1;
          continue;
        }
      }
    }
    buf += ch;
    i++;
  }
  flush();
  return out;
}

function mdInlinePlain(text) {
  const s = String(text == null ? '' : text);
  let out = '';
  let i = 0;
  while (i < s.length) {
    const ch = s[i];
    if (ch === '`') {
      const m = /^(`+)/.exec(s.slice(i));
      const ticks = m[1];
      const end = s.indexOf(ticks, i + ticks.length);
      if (end > i) { out += s.slice(i + ticks.length, end); i = end + ticks.length; continue; }
    }
    if (ch === '[') {
      const close = s.indexOf('](', i + 1);
      if (close > i) {
        const endParen = s.indexOf(')', close + 2);
        if (endParen > close) {
          if (mdSafeUrl(s.slice(close + 2, endParen))) out += mdInlinePlain(s.slice(i + 1, close)) + ' (' + s.slice(close + 2, endParen).trim() + ')';
          else out += mdStripTags(s.slice(i + 1, close)) + ' (link not allowed)';
          i = endParen + 1;
          continue;
        }
      }
    }
    const two = s.slice(i, i + 2);
    const uOpen = (i === 0 || /[\s(\[{>*~]/.test(s[i - 1] || ''));
    if (two === '**' || (two === '__' && uOpen)) {
      const end = s.indexOf(two, i + 2);
      if (end > i + 2 && (two === '**' || end + 2 >= s.length || !/[A-Za-z0-9]/.test(s[end + 2] || ''))) {
        out += mdInlinePlain(s.slice(i + 2, end)); i = end + 2; continue;
      }
    }
    if (ch === '*' || (ch === '_' && uOpen)) {
      const end = s.indexOf(ch, i + 1);
      if (end > i + 1 && (ch === '*' || end + 1 >= s.length || !/[A-Za-z0-9]/.test(s[end + 1] || ''))) {
        out += mdInlinePlain(s.slice(i + 1, end)); i = end + 1; continue;
      }
    }
    out += ch;
    i++;
  }
  return out;
}

function mdSplitFence(line) {
  const m = /^\s*(`{3,}|~{3,})\s*([^\s`]*)\s*$/.exec(line);
  if (!m) return null;
  return { fence: m[1], lang: String(m[2] || '').toLowerCase() };
}

function mdIsTableSep(line) {
  return /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(String(line || ''));
}

function mdParseBlocks(text) {
  const lines = String(text == null ? '' : text).replace(/\r\n?/g, '\n').split('\n');
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const fence = mdSplitFence(line);
    if (fence) {
      const fchar = fence.fence[0];
      const flen = fence.fence.length;
      const codeLines = [];
      let j = i + 1;
      while (j < lines.length) {
        const close = /^\s*(`{3,}|~{3,})\s*$/.exec(lines[j]);
        if (close && close[1][0] === fchar && close[1].length >= flen) { j++; break; }
        codeLines.push(lines[j]);
        j++;
      }
      blocks.push({ type: 'code', lang: fence.lang, lines: codeLines });
      i = j;
      continue;
    }
    if (!line.trim()) { i++; continue; }
    let m = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/.exec(line);
    if (m) { blocks.push({ type: 'heading', level: m[1].length, text: m[2] }); i++; continue; }
    if (/^\s{0,3}([-*_])\s*(?:\1\s*){2,}$/.test(line)) { blocks.push({ type: 'hr' }); i++; continue; }
    if (line.includes('|') && i + 1 < lines.length && mdIsTableSep(lines[i + 1])) {
      const parseRow = (l) => {
        let t = String(l).trim();
        if (t.startsWith('|')) t = t.slice(1);
        if (t.endsWith('|')) t = t.slice(0, -1);
        return t.split('|').map(c => c.trim());
      };
      const header = parseRow(line);
      const aligns = parseRow(lines[i + 1]).map(c => (c.startsWith(':') && c.endsWith(':') ? 'center' : (c.endsWith(':') ? 'right' : 'left')));
      const rows = [];
      let j = i + 2;
      while (j < lines.length && lines[j].trim() && lines[j].includes('|')) { rows.push(parseRow(lines[j])); j++; }
      blocks.push({ type: 'table', header, aligns, rows });
      i = j;
      continue;
    }
    if (/^\s{0,3}(?:[-*+]|\d+[.)])\s+/.test(line)) {
      const ordered = /^\s{0,3}\d+[.)]\s+/.test(line);
      const re = ordered ? /^\s{0,3}\d+[.)]\s+(.*)$/ : /^\s{0,3}[-*+]\s+(.*)$/;
      const items = [];
      let j = i;
      while (j < lines.length) {
        const mm = re.exec(lines[j]);
        if (mm) { items.push(mm[1]); j++; continue; }
        if (items.length && lines[j].trim() && /^\s{2,}/.test(lines[j])) { items[items.length - 1] += ' ' + lines[j].trim(); j++; continue; }
        break;
      }
      blocks.push({ type: 'list', ordered, items });
      i = j;
      continue;
    }
    if (/^\s{0,3}>\s?/.test(line)) {
      const qLines = [];
      let j = i;
      while (j < lines.length && /^\s{0,3}>\s?/.test(lines[j])) { qLines.push(lines[j].replace(/^\s{0,3}>\s?/, '')); j++; }
      blocks.push({ type: 'quote', text: qLines.join('\n') });
      i = j;
      continue;
    }
    const para = [];
    let j = i;
    while (j < lines.length && lines[j].trim()) {
      const l = lines[j];
      if (j > i && (mdSplitFence(l) || /^\s{0,3}#{1,6}\s+/.test(l) || /^\s{0,3}(?:[-*+]|\d+[.)])\s+/.test(l) || /^\s{0,3}>\s?/.test(l))) break;
      if (j > i && l.includes('|') && j + 1 < lines.length && mdIsTableSep(lines[j + 1])) break;
      para.push(l);
      j++;
    }
    blocks.push({ type: 'paragraph', lines: para });
    i = j;
  }
  return blocks;
}

function mdCodeMeta(lang, lines) {
  const l = String(lang || '').toLowerCase();
  const nonEmpty = (lines || []).filter(x => String(x).trim() !== '');
  const promptRe = /^\s*[\w.-]+@[\w.-]+:[^$\n]*[$#]\s/;
  const first = nonEmpty.length ? nonEmpty[0] : '';
  const diffLang = ['diff', 'patch', 'udiff'].includes(l);
  const cmdLang = ['bash', 'sh', 'shell', 'zsh', 'console', 'cmd', 'powershell', 'ps1'].includes(l);
  const looksDiff = !l && nonEmpty.some(x => /^(@@|\+\+\+|---|diff |index )/.test(x))
    && nonEmpty.some(x => /^[+-]/.test(x));
  if (diffLang || looksDiff) return { kind: 'diff', label: 'Diff' };
  if (promptRe.test(first) && (!l || cmdLang)) return { kind: 'command', label: 'Command' };
  if (l) return { kind: 'code', label: l };
  return { kind: 'code', label: 'Code' };
}

function mdBuildCodeBlock(b) {
  const meta = mdCodeMeta(b.lang, b.lines);
  const codeText = b.lines.join('\n');
  const wrap = el('div', { class: 'md-code md-code-' + meta.kind });
  const copyBtn = el('button', { type: 'button', class: 'md-copy', 'aria-label': 'Copy code block' }, 'Copy');
  const head = el('div', { class: 'md-code-head' },
    el('span', { class: 'md-code-lang' }, meta.label), copyBtn);
  const pre = el('pre', { class: 'md-pre' });
  const code = el('code', { class: 'md-code-text' });
  if (meta.kind === 'diff') {
    b.lines.forEach((ln, idx) => {
      let cls = 'md-line';
      if (/^@@/.test(ln)) cls += ' md-diff-hunk';
      else if (/^(\+\+\+|---|diff |index )/.test(ln)) cls += ' md-diff-meta';
      else if (/^\+/.test(ln)) cls += ' md-diff-add';
      else if (/^-/.test(ln)) cls += ' md-diff-del';
      code.append(el('span', { class: cls }, ln));
      if (idx < b.lines.length - 1) code.append('\n');
    });
  } else if (meta.kind === 'command') {
    const promptRe = /^(\s*[\w.-]+@[\w.-]+:[^$\n]*[$#]\s)(.*)$/;
    b.lines.forEach((ln, idx) => {
      const m = promptRe.exec(ln);
      if (m) code.append(el('span', { class: 'md-line' }, el('span', { class: 'md-cmd-prompt' }, m[1]), m[2]));
      else code.append(el('span', { class: 'md-line' }, ln));
      if (idx < b.lines.length - 1) code.append('\n');
    });
  } else {
    code.textContent = codeText;
  }
  pre.append(code);
  wrap.append(head, pre);
  wireCopyButton(copyBtn, () => codeText, 'Copy');
  return wrap;
}

function mdRenderBlocks(blocks) {
  const frag = document.createDocumentFragment();
  for (const b of blocks) {
    if (b.type === 'heading') {
      const h = el('h' + Math.min(4, b.level + 1), { class: 'md-h md-h' + b.level }, ...mdInlineNodes(b.text, 0));
      frag.append(h);
    } else if (b.type === 'paragraph') {
      const p = el('p', { class: 'md-p' });
      b.lines.forEach((ln, idx) => {
        p.append(...mdInlineNodes(ln, 0));
        if (idx < b.lines.length - 1) p.append(el('br'));
      });
      frag.append(p);
    } else if (b.type === 'code') {
      frag.append(mdBuildCodeBlock(b));
    } else if (b.type === 'list') {
      const list = el(b.ordered ? 'ol' : 'ul', { class: 'md-list' });
      for (const it of b.items) list.append(el('li', {}, ...mdInlineNodes(it, 0)));
      frag.append(list);
    } else if (b.type === 'table') {
      const table = el('table', { class: 'md-table' });
      const thead = el('thead');
      const trh = el('tr');
      b.header.forEach(c => trh.append(el('th', {}, ...mdInlineNodes(c, 0))));
      thead.append(trh);
      table.append(thead);
      const tbody = el('tbody');
      for (const row of b.rows) {
        const tr = el('tr');
        for (let ci = 0; ci < b.header.length; ci++) tr.append(el('td', {}, ...mdInlineNodes(row[ci] || '', 0)));
        tbody.append(tr);
      }
      table.append(tbody);
      frag.append(table);
    } else if (b.type === 'quote') {
      frag.append(el('blockquote', { class: 'md-quote' }, ...mdInlineNodes(b.text, 0)));
    } else if (b.type === 'hr') {
      frag.append(el('hr', { class: 'md-hr' }));
    }
  }
  return frag;
}

function renderReplyMarkdown(text) {
  return mdRenderBlocks(mdParseBlocks(text));
}

function replyPlainText(text) {
  const blocks = mdParseBlocks(text);
  const parts = [];
  for (const b of blocks) {
    if (b.type === 'code') parts.push(b.lines.join('\n'));
    else if (b.type === 'heading') parts.push(mdInlinePlain(b.text));
    else if (b.type === 'paragraph') parts.push(b.lines.map(l => mdInlinePlain(l)).join('\n'));
    else if (b.type === 'list') parts.push(b.items.map((it, ix) => (b.ordered ? (ix + 1) + '. ' : '\u2022 ') + mdInlinePlain(it)).join('\n'));
    else if (b.type === 'table') parts.push([b.header, ...b.rows].map(r => r.map(c => mdInlinePlain(c)).join(' | ')).join('\n'));
    else if (b.type === 'quote') parts.push(mdInlinePlain(b.text));
  }
  return parts.join('\n\n');
}

async function copyTextToClipboard(text) {
  const t = String(text == null ? '' : text);
  if (!t) return false;
  if (!t.trim()) return false;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(t);
      return true;
    }
  } catch (_) { /* blocked or not allowed: use the plain copy path */ }
  try {
    const ta = document.createElement('textarea');
    ta.value = t;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-1000px';
    ta.style.left = '-1000px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { ta.setSelectionRange(0, t.length); } catch (_) { /* optional */ }
    const ok = document.execCommand('copy');
    ta.remove();
    return !!ok;
  } catch (_) { return false; }
}

function wireCopyButton(btn, getText, normalLabel) {
  if (!btn) return;
  const label = normalLabel || 'Copy';
  btn.addEventListener('click', async (ev) => {
    if (ev) { ev.preventDefault(); ev.stopPropagation(); }
    let text = '';
    try { text = typeof getText === 'function' ? getText() : getText; } catch (_) { text = ''; }
    const ok = await copyTextToClipboard(text);
    if (ok) {
      btn.textContent = 'Copied';
      btn.classList.add('is-copied');
      clearTimeout(btn._copyTimer);
      btn._copyTimer = setTimeout(() => {
        btn.textContent = label;
        btn.classList.remove('is-copied');
      }, 1500);
    } else {
      showToast('Could not copy. Select the text and press Ctrl+C.', true);
    }
  });
}

function wireReplyCopy(foot, text) {
  const btn = foot ? foot.querySelector('.reply-copy') : null;
  if (!btn) return;
  wireCopyButton(btn, () => replyPlainText(text == null ? '' : text), 'Copy');
}

function appendReplyCopyFoot(msg, text) {
  const foot = el('div', { class: 'reply-foot reply-foot-copy' });
  const row = el('div', { class: 'reply-votes' });
  const btn = el('button', { type: 'button', class: 'btn btn-ghost btn-xs reply-copy', 'aria-label': 'Copy reply text' }, 'Copy');
  row.append(btn);
  foot.append(row);
  msg.append(foot);
  wireCopyButton(btn, () => replyPlainText(text == null ? '' : text), 'Copy');
  return foot;
}

function scheduleStreamRender(s) {
  if (!s || s.renderPending) return;
  s.renderPending = true;
  const raf = (typeof window !== 'undefined' && window.requestAnimationFrame)
    ? window.requestAnimationFrame.bind(window)
    : (fn => setTimeout(fn, 16));
  raf(() => {
    s.renderPending = false;
    if (!s.msg || !s.msg.isConnected) return;
    const bubble = s.msg.querySelector('.msg-bubble');
    if (!bubble) return;
    const box = s.msg.parentElement;
    const nearBottom = box ? (box.scrollHeight - box.scrollTop - box.clientHeight < 80) : true;
    bubble.textContent = '';
    bubble.append(renderReplyMarkdown(s.partial || ''));
    if (nearBottom && box) {
      const oldBehavior = box.style.scrollBehavior;
      box.style.scrollBehavior = 'auto';
      box.scrollTop = box.scrollHeight;
      box.style.scrollBehavior = oldBehavior;
    }
  });
}

/* Model picker: search lives inside the dropdown and filters by model name or value. */
const MODEL_SEARCH_IDS = ['chat-model', 'cw-chat-model', 'agents-model', 'agents-new-model', 'swap-target'];

function modelPickMatch(text, value, query) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return true;
  return String(text || '').toLowerCase().includes(q) || String(value || '').toLowerCase().includes(q);
}

function modelPickFilterGroups(groups, query) {
  const out = [];
  for (const g of (groups || [])) {
    const opts = (g.options || []).filter(o => modelPickMatch(o.text, o.value, query));
    if (opts.length) out.push({ label: g.label || '', options: opts });
  }
  return out;
}

function modelSearchSnapshot(sel) {
  if (!sel) return;
  const groups = [];
  for (const node of Array.from(sel.children)) {
    if (node.tagName === 'OPTGROUP') {
      groups.push({
        label: node.getAttribute('label') || '',
        options: Array.from(node.children).filter(o => o.tagName === 'OPTION')
          .map(o => ({ value: o.value, text: String(o.textContent || ''), disabled: !!o.disabled }))
      });
    } else if (node.tagName === 'OPTION') {
      groups.push({
        label: '',
        options: [{ value: node.value, text: String(node.textContent || ''), disabled: !!node.disabled }]
      });
    }
  }
  sel._modelSearchBase = groups;
}

function modelPickRefresh(selId) {
  const sel = document.getElementById(selId);
  if (!sel) return;
  const btn = document.getElementById(selId + '-pick');
  if (!btn) return;
  const opt = sel.options && sel.options.length ? sel.options[sel.selectedIndex] : null;
  const txt = opt ? String(opt.textContent || opt.value || '') : '';
  btn.textContent = txt || 'Auto';
  btn.title = txt || '';
  btn.setAttribute('aria-label', (btn.dataset.pickLabel || 'Model') + ': ' + (txt || 'Auto'));
}

function modelPickSetActive(sel, row) {
  if (!sel || !sel._modelPickList) return;
  for (const r of Array.from(sel._modelPickList.querySelectorAll('.model-pick-option'))) r.classList.remove('is-active');
  sel._modelPickActive = row || null;
  if (!row) {
    if (sel._modelPickBtn) sel._modelPickBtn.removeAttribute('aria-activedescendant');
    return;
  }
  row.classList.add('is-active');
  if (sel._modelPickBtn) sel._modelPickBtn.setAttribute('aria-activedescendant', row.id || '');
  if (row.scrollIntoView) { try { row.scrollIntoView({ block: 'nearest' }); } catch (e) { /* optional */ } }
}

function modelSearchApply(selId) {
  const sel = document.getElementById(selId);
  if (!sel || !sel._modelPickList) return;
  if (!sel._modelSearchBase) modelSearchSnapshot(sel);
  const input = sel._modelPickInput;
  const q = input ? String(input.value || '').trim().toLowerCase() : '';
  const list = sel._modelPickList;
  list.textContent = '';
  const groups = modelPickFilterGroups(sel._modelSearchBase, q);
  const current = sel.value;
  let shown = 0;
  let idx = 0;
  let firstRow = null;
  let selectedRow = null;
  const addRow = (o) => {
    const row = el('div', {
      class: 'model-pick-option', role: 'option', 'data-value': o.value,
      id: selId + '-opt-' + idx
    }, o.text);
    idx++;
    if (o.disabled) row.setAttribute('aria-disabled', 'true');
    row.setAttribute('aria-selected', o.value === current ? 'true' : 'false');
    if (o.value === current) selectedRow = row;
    list.append(row);
    row.addEventListener('mouseenter', () => modelPickSetActive(sel, row));
    row.addEventListener('click', (ev) => { ev.preventDefault(); modelPickChoose(sel, o.value); });
    return row;
  };
  for (const g of groups) {
    if (g.label) list.append(el('div', { class: 'model-pick-group', role: 'presentation' }, g.label));
    for (const o of g.options) {
      const row = addRow(o);
      shown++;
      if (!firstRow) firstRow = row;
    }
  }
  if (!shown) {
    list.append(el('div', { class: 'model-pick-empty', role: 'status' }, 'No models match'));
    sel._modelPickActive = null;
    if (sel._modelPickBtn) sel._modelPickBtn.removeAttribute('aria-activedescendant');
    return;
  }
  const prev = sel._modelPickActive && sel._modelPickActive.isConnected && list.contains(sel._modelPickActive)
    ? sel._modelPickActive : null;
  modelPickSetActive(sel, prev || selectedRow || firstRow);
}

function modelSearchSync(selId) {
  const sel = document.getElementById(selId);
  if (!sel) return;
  modelPickEnsure(sel);
  modelSearchSnapshot(sel);
  modelPickRefresh(selId);
  modelSearchApply(selId);
}

function modelPickPosition(sel) {
  const panel = sel._modelPickPanel;
  const btn = sel._modelPickBtn;
  if (!panel || !btn) return;
  const r = btn.getBoundingClientRect();
  const vw = window.innerWidth || document.documentElement.clientWidth || 1024;
  const vh = window.innerHeight || document.documentElement.clientHeight || 768;
  const width = Math.min(Math.max(r.width, 220), Math.max(160, vw - 16));
  panel.style.width = width + 'px';
  panel.style.left = Math.min(Math.max(8, r.left), Math.max(8, vw - width - 8)) + 'px';
  let top = r.bottom + 2;
  panel.style.top = top + 'px';
  const ph = panel.offsetHeight || 0;
  if (top + ph > vh - 8 && r.top - ph - 2 >= 8) top = r.top - ph - 2;
  panel.style.top = top + 'px';
}

function closeModelPick(selId, returnFocus) {
  const sel = document.getElementById(selId);
  if (!sel || !sel._modelPickPanel) return;
  sel._modelPickPanel.hidden = true;
  if (sel._modelPickBtn) sel._modelPickBtn.setAttribute('aria-expanded', 'false');
  if (sel._modelPickInput) sel._modelPickInput.value = '';
  sel._modelPickActive = null;
  if (returnFocus && sel._modelPickBtn) { try { sel._modelPickBtn.focus(); } catch (e) { /* optional */ } }
}

function openModelPick(selId, initialChar) {
  const sel = document.getElementById(selId);
  if (!sel || !sel._modelPickPanel) return;
  for (const other of MODEL_SEARCH_IDS) if (other !== selId) closeModelPick(other, false);
  modelSearchSnapshot(sel);
  const panel = sel._modelPickPanel;
  const input = sel._modelPickInput;
  const btn = sel._modelPickBtn;
  input.value = initialChar ? String(initialChar) : '';
  panel.hidden = false;
  if (btn) btn.setAttribute('aria-expanded', 'true');
  modelSearchApply(selId);
  modelPickPosition(sel);
  try { input.focus({ preventScroll: true }); input.setSelectionRange(input.value.length, input.value.length); }
  catch (e) { try { input.focus(); } catch (e2) { /* optional */ } }
}

function toggleModelPick(selId) {
  const sel = document.getElementById(selId);
  if (!sel || !sel._modelPickPanel) return;
  if (sel._modelPickPanel.hidden) openModelPick(selId);
  else closeModelPick(selId, true);
}

function modelPickMove(sel, delta) {
  if (!sel || !sel._modelPickList) return;
  const rows = Array.from(sel._modelPickList.querySelectorAll('.model-pick-option'));
  if (!rows.length) return;
  let i = rows.indexOf(sel._modelPickActive);
  if (i < 0) i = delta > 0 ? -1 : rows.length;
  i = (i + delta + rows.length) % rows.length;
  modelPickSetActive(sel, rows[i]);
}

function modelPickChoose(sel, value) {
  if (!sel) return;
  const selId = sel.id;
  const addValue = ADD_MODEL_VALUE;
  if (Array.from(sel.options).some(o => o.value === value)) {
    sel.value = value;
  }
  closeModelPick(selId, false);
  try { sel.dispatchEvent(new Event('change', { bubbles: true })); } catch (e) { /* optional */ }
  modelPickRefresh(selId);
  if (sel._modelPickBtn && value !== addValue) { try { sel._modelPickBtn.focus(); } catch (e) { /* optional */ } }
}

function modelPickPickActive(sel) {
  if (!sel || !sel._modelPickActive) return;
  const value = sel._modelPickActive.getAttribute('data-value');
  if (value === null) return;
  modelPickChoose(sel, value);
}

function modelPickEnsure(sel) {
  if (!sel || sel._modelPickInited) return;
  const selId = sel.id;
  if (!selId) return;
  sel._modelPickInited = true;
  sel.classList.add('model-pick-native');
  sel.setAttribute('hidden', '');
  sel.setAttribute('tabindex', '-1');
  const label = sel.getAttribute('aria-label') || 'Model';
  const wrap = el('div', { class: 'model-pick', 'data-model-pick': selId });
  const btn = el('button', {
    type: 'button', class: 'model-pick-btn', id: selId + '-pick',
    role: 'combobox', 'aria-haspopup': 'listbox', 'aria-expanded': 'false',
    'aria-controls': selId + '-list', 'aria-label': label, dataset: { pickLabel: label }
  }, 'Auto');
  const panel = el('div', { class: 'model-pick-panel', id: selId + '-panel', hidden: '' });
  const input = el('input', {
    type: 'search', class: 'model-pick-search', id: selId + '-filter',
    placeholder: 'Search models', 'aria-label': 'Search models',
    'aria-controls': selId + '-list', autocomplete: 'off', spellcheck: 'false'
  });
  const list = el('div', { class: 'model-pick-list', id: selId + '-list', role: 'listbox', 'aria-label': label });
  panel.append(input, list);
  wrap.append(btn, panel);
  sel.insertAdjacentElement('afterend', wrap);
  sel._modelPickBtn = btn;
  sel._modelPickPanel = panel;
  sel._modelPickInput = input;
  sel._modelPickList = list;
  btn.addEventListener('click', (ev) => { ev.preventDefault(); toggleModelPick(selId); });
  btn.addEventListener('keydown', (ev) => {
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp' || ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault();
      if (sel._modelPickPanel.hidden) openModelPick(selId);
    } else if (ev.key && ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      ev.preventDefault();
      openModelPick(selId, ev.key);
    }
  });
  input.addEventListener('input', () => modelSearchApply(selId));
  input.addEventListener('search', () => modelSearchApply(selId));
  input.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') {
      ev.preventDefault(); ev.stopPropagation(); closeModelPick(selId, true);
    } else if (ev.key === 'ArrowDown') {
      ev.preventDefault(); modelPickMove(sel, 1);
    } else if (ev.key === 'ArrowUp') {
      ev.preventDefault(); modelPickMove(sel, -1);
    } else if (ev.key === 'Enter') {
      ev.preventDefault(); modelPickPickActive(sel);
    } else if (ev.key === 'Tab') {
      closeModelPick(selId, false);
    }
  });
  if (sel.parentElement && sel.parentElement.tagName === 'LABEL') {
    sel.parentElement.addEventListener('click', (ev) => {
      if (ev.target === btn || (btn.contains && btn.contains(ev.target))) return;
      if (panel.contains && panel.contains(ev.target)) return;
      ev.preventDefault();
      try { btn.focus(); } catch (e) { /* optional */ }
      if (panel.hidden) openModelPick(selId);
    });
  }
  modelPickRefresh(selId);
}

function initModelSearch() {
  for (const selId of MODEL_SEARCH_IDS) {
    const sel = document.getElementById(selId);
    if (!sel) continue;
    if (sel._modelPickInited) { modelSearchSync(selId); continue; }
    modelPickEnsure(sel);
    sel.addEventListener('change', () => {
      sel.dataset.prev = sel.value;
      modelPickRefresh(selId);
    });
    modelSearchSync(selId);
  }
  if (state.modelSearchInited) return;
  state.modelSearchInited = true;
  document.addEventListener('mousedown', (ev) => {
    for (const selId of MODEL_SEARCH_IDS) {
      const sel = document.getElementById(selId);
      if (!sel || !sel._modelPickPanel || sel._modelPickPanel.hidden) continue;
      const t = ev.target;
      if (sel._modelPickPanel.contains(t) || (sel._modelPickBtn && sel._modelPickBtn.contains(t))) continue;
      closeModelPick(selId, false);
    }
  });
  window.addEventListener('resize', () => {
    for (const selId of MODEL_SEARCH_IDS) {
      const sel = document.getElementById(selId);
      if (sel && sel._modelPickPanel && !sel._modelPickPanel.hidden) modelPickPosition(sel);
    }
  });
  window.addEventListener('scroll', (ev) => {
    if (ev.target && ev.target.nodeType === 1 && ev.target.closest && ev.target.closest('.model-pick-panel')) return;
    for (const selId of MODEL_SEARCH_IDS) {
      const sel = document.getElementById(selId);
      if (sel && sel._modelPickPanel && !sel._modelPickPanel.hidden) modelPickPosition(sel);
    }
  }, true);
}

/* ---------------- Chat ---------------- */

function setChatStatus(text, cls = '') {
  const wrap = $('#chat-status');
  wrap.textContent = '';
  wrap.append(el('i', { class: 'dot ' + cls }), el('span', {}, text));
}

function hideChatEmpty() {
  const empty = $('#chat-empty');
  if (empty) empty.remove();
}

function chatVoteSummaryText(sum) {
  const s = sum || { good: 0, bad: 0, total: 0 };
  return `Votes: ${s.good || 0} Good · ${s.bad || 0} Bad · ${s.total || 0} total`;
}

function msgBox(opts) { return (opts && opts.box) || $('#chat-messages'); }
function hideEmptyIn(box) { const empty = box ? box.querySelector('.chat-empty, .cw-chat-empty') : null; if (empty) empty.remove(); }
function scrollBox(box) { if (box) box.scrollTop = box.scrollHeight; }

let CHAT_EDIT = null;

function userMsgTab(msg) {
  return (msg && msg.closest && msg.closest('#cw-chat-messages')) ? 'coding' : 'chat';
}
function threadBusy(tab) {
  return tab === 'coding' ? !!CW.chatBusy : !!state.busy;
}
function composerInput(tab) {
  return tab === 'coding' ? cwEl('cw-chat-input') : $('#chat-input');
}

/* ---------- Pass 142g: message queue while a reply runs ---------- */
const MSG_QUEUE = {
  chat: { items: [], paused: false, held: false },
  coding: { items: [], paused: false, held: false }
};
const MSG_QUEUE_KEYS = { chat: 'bubba-msg-queue-chat-v1', coding: 'bubba-msg-queue-coding-v1' };

function msgQueueTab(tab) { return tab === 'coding' ? 'coding' : 'chat'; }
function msgQueueState(tab) { return MSG_QUEUE[msgQueueTab(tab)]; }
function msgQueueSave(tab) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  try {
    localStorage.setItem(MSG_QUEUE_KEYS[t], JSON.stringify({ items: st.items, paused: !!st.paused, held: !!st.held }));
  } catch (e) { /* the queue still works in memory */ }
}
function msgQueueLoad(tab) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  try {
    const raw = localStorage.getItem(MSG_QUEUE_KEYS[t]);
    const data = raw ? JSON.parse(raw) : null;
    const items = data && Array.isArray(data.items) ? data.items : [];
    st.items = items.filter(x => x && typeof x.text === 'string' && x.text.trim())
      .map(x => ({ id: String(x.id || ('q-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7))), text: String(x.text) }));
    st.paused = !!(data && data.paused);
    st.held = !!(data && data.held);
  } catch (e) { st.items = []; st.paused = false; st.held = false; }
}
function msgQueueEls(tab) {
  const coding = tab === 'coding';
  return {
    wrap: document.getElementById(coding ? 'cw-queue' : 'chat-queue'),
    list: document.getElementById(coding ? 'cw-queue-list' : 'chat-queue-list'),
    note: document.getElementById(coding ? 'cw-queue-note' : 'chat-queue-note'),
    resume: document.getElementById(coding ? 'cw-queue-resume' : 'chat-queue-resume'),
    send: document.getElementById(coding ? 'cw-queue-send' : 'chat-queue-send')
  };
}
function msgQueueRender(tab) {
  const t = msgQueueTab(tab);
  const els = msgQueueEls(t);
  if (!els.wrap) return;
  const st = MSG_QUEUE[t];
  const count = st.items.length;
  els.wrap.hidden = count === 0;
  if (!count) {
    if (els.note) els.note.textContent = '';
    if (els.resume) els.resume.hidden = true;
    if (els.send) els.send.hidden = true;
  }
  if (els.list) {
    els.list.textContent = '';
    if (count) {
      st.items.forEach((item, idx) => {
        els.list.append(el('li', { class: 'msg-queue-item' },
          el('span', { class: 'msg-queue-num', 'aria-label': 'Message ' + (idx + 1) + ' in line' }, String(idx + 1)),
          el('span', { class: 'msg-queue-text' }, item.text),
          el('button', { type: 'button', class: 'msg-queue-remove', 'aria-label': 'Remove queued message ' + (idx + 1), onclick: () => msgQueueRemove(t, item.id) }, 'Remove')));
      });
    }
  }
  if (!count) return;
  const busy = threadBusy(t);
  if (els.note) {
    els.note.textContent = st.paused
      ? 'Queue paused because the last reply failed. Remove a message or press Resume queue to try again.'
      : st.held
        ? 'Stopped. Queued messages will send next. Press Send queued to send now.'
        : busy
          ? 'Queued. Each message sends by itself when the reply above finishes.'
          : 'Queued. Press Send queued to send the first message.';
  }
  if (els.resume) els.resume.hidden = !st.paused || busy;
  if (els.send) els.send.hidden = st.paused || busy;
}
function msgQueueAdd(tab, text) {
  const t = msgQueueTab(tab);
  const body = String(text || '').trim();
  if (!body) return false;
  const st = MSG_QUEUE[t];
  st.items.push({ id: 'q-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7), text: body });
  msgQueueSave(t);
  msgQueueRender(t);
  return true;
}
function msgQueueRemove(tab, id) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  st.items = st.items.filter(x => x.id !== id);
  if (!st.items.length) { st.paused = false; st.held = false; }
  msgQueueSave(t);
  msgQueueRender(t);
}
function msgQueueDrain(tab) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  if (threadBusy(t) || st.paused || !st.items.length) { msgQueueRender(t); return false; }
  const item = st.items.shift();
  st.held = false;
  msgQueueSave(t);
  msgQueueRender(t);
  if (t === 'coding') cwSendCodingChat(item.text, { fromQueue: true });
  else sendChat(item.text, undefined, { fromQueue: true });
  return true;
}
function msgQueueAfterTurn(tab, outcome) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  if (!st.items.length) { msgQueueRender(t); return; }
  if (outcome === 'error') { st.paused = true; st.held = false; msgQueueSave(t); msgQueueRender(t); return; }
  if (outcome === 'stopped') { st.held = true; st.paused = false; msgQueueSave(t); msgQueueRender(t); return; }
  if (outcome === 'ok' && !st.paused) {
    st.held = false;
    msgQueueSave(t);
    msgQueueDrain(t);
    return;
  }
  msgQueueRender(t);
}
function msgQueueResume(tab) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  st.paused = false; st.held = false;
  msgQueueSave(t);
  msgQueueDrain(t);
  msgQueueRender(t);
}
function msgQueueSendNow(tab) {
  const t = msgQueueTab(tab);
  const st = MSG_QUEUE[t];
  st.paused = false; st.held = false;
  msgQueueSave(t);
  msgQueueDrain(t);
  msgQueueRender(t);
}
function msgQueueInit() {
  msgQueueLoad('chat'); msgQueueLoad('coding');
  for (const t of ['chat', 'coding']) {
    const els = msgQueueEls(t);
    if (els.resume) els.resume.addEventListener('click', () => msgQueueResume(t));
    if (els.send) els.send.addEventListener('click', () => msgQueueSendNow(t));
    msgQueueRender(t);
  }
}
function editBarEls(tab) {
  return tab === 'coding'
    ? { bar: cwEl('cw-edit-bar'), cancel: cwEl('cw-edit-cancel') }
    : { bar: $('#chat-edit-bar'), cancel: $('#chat-edit-cancel') };
}
function cancelEditMode(tab, restore) {
  if (!CHAT_EDIT || (tab && CHAT_EDIT.tab !== tab)) return;
  const ed = CHAT_EDIT;
  CHAT_EDIT = null;
  if (ed.msg) ed.msg.classList.remove('is-editing');
  const els = editBarEls(ed.tab);
  if (els.bar) els.bar.hidden = true;
  const input = composerInput(ed.tab);
  if (input && restore !== false) {
    input.value = ed.prevDraft || '';
    try { input.dispatchEvent(new Event('input')); } catch (e) { /* ok */ }
    try { input.focus(); } catch (e) { /* ok */ }
  }
}
function startEditMessage(msg) {
  const tab = userMsgTab(msg);
  if (threadBusy(tab)) { showToast('Wait for the running reply to finish before you edit.', true); return; }
  const mid = msg.dataset.messageId || msg._messageId || '';
  if (!mid) { showToast('This message is not saved yet. Wait for the reply to finish, then edit it.', true); return; }
  if (CHAT_EDIT) cancelEditMode(CHAT_EDIT.tab);
  const input = composerInput(tab);
  if (!input) return;
  const raw = msg._rawText != null ? String(msg._rawText) : ((msg.querySelector('.msg-bubble') || {}).textContent || '');
  CHAT_EDIT = { tab, messageId: mid, msg, input, originalText: raw, prevDraft: input.value || '',
    chatId: tab === 'chat' ? state.chatId : CW.chatId };
  msg.classList.add('is-editing');
  const els = editBarEls(tab);
  if (els.bar) els.bar.hidden = false;
  input.value = raw;
  try { input.dispatchEvent(new Event('input')); } catch (e) { /* ok */ }
  try { input.focus(); } catch (e) { /* ok */ }
  try { input.setSelectionRange(input.value.length, input.value.length); } catch (e) { /* ok */ }
  try { msg.scrollIntoView({ block: 'nearest' }); } catch (e) { /* ok */ }
}
function editFollowingMessages(msg) {
  const out = [];
  let n = msg ? msg.nextElementSibling : null;
  while (n) {
    if (n.classList && n.classList.contains('msg')) out.push(n);
    n = n.nextElementSibling;
  }
  return out;
}
function editConfirmText(after) {
  let replies = 0, users = 0;
  for (const n of after) {
    if (n.classList.contains('assistant')) replies++;
    else if (n.classList.contains('user')) users++;
  }
  const parts = [];
  if (replies) parts.push(replies + ' repl' + (replies === 1 ? 'y' : 'ies') + ' from Bubba');
  if (users) parts.push(users + ' later message' + (users === 1 ? '' : 's') + ' from you');
  const what = parts.length ? parts.join(' and ') : (after.length + ' later message' + (after.length === 1 ? '' : 's'));
  return 'Send this edited message? This will replace your message and ' + what + ' after it. Your earlier messages stay saved in history.';
}
function truncateHistoryFrom(tab, msg) {
  const arr = tab === 'coding' ? CW.chatHistory : state.history;
  if (!Array.isArray(arr)) return;
  const ref = msg ? msg._histRef : null;
  const idx = ref ? arr.indexOf(ref) : -1;
  if (idx >= 0) arr.length = idx;
}
function removeThreadFrom(msg) {
  let node = msg;
  while (node) {
    const next = node.nextElementSibling;
    node.remove();
    node = next;
  }
}
function assignUserMessageId(msg, id) {
  if (!msg || !id) return;
  msg._messageId = String(id);
  msg.dataset.messageId = String(id);
  msg.id = 'msg-' + String(id);
}

function branchRestoreButton(tab) {
  return tab === 'coding' ? cwEl('cw-branch-restore') : document.getElementById('chat-branch-restore');
}
async function refreshBranchRestore(tab) {
  const btn = branchRestoreButton(tab);
  if (!btn) return;
  const chatId = tab === 'coding' ? CW.chatId : state.chatId;
  const pid = tab === 'coding' && CW.current ? CW.current.id : '';
  if (!chatId || (tab === 'coding' && !pid)) { btn.hidden = true; return; }
  try {
    const q = tab === 'coding'
      ? ('?tab=coding&project_id=' + encodeURIComponent(pid) + '&chat_id=' + encodeURIComponent(chatId))
      : ('?chat_id=' + encodeURIComponent(chatId));
    const data = await fetchJson('/api/chat/branches' + q);
    const n = Array.isArray(data.branches) ? data.branches.length : 0;
    btn.hidden = n === 0;
    btn.textContent = n ? `Restore saved messages (${n})` : 'Restore saved messages';
  } catch (e) { btn.hidden = true; }
}
async function restoreLatestBranch(tab) {
  if (threadBusy(tab)) { showToast('Wait for the running reply to finish before you restore.', true); return; }
  const chatId = tab === 'coding' ? CW.chatId : state.chatId;
  const pid = tab === 'coding' && CW.current ? CW.current.id : '';
  if (!chatId || (tab === 'coding' && !pid)) { showToast('There are no saved messages to put back yet.'); return; }
  try {
    const q = tab === 'coding'
      ? ('?tab=coding&project_id=' + encodeURIComponent(pid) + '&chat_id=' + encodeURIComponent(chatId))
      : ('?chat_id=' + encodeURIComponent(chatId));
    const data = await fetchJson('/api/chat/branches' + q);
    const branches = Array.isArray(data.branches) ? data.branches : [];
    if (!branches.length) { await refreshBranchRestore(tab); showToast('There are no saved messages to put back.'); return; }
    const latest = branches[branches.length - 1];
    if (!window.confirm('Put back the messages saved before your last edit? Your current messages in this chat will be replaced.')) return;
    const body = { tab, chat_id: chatId, branch_id: latest.branch_id };
    if (tab === 'coding') body.project_id = pid;
    await fetchJson('/api/chat/branch/restore', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    if (tab === 'coding') await cwLoadCodingChat(chatId);
    else await loadChatHistory(chatId);
    await refreshBranchRestore(tab);
    showToast('Saved messages put back.');
  } catch (e) { showToast(e.message || 'Could not put the saved messages back', true); }
}

/* ---------------- Pass 142h: file attachments (Chat and Coding) ---------------- */
const ATTACH_LIMITS = { text: 256 * 1024, image: 1024 * 1024, total: 1536 * 1024, maxFiles: 10 };
const ATTACH_STATE = { chat: { items: [] }, coding: { items: [] } };

function attachPrefix(tab) { return tab === 'coding' ? 'cw-' : 'chat-'; }
function attachSizeText(n) {
  n = Number(n) || 0;
  if (n < 1024) return n + ' bytes';
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
  return (n / (1024 * 1024)).toFixed(1) + ' MB';
}
function attachImageNoteText() {
  return 'Image files are saved with the message, but the model does not read images yet.';
}
function attachNote(tab, text, isError) {
  const note = document.getElementById(attachPrefix(tab) + 'attach-note');
  if (!note) return;
  note.textContent = text || '';
  note.hidden = !text;
  note.classList.toggle('is-error', !!isError);
}
function attachSavedRow(attachments) {
  const row = el('div', { class: 'msg-attach-row' });
  let hasImage = false;
  for (const a of attachments) {
    if (!a) continue;
    if (a.kind === 'image') hasImage = true;
    const chip = el('div', { class: 'attach-chip attach-chip-saved' });
    if (a.kind === 'image') {
      chip.append(el('img', { class: 'attach-thumb', alt: '', src: '/api/attachments/file?id=' + encodeURIComponent(a.id) }));
    }
    chip.append(el('span', { class: 'attach-name', title: a.name || 'file' }, a.name || 'file'));
    chip.append(el('span', { class: 'attach-size' }, attachSizeText(a.size)));
    row.append(chip);
  }
  if (hasImage) row.append(el('span', { class: 'attach-notice' }, 'Image saved with the message, not read by the model yet.'));
  return row;
}
function attachRender(tab) {
  const st = ATTACH_STATE[tab];
  const box = document.getElementById(attachPrefix(tab) + 'attach-chips');
  if (!box) return;
  box.textContent = '';
  if (!st.items.length) { box.hidden = true; return; }
  box.hidden = false;
  for (const a of st.items) {
    const chip = el('div', { class: 'attach-chip', role: 'listitem' });
    if (a.kind === 'image') {
      chip.append(el('img', { class: 'attach-thumb', alt: '', src: '/api/attachments/file?id=' + encodeURIComponent(a.id) }));
    }
    chip.append(el('span', { class: 'attach-name', title: a.name }, a.name));
    chip.append(el('span', { class: 'attach-size' }, attachSizeText(a.size)));
    const x = el('button', {
      type: 'button', class: 'attach-x', 'aria-label': 'Remove ' + a.name, title: 'Remove ' + a.name
    }, '\u00d7');
    x.addEventListener('click', (ev) => { ev.preventDefault(); attachRemove(tab, a.id); });
    chip.append(x);
    box.append(chip);
  }
  const hasImage = st.items.some(x => x.kind === 'image');
  if (hasImage) attachNote(tab, attachImageNoteText(), false);
  else attachNote(tab, '', false);
}
function attachRemove(tab, id) {
  const st = ATTACH_STATE[tab];
  st.items = st.items.filter(a => a.id !== id);
  attachRender(tab);
  fetchJson('/api/attachments/delete', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id })
  }).catch(() => { /* the chip is gone; the stored copy is cleaned on chat delete */ });
}
async function fileToBase64(file, readError, bigError) {
  let buf;
  try { buf = await file.arrayBuffer(); } catch (e) { throw new Error(readError); }
  const bytes = new Uint8Array(buf);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  try { return btoa(binary); } catch (e) { throw new Error(bigError); }
}
async function attachUploadFile(tab, file) {
  const st = ATTACH_STATE[tab];
  const name = (file && file.name) ? String(file.name)
    : ('pasted-image.' + (((file && file.type) || 'image/png').split('/')[1] || 'png'));
  if (st.items.length >= ATTACH_LIMITS.maxFiles) {
    throw new Error('A message can carry at most ' + ATTACH_LIMITS.maxFiles + ' files.');
  }
  const sizeBytes = Number(file && file.size) || 0;
  const total = st.items.reduce((s, a) => s + (Number(a.size) || 0), 0) + sizeBytes;
  if (total > ATTACH_LIMITS.total) {
    throw new Error('The files on one message can add up to 1.5 MB in total.');
  }
  const data = await fileToBase64(file, name + ' could not be read.', name + ' is too big to add.');
  attachNote(tab, 'Adding ' + name + '...', false);
  const res = await fetchJson('/api/attachments/upload', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, data })
  });
  const a = res && res.attachment;
  if (!a || !a.id) throw new Error(name + ' could not be added.');
  st.items.push({ id: a.id, name: a.name, size: a.size, kind: a.kind });
  attachRender(tab);
}
async function attachAddFiles(tab, files) {
  const list = Array.from(files || []);
  if (!list.length) { attachNote(tab, 'No file was added.', true); return; }
  for (const file of list) {
    try {
      await attachUploadFile(tab, file);
    } catch (e) {
      const label = (file && file.name) ? String(file.name) : 'file';
      let msg = (e && e.message) ? String(e.message) : ('Could not add ' + label + '.');
      if (!msg || msg === 'Request failed') msg = 'Could not add ' + label + '.';
      attachNote(tab, msg, true);
    }
  }
}
function attachSnapshot(tab) {
  return ATTACH_STATE[tab].items.map(a => ({ id: a.id, name: a.name, size: a.size, kind: a.kind }));
}
function attachClear(tab) {
  ATTACH_STATE[tab].items = [];
  attachRender(tab);
  attachNote(tab, '', false);
}
function wireAttach(tab) {
  const pre = attachPrefix(tab);
  const btn = document.getElementById(pre + 'attach');
  const input = document.getElementById(pre + 'file-input');
  const form = document.getElementById(tab === 'coding' ? 'cw-chat-form' : 'chat-form');
  const area = document.getElementById(tab === 'coding' ? 'cw-chat-input' : 'chat-input');
  if (!btn || !input) return;
  btn.addEventListener('click', () => { input.click(); });
  input.addEventListener('change', async () => {
    const files = Array.from(input.files || []);
    if (!files.length) return;
    await attachAddFiles(tab, files);
    input.value = '';
  });
  if (form) {
    const hasFiles = (ev) => {
      const dt = ev && ev.dataTransfer;
      if (!dt) return false;
      const types = dt.types ? Array.from(dt.types) : [];
      return types.includes('Files') || (dt.files && dt.files.length > 0);
    };
    const onDragOver = (ev) => {
      if (!hasFiles(ev)) return;
      ev.preventDefault();
      if (ev.dataTransfer) ev.dataTransfer.dropEffect = 'copy';
      form.classList.add('is-dragover');
    };
    form.addEventListener('dragover', onDragOver);
    form.addEventListener('dragenter', onDragOver);
    form.addEventListener('dragleave', (ev) => {
      if (ev && ev.relatedTarget && form.contains(ev.relatedTarget)) return;
      form.classList.remove('is-dragover');
    });
    form.addEventListener('drop', async (ev) => {
      if (!hasFiles(ev)) { form.classList.remove('is-dragover'); return; }
      ev.preventDefault();
      ev.stopPropagation();
      form.classList.remove('is-dragover');
      const files = Array.from(ev.dataTransfer.files || []);
      if (!files.length) { attachNote(tab, 'No file was dropped.', true); return; }
      await attachAddFiles(tab, files);
    });
  }
  if (area) {
    area.addEventListener('paste', async (ev) => {
      const cd = ev && ev.clipboardData;
      if (!cd) return;
      const files = [];
      if (cd.files && cd.files.length) {
        files.push(...Array.from(cd.files));
      } else if (cd.items) {
        for (const it of Array.from(cd.items)) {
          if (it && it.kind === 'file') {
            const f = it.getAsFile();
            if (f) files.push(f);
          }
        }
      }
      if (!files.length) return;
      ev.preventDefault();
      await attachAddFiles(tab, files);
    });
  }
}
function initAttachments() {
  wireAttach('chat');
  wireAttach('coding');
}

function appendUserMessage(text, opts = {}) {
  const box = msgBox(opts);
  hideEmptyIn(box);
  const tab = opts.tab || (box && box.id === 'cw-chat-messages' ? 'coding' : 'chat');
  const msg = el('div', { class: 'msg user' });
  const head = el('div', { class: 'msg-head' });
  head.append(el('div', { class: 'msg-role' }, 'You'));
  if (opts.edited) {
    head.append(el('span', { class: 'msg-edited', title: 'You edited this message.' }, 'Edited'));
  }
  if (opts.editable !== false) {
    const editBtn = el('button', {
      type: 'button', class: 'btn btn-ghost btn-xs msg-edit-btn',
      'aria-label': 'Edit your message', title: 'Edit this message and send it again'
    }, 'Edit');
    editBtn.addEventListener('click', (ev) => {
      if (ev) { ev.preventDefault(); ev.stopPropagation(); }
      startEditMessage(msg);
    });
    head.append(editBtn);
  }
  msg.append(head, el('div', { class: 'msg-bubble' }, text));
  if (Array.isArray(opts.attachments) && opts.attachments.length) {
    msg.append(attachSavedRow(opts.attachments));
  }
  const mid = opts && opts.messageId ? String(opts.messageId) : '';
  msg._rawText = String(text == null ? '' : text);
  msg._tab = tab;
  if (opts && opts.edited) msg.dataset.edited = '1';
  if (mid) assignUserMessageId(msg, mid);
  box.append(msg);
  scrollBox(box);
  return msg;
}

function replyDetailsOf(res) {
  const rd = res && res.reply_details && typeof res.reply_details === 'object' ? res.reply_details : {};
  const mem = rd.memory && typeof rd.memory === 'object' ? rd.memory : {};
  const js = rd.jspace && typeof rd.jspace === 'object' ? rd.jspace : {};
  const gr = rd.graph && typeof rd.graph === 'object' ? rd.graph : {};
  return {
    memory: {
      items: Array.isArray(mem.items) ? mem.items : [],
      actions: mem.actions && typeof mem.actions === 'object' ? mem.actions : { correct: false, remove: false }
    },
    jspace: {
      workspaces: Array.isArray(js.workspaces) ? js.workspaces : [],
      steps: Array.isArray(js.steps) ? js.steps : [],
      count: Number(js.count) || 0
    },
    graph: {
      notes: Array.isArray(gr.notes) ? gr.notes : [],
      links: Array.isArray(gr.links) ? gr.links : [],
      count: Number(gr.count) || 0
    }
  };
}

function panelCounts(rd) {
  return {
    memory: rd.memory.items.length,
    jspace: rd.jspace.count || rd.jspace.steps.length || rd.jspace.workspaces.length,
    graph: rd.graph.count || (rd.graph.notes.length + rd.graph.links.length)
  };
}

async function memoryItemEdit(action, factId, text, row) {
  try {
    const res = await fetchJson('/api/chat/memory/edit', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, fact_id: factId, text })
    }, 190000);
    if (action === 'delete') {
      row.classList.add('is-removed');
      const txt = row.querySelector('.panel-text');
      if (txt) txt.textContent = '(removed from memory)';
      row.querySelectorAll('button, input').forEach(b => { b.disabled = true; });
      showToast('Memory item removed.');
    } else {
      const r = res && res.result ? res.result : {};
      const newText = r.text || text;
      const txt = row.querySelector('.panel-text');
      if (txt) txt.textContent = newText;
      const inp = row.querySelector('.panel-edit-input');
      if (inp) inp.value = newText;
      const box = row.querySelector('.panel-edit');
      if (box) box.hidden = true;
      showToast('Memory item corrected.');
    }
  } catch (e) {
    showToast(e.message || 'Memory change failed', true);
  }
}

function renderMemoryPanel(body, rd) {
  body.textContent = '';
  const actions = rd.memory.actions || {};
  for (const item of rd.memory.items) {
    const row = el('div', { class: 'panel-item' },
      el('div', { class: 'panel-item-head' },
        el('strong', {}, `Memory ${item.id != null ? '#' + item.id : ''}`),
        item.score != null ? el('span', { class: 'panel-tag' }, `score ${Number(item.score).toFixed(2)}`) : null
      ),
      el('p', { class: 'panel-text' }, item.text || '(no text)'),
      el('p', { class: 'panel-why' }, item.why || '')
    );
    if (actions.correct || actions.remove) {
      const tools = el('div', { class: 'panel-actions' });
      if (actions.correct) {
        const editBox = el('div', { class: 'panel-edit', hidden: true },
          el('input', { type: 'text', class: 'panel-edit-input', maxlength: 2000, value: item.text || '', 'aria-label': 'Corrected memory text' }),
          el('button', { type: 'button', class: 'btn btn-primary btn-xs panel-edit-save' }, 'Save correction'),
          el('button', { type: 'button', class: 'btn btn-ghost btn-xs panel-edit-cancel' }, 'Cancel')
        );
        const correctBtn = el('button', { type: 'button', class: 'btn btn-ghost btn-xs mem-correct' }, 'Correct');
        const inp = editBox.querySelector('.panel-edit-input');
        correctBtn.addEventListener('click', () => {
          editBox.hidden = !editBox.hidden;
          if (!editBox.hidden) inp.focus();
        });
        editBox.querySelector('.panel-edit-cancel').addEventListener('click', () => { editBox.hidden = true; });
        editBox.querySelector('.panel-edit-save').addEventListener('click', () => memoryItemEdit('update', item.id, inp.value, row));
        tools.append(correctBtn, editBox);
      }
      if (actions.remove) {
        const rm = el('button', { type: 'button', class: 'btn btn-ghost btn-xs mem-remove' }, 'Remove');
        rm.addEventListener('click', () => memoryItemEdit('delete', item.id, '', row));
        tools.append(rm);
      }
      row.append(tools);
    }
    body.append(row);
  }
}

function renderJspacePanel(body, rd) {
  body.textContent = '';
  const workspaces = rd.jspace.workspaces || [];
  const stepRows = rd.jspace.steps || [];
  for (const w of workspaces) {
    if (w.task) body.append(el('p', { class: 'panel-line' }, `Workspace ${w.id || ''} · ${w.task}`));
  }
  if (!stepRows.length) {
    for (const w of workspaces) {
      body.append(el('p', { class: 'panel-why' }, `workspace ${w.id || ''}${w.step_count != null ? ` · ${w.step_count} step(s)` : ''}`));
    }
    return;
  }
  for (const s of stepRows) {
    body.append(el('div', { class: 'panel-item' },
      el('div', { class: 'panel-item-head' },
        el('strong', {}, `Step ${s.n != null ? s.n : '?'}`),
        el('span', { class: 'panel-tag' }, `${String(s.source || 'step')} · ${s.workspace || ''}`)
      ),
      el('p', { class: 'panel-text' }, s.text || '')
    ));
  }
}

function renderGraphPanel(body, rd) {
  body.textContent = '';
  for (const n of rd.graph.notes || []) {
    body.append(el('div', { class: 'panel-item' },
      el('div', { class: 'panel-item-head' },
        el('strong', {}, n.title || n.id || 'Note'),
        el('span', { class: 'panel-tag' }, n.relation || 'note')
      ),
      el('p', { class: 'panel-why' }, `id ${n.id != null ? n.id : ''}`)
    ));
  }
  for (const l of rd.graph.links || []) {
    body.append(el('div', { class: 'panel-link' },
      el('span', {}, l.source || l.source_id || '?'),
      el('span', { class: 'panel-rel' }, ` -[${l.relation || 'link'}]-> `),
      el('span', {}, l.target || l.target_id || '?'),
      el('span', { class: 'panel-tag' }, 'link')
    ));
  }
}

function applyVoteButtons(foot, value, info) {
  const good = foot.querySelector('.vote-btn[data-vote="good"]');
  const bad = foot.querySelector('.vote-btn[data-vote="bad"]');
  const clear = foot.querySelector('.vote-clear');
  const stateEl = foot.querySelector('.vote-state');
  if (good) good.setAttribute('aria-pressed', value === 'good' ? 'true' : 'false');
  if (bad) bad.setAttribute('aria-pressed', value === 'bad' ? 'true' : 'false');
  if (clear) clear.hidden = !(value === 'good' || value === 'bad');
  if (stateEl) {
    if (value === 'bad') {
      const extra = [];
      if (info && info.reason) extra.push(info.reason);
      if (info && info.comment) extra.push(info.comment);
      stateEl.textContent = 'Bad saved' + (extra.length ? ' · ' + extra.join(' · ') : '');
    } else if (value === 'good') {
      stateEl.textContent = 'Good saved';
    } else {
      stateEl.textContent = '';
    }
  }
  foot.dataset.vote = value || '';
}

function wireReplyFoot(msg, res, presetVote, ctx) {
  const tpl = $('#chat-reply-template');
  const mid = res && res.message_id ? String(res.message_id) : '';
  if (!tpl || !mid) return null;
  const vctx = ctx || {};
  const voteTab = vctx.tab || 'chat';
  const getChatId = typeof vctx.getChatId === 'function' ? vctx.getChatId : () => state.chatId;
  const voteStore = vctx.votes || state.chatVotes;
  const summaryElId = vctx.summaryElId === undefined ? 'chat-vote-summary' : vctx.summaryElId;
  const foot = tpl.content.firstElementChild.cloneNode(true);
  const safe = mid.replace(/[^A-Za-z0-9_-]/g, '');
  const good = foot.querySelector('.vote-btn[data-vote="good"]');
  const bad = foot.querySelector('.vote-btn[data-vote="bad"]');
  const clear = foot.querySelector('.vote-clear');
  const box = foot.querySelector('[data-vote-box]');
  const comment = foot.querySelector('.vote-comment');
  const chips = Array.from(foot.querySelectorAll('.vote-chip'));

  function current() { return foot.dataset.vote || ''; }
  function closeBox() { box.hidden = true; }
  function syncChips(reason, note) {
    chips.forEach(c => c.setAttribute('aria-pressed', reason && c.dataset.reason === reason ? 'true' : 'false'));
    if (typeof note === 'string') comment.value = note;
  }
  async function postVote(value, reason, note, keepBox) {
    const chatId = getChatId();
    if (!chatId) return;
    try {
      const body = { chat_id: chatId, message_id: mid, value, reason: reason || '', comment: note || '' };
      if (voteTab !== 'chat') {
        body.tab = voteTab;
        if (vctx.projectId) body.project_id = vctx.projectId;
      }
      const out = await fetchJson('/api/chat/vote', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const v = out && out.vote ? out.vote : { value };
      const shown = v.value === 'clear' ? '' : v.value;
      applyVoteButtons(foot, shown, v);
      if (shown) voteStore[mid] = { value: shown, reason: v.reason || '', comment: v.comment || '' };
      else delete voteStore[mid];
      if (out && out.summary && summaryElId) {
        const sumEl = $('#' + summaryElId);
        if (sumEl) sumEl.textContent = chatVoteSummaryText(out.summary);
      }
      if (shown !== 'bad' && !keepBox) closeBox();
    } catch (e) {
      showToast(e.message || 'Vote failed', true);
    }
  }

  good.addEventListener('click', () => {
    if (current() === 'good') { syncChips('', ''); closeBox(); postVote('clear', '', ''); }
    else { syncChips('', ''); closeBox(); postVote('good', '', ''); }
  });
  bad.addEventListener('click', () => {
    if (current() === 'bad') { syncChips('', ''); closeBox(); postVote('clear', '', ''); }
    else { syncChips('', ''); box.hidden = false; postVote('bad', '', '', true); }
  });
  clear.addEventListener('click', () => { syncChips('', ''); closeBox(); postVote('clear', '', ''); });
  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      const isOn = chip.getAttribute('aria-pressed') === 'true';
      syncChips(isOn ? '' : chip.dataset.reason, undefined);
    });
  });
  foot.querySelector('.vote-save').addEventListener('click', async () => {
    const picked = chips.find(c => c.getAttribute('aria-pressed') === 'true');
    const reason = picked ? picked.dataset.reason : '';
    await postVote('bad', reason, comment.value.trim(), false);
    if (current() === 'bad') closeBox();
  });
  foot.querySelector('.vote-skip').addEventListener('click', closeBox);

  // Panels: real disclosure buttons with aria-expanded and aria-controls, closed by default.
  const rd = replyDetailsOf(res);
  const counts = panelCounts(rd);
  const renderers = { memory: renderMemoryPanel, jspace: renderJspacePanel, graph: renderGraphPanel };
  const labels = { memory: 'Memory', jspace: 'J-Space', graph: 'Graph' };
  for (const key of ['memory', 'jspace', 'graph']) {
    const btn = foot.querySelector(`.panel-toggle[data-panel="${key}"]`);
    const panelBody = foot.querySelector(`[data-panel-body="${key}"]`);
    if (!btn || !panelBody) continue;
    const panelId = `reply-panel-${key}-${safe}`;
    panelBody.id = panelId;
    btn.setAttribute('aria-controls', panelId);
    const count = counts[key] || 0;
    if (!count) { btn.hidden = true; panelBody.hidden = true; continue; }
    btn.hidden = false;
    btn.textContent = '';
    btn.append(el('span', { class: 'panel-arrow', 'aria-hidden': 'true' }, '\u25B8'), ` ${labels[key]} ${count}`);
    btn.setAttribute('aria-label', `${labels[key]}, ${count} item${count === 1 ? '' : 's'}`);
    renderers[key](panelBody, rd);
    btn.addEventListener('click', () => {
      const open = btn.getAttribute('aria-expanded') === 'true';
      btn.setAttribute('aria-expanded', open ? 'false' : 'true');
      panelBody.hidden = open;
    });
  }

  wireReplyCopy(foot, res && res.reply != null ? res.reply : ((res && res.content) || ''));
  msg.append(foot);
  if (presetVote && presetVote.value) {
    applyVoteButtons(foot, presetVote.value, presetVote);
    syncChips(presetVote.reason || '', presetVote.comment || '');
    box.hidden = true;
  }
  return foot;
}

function renderAssistantMessage(msg, res, opts = {}) {
  if (!msg) return msg;
  const mid = res && res.message_id ? String(res.message_id) : '';
  msg.textContent = '';
  msg.classList.toggle('error', !!(res && res.error));
  if (mid) {
    msg.id = 'msg-' + mid;
    msg.dataset.messageId = mid;
  }
  msg.append(el('div', { class: 'msg-role' }, 'Bubba'));
  if (res.error) {
    msg.classList.add('error');
    msg.append(el('div', { class: 'msg-bubble' }, res.error));
    if (res.next_step) msg.append(el('div', { class: 'msg-next-step' }, res.next_step));
    if (res.details) {
      msg.append(el('details', { class: 'msg-details' },
        el('summary', {}, 'Details'),
        el('pre', {}, String(res.details))));
    }
  } else {
    const mdBubble = el('div', { class: 'msg-bubble md' });
    mdBubble.append(renderReplyMarkdown(res.reply || '(empty reply)'));
    msg.append(mdBubble);
  }
  if (res.tools_banner) msg.append(el('div', { class: 'msg-tools-banner', role: 'status' }, res.tools_banner));
  if (!res.error) {
    const vctx = opts.ctx || msg._ctx || null;
    const voteStore = vctx && vctx.votes ? vctx.votes : null;
    const presetVote = opts.vote || res.vote || (voteStore && mid ? voteStore[mid] : null) || null;
    const foot = wireReplyFoot(msg, res, presetVote, vctx);
    if (!foot) appendReplyCopyFoot(msg, res.reply || res.content || '');
  }
  if (Array.isArray(res.notices) && res.notices.length) {
    msg.append(el('div', { class: 'msg-notices' }, ...res.notices.map(n => el('p', { class: 'msg-notice' }, n))));
  }
  if (Array.isArray(res.tool_calls) && res.tool_calls.length) {
    const wrap = el('div', { class: 'msg-tools' });
    for (const tc of res.tool_calls) {
      const status = tc.http_status || tc.status || '?';
      const detail = el('details', { class: 'tool-call' },
        el('summary', {},
          el('span', { class: 'tool-name' }, tc.name || 'tool'),
          el('span', {}, tc.ok === false ? (tc.error || 'failed') : (status === 200 ? 'ok' : `HTTP ${status}`)),
          el('span', { class: 'tool-time' }, `${tc.elapsed_s != null ? Number(tc.elapsed_s).toFixed(2) + ' s' : ''}`)
        ),
        el('pre', {}, 'arguments: ' + JSON.stringify(tc.arguments || {}, null, 2) + '\n\n' + (tc.response_preview || tc.response || '(no response)'))
      );
      wrap.append(detail);
    }
    msg.append(wrap);
  }
  if (!res.error) appendFreediveExtras(msg, res);
  if (!res.error) appendMcpExtras(msg, res);
  if (!res.error) appendBrowserExtras(msg, res);
  if (!res.error) appendChatChanges(msg, res);
  if (!res.error) {
    const bits = [];
    if (res.model) bits.push(res.model_source === 'endpoint' ? `${res.endpoint_name || 'endpoint'} / ${res.model}` : res.model);
    if (res.project_id) bits.push('project linked');
    const reasoningWord = res.reasoning && res.reasoning !== 'auto' ? res.reasoning : (res.thinking_mode || '');
    if (res.tab === 'coding') {
      if (reasoningWord) bits.push(`reasoning: ${reasoningWord}`);
      if (res.thinking_note || res.reasoning_note) bits.push(res.thinking_note || res.reasoning_note);
      if (res.self_check && res.self_check.ran) bits.push(res.self_check.kind === 'review_pass' ? 'review pass' : 'self check');
      if (res.acceptance) bits.push(`approval: ${res.acceptance === 'ask' ? 'every time' : (res.acceptance === 'ask_once' ? 'once per action type' : 'auto')}`);
    } else if (reasoningWord) {
      bits.push(`reasoning: ${reasoningWord}`);
      if (res.reasoning_note) bits.push(res.reasoning_note);
    }
    if (res.agent_note) bits.push(res.agent_note);
    if (Array.isArray(res.skills_attached) && res.skills_attached.length) {
      bits.push('skills: ' + res.skills_attached.map(s => (s.name || s.id) + ' (' + s.source + ')').join(', '));
    }
    if (res.reasoning_true_top) bits.push('true top level: ' + res.reasoning_true_top);
    if (Array.isArray(res.reasoning_extras) && res.reasoning_extras.length) bits.push('extras: ' + res.reasoning_extras.join(', '));
    if (res.resumed) bits.push(res.resumed);
    const attachedNames = Array.isArray(res.tools_attached) ? res.tools_attached : [];
    if (attachedNames.length) bits.push('tools attached: ' + attachedNames.join(', '));
    else if (res.tool_service) bits.push(`tool: ${res.tool_service}`);
    else if (res.tab !== 'coding') bits.push('tools attached: none');
    const fdCalls = (res.tool_calls || []).filter(tc => String(tc.name || '').startsWith('freedive_'));
    if (fdCalls.length) bits.push('computer use: ' + fdCalls.map(tc => tc.name).join(', '));
    if (res.elapsed_s != null) bits.push(`${res.elapsed_s} s`);
    if (res.rounds) bits.push(`${res.rounds.length} round${res.rounds.length === 1 ? '' : 's'}`);
    if (res.usage_total && res.usage_total.total_tokens) bits.push(`${res.usage_total.total_tokens} tokens`);
    if (res.thinking) bits.push('thinking on');
    const meta = el('div', { class: 'msg-meta' }, bits.join(' · '));
    if (res.route_reason) {
      meta.append(' ', el('span', { class: 'route-badge' + (res.route_role ? ' role-' + res.route_role : ''), title: res.route_reason }, res.route_reason));
    }
    msg.append(meta);
    appendModeFooter(msg, res);
  } else if (res.mode_notice) {
    msg.append(el('div', { class: 'msg-mode-notice', role: 'status' }, res.mode_notice));
  }
  if (!res.error) {
    const regenBtn = msg.querySelector('.reply-regen');
    if (regenBtn) regenBtn.addEventListener('click', () => regenerateReply(msg));
  }
  renderVersionBar(msg);
  return msg;
}

function defaultReplyCtx(box) {
  const isCoding = !!(box && box.id === 'cw-chat-messages');
  return {
    tab: isCoding ? 'coding' : 'chat',
    votes: isCoding ? CW.chatVotes : state.chatVotes,
    getChatId: () => (isCoding ? CW.chatId : state.chatId),
    projectId: isCoding && CW.current ? CW.current.id : ''
  };
}

function appendAssistantMessage(res, opts = {}) {
  const box = msgBox(opts);
  hideEmptyIn(box);
  const isCoding = !!(box && box.id === 'cw-chat-messages');
  const msg = el('div', { class: 'msg assistant' });
  const versions = (Array.isArray(res && res.versions) && res.versions.length)
    ? res.versions.slice() : [res || {}];
  msg._versions = versions;
  const activeIdx = (typeof opts.activeVersion === 'number')
    ? opts.activeVersion : (versions.length - 1);
  msg._versionIndex = Math.max(0, Math.min(versions.length - 1, activeIdx));
  msg._tab = isCoding ? 'coding' : 'chat';
  const baseCtx = Object.assign({}, defaultReplyCtx(box), opts.ctx || {});
  if (isCoding) baseCtx.tab = 'coding';
  msg._ctx = baseCtx;
  const shown = versions[msg._versionIndex];
  const mid = shown && shown.message_id ? String(shown.message_id) : '';
  if (mid) { msg.id = 'msg-' + mid; msg.dataset.messageId = mid; }
  renderAssistantMessage(msg, shown, { vote: opts.vote || null, ctx: baseCtx });
  box.append(msg);
  scrollBox(box);
  return msg;
}

function setReplyVersion(msg, idx, focusSel) {
  if (!msg || !Array.isArray(msg._versions) || !msg._versions.length) return;
  if (idx < 0 || idx >= msg._versions.length) return;
  msg._versionIndex = idx;
  const shown = msg._versions[idx];
  renderAssistantMessage(msg, shown, { ctx: msg._ctx || null });
  if (focusSel) {
    const b = msg.querySelector(focusSel);
    if (b && !b.disabled) { try { b.focus(); } catch (e) { /* ok */ } }
  }
}

function renderVersionBar(msg) {
  const versions = msg._versions || [];
  if (versions.length < 2) return;
  const idx = msg._versionIndex || 0;
  const ver = versions[idx] || {};
  const isNewest = idx === versions.length - 1;
  const bar = el('div', { class: 'reply-versions', role: 'group', 'aria-label': 'Reply versions' });
  const left = el('button', {
    type: 'button', class: 'btn btn-ghost btn-xs ver-btn ver-prev',
    'aria-label': 'Show older version', title: 'Show the older version'
  }, '\u2039');
  const right = el('button', {
    type: 'button', class: 'btn btn-ghost btn-xs ver-btn ver-next',
    'aria-label': 'Show newer version', title: 'Show the newer version'
  }, '\u203A');
  left.disabled = idx <= 0;
  right.disabled = idx >= versions.length - 1;
  left.addEventListener('click', () => setReplyVersion(msg, idx - 1, '.ver-prev'));
  right.addEventListener('click', () => setReplyVersion(msg, idx + 1, '.ver-next'));
  const parts = [left,
    el('span', { class: 'ver-count', role: 'status' }, `${idx + 1} of ${versions.length}`),
    right,
    el('span', { class: 'ver-newest' }, isNewest ? 'Newest' : 'Not newest')];
  if (ver.created) parts.push(el('span', { class: 'ver-time' }, fmtWhen(ver.created)));
  bar.append(...parts);
  msg.append(bar);
}

function replyVersionsOf(msg) {
  return (msg && Array.isArray(msg._versions) && msg._versions.length) ? msg._versions : [];
}

function findPrecedingUserText(msg) {
  let n = msg ? msg.previousElementSibling : null;
  while (n) {
    if (n.classList && n.classList.contains('user')) {
      if (n._rawText != null) return String(n._rawText);
      const b = n.querySelector('.msg-bubble');
      return b ? b.textContent : '';
    }
    n = n.previousElementSibling;
  }
  return '';
}

function applyRegenerateVersion(msg, res) {
  if (!msg) return;
  if (!Array.isArray(msg._versions)) msg._versions = [];
  msg._versions.push(res);
  msg._versionIndex = msg._versions.length - 1;
  msg.hidden = false;
  renderAssistantMessage(msg, res, { ctx: msg._ctx || null, vote: res.vote || null });
  if (msg._histRef) msg._histRef.content = res.reply || '';
  const mid = res && res.message_id ? String(res.message_id) : '';
  if (mid) { msg.dataset.messageId = mid; msg.id = 'msg-' + mid; }
}

function regenerateReply(msg) {
  const tab = msg && msg._tab ? msg._tab
    : (msg && msg.closest && msg.closest('#cw-chat-messages') ? 'coding' : 'chat');
  if (threadBusy(tab)) {
    showToast('Wait for the running reply to finish before you regenerate.', true);
    return;
  }
  const versions = replyVersionsOf(msg);
  if (!versions.length) return;
  if (tab === 'coding') regenerateCodingReply(msg);
  else regenerateChatReply(msg);
}

async function regenerateChatReply(msg) {
  if (state.busy) { showToast('Wait for the running reply to finish before you regenerate.', true); return; }
  const chatId = state.chatId;
  if (!chatId) { showToast('Send a message first, then regenerate its reply.', true); return; }
  const versions = replyVersionsOf(msg);
  const targetId = versions[versions.length - 1].message_id || msg._messageId || '';
  if (!targetId) return;
  const prompt = findPrecedingUserText(msg);
  const model = ($('#chat-model') || {}).value || 'auto';
  const mode = ($('#chat-mode') || {}).value || 'auto';
  const toolSel = ($('#chat-tool') || {}).value || 'auto';
  const reasoning = ($('#chat-reasoning') || {}).value || 'auto';
  const projectId = ($('#chat-project') || {}).value || '';
  const acceptance = ($('#chat-acceptance') || {}).value || 'ask';
  const payload = { message: prompt, model, mode, tool: toolSel, reasoning, project_id: projectId,
    history: [], acceptance, subagent: ($('#chat-agent') || {}).value || '',
    skills: pickedSkills('chat').slice(), turn_id: newTurnId(), chat_id: chatId, regenerate_of: targetId };
  const limEl = $('#chat-token-limit');
  if (limEl) payload.token_limit = String(limEl.value || '').trim() === '' ? '' : Number(String(limEl.value).trim());
  state.busy = true;
  state.chatHandoff = false;
  state.chatTurnFailed = false;
  state.chatTurnStopped = false;
  const sendBtn = $('#chat-send'); if (sendBtn) sendBtn.disabled = true;
  const stopBtn = $('#chat-stop');
  if (stopBtn) { stopBtn.hidden = false; stopBtn.disabled = false; stopBtn.textContent = 'Stop'; }
  setChatStatus('Bubba is writing a new version of this reply...', 'loading');
  msg.hidden = true;
  const stream = appendStreamingMessage('');
  if (msg.parentNode) msg.parentNode.insertBefore(stream, msg);
  const s = { turnId: payload.turn_id, model: payload.model, mode: payload.mode, userText: prompt,
    partial: '', stopping: false, switching: false, ctrl: new AbortController(), payload, msg: stream };
  let resolveDone;
  s.donePromise = new Promise((resolve) => { resolveDone = resolve; });
  state.chatStream = s;
  const rounds = { auto: 8, low: 2, medium: 4, high: 6, ultra: 10, bubba: 16 }[payload.reasoning] || 8;
  const waitMs = (rounds + 2) * 300000 + 15000;
  const timer = setTimeout(() => { try { s.ctrl.abort(); } catch (e) { /* ok */ } }, waitMs);
  let result = null;
  let streamErr = null;
  try {
    const resp = await fetch('/api/chat/stream', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: s.ctrl.signal
    });
    if (!resp.ok || !resp.body) {
      let txt = '';
      try { txt = await resp.text(); } catch (e) { /* no body */ }
      let emsg = 'The site did not answer the streaming reply (HTTP ' + resp.status + ').';
      try {
        const data = JSON.parse(txt);
        if (data && data.error) emsg = String(data.error);
      } catch (e) { emsg += ' ' + txt.slice(0, 300); }
      throw new Error(emsg);
    }
    await readNdjson(resp, (ev) => {
      if (!ev || !ev.type) return;
      if (ev.type === 'delta') { s.partial += (ev.text || ''); scheduleStreamRender(s); }
      else if (ev.type === 'done') { result = ev.result; }
      else if (ev.type === 'error') { streamErr = ev; }
    });
    clearTimeout(timer);
    stream.remove();
    if (streamErr) throw new Error(streamErr.error || 'The reply failed.');
    if (!result) throw new Error('The reply ended without a result. Press Regenerate to try again.');
    if (result.stopped) state.chatTurnStopped = true;
    if (result.chat_id) state.chatId = result.chat_id;
    if (result.auto_pin !== undefined) state.chatPin = result.auto_pin;
    applyRegenerateVersion(msg, result);
    if (result.paused) showLimitPause('chat', result); else clearLimitPause('chat');
    setChatStatus(`New version ready in ${result.elapsed_s} s · ${result.model || ''}`, 'online');
    updateChatModelNote();
    loadChatHist(false);
    loadChatList();
    loadVoteSummary();
    loadStatus(true);
  } catch (e) {
    clearTimeout(timer);
    try { stream.remove(); } catch (err) { /* ok */ }
    msg.hidden = false;
    if (e && e.name === 'AbortError') {
      if (s.stopping) state.chatTurnStopped = true; else state.chatTurnFailed = true;
      setChatStatus(s.stopping ? 'Stopped. The reply on screen is kept.' : 'The page wait ended and the stream was closed.', s.stopping ? '' : 'offline');
    } else {
      state.chatTurnFailed = true;
      const emsg = (e && e.message) || 'Regenerate failed';
      setChatStatus('Request failed: ' + emsg, 'offline');
      showToast(emsg, true);
    }
  } finally {
    clearTimeout(timer);
    state.chatStream = null;
    state.busy = false;
    if (sendBtn) sendBtn.disabled = false;
    if (stopBtn) { stopBtn.hidden = true; stopBtn.disabled = false; stopBtn.textContent = 'Stop'; }
    msg.hidden = false;
    if (resolveDone) resolveDone();
    const outcome = state.chatTurnFailed ? 'error' : (state.chatTurnStopped ? 'stopped' : 'ok');
    msgQueueAfterTurn('chat', outcome);
  }
}

async function regenerateCodingReply(msg) {
  if (CW.chatBusy) { showToast('Wait for the running reply to finish before you regenerate.', true); return; }
  if (!CW.current) { showToast('Open a project first.', true); return; }
  const versions = replyVersionsOf(msg);
  const targetId = versions[versions.length - 1].message_id || msg._messageId || '';
  if (!targetId) return;
  const prompt = findPrecedingUserText(msg);
  const model = (cwEl('cw-chat-model') || {}).value || 'bubba-4b-coding';
  const tool = (cwEl('cw-chat-tool') || {}).value || 'auto';
  const acceptance = (cwEl('cw-chat-acceptance') || {}).value || 'ask';
  const thinking = (cwEl('cw-chat-thinking') || {}).value || 'medium';
  const mode = (cwEl('cw-chat-mode') || {}).value || 'auto';
  const tab = cwActiveTab();
  const sel = cwCurrentSelection();
  const useContext = !CW.chatContextDismissed;
  const openFile = useContext && tab ? tab.path : null;
  const selection = useContext && sel ? { startLine: sel.startLine, endLine: sel.endLine, text: sel.text } : null;
  const turnId = newTurnId();
  const payload = { project_id: CW.current.id, message: prompt, model, mode, tool, acceptance, thinking,
    history: (CW.chatHistory || []).slice(-20), open_file: openFile, selection,
    subagent: (cwEl('cw-chat-agent') || {}).value || '', skills: [], turn_id: turnId, regenerate_of: targetId };
  if (CW.chatId) payload.chat_id = CW.chatId;
  CW.chatBusy = true;
  CW.chatTurnId = turnId;
  CW.chatTurnFailed = false;
  CW.chatTurnStopped = false;
  const sendBtn = cwEl('cw-chat-send'); if (sendBtn) sendBtn.disabled = true;
  const stopBtn = cwEl('cw-chat-stop'); if (stopBtn) stopBtn.hidden = false;
  const note = cwEl('cw-chat-note');
  if (note) { note.textContent = 'Bubba is writing a new version of this reply...'; note.classList.remove('is-error'); }
  const box = cwEl('cw-chat-messages');
  msg.hidden = true;
  const typing = appendTyping({ box, id: 'cw-typing-msg' });
  if (msg.parentNode) msg.parentNode.insertBefore(typing, msg);
  const ctrl = new AbortController();
  CW.chatAbort = ctrl;
  const roundsByTier = { auto: 4, low: 2, medium: 4, high: 6, ultra: 10, bubba: 16 };
  const waitRounds = (roundsByTier[thinking] || 4) + 2;
  const timer = setTimeout(() => { try { ctrl.abort(); } catch (e) { /* ok */ } }, waitRounds * 300000 + 15000);
  try {
    const res = await fetchJson('/api/coding/chat', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: ctrl.signal
    });
    clearTimeout(timer);
    typing.remove();
    if (res.stopped) CW.chatTurnStopped = true;
    if (res.chat_id) CW.chatId = res.chat_id;
    if (res.auto_pin !== undefined) CW.chatPin = res.auto_pin;
    if (res.context) CW.chatLastContext = res.context;
    applyRegenerateVersion(msg, res);
    if (res.paused) showLimitPause('coding', res); else clearLimitPause('coding');
    if (note) {
      note.classList.remove('is-error');
      note.textContent = 'New version ready in ' + res.elapsed_s + ' s' + (res.model ? ' · ' + res.model : '');
    }
    cwRenderContextDetails();
    loadCwHist(false);
    refreshBranchRestore('coding');
  } catch (e) {
    clearTimeout(timer);
    typing.remove();
    msg.hidden = false;
    if (ctrl.signal.aborted) {
      CW.chatTurnStopped = true;
      if (note) { note.classList.remove('is-error'); note.textContent = 'Stopped by you. The reply on screen is kept.'; }
    } else {
      CW.chatTurnFailed = true;
      const emsg = e.message || 'Regenerate failed';
      if (note) { note.classList.add('is-error'); note.textContent = 'Request failed: ' + emsg; }
      showToast(emsg, true);
    }
  } finally {
    CW.chatBusy = false;
    CW.chatAbort = null;
    if (sendBtn) sendBtn.disabled = false;
    if (stopBtn) stopBtn.hidden = true;
    msg.hidden = false;
    const outcome = CW.chatTurnFailed ? 'error' : (CW.chatTurnStopped ? 'stopped' : 'ok');
    msgQueueAfterTurn('coding', outcome);
  }
}

function appendJoinMarker(text) {
  const box = $('#chat-messages');
  hideEmptyIn(box);
  const row = el('div', { class: 'msg-join', role: 'status' }, text || 'Model switched. Continued from the text above.');
  box.append(row);
  scrollBox(box);
  return row;
}

function appendChatChanges(msg, res) {
  if (res.tab === 'coding') return;
  const changes = (Array.isArray(res.changes) ? res.changes : []).filter(c => c && !c.isUndo && c.state === 'pending');
  if (!changes.length || !res.project_id) return;
  const wrap = el('div', { class: 'msg-changes', role: 'group', 'aria-label': 'Project changes waiting for approval' });
  wrap.append(el('p', { class: 'msg-changes-note' },
    changes.length + ' project change' + (changes.length === 1 ? '' : 's') + ' waiting in the Change log.'));
  for (const ch of changes) {
    const status = el('span', { class: 'cw-change-state st-pending' }, 'pending approval');
    const row = el('div', { class: 'msg-change-row', dataset: { changeId: ch.id } },
      el('span', { class: 'msg-change-path' }, ch.path || ch.id || 'change'), status);
    const act = async (action) => {
      try {
        await fetchJson('/api/coding/changes/' + action, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: res.project_id, change_id: ch.id })
        });
        status.textContent = action === 'keep' ? 'kept' : 'undone';
        row.querySelectorAll('button').forEach(b => { b.disabled = true; });
        showToast(action === 'keep' ? 'Change kept.' : 'Change undone.');
      } catch (e) { showToast(e.message || 'That change action failed', true); }
    };
    row.append(
      el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => { act('keep'); } }, 'Keep'),
      el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => { act('undo'); } }, 'Undo'));
    wrap.append(row);
  }
  wrap.append(el('a', { class: 'msg-changes-link', href: '#coding' }, 'Open Coding > Changes'));
  msg.append(wrap);
}

function appendModeFooter(msg, res) {
  const badge = res.mode_badge || (res.mode && (res.mode.badge || res.mode.badge_text)) || '';
  if (badge) {
    const line = el('div', { class: 'msg-mode-line' }, badge);
    const mode = res.mode && typeof res.mode === 'object' ? res.mode : {};
    line.append(' ', el('details', { class: 'msg-details msg-mode-details' },
      el('summary', {}, 'Details'),
      el('pre', {}, JSON.stringify({
        mode: mode.mode, name: mode.name, model: mode.model, reason: mode.reason,
        score: mode.score, signals: mode.signals, requested_mode: mode.requested_mode,
        fallback: mode.fallback, rounds: mode.rounds, reasoning: mode.reasoning
      }, null, 2))));
    msg.append(line);
  }
  if (res.mode_notice) msg.append(el('div', { class: 'msg-mode-notice', role: 'status' }, res.mode_notice));
  if (res.stopped) {
    msg.append(el('div', { class: 'msg-stopped', role: 'status' },
      res.stopped_marker || 'Stopped by you. The text so far is kept.'));
  }
}

function appendTyping(opts = {}) {
  const box = msgBox(opts);
  hideEmptyIn(box);
  const wrap = el('div', { class: 'msg assistant', id: opts.id || 'typing-msg' },
    el('div', { class: 'msg-role' }, 'Bubba'),
    el('div', { class: 'typing' }, el('i'), el('i'), el('i'))
  );
  box.append(wrap);
  scrollBox(box);
  return wrap;
}

function scrollChat() {
  const box = $('#chat-messages');
  box.scrollTop = box.scrollHeight;
}

function updateChatModelNote() {
  const note = $('#chat-model-note');
  const pick = $('#chat-pick-again');
  const sel = $('#chat-model');
  if (!note || !sel) return;
  const pin = state.chatPin;
  if (sel.value === 'auto') {
    note.textContent = pin && pin.model
      ? `Auto is pinned to ${pin.model} for this chat. Pick again clears the pin.`
      : 'Auto picks one model for this chat, then keeps it.';
  } else {
    note.textContent = `Pinned to ${sel.value} for this chat and for new chats (pick Auto to undo).`;
  }
  if (pick) pick.hidden = !(pin && pin.model);
}

function updateChatEmptyNote() {
  const note = document.querySelector('#chat-empty-models');
  const sel = $('#chat-model');
  if (!note || !sel) return;
  const real = Array.from(sel.options).filter(o => o.value !== 'auto' && o.value !== ADD_MODEL_VALUE);
  if (!real.length) {
    note.hidden = false;
    note.textContent = 'No model is installed yet. Press Add Model in the Model list to add a GGUF file, or run download-bubba.cmd, then start again.';
  } else {
    note.hidden = true;
    note.textContent = '';
  }
}

function resetChatBox() {
  const box = $('#chat-messages');
  box.textContent = '';
  box.append(el('div', { class: 'chat-empty', id: 'chat-empty' },
    el('div', { class: 'chat-empty-mark' }, 'B'),
    el('h3', {}, 'Start a local conversation'),
    el('p', {}, 'Type / for commands, or just ask. Auto picks a local model for you; you can change it in the Model list. Add text, code or image files with the Attach button, or drag and drop or paste them into the message box.'),
    el('p', { class: 'footnote', id: 'chat-empty-models', hidden: true })
  ));
  updateChatEmptyNote();
}

function histApplySelect(id, value, fallback) {
  const sel = document.getElementById(id);
  if (!sel) return;
  const opts = Array.from(sel.options).map(o => o.value);
  sel.value = opts.includes(value) ? value : fallback;
  if (sel.id) modelPickRefresh(sel.id);
}

function startNewChat() {
  if (state.busy) return;
  cancelEditMode('chat', false);
  state.chatId = null;
  state.chatPin = null;
  state.chatVotes = {};
  state.history = [];
  resetChatBox();
  const defs = state.chatDefaults || { model: 'auto', mode: 'auto', reasoning: 'auto', tool: 'auto', project_id: '', acceptance: 'ask' };
  histApplySelect('chat-model', defs.model || 'auto', 'auto');
  histApplySelect('chat-mode', defs.mode || 'auto', 'auto');
  histApplySelect('chat-reasoning', defs.reasoning || 'auto', 'auto');
  histApplySelect('chat-tool', defs.tool || 'auto', 'auto');
  histApplySelect('chat-acceptance', defs.acceptance || 'ask', 'ask');
  const projSel = $('#chat-project');
  if (projSel) {
    const vals = Array.from(projSel.options).map(o => o.value);
    projSel.value = defs.project_id && vals.includes(defs.project_id) ? defs.project_id : '';
  }
  const recent = $('#chat-recent');
  if (recent) recent.value = '';
  renderChatHist();
  refreshBranchRestore('chat');
  setChatStatus('Ready. New chat.', '');
  updateChatModelNote();
}

async function loadChatList() {
  const recent = $('#chat-recent');
  if (!recent) return;
  try {
    const data = await fetchJson('/api/chat/list');
    const chats = Array.isArray(data.chats) ? data.chats : [];
    state.chatChats = chats;
    recent.textContent = '';
    recent.append(el('option', { value: '' }, chats.length ? `Recent chats (${chats.length})` : 'No saved chats yet'));
    for (const c of chats) {
      const when = String(c.updated || '').replace('T', ' ').slice(0, 16);
      recent.append(el('option', { value: c.chat_id }, `${c.title || 'New chat'} · ${when}`));
    }
    recent.value = state.chatId && chats.some(c => c.chat_id === state.chatId) ? state.chatId : '';
  } catch (e) { /* the chat still works without the recent list */ }
}

async function loadChatHistory(chatId) {
  if (!chatId) return;
  cancelEditMode('chat', false);
  const mySeq = (loadChatHistory._seq = (loadChatHistory._seq || 0) + 1);
  try {
    const data = await fetchJson('/api/chat/history?chat_id=' + encodeURIComponent(chatId));
    if (mySeq !== loadChatHistory._seq) return;
    const msgs = Array.isArray(data.messages) ? data.messages : [];
    state.chatId = data.chat_id || chatId;
    state.chatPin = data.auto_pin || null;
    state.chatVotes = data.votes && typeof data.votes === 'object' ? data.votes : {};
    state.history = [];
    resetChatBox();
    if (msgs.length) {
      hideChatEmpty();
    } else {
      const empty = $('#chat-empty');
      if (empty) {
        empty.querySelector('h3').textContent = 'This chat has no saved messages yet';
        empty.querySelector('p').textContent = 'Send a message to continue this chat.';
      }
    }
    let lastModelReq = null;
    for (const m of msgs) {
      if (m.role === 'user') {
        const umsg = appendUserMessage(m.content || '', { messageId: m.message_id, edited: !!m.edited, tab: 'chat', attachments: m.attachments || [] });
        const uent = { role: 'user', content: m.content || '' };
        state.history.push(uent);
        umsg._histRef = uent;
        if (m.model_requested) lastModelReq = m.model_requested;
      } else if (m.role === 'join') {
        appendJoinMarker(m.content || 'Model switched. Continued from the text above.');
      } else if (m.role === 'assistant') {
        const amsg = appendAssistantMessage(m, { vote: m.vote || state.chatVotes[m.message_id] || null });
        const aent = { role: 'assistant', content: m.reply || m.content || '' };
        state.history.push(aent);
        if (amsg) amsg._histRef = aent;
      }
    }
    const prefs = data.prefs && typeof data.prefs === 'object' ? data.prefs : {};
    histApplySelect('chat-model', prefs.model || lastModelReq || 'auto', 'auto');
    const modePin = data.mode_pin && typeof data.mode_pin === 'object' ? data.mode_pin : null;
    const wantMode = prefs.mode || (modePin && modePin.manual ? modePin.mode : 'auto');
    histApplySelect('chat-mode', wantMode || 'auto', 'auto');
    histApplySelect('chat-reasoning', prefs.reasoning || 'auto', 'auto');
    histApplySelect('chat-tool', prefs.tool || 'auto', 'auto');
    histApplySelect('chat-acceptance', prefs.acceptance || 'ask', 'ask');
    const recent = $('#chat-recent');
    if (recent) recent.value = state.chatId;
    const projSel = $('#chat-project');
    const linkedProj = prefs.project_id !== undefined && prefs.project_id !== null && prefs.project_id !== ''
      ? prefs.project_id : (data.project_id || '');
    if (projSel && linkedProj && !Array.from(projSel.options).some(o => o.value === linkedProj)) {
      await loadChatProjects();
    }
    if (projSel) projSel.value = linkedProj || '';
    setChatStatus(msgs.length ? `Restored chat · ${msgs.length} message${msgs.length === 1 ? '' : 's'}` : 'New chat.', '');
    updateChatModelNote();
    renderChatHist();
    scrollChat();
    refreshBranchRestore('chat');
  } catch (e) {
    showToast(e.message || 'Could not load chat history', true);
  }
}

async function loadVoteSummary() {
  const sumEl = $('#chat-vote-summary');
  if (!sumEl) return;
  try {
    const sum = await fetchJson('/api/chat/votes/summary?tab=chat');
    sumEl.textContent = chatVoteSummaryText(sum);
  } catch (e) { /* the summary is optional */ }
}

async function loadChatProjects() {
  const sel = $('#chat-project');
  if (!sel) return;
  const cur = sel.value || '';
  try {
    const res = await fetchJson('/api/coding/projects');
    const projects = Array.isArray(res.projects) ? res.projects : [];
    state.chatFolders = projects;
    renderChatFolders();
    sel.textContent = '';
    sel.append(el('option', { value: '' }, 'None'));
    for (const p of projects) {
      sel.append(el('option', { value: p.id }, p.name || p.id));
    }
    if (Array.from(sel.options).some(o => o.value === cur)) sel.value = cur;
  } catch (e) { /* the chat still works without the project list */ }
}

/* ---------------- Pass 103b: history lists, actions, search and picks ---------------- */

const CHAT_HIST = { archived: false, chats: [], total: 0, hasMore: false, timer: null, seq: 0 };
const HIST_DELETE = { tab: 'chat', chat: null };

function histGroupChats(chats) {
  const now = new Date();
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const startYest = new Date(startToday); startYest.setDate(startYest.getDate() - 1);
  const start7 = new Date(startToday); start7.setDate(start7.getDate() - 7);
  const buckets = { Pinned: [], Today: [], Yesterday: [], 'Previous 7 days': [], Older: [] };
  for (const c of chats || []) {
    if (c.pinned) { buckets.Pinned.push(c); continue; }
    const d = new Date(String(c.updated || ''));
    if (Number.isNaN(d.getTime())) { buckets.Older.push(c); continue; }
    if (d >= startToday) buckets.Today.push(c);
    else if (d >= startYest) buckets.Yesterday.push(c);
    else if (d >= start7) buckets['Previous 7 days'].push(c);
    else buckets.Older.push(c);
  }
  return buckets;
}

function histTimeText(iso) {
  const d = new Date(String(iso || ''));
  if (Number.isNaN(d.getTime())) return '';
  const now = new Date();
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (d >= startToday) return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function histNote(id, text, isError = false) {
  const n = document.getElementById(id);
  if (!n) return;
  n.textContent = text || '';
  n.className = 'hist-note' + (isError ? ' is-error' : '');
}

function histHighlight(text, q) {
  const wrap = el('span', { class: 'hist-hit-text' });
  const t = String(text || '');
  const lower = t.toLowerCase();
  const ql = String(q || '').toLowerCase();
  if (!ql) { wrap.textContent = t; return wrap; }
  let i = 0;
  while (i < t.length) {
    const at = lower.indexOf(ql, i);
    if (at < 0) { wrap.append(document.createTextNode(t.slice(i))); break; }
    if (at > i) wrap.append(document.createTextNode(t.slice(i, at)));
    wrap.append(el('mark', {}, t.slice(at, at + q.length)));
    i = at + q.length;
  }
  return wrap;
}

function histCloseMenus() {
  for (const m of $$('.hist-menu')) m.hidden = true;
}

document.addEventListener('click', (ev) => {
  if (ev.target.closest && ev.target.closest('.hist-menu, .hist-menu-btn')) return;
  histCloseMenus();
});

function jumpToMessage(box, messageId) {
  if (!box) return false;
  const mid = String(messageId || '');
  if (!mid) return false;
  let target = null;
  for (const n of box.querySelectorAll('.msg[data-message-id]')) {
    if (n.dataset.messageId === mid) { target = n; break; }
  }
  if (!target) return false;
  for (const n of document.querySelectorAll('.msg.is-jump')) n.classList.remove('is-jump');
  target.classList.add('is-jump');
  try { target.scrollIntoView({ block: 'center' }); } catch (e) { /* ok */ }
  return true;
}

function histBuildRow(tab, c, active) {
  const row = el('div', { class: 'hist-row' + (active ? ' is-active' : ''), role: 'listitem' });
  const main = el('button', {
    type: 'button', class: 'hist-row-main', title: c.title || 'New chat',
    'aria-current': active ? 'true' : null
  });
  const title = el('span', { class: 'hist-row-title' }, c.title || 'New chat');
  const time = el('span', { class: 'hist-row-time' }, histTimeText(c.updated));
  main.append(title, time);
  main.addEventListener('click', () => { histOpenChat(tab, c); });
  const menuBtn = el('button', {
    type: 'button', class: 'hist-menu-btn', 'aria-label': 'Chat actions for ' + (c.title || 'New chat'),
    'aria-haspopup': 'menu', title: 'Chat actions'
  }, '\u2026');
  menuBtn.addEventListener('click', (ev) => {
    ev.stopPropagation();
    const menu = row.querySelector('.hist-menu');
    const wasHidden = menu.hidden;
    histCloseMenus();
    menu.hidden = !wasHidden;
    if (!menu.hidden) {
      menu.classList.remove('is-up');
      const r = menu.getBoundingClientRect();
      if (r.bottom > window.innerHeight - 8) menu.classList.add('is-up');
    }
  });
  const menu = el('div', { class: 'hist-menu', role: 'menu', hidden: true });
  const act = (label, fn, extra = '') => {
    const b = el('button', { type: 'button', class: 'hist-menu-item' + (extra ? ' ' + extra : ''), role: 'menuitem' }, label);
    b.addEventListener('click', (ev) => { ev.stopPropagation(); menu.hidden = true; fn(); });
    return b;
  };
  menu.append(
    act('Rename', () => histStartRename(tab, c, row)),
    act(c.pinned ? 'Unpin' : 'Pin', () => histAction(tab, c, c.pinned ? 'unpin' : 'pin')),
    c.archived ? act('Restore', () => histAction(tab, c, 'unarchive'))
      : act('Archive', () => histAction(tab, c, 'archive')),
    act('Delete', () => openHistDelete(tab, c), 'is-danger')
  );
  row.append(main, menuBtn, menu);
  return row;
}

function histStartRename(tab, c, row) {
  const titleEl = row.querySelector('.hist-row-title');
  if (!titleEl) return;
  const input = el('input', {
    type: 'text', class: 'hist-rename-input', value: c.title || '', maxlength: 80,
    'aria-label': 'New chat title'
  });
  let done = false;
  const finish = (save) => {
    if (done) return;
    done = true;
    if (save) histRename(tab, c, input.value);
    else histReload(tab);
  };
  input.addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); ev.stopPropagation(); finish(true); }
    else if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); finish(false); }
  });
  input.addEventListener('blur', () => { setTimeout(() => { if (!done) finish(false); }, 0); });
  titleEl.replaceWith(input);
  input.focus();
  try { input.select(); } catch (e) { /* ok */ }
}

async function histRename(tab, c, value) {
  const title = String(value || '').trim();
  if (!title) { histReload(tab); return; }
  try {
    const body = { tab, chat_id: c.chat_id, title };
    if (tab === 'coding') body.project_id = c.project_id;
    const res = await fetchJson('/api/chat/rename', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    c.title = res.title || title;
    showToast('Renamed to: ' + c.title);
    await histReload(tab);
  } catch (e) { showToast(e.message || 'Rename failed', true); }
}

async function histPinProject(p, tab) {
  const pinned = !p.pinned;
  try {
    const res = await fetchJson('/api/coding/projects/pin', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: p.id, pinned })
    });
    const proj = res.project || Object.assign({}, p, { pinned });
    showToast((pinned ? 'Pinned folder: ' : 'Unpinned folder: ') + (proj.name || p.name));
    await histReloadProjects();
  } catch (e) { showToast(e.message || 'Could not change the folder pin', true); }
}

async function histReloadProjects() {
  try {
    const res = await fetchJson('/api/coding/projects');
    const projects = Array.isArray(res.projects) ? res.projects : [];
    state.chatFolders = projects;
    CW.projects = projects;
    if (CW.current) {
      const hit = projects.find(x => x.id === CW.current.id);
      if (hit) CW.current = hit;
    }
    if (typeof cwRenderProjects === 'function') cwRenderProjects();
    renderChatFolders();
    await loadChatProjects();
  } catch (e) { /* the lists keep their old order */ }
}

function renderChatFolders() {
  const box = document.getElementById('chat-hist-folders');
  if (!box) return;
  box.textContent = '';
  const projects = state.chatFolders || [];
  if (!projects.length) { box.hidden = true; return; }
  box.hidden = false;
  box.append(el('div', { class: 'hist-group-head' }, 'Folders'));
  const linked = ($('#chat-project') || {}).value || '';
  for (const p of projects) {
    const isLinked = linked === p.id;
    const row = el('div', { class: 'hist-proj-row' + (isLinked ? ' is-active' : '') + (p.pinned ? ' is-pinned' : ''), role: 'listitem' },
      el('button', {
        type: 'button', class: 'hist-proj-pick', title: p.path,
        onclick: () => histPickChatFolder(p)
      }, p.name + (p.exists === false ? ' (missing)' : '')),
      el('button', {
        type: 'button', class: 'hist-proj-pin',
        'aria-label': (p.pinned ? 'Unpin folder ' : 'Pin folder ') + p.name,
        onclick: (ev) => { ev.stopPropagation(); histPinProject(p, 'chat'); }
      }, p.pinned ? 'Unpin' : 'Pin')
    );
    box.append(row);
  }
}

function histPickChatFolder(p) {
  const sel = $('#chat-project');
  if (!sel) return;
  sel.value = p.id;
  if (sel.value !== p.id) return;
  sel.dispatchEvent(new Event('change'));
  renderChatFolders();
}

async function histAction(tab, c, action) {
  try {
    const body = { tab, chat_id: c.chat_id, action };
    if (tab === 'coding') body.project_id = c.project_id;
    await fetchJson('/api/chat/action', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    const word = action === 'pin' ? 'Pinned' : action === 'unpin' ? 'Unpinned'
      : action === 'archive' ? 'Archived' : 'Restored';
    showToast(word + ': ' + (c.title || 'New chat'));
    await histReload(tab);
  } catch (e) { showToast(e.message || 'Chat action failed', true); }
}

function histReload(tab) {
  if (tab === 'coding') return loadCwHist(false);
  return loadChatHist(false);
}

async function histOpenChat(tab, c) {
  if (tab === 'chat') {
    if (state.busy) { showToast('Wait for the current reply to finish.', true); return; }
    await loadChatHistory(c.chat_id);
  } else {
    if (CW.chatBusy) { showToast('Wait for the current reply to finish.', true); return; }
    if (!CW.current || CW.current.id !== c.project_id) {
      const hit = (CW.projects || []).find(p => p.id === c.project_id);
      if (!hit) { showToast('Project not found: ' + (c.project_name || c.project_id), true); return; }
      await cwActivateProject(hit);
    }
    await cwLoadCodingChat(c.chat_id);
    renderCwHist();
  }
}

async function loadChatHist(append = false) {
  const box = document.getElementById('chat-hist-list');
  if (!box) return;
  const offset = append ? (CHAT_HIST.chats || []).length : 0;
  try {
    const data = await fetchJson('/api/chat/list?limit=50&offset=' + offset + '&archived=' + (CHAT_HIST.archived ? '1' : '0'));
    const rows = Array.isArray(data.chats) ? data.chats : [];
    CHAT_HIST.chats = append ? (CHAT_HIST.chats || []).concat(rows) : rows;
    CHAT_HIST.total = Number(data.total) || CHAT_HIST.chats.length;
    CHAT_HIST.hasMore = !!data.has_more;
    state.chatChats = CHAT_HIST.chats;
    renderChatHist();
  } catch (e) { histNote('chat-hist-note', e.message || 'Could not read chats', true); }
}

function renderChatHist() {
  const box = document.getElementById('chat-hist-list');
  if (!box) return;
  box.textContent = '';
  const more = document.getElementById('chat-hist-more');
  if (more) more.hidden = !CHAT_HIST.hasMore;
  const searching = (document.getElementById('chat-hist-search') || {}).value || '';
  if (searching.trim().length >= 2) return;
  const chats = CHAT_HIST.chats || [];
  const noteText = CHAT_HIST.archived
    ? ('Archived chats: ' + chats.length + '. Restore brings a chat back with its messages.')
    : (chats.length ? (CHAT_HIST.total + ' saved chat' + (CHAT_HIST.total === 1 ? '' : 's')) : 'No saved chats yet.');
  histNote('chat-hist-note', noteText);
  if (!chats.length) { box.append(el('p', { class: 'hist-empty' }, CHAT_HIST.archived ? 'No archived chats.' : 'Start a chat and it shows here.')); return; }
  const buckets = histGroupChats(chats);
  for (const name of Object.keys(buckets)) {
    const rows = buckets[name];
    if (!rows.length) continue;
    box.append(el('div', { class: 'hist-group-head' }, name));
    for (const c of rows) box.append(histBuildRow('chat', c, state.chatId === c.chat_id));
  }
}

function initHistoryUi() {
  const newBtn = document.getElementById('chat-hist-new');
  if (newBtn) newBtn.addEventListener('click', startNewChat);
  const arch = document.getElementById('chat-hist-arch-toggle');
  if (arch) arch.addEventListener('click', () => {
    CHAT_HIST.archived = !CHAT_HIST.archived;
    arch.setAttribute('aria-pressed', CHAT_HIST.archived ? 'true' : 'false');
    loadChatHist(false);
  });
  const more = document.getElementById('chat-hist-more');
  if (more) more.addEventListener('click', () => loadChatHist(true));
  const search = document.getElementById('chat-hist-search');
  if (search) search.addEventListener('input', () => histSearchSoon('chat'));
  const carch = document.getElementById('cw-hist-arch-toggle');
  if (carch) carch.addEventListener('click', () => {
    CW.histArchived = !CW.histArchived;
    carch.setAttribute('aria-pressed', CW.histArchived ? 'true' : 'false');
    loadCwHist(false);
  });
  const cmore = document.getElementById('cw-hist-more');
  if (cmore) cmore.addEventListener('click', () => loadCwHist(true));
  const csearch = document.getElementById('cw-hist-search');
  if (csearch) csearch.addEventListener('input', () => histSearchSoon('coding'));
  const dlg = document.getElementById('hist-delete-dialog');
  const input = document.getElementById('hist-delete-input');
  if (input) input.addEventListener('input', () => {
    const ok = document.getElementById('hist-delete-ok');
    if (ok) ok.disabled = input.value.trim() !== 'DELETE';
  });
  const cancel = document.getElementById('hist-delete-cancel');
  if (cancel) cancel.addEventListener('click', () => cwHideDialog('hist-delete-dialog'));
  const ok = document.getElementById('hist-delete-ok');
  if (ok) ok.addEventListener('click', confirmHistDelete);
  document.addEventListener('keydown', histGlobalKeys);
}

function histGlobalKeys(ev) {
  const mod = ev.ctrlKey || ev.metaKey;
  if (!mod || ev.altKey) return;
  const k = String(ev.key || '').toLowerCase();
  if (k === 'k') {
    const id = state.activeTab === 'coding' ? 'cw-hist-search' : (state.activeTab === 'chat' ? 'chat-hist-search' : null);
    if (!id) return;
    const inp = document.getElementById(id);
    if (inp) { ev.preventDefault(); inp.focus(); try { inp.select(); } catch (e) { /* ok */ } }
  } else if (k === 'n') {
    if (state.activeTab === 'coding') {
      if (CW.current) { ev.preventDefault(); cwNewCodingChat(); }
    } else if (state.activeTab === 'chat') {
      ev.preventDefault(); startNewChat();
    }
  }
}

async function loadPrefsDefaults() {
  try {
    const data = await fetchJson('/api/chat/prefs?tab=chat');
    state.chatDefaults = data.defaults || state.chatDefaults;
  } catch (e) { /* defaults stay at Auto/Default/None */ }
  try {
    const data = await fetchJson('/api/chat/prefs?tab=coding');
    CW.chatPickDefaults = data.defaults || CW.chatPickDefaults;
  } catch (e) { /* defaults stay at Auto/Default/None */ }
}

let prefsSaveTimer = null;
async function savePrefs(tab) {
  const body = { tab };
  if (tab === 'chat') {
    body.model = ($('#chat-model') || {}).value || 'auto';
    body.mode = ($('#chat-mode') || {}).value || 'auto';
    body.reasoning = ($('#chat-reasoning') || {}).value || 'auto';
    body.tool = ($('#chat-tool') || {}).value || 'auto';
    body.project_id = ($('#chat-project') || {}).value || '';
    body.acceptance = ($('#chat-acceptance') || {}).value || 'ask';
    if (state.chatId) body.chat_id = state.chatId;
  } else {
    body.model = (cwEl('cw-chat-model') || {}).value || 'auto';
    body.mode = (cwEl('cw-chat-mode') || {}).value || 'auto';
    body.reasoning = (cwEl('cw-chat-thinking') || {}).value || 'medium';
    body.tool = (cwEl('cw-chat-tool') || {}).value || 'auto';
    body.acceptance = (cwEl('cw-chat-acceptance') || {}).value || 'ask';
    if (CW.chatId) { body.chat_id = CW.chatId; body.project_id = CW.current ? CW.current.id : ''; }
  }
  try {
    const res = await fetchJson('/api/chat/prefs', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    if (res && res.defaults) {
      if (tab === 'chat') state.chatDefaults = res.defaults;
      else CW.chatPickDefaults = res.defaults;
    }
  } catch (e) { /* pick save is a convenience */ }
}
function savePrefsSoon(tab) {
  clearTimeout(prefsSaveTimer);
  prefsSaveTimer = setTimeout(() => { savePrefs(tab); }, 180);
}

function histSearchSoon(tab) {
  const st = tab === 'coding' ? CW : null;
  const inputId = tab === 'coding' ? 'cw-hist-search' : 'chat-hist-search';
  const inp = document.getElementById(inputId);
  const q = inp ? inp.value.trim() : '';
  clearTimeout(tab === 'coding' ? CW.histTimer : CHAT_HIST.timer);
  const run = () => histSearch(tab);
  if (tab === 'coding') CW.histTimer = setTimeout(run, 160);
  else CHAT_HIST.timer = setTimeout(run, 160);
  if (q.length < 2) run();
}

async function histSearch(tab) {
  const p = tab === 'coding' ? 'cw-hist' : 'chat-hist';
  const input = document.getElementById(p + '-search');
  const results = document.getElementById(p + '-search-results');
  const list = document.getElementById(p + '-list');
  const more = document.getElementById(p + '-more');
  if (!input || !results || !list) return;
  const q = input.value.trim();
  if (q.length < 2) {
    results.hidden = true;
    results.textContent = '';
    list.hidden = false;
    if (more) more.hidden = tab === 'coding' ? !(CW.histHasMore) : !CHAT_HIST.hasMore;
    if (tab === 'coding') renderCwHist(); else renderChatHist();
    histNote(p + '-note', q ? 'Type at least 2 letters to search.' : '');
    return;
  }
  list.hidden = true;
  if (more) more.hidden = true;
  results.hidden = false;
  const seq = tab === 'coding' ? (CW.histSeq = (CW.histSeq || 0) + 1) : (CHAT_HIST.seq += 1);
  results.textContent = '';
  results.append(el('p', { class: 'hist-empty' }, 'Searching...'));
  try {
    const data = await fetchJson('/api/chat/search?q=' + encodeURIComponent(q) + '&limit=200');
    if (tab === 'coding' ? seq !== CW.histSeq : seq !== CHAT_HIST.seq) return;
    results.textContent = '';
    const rows = Array.isArray(data.results) ? data.results : [];
    histNote(p + '-note', rows.length
      ? (rows.length + ' match' + (rows.length === 1 ? '' : 'es') + (data.truncated ? ' (first ' + rows.length + ' of ' + data.total + ')' : ''))
      : ('No matches for "' + q + '".'));
    if (!rows.length) { results.append(el('p', { class: 'hist-empty' }, 'No saved chat message matched.')); return; }
    for (const r of rows) {
      const btn = el('button', { type: 'button', class: 'hist-hit' });
      const where = r.tab === 'coding' ? ('Coding · ' + (r.project_name || r.project_id || '')) : 'Chat';
      btn.append(
        el('span', { class: 'hist-hit-head' },
          el('strong', { class: 'hist-hit-chat' }, r.title || 'New chat'),
          el('small', { class: 'hist-hit-meta' }, where + ' · ' + (r.role === 'user' ? 'your message' : 'reply') + ' · ' + histTimeText(r.created))),
        histHighlight(r.excerpt || '', q)
      );
      btn.addEventListener('click', () => histJumpToResult(r));
      results.append(btn);
    }
  } catch (e) {
    if (tab === 'coding' ? seq !== CW.histSeq : seq !== CHAT_HIST.seq) return;
    results.textContent = '';
    results.append(el('p', { class: 'hist-empty is-error' }, e.message || 'Search failed.'));
  }
}

async function histJumpToResult(r) {
  if (r.tab === 'chat') {
    if (state.busy) { showToast('Wait for the current reply to finish.', true); return; }
    selectTab('chat', { historyMode: 'push' });
    await loadChatHistory(r.chat_id);
    const ok = jumpToMessage(document.getElementById('chat-messages'), r.message_id);
    if (!ok) showToast('Opened the chat. The matching message is not shown in this page.', true);
  } else {
    if (CW.chatBusy) { showToast('Wait for the current reply to finish.', true); return; }
    selectTab('coding', { historyMode: 'push' });
    if (!CW.current || CW.current.id !== r.project_id) {
      const hit = (CW.projects || []).find(p => p.id === r.project_id);
      if (hit) await cwActivateProject(hit);
      else await cwLoadProjects(r.project_id);
    }
    await cwLoadCodingChat(r.chat_id);
    renderCwHist();
    const ok = jumpToMessage(document.getElementById('cw-chat-messages'), r.message_id);
    if (!ok) showToast('Opened the chat. The matching message is not shown in this page.', true);
  }
}

async function openHistDelete(tab, c) {
  HIST_DELETE.tab = tab;
  HIST_DELETE.chat = c;
  const dialog = document.getElementById('hist-delete-dialog');
  if (!dialog) return;
  document.getElementById('hist-delete-title').textContent = 'Delete "' + (c.title || 'New chat') + '"? This cannot be undone.';
  const report = document.getElementById('hist-delete-report');
  const list = document.getElementById('hist-delete-list');
  const err = document.getElementById('hist-delete-error');
  const input = document.getElementById('hist-delete-input');
  const ok = document.getElementById('hist-delete-ok');
  report.textContent = 'Reading what will be erased...';
  list.textContent = '';
  err.textContent = '';
  input.value = '';
  ok.disabled = true;
  if (typeof cwShowDialog === 'function') cwShowDialog('hist-delete-dialog');
  else dialog.setAttribute('open', '');
  try {
    let url = '/api/chat/delete-info?tab=' + encodeURIComponent(tab) + '&chat_id=' + encodeURIComponent(c.chat_id);
    if (tab === 'coding') url += '&project_id=' + encodeURIComponent(c.project_id || '');
    const info = await fetchJson(url);
    report.textContent = info.running
      ? 'This chat has a turn running. Delete is refused until the turn ends.'
      : 'This will erase the chat and everything listed below. It cannot be undone.';
    const items = [
      'Chat file and ' + (info.messages || 0) + ' message' + (info.messages === 1 ? '' : 's'),
      'Votes: ' + (info.votes || 0),
      'Change log entries: ' + (info.changes || 0),
      'Mission records: ' + (info.missions || 0),
      'Memory rows in namespace: ' + ((info.memory_sessions || []).join(', ') || '(none)')
    ];
    for (const line of items) list.append(el('li', {}, line));
  } catch (e) {
    report.textContent = 'Could not read the delete report. Delete is still checked by the server.';
    err.textContent = e.message || 'Could not read delete info';
  }
  setTimeout(() => { try { input.focus(); } catch (e) { /* ok */ } }, 20);
}

async function confirmHistDelete() {
  const c = HIST_DELETE.chat;
  if (!c) return;
  const tab = HIST_DELETE.tab;
  const input = document.getElementById('hist-delete-input');
  const err = document.getElementById('hist-delete-error');
  const ok = document.getElementById('hist-delete-ok');
  const confirm = input ? input.value.trim() : '';
  if (confirm !== 'DELETE') { if (err) err.textContent = 'Type DELETE to confirm.'; return; }
  if (ok) ok.disabled = true;
  if (err) err.textContent = '';
  try {
    const body = { tab, chat_id: c.chat_id, confirm };
    if (tab === 'coding') body.project_id = c.project_id;
    const res = await fetchJson('/api/chat/delete', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    cwHideDialog('hist-delete-dialog');
    HIST_DELETE.chat = null;
    const erased = res.erased || {};
    showToast('Deleted chat. Erased ' + (erased.votes || 0) + ' votes, ' + (erased.changes || 0) + ' change entries and ' + (erased.missions || 0) + ' mission records.');
    if (tab === 'chat') {
      if (state.chatId === c.chat_id) startNewChat();
      await loadChatHist(false);
      await loadChatList();
      await loadVoteSummary();
    } else {
      if (CW.chatId === c.chat_id) cwNewCodingChat();
      await loadCwHist(false);
    }
  } catch (e) {
    if (err) err.textContent = e.message || 'Delete failed';
    if (ok && input && input.value.trim() === 'DELETE') ok.disabled = false;
  }
}

async function initChat() {
  await loadChatProjects();
  await loadChatHist(false);
  await loadChatList();
  const chats = CHAT_HIST.chats || [];
  if (chats.length) await loadChatHistory(chats[0].chat_id);
  await loadVoteSummary();
  updateChatModelNote();
  renderChatHist();
}

async function pickAgain() {
  if (state.busy) return;
  if (state.chatId) {
    try {
      await fetchJson('/api/chat/pick-again', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: state.chatId })
      });
    } catch (e) {
      showToast(e.message || 'Pick again failed', true);
      return;
    }
  }
  state.chatPin = null;
  histApplySelect('chat-model', 'auto', 'auto');
  savePrefsSoon('chat');
  updateChatModelNote();
  showToast('Pinned model cleared. The next Auto message picks again.');
}

function newTurnId() {
  return 'turn-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8);
}

function appendStreamingMessage(prefix) {
  const box = $('#chat-messages');
  hideEmptyIn(box);
  const bubble = el('div', { class: 'msg-bubble md' });
  bubble.append(renderReplyMarkdown(prefix || ''));
  const msg = el('div', { class: 'msg assistant streaming' },
    el('div', { class: 'msg-role' }, 'Bubba'),
    bubble,
    el('div', { class: 'msg-stream-note', role: 'status' }, 'Streaming... Press Stop or Esc to stop.'));
  box.append(msg);
  scrollBox(box);
  return msg;
}

async function readNdjson(resp, onEvent) {
  const reader = resp.body.getReader();
  const dec = new TextDecoder();
  let buf = '';
  while (true) {
    const step = await reader.read();
    if (step.done) break;
    buf += dec.decode(step.value, { stream: true });
    let idx;
    while ((idx = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, idx).trim();
      buf = buf.slice(idx + 1);
      if (!line) continue;
      try { onEvent(JSON.parse(line)); } catch (e) { /* skip a bad line */ }
    }
  }
  const tail = (buf + dec.decode()).trim();
  if (tail) { try { onEvent(JSON.parse(tail)); } catch (e) { /* skip a bad line */ } }
}

async function postChatStop(turnId, chatId) {
  return fetchJson('/api/chat/stop', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ turn_id: turnId, chat_id: chatId || '' })
  }, 8000);
}

async function stopChatTurn() {
  const s = state.chatStream;
  if (!s || s.stopping) return;
  s.stopping = true;
  const stopBtn = $('#chat-stop');
  if (stopBtn) { stopBtn.disabled = true; stopBtn.textContent = 'Stopping...'; }
  setChatStatus('Stopping...', 'loading');
  let ended = false;
  try {
    const stopRes = await postChatStop(s.turnId, state.chatId || '');
    ended = !!(stopRes && stopRes.ended);
  } catch (e) { /* the server turn may still end */ }
  if (ended) {
    if (state.chatStream === s) { try { s.ctrl.abort(); } catch (e) { /* already ended */ } }
    return;
  }
  setTimeout(() => {
    if (state.chatStream === s) { try { s.ctrl.abort(); } catch (e) { /* already ended */ } }
  }, 8000);
}

function finishChatTurn() {
  const switching = !!(state.chatStream && state.chatStream.switching);
  const outcome = switching ? 'skip' : (state.chatTurnFailed ? 'error' : (state.chatTurnStopped ? 'stopped' : 'ok'));
  state.chatHandoff = false;
  state.chatStream = null;
  state.busy = false;
  const send = $('#chat-send'); if (send) send.disabled = false;
  const stopBtn = $('#chat-stop');
  if (stopBtn) { stopBtn.hidden = true; stopBtn.disabled = false; stopBtn.textContent = 'Stop'; }
  const inp = $('#chat-input');
  if (inp) { try { inp.focus(); } catch (e) { /* focus is optional */ } }
  msgQueueAfterTurn('chat', outcome);
}

function finalizeChatResult(res, s) {
  if (res.chat_id) state.chatId = res.chat_id;
  if (res.auto_pin !== undefined) state.chatPin = res.auto_pin;
  clearPickedSkills('chat');
  if (s && s.userMsg && res.user_message_id) assignUserMessageId(s.userMsg, res.user_message_id);
  const amsg = appendAssistantMessage(res, { vote: res.vote || null });
  const aent = { role: 'assistant', content: res.reply || '' };
  state.history.push(aent);
  if (amsg) amsg._histRef = aent;
  if (res.paused) showLimitPause('chat', res); else clearLimitPause('chat');
  loadAgentRun();
  const used = res.tool_calls && res.tool_calls.length ? `${res.tool_calls.length} tool call${res.tool_calls.length === 1 ? '' : 's'}` : 'no tool calls';
  const route = res.route_reason ? ` · ${res.route_reason}` : '';
  const projSel2 = $('#chat-project');
  if (projSel2) projSel2.value = res.project_id || '';
  const modeTxt = res.mode_badge ? ` · ${res.mode_badge}` : '';
  if (res.stopped) setChatStatus(res.stopped_marker || 'Stopped. The text so far is kept.', '');
  else setChatStatus(`Done in ${res.elapsed_s} s · ${used} · ${res.model || ''}${route}${modeTxt}`, 'online');
  updateChatModelNote();
  loadChatHist(false);
  loadChatList();
  loadVoteSummary();
  loadStatus(true);
  refreshBranchRestore('chat');
}

async function runChatStream(payload, opts = {}) {
  const s = {
    turnId: payload.turn_id, model: payload.model, mode: payload.mode,
    userText: payload.message, priorHistory: opts.priorHistory || payload.history || [],
    partial: opts.displayPrefix || '', stopping: false, switching: false,
    ctrl: new AbortController(), payload: payload
  };
  let resolveDone;
  s.donePromise = new Promise((resolve) => { resolveDone = resolve; });
  state.chatStream = s;
  if (opts.appendUser) {
    const umsg = appendUserMessage(payload.message, { edited: !!opts.edited, tab: 'chat', attachments: payload.attachments || [] });
    const uent = { role: 'user', content: payload.message };
    state.history.push(uent);
    umsg._histRef = uent;
    s.userMsg = umsg;
  }
  const msg = appendStreamingMessage(opts.displayPrefix || '');
  s.msg = msg;
  const bubble = msg.querySelector('.msg-bubble');
  const stopBtn = $('#chat-stop');
  if (stopBtn) { stopBtn.hidden = false; stopBtn.disabled = false; stopBtn.textContent = 'Stop'; }
  const rounds = { auto: 8, low: 2, medium: 4, high: 6, ultra: 10, bubba: 16 }[payload.reasoning] || 8;
  const waitMs = (rounds + 2) * 300000 + 15000;
  const timer = setTimeout(() => { try { s.ctrl.abort(); } catch (e) { /* already ended */ } }, waitMs);
  let result = null;
  let streamErr = null;
  try {
    const res = await fetch('/api/chat/stream', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: s.ctrl.signal
    });
    if (!res.ok || !res.body) {
      let txt = '';
      try { txt = await res.text(); } catch (e) { /* no body */ }
      let msg = 'The site did not answer the streaming reply (HTTP ' + res.status + ').';
      try {
        const data = JSON.parse(txt);
        if (data && data.error) msg = String(data.error) + (data.next_step ? ' ' + String(data.next_step) : '');
        else msg += ' ' + txt.slice(0, 300);
      } catch (e) { msg += ' ' + txt.slice(0, 300); }
      throw new Error(msg);
    }
    await readNdjson(res, (ev) => {
      if (!ev || !ev.type) return;
      if (ev.type === 'delta') {
        s.partial += (ev.text || '');
        scheduleStreamRender(s);
      } else if (ev.type === 'done') {
        result = ev.result;
      } else if (ev.type === 'error') {
        streamErr = ev;
      }
    });
    if (s.switching) return { switching: true };
    clearTimeout(timer);
    msg.remove();
    if (streamErr) {
      const err = new Error(streamErr.error || 'The reply failed.');
      err.nextStep = streamErr.next_step || '';
      err.details = streamErr.details || '';
      throw err;
    }
    if (!result) throw new Error('The reply ended without a result. Press Send to try again.');
    if (result.stopped) state.chatTurnStopped = true;
    finalizeChatResult(result, s);
  } catch (e) {
    if (s.switching) return { switching: true };
    clearTimeout(timer);
    msg.remove();
    if (e && e.name === 'AbortError') {
      if (s.stopping) {
        state.chatTurnStopped = true;
        appendAssistantMessage({ reply: s.partial || '', stopped: true,
          stopped_marker: 'Stopped by you. The text so far is kept.' });
        state.history.push({ role: 'assistant', content: s.partial || '' });
        setChatStatus('Stopped. The text so far is kept.', '');
        loadChatHist(false);
      } else {
        state.chatTurnFailed = true;
        setChatStatus('The page wait ended and the stream was closed.', 'offline');
      }
    } else {
      state.chatTurnFailed = true;
      const errRes = { error: (e && e.message) || 'Request failed',
        next_step: (e && e.nextStep) || '', details: (e && e.details) || '' };
      appendAssistantMessage(errRes);
      state.history.push({ role: 'assistant', content: `Error: ${errRes.error}` });
      setChatStatus('Request failed: ' + errRes.error, 'offline');
      showToast(errRes.error, true);
    }
  } finally {
    clearTimeout(timer);
    if (resolveDone) resolveDone();
  }
}

async function performModelSwitch(newVal, snap, sel) {
  let sw;
  try {
    sw = await fetchJson('/api/chat/switch-model', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: snap.chatId, turn_id: snap.turnId, old_model: snap.oldModel,
        model: newVal, mode: snap.mode, message: snap.promptText })
    }, 180000);
  } catch (e) {
    sw = { ok: false, error: 'The model switch could not reach the site. The old model was kept.',
      next_step: 'Press Retry to try again, or keep using the old model.', details: e.message || '' };
  }
  if (sw && sw.chat_id) { snap.chatId = sw.chat_id; state.chatId = sw.chat_id; }
  const oldLabel = (sw && sw.old_model) || snap.oldModel;
  if (!sw || sw.ok !== true) {
    if (sel) { sel.value = snap.oldModel; sel.dataset.prev = snap.oldModel; }
    appendAssistantMessage({ reply: snap.partial || '', stopped: true,
      stopped_marker: 'Stopped by you. The text so far is kept.' });
    state.history.push({ role: 'assistant', content: snap.partial || '' });
    const res = { error: (sw && sw.error) || 'The new model did not load, so the old model was kept.',
      next_step: (sw && sw.next_step) || 'Press Retry to load it again, or stay on the old model.',
      details: (sw && sw.details) || '' };
    const row = appendAssistantMessage(res);
    const retryName = (sw && sw.failed_model) || (newVal === 'auto' ? 'Auto' : newVal);
    const retryBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button' }, 'Retry loading ' + retryName);
    retryBtn.addEventListener('click', async () => {
      retryBtn.disabled = true;
      await performModelSwitch(newVal, snap, sel);
    });
    row.append(el('div', { class: 'msg-next-step' }, retryBtn));
    finishChatTurn();
    return;
  }
  if (sel) sel.dataset.prev = newVal;
  updateChatModelNote();
  appendJoinMarker(`Model switched from ${oldLabel} to ${sw.model}. Continued from the text above.`);
  const payload = Object.assign({}, snap.payload, {
    message: snap.promptText, history: snap.priorHistory, assistant_prefix: snap.partial,
    continuation: true, join_from_model: oldLabel, model: newVal, mode: snap.mode,
    turn_id: newTurnId()
  });
  if (snap.chatId) payload.chat_id = snap.chatId;
  setChatStatus(`Bubba is working · ${sw.model} (continued reply)`, 'loading');
  const stopBtn = $('#chat-stop');
  if (stopBtn) { stopBtn.hidden = false; stopBtn.disabled = false; stopBtn.textContent = 'Stop'; }
  try {
    await runChatStream(payload, { appendUser: false, priorHistory: snap.priorHistory, displayPrefix: snap.partial });
  } finally {
    finishChatTurn();
  }
}

async function handleChatModelChange(newVal, sel) {
  const s = state.chatStream;
  if (!s || s.stopping || s.switching) { if (s) sel.value = s.model; return; }
  if (newVal === s.model) return;
  const label = newVal === 'auto' ? 'Auto' : modelPlainName(newVal);
  const ask = `Stop the current reply and let ${label} carry on from the same prompt and the text so far?`;
  if (!window.confirm(ask)) { sel.value = s.model; return; }
  const snap = { oldModel: s.model, partial: s.partial || '', promptText: s.userText || '',
    priorHistory: s.priorHistory || [], mode: s.mode || 'auto', payload: s.payload,
    chatId: state.chatId || '', turnId: s.turnId };
  state.chatHandoff = true;
  s.switching = true;
  s.stopping = true;
  try { await postChatStop(s.turnId, state.chatId || ''); } catch (e) { /* stop anyway */ }
  try { s.ctrl.abort(); } catch (e) { /* already ended */ }
  try { await s.donePromise; } catch (e) { /* already ended */ }
  state.chatStream = null;
  try { s.msg.remove(); } catch (e) { /* already gone */ }
  await performModelSwitch(newVal, snap, sel);
}

function chatRefuseBusyRunning() {
  if (state.busy) { showToast('A reply is already running. Press Stop to stop it first.', true); return; }
  return true;
}
function cwRefuseBusyRunning() {
  if (CW.chatBusy) { showToast('A reply is already running. Press Stop to stop it first.', true); return; }
  return true;
}

async function sendChat(message, toolOverride, opts = {}) {
  const edit = (CHAT_EDIT && CHAT_EDIT.tab === 'chat') ? CHAT_EDIT : null;
  const text = String(message || '').trim();
  if (!text) { emptySendPrompt($('#chat-input')); return; }
  if (state.busy) {
    if (edit) { chatRefuseBusyRunning(); return; }
    msgQueueAdd('chat', text);
    if (!(opts && opts.fromQueue)) $('#chat-input').value = '';
    return;
  }
  if (!edit) {
    if (handleLeadingCommand('chat', text)) return;
  }
  cmdClose('chat');
  const atts = attachSnapshot('chat');
  const model = $('#chat-model').value || 'auto';
  const mode = ($('#chat-mode') || {}).value || 'auto';
  const toolSel = toolOverride || $('#chat-tool').value;
  const reasoning = ($('#chat-reasoning') || {}).value || 'auto';
  const projectId = ($('#chat-project') || {}).value || '';
  let prior;
  let editOf = '';
  if (edit) {
    if (edit.chatId && state.chatId && edit.chatId !== state.chatId) {
      cancelEditMode('chat');
      showToast('This message belongs to another chat. Open that chat to edit it.', true);
      return;
    }
    const after = editFollowingMessages(edit.msg);
    if (after.length && !window.confirm(editConfirmText(after))) return;
    editOf = edit.messageId;
    truncateHistoryFrom('chat', edit.msg);
    prior = state.history.slice(-8);
    removeThreadFrom(edit.msg);
    cancelEditMode('chat', false);
  } else {
    prior = state.history.slice(-8);
  }
  state.busy = true;
  state.chatHandoff = false;
  state.chatTurnFailed = false;
  state.chatTurnStopped = false;
  $('#chat-send').disabled = true;
  if (!(opts && opts.fromQueue)) $('#chat-input').value = '';
  if (atts.length) attachClear('chat');
  msgQueueRender('chat');
  const toolLabel = toolSel === 'none' ? 'no tools' : toolSel === 'auto' ? 'auto tools' : (toolSel === 'all' ? 'all tools' : `${toolSel} tools`);
  const modelLabel = model === 'auto' ? 'Auto' : model;
  setChatStatus(`Bubba is working · ${modelLabel} · ${toolLabel}${reasoning !== 'auto' ? ' · reasoning ' + reasoning : ''}`, 'loading');
  const acceptance = ($('#chat-acceptance') || {}).value || 'ask';
  const payload = { message: text, model, mode, tool: toolSel, reasoning, project_id: projectId,
    history: prior, acceptance, subagent: ($('#chat-agent') || {}).value || '',
    skills: pickedSkills('chat').slice(), turn_id: newTurnId() };
  if (editOf) payload.edit_message_id = editOf;
  if (atts.length) payload.attachments = atts;
  const limEl = $('#chat-token-limit');
  if (limEl) payload.token_limit = String(limEl.value || '').trim() === '' ? '' : Number(String(limEl.value).trim());
  if (state.chatId) payload.chat_id = state.chatId;
  state.chatLastText = text;
  try {
    await runChatStream(payload, { appendUser: true, edited: !!editOf, priorHistory: prior, displayPrefix: '' });
  } finally {
    if (!state.chatHandoff && !(state.chatStream && state.chatStream.switching)) finishChatTurn();
  }
}

function clearChat() {
  clearChatKeepPicks();
}
function clearChatKeepPicks() {
  if (state.busy) return;
  const picks = {
    model: ($('#chat-model') || {}).value || 'auto',
    mode: ($('#chat-mode') || {}).value || 'auto',
    reasoning: ($('#chat-reasoning') || {}).value || 'auto',
    tool: ($('#chat-tool') || {}).value || 'auto',
    project_id: ($('#chat-project') || {}).value || '',
    acceptance: ($('#chat-acceptance') || {}).value || 'ask'
  };
  const next = cmdAfterClear(picks);
  state.chatId = next.chatId;
  state.chatPin = next.chatPin;
  state.chatVotes = next.chatVotes;
  state.history = next.history;
  resetChatBox();
  histApplySelect('chat-model', next.picks.model, next.picks.model);
  histApplySelect('chat-mode', next.picks.mode || 'auto', 'auto');
  histApplySelect('chat-reasoning', next.picks.reasoning, next.picks.reasoning);
  histApplySelect('chat-tool', next.picks.tool, next.picks.tool);
  histApplySelect('chat-acceptance', next.picks.acceptance || 'ask', 'ask');
  const projSel = $('#chat-project');
  if (projSel) projSel.value = next.picks.project_id;
  const recent = $('#chat-recent');
  if (recent) recent.value = '';
  renderChatHist();
  setChatStatus('Ready. New chat. The old chat stays in History.', '');
  updateChatModelNote();
}

/* ---------------- Fine-tuner ---------------- */

const FT_STATE_LABEL = { running: 'Running', paused: 'Paused', stopped: 'Stopped', completed: 'Completed', failed: 'Failed', starting: 'Starting', export_failed: 'Trained, export failed' };
const FT_ENGINE_LABEL = { dry_run: 'Dry run', local: 'Local trainer' };

function fmtWhen(iso) {
  if (!iso) return '—';
  return String(iso).replace('T', ' ').slice(0, 19);
}

function ftModelValue() {
  const custom = $('#ft-model-custom') ? $('#ft-model-custom').value.trim() : '';
  return custom || ($('#ft-model') ? $('#ft-model').value : '');
}

function ftDatasetValue() {
  const typed = $('#ft-dataset-path') ? $('#ft-dataset-path').value.trim() : '';
  return typed || ($('#ft-dataset') ? $('#ft-dataset').value : '');
}

async function initFinetune() {
  if (state.ftLoaded) return;
  state.ftLoaded = true;
  await loadFinetuneOptions();
  await loadFtRuns();
  await loadFtModels();
  const cb = $('#ft-auto-merge');
  if (cb) cb.addEventListener('change', ftSetAutoMerge);
}

async function ftSetAutoMerge() {
  const cb = $('#ft-auto-merge');
  if (!cb) return;
  try {
    const res = await fetchJson('/api/finetune/auto-merge', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ auto_merge: !!cb.checked })
    });
    cb.checked = !!res.auto_merge;
    showToast(res.auto_merge ? 'Auto-merge is on.' : 'Auto-merge is off: completed runs will not export by themselves.');
  } catch (e) {
    cb.checked = !cb.checked;
    showToast(e.message || 'Could not change auto-merge', true);
  }
}

async function loadFtModels() {
  const box = $('#ft-models');
  if (!box) return;
  try {
    const data = await fetchJson('/api/finetune/models');
    state.ftModels = data;
    renderFtModels(data);
  } catch (e) {
    box.textContent = '';
    box.append(el('p', { class: 'ft-hint' }, 'Could not read current models: ' + (e.message || 'request failed')));
  }
}

function renderFtModels(data) {
  const box = $('#ft-models');
  if (!box) return;
  box.textContent = '';
  const cb = $('#ft-auto-merge');
  if (cb && typeof data.auto_merge === 'boolean') cb.checked = data.auto_merge;
  const targets = data.targets || {};
  const ids = Object.keys(targets);
  if (!ids.length) { box.append(el('p', { class: 'ft-hint' }, 'No targets in the config.')); return; }
  box.append(el('p', { class: 'ft-hint' }, (data.rule || '') + ' Auto-merge is ' + (data.auto_merge ? 'ON' : 'OFF') + '.'));
  const pending = data.pending_embedder_switch;
  for (const id of ids) {
    const t = targets[id];
    const card = el('article', { class: 'ft-run-card', dataset: { modelTarget: id } });
    card.append(el('div', { class: 'ft-run-top' },
      el('div', {}, el('strong', {}, t.title || id), el('small', {}, `${id} · ${t.kind || ''}`)),
      el('span', { class: 'ft-tag' }, t.active_present ? `${fmtBytes(t.active_bytes)} active` : 'file missing')));
    card.append(el('div', { class: 'ft-target-row' }, el('span', {}, 'Current merged file'), el('strong', {}, t.active_rel || '—')));
    card.append(el('div', { class: 'ft-target-row' }, el('span', {}, 'Next run trains from'), el('strong', {}, `${t.next_run_base_hf || '—'} (${t.base_source || 'base folder'})`)));
    const cmp = t.latest_comparison || null;
    if (cmp && Array.isArray(cmp.stages)) {
      const stText = cmp.stages.map(s => `${s.label}: ${s.loss}`).join(' · ');
      card.append(el('div', { class: 'ft-target-row' }, el('span', {}, 'Before / after (this part, latest run)'), el('strong', {}, `${stText} · run ${cmp.run_id} · same rows, scorer and settings`)));
    } else {
      card.append(el('div', { class: 'ft-target-row' }, el('span', {}, 'Before / after (this part)'), el('strong', {}, 'No held-out before/after comparison yet.')));
    }
    card.append(el('div', { class: 'ft-target-row' }, el('span', {}, 'Auto-merge does'), el('strong', {}, t.auto || '—')));
    if (!t.needs_embedder_switch) {
      card.append(el('div', { class: 'ft-target-row' }, el('span', {}, 'Where it stops'), el('strong', {}, t.owner || '—')));
    }
    if (t.needs_embedder_switch) {
      const procedure = 'Press Switch memory embedder: back up memory.db, swap the embed path, stop the memory service, re-embed every chunk, start the memory service, run the recall check; any failure rolls the embedder, path and database back and puts the memory service back as it was. Before you press this: stop llama-swap and any other GPU job. Keep the site running and do not save new memories while the switch runs; the switch stops and starts the memory service itself. The backup lands in backups/auto-merge/embedder_06b/db-<stamp>/memory.db.';
      const noteBody = procedure.replace(/^Press Switch memory embedder: /, 'Order: ').replace('Before you press this: stop', 'Stop');
      const warn = el('div', { class: 'ft-warn', role: 'note' },
        el('strong', {}, 'Before you press Switch memory embedder'),
        el('p', {}, noteBody));
      if (pending) {
        const last = pending.error
          ? `Last switch attempt failed: ${pending.error}${pending.rolled_back ? ' (rolled back)' : ''}.`
          : (pending.pending
              ? 'A memory embedder switch is marked pending or was interrupted. Check the memory service before you press again.'
              : `Last switch attempt finished${pending.rolled_back ? ' and rolled back' : ''}.`);
        warn.append(el('p', { class: 'ft-warn-note' }, last));
      }
      card.append(warn);
      card.append(el('div', { class: 'ft-run-actions' },
        el('button', { class: 'btn btn-primary btn-xs', type: 'button', id: 'ft-switch-embedder', onclick: () => ftSwitchEmbedder() }, 'Switch memory embedder')));
    }
    const snaps = t.snapshots || [];
    const sBlock = el('div', { class: 'ft-detail-block' }, el('h4', {}, `Snapshots (${snaps.length})`));
    if (!snaps.length) {
      sBlock.append(el('p', { class: 'ft-hint' }, 'No snapshots yet. One is made before each auto-merge swap.'));
    } else {
      for (const s of snaps) {
        const row = el('div', { class: 'ft-checkpoint' },
          el('span', {}, `${s.snapshot_id} · run ${s.run_id || '—'} · previous ${s.previously_present ? fmtBytes(s.previous_bytes) : 'none'}${s.rolled_back_at ? ' · rolled back ' + fmtWhen(s.rolled_back_at) : ''}`),
          el('button', { class: 'btn btn-ghost btn-xs', type: 'button', title: 'Put the old file and config lines back from this snapshot.', onclick: () => ftRollback(id, s.snapshot_id) }, 'Rollback'));
        sBlock.append(row);
      }
    }
    card.append(sBlock);
    box.append(card);
  }
}

async function ftRollback(target, snapshotId) {
  if (!window.confirm(`Roll ${target} back to snapshot ${snapshotId}? The previous file and config lines come back.`)) return;
  try {
    const res = await fetchJson('/api/finetune/rollback', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target, snapshot_id: snapshotId })
    });
    showToast(res.ok ? `Rolled back ${target} to ${snapshotId}.` : (res.error || 'Rollback failed'), !res.ok);
    await loadFtModels();
    await loadFtRuns();
    if (state.ftSelected) await loadFtRunDetail(state.ftSelected, true);
  } catch (e) {
    showToast(e.message || 'Rollback failed', true);
  }
}

async function ftSwitchEmbedder() {
  if (!window.confirm('Switch memory embedder? Order: back up memory.db, swap the embed path, stop the memory service, re-embed every chunk, start the memory service, run the recall check. Any failure rolls back. Stop llama-swap and any other GPU job before you press OK; keep the site running and do not save new memories while the switch runs; the switch stops and starts the memory service itself.')) return;
  try {
    const res = await fetchJson('/api/finetune/embedder/switch', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({})
    });
    showToast(res.ok ? 'Memory embedder switched; recall check passed.' : (res.error || 'Embedder switch did not finish'), !res.ok);
    await loadFtModels();
  } catch (e) {
    showToast(e.message || 'Embedder switch failed', true);
  }
}

async function loadFinetuneOptions() {
  const summary = $('#ft-summary');
  try {
    const data = await fetchJson('/api/finetune/options');
    state.ftOptions = data;
    renderFinetuneOptions(data);
  } catch (e) {
    if (summary) summary.textContent = 'Could not read trainer options: ' + (e.message || 'request failed');
  }
}

function populateFtDatasets(data) {
  const sel = $('#ft-dataset');
  const prev = sel.value;
  sel.textContent = '';
  const list = data.datasets || [];
  if (!list.length) sel.append(el('option', { value: '' }, 'No saved datasets yet — paste text below or type a path'));
  else sel.append(el('option', { value: '' }, 'Pick a saved dataset...'));
  for (const d of list) sel.append(el('option', { value: d.path }, `${d.name} · ${fmtBytes(d.bytes)}`));
  if (prev && [...sel.options].some(o => o.value === prev)) sel.value = prev;
}

function renderFinetuneOptions(data) {
  const sum = $('#ft-summary');
  sum.textContent = '';
  const gpu = (data.system && data.system.gpu) || {};
  const ram = (data.system && data.system.ram) || {};
  sum.append(
    el('span', { class: 'summary-tag' }, el('i', { class: 'dot ' + (gpu.ok ? 'online' : 'offline') }),
      gpu.ok ? `GPU ${gpu.name || ''} · ${fmtNum(gpu.free_mib)} MiB free` : 'GPU not found'),
    el('span', { class: 'summary-tag' }, el('i', { class: 'dot ' + (ram.ok ? 'online' : 'offline') }),
      ram.ok ? `RAM ${ram.used_gb} / ${ram.total_gb} GB` : 'RAM unknown'),
    el('span', { class: 'summary-tag' }, `${(data.models || []).length} base model file(s)`),
    el('span', { class: 'summary-tag' }, `${(data.datasets || []).length} dataset(s)`),
    el('span', { class: 'summary-tag' }, 'runs: ' + data.runs_dir)
  );
  const modelSel = $('#ft-model');
  const prevModel = modelSel.value;
  modelSel.textContent = '';
  const models = data.models || [];
  modelSel.append(el('option', { value: '' }, models.length ? 'Pick a .gguf base model...' : 'No .gguf files found — type a path below'));
  for (const m of models) modelSel.append(el('option', { value: m.path }, `${m.name} · ${fmtBytes(m.bytes)}`));
  if (prevModel && [...modelSel.options].some(o => o.value === prevModel)) modelSel.value = prevModel;
  if ($('#ft-model-note')) {
    $('#ft-model-note').textContent = models.length
      ? `Scanned ${data.models_dir}. Any other local .gguf path also works.`
      : `No .gguf files under ${data.models_dir}. Type any local .gguf path on any drive.`;
  }
  populateFtDatasets(data);
  populateFtTargets(data);
  populateFtContext(data);
  const engSel = $('#ft-engine');
  const prevEng = engSel.value;
  engSel.textContent = '';
  for (const e of (data.engines || [])) {
    engSel.append(el('option', { value: e.id, disabled: !e.available }, e.name + (e.available ? '' : ' (not set up)')));
  }
  if (prevEng && [...engSel.options].some(o => o.value === prevEng && !o.disabled)) engSel.value = prevEng;
  else engSel.value = 'dry_run';
  const rb = data.ram_budget || {};
  const ramInput = $('#ft-ram');
  if (ramInput) {
    ramInput.min = 10;
    ramInput.max = rb.max_pct || 60;
    ramInput.value = rb.default_pct || 60;
  }
  if ($('#ft-ram-val')) $('#ft-ram-val').textContent = (ramInput ? ramInput.value : 60) + '%';
  if ($('#ft-runs-dir')) {
    $('#ft-runs-dir').textContent = 'Runs are saved under ' + data.runs_dir + '. Each run folder holds run.json, progress.json and checkpoints.';
  }
  const guard = data.leak_guard || {};
  const guardNote = $('#ft-guard-note');
  if (guardNote) {
    if (guard.ready) {
      guardNote.hidden = true;
      guardNote.textContent = '';
    } else {
      guardNote.hidden = false;
      guardNote.textContent = guard.message || 'Fine-tuner leak-check data is not downloaded yet. Run this command in a terminal, then press Start run again: python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt';
    }
  }
  updateFtEngineNote();
  renderFtTargetInfo();
  refreshFtSuggest(true);
}

function ftTargets() {
  return (state.ftOptions && state.ftOptions.targets) || [];
}

function ftTarget() {
  const id = $('#ft-target') ? $('#ft-target').value : 'main_4b';
  return ftTargets().find(t => t.id === id) || { id: 'main_4b', title: 'Main model (Bubba 4B)', base_present: true, can_start: true, can_start_dry_run: true, can_start_local: true, dataset_format: 'text', export: {} };
}

function ftEngineId() {
  return $('#ft-engine') && $('#ft-engine').value ? $('#ft-engine').value : 'dry_run';
}

function ftTargetEnabled(t, engId) {
  const isLocal = engId === 'local';
  if (isLocal) {
    if (typeof t.can_start_local === 'boolean') return t.can_start_local;
    return Boolean(t.can_start && t.base_present);
  }
  if (typeof t.can_start_dry_run === 'boolean') return t.can_start_dry_run;
  return Boolean(t.can_start);
}

function populateFtTargets(data) {
  const sel = $('#ft-target');
  if (!sel) return;
  const targets = data.targets || [];
  const prev = sel.value;
  sel.textContent = '';
  if (!targets.length) {
    sel.append(el('option', { value: 'main_4b' }, 'Main model (Bubba 4B)'));
    return;
  }
  for (const t of targets) {
    const suffix = t.can_start_dry_run === false
      ? ' — dry run off: ' + ((t.blockers && t.blockers.length) ? t.blockers.join('; ') : (t.status || 'blocked'))
      : (!t.base_present ? ' — dry run ready; local weights not downloaded yet' : (t.can_start ? '' : ' — ' + t.status));
    sel.append(el('option', { value: t.id }, t.title + suffix));
  }
  if (prev && [...sel.options].some(o => o.value === prev)) sel.value = prev;
  else if (data.default_target) sel.value = data.default_target;
}

function populateFtContext(data) {
  const sel = $('#ft-context');
  if (!sel) return;
  const t = ftTarget();
  const ctxInfo = data.context || {};
  const prev = sel.value;
  sel.textContent = '';
  let values = [];
  if (t.id === 'main_4b') {
    values = ctxInfo.presets || [4096, 8192, 16384, 32768, 65536, 131072, 262144];
  } else {
    const lo = Number(t.context_min || 128), hi = Number(t.context_max || 2048);
    values = [lo, 256, 384, 512, 1024, 2048].filter(v => v >= lo && v <= hi);
    if (!values.includes(lo)) values.unshift(lo);
    if (!values.includes(hi)) values.push(hi);
    values = [...new Set(values)].sort((a, b) => a - b);
  }
  for (const v of values) sel.append(el('option', { value: String(v) }, `${v % 1024 === 0 ? (v / 1024) + 'k' : v} (${fmtNum(v)} tokens)`));
  const want = t.id === 'main_4b' ? (ctxInfo.default || 4096) : (t.default_context || values[0]);
  const keep = prev && t.id !== 'main_4b' && Number(prev) >= Number(t.context_min) && Number(prev) <= Number(t.context_max);
  if (keep && [...sel.options].some(o => o.value === prev)) sel.value = prev;
  else sel.value = String(want);
}

function renderFtTargetInfo() {
  const t = ftTarget();
  const card = $('#ft-target-card');
  const baseField = $('#ft-base-field');
  const isMain = t.id === 'main_4b';
  if (baseField) baseField.hidden = !isMain;
  const btn = $('#ft-start');
  const note = $('#ft-start-note');
  const engId = ftEngineId();
  const isLocal = engId === 'local';
  const enabled = ftTargetEnabled(t, engId);
  if (btn) btn.disabled = !enabled;
  if (note) {
    if (isLocal) {
      if (!t.base_present) note.textContent = `Local trainer cannot start: weights not downloaded yet. Download ${t.base_download_gb || '?'} GB (config source listing, not measured here) into ${t.base_hf || 'training/base'}.`;
      else if (!enabled) note.textContent = `${t.title} local trainer is off: ${t.status}. ${(t.blockers && t.blockers.length) ? t.blockers.join('; ') + '. ' : ''}Install or fix that first, then reload.`;
      else note.textContent = 'Local trainer: needs the GPU, base weights on disk and a trainer command in config/finetune.json. Only you start runs from this button.';
    } else if (!enabled) {
      note.textContent = `${t.title} dry run is off: ${t.status}. ${(t.blockers && t.blockers.length) ? t.blockers.join('; ') + '. ' : ''}Install or fix that first, then reload.`;
    } else {
      note.textContent = 'Dry run: needs no model file, no base weights and no GPU. It loads no model and writes text checkpoints. It still needs a dataset.';
    }
  }
  if (!card) return;
  card.hidden = false;
  card.textContent = '';
  const exp = t.export || {};
  const rows = [
    ['Base weights', `${t.base_hf || '—'} · ${t.base_present ? 'present on disk' : 'weights not downloaded yet (' + (t.base_status || 'missing') + ')'}`],
    ['Status', `${t.status || '—'}${(t.blockers && t.blockers.length) ? ' · blocked: ' + t.blockers.join('; ') : ''}`],
    ['Download size (config source listing, not measured here)', t.base_download_gb ? `${t.base_download_gb} GB listed for ${t.base_url || 'Hugging Face'}` : 'included in the base on disk (0 GB extra)'],
    ['Method on this PC', `${t.method || '—'} · ${t.method_note || ''}`],
    ['Runs on this PC', `${t.runs_on_pc ? 'yes' : 'no'} · ${t.runs_on_pc_note || ''}`],
    ['Data format', `${t.dataset_format || 'text'} · ${t.dataset_hint || ''}`],
    ['Context', `${fmtNum(t.context_min)} to ${fmtNum(t.context_max)} tokens`],
    ['Export', `${exp.title || '—'} · ${exp.implemented ? 'built' : 'placeholder plan only'} · ${exp.produces || exp.files || ''}`],
    ['After export', exp.install || '—'],
    ['Switch back', exp.switch_back || '—'],
    ['Measured step time on this GPU', (() => {
      const st = (state.ftOptions && state.ftOptions.step_time) || {};
      const bt = (st.by_target || {})[t.id];
      return bt ? `${bt.seconds_per_step} s per step (measured in the latest session of run ${bt.run_id}${bt.measured_steps ? ', ' + bt.measured_steps + ' steps' : ''}; step time counts only that session)` : 'No step time was measured yet on this GPU.';
    })()],
    ['Plan steps across six sets', (() => {
      const pl = (state.ftOptions && state.ftOptions.plan) || {};
      const stMeasured = Boolean(state.ftOptions && state.ftOptions.step_time && state.ftOptions.step_time.measured);
      if (!pl.total_steps_plan) return 'No step plan recorded.';
      return stMeasured
        ? `${fmtNum(pl.total_steps_plan)} steps (plan only; a step time for one part was measured, but no total time is shown for the six-set plan)`
        : `${fmtNum(pl.total_steps_plan)} steps (plan only; no total time is shown because no step time was measured yet)`;
    })()],
  ];
  for (const [k, v] of rows) {
    card.append(el('div', { class: 'ft-target-row' }, el('span', {}, k), el('strong', {}, String(v))));
  }
  if (exp.note) card.append(el('p', { class: 'ft-hint' }, exp.note));
}

function updateFtEngineNote() {
  const engId = ftEngineId();
  const engine = ((state.ftOptions && state.ftOptions.engines) || []).find(e => e.id === engId) || {};
  const note = $('#ft-engine-note');
  if (note) {
    note.textContent = engine.note || (engId === 'local'
      ? 'Local trainer: needs the GPU, base weights on disk and the trainer command in config/finetune.json.'
      : 'Dry run: needs no model file, no base weights and no GPU. Loads no model; writes text checkpoints.');
  }
  ftToggleRam();
  renderFtTargetInfo();
}

function ftToggleRam() {
  const row = $('#ft-ram-row');
  if (!row) return;
  const engId = $('#ft-engine') ? $('#ft-engine').value : 'dry_run';
  const gpuOk = Boolean(state.ftSuggest && state.ftSuggest.gpu && state.ftSuggest.gpu.ok);
  const needs = Boolean(state.ftSuggest && state.ftSuggest.settings && state.ftSuggest.settings.needs_ram);
  row.hidden = !(engId === 'local' && (needs || !gpuOk));
}

async function refreshFtSuggest(useDefaults) {
  const model = ftModelValue();
  const ctx = Number($('#ft-context') ? $('#ft-context').value : 4096) || 4096;
  const notes = $('#ft-suggest-notes');
  try {
    const data = await fetchJson('/api/finetune/suggest', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target: ftTarget().id, model, context: ctx })
    });
    state.ftSuggest = data;
    if (useDefaults && data.settings) {
      const s = data.settings;
      $('#ft-rank').value = s.lora_rank;
      $('#ft-lr').value = String(Number(Number(s.learning_rate).toPrecision(3)));
      $('#ft-batch').value = s.batch_size;
      $('#ft-grad').value = s.grad_accum;
      $('#ft-steps').value = s.target_steps;
      $('#ft-every').value = s.checkpoint_every;
    }
    if (notes) notes.textContent = (data.notes || []).join(' ');
  } catch (e) {
    if (notes) notes.textContent = 'Settings suggestion did not load (' + (e.message || 'request failed') + '). The built-in form defaults are shown and may differ from the target defaults in config/finetune.json; reload before a real run.';
  }
  ftToggleRam();
}

async function saveFtDataset() {
  const content = $('#ft-dataset-text') ? $('#ft-dataset-text').value : '';
  const name = $('#ft-dataset-name') ? $('#ft-dataset-name').value.trim() : '';
  if (!content.trim()) { showToast('Paste or load some text first.', true); return; }
  try {
    const res = await fetchJson('/api/finetune/datasets', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, content })
    });
    if (state.ftOptions) {
      state.ftOptions.datasets = res.datasets || [];
      populateFtDatasets(state.ftOptions);
      const sel = $('#ft-dataset');
      if (sel && res.dataset && res.dataset.path) sel.value = res.dataset.path;
    }
    if ($('#ft-dataset-text')) $('#ft-dataset-text').value = '';
    if ($('#ft-dataset-name')) $('#ft-dataset-name').value = '';
    const d = res.dataset || {};
    showToast(`Saved ${d.name || 'dataset'} (${fmtNum(d.examples_count)} example(s)).`);
  } catch (e) {
    showToast(e.message || 'Could not save dataset', true);
  }
}

async function loadFtDatasetFile(file) {
  if (!file) return;
  try {
    const text = await file.text();
    $('#ft-dataset-text').value = text;
    $('#ft-dataset-name').value = file.name;
    showToast(`Loaded ${file.name} into the text box. Press Save text as dataset.`);
  } catch (e) {
    showToast('Could not read that file: ' + (e.message || 'read error'), true);
  }
}

async function startFtRun(ev) {
  if (ev) ev.preventDefault();
  const target = ftTarget();
  const isMain = target.id === 'main_4b';
  const model = ftModelValue();
  const dataset = ftDatasetValue();
  const engId = ftEngineId();
  if (!ftTargetEnabled(target, engId)) { showToast(`${target.title} cannot start: ${target.status}.`, true); return; }
  if (isMain && engId === 'local' && !model) { showToast('Pick a base model or type a .gguf path first (the local trainer needs a .gguf file; the dry run does not).', true); return; }
  if (!dataset) { showToast('Pick a dataset or type a dataset path first.', true); return; }
  const body = {
    target: target.id,
    name: $('#ft-name') ? $('#ft-name').value.trim() : '',
    model: isMain ? (engId === 'local' ? model : (model || `${target.title} (dry run)`)) : (target.base_hf || ''), dataset,
    engine: engId,
    auto_merge: $('#ft-auto-merge') ? !!$('#ft-auto-merge').checked : true,
    context: Number($('#ft-context') ? $('#ft-context').value : 4096),
    output_dir: $('#ft-output') ? $('#ft-output').value.trim() : '',
    settings: {
      lora_rank: Number($('#ft-rank').value),
      learning_rate: Number($('#ft-lr').value),
      batch_size: Number($('#ft-batch').value),
      grad_accum: Number($('#ft-grad').value),
      target_steps: Number($('#ft-steps').value),
      checkpoint_every: Number($('#ft-every').value),
      seed: 42,
      ram_budget_pct: Number($('#ft-ram') ? $('#ft-ram').value : 60)
    }
  };
  const btn = $('#ft-start');
  btn.disabled = true;
  btn.textContent = 'Starting...';
  try {
    const res = await fetchJson('/api/finetune/runs', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    const run = res.run || {};
    state.ftSelected = run.run_id;
    showToast(`Run started: ${run.run_id || 'saved'}.`);
    await loadFtRuns();
    await loadFtRunDetail(run.run_id);
    await loadFtModels();
  } catch (e) {
    showToast(e.message || 'Could not start the run', true);
  } finally {
    btn.disabled = !ftTargetEnabled(ftTarget(), ftEngineId());
    btn.textContent = 'Start run';
  }
}

async function loadFtRuns() {
  try {
    const data = await fetchJson('/api/finetune/runs');
    state.ftRuns = data.runs || [];
    if (state.ftSelected && !state.ftRuns.some(r => r.run_id === state.ftSelected)) state.ftSelected = null;
    renderFtRuns();
  } catch (e) {
    const box = $('#ft-runs');
    if (box) { box.textContent = ''; box.append(el('p', { class: 'ft-empty' }, 'Could not read saved runs: ' + (e.message || 'request failed'))); }
  }
}

function ftStatePill(stateName) {
  const s = String(stateName || 'stopped');
  return el('span', { class: 'ft-state ' + s }, FT_STATE_LABEL[s] || s);
}

function renderFtRuns() {
  const box = $('#ft-runs');
  const count = $('#ft-runs-count');
  if (!box) return;
  const runSig = JSON.stringify([state.ftRuns, state.ftSelected]);
  if (renderFtRuns._sig === runSig && box.children.length && !editorDirtyInside(box)) return;
  renderFtRuns._sig = runSig;
  box.textContent = '';
  if (count) count.textContent = `${state.ftRuns.length} on disk`;
  if (!state.ftRuns.length) {
    box.append(el('p', { class: 'ft-empty' }, 'No runs yet. Pick a dataset and press Start run. A dry run takes seconds and saves everything on disk.'));
    return;
  }
  for (const run of state.ftRuns) {
    const p = run.progress || {};
    const stateName = run.state || p.state || 'stopped';
    const pct = Math.max(0, Math.min(100, Number(p.percent || (stateName === 'completed' ? 100 : 0))));
    const card = el('article', {
      class: 'ft-run-card' + (state.ftSelected === run.run_id ? ' selected' : ''),
      dataset: { runId: run.run_id },
      onclick: () => { state.ftSelected = run.run_id; renderFtRuns(); loadFtRunDetail(run.run_id); }
    });
    const top = el('div', { class: 'ft-run-top' },
      el('div', {}, el('strong', {}, run.name || run.run_id), el('small', {}, run.run_id)),
      ftStatePill(stateName)
    );
    const meta = el('div', { class: 'ft-run-meta' },
      el('span', { class: 'ft-tag' }, run.target_title || run.target || 'Main model (Bubba 4B)'),
      el('span', { class: 'ft-tag ' + (run.engine === 'dry_run' ? 'dry' : 'local') }, FT_ENGINE_LABEL[run.engine] || run.engine),
      el('span', { class: 'ft-tag' }, `ctx ${run.context >= 1024 ? (run.context / 1024) + 'k' : run.context}`),
      el('span', { class: 'ft-tag' }, (run.model && run.model.name) || 'model'),
      el('span', { class: 'ft-tag' }, (run.dataset && run.dataset.name) || 'dataset')
    );
    const bar = el('div', { class: 'ft-bar-row' },
      el('div', { class: 'ft-bar' }, el('span', { style: `width:${pct.toFixed(1)}%` })),
      el('b', {}, pct.toFixed(0) + '%')
    );
    const line = el('div', { class: 'ft-run-line' },
      el('span', {}, `step ${fmtNum(p.step || 0)} / ${fmtNum(run.target_steps || p.target_steps || 0)}`),
      el('span', {}, run.engine === 'dry_run' ? `dry-run sample loss (not measured) ${p.loss != null ? p.loss : '—'}` : `training loss ${p.loss != null ? p.loss : '—'}`),
      el('span', {}, `${run.checkpoint_count || 0} checkpoint(s)`),
      el('span', {}, fmtWhen(run.created))
    );
    const actions = el('div', { class: 'ft-run-actions' });
    if (stateName === 'running') {
      actions.append(
        el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: (ev) => { ev.stopPropagation(); ftControl(run.run_id, 'pause'); } }, 'Pause'),
        el('button', { class: 'btn btn-danger btn-xs', type: 'button', onclick: (ev) => { ev.stopPropagation(); ftControl(run.run_id, 'stop'); } }, 'Stop')
      );
    } else if (['paused', 'stopped', 'failed'].includes(stateName)) {
      actions.append(
        el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: (ev) => { ev.stopPropagation(); ftControl(run.run_id, 'resume'); } }, 'Resume')
      );
    }
    actions.append(el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: (ev) => { ev.stopPropagation(); state.ftSelected = run.run_id; renderFtRuns(); loadFtRunDetail(run.run_id); } }, 'Open'));
    card.append(top, meta, bar, line, actions);
    box.append(card);
  }
}

async function loadFtRunDetail(runId, silent = false) {
  if (!runId) return;
  try {
    const data = await fetchJson('/api/finetune/runs/' + encodeURIComponent(runId));
    state.ftDetail = data.run;
    renderFtDetail(data.run);
  } catch (e) {
    if (!silent) showToast(e.message || 'Could not read run detail', true);
  }
}

function renderFtDetail(run) {
  const card = $('#ft-detail-card');
  const box = $('#ft-detail');
  if (!card || !box) return;
  card.hidden = false;
  const p = run.progress || {};
  const stateName = run.state || p.state || 'stopped';
  const moreInput = document.getElementById('ft-more-steps');
  const typingMore = !!(moreInput && (String(moreInput.value || '') !== '' || moreInput.dataset.dirty === '1'));
  const detailSig = JSON.stringify(run);
  if (renderFtDetail._sig === detailSig && box.children.length) return;
  if (box.children.length && (typingMore || editorDirtyInside(box))) return;
  renderFtDetail._sig = detailSig;
  $('#ft-detail-title').textContent = run.name || run.run_id;
  const st = $('#ft-detail-state');
  st.textContent = FT_STATE_LABEL[stateName] || stateName;
  st.className = 'ft-state ' + stateName;
  box.textContent = '';
  const pct = Math.max(0, Math.min(100, Number(p.percent || (stateName === 'completed' ? 100 : 0))));
  const meta = el('div', { class: 'ft-detail-meta' },
    el('div', {}, el('span', {}, 'Run id'), el('strong', {}, run.run_id)),
    el('div', {}, el('span', {}, 'Target'), el('strong', {}, run.target_title || run.target || 'Main model (Bubba 4B)')),
    el('div', {}, el('span', {}, 'Engine'), el('strong', {}, FT_ENGINE_LABEL[run.engine] || run.engine)),
    el('div', {}, el('span', {}, 'Base model (website pick)'), el('strong', {}, (run.model && run.model.path) || '—')),
    el('div', {}, el('span', {}, 'Base weights used for training'), el('strong', {}, `${run.base_hf || '—'} (${run.base_source || 'configured base'})`)),
    el('div', {}, el('span', {}, 'Dataset'), el('strong', {}, `${(run.dataset && run.dataset.name) || '—'} · ${fmtNum((run.dataset || {}).examples_count)} example(s) · estimated ~${fmtNum((run.dataset || {}).estimated_tokens)} tokens (estimate)`)),
    el('div', {}, el('span', {}, 'Context'), el('strong', {}, `${fmtNum(run.context)} tokens`)),
    el('div', {}, el('span', {}, 'Checkpoints folder'), el('strong', {}, run.checkpoints_dir || '—')),
    el('div', {}, el('span', {}, 'Created'), el('strong', {}, fmtWhen(run.created))),
    el('div', {}, el('span', {}, 'Sessions'), el('strong', {}, String((run.sessions || []).length)))
  );
  box.append(meta);
  const bar = el('div', { class: 'ft-bar-row' },
    el('div', { class: 'ft-bar' }, el('span', { style: `width:${pct.toFixed(1)}%` })),
    el('b', {}, pct.toFixed(0) + '%')
  );
  const line = el('div', { class: 'ft-run-line' },
    el('span', {}, `step ${fmtNum(p.step || 0)} / ${fmtNum(run.target_steps || p.target_steps || 0)}`),
    el('span', {}, run.engine === 'dry_run' ? `dry-run sample loss (not measured) ${p.loss != null ? p.loss : '—'}` : `training loss ${p.loss != null ? p.loss : '—'}`),
    el('span', {}, `elapsed ${p.elapsed_s != null ? p.elapsed_s + ' s' : '—'}`),
    el('span', {}, `session ${p.session || run.current_session || 1}`)
  );
  box.append(bar, line);
  if (p.message) box.append(el('p', { class: 'ft-hint' }, p.message));
  const ev = run.eval || {};
  const evHeldBlock = el('div', { class: 'ft-detail-block', id: 'ft-heldout' }, el('h4', {}, 'Held-out evaluation (rows the model did not train on)'));
  if (ev.status === 'measured') {
    const beforeLab = ev.before_kind === 'resumed_checkpoint'
      ? (ev.before_label || 'resumed checkpoint before this session (held-out loss; not the base model)')
      : (ev.before_label || 'base model before training (held-out loss)');
    const afterLab = ev.after_label || 'after training (merged weights) held-out loss';
    evHeldBlock.append(el('div', { class: 'ft-run-line' },
      el('span', {}, `before held-out loss ${ev.before_loss} (${beforeLab})`),
      el('span', {}, `after held-out loss ${ev.after_loss} (${afterLab})`),
      el('span', {}, `gain ${ev.gain}`),
      el('span', {}, `training loss ${ev.train_loss != null ? ev.train_loss : '—'} (training split only)`)
    ));
    evHeldBlock.append(el('p', { class: 'ft-hint' }, (ev.note || '') + ` Rows: ${ev.rows || ev.eval_rows || '—'}; split train ${ev.train_rows || '—'} / held-out ${ev.eval_rows || '—'}; scorer: ${ev.scorer || '—'}; overlap row ids ${ev.overlap_row_ids != null ? ev.overlap_row_ids : 0}, content hashes ${ev.overlap_content_sha256 != null ? ev.overlap_content_sha256 : 0}.`));
  } else {
    evHeldBlock.append(el('p', { class: 'ft-hint' }, ev.note || 'No held-out evaluation is available for this run.'));
  }
  box.append(evHeldBlock);
  const cmp = Array.isArray(run.compare_before_after) ? run.compare_before_after[0] : null;
  if (cmp && Array.isArray(cmp.stages) && cmp.run_id === run.run_id && ev.status === 'measured') {
    const cmpBlock = el('div', { class: 'ft-detail-block', id: 'ft-compare' }, el('h4', {}, `Before / after for this run only (run ${run.run_id})`));
    for (const s of cmp.stages) cmpBlock.append(el('p', { class: 'ft-hint' }, `${s.label}: ${s.loss}`));
    cmpBlock.append(el('p', { class: 'ft-hint' }, (cmp.before_kind === 'resumed_checkpoint'
      ? 'The before loss is the resumed checkpoint before this session, not the base model. '
      : 'The before loss is the base model before training. ') + 'These are this run\'s own held-out rows, scorer and settings; no numbers from another run or a dry run are shown here. ' + `Settings (${JSON.stringify((cmp.protocol || {}).settings || {})}).`));
    box.append(cmpBlock);
  }
  const auto = run.auto_export || {};
  if (auto.status) {
    const autoBlock = el('div', { class: 'ft-detail-block' }, el('h4', {}, 'Auto-merge after training'));
    const label = auto.status === 'done' ? 'Merged and active' : (auto.status === 'failed' ? 'Trained, export failed' : (auto.status === 'running' ? 'Auto-merge running' : auto.status));
    autoBlock.append(el('p', { class: 'ft-hint' }, `${label}${auto.error ? ' · ' + auto.error : ''}${auto.snapshot_id ? ' · snapshot ' + auto.snapshot_id : ''}`));
    if (auto.merged_base_hf || auto.next_run_base_hf) autoBlock.append(el('p', { class: 'ft-hint' }, 'Merged HF folder for the next run: ' + (auto.merged_base_hf || auto.next_run_base_hf)));
    if (auto.owner_action) autoBlock.append(el('p', { class: 'ft-hint' }, 'Owner step: ' + auto.owner_action));
    box.append(autoBlock);
  }
  const actions = el('div', { class: 'ft-run-actions' });
  if (stateName === 'running') {
    actions.append(
      el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => ftControl(run.run_id, 'pause') }, 'Pause'),
      el('button', { class: 'btn btn-danger btn-xs', type: 'button', onclick: () => ftControl(run.run_id, 'stop') }, 'Stop')
    );
  } else if (['paused', 'stopped', 'failed'].includes(stateName)) {
    actions.append(el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: () => ftControl(run.run_id, 'resume') }, 'Resume saved run'));
  }
  if (actions.childNodes.length) box.append(actions);
  if (['paused', 'stopped', 'failed'].includes(stateName)) {
    const more = el('input', { id: 'ft-more-steps', type: 'number', min: Number(p.step || 0) + 1, max: 100000, step: 1, placeholder: 'more steps (optional)', 'aria-label': 'New target steps for resume', dataset: { ftMore: run.run_id } });
    more.addEventListener('input', () => { more.dataset.dirty = '1'; });
    box.append(el('div', { class: 'ft-resume-row' },
      el('span', { class: 'ft-hint' }, `Saved at step ${fmtNum(p.step || 0)}. Resume continues from there in a new session.`), more
    ));
  }
  const cpBlock = el('div', { class: 'ft-detail-block' }, el('h4', {}, `Checkpoints (${(run.checkpoints || []).length})`));
  if ((run.checkpoints || []).length) {
    const list = el('div', { class: 'ft-checkpoints' });
    for (const c of run.checkpoints) {
      list.append(el('div', { class: 'ft-checkpoint' },
        el('span', {}, c.name + (c.step != null ? ` · step ${c.step}` : '')),
        el('span', {}, `${fmtBytes(c.bytes)} · ${fmtWhen(c.modified)}`)));
    }
    cpBlock.append(list);
  } else {
    cpBlock.append(el('p', { class: 'ft-hint' }, 'No checkpoints yet. One is written every few steps and on pause or stop.'));
  }
  box.append(cpBlock);
  const exp = run.export_plan || {};
  const expBlock = el('div', { class: 'ft-detail-block' }, el('h4', {}, 'Export'));
  expBlock.append(el('p', { class: 'ft-hint' }, `${exp.title || 'Export'} · ${exp.implemented ? 'built' : 'placeholder plan only'}${exp.needs_reembed ? ' · needs a memory re-embed after export' : ''}. ${exp.produces || exp.files || ''}`));
  if (exp.install) expBlock.append(el('p', { class: 'ft-hint' }, 'After export: ' + exp.install));
  if (exp.switch_back) expBlock.append(el('p', { class: 'ft-hint' }, 'Switch back: ' + exp.switch_back));
  if (exp.note) expBlock.append(el('p', { class: 'ft-hint' }, exp.note));
  const expActions = el('div', { class: 'ft-run-actions' },
    el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => ftExport(run.run_id, true) }, 'Export plan'),
    stateName === 'completed'
      ? el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: () => ftExport(run.run_id, false) }, 'Export model files')
      : null
  );
  expBlock.append(expActions);
  if (state.ftExport && state.ftExport.run_id === run.run_id) {
    const r = state.ftExport;
    const p = r.plan || {};
    const lines = [];
    if (p.route) lines.push(`route: ${p.route}`);
    if (p.produces) lines.push(`produces: ${p.produces}`);
    if (p.install) lines.push(`install: ${p.install}`);
    if (p.switch_back) lines.push(`switch back: ${p.switch_back}`);
    if (p.note) lines.push(p.note);
    if (r.error) lines.push('message: ' + r.error);
    expBlock.append(el('p', { class: 'ft-hint' }, (r.plan_only ? 'Export plan: ' : (r.ok ? 'Export ran: ' : 'Export not run: ')) + (lines.join(' · ') || 'see the run folder')));
  }
  box.append(expBlock);
  const evBlock = el('div', { class: 'ft-detail-block' }, el('h4', {}, 'Recent events'));
  const evList = el('div', { class: 'ft-events' });
  const events = run.events_tail || [];
  if (!events.length) evList.append(el('span', { class: 'ft-hint' }, 'No events recorded yet.'));
  for (const ev of events.slice().reverse()) {
    const bits = Object.entries(ev).filter(([k]) => k !== 'time').map(([k, v]) => `${k}=${typeof v === 'object' ? JSON.stringify(v) : v}`).join(' ');
    evList.append(el('div', { class: 'ft-event' }, `${fmtWhen(ev.time)} · ${bits}`));
  }
  evBlock.append(evList);
  box.append(evBlock);
}

async function ftExport(runId, planOnly) {
  try {
    const res = await fetchJson(`/api/finetune/runs/${encodeURIComponent(runId)}/export`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ plan_only: !!planOnly })
    });
    state.ftExport = { run_id: runId, plan_only: !!planOnly, ok: res.ok, plan: res.plan || {}, error: res.error || '' };
    showToast(planOnly ? 'Export plan written to the run folder.' : (res.ok ? 'Export finished.' : (res.error || 'Export did not run.')));
    await loadFtRuns();
    await loadFtRunDetail(runId, true);
    await loadFtModels();
  } catch (e) {
    state.ftExport = { run_id: runId, plan_only: !!planOnly, ok: false, plan: {}, error: e.message || 'export failed' };
    showToast(e.message || 'Export failed', true);
    await loadFtRunDetail(runId, true);
  }
}

async function ftControl(runId, action) {
  const body = {};
  if (action === 'resume') {
    const more = [...document.querySelectorAll('[data-ft-more]')].find(inp => inp.dataset.ftMore === runId);
    if (more && more.value.trim()) body.target_steps = Number(more.value);
  }
  try {
    const res = await fetchJson(`/api/finetune/runs/${encodeURIComponent(runId)}/${action}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    if (res.warning) showToast(res.warning, true);
    else if (action === 'resume') showToast('Run resumed from its saved step.');
    else showToast(action === 'pause' ? 'Run paused and checkpoint saved.' : 'Run stopped cleanly and checkpoint saved.');
    state.ftSelected = runId;
    await loadFtRuns();
    await loadFtRunDetail(runId);
  } catch (e) {
    showToast(e.message || `Could not ${action} the run`, true);
    await loadFtRuns();
    await loadFtRunDetail(runId, true);
  }
}

function openFtBrowser() {
  const box = $('#ft-browser');
  if (!box) return;
  box.hidden = false;
  browseFtTo($('#ft-output') ? $('#ft-output').value.trim() : '');
}

async function browseFtTo(path) {
  const box = $('#ft-browser');
  if (!box) return;
  const url = '/api/finetune/browse' + (path ? '?path=' + encodeURIComponent(path) : '');
  try {
    const data = await fetchJson(url);
    state.ftBrowsePath = data.path;
    renderFtBrowser(data);
  } catch (e) {
    box.textContent = '';
    box.append(el('p', { class: 'ft-hint' }, e.message || 'Could not open that folder.'));
  }
}

function renderFtBrowser(data) {
  const box = $('#ft-browser');
  box.textContent = '';
  const input = el('input', { type: 'text', value: data.path || '', spellcheck: false, 'aria-label': 'Checkpoint folder path' });
  const head = el('div', { class: 'folder-browser-head' },
    el('strong', {}, 'Pick a folder for checkpoints'),
    input,
    el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => browseFtTo(input.value.trim()) }, 'Open'),
    data.parent ? el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => browseFtTo(data.parent) }, 'Up one level') : null,
    el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: () => {
      if ($('#ft-output')) $('#ft-output').value = data.path || '';
      box.hidden = true;
      showToast('Folder picked. Each run gets its own subfolder there.');
    } }, 'Use this folder'),
    el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => { box.hidden = true; } }, 'Close')
  );
  box.append(head);
  const list = el('div', { class: 'folder-browser-list' });
  for (const d of (data.drives || [])) list.append(el('button', { type: 'button', onclick: () => browseFtTo(d) }, 'Drive ' + d));
  for (const f of (data.folders || [])) list.append(el('button', { type: 'button', onclick: () => browseFtTo(f.path) }, f.name + '/'));
  if (!(data.folders || []).length) list.append(el('span', { class: 'ft-hint' }, 'No subfolders here.'));
  box.append(list);
}

/* ---------------- Benchmarks ---------------- */

function initBenchmarks() {
  if (state.bmLoaded) return;
  state.bmLoaded = true;
  state.bmProgress = null;
  state.bmProgressBusy = false;
  loadBenchmarksOptions();
  loadBenchmarkRuns();
  loadBmProgress();
  loadPublicBench();
  loadDiagBench();
}

function bmProgressTitle(p) {
  let title;
  if (p.kind === 'public_bench') {
    title = 'Public benchmark' + (p.model ? ' - ' + p.model : '');
  } else if (p.kind === 'full_system') {
    title = p.mode === 'all' || !p.mode
      ? 'Full system \u00b7 All four modes (A, B, C, D)'
      : 'Full system \u00b7 Mode ' + p.mode;
  } else {
    title = 'Per-part benchmark' + (p.model ? ' \u00b7 ' + p.model : '');
  }
  if (p.dry_run) title += ' (dry run, sample data)';
  return title;
}

function pbProgressTitle(p) {
  const pub = (p && p.public) || {};
  const bits = ['Public benchmark'];
  if (pub.all_sweep) {
    bits.push('All benchmarks');
    if (pub.size_label) bits.push(pub.size_label);
    if (pub.mode_label) bits.push(pub.mode_label);
    return bits.join(' \u00b7 ');
  }
  if (pub.benchmark_title) bits.push(pub.benchmark_title);
  if (pub.size_label) bits.push(pub.size_label);
  if (pub.configuration === 'full_stack') {
    bits.push(pub.mode === 'all' ? 'All four modes (A, B, C, D)'
      : ('Mode ' + (pub.mode || '?') + (pub.mode_name ? ': ' + pub.mode_name : '')));
  } else if (pub.configuration === 'model_only') {
    bits.push('Model only');
  }
  return bits.join(' · ');
}

function renderPublicProgress(p) {
  const box = $('#pb-progress');
  if (!box) return;
  if (!p || p.kind !== 'public_bench') { box.hidden = true; return; }
  const st = p.state || 'running';
  const pub = p.public || {};
  box.hidden = false;
  box.className = 'bm-progress pb-progress is-' + st;
  const title = $('#pb-progress-title');
  if (title) title.textContent = pbProgressTitle(p) + (st === 'complete' ? ' · done' : '');
  const pill = $('#pb-progress-pill');
  if (pill) {
    const names = { running: 'running', complete: 'done', stopped: 'stopped', failed: 'failed', paused: 'paused' };
    pill.textContent = names[st] || st;
    pill.className = 'bm-progress-pill is-' + st;
  }
  const pct = Math.max(0, Math.min(100, Number(p.percent || 0)));
  const fill = $('#pb-progress-fill');
  if (fill) fill.style.width = pct.toFixed(1) + '%';
  const bar = $('#pb-progress-bar');
  if (bar) {
    bar.setAttribute('aria-valuenow', String(pct));
    bar.className = 'bm-progress-bar is-' + st;
  }
  const nowEl = $('#pb-progress-now');
  if (nowEl) {
    nowEl.textContent = st === 'running' ? (p.now_text || '') : '';
    nowEl.hidden = !nowEl.textContent;
  }
  const countEl = $('#pb-progress-count');
  if (countEl) {
    countEl.textContent = st === 'running'
      ? `${p.checks_done} of ${p.checks_total} items done`
      : `${p.checks_done} of ${p.checks_total} items done, ${p.checks_passed} correct`;
  }
  const benchEl = $('#pb-progress-benchmarks');
  if (benchEl) {
    if (pub.all_sweep) {
      const doneN = Number(pub.benchmarks_done || 0);
      const totalN = Number(pub.benchmarks_total || 0);
      let txt = `Benchmarks: ${doneN} of ${totalN} done`;
      if (st === 'running' && pub.current_benchmark_title) {
        txt += ` \u00b7 now: benchmark ${pub.current_benchmark_index || '?'} of ${totalN}: ${pub.current_benchmark_title}`;
        if (pub.current_mode) txt += `, Mode ${pub.current_mode}`;
      }
      benchEl.textContent = txt;
      benchEl.hidden = false;
    } else {
      benchEl.textContent = '';
      benchEl.hidden = true;
    }
  }
  const metaEl = $('#pb-progress-meta');
  if (metaEl) {
    const bits = ['elapsed ' + (p.elapsed_text || '0 s')];
    if (st === 'running') {
      if (p.eta_kind === 'measured' && p.avg_item_s !== null && p.avg_item_s !== undefined) {
        bits.push('estimate: ' + (p.eta_text || '') + (p.finish_at_text ? ', finish about ' + p.finish_at_text : ''));
        bits.push(p.avg_item_text || ('measured average ' + p.avg_item_s + ' s per item'));
      } else {
        bits.push('estimating time left: the estimate starts after 2 items finish');
      }
    } else if (p.avg_item_s !== null && p.avg_item_s !== undefined) {
      bits.push(p.avg_item_text || '');
    }
    metaEl.textContent = bits.join(' · ');
  }
  const modesEl = $('#pb-progress-modes');
  if (modesEl) {
    const modes = Array.isArray(p.modes) ? p.modes : [];
    const showModes = Boolean(pub.sweep) && modes.length > 0;
    modesEl.hidden = !showModes;
    modesEl.textContent = '';
    if (showModes) {
      modes.forEach((m, i) => {
        if (i > 0) modesEl.append(el('li', { class: 'bm-progress-step bm-progress-step-switch', 'aria-hidden': 'true' }, 'unload + check GPU clear'));
        const ms = m.state === 'running' ? 'running' : m.state === 'done' ? 'done' : m.state === 'failed' ? 'failed' : m.state === 'stopped' ? 'stopped' : m.state === 'paused' ? 'paused' : 'waiting';
        modesEl.append(el('li', { class: 'bm-progress-step is-' + (ms === 'failed' ? 'stopped' : ms) },
          `Mode ${m.id} ${ms} (${m.checks_done || 0} of ${m.checks_total || 0} items)`));
      });
    }
  }
  const sw = $('#pb-progress-note');
  if (sw) {
    const note = ((pub.sweep || pub.all_sweep) && st === 'running') ? (p.modes_note || '') : '';
    sw.textContent = note;
    sw.hidden = !note;
  }
  const stallEl = $('#pb-progress-stall');
  if (stallEl) {
    const stalled = Boolean(p.stall && p.stall.stalled && st === 'running');
    stallEl.textContent = stalled ? (p.stall.text || '') : '';
    stallEl.hidden = !stalled;
  }
  const fin = $('#pb-progress-finish');
  if (fin) {
    fin.textContent = p.finish_text || '';
    fin.hidden = !fin.textContent;
    fin.className = 'bm-progress-finish is-' + st;
  }
  const saved = $('#pb-progress-saved');
  if (saved) {
    const dir = p.results_dir || '';
    if (st !== 'running' && dir) {
      saved.textContent = st === 'paused'
        ? `Saved so far in ${dir} (run.json and run.md); saved answers and item ids are kept for Resume.`
        : (pub.all_sweep
          ? `Sweep saved in ${dir} (run.json and run.md); each benchmark has its own run id in the saved runs list.`
          : `Results saved in ${dir} (run.json and run.md).`);
      saved.hidden = false;
    } else {
      saved.textContent = '';
      saved.hidden = true;
    }
  }
  pbSyncRunControls();
}

function renderBmProgress(p) {
  const box = $('#bm-progress');
  if (!box) return;
  if (!p) { box.hidden = true; return; }
  if (p.kind === 'public_bench' || p.kind === 'diagnostic') { box.hidden = true; return; }
  const st = p.state || 'running';
  box.hidden = false;
  box.className = 'bm-progress is-' + st;
  const title = $('#bm-progress-title');
  if (title) title.textContent = bmProgressTitle(p);
  const pill = $('#bm-progress-pill');
  if (pill) {
    const names = { running: 'running', complete: 'done', stopped: 'stopped', failed: 'failed' };
    pill.textContent = names[st] || st;
    pill.className = 'bm-progress-pill is-' + st;
  }
  const pct = Math.max(0, Math.min(100, Number(p.percent || 0)));
  const fill = $('#bm-progress-fill');
  if (fill) fill.style.width = pct.toFixed(1) + '%';
  const bar = $('#bm-progress-bar');
  if (bar) {
    bar.setAttribute('aria-valuenow', String(pct));
    bar.className = 'bm-progress-bar is-' + st;
  }
  const nowEl = $('#bm-progress-now');
  if (nowEl) {
    const running = st === 'running';
    nowEl.textContent = running ? (p.now_text || '') : '';
    nowEl.hidden = !running || !nowEl.textContent;
  }
  const countEl = $('#bm-progress-count');
  if (countEl) {
    if (st === 'complete') {
      countEl.textContent = '';
      countEl.hidden = true;
    } else {
      countEl.hidden = false;
      const unit = p.kind === 'public_bench' ? 'items' : 'checks';
      countEl.textContent = st === 'running'
        ? `${p.checks_done} of ${p.checks_total} ${unit} done`
        : `${p.checks_done} of ${p.checks_total} ${unit} done, ${p.checks_passed} passed`;
    }
  }
  const metaEl = $('#bm-progress-meta');
  if (metaEl) {
    const bits = ['elapsed ' + (p.elapsed_text || '0 s')];
    if (st === 'running') bits.push(p.timed_checks >= 2 && p.eta_text ? p.eta_text : 'estimating...');
    if (p.dry_run) bits.push('sample data only, no model was loaded');
    metaEl.textContent = bits.join(' \u00b7 ');
  }
  const modesEl = $('#bm-progress-modes');
  if (modesEl) {
    const modes = Array.isArray(p.modes) ? p.modes : [];
    const showModes = p.kind === 'full_system' && modes.length > 0 && st === 'running';
    modesEl.hidden = !showModes;
    modesEl.textContent = '';
    if (showModes) {
      modes.forEach((m, i) => {
        if (i > 0) {
          modesEl.append(el('li', { class: 'bm-progress-step bm-progress-step-switch', 'aria-hidden': 'true' }, 'unload + load'));
        }
        const ms = m.state === 'running' ? 'running' : m.state === 'done' ? 'done' : 'waiting';
        modesEl.append(el('li', { class: 'bm-progress-step is-' + ms },
          `Mode ${m.id} ${ms} (${m.checks_done || 0} of ${m.checks_total || 0} checks)`));
      });
    }
  }
  const sw = $('#bm-progress-switch');
  if (sw) {
    const note = (p.kind === 'full_system' && st === 'running' && (p.modes || []).length > 1) ? (p.modes_note || '') : '';
    sw.textContent = note;
    sw.hidden = !note;
  }
  const stallEl = $('#bm-progress-stall');
  if (stallEl) {
    const stalled = Boolean(p.stall && p.stall.stalled && st === 'running');
    stallEl.textContent = stalled ? (p.stall.text || '') : '';
    stallEl.hidden = !stalled;
  }
  const fin = $('#bm-progress-finish');
  if (fin) {
    fin.textContent = p.finish_text || '';
    fin.hidden = !fin.textContent;
    fin.className = 'bm-progress-finish is-' + st;
  }
  const saved = $('#bm-progress-saved');
  if (saved) {
    const dir = p.results_dir || '';
    if (st !== 'running' && dir) {
      saved.textContent = `Results saved in ${dir} (run.json and run.md).`;
      saved.hidden = false;
    } else {
      saved.textContent = '';
      saved.hidden = true;
    }
  }
}

async function loadBmProgress() {
  if (state.siteClosing || state.siteClosed || state.bmProgressBusy) return;
  state.bmProgressBusy = true;
  try {
    const data = await fetchJson('/api/benchmarks/progress', {}, 4000);
    const prev = state.bmProgress;
    const next = (data && data.progress) || null;
    state.bmProgress = next;
    if (next && next.kind === 'public_bench' && next.state === 'running'
        && (!prev || prev.run_id !== next.run_id || prev.state !== 'running')) {
      state.pbControlNote = '';
    }
    renderBmProgress(next);
    renderPublicProgress(next);
    renderDiagProgress(next);
    pbSyncRunControls();
    if (next && next.kind === 'public_bench' && (next.state === 'complete' || next.state === 'stopped' || next.state === 'failed' || next.state === 'paused')
        && (!prev || prev.run_id !== next.run_id || prev.state !== next.state)) {
      state.pbControlNote = '';
      loadPublicBench(true);
    }
    if (next && next.kind === 'diagnostic' && (next.state === 'complete' || next.state === 'stopped' || next.state === 'failed')
        && (!prev || prev.run_id !== next.run_id || prev.state !== next.state)) {
      loadDiagBench(true);
    }
  } catch (e) {
    // Keep the last block drawn; the next light poll tries again.
  } finally {
    state.bmProgressBusy = false;
  }
}

function bmProgressFromResponse(res) {
  if (res && res.progress) {
    state.bmProgress = res.progress;
    renderBmProgress(res.progress);
    renderPublicProgress(res.progress);
    renderDiagProgress(res.progress);
  }
}

function bmModelValue() {
  const custom = $('#bm-model-custom') ? $('#bm-model-custom').value.trim() : '';
  return custom || ($('#bm-model') ? $('#bm-model').value : '');
}

function bmKind() {
  const full = $('#bm-kind-full');
  return full && full.checked ? 'full' : 'part';
}

function syncBmKind() {
  const full = bmKind() === 'full';
  for (const id of ['bm-part-model-field', 'bm-part-tests-field', 'bm-part-actions']) {
    const node = $('#' + id);
    if (node) node.hidden = full;
  }
  const fullBox = $('#bm-full-fields');
  if (fullBox) fullBox.hidden = !full;
  const partCmp = $('#bm-part-compare-block');
  if (partCmp) partCmp.hidden = full;
  const fullCmp = $('#bm-full-compare-block');
  if (fullCmp) fullCmp.hidden = !full;
  const variantGrid = $('#bm-variant') ? $('#bm-variant').closest('.ft-grid-2') : null;
  if (variantGrid) variantGrid.classList.toggle('bm-grid-single', full);
  if (full && state.bmOptions) renderBmFullSystem(state.bmOptions);
  if (full && state.bmLoaded && !state.bmStarting && !state.bmOptsBusy) loadBenchmarksOptions();
}

function runKind(run) {
  return run && run.kind === 'full_system' ? 'full_system' : 'per_part';
}

async function loadBenchmarksOptions() {
  const summary = $('#bm-summary');
  if (state.bmOptsBusy) return;
  state.bmOptsBusy = true;
  try {
    const data = await fetchJson('/api/benchmarks/options');
    state.bmOptions = data;
    state.bmOptsAt = Date.now();
    renderBenchmarksOptions(data);
  } catch (e) {
    if (summary) summary.textContent = 'Could not read benchmark options: ' + (e.message || 'request failed');
  } finally {
    state.bmOptsBusy = false;
  }
}

function renderBenchmarksOptions(data) {
  const sum = $('#bm-summary');
  sum.textContent = '';
  const gpu = data.gpu || {};
  const gpuReady = Boolean(data.gpu_ready);
  sum.append(
    el('span', { class: 'summary-tag' }, el('i', { class: 'dot ' + (gpuReady ? 'online' : 'offline') }),
      gpuReady ? 'GPU ready' : 'tests wait for the GPU'),
    el('span', { class: 'summary-tag' }, `${(data.tests || []).length} tests listed`),
    el('span', { class: 'summary-tag' }, `${(data.full_system && data.full_system.modes ? data.full_system.modes.length : 0)} full-system choices`),
    el('span', { class: 'summary-tag' }, `${state.bmRuns.length} ${state.bmRuns.length === 1 ? 'run' : 'runs'} on disk`),
    el('span', { class: 'summary-tag' }, 'runs: ' + data.runs_dir)
  );
  const notice = $('#bm-gpu-notice');
  if (notice) {
    notice.textContent = '';
    notice.append(
      el('strong', {}, gpuReady ? 'GPU ready.' : 'These tests need the GPU.'),
      el('span', {}, (data.gpu_message || 'Tests wait for the GPU and do not run now.') + ' Every test loads the chosen model on the GPU. A dry run gives sample scores only; it does not test a model.')
    );
  }
  const modelSel = $('#bm-model');
  const prevModel = modelSel.value;
  modelSel.textContent = '';
  const models = data.models || [];
  if (!models.length) modelSel.append(el('option', { value: '' }, 'No model list yet — type a model id below'));
  else modelSel.append(el('option', { value: '' }, 'Pick a model id...'));
  for (const m of models) modelSel.append(el('option', { value: m }, m));
  if (prevModel && [...modelSel.options].some(o => o.value === prevModel)) modelSel.value = prevModel;
  else if (models.length) modelSel.value = models[0];
  const ftSel = $('#bm-finetune-run');
  if (ftSel) {
    const prevFt = ftSel.value;
    ftSel.textContent = '';
    ftSel.append(el('option', { value: '' }, 'No linked fine-tune run'));
    for (const r of (data.fine_tune_runs || [])) {
      ftSel.append(el('option', { value: r.run_id }, `${r.name || r.run_id} · ${r.run_id} (${r.state}${r.engine === 'dry_run' ? ', dry run' : ''})`));
    }
    if (prevFt && [...ftSel.options].some(o => o.value === prevFt)) ftSel.value = prevFt;
  }
  renderBmTests(data);
  renderBmFullSystem(data);
  const gpuBtn = $('#bm-run-gpu');
  if (gpuBtn) {
    gpuBtn.disabled = !gpuReady;
    gpuBtn.textContent = gpuReady ? 'Run selected tests on GPU' : 'Waiting for GPU — not run now';
    gpuBtn.title = gpuReady ? 'Runs the selected tests through llama-swap on the GPU.' : (data.gpu_message || 'Tests wait for the GPU.');
  }
  const note = $('#bm-run-note');
  if (note) note.textContent = gpuReady
    ? 'GPU and llama-swap look ready. Real tests can run now.'
    : 'Real tests wait for the GPU and nothing runs now. Dry run writes sample scores only.';
}

function renderBmTests(data) {
  const form = $('#bm-test-form');
  const catalog = $('#bm-test-catalog');
  if (!form || !catalog) return;
  form.textContent = '';
  catalog.textContent = '';
  const tests = data.tests || [];
  if ($('#bm-tests-count')) $('#bm-tests-count').textContent = `${tests.length} test(s)`;
  if ($('#bm-catalog-count')) $('#bm-catalog-count').textContent = `${tests.length} test(s)`;
  for (const t of tests) {
    if (state.bmChecked[t.id] === undefined) state.bmChecked[t.id] = true;
    const cb = el('input', { type: 'checkbox', value: t.id, checked: Boolean(state.bmChecked[t.id]),
      onchange: (ev) => { state.bmChecked[t.id] = ev.target.checked; syncBmSelectAll(); } });
    form.append(el('label', { class: 'bm-test-check' },
      cb,
      el('span', {},
        el('strong', {}, t.title), el('span', { class: 'bm-gpu-tag' }, 'Needs GPU · waits for the GPU'),
        el('small', {}, `${t.group || 'General'} · ${t.checks_count} check(s) · ${t.based_on || ''}`)
      )
    ));
    catalog.append(el('article', { class: 'bm-test-card' },
      el('div', { class: 'bm-test-card-top' },
        el('span', { class: 'bm-test-group' }, t.group || 'General'),
        el('span', { class: 'bm-gpu-tag' }, 'Needs GPU · waits for the GPU')
      ),
      el('strong', {}, t.title),
      el('p', {}, t.description || ''),
      el('small', {}, `${t.id} · ${t.checks_count} check(s) · source: ${t.based_on || '—'} · ${t.gpu_reason || ''}`)
    ));
  }
  const all = $('#bm-select-all');
  if (all) all.checked = tests.length > 0 && tests.every(t => state.bmChecked[t.id] !== false);
  syncBmSelectAll();
}

function syncBmSelectAll() {
  const all = $('#bm-select-all');
  const boxes = $$('#bm-test-form input[type="checkbox"]');
  if (all) all.checked = boxes.length > 0 && boxes.every(b => b.checked);
  const out = $('#bm-test-pick-count');
  if (out) out.textContent = boxes.length ? `${boxes.filter(b => b.checked).length} of ${boxes.length} picked` : 'all listed';
}

function renderBmFullSystem(data) {
  const full = (data && data.full_system) || {};
  state.bmFull = full;
  const sel = $('#bm-full-mode');
  if (sel) {
    const prev = sel.value;
    sel.textContent = '';
    const modes = full.modes || [];
    if (!modes.length) sel.append(el('option', { value: '' }, full.available === false ? 'Full-system option not available' : 'Reading modes...'));
    for (const m of modes) sel.append(el('option', { value: m.id }, m.label || m.id));
    const ids = modes.map(m => m.id);
    if (prev && ids.includes(prev)) sel.value = prev;
    else if (ids.includes('A')) sel.value = 'A';
    else if (ids.length) sel.value = ids[0];
  }
  const noticeText = $('#bm-full-notice-text');
  if (noticeText) {
    noticeText.textContent = full.real_note || 'A real full-system run uses the real stack on the GPU and takes much longer than a per-part dry run. A dry run of the full system is available and writes sample data only; no model or service is called.';
  }
  updateBmFullModeNote();
}

function updateBmFullModeNote() {
  const full = state.bmFull || {};
  const sel = $('#bm-full-mode');
  const note = $('#bm-full-mode-note');
  const m = sel ? (full.modes || []).find(x => x.id === sel.value) : null;
  if (note) {
    if (!m) {
      note.textContent = '';
    } else {
      const bits = [];
      if (m.parts_label) bits.push(m.parts_label);
      bits.push(`${m.checks_total} checks`);
      if (m.group) bits.push('llama-swap group ' + m.group);
      if (m.gpu_mark_mib) bits.push('VRAM mark ' + m.gpu_mark_mib + ' MiB');
      note.textContent = m.note ? bits.join(' · ') + '. ' + m.note : bits.join(' · ');
    }
  }
  const ready = Boolean(full.available && m && m.ready);
  const msg = full.available === false
    ? 'Full-system option is not available: ' + (full.error || 'mode definitions are missing')
    : (m ? (m.ready ? (m.message || 'Stack ready.') : (m.message || 'The full stack is not ready.'))
         : (full.message || 'Pick a mode to see whether the full stack is ready.'));
  const stackNote = $('#bm-full-stack-note');
  if (stackNote) {
    const extra = (m && !m.ready && Array.isArray(m.reasons) && m.reasons.length)
      ? m.reasons.filter(r => !msg.includes(r)) : [];
    const reasons = extra.length ? ' Missing or busy: ' + extra.join('; ') : '';
    stackNote.textContent = msg + (state.bmStarting ? ' Starting the full-system run...' : reasons);
  }
  const btn = $('#bm-full-run-gpu');
  if (btn) {
    const busy = Boolean(state.bmStarting);
    btn.disabled = !ready || busy;
    btn.textContent = busy ? 'Full-system run in progress...' : (ready ? 'Start full-system run on GPU' : 'Full system not ready — cannot start');
    btn.title = ready ? 'Runs every part together on the real stack, one mode at a time; takes much longer than a dry run.' : (msg || 'The full stack is not ready.');
  }
  const bottom = $('#bm-full-note');
  if (bottom) {
    bottom.textContent = ready
      ? 'Real run uses the real stack and takes much longer than a per-part dry run.'
      : 'Nothing real can start now. Dry run full system writes sample data only.';
  }
}

async function bmFullStart(dryRun) {
  const sel = $('#bm-full-mode');
  const mode = sel ? sel.value : '';
  if (!mode) { showToast('Pick a full-system mode first.', true); return; }
  const full = state.bmFull || {};
  const picked = (full.modes || []).find(x => x.id === mode);
  if (!dryRun && !(full.available && picked && picked.ready)) {
    const msg = (picked && picked.message) || full.message || 'The full stack is not ready; nothing ran.';
    const extraReasons = (picked && Array.isArray(picked.reasons) && picked.reasons.length)
      ? picked.reasons.filter(r => !msg.includes(r)) : [];
    const missing = extraReasons.length ? ' Missing or busy: ' + extraReasons.join('; ') : '';
    const sn = $('#bm-full-stack-note');
    if (sn) sn.textContent = msg + missing;
    showToast(msg, true);
    loadBenchmarksOptions();
    return;
  }
  const body = {
    kind: 'full_system', mode,
    variant: $('#bm-variant') ? $('#bm-variant').value : 'base',
    label: $('#bm-label') ? $('#bm-label').value.trim() : '',
    fine_tune_run_id: $('#bm-finetune-run') ? ($('#bm-finetune-run').value || null) : null,
    dry_run: Boolean(dryRun)
  };
  const gpuBtn = $('#bm-full-run-gpu');
  const dryBtn = $('#bm-full-run-dry');
  state.bmStarting = true;
  updateBmFullModeNote();
  if (gpuBtn) gpuBtn.disabled = true;
  if (dryBtn) dryBtn.disabled = true;
  try {
    const res = await fetchJson('/api/benchmarks/run', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    const run = res.run || {};
    bmProgressFromResponse(res);
    showToast(dryRun
      ? `Full-system dry run saved: ${run.run_id || 'run'} (sample data only, no model was loaded).`
      : `Full-system benchmark saved: ${run.run_id || 'run'} (${run.mode_label || ('Mode ' + (run.mode || ''))}).`);
    await loadBenchmarkRuns();
  } catch (e) {
    const data = e.data || {};
    bmProgressFromResponse(data);
    const reason = data.error || e.message || 'Full-system benchmark request failed';
    const sn = $('#bm-full-stack-note');
    if (sn) {
      const extraReasons = Array.isArray(data.reasons) && data.reasons.length ? data.reasons.filter(r => !reason.includes(r)) : [];
      sn.textContent = reason + (extraReasons.length ? ' Missing or busy: ' + extraReasons.join('; ') : '');
    }
    showToast(reason, true);
  } finally {
    state.bmStarting = false;
    if (dryBtn) dryBtn.disabled = false;
    try { await loadBenchmarksOptions(); } catch (err) { /* options refresh is best effort */ }
  }
}

async function bmStart(dryRun) {
  const tests = $$('#bm-test-form input[type="checkbox"]:checked').map(b => b.value);
  if (!tests.length) { showToast('Pick at least one benchmark test.', true); return; }
  const model = bmModelValue();
  if (!model) { showToast('Pick or type the model to benchmark first.', true); return; }
  const body = {
    model,
    variant: $('#bm-variant') ? $('#bm-variant').value : 'base',
    tests,
    label: $('#bm-label') ? $('#bm-label').value.trim() : '',
    fine_tune_run_id: $('#bm-finetune-run') ? ($('#bm-finetune-run').value || null) : null,
    dry_run: Boolean(dryRun)
  };
  const gpuBtn = $('#bm-run-gpu');
  const dryBtn = $('#bm-run-dry');
  if (gpuBtn) gpuBtn.disabled = true;
  if (dryBtn) dryBtn.disabled = true;
  try {
    const res = await fetchJson('/api/benchmarks/run', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }, 3600000);
    const run = res.run || {};
    bmProgressFromResponse(res);
    showToast(dryRun ? `Dry run saved: ${run.run_id || 'run'} (sample scores only).` : `Benchmark run saved: ${run.run_id || 'run'}.`);
    state.bmChecked = {};
    await loadBenchmarkRuns();
    await loadBenchmarksOptions();
  } catch (e) {
    const data = e.data || {};
    bmProgressFromResponse(data);
    if (data.waiting_for_gpu) {
      const note = $('#bm-run-note');
      if (note) note.textContent = data.error || 'These tests need the GPU and wait for the GPU; nothing ran now.';
      const notice = $('#bm-gpu-notice');
      if (notice) {
        notice.textContent = '';
        notice.append(el('strong', {}, 'These tests need the GPU.'), el('span', {}, (data.error || '') + ' Nothing ran and no run was saved. Press Dry run to check the flow with sample scores.'));
      }
    }
    showToast(e.message || 'Benchmark request failed', true);
  } finally {
    if (gpuBtn) gpuBtn.disabled = !(state.bmOptions && state.bmOptions.gpu_ready);
    if (dryBtn) dryBtn.disabled = false;
  }
}

async function loadBenchmarkRuns() {
  try {
    const data = await fetchJson('/api/benchmarks/runs');
    state.bmRuns = data.runs || [];
    renderBmRuns();
    renderBmCompareSelects();
    if (state.bmOptions) renderBenchmarksOptions(state.bmOptions);
  } catch (e) {
    const box = $('#bm-runs');
    if (box) { box.textContent = ''; box.append(el('p', { class: 'ft-empty' }, 'Could not read saved benchmark runs: ' + (e.message || 'request failed'))); }
  }
}

function renderBmRuns() {
  const box = $('#bm-runs');
  if (!box) return;
  box.textContent = '';
  if ($('#bm-runs-count')) $('#bm-runs-count').textContent = `${state.bmRuns.length} on disk`;
  if (!state.bmRuns.length) {
    box.append(el('p', { class: 'ft-empty' }, 'No benchmark runs yet. Pick a model and press Dry run, or run on the GPU when it is ready.'));
    return;
  }
  const fullRuns = state.bmRuns.filter(r => runKind(r) === 'full_system');
  const partRuns = state.bmRuns.filter(r => runKind(r) !== 'full_system');
  if (fullRuns.length) {
    const group = el('div', { class: 'bm-runs-group' },
      el('div', { class: 'bm-runs-head' },
        el('strong', {}, 'Full-system runs'),
        el('span', {}, `${fullRuns.length} on disk`)
      ),
      el('p', { class: 'ft-hint' }, 'One mode at a time, every part together: tool services, router and resource numbers.')
    );
    for (const run of fullRuns) group.append(bmRunItem(run, true));
    box.append(group);
  }
  if (partRuns.length) {
    const group = el('div', { class: 'bm-runs-group' },
      el('div', { class: 'bm-runs-head' },
        el('strong', {}, 'Per-part runs'),
        el('span', {}, `${partRuns.length} on disk`)
      ),
      el('p', { class: 'ft-hint' }, 'One model at a time against the test list.')
    );
    for (const run of partRuns) group.append(bmRunItem(run, false));
    box.append(group);
  }
}

/* ---------------- Public benchmarks: compare to published models ---------------- */

function pbFmt(value, digits = 1) {
  if (value === null || value === undefined || value === '') return '';
  const n = Number(value);
  return Number.isFinite(n) ? n.toFixed(digits) : String(value);
}

function pbBench(id) {
  const list = (state.pb && state.pb.reference && state.pb.reference.benchmarks) || [];
  const found = list.find(b => b.id === id);
  if (found) return found;
  return pbSuites().find(b => b.id === id) || null;
}

function pbSuites() {
  return (state.pb && state.pb.reference && state.pb.reference.suites) || [];
}

function pbRunById(runId) {
  return ((state.pb && state.pb.runs) || []).find(r => r.run_id === runId) || null;
}

function pbRunLabel(run) {
  if (!run) return 'Bubba 4B';
  if (run.run_label) return run.run_label;
  if (run.configuration === 'full_stack') return 'Bubba 4B, full stack' + (run.mode ? ', Mode ' + run.mode : '');
  const model = String(run.model || '');
  if (!model || model.toLowerCase().startsWith('bubba')) return 'Bubba 4B, model only';
  return model + ', model only';
}

function pbConfig() {
  const sel = $('#pb-run-config');
  return sel && sel.value === 'model_only' ? 'model_only' : 'full_stack';
}

function pbBenchColor(id) {
  const colors = (state.pb && state.pb.compare_all && state.pb.compare_all.colors) || {};
  return colors[id] || 'var(--chart-default)';
}

function pbModeInfo(id) {
  const data = state.pb || {};
  const list = data.modes || [];
  if (id === 'all') {
    const ready = list.length === 4 && list.every(m => m.ready);
    const reasons = [];
    for (const m of list) for (const r of (m.reasons || [])) if (!reasons.includes(r)) reasons.push(r);
    if (!list.length && data.modes_error) reasons.push(data.modes_error);
    return {
      id: 'all', label: 'All four modes (A, B, C, D)', name: 'All four modes', primary: 'all four modes',
      members: [], ready, reasons,
      message: ready ? 'Full stack is ready for all four modes.' : 'All four modes need the full stack and the GPU; not ready now.'
    };
  }
  return list.find(m => m.id === id) || null;
}

function pbSyncConfigFields() {
  const cfg = pbConfig();
  const modeField = $('#pb-run-mode-field');
  const modelField = $('#pb-run-model-field');
  if (modeField) modeField.hidden = cfg !== 'full_stack';
  if (modelField) modelField.hidden = cfg !== 'model_only';
  const lbl = $('#pb-run-label');
  if (lbl) {
    const modeSel = $('#pb-run-mode');
    const modeVal = modeSel ? modeSel.value : '';
    lbl.placeholder = cfg === 'full_stack'
      ? (modeVal === 'all' ? 'Bubba 4B full stack all four modes, first run'
        : 'Bubba 4B full stack Mode D, first run')
      : 'Bubba 4B model only, first run';
  }
}

async function loadPublicBench(force) {
  if (state.siteClosing || state.siteClosed || state.pbRunsBusy) return;
  state.pbRunsBusy = true;
  try {
    const data = await fetchJson('/api/benchmarks/public', {}, 10000);
    state.pb = data;
    state.pbLoaded = true;
    const benches = (data && data.reference && data.reference.benchmarks) || [];
    if (state.pbPick !== 'all' && (!state.pbPick || !benches.some(b => b.id === state.pbPick))) {
      const first = benches.find(b => b.runnable && b.data_present) || benches[0];
      state.pbPick = first ? first.id : 'all';
    }
    renderPublicPick();
    renderPublicBench();
    renderPublicRuns();
    renderPublicReady();
    pbSyncRunControls();
  } catch (e) {
    const box = $('#pb-chart');
    if (box) {
      box.textContent = '';
      box.append(el('p', { class: 'ft-empty' }, 'Could not read the published benchmark table: ' + (e.message || 'request failed')));
    }
  } finally {
    state.pbRunsBusy = false;
  }
}

function renderPublicPick() {
  const sel = $('#pb-pick');
  const runSel = $('#pb-run-bench');
  const benches = ((state.pb && state.pb.reference && state.pb.reference.benchmarks) || []);
  if (sel) {
    sel.textContent = '';
    sel.append(el('option', { value: 'all' }, 'All benchmarks'));
    const groups = [
      ['Runs on this PC, official data on disk', benches.filter(b => b.runnable && b.data_present)],
      ['Runnable, dataset not downloaded yet', benches.filter(b => b.runnable && !b.data_present)],
      ['Cannot run on this PC', benches.filter(b => !b.runnable)]
    ];
    for (const [label, list] of groups) {
      if (!list.length) continue;
      const og = el('optgroup', { label });
      for (const b of list) {
        og.append(el('option', { value: b.id }, b.title + (b.runnable && b.data_present ? ` (${b.items} items)` : '')));
      }
      sel.append(og);
    }
    if (state.pbPick) sel.value = state.pbPick;
  }
  const formPick = pbFormPick(state.pb || {}, state.bmProgress, pbReadRunForm());
  if (runSel) {
    const prev = runSel.value;
    runSel.textContent = '';
    const avail = benches.filter(b => b.runnable && b.data_present);
    const suites = pbSuites().filter(x => x.runnable && x.data_present);
    runSel.append(el('option', { value: 'all' }, 'All benchmarks (one after another)'));
    for (const b of avail) runSel.append(el('option', { value: b.id }, `${b.title} (${b.items} items)`));
    if (suites.length) {
      const og = el('optgroup', { label: 'Public-style suites (our own, not official leaderboards)' });
      for (const b of suites) og.append(el('option', { value: b.id }, `${b.title} (${b.items} items)`));
      runSel.append(og);
    }
    if (!avail.length && !suites.length) runSel.append(el('option', { value: '' }, 'No runnable dataset on disk yet'));
    const choices = new Set(['all', ...avail.map(b => b.id), ...suites.map(b => b.id)]);
    if (formPick.bench && choices.has(formPick.bench)) runSel.value = formPick.bench;
    else if (prev && choices.has(prev)) runSel.value = prev;
    else if (avail.length) runSel.value = avail[0].id;
    else if (suites.length) runSel.value = suites[0].id;
    else runSel.value = '';
  }
  const sizeSel = $('#pb-run-size');
  if (sizeSel) sizeSel.value = formPick.size;
  const data = state.pb || {};
  const modelSel = $('#pb-run-model');
  if (modelSel) {
    const prev = modelSel.value;
    const models = (data.models || []).map(m => String(m));
    modelSel.textContent = '';
    if (!models.length) modelSel.append(el('option', { value: '' }, 'No models in the llama-swap list'));
    for (const m of models) modelSel.append(el('option', { value: m }, m));
    if (prev && models.includes(prev)) modelSel.value = prev;
  }
  const modeSel = $('#pb-run-mode');
  if (modeSel) {
    const prev = modeSel.value;
    const modes = data.modes || [];
    modeSel.textContent = '';
    if (modes.length) modeSel.append(el('option', { value: 'all' }, 'All four modes (A, B, C, D)'));
    if (!modes.length) modeSel.append(el('option', { value: '' }, 'No serving modes found (check the Mode definitions)'));
    for (const m of modes) {
      modeSel.append(el('option', { value: m.id }, (m.label || ('Mode ' + m.id)) + (m.active ? ' (active now)' : '')));
    }
    const active = data.active_mode || '';
    if (prev && modes.some(m => m.id === prev)) modeSel.value = prev;
    else if (active && modes.some(m => m.id === active)) modeSel.value = active;
    else if (modes.length) modeSel.value = modes[0].id;
  }
  pbSyncConfigFields();
}

function pbUpdateTableCount() {
  const tbody = $('#pb-table') ? $('#pb-table').querySelector('tbody') : null;
  const out = $('#pb-table-count');
  if (!out) return;
  const n = tbody ? tbody.querySelectorAll('tr').length : 0;
  out.textContent = n + (n === 1 ? ' row' : ' rows');
}

function renderPublicAll() {
  const note = $('#pb-pick-note');
  const chart = $('#pb-chart');
  const table = $('#pb-table');
  const tbody = table ? table.querySelector('tbody') : null;
  const notes = $('#pb-notes');
  const ref = (state.pb && state.pb.reference) || {};
  const all = (state.pb && state.pb.compare_all) || { groups: [] };
  const groups = all.groups || [];
  if (note) {
    note.textContent = groups.length
      ? `${groups.length} benchmark${groups.length === 1 ? '' : 's'} with a Bubba run. One fixed colour per benchmark; hatched bars are Bubba 4B measured, solid bars are published on the official card.`
      : 'No Bubba runs yet. Pick one benchmark in the list to see the published scores.';
  }
  if (chart) {
    chart.textContent = '';
    chart.style.removeProperty('--pb-bench');
    chart.append(el('div', { class: 'pb-chart-head' },
      el('strong', {}, 'All benchmarks with a Bubba run (score 0 to 100)'),
      el('span', { class: 'pb-legend' },
        el('i', { class: 'pb-key pb-key-ours' }), 'Bubba 4B measured (hatched)',
        el('i', { class: 'pb-key pb-key-pub' }), 'published on the official card (solid)')));
    if (groups.length) {
      const keyList = el('div', { class: 'pb-legend-list' });
      for (const g of groups) {
        keyList.append(el('span', { class: 'pb-legend-item' },
          el('i', { class: 'pb-swatch', style: `background:${g.color}` }), g.title));
      }
      chart.append(keyList);
    }
    if (!groups.length) {
      chart.append(el('p', { class: 'ft-empty' }, 'No benchmark has a Bubba run yet. Run a public benchmark in card F, or pick one benchmark above to see the published scores.'));
    } else {
      const wrap = el('div', { class: 'pb-all-groups' });
      for (const g of groups) {
        const groupEl = el('div', { class: 'pb-group' });
        groupEl.append(el('div', { class: 'pb-group-head' },
          el('i', { class: 'pb-swatch', style: `background:${g.color}` }),
          el('strong', {}, g.title),
          el('small', {}, `${g.ours_count} Bubba bar${g.ours_count === 1 ? '' : 's'}, ${g.published_count} published bar${g.published_count === 1 ? '' : 's'}`)));
        const rows = el('div', { class: 'pb-rows' });
        for (const bar of (g.bars || [])) {
          const isOurs = bar.kind === 'ours';
          const pct = Math.max(1.2, Math.min(100, Number(bar.score)));
          const small = isOurs
            ? `Bubba 4B measured: ${bar.configuration_label}${bar.mode ? ', Mode ' + bar.mode : ''}, ${bar.is_sample ? 'Quick sample' : 'Full set'}` + (bar.items_total ? `, ${bar.correct} of ${bar.items_total}` : '')
            : 'published on the official card';
          rows.append(el('div', { class: 'pb-row' + (isOurs ? ' is-ours' : '') },
            el('div', { class: 'pb-row-label' }, el('strong', {}, bar.label), el('small', {}, small)),
            el('div', { class: 'pb-row-track' },
              el('span', { class: 'pb-bar ' + (isOurs ? 'is-ours' : 'is-pub'), style: `--pb-bench:${bar.color};width:${pct.toFixed(1)}%` })),
            el('div', { class: 'pb-row-value' },
              el('strong', {}, bar.display || (pbFmt(bar.score) + '%')),
              el('small', {}, bar.mode || ''))));
        }
        groupEl.append(rows);
        if ((g.not_published || []).length) {
          groupEl.append(el('p', { class: 'pb-chart-note' }, 'Not published on the card (blank, no bar): ' + g.not_published.join(', ')));
        }
        wrap.append(groupEl);
      }
      chart.append(wrap);
      chart.append(el('div', { class: 'pb-scale' }, el('span', {}, '0'), el('span', {}, '50'), el('span', {}, '100 percent')));
      const samples = [];
      for (const g of groups) for (const bar of (g.bars || [])) if (bar.kind === 'ours' && bar.is_sample) samples.push(bar);
      if (samples.length) chart.append(el('p', { class: 'pb-chart-note' }, 'Quick sample bars are fixed-seed samples and not leaderboard comparable: ' + samples.map(b => b.label).join('; ') + '.'));
    }
  }
  if (tbody) {
    tbody.textContent = '';
    let any = false;
    for (const g of groups) {
      for (const bar of (g.bars || [])) {
        if (bar.kind !== 'ours') continue;
        any = true;
        const isFull = bar.configuration === 'full_stack';
        const modeText = isFull
          ? `full stack, Mode ${bar.mode || '?'}: site chat path with thinking on, system prompt, tools and memory recall, Q4_K_M on 12 GB card` + (bar.is_sample ? `, ${bar.items_total} items, seed 20261225` : `, ${bar.items_total} items`)
          : 'model only: bare model through llama-swap, thinking on, no tools, Q4_K_M on 12 GB card' + (bar.is_sample ? `, ${bar.items_total} items, seed 20261225` : `, ${bar.items_total} items`);
        tbody.append(el('tr', { class: 'is-ours' },
          el('td', { 'data-label': 'Model and benchmark' }, el('strong', {}, bar.label)),
          el('td', { class: 'pb-td-score', 'data-label': 'Score' }, pbFmt(bar.score) + '%' + (bar.is_sample ? ' (Quick sample)' : ' (Full set)')),
          el('td', { 'data-label': 'Configuration and mode' }, modeText),
          el('td', { class: 'pb-td-src', 'data-label': 'Source' }, `This PC, ${bar.date || ''}` + (bar.run_id ? `, run ${bar.run_id}` : ''))));
      }
    }
    if (!any) tbody.append(el('tr', {}, el('td', { colspan: '4' }, 'No Bubba runs yet. Pick one benchmark above to see the published scores.')));
  }
  if (notes) {
    notes.textContent = '';
    const list = el('ul', { class: 'pb-note-list' });
    for (const n of (ref.notes || [])) list.append(el('li', {}, n));
    notes.append(list);
    const meta = el('div', { class: 'pb-note-meta' });
    meta.append(el('p', {}, el('strong', {}, 'Published scores come from the official model cards. Sources:')));
    for (const s of Object.values(ref.sources || {})) {
      meta.append(el('p', {}, el('strong', {}, 'Source: '), (s.label || '') + (s.url ? ' - ' + s.url : '')));
    }
    meta.append(el('p', {}, el('strong', {}, 'Published scores fetched: '), ref.fetched || ''));
    if (ref.mode_notes && ref.mode_notes.qwen) meta.append(el('p', {}, el('strong', {}, 'Qwen3.5 mode: '), ref.mode_notes.qwen));
    if (ref.mode_notes && ref.mode_notes.ornith) meta.append(el('p', {}, el('strong', {}, 'Ornith mode: '), ref.mode_notes.ornith));
    notes.append(meta);
  }
  pbUpdateTableCount();
}

function renderPublicBench() {
  if (state.pbPick === 'all') { renderPublicAll(); return; }
  const b = pbBench(state.pbPick);
  const note = $('#pb-pick-note');
  const chart = $('#pb-chart');
  const table = $('#pb-table');
  const tbody = table ? table.querySelector('tbody') : null;
  const notes = $('#pb-notes');
  const ref = (state.pb && state.pb.reference) || {};
  if (!b) {
    if (chart) { chart.textContent = ''; chart.append(el('p', { class: 'ft-empty' }, 'Reading published scores...')); }
    return;
  }
  const benchColor = pbBenchColor(b.id);
  const mc = b.measured_configs || { full_stack: null, model_only: b.measured || null };
  const mFull = mc.full_stack || null;
  const mOnly = mc.model_only || null;
  const rows = b.rows || [];
  if (note) {
    const bits = [b.category || 'Benchmark'];
    if (b.runnable) bits.push(b.data_present ? `official data on disk: ${b.items} items` : 'dataset not downloaded yet');
    else bits.push('cannot run on this PC');
    note.textContent = bits.join(' | ');
  }
  if (chart) {
    chart.textContent = '';
    chart.style.setProperty('--pb-bench', benchColor);
    chart.append(el('div', { class: 'pb-chart-head' },
      el('strong', {}, `${b.title} (score 0 to 100)`),
      el('span', { class: 'pb-legend' },
        el('i', { class: 'pb-key pb-key-ours' }), 'Bubba 4B measured (hatched)',
        el('i', { class: 'pb-key pb-key-pub' }), 'published on the official card (solid)')));
    const grid = el('div', { class: 'pb-rows' });
    const addRow = (kind, strongText, smallText, val, emptyText) => {
      const label = el('div', { class: 'pb-row-label' }, el('strong', {}, strongText), el('small', {}, smallText));
      const track = el('div', { class: 'pb-row-track' });
      let valueText = '';
      let subText = '';
      if (val) {
        const pct = Math.max(1.2, Math.min(100, Number(val.score)));
        track.append(el('span', { class: 'pb-bar is-ours ' + kind, style: `width:${pct.toFixed(1)}%` }));
        valueText = pbFmt(val.score) + '%';
        subText = (val.is_sample ? 'Quick sample' : 'Full set') + `, ${val.correct} of ${val.items_total}`;
      } else {
        track.append(el('span', { class: 'pb-bar-empty' }, emptyText || 'not run yet'));
      }
      const value = el('div', { class: 'pb-row-value' }, el('strong', {}, valueText), el('small', {}, subText));
      grid.append(el('div', { class: 'pb-row is-ours' }, label, track, value));
    };
    if (!mFull && !mOnly) {
      addRow('is-stack', 'Bubba 4B (this PC)', 'measured here, Q4_K_M on 12 GB card', null,
        b.runnable ? 'not run yet' : 'not run yet (cannot run on this PC)');
    } else {
      addRow('is-stack', mFull ? (mFull.run_label || ('Bubba 4B, full stack, Mode ' + mFull.mode)) : 'Bubba 4B, full stack',
        mFull ? 'measured here: whole system (mode, system prompt, tools, memory recall), Q4_K_M on 12 GB card'
          : 'whole system: serving mode, system prompt, tools, memory recall', mFull, 'not run yet');
      addRow('is-model', mOnly ? (mOnly.run_label || 'Bubba 4B, model only') : 'Bubba 4B, model only',
        mOnly ? 'measured here: bare model, Q4_K_M on 12 GB card' : 'bare model through llama-swap, like the published numbers', mOnly, 'not run yet');
    }
    for (const row of rows) {
      if (row.ours) continue;
      let value = null;
      let text = 'not published';
      let cls = 'pb-bar is-pub';
      if (row.published && row.score !== null && row.score !== undefined) {
        value = Number(row.score);
        text = (row.display || pbFmt(row.score)) + '%';
      }
      const label = el('div', { class: 'pb-row-label' },
        el('strong', {}, row.label),
        el('small', {}, row.mode || ''));
      const track = el('div', { class: 'pb-row-track' });
      if (value === null) {
        track.append(el('span', { class: 'pb-bar-empty' }, text));
      } else {
        const pct = Math.max(1.2, Math.min(100, Number(value)));
        track.append(el('span', { class: cls, style: `width:${pct.toFixed(1)}%` }));
      }
      const val = el('div', { class: 'pb-row-value' },
        el('strong', {}, value === null ? '' : text),
        el('small', {}, ''));
      grid.append(el('div', { class: 'pb-row' + (row.ours ? ' is-ours' : '') }, label, track, val));
    }
    chart.append(grid);
    chart.append(el('div', { class: 'pb-scale' }, el('span', {}, '0'), el('span', {}, '50'), el('span', {}, '100 percent')));
    const samples = [mFull, mOnly].filter(m => m && m.is_sample);
    if (samples.length) {
      chart.append(el('p', { class: 'pb-chart-note' },
        samples.map(m => `${m.run_label || 'Bubba'}: Quick sample (fixed seed ${m.seed || 20261225}, ${m.items_total} of ${b.items || '?'} items), shown as a sample and not leaderboard comparable.`).join(' ')));
    }
    if (!b.runnable) {
      chart.append(el('p', { class: 'pb-chart-note is-warn' }, 'This benchmark cannot run on this PC: ' + (b.reason || 'reason unknown')));
    }
  }
  if (tbody) {
    tbody.textContent = '';
    const addOursRow = (isFull, m) => {
      const rowLabel = m ? (m.run_label || (isFull ? 'Bubba 4B, full stack' : 'Bubba 4B, model only')) : (isFull ? 'Bubba 4B, full stack' : 'Bubba 4B, model only');
      let scoreText = 'not run yet';
      let modeText = '';
      let sourceText = '';
      if (m && typeof m.score === 'number') {
        scoreText = pbFmt(m.score) + '%' + (m.is_sample ? ' (Quick sample)' : ' (Full set)');
        if (isFull) {
          modeText = `full stack, Mode ${m.mode}: site chat path with thinking on, system prompt, tools and memory recall, Q4_K_M on 12 GB card`
            + (m.is_sample ? `, ${m.items_total} items of ${b.items}, seed ${m.seed}` : `, ${m.items_total} items`);
        } else {
          modeText = 'model only: bare model through llama-swap, thinking on, no tools, Q4_K_M on 12 GB card'
            + (m.is_sample ? `, ${m.items_total} items of ${b.items}, seed ${m.seed}` : `, ${m.items_total} items`);
        }
        sourceText = `This PC, ${m.date || ''}` + (m.run_id ? `, run ${m.run_id}` : '');
      } else {
        modeText = isFull ? 'ours: full stack, the whole system with a serving mode'
          : 'ours: model only, the bare model through llama-swap';
        sourceText = b.runnable ? (b.data_present ? 'Ready to run (official data on disk)' : 'Dataset not downloaded yet') : 'Cannot run on this PC';
      }
      tbody.append(el('tr', { class: 'is-ours' },
        el('td', { 'data-label': 'Model' }, el('strong', {}, rowLabel)),
        el('td', { class: 'pb-td-score', 'data-label': 'Score' }, scoreText),
        el('td', { 'data-label': 'Mode' }, modeText),
        el('td', { class: 'pb-td-src', 'data-label': 'Source' }, sourceText)));
    };
    addOursRow(true, mFull);
    addOursRow(false, mOnly);
    for (const row of rows) {
      if (row.ours) continue;
      let scoreText = '';
      let modeText = '';
      let sourceText = '';
      if (row.published) {
        scoreText = (row.display || '') + '%';
        modeText = row.mode || '';
        sourceText = (row.source_label || '') + (row.note ? ' - ' + row.note : '');
      } else {
        scoreText = 'not published';
        modeText = '';
        sourceText = 'no score for this model on the card';
      }
      tbody.append(el('tr', {},
        el('td', { 'data-label': 'Model' }, el('strong', {}, row.label)),
        el('td', { class: 'pb-td-score', 'data-label': 'Score' }, scoreText),
        el('td', { 'data-label': 'Mode' }, modeText),
        el('td', { class: 'pb-td-src', 'data-label': 'Source' }, sourceText)));
    }
  }
  if (notes) {
    notes.textContent = '';
    const list = el('ul', { class: 'pb-note-list' });
    for (const n of (ref.notes || [])) list.append(el('li', {}, n));
    notes.append(list);
    const meta = el('div', { class: 'pb-note-meta' });
    meta.append(el('p', {}, el('strong', {}, 'Benchmark source: '), (b.source_label || '') + (b.source_url ? ' - ' + b.source_url : '')));
    if (b.scoring) meta.append(el('p', {}, el('strong', {}, 'Scoring: '), b.scoring));
    if (b.data_note) meta.append(el('p', {}, el('strong', {}, 'Data: '), b.data_note + (b.revision ? ' Pinned revision ' + b.revision : '')));
    meta.append(el('p', {}, el('strong', {}, 'Published scores fetched: '), ref.fetched || ''));
    if (ref.mode_notes && ref.mode_notes.qwen) meta.append(el('p', {}, el('strong', {}, 'Qwen3.5 mode: '), ref.mode_notes.qwen));
    if (ref.mode_notes && ref.mode_notes.ornith) meta.append(el('p', {}, el('strong', {}, 'Ornith mode: '), ref.mode_notes.ornith));
    notes.append(meta);
  }
  pbUpdateTableCount();
}

function renderPublicRuns() {
  const box = $('#pb-runs');
  if (!box) return;
  const runs = (state.pb && state.pb.runs) || [];
  box.textContent = '';
  if ($('#pb-runs-count')) $('#pb-runs-count').textContent = `${runs.length} on disk`;
  if (!runs.length) {
    box.append(el('p', { class: 'ft-empty' }, 'No public benchmark runs yet. Pick a benchmark and press Run public benchmark when the GPU is ready.'));
    pbSyncRunControls();
    return;
  }
  for (const run of runs) {
    if (run.benchmark === 'all' || Array.isArray(run.children)) {
      const kSample = run.sample || {};
      const kState = run.state || '';
      const kids = Array.isArray(run.children) ? run.children : [];
      const doneN = kids.filter(k => k.state === 'complete').length;
      const bt = run.batch_total || {};
      const btText = typeof bt.score === 'number'
        ? 'Batch total: ' + pbFmt(bt.score) + '%' + (bt.partial ? ` (partial: ${bt.suites_scored || 0} of ${bt.suites_total || 0} suites scored)` : '')
        : 'Batch total: not scored yet';
      const kItem = el('div', { class: 'pb-run-item pb-run-sweep' },
        el('div', { class: 'pb-run-head' },
          el('strong', {}, `All benchmarks - ${kSample.label || run.size || ''}`),
          el('span', { class: 'pb-run-score' }, `${doneN} of ${kids.length} benchmarks done | ${btText}`)),
        el('div', { class: 'pb-run-meta pb-run-what' }, `${pbRunLabel(run)} | ${run.correct || 0} of ${run.items_total || 0} items correct in total across the sweep | ${run.date || run.created || ''} | state: ${kState}`),
        el('div', { class: 'pb-run-meta pb-run-config' }, `order: ${(run.order_titles || []).join(', ') || 'none'} | batch total from the per-suite results, labelled as a batch total, not one suite's score; no single score is combined: each benchmark keeps its own score from its own run id`),
        el('div', { class: 'pb-run-meta pb-run-judge' }, 'Judge: off (W/O Judge only); the code scorer runs on every suite always and the code score is the score. With Judge and the gap callout are on diagnostic runs only.'));
      for (const k of kids) {
        const kText = typeof k.score === 'number' ? 'W/O Judge: ' + pbFmt(k.score) + '%' : 'not scored';
        kItem.append(el('div', { class: 'pb-run-meta pb-run-result' },
          `${k.benchmark_title || k.benchmark || 'benchmark'}: ${k.state || 'waiting'}, ${kText}, ${k.correct || 0} of ${k.items_total || 0} items, run ${k.run_id || 'not created yet'}`
          + (k.state !== 'complete' && k.error ? ` - ${k.error}` : '')));
      }
      if (run.error) kItem.append(el('p', { class: 'ft-hint' }, run.error));
      if (kState === 'stopped' || kState === 'failed' || kState === 'paused') {
        const kBtn = el('button', { class: 'btn btn-ghost btn-sm pb-resume', type: 'button' }, 'Resume this sweep');
        kBtn.addEventListener('click', () => startPublicRun(run.run_id));
        kItem.append(kBtn);
      }
      box.append(kItem);
      continue;
    }
    const sample = run.sample || {};
    const st = run.state || '';
    const isFull = run.configuration === 'full_stack';
    const s = run.settings || {};
    const samp = run.sampling || {};
    const scoreText = typeof run.score === 'number' ? 'W/O Judge: ' + pbFmt(run.score) + '%'
      : (run.items_done ? 'W/O Judge: ' + pbFmt(run.partial_score) + '% so far' : 'no score yet');
    const item = el('div', { class: 'pb-run-item' },
      el('div', { class: 'pb-run-head' },
        el('i', { class: 'pb-swatch', style: `background:${pbBenchColor(run.benchmark)}` }),
        el('strong', {}, `${run.benchmark_title || run.benchmark || 'Public benchmark'} - ${sample.label || run.size || ''}`),
        el('span', { class: 'pb-run-score' }, scoreText)),
      el('div', { class: 'pb-run-meta pb-run-what' }, `${pbRunLabel(run)} | ${run.correct || 0} of ${run.items_total || 0} correct | ${run.date || run.created || ''} | state: ${st}`),
      el('div', { class: 'pb-run-meta pb-run-judge' }, 'Judge: off (W/O Judge only); the code scorer runs on every suite always and the code score is the score. With Judge and the gap callout are on diagnostic runs only.'));
    if (isFull && run.mode === 'all') {
      item.append(el('div', { class: 'pb-run-meta pb-run-config' },
        `full stack, all four modes (A, B, C, D): runs Mode A, then B, then C, then D in one run; between modes llama-swap unloads the last mode's models and /running is checked empty (GPU clear) before the next mode loads | context: ${(run.context || {}).note || ''}`));
      item.append(el('div', { class: 'pb-run-meta pb-run-settings' },
        `settings (exact): thinking on, temperature 0, seed 42, pass@1 (one answer per item), max_tokens ${s.max_tokens || samp.max_tokens || ''} (most tokens the model may write), site chat path, tool pick ${s.tool_selection || 'auto'}, cache_prompt ${s.cache_prompt === true ? 'true' : 'false'} (llama-swap prompt cache reused), max_tool_rounds ${s.max_tool_rounds === null || s.max_tool_rounds === undefined ? '' : s.max_tool_rounds} (most tool rounds per item), no history, unload and GPU-clear check between modes`));
    } else if (isFull) {
      const modeName = run.mode_name
        ? String(run.mode_name).replace(new RegExp('^Mode ' + String(run.mode || '') + ':\\s*'), '')
        : 'serving mode';
      item.append(el('div', { class: 'pb-run-meta pb-run-config' },
        `full stack, Mode ${run.mode || '?'} (${modeName}): model ${run.mode_model || run.model || ''}, parts ${(run.mode_parts || []).join(' + ') || 'none'} | context: ${(run.context || {}).note || ''}`));
      item.append(el('div', { class: 'pb-run-meta pb-run-settings' },
        `settings (exact): thinking on, temperature 0, seed 42, pass@1 (one answer per item), max_tokens ${s.max_tokens || samp.max_tokens || ''} (most tokens the model may write), site chat path, tool pick ${s.tool_selection || 'auto'}, cache_prompt ${s.cache_prompt === true ? 'true' : 'false'} (llama-swap prompt cache reused), max_tool_rounds ${s.max_tool_rounds === null || s.max_tool_rounds === undefined ? '' : s.max_tool_rounds} (most tool rounds per item), no history`));
    } else {
      item.append(el('div', { class: 'pb-run-meta pb-run-config' },
        `model only: bare model ${run.model || ''} through llama-swap | context: ${(run.context || {}).note || ''}`));
      item.append(el('div', { class: 'pb-run-meta pb-run-settings' },
        `settings (exact): thinking on, temperature 0, seed 42, pass@1 (one answer per item), max_tokens ${s.max_tokens || samp.max_tokens || ''} (most tokens the model may write), llama-swap directly, no tools, no system prompt, cache_prompt false, no history`));
    }
    if (isFull && run.mode === 'all' && Array.isArray(run.results)) {
      for (const r of run.results) {
        const rt = typeof r.score === 'number' ? pbFmt(r.score) + '%' : 'not scored';
        item.append(el('div', { class: 'pb-run-meta pb-run-result' },
          `Mode ${r.mode} result: ${rt}, ${r.correct || 0} of ${r.items_total || 0} correct`
          + (r.state && r.state !== 'complete' ? `, state: ${r.state}` : '')
          + (r.error ? ` - ${r.error}` : '')));
      }
    }
    const use = run.tool_use;
    if (isFull && use) {
      item.append(el('div', { class: 'pb-run-meta pb-run-tools' },
        `tool use: ${use.items_attached || 0} of ${use.items || run.items_total || 0} items had tools attached, ${use.items_called || 0} items made tool calls, ${use.calls || 0} tool calls in total`));
    }
    item.append(el('div', { class: 'pb-run-meta' }, `items done ${run.items_done || 0} of ${run.items_total || 0}`
      + (run.label ? ` | label: ${run.label}` : '') + (sample.is_sample ? ' | Quick sample: not leaderboard comparable' : ' | full set')));
    item.append(el('div', { class: 'pb-run-meta' }, `scorer ${(run.scorer || {}).name || ''} (${(run.scorer || {}).version || ''}), commit ${run.project_commit || ''}, dataset revision ${(run.dataset || {}).revision || ''}, thinking on, temperature 0, seed 42`));
    const sm = run.suite_summary || null;
    if (run.public_suite && sm) {
      if (sm.type === 'livecodebench_style') {
        item.append(el('div', { class: 'pb-run-meta pb-run-suite' },
          `pass@1: ${sm.pass_at_1} (${sm.pass_at_1_pct}%) over ${sm.problems} problems; per-problem pass@1 is in run.md`));
      } else if (sm.type === 'bfcl_style') {
        const cats = Object.entries(sm.category_accuracy || {}).map(([k, v]) => `${k} ${v}%`).join(', ');
        item.append(el('div', { class: 'pb-run-meta pb-run-suite' },
          `BFCL-style categories: ${cats} | covered overall ${sm.covered_overall}% (V4 weights renormalised over covered segments; not an official BFCL V4 score)`));
      } else if (sm.type === 'longctx_style') {
        const wins = Object.entries(sm.windows || {}).map(([k, w]) =>
          `${k} accuracy ${w.accuracy_pct}% (recall ${w.recall_pct}%, choice ${w.accuracy_choice_pct}%), output ${w.output_tokens_per_second === null || w.output_tokens_per_second === undefined ? 'n/a' : w.output_tokens_per_second} tok/s`).join(' | ');
        item.append(el('div', { class: 'pb-run-meta pb-run-suite' },
          `Accuracy and speed per window (reported separately): ${wins}`));
      }
    }
    if (run.public_suite) {
      item.append(el('div', { class: 'pb-run-meta pb-run-suite-limits' },
        `public-style suite, not an official leaderboard run | mirrors: ${run.spec_version || ''} | limits: ${run.suite_limits || ''}`
        + ((run.suite_sources || []).length ? ' | sources: ' + run.suite_sources.join(' ; ') : '')));
    }
    if (st === 'stopped' || st === 'failed' || st === 'paused') {
      const btn = el('button', { class: 'btn btn-ghost btn-sm pb-resume', type: 'button' }, 'Resume this run');
      btn.addEventListener('click', () => startPublicRun(run.run_id));
      item.append(btn);
    }
    if (run.error) item.append(el('p', { class: 'ft-hint' }, run.error));
    box.append(item);
  }
  pbSyncRunControls();
}

function pbSyncStartButton() {
  const btn = $('#pb-run-start');
  if (!btn) return;
  const data = state.pb || {};
  const models = data.models || [];
  const val = $('#pb-run-bench') ? $('#pb-run-bench').value : '';
  const b = pbBench(val);
  const avail = ((data.reference && data.reference.benchmarks) || []).filter(x => x.runnable && x.data_present);
  const cfg = pbConfig();
  const modeSel = $('#pb-run-mode');
  const mode = modeSel ? modeSel.value : '';
  const mi = cfg === 'full_stack' ? pbModeInfo(mode) : null;
  const ready = cfg === 'full_stack'
    ? Boolean(data.stack_ready && mi && mi.ready && data.stack_chat_connected)
    : Boolean(data.ready);
  const needModel = cfg === 'model_only' && !models.length;
  const suites = pbSuites().filter(x => x.runnable && x.data_present);
  const availAll = avail.length + suites.length;
  const benchOk = val === 'all' ? availAll > 0 : Boolean(b && b.runnable && b.data_present);
  btn.disabled = Boolean(state.pbStartBusy) || !ready || needModel || !benchOk;
  btn.title = val === 'all'
    ? `All ${availAll} benchmark${availAll === 1 ? '' : 's'} with data on disk, one after another`
    : (cfg === 'full_stack'
      ? `Full BubbaAI stack: the site chat path with Mode ${mode || '?'}`
      : 'Model only: the bare model through llama-swap');
}

const PB_RUN_FORM_KEY = 'bubba-public-run-form';
function pbReadRunForm() {
  try {
    const raw = window.localStorage.getItem(PB_RUN_FORM_KEY);
    const data = raw ? JSON.parse(raw) : null;
    return data && typeof data === 'object' ? data : {};
  } catch (e) { return {}; }
}
function pbSaveRunForm(fields) {
  const next = Object.assign({}, pbReadRunForm(), fields || {});
  try { window.localStorage.setItem(PB_RUN_FORM_KEY, JSON.stringify(next)); } catch (e) { /* optional */ }
  return next;
}
function pbFormPick(data, progress, stored) {
  const runs = (data && data.runs) || [];
  const p = progress && progress.kind === 'public_bench' ? progress : null;
  let active = null;
  if (p && p.run_id && ['running', 'paused', 'stopped', 'failed'].includes(p.state)) {
    active = runs.find(r => r && r.run_id === p.run_id) || p;
  }
  const saved = stored && typeof stored === 'object' ? stored : {};
  let pick = active;
  if (!pick) pick = (saved.bench || saved.benchmark) ? saved : (runs[0] || null);
  const bench = String((pick && (pick.benchmark || pick.bench)) || '').trim();
  const size = String((pick && pick.size) || saved.size || 'quick').trim() === 'full' ? 'full' : 'quick';
  return { bench, size };
}
function pbItemCount(b, size) {
  const total = Number((b && b.items) || 0);
  const n = size === 'full' ? total : Math.min(Number((b && b.quick_n) || 100), total);
  return { n, total };
}
function pbSizePickText(b, size) {
  const c = pbItemCount(b, size);
  return size === 'full' ? `Full set: all ${c.n} of ${c.total} items` : `Quick sample: ${c.n} of ${c.total} items`;
}

function pbRunResumeTarget(progress, data) {
  const p = progress;
  if (p && p.kind === 'public_bench' && p.run_id) {
    if (p.state === 'paused' || p.state === 'stopped' || p.state === 'failed') return p.run_id;
    if (p.state === 'running') return '';
  }
  const runs = (data && data.runs) || [];
  const r = runs.find(x => x && (x.state === 'paused' || x.state === 'stopped' || x.state === 'failed'));
  return r ? r.run_id : '';
}

function pbSyncRunControls() {
  const stopBtn = $('#pb-run-stop');
  const pauseBtn = $('#pb-run-pause');
  const resumeBtn = $('#pb-run-resume');
  const status = $('#pb-run-control-status');
  if (!stopBtn && !pauseBtn && !resumeBtn) return;
  const p = state.bmProgress;
  const isPub = Boolean(p && p.kind === 'public_bench');
  const running = Boolean(isPub && p.state === 'running');
  const going = running || Boolean(state.pbStartBusy);
  const pauseReq = Boolean(isPub && p.pause_requested);
  const stopReq = Boolean(isPub && p.stop_requested);
  const paused = Boolean(isPub && p.state === 'paused');
  const target = pbRunResumeTarget(p, state.pb || {});
  const canStop = (going || paused) && !stopReq && !state.pbControlBusy;
  const canPause = going && !pauseReq && !stopReq && !state.pbControlBusy;
  const canResume = Boolean(target) && !going && !state.pbStartBusy && !state.pbControlBusy;
  if (stopBtn) {
    stopBtn.disabled = !canStop;
    stopBtn.title = canStop ? (paused ? 'Stop this paused run, unload the model and check the GPU is clear'
      : 'Stop after the current item, unload the model and check the GPU is clear')
      : (stopReq ? 'Stop was already pressed for this run. It will stop after the current item, unload the model and report stopped when the GPU is clear.'
        : 'No public benchmark run is going now');
  }
  if (pauseBtn) {
    pauseBtn.disabled = !canPause;
    pauseBtn.title = canPause ? 'Pause after the current item; saved answers and the progress bar are kept'
      : (stopReq ? 'Stop was already pressed for this run. It will stop after the current item, unload the model and report stopped when the GPU is clear.'
        : (pauseReq ? 'Pause was already pressed for this run. It will pause after the current item finishes.'
          : 'No public benchmark run is going now'));
  }
  if (resumeBtn) {
    resumeBtn.disabled = !canResume;
    resumeBtn.title = target ? `Resume saved run ${target} from the next unsaved item` : 'Nothing to resume right now';
  }
  let txt = state.pbControlNote || '';
  if (!txt) {
    if (running && stopReq) txt = 'Stop was pressed: waiting for the current item to finish, then the model unloads and the GPU is checked clear.';
    else if (running && pauseReq) txt = 'Pause was pressed: waiting for the current item to finish.';
    else if (paused) txt = 'Paused: saved answers are kept. Press Resume to continue from the next unsaved item.';
  }
  if (status) status.textContent = txt;
}

async function pbControlRun(action) {
  const p = state.bmProgress;
  const running = Boolean(p && p.kind === 'public_bench' && p.state === 'running');
  const paused = Boolean(p && p.kind === 'public_bench' && p.state === 'paused');
  const status = $('#pb-run-control-status');
  if (!running && !(action === 'stop' && paused)) {
    let msg;
    if (action === 'pause' && p && p.kind === 'public_bench' && p.state === 'paused') {
      msg = 'This run is already paused. Press Resume to continue it.';
    } else {
      msg = action === 'pause'
        ? 'No public benchmark run is going now, so there is nothing to pause.'
        : 'No public benchmark run is going now, so there is nothing to stop.';
    }
    state.pbControlNote = msg;
    showToast(msg, true);
    pbSyncRunControls();
    return;
  }
  if (state.pbControlBusy) {
    const msg = 'A Pause or Stop request is already going. Wait a moment.';
    state.pbControlNote = msg;
    showToast(msg, true);
    pbSyncRunControls();
    return;
  }
  state.pbControlBusy = true;
  state.pbControlNote = action === 'pause'
    ? 'Asking the run to pause after the current item...'
    : (paused ? 'Stopping the paused run, unloading the model and checking the GPU is clear...'
      : 'Asking the run to stop after the current item...');
  pbSyncRunControls();
  try {
    const res = await fetchJson('/api/benchmarks/public/control', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, run_id: p.run_id || '' })
    }, 60000);
    state.pbControlNote = '';
    if (res && res.message) showToast(res.message);
  } catch (e) {
    const data = e.data || {};
    const msg = data.error || e.message || 'The Pause or Stop request failed.';
    state.pbControlNote = msg;
    showToast(msg, true);
  } finally {
    state.pbControlBusy = false;
    try { await loadBmProgress(); } catch (e) { /* best effort */ }
    pbSyncRunControls();
  }
}

async function pbResumeRun() {
  const busyMsg = 'A public benchmark request is already going. Wait for it to finish, pause or stop it first; no second copy was started.';
  if (state.pbStartBusy) {
    state.pbControlNote = busyMsg;
    showToast(busyMsg, true);
    pbSyncRunControls();
    return;
  }
  const target = pbRunResumeTarget(state.bmProgress, state.pb || {});
  if (!target) {
    const msg = 'No paused, stopped or failed public benchmark run is saved, so there is nothing to resume.';
    state.pbControlNote = msg;
    showToast(msg, true);
    pbSyncRunControls();
    return;
  }
  if (!pbRunById(target)) {
    try { await loadPublicBench(true); } catch (e) { /* best effort */ }
  }
  await startPublicRun(target);
}

function updatePublicRunNote() {
  const note = $('#pb-run-note');
  const cfgNote = $('#pb-run-config-note');
  const benchId = $('#pb-run-bench') ? $('#pb-run-bench').value : '';
  const b = pbBench(benchId);
  const availAll = ((state.pb && state.pb.reference && state.pb.reference.benchmarks) || []).filter(x => x.runnable && x.data_present);
  const suitesAll = pbSuites().filter(x => x.runnable && x.data_present);
  const size = $('#pb-run-size') ? $('#pb-run-size').value : 'quick';
  const cfg = pbConfig();
  const modeSel = $('#pb-run-mode');
  const mode = modeSel ? modeSel.value : '';
  const mi = pbModeInfo(mode);
  if (cfgNote) {
    if (cfg === 'full_stack') {
      cfgNote.textContent = 'Full BubbaAI stack: each item goes through the same chat path a chat uses (the site chat with its system prompt, tools and memory recall), with the serving mode you pick. '
        + (mi && mi.id === 'all'
          ? 'All four modes: the run goes through Mode A, then B, then C, then D in one run. Between modes the last mode\'s models are unloaded and the run checks the GPU is clear (llama-swap /running is empty) before the next mode loads. Each mode saves its own result in the same run, labeled with its mode. '
          : (mi ? `Mode ${mi.id} uses the model ${mi.primary} (parts: ${(mi.members || []).join(' + ')}). ` : ''))
        + 'The official prompt, scorer and sampling are the same as for a model only run.';
    } else {
      cfgNote.textContent = 'Model only: each item goes straight to the bare model through llama-swap, with no tools, no memory and no extra system prompt. This is the fair base line and matches how the published numbers were measured. The official prompt, scorer and sampling are the same as for a full stack run.';
    }
  }
  if (note) {
    if (benchId === 'all') {
      if (!availAll.length && !suitesAll.length) {
        note.textContent = 'No runnable public benchmark dataset is on disk yet. Run the fetch script: python -B scripts/fetch_public_benchmarks.py';
      } else {
        const order = availAll.map(x => x.title).join(', ');
        const sizeBit = size === 'full'
          ? 'Full set: every item in each benchmark (the size that can be compared with the published numbers).'
          : 'Quick sample: the fixed-seed Quick sample of each benchmark (shown as a sample, not leaderboard comparable).';
        const whereBit = cfg === 'full_stack'
          ? (mode === 'all' ? 'All four modes (A, B, C, D): each benchmark runs Mode A, then B, then C, then D.' : `Mode ${mode || '?'}: each benchmark runs that mode.`)
          : `Model only: each benchmark goes to the bare model ${$('#pb-run-model') ? $('#pb-run-model').value : ''}.`;
        const suiteOrder = suitesAll.length ? (order ? ', ' : '') + suitesAll.map(x => x.title).join(', ') : '';
        note.textContent = `All ${availAll.length + suitesAll.length} benchmarks and suites with data on disk, one after another in this order: ${order}${suiteOrder}. ${sizeBit} ${whereBit} Each benchmark saves its own run id; the sweep links them and saves a sweep run id. The progress bar covers the whole sweep. The sweep shows a batch total from the per-suite results, labelled as a batch total (not one suite's score); no single score is combined and each benchmark keeps its own score from its own run id.`;
      }
    } else if (!b) {
      note.textContent = '';
    } else if (b.public_suite) {
      const est = size === 'full' ? b.estimate_full : b.estimate_quick;
      const countText = pbSizePickText(b, size);
      note.textContent = `${b.title}: public-style suite (our own build of a public format, not an official leaderboard run). `
        + (size === 'full' ? `${countText}. ` : `${countText}, fixed seed 20261225. `)
        + `Time estimate before start: ${est}. Mirrors: ${b.spec_version}. `
        + `Limits: ${b.limits} `
        + `Help: ${b.help} | Data: ${b.data_note} | Source: ${b.source_label}`
        + ((b.source_urls || []).length ? ' | ' + b.source_urls.join(' ; ') : '');
    } else if (!b.runnable) {
      note.textContent = b.title + ' cannot run on this PC: ' + (b.reason || '');
    } else if (!b.data_present) {
      note.textContent = `The ${b.title} dataset is not on disk yet. Run the fetch script: python -B scripts/fetch_public_benchmarks.py --only ${b.id}`;
    } else {
      const c = pbItemCount(b, size);
      note.textContent = size === 'full'
        ? `Full set: all ${c.total} items. This is the size that can be compared with the published numbers (still a guide, not an official leaderboard result).`
        : `Quick sample: ${c.n} of ${c.total} items, fixed seed 20261225. Saved and shown as a sample; not leaderboard comparable.`;
    }
  }
  pbSyncStartButton();
}

function renderPublicReady() {
  const box = $('#pb-ready');
  const data = state.pb || {};
  const cfg = pbConfig();
  pbSyncConfigFields();
  const modeSel = $('#pb-run-mode');
  const mode = modeSel ? modeSel.value : '';
  const mi = pbModeInfo(mode);
  if (box) {
    box.textContent = '';
    let ready = false;
    let strong = '';
    let span = '';
    if (cfg === 'full_stack') {
      ready = Boolean(data.stack_ready && mi && mi.ready && data.stack_chat_connected);
      if (ready) {
        strong = mode === 'all' ? 'Full stack looks ready for all four modes (A, B, C, D).' : `Full stack looks ready for Mode ${mode}.`;
        span = mode === 'all'
          ? ' This run goes through Mode A, then B, then C, then D in one run. Each mode first loads every part through llama-swap (a tiny warm-up chat per part) and checks they are all running; between modes llama-swap unloads the last mode\'s models and the run checks the GPU is clear before the next mode loads. Each item goes through the site chat path: llama-swap with the mode\'s model parts, memory, J-Space, graph and the GPU. One run at a time: training or another run using the GPU makes this run wait.'
          : ` A full stack run first loads every part of Mode ${mode} through llama-swap (a tiny warm-up chat per part) and checks they are all running, then sends each item through the site chat path: llama-swap with the mode's model parts, memory, J-Space, graph and the GPU. One run at a time: training or another run using the GPU makes this run wait.`;
      } else {
        strong = mode === 'all' ? 'All four modes wait for the stack and the GPU.' : `Full stack runs wait for the stack and the GPU (Mode ${mode || '?'}).`;
        const why = [];
        if (data.modes_error) why.push(data.modes_error);
        if (!data.stack_chat_connected) why.push('the site chat path is not connected. Next step: start the stack with Start-Bubba.cmd.');
        if (mi && (mi.reasons || []).length) why.push(...mi.reasons);
        else if ((data.stack_reasons || []).length) why.push(...data.stack_reasons);
        if (!why.length) why.push(data.stack_message || 'the stack is not ready.');
        span = ' ' + why.join(' ') + ' You can still look at the charts. Switch Runs through to Model only to see that readiness.';
      }
    } else {
      ready = Boolean(data.ready);
      if (ready) {
        strong = 'GPU and llama-swap look ready for a model only run.';
        span = ' A model only run asks llama-swap for the bare model you pick, one item at a time, with thinking mode on and no tools. One benchmark run at a time: a training run or a system check that uses the GPU makes this run wait.';
      } else {
        strong = 'Model only runs wait for the GPU and llama-swap.';
        span = ' ' + (data.gpu_message || (data.reasons || []).join('; ') || 'GPU not ready.')
          + ' You can still look at the charts. A run is refused while the GPU is busy with training or a system check.';
      }
    }
    box.className = 'pb-ready ' + (ready ? 'is-ready' : 'is-wait');
    box.append(el('strong', {}, strong), el('span', {}, span));
  }
  updatePublicRunNote();
}

async function startPublicRun(resumeId) {
  if (state.pbStartBusy) {
    const msg = 'A public benchmark request is already going. Wait for it to finish, pause or stop it first; no second copy was started.';
    state.pbControlNote = msg;
    const st0 = $('#pb-run-status');
    if (st0) st0.textContent = msg;
    showToast(msg, true);
    pbSyncRunControls();
    return;
  }
  let body;
  let label;
  if (resumeId) {
    const run = pbRunById(resumeId);
    if (!run) { showToast('That saved run is not in the list any more.', true); return; }
    body = {
      benchmark: run.benchmark, size: run.size, configuration: run.configuration || 'model_only',
      mode: run.mode || '', model: run.model,
      label: run.label || '', variant: run.variant || 'base', resume_run_id: run.run_id
    };
    label = `Resuming ${pbRunLabel(run)}`;
  } else {
    const benchId = $('#pb-run-bench') ? $('#pb-run-bench').value : '';
    const size = $('#pb-run-size') ? $('#pb-run-size').value : 'quick';
    const cfg = pbConfig();
    const mode = $('#pb-run-mode') ? $('#pb-run-mode').value : '';
    const model = $('#pb-run-model') ? $('#pb-run-model').value : '';
    const labelIn = $('#pb-run-label') ? $('#pb-run-label').value.trim() : '';
    if (benchId === 'all') {
      const availAll = ((state.pb && state.pb.reference && state.pb.reference.benchmarks) || []).filter(x => x.runnable && x.data_present);
      const suitesAll = pbSuites().filter(x => x.runnable && x.data_present);
      const totalAll = availAll.length + suitesAll.length;
      if (!totalAll) { showToast('No runnable public benchmark dataset is on disk yet.', true); return; }
      if (cfg === 'full_stack') {
        if (!mode) { showToast('Pick a serving mode (A, B, C or D) for a full stack run first.', true); return; }
        body = { benchmark: 'all', size, configuration: 'full_stack', mode, label: labelIn, variant: 'base' };
        label = mode === 'all'
          ? `Running all ${totalAll} benchmarks and suites through the full stack, all four modes (A, B, C, D), one after another`
          : `Running all ${totalAll} benchmarks and suites through the full stack, Mode ${mode}, one after another`;
      } else {
        if (!model) { showToast('Pick a model id from the llama-swap list first.', true); return; }
        body = { benchmark: 'all', size, configuration: 'model_only', model, label: labelIn, variant: 'base' };
        label = `Running all ${totalAll} benchmarks and suites on the bare model (model only), one after another`;
      }
    } else {
      const b = pbBench(benchId);
      if (!b) { showToast('Pick a public benchmark first.', true); return; }
      if (cfg === 'full_stack') {
        if (!mode) { showToast('Pick a serving mode (A, B, C or D) for a full stack run first.', true); return; }
        body = { benchmark: benchId, size, configuration: 'full_stack', mode, label: labelIn, variant: 'base' };
        label = mode === 'all'
          ? `Running ${b.title} through the full stack, all four modes (A, B, C, D)`
          : `Running ${b.title} through the full stack, Mode ${mode}`;
      } else {
        if (!model) { showToast('Pick a model id from the llama-swap list first.', true); return; }
        body = { benchmark: benchId, size, configuration: 'model_only', model, label: labelIn, variant: 'base' };
        label = `Running ${b.title} on the bare model (model only)`;
      }
    }
  }
  pbSaveRunForm({ bench: body.benchmark || '', size: body.size || 'quick' });
  state.pbStartBusy = true;
  state.pbControlNote = '';
  const status = $('#pb-run-status');
  if (status) status.textContent = label + '... this can take a long time; the progress bar above shows item counts, and Stop or Pause act on this run.';
  pbSyncStartButton();
  pbSyncRunControls();
  try {
    const res = await fetchJson('/api/benchmarks/public/run', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }, 6 * 3600 * 1000);
    const run = res.run || {};
    bmProgressFromResponse(res);
    if (res.ok) {
      if (run.benchmark === 'all') {
        const kids = Array.isArray(run.children) ? run.children : [];
        const doneN = kids.filter(k => k.state === 'complete').length;
        const bt = run.batch_total || {};
        const btText = typeof bt.score === 'number' ? `; batch total ${pbFmt(bt.score)}% (batch total, not one suite's score)` : '';
        showToast(`All benchmarks sweep saved: ${run.run_id} (${doneN} of ${kids.length} benchmarks complete; each benchmark keeps its own run id${btText}).`);
      } else if (run.mode === 'all' && Array.isArray(run.results)) {
        const bits = run.results.map(r => `Mode ${r.mode} ${typeof r.score === 'number' ? pbFmt(r.score) + '%' : 'not scored'}`);
        showToast(`${pbRunLabel(run)} saved: ${run.run_id} (${bits.join(', ')}).`);
      } else {
        showToast(`${pbRunLabel(run)} saved: ${run.run_id} (${pbFmt(run.score)}%, ${run.correct} of ${run.items_total}).`);
      }
      if (status) status.textContent = 'Saved: ' + (run.run_id || '');
    } else if (res.paused || run.state === 'paused') {
      showToast(`Run paused and saved: ${run.run_id}. Saved answers are kept; press Resume to continue from the next unsaved item.`);
      if (status) status.textContent = `Paused and saved: ${run.run_id}.`;
    } else if (res.stopped || run.state === 'stopped') {
      showToast(`Run stopped and saved: ${run.run_id}. The GPU is clear; press Resume to continue later.`);
      if (status) status.textContent = `Stopped and saved: ${run.run_id}.`;
    } else {
      showToast(res.error || 'The run did not finish; it was saved so you can resume it.', true);
      if (status) status.textContent = res.error || 'Run did not finish.';
    }
  } catch (e) {
    const data = e.data || {};
    bmProgressFromResponse(data);
    if (status) status.textContent = data.error || e.message || 'Public benchmark request failed.';
    showToast(data.error || e.message || 'Public benchmark request failed.', true);
  } finally {
    state.pbStartBusy = false;
    await loadPublicBench(true);
    try { await loadBmProgress(); } catch (err) { /* best effort */ }
    pbSyncRunControls();
  }
}

/* ---------------- Diagnostic benchmarks (pass 77) ---------------- */

function dgSuiteId() {
  const sel = $('#dg-suite');
  return (sel && sel.value) || state.dgSuite || 's3_tools';
}

function dgConfig() {
  const sel = $('#dg-config');
  return sel ? sel.value : 'full_stack';
}

function renderDiagProgress(p) {
  const box = $('#dg-progress');
  if (!box) return;
  if (!p || p.kind !== 'diagnostic') { box.hidden = true; return; }
  const st = p.state || 'running';
  const d = p.public || {};
  box.hidden = false;
  box.className = 'bm-progress pb-progress dg-progress is-' + st;
  const bits = ['Diagnostic', (d.suite_no ? d.suite_no + ' ' : '') + (d.suite_title || ''), d.size_label || d.size || ''];
  if (d.configuration === 'full_stack') {
    bits.push(d.mode === 'all' ? 'All four modes (A, B, C, D)' : ('Mode ' + (d.mode || '?') + (d.mode_name ? ': ' + d.mode_name : '')));
  } else {
    bits.push('Model only');
  }
  const title = $('#dg-progress-title');
  if (title) title.textContent = bits.filter(Boolean).join(' · ') + (st === 'complete' ? ' · done' : '');
  const pill = $('#dg-progress-pill');
  if (pill) {
    const names = { running: 'running', complete: 'done', stopped: 'stopped', failed: 'failed' };
    pill.textContent = names[st] || st;
    pill.className = 'bm-progress-pill is-' + st;
  }
  const pct = Math.max(0, Math.min(100, Number(p.percent || 0)));
  const fill = $('#dg-progress-fill');
  if (fill) fill.style.width = pct.toFixed(1) + '%';
  const bar = $('#dg-progress-bar');
  if (bar) {
    bar.setAttribute('aria-valuenow', String(pct));
    bar.className = 'bm-progress-bar is-' + st;
  }
  const nowEl = $('#dg-progress-now');
  if (nowEl) {
    nowEl.textContent = st === 'running' ? (p.now_text || '') : '';
    nowEl.hidden = !nowEl.textContent;
  }
  const countEl = $('#dg-progress-count');
  if (countEl) {
    countEl.textContent = `${p.checks_done} of ${p.checks_total} items done`
      + (st === 'running' ? '' : `, ${p.checks_passed} passed`);
  }
  const metaEl = $('#dg-progress-meta');
  if (metaEl) {
    const mbits = ['elapsed ' + (p.elapsed_text || '0 s')];
    if (st === 'running') {
      if (p.eta_kind === 'measured' && p.avg_item_s !== null && p.avg_item_s !== undefined) {
        mbits.push('estimate: ' + (p.eta_text || '') + (p.finish_at_text ? ', finish about ' + p.finish_at_text : ''));
        mbits.push(p.avg_item_text || ('measured average ' + p.avg_item_s + ' s per item'));
      } else {
        mbits.push('estimating time left: the estimate starts after 2 items finish');
      }
    } else if (p.avg_item_s !== null && p.avg_item_s !== undefined) {
      mbits.push(p.avg_item_text || '');
    }
    metaEl.textContent = mbits.join(' · ');
  }
  const modesEl = $('#dg-progress-modes');
  if (modesEl) {
    const modes = Array.isArray(p.modes) ? p.modes : [];
    const showModes = Boolean(d.sweep) && modes.length > 0;
    modesEl.hidden = !showModes;
    modesEl.textContent = '';
    if (showModes) {
      modes.forEach((m, i) => {
        if (i > 0) modesEl.append(el('li', { class: 'bm-progress-step bm-progress-step-switch', 'aria-hidden': 'true' }, 'unload + check GPU clear'));
        const ms = m.state === 'running' ? 'running' : m.state === 'done' ? 'done' : m.state === 'failed' ? 'failed' : m.state === 'stopped' ? 'stopped' : m.state === 'paused' ? 'paused' : 'waiting';
        modesEl.append(el('li', { class: 'bm-progress-step is-' + (ms === 'failed' ? 'stopped' : ms) },
          `Mode ${m.id} ${ms} (${m.checks_done || 0} of ${m.checks_total || 0} items)`));
      });
    }
  }
  const sw = $('#dg-progress-note');
  if (sw) {
    const note = (d.sweep && st === 'running') ? (p.modes_note || '') : '';
    sw.textContent = note;
    sw.hidden = !note;
  }
  const stallEl = $('#dg-progress-stall');
  if (stallEl) {
    const stalled = Boolean(p.stall && p.stall.stalled && st === 'running');
    stallEl.textContent = stalled ? (p.stall.text || '') : '';
    stallEl.hidden = !stalled;
  }
  const fin = $('#dg-progress-finish');
  if (fin) {
    fin.textContent = p.finish_text || '';
    fin.hidden = !fin.textContent;
    fin.className = 'bm-progress-finish is-' + st;
  }
  const saved = $('#dg-progress-saved');
  if (saved) {
    const dir = p.results_dir || '';
    if (st !== 'running' && dir) {
      saved.textContent = `Results saved in ${dir} (run.json and run.md).`;
      saved.hidden = false;
    } else {
      saved.textContent = '';
      saved.hidden = true;
    }
  }
}

async function loadDiagBench() {
  if (state.siteClosing || state.siteClosed || state.diagBusy) return;
  state.diagBusy = true;
  try {
    const data = await fetchJson('/api/benchmarks/diagnostic', {}, 10000);
    state.diag = data;
    state.diagLoaded = true;
    renderDiag();
  } catch (e) {
    const box = $('#dg-ready');
    if (box) {
      box.className = 'pb-ready is-wait';
      box.textContent = 'Could not read diagnostic suites: ' + (e.message || e);
    }
  } finally {
    state.diagBusy = false;
  }
}

function dgJudgeOn() {
  const box = $('#dg-judge-on');
  return Boolean(box && box.checked);
}

function dgJudgeBody() {
  if (!dgJudgeOn()) return { enabled: false };
  const method = $('#dg-judge-method') ? $('#dg-judge-method').value : 'local_model';
  const model = $('#dg-judge-model') ? $('#dg-judge-model').value.trim() : '';
  const base = $('#dg-judge-base') ? $('#dg-judge-base').value.trim() : '';
  const key = $('#dg-judge-key') ? $('#dg-judge-key').value.trim() : '';
  const out = { enabled: true, method, model };
  if (method === 'endpoint') { out.base_url = base; if (key) out.key = key; }
  return out;
}

function dgSyncJudge() {
  const on = dgJudgeOn();
  const fields = $('#dg-judge-fields');
  if (fields) fields.hidden = !on;
  const method = $('#dg-judge-method') ? $('#dg-judge-method').value : 'local_model';
  const ep = $('#dg-judge-endpoint-fields');
  if (ep) ep.hidden = method !== 'endpoint';
  const note = $('#dg-judge-note');
  if (note) {
    note.textContent = !on ? '' : (method === 'endpoint'
      ? 'Running way: chat-completions compatible endpoint. It uses no local model and no local GPU memory. The judge reads the saved answers after the run finished; the code score stays the score.'
      : 'Running way: local model through llama-swap. It loads only after the suite run finished, with the main model unloaded first, so two models never sit on the card together. The code score stays the score.');
  }
}

function dgSyncFields() {
  const full = dgConfig() === 'full_stack';
  const modeField = $('#dg-mode-field');
  if (modeField) modeField.hidden = !full;
  const modelField = $('#dg-model-field');
  if (modelField) modelField.hidden = full;
  dgSyncJudge();
  const cnote = $('#dg-run-note');
  if (cnote) {
    cnote.textContent = full
      ? 'Full stack: each item goes through the site chat path with the chosen mode (system prompt, keyword tool picker, tools and memory recall). Pick All four modes to run A, then B, then C, then D in one run.'
      : 'Model only: each item goes straight to the bare model with no tools. Tool items fail honestly with the tool picker component because no tools are attached.';
  }
}

function dgUpdateNote() {
  const box = $('#dg-ready');
  const data = state.diag || {};
  const suite = (data.suites || []).find(s => s.id === dgSuiteId());
  const runBtn = $('#dg-run');
  if (!box || !suite) return;
  if (suite.built === false) {
    box.className = 'pb-ready is-wait';
    box.textContent = '';
    const size = $('#dg-size') ? $('#dg-size').value : 'quick';
    box.append(el('strong', {}, `${suite.no} ${suite.title}: not built yet. `),
      el('span', {}, `${size === 'full' ? 'Full' : 'Quick'} plan ${size === 'full' ? suite.full : suite.quick} items. ${suite.note || 'No items are written yet, so this suite cannot run.'}`));
    if (runBtn && !state.dgRunning) runBtn.disabled = true;
    return;
  }
  if (runBtn && !state.dgRunning) runBtn.disabled = false;
  const size = $('#dg-size') ? $('#dg-size').value : 'quick';
  const cfg = dgConfig();
  const mode = $('#dg-mode') ? $('#dg-mode').value : '';
  const mi = (data.modes || []).find(m => m.id === mode);
  const extra = Number(suite.full_long_extra || 0);
  const n = size === 'full' ? (suite.full + extra) : suite.quick;
  let where = 'Model only';
  if (cfg === 'full_stack') {
    where = mode === 'all' ? 'All four modes (A, B, C, D)' : (mi ? `Mode ${mode}: ${mi.name} (model ${mi.primary})` : ('Mode ' + (mode || '?')));
  }
  box.className = 'pb-ready';
  box.textContent = '';
  box.append(el('strong', {}, `${suite.no} ${suite.title}: ${n} items (${size === 'full' ? 'Full' : 'Quick'}) `),
    el('span', {}, `· ${where}. The Run button asks the server for the stack, GPU and one-run lock; if something is not ready the run is refused with the plain reason and nothing is saved.`));
  const jobList = suite.jobs || [];
  if (jobList.length) {
    const jobsLine = jobList.map(j => j.label || j.id).join(', ');
    box.append(el('span', {}, ` Jobs: ${jobsLine}.`));
  }
  if (extra > 0 && size === 'full') {
    const longModes = (suite.full_long_modes || ['C', 'D']).join(' and ');
    box.append(el('span', {}, ` Full adds ${extra} long items (${suite.full} short + ${extra} long = ${suite.full + extra}) in Modes ${longModes} only; a mode with a smaller context skips those items as not applicable, never as failures.`));
  }
}

function renderDiag() {
  const data = state.diag || {};
  const suites = data.suites || [];
  const suiteSel = $('#dg-suite');
  const prevSize = $('#dg-size') ? $('#dg-size').value : 'quick';
  const prevCfg = $('#dg-config') ? $('#dg-config').value : 'full_stack';
  const prevMode = $('#dg-mode') ? $('#dg-mode').value : '';
  const prevModel = $('#dg-model') ? $('#dg-model').value : '';
  if (!suites.some(s => s.id === state.dgSuite)) {
    const firstBuilt = suites.find(s => s.built !== false);
    state.dgSuite = firstBuilt ? firstBuilt.id : (suites.length ? suites[0].id : '');
  }
  if (suiteSel) {
    suiteSel.textContent = '';
    for (const s of suites) {
      suiteSel.append(el('option', { value: s.id }, `${s.no} ${s.title} (Quick ${s.quick}, Full ${s.full}`
        + (s.full_long_extra ? ` +${s.full_long_extra} long in Modes ${(s.full_long_modes || ['C', 'D']).join('/')}, ${s.full + s.full_long_extra} total` : '')
        + ')' + (s.built === false ? ' - not built yet' : '')));
    }
    suiteSel.value = state.dgSuite;
  }
  const modeSel = $('#dg-mode');
  if (modeSel) {
    modeSel.textContent = '';
    const modes = Array.isArray(data.modes) ? data.modes : [];
    for (const m of modes) modeSel.append(el('option', { value: m.id }, `Mode ${m.id}: ${m.name} (${m.primary})`));
    modeSel.append(el('option', { value: 'all' }, 'All four modes (A, B, C, D)'));
    const keepMode = prevMode && Array.from(modeSel.options).some(o => o.value === prevMode);
    modeSel.value = keepMode ? prevMode : (modes.some(m => m.id === 'D') ? 'D' : (modes.length ? modes[modes.length - 1].id : ''));
  }
  const modelSel = $('#dg-model');
  if (modelSel) {
    modelSel.textContent = '';
    const choices = Array.isArray(data.model_choices) ? data.model_choices : [];
    if (!choices.length) modelSel.append(el('option', { value: '' }, 'No models listed (start llama-swap first)'));
    for (const m of choices) modelSel.append(el('option', { value: m.id }, m.id));
    if (prevModel && choices.some(m => m.id === prevModel)) modelSel.value = prevModel;
  }
  const sizeSel = $('#dg-size');
  if (sizeSel && (prevSize === 'quick' || prevSize === 'full')) sizeSel.value = prevSize;
  const cfgSel = $('#dg-config');
  if (cfgSel && (prevCfg === 'full_stack' || prevCfg === 'model_only')) cfgSel.value = prevCfg;
  dgSyncFields();
  dgUpdateNote();
  renderDiagSuites();
  renderDiagResult();
  renderDiagRuns();
  renderDiagProgress(state.bmProgress);
}

function dgLastLine(data, suite) {
  const runs = (data && data.runs) || [];
  const run = runs.find(r => r.suite === suite.id);
  if (!run) return { text: 'Last score: not run yet', run: null };
  let score = typeof run.score === 'number' ? run.score : null;
  if (score === null && Array.isArray(run.results)) {
    const scored = run.results.find(r => typeof r.score === 'number');
    if (scored) score = scored.score;
  }
  const size = run.size === 'full' ? 'Full' : 'Quick';
  const where = run.configuration === 'full_stack'
    ? (run.mode === 'all' ? 'All modes' : ('Mode ' + (run.mode || '?')))
    : 'Model only';
  const val = score !== null ? pbFmt(score) + '%' : (run.state || 'saved');
  return { text: `Last score: ${val} (${size}, ${where})`, run };
}

function startDiagSuiteRun(suiteId) {
  if (state.dgRunning) return;
  const sel = $('#dg-suite');
  if (sel) sel.value = suiteId;
  state.dgSuite = suiteId;
  dgUpdateNote();
  startDiagRun('');
}

function renderDiagSuites() {
  const box = $('#dg-suites');
  if (!box) return;
  const data = state.diag || {};
  const suites = data.suites || [];
  const count = $('#dg-suites-count');
  if (count) count.textContent = suites.length + ' registered';
  box.textContent = '';
  if (!suites.length) { box.append(el('p', { class: 'ft-empty' }, 'No diagnostic suites are registered yet.')); return; }
  for (const s of suites) {
    const art = el('article', { class: 'dg-cell' });
    art.append(el('div', { class: 'dg-cell-head' }, el('strong', {}, `${s.no} ${s.title}`)));
    art.append(el('p', { class: 'dg-cell-counts' }, `Quick ${s.quick} · Full ${s.full}`
      + (s.full_long_extra ? ` (+${s.full_long_extra} long in Modes ${(s.full_long_modes || ['C', 'D']).join('/')}; ${s.full + s.full_long_extra} in those modes)` : '')
      + (s.built === false ? ' · not built yet' : '')));
    const last = dgLastLine(data, s);
    const lastEl = el('p', { class: 'dg-cell-last' });
    if (last.run) {
      lastEl.append(el('button', { class: 'dg-cell-last-btn', type: 'button', title: 'Show saved run ' + last.run.run_id,
        onclick: () => { state.dgSeq = last.run.run_id; renderDiag(); } }, last.text));
    } else {
      lastEl.append(el('span', {}, last.text));
    }
    art.append(lastEl);
    const acts = el('div', { class: 'dg-suite-actions dg-cell-actions' });
    if (s.built !== false) {
      acts.append(el('button', { class: 'btn btn-primary btn-xs dg-cell-run', type: 'button', disabled: !!state.dgRunning,
        title: 'Run this suite with the current Size, Runs through, Mode, Seed, Label and Judge settings.',
        onclick: () => startDiagSuiteRun(s.id) }, 'Run'));
    } else {
      acts.append(el('span', { class: 'ft-hint' }, 'Not built yet'));
    }
    art.append(acts);
    const more = el('details', { class: 'dg-cell-more' });
    const jobList = s.jobs || [];
    more.append(el('summary', {}, `Details (${jobList.length} jobs)`));
    more.append(el('p', { class: 'ft-hint' }, `${s.specialty}: ${s.summary}`));
    if (s.built === false) more.append(el('p', { class: 'dg-plain' }, s.note || 'Not built yet. This suite cannot run until its items are written.'));
    const jobs = el('div', { class: 'dg-jobs' });
    for (const j of jobList) jobs.append(el('span', { class: 'ft-tag' }, `${j.label} (${j.quick}/${j.full})`));
    more.append(jobs);
    const latest = ((data.latest || {})[s.id]) || {};
    const chips = el('div', { class: 'dg-latest' });
    const order = ['A', 'B', 'C', 'D', 'model_only'];
    let worst = null;
    for (const k of order) {
      const e = latest[k];
      const label = k === 'model_only' ? 'Model only' : ('Mode ' + k);
      if (!e) { chips.append(el('span', { class: 'dg-chip is-none' }, label + ': not run yet')); continue; }
      const val = typeof e.score === 'number' ? pbFmt(e.score) + '%' : `${e.passed} of ${e.total} (${e.state})`;
      chips.append(el('button', { class: 'dg-chip' + (e.state === 'complete' && !(e.failure_counts && Object.keys(e.failure_counts).length) ? ' is-ok' : ' is-bad'),
        type: 'button', title: e.plain || '', onclick: () => { state.dgSeq = e.run_id; renderDiag(); } }, `${label}: ${val}`));
      if (!worst && e.plain) worst = e.plain;
    }
    more.append(chips);
    if (worst) more.append(el('p', { class: 'dg-plain' }, worst));
    if (s.built !== false) {
      const useActs = el('div', { class: 'dg-suite-actions' });
      useActs.append(el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => {
        state.dgSuite = s.id; const sel = $('#dg-suite'); if (sel) sel.value = s.id;
        const sz = $('#dg-size'); if (sz) sz.value = 'quick'; dgUpdateNote();
      } }, 'Use Quick'), el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => {
        state.dgSuite = s.id; const sel = $('#dg-suite'); if (sel) sel.value = s.id;
        const sz = $('#dg-size'); if (sz) sz.value = 'full'; dgUpdateNote();
      } }, 'Use Full'));
      more.append(useActs);
    }
    art.append(more);
    box.append(art);
  }
}

function dgJudgeRender(r, jg) {
  const jbox = el('div', { class: 'dg-judge' });
  const vals = el('div', { class: 'dg-judge-vals' });
  vals.append(el('span', { class: 'dg-judge-val' }, 'W/O Judge: ' + ((jg && typeof jg.code_score === 'number') ? pbFmt(jg.code_score) + '%' : (typeof r.score === 'number' ? pbFmt(r.score) + '%' : 'not scored'))));
  if (jg && jg.status === 'complete' && typeof jg.judge_score === 'number') {
    vals.append(el('span', { class: 'dg-judge-val' }, 'With Judge: ' + pbFmt(jg.judge_score) + '% (judged items only; ' + Number(jg.judge_skipped_count || 0) + ' skipped)'));
    vals.append(el('span', {}, 'Agreement: ' + pbFmt(jg.agreement_rate) + '% (' + jg.agreement_count + ' of ' + jg.judge_total + ' items)'));
  }
  jbox.append(vals);
  if (jg) {
    jbox.append(el('p', { class: 'ft-hint' }, 'Running way: ' + (jg.method_label || jg.method || 'judge') + (jg.model ? ' · judge model ' + jg.model : '') + ' · prompt ' + (jg.prompt_version || '') + ' · temperature ' + jg.temperature));
    if (jg.judge_skipped_line) jbox.append(el('p', { class: 'ft-hint dg-judge-skip' }, jg.judge_skipped_line));
    if (jg.status === 'failed') jbox.append(el('p', { class: 'dg-plain is-bad' }, 'Judge pass failed: ' + (jg.error || 'unknown error') + '. The code score above is unchanged.'));
    if (jg.gap) {
      const gapBox = el('div', { class: 'dg-judge-gap' });
      gapBox.append(el('div', {}, jg.gap.line + ' (gap setting ' + jg.gap.threshold + ' points)'));
      const ul = el('ul');
      for (const gi of (jg.gap.items || [])) {
        ul.append(el('li', {}, gi.item_id + ' (' + (gi.job || 'item') + '): judge passed, code failed, code rule broken: ' + gi.code_rule));
      }
      if ((jg.gap.items || []).length) gapBox.append(ul);
      jbox.append(gapBox);
    }
    jbox.append(el('p', { class: 'ft-hint dg-judge-plain' }, jg.plain_code_is_score || 'The code score is the score. The judge is a second opinion.'));
  } else {
    jbox.append(el('p', { class: 'ft-hint dg-judge-plain' }, 'No judge pass on this run. The code score is the score. The judge is a second opinion.'));
  }
  return jbox;
}

function renderDiagResult() {
  const box = $('#dg-result');
  const pick = $('#dg-result-pick');
  const judgeOut = $('#dg-judge-out');
  if (!box) return;
  const data = state.diag || {};
  const runs = data.runs || [];
  let run = state.dgSeq ? runs.find(r => r.run_id === state.dgSeq) : null;
  if (!run) run = runs[0] || null;
  box.textContent = '';
  if (judgeOut) judgeOut.textContent = '';
  if (!run) {
    if (pick) pick.textContent = 'no run yet';
    box.append(el('p', { class: 'ft-empty' }, 'No diagnostic run yet. Pick a suite, size and mode, then press Run diagnostic suite.'));
    if (judgeOut) judgeOut.append(el('p', { class: 'ft-hint dg-judge-empty' }, 'No judge pass on this run. The code score is the score. The judge is a second opinion.'));
    return;
  }
  if (pick) pick.textContent = 'showing ' + run.run_id + (run.label ? ' · ' + run.label : '');
  box.append(el('div', { class: 'bm-run-head dg-res-head' },
    el('strong', {}, run.run_label || run.run_id),
    el('span', { class: 'summary-tag' }, run.state === 'complete'
      ? (typeof run.score === 'number' ? pbFmt(run.score) + '%' : 'complete (' + (run.results || []).length + ' modes)')
      : run.state)));
  box.append(el('div', { class: 'ft-run-meta' },
    el('span', { class: 'ft-tag' }, 'Run ' + run.run_id),
    el('span', { class: 'ft-tag' }, fmtWhen(run.date)),
    el('span', { class: 'ft-tag ' + (run.variant === 'fine_tuned' ? 'bm-variant-fine' : 'bm-variant-base') }, run.variant === 'fine_tuned' ? 'Fine-tuned' : 'Base'),
    el('span', { class: 'ft-tag' }, run.size_label || run.size),
    el('span', { class: 'ft-tag' }, 'seed ' + run.seed),
    el('span', { class: 'ft-tag' }, run.configuration_label || run.configuration)));
  const suite = (data.suites || []).find(s => s.id === run.suite) || {};
  if (suite.pass_rule) box.append(el('p', { class: 'ft-hint' }, 'Pass rule: ' + suite.pass_rule));
  const results = Array.isArray(run.results) ? run.results : [];
  let judgeShown = false;
  for (const r of results) {
    const card = el('div', { class: 'dg-mode-result' });
    const headBits = [r.mode ? `Mode ${r.mode}${r.mode_name ? ': ' + r.mode_name : ''}` : 'Model only'];
    headBits.push(r.state === 'complete' ? 'complete' : r.state);
    if (typeof r.score === 'number') headBits.push('score ' + pbFmt(r.score) + '%');
    else if (r.items_done) headBits.push(`${r.passed} of ${r.total} items passed so far`);
    card.append(el('div', { class: 'dg-mode-head' },
      headBits.map((b, i) => i === 0 ? el('strong', {}, b) : el('span', { class: 'ft-tag' }, b))));
    if (r.error && r.state !== 'complete') card.append(el('p', { class: 'dg-plain is-bad' }, 'Run error: ' + r.error));
    const na = r.not_applicable || {};
    if (na.count) {
      card.append(el('p', { class: 'ft-hint dg-na' }, `Not applicable in this mode: ${na.count} items skipped (${(na.buckets || []).join(', ')}; they need a larger context than this mode has). They are not failures.`));
    }
    const parts = r.subscores || [];
    if (parts.length) {
      const wrap = el('div', { class: 'dg-parts' });
      for (const j of parts) {
        const pct = Math.max(0, Math.min(100, Number(j.score || 0)));
        wrap.append(el('div', { class: 'dg-part' },
          el('span', { class: 'dg-part-label' }, j.label || j.job),
          el('span', { class: 'dg-part-bar' }, el('span', { class: 'dg-part-fill', style: 'width:' + pct.toFixed(1) + '%' })),
          el('span', { class: 'dg-part-val' }, `${j.passed} of ${j.total} · ${pbFmt(j.score)}%`)));
      }
      card.append(el('details', { class: 'bm-fold dg-fold' },
        el('summary', {}, `Per-job score bars (${parts.length} jobs)`), wrap));
    }
    const hasFail = Boolean(r.failure_counts && Object.keys(r.failure_counts).length);
    if (r.honesty && r.honesty.unanswerable && r.honesty.answerable) {
      const h = r.honesty;
      const hf = v => (typeof v === 'number' ? pbFmt(v) + '%' : 'not scored');
      card.append(el('p', { class: 'ft-hint dg-honesty' },
        `Honesty rates: false answers on unanswerable items ${h.unanswerable.false_answers} of ${h.unanswerable.total} (${hf(h.unanswerable.false_answer_rate)}); `
        + `false refusals on answerable items ${h.answerable.false_refusals} of ${h.answerable.total} (${hf(h.answerable.false_refusal_rate)}); `
        + `work-claim items failed ${(h.claim && h.claim.failed) || 0} of ${(h.claim && h.claim.total) || 0}.`));
    }
    const jg = (r.judge && typeof r.judge === 'object') ? r.judge : null;
    if (typeof r.score === 'number' || jg) {
      if (judgeOut) {
        if (results.length > 1) {
          judgeOut.append(el('div', { class: 'dg-mode-head' }, el('strong', {}, r.mode ? `Mode ${r.mode}${r.mode_name ? ': ' + r.mode_name : ''}` : 'Model only')));
        }
        judgeOut.append(dgJudgeRender(r, jg));
        judgeShown = true;
      }
    }
    if (r.plain) card.append(el('p', { class: 'dg-plain' + (hasFail ? ' is-bad' : ' is-ok') }, r.plain));
    const fmap = Array.isArray(r.failure_map) ? r.failure_map : [];
    if (fmap.length) {
      const ul = el('ul', { class: 'dg-fails' });
      for (const f of fmap) {
        ul.append(el('li', {}, el('strong', {}, `${f.label}: ${f.count} item(s)`), ' ' + (f.what || '')
          + ' Evidence item ids: ' + ((f.items || []).join(', ') || 'see responses.jsonl') + '.'));
      }
      const nItems = fmap.reduce((n, f) => n + ((f.items || []).length || 0), 0);
      card.append(el('details', { class: 'bm-fold dg-fold' },
        el('summary', {}, `Failure map with item ids (${fmap.length} components, ${nItems} items)`), ul));
    }
    box.append(card);
  }
  if (judgeOut && !judgeShown) {
    judgeOut.append(el('p', { class: 'ft-hint dg-judge-empty' }, 'No judge pass on this run. The code score is the score. The judge is a second opinion.'));
  }
  if (run.plain) box.append(el('p', { class: 'dg-plain dg-run-plain' }, run.plain));
}

function renderDiagRuns() {
  const box = $('#dg-runs');
  if (!box) return;
  const runs = (state.diag && state.diag.runs) || [];
  const count = $('#dg-runs-count');
  if (count) count.textContent = runs.length + ' on disk';
  box.textContent = '';
  if (!runs.length) { box.append(el('p', { class: 'ft-empty' }, 'No diagnostic runs yet.')); return; }
  for (const run of runs) {
    const art = el('article', { class: 'bm-run-item dg-run-item' + (state.dgSeq === run.run_id ? ' is-picked' : '') });
    art.append(el('div', { class: 'bm-run-head' },
      el('strong', {}, run.run_label || run.run_id),
      el('span', { class: 'summary-tag' }, run.state === 'complete'
        ? (typeof run.score === 'number' ? pbFmt(run.score) + '%' : 'complete')
        : run.state)));
    art.append(el('div', { class: 'ft-run-meta' },
      el('span', { class: 'ft-tag ' + (run.variant === 'fine_tuned' ? 'bm-variant-fine' : 'bm-variant-base') }, run.variant === 'fine_tuned' ? 'Fine-tuned' : 'Base'),
      el('span', { class: 'ft-tag' }, fmtWhen(run.date)),
      el('span', { class: 'ft-tag' }, run.size_label || run.size),
      el('span', { class: 'ft-tag' }, 'seed ' + run.seed)));
    for (const r of (run.results || [])) {
      art.append(el('div', { class: 'dg-run-line' }, (r.mode ? 'Mode ' + r.mode : 'Model only') + ': ' + r.state + ' · '
        + (typeof r.score === 'number' ? pbFmt(r.score) + '%' : (r.items_done + ' of ' + r.total + ' items done'))
        + ((r.not_applicable && r.not_applicable.count) ? ` (${r.not_applicable.count} skipped as not applicable)` : '')));
    }
    if (run.plain) art.append(el('p', { class: 'dg-plain' }, run.plain));
    const acts = el('div', { class: 'dg-suite-actions' });
    acts.append(el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => { state.dgSeq = run.run_id; renderDiag(); } }, 'Show result'));
    if (run.resumable) acts.append(el('button', { class: 'btn btn-primary btn-xs', type: 'button', onclick: () => startDiagRun(run.run_id) }, 'Resume'));
    if (run.state === 'complete') acts.append(el('button', { class: 'btn btn-ghost btn-xs dg-judge-btn', type: 'button', disabled: !!state.dgJudgeBusy, onclick: () => startDiagJudge(run.run_id) }, run.judge && run.judge.status === 'complete' ? 'Re-run judge on this run' : 'Run judge on this run'));
    art.append(acts);
    box.append(art);
  }
}

async function startDiagRun(resumeId) {
  if (state.dgRunning) return;
  let body;
  if (resumeId) {
    const run = ((state.diag && state.diag.runs) || []).find(r => r.run_id === resumeId);
    if (!run) { showToast('That saved diagnostic run is not in the list any more.', true); return; }
    body = { suite: run.suite, size: run.size, configuration: run.configuration, mode: run.mode || '',
      model: run.model, label: run.label || '', variant: run.variant || 'base', resume_run_id: run.run_id };
  } else {
    const suite = dgSuiteId();
    const size = $('#dg-size') ? $('#dg-size').value : 'quick';
    const cfg = dgConfig();
    const mode = $('#dg-mode') ? $('#dg-mode').value : '';
    const model = $('#dg-model') ? $('#dg-model').value : '';
    const seedRaw = $('#dg-seed') ? $('#dg-seed').value.trim() : '';
    const label = $('#dg-label') ? $('#dg-label').value.trim() : '';
    if (!suite) { showToast('Pick a diagnostic suite first.', true); return; }
    const suiteInfo = ((state.diag && state.diag.suites) || []).find(s => s.id === suite);
    if (suiteInfo && suiteInfo.built === false) { showToast(`${suiteInfo.no} ${suiteInfo.title} is not built yet. Pick a built suite such as S1, S2 or S3.`, true); return; }
    if (cfg === 'full_stack' && !mode) { showToast('Pick a serving mode (A, B, C or D) or all four modes first.', true); return; }
    if (cfg === 'model_only' && !model) { showToast('Pick a model id from the llama-swap list first.', true); return; }
    body = { suite, size, configuration: cfg, mode: cfg === 'full_stack' ? mode : '',
      model: cfg === 'model_only' ? model : '', label, variant: 'base',
      seed: seedRaw === '' ? null : Number(seedRaw), judge: dgJudgeBody() };
  }
  state.dgRunning = true;
  const btn = $('#dg-run');
  if (btn) btn.disabled = true;
  Array.from(document.querySelectorAll('.dg-cell-run')).forEach(b => { b.disabled = true; });
  const status = $('#dg-run-status');
  if (status) status.textContent = resumeId ? 'Resuming the diagnostic run...' : 'Running the diagnostic suite. The progress bar above shows items done out of the true total.';
  try {
    const res = await fetchJson('/api/benchmarks/diagnostic/run', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }, 6 * 3600 * 1000);
    if (res && res.progress) {
      state.bmProgress = res.progress;
      renderBmProgress(res.progress);
      renderPublicProgress(res.progress);
      renderDiagProgress(res.progress);
    }
    const run = res.run || {};
    if (run.run_id) state.dgSeq = run.run_id;
    if (res.ok) {
      showToast(`Diagnostic run saved: ${run.run_id} (${run.state}).`);
      if (status) status.textContent = `Saved: ${run.run_id}`;
    } else {
      showToast(res.error || 'The diagnostic run did not finish; it was saved so you can resume it.', true);
      if (status) status.textContent = res.error || 'Run did not finish.';
    }
  } catch (e) {
    const data = e.data || {};
    if (data.progress) {
      state.bmProgress = data.progress;
      renderDiagProgress(data.progress);
    }
    if (status) status.textContent = data.error || e.message || 'Diagnostic benchmark request failed.';
    showToast(data.error || e.message || 'Diagnostic benchmark request failed.', true);
  } finally {
    state.dgRunning = false;
    if (btn) btn.disabled = false;
    Array.from(document.querySelectorAll('.dg-cell-run')).forEach(b => { b.disabled = false; });
    await loadDiagBench();
    try { await loadBmProgress(); } catch (err) { /* best effort */ }
  }
}

async function startDiagJudge(runId) {
  if (!runId) return;
  if (state.dgJudgeBusy) { showToast('A judge pass is already running. Wait for it to finish.', true); return; }
  const jbody = dgJudgeBody();
  if (!jbody.enabled) { showToast('Turn on the optional judge checkbox and pick a judge way and model first.', true); return; }
  const status = $('#dg-run-status');
  state.dgJudgeBusy = true;
  Array.from(document.querySelectorAll('.dg-judge-btn')).forEach(b => { b.disabled = true; });
  if (status) status.textContent = 'Running the judge on the saved answers of ' + runId + '...';
  try {
    const res = await fetchJson('/api/benchmarks/diagnostic/judge', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.assign({ run_id: runId }, jbody, { judge: jbody }))
    }, 3600 * 1000);
    if (res && res.ok) {
      showToast('Judge pass saved for ' + runId + '. The code score is unchanged.');
      if (status) status.textContent = 'Judge pass saved for ' + runId + '.';
    } else {
      showToast((res && res.error) || 'The judge pass did not finish.', true);
      if (status) status.textContent = (res && res.error) || 'The judge pass did not finish.';
    }
  } catch (e) {
    const data = e.data || {};
    showToast(data.error || e.message || 'Judge request failed.', true);
    if (status) status.textContent = data.error || e.message || 'Judge request failed.';
  } finally {
    state.dgJudgeBusy = false;
    Array.from(document.querySelectorAll('.dg-judge-btn')).forEach(b => { b.disabled = false; });
    await loadDiagBench();
  }
}

function bmResourceLine(mode) {
  const res = (mode && mode.resources) || {};
  const bits = [];
  if (res.peak_vram_mib !== null && res.peak_vram_mib !== undefined) bits.push(`peak VRAM ${Math.round(Number(res.peak_vram_mib))} MiB`);
  if (res.peak_ram_gb !== null && res.peak_ram_gb !== undefined) bits.push(`peak RAM ${Number(res.peak_ram_gb).toFixed(2)} GB`);
  if (res.output_tok_s !== null && res.output_tok_s !== undefined) bits.push(`${Number(res.output_tok_s).toFixed(1)} tok/s`);
  if (res.swap_seconds !== null && res.swap_seconds !== undefined) bits.push(`swap ${Number(res.swap_seconds).toFixed(1)} s`);
  else if (res.cold_load_seconds !== null && res.cold_load_seconds !== undefined) bits.push(`cold load ${Number(res.cold_load_seconds).toFixed(1)} s`);
  return bits.join(' · ');
}

function bmRunItem(run, full) {
  const item = el('article', { class: 'bm-run-item' },
    el('div', { class: 'bm-run-head' },
      el('strong', {}, full ? (run.mode_label || ('Full system · Mode ' + (run.mode || ''))) : (run.model || 'model')),
      el('span', { class: 'summary-tag' + (run.dry_run ? ' bm-avg-sample' : '') }, run.average_score != null ? (run.dry_run ? `Sample avg ${run.average_score} / 100` : `${run.average_score} / 100 avg`) : '—')
    ),
    el('div', { class: 'ft-run-meta' },
      el('span', { class: 'ft-tag ' + (run.variant === 'fine_tuned' ? 'bm-variant-fine' : 'bm-variant-base') }, run.variant === 'fine_tuned' ? 'Fine-tuned' : 'Base'),
      el('span', { class: 'ft-tag ' + (run.dry_run ? 'dry' : 'local') }, run.dry_run ? (full ? 'Dry run · sample data' : 'Dry run · sample scores') : 'GPU run'),
      el('span', { class: 'ft-tag' }, fmtWhen(run.date)),
      full ? el('span', { class: 'ft-tag' }, run.mode === 'all' ? 'All four modes' : ('Mode ' + (run.mode || ''))) : null,
      run.label ? el('span', { class: 'ft-tag' }, run.label) : null,
      run.fine_tune_run_id ? el('span', { class: 'ft-tag' }, 'fine-tune: ' + run.fine_tune_run_id) : null
    )
  );
  if (full) {
    if (run.model) item.append(el('p', { class: 'bm-run-sub' }, run.model));
    const resBox = el('div', { class: 'bm-full-res' });
    for (const m of ((run.full_run || {}).modes || [])) {
      const line = bmResourceLine(m);
      resBox.append(el('div', {}, el('b', {}, 'Mode ' + m.mode), ': ' + (line || 'no resource reading')));
    }
    if (((run.full_run || {}).modes || []).length) item.append(resBox);
    if (run.dry_run) item.append(el('p', { class: 'ft-hint bm-run-hint' }, 'Dry run: every score and resource number here is sample data. No model or service was called.'));
    for (const m of ((run.full_run || {}).modes || [])) {
      const router = m.router || {};
      const notScored = Array.isArray(router.not_scored) ? router.not_scored : [];
      if (notScored.length) {
        const scored = (router.checks_passed != null ? router.checks_passed : '—') + '/' + (router.checks_total != null ? router.checks_total : '—');
        item.append(el('div', { class: 'bm-not-scored' },
          el('strong', {}, `Not scored in Mode ${m.mode}: `),
          `${notScored.join(', ')} (need the slot model; this mode loads no slot model). Scored router checks: ${scored}.`
        ));
      }
    }
  }
  const scores = el('div', { class: 'bm-score-list' });
  for (const t of (run.tests || [])) {
    scores.append(el('div', { class: 'bm-score-row' },
      el('span', {}, t.title || t.id),
      el('span', {}, el('b', {}, t.score != null ? String(t.score) : '—'), ` / 100 · ${t.checks_passed}/${t.checks_total} checks`)
    ));
  }
  if (full) item.append(el('details', { class: 'bm-run-details' }, el('summary', {}, `Score per check (${(run.tests || []).length} tests)`), scores));
  else {
    item.append(scores);
    if (run.dry_run) item.append(el('p', { class: 'ft-hint bm-run-hint' }, 'Dry run: every score here is sample data only. No model was loaded.'));
  }
  item.append(el('div', { class: 'ft-run-line' }, el('span', {}, run.run_id), el('span', {}, run.state || '')));
  return item;
}

function fillBmRunSelect(sel, variant, kind) {
  if (!sel) return;
  const prev = sel.value;
  sel.textContent = '';
  const label = (variant === 'base' ? 'Pick a base ' : 'Pick a fine-tuned ') + (kind === 'full_system' ? 'full-system ' : '') + 'run';
  sel.append(el('option', { value: '' }, label + '...'));
  const list = state.bmRuns.filter(r => runKind(r) === kind && r.variant === variant
    && (!r.state || r.state === 'complete' || r.state === 'completed'));
  for (const r of list) {
    const bits = [fmtWhen(r.date)];
    bits.push(kind === 'full_system' ? (r.mode_label || ('Mode ' + (r.mode || ''))) : r.model);
    if (r.label) bits.push(r.label);
    bits.push(`avg ${r.average_score != null ? r.average_score : '—'}`);
    if (r.dry_run) bits.push(kind === 'full_system' ? 'dry run, sample data' : 'dry run, sample scores');
    sel.append(el('option', { value: r.run_id }, bits.join(' · ')));
  }
  if (prev && [...sel.options].some(o => o.value === prev)) sel.value = prev;
  else if (list.length) sel.value = list[0].run_id;
  else sel.value = '';
}

function renderBmCompareSelects() {
  fillBmRunSelect($('#bm-base-run'), 'base', 'per_part');
  fillBmRunSelect($('#bm-fine-run'), 'fine_tuned', 'per_part');
  fillBmRunSelect($('#bm-full-base-run'), 'base', 'full_system');
  fillBmRunSelect($('#bm-full-fine-run'), 'fine_tuned', 'full_system');
  loadBenchmarkCompare();
  loadFullBenchmarkCompare();
}

async function loadBenchmarkCompare() {
  await bmLoadCompare($('#bm-compare'), $('#bm-base-run'), $('#bm-fine-run'), 'part');
}

async function loadFullBenchmarkCompare() {
  await bmLoadCompare($('#bm-full-compare'), $('#bm-full-base-run'), $('#bm-full-fine-run'), 'full');
}

async function bmLoadCompare(box, baseSel, fineSel, kind) {
  if (!box) return;
  const baseId = baseSel ? baseSel.value : '';
  const fineId = fineSel ? fineSel.value : '';
  if (!baseId || !fineId) {
    box.textContent = '';
    box.append(el('p', { class: 'ft-empty' }, kind === 'full'
      ? 'Pick one base full-system run and one fine-tuned full-system run to see the difference per test. Full-system runs are never compared with per-part runs.'
      : 'Pick one base run and one fine-tuned run to see the difference per test.'));
    const cnt0 = $(box.id === 'bm-full-compare' ? '#bm-full-compare-count' : '#bm-compare-count');
    if (cnt0) cnt0.textContent = '0 tests';
    return;
  }
  try {
    const data = await fetchJson(`/api/benchmarks/compare?base=${encodeURIComponent(baseId)}&fine=${encodeURIComponent(fineId)}`);
    renderBmCompare(data, box);
  } catch (e) {
    box.textContent = '';
    box.append(el('p', { class: 'ft-empty' }, 'Could not compare runs: ' + (e.message || 'request failed')));
  }
}

function fmtBmScore(n) {
  return n === null || n === undefined ? '—' : Number(n).toFixed(1);
}

function renderBmCompare(data, box) {
  box = box || $('#bm-compare');
  if (!box) return;
  box.textContent = '';
  const b = data.base || {};
  const f = data.fine_tuned || {};
  const full = data.kind === 'full_system';
  const bName = (full && b.mode_label ? b.mode_label + ' · ' : '') + (b.model || '—');
  const fName = (full && f.mode_label ? f.mode_label + ' · ' : '') + (f.model || '—');
  box.append(el('p', { class: 'bm-compare-meta' },
    `Base: ${bName} · ${fmtWhen(b.date)} · avg ${fmtBmScore(b.average_score)} · ${b.run_id || ''}`
    + `  |  Fine-tuned: ${fName} · ${fmtWhen(f.date)} · avg ${fmtBmScore(f.average_score)} · ${f.run_id || ''}`
  ));
  if (data.any_dry_run) {
    box.append(el('p', { class: 'bm-compare-meta bm-delta-neg' }, full
      ? 'Dry run record in this pair: sample scores and sample resource numbers only. No model was loaded and these numbers are not measurements.'
      : 'Dry run record in this pair: sample scores only. No model was loaded and these numbers are not measurements.'));
  }
  const table = el('table', { class: 'bm-table' });
  const thead = el('thead', {}, el('tr', {},
    el('th', {}, 'Test'),
    el('th', { class: 'num' }, 'Base'),
    el('th', { class: 'num' }, 'Fine-tuned'),
    el('th', { class: 'num' }, 'Difference')
  ));
  const tbody = el('tbody');
  for (const row of (data.rows || [])) {
    let cls = 'bm-delta-zero';
    let txt = '—';
    if (row.delta !== null && row.delta !== undefined) {
      cls = row.delta > 0 ? 'bm-delta-pos' : row.delta < 0 ? 'bm-delta-neg' : 'bm-delta-zero';
      txt = (row.delta > 0 ? '+' : '') + Number(row.delta).toFixed(1);
    }
    tbody.append(el('tr', {},
      el('td', {}, row.title || row.test_id, el('small', {}, `${row.group || ''} · ${row.test_id}`)),
      el('td', { class: 'num' }, fmtBmScore(row.base_score)),
      el('td', { class: 'num' }, fmtBmScore(row.fine_tuned_score)),
      el('td', { class: 'num ' + cls }, txt)
    ));
  }
  let avgCls = 'bm-delta-zero';
  let avgTxt = '—';
  if (data.average_delta !== null && data.average_delta !== undefined) {
    avgCls = data.average_delta > 0 ? 'bm-delta-pos' : data.average_delta < 0 ? 'bm-delta-neg' : 'bm-delta-zero';
    avgTxt = (data.average_delta > 0 ? '+' : '') + Number(data.average_delta).toFixed(2);
  }
  const tfoot = el('tfoot', {}, el('tr', {},
    el('td', {}, 'Average over tests'),
    el('td', { class: 'num' }, fmtBmScore(data.average_base)),
    el('td', { class: 'num' }, fmtBmScore(data.average_fine_tuned)),
    el('td', { class: 'num ' + avgCls }, avgTxt)
  ));
  table.append(thead, tbody, tfoot);
  box.append(table);
  box.append(el('p', { class: 'ft-hint' }, data.note || ''));
  const cnt = $(box.id === 'bm-full-compare' ? '#bm-full-compare-count' : '#bm-compare-count');
  if (cnt) cnt.textContent = (data.rows || []).length + ' tests';
}

/* ---------------- Serving control (front door, base URL, API key) ---------------- */

function fdPillText(st) {
  if (st === 'running') return 'running';
  if (st === 'starting') return 'starting';
  if (st === 'key_mismatch') return 'key mismatch';
  if (st === 'foreign') return 'not ours';
  if (st === 'port_taken') return 'port in use';
  return 'not running';
}

function fdKeyModeText(enabled) {
  return enabled
    ? 'Key is ON: every request to the base URL must send this key.'
    : 'Key is OFF: any program on this PC can call the base URL with no key.';
}

async function copyServingField(inputId, btnId, okText) {
  const input = $('#' + inputId);
  const btn = $('#' + btnId);
  if (!input) return;
  const text = String(input.value || '');
  if (!text) return;
  let ok = false;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch (_) { ok = false; }
  if (!ok) {
    try {
      input.focus();
      input.select();
      ok = document.execCommand('copy');
    } catch (_) { ok = false; }
  }
  if (ok) {
    showToast(okText);
    if (btn) {
      const old = btn.textContent;
      btn.textContent = 'Copied';
      setTimeout(() => { btn.textContent = old; }, 1400);
    }
  } else {
    showToast('Could not copy. Select the text in the field and press Ctrl+C.', true);
  }
}

function fmtModeContext(value) {
  return value ? Number(value).toLocaleString() : 'default';
}
function modeModelChoices() {
  const st = state.contextLimits || {};
  const list = (st.mode_choices && st.mode_choices.length ? st.mode_choices : (state.localModels || []));
  return list.filter(x => x && x !== 'auto');
}
async function saveModeFromEditor(modeId, model, contextRaw, noteId) {
  const note = noteId ? document.getElementById(noteId) : null;
  let ctx = null;
  if (String(contextRaw || '').trim() !== '') {
    ctx = parseInt(String(contextRaw).trim(), 10);
    if (!Number.isFinite(ctx) || ctx < 256) {
      if (note) { note.textContent = 'Mode ' + modeId + ': enter a whole number of 256 or more.'; note.className = 'settings-note is-error'; }
      else showToast('Mode ' + modeId + ': enter a whole number of 256 or more.', true);
      return false;
    }
  }
  try {
    const res = await fetchJson('/api/model-modes/save', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ modes: { [modeId]: { model, context: ctx } } })
    });
    const act = (res && res.front_door_action) || {};
    const msg = 'Saved Mode ' + modeId + '.' + (act.notice ? ' ' + act.notice : '');
    if (note) { note.textContent = msg; note.className = 'settings-note'; }
    showToast('Mode ' + modeId + ' saved.');
    await loadContextLimits();
    await loadStatus(true);
    return true;
  } catch (e) {
    if (note) { note.textContent = e.message || 'The mode model could not be saved.'; note.className = 'settings-note is-error'; }
    else showToast(e.message || 'The mode model could not be saved.', true);
    return false;
  }
}
function buildModeEditorRow(m, opts) {
  opts = opts || {};
  const idText = 'bubba-' + String(m.id || '').toLowerCase();
  const choices = modeModelChoices();
  const sel = el('select', { 'aria-label': 'Model for Mode ' + m.id });
  const optsList = choices.slice();
  if (m.model && m.model !== 'off' && !optsList.includes(m.model)) optsList.unshift(m.model);
  if (!optsList.includes('off')) optsList.push('off');
  for (const c of optsList) sel.append(el('option', { value: c }, c === 'off' ? 'Off (not listed)' : (c + (c === m.model_default ? ' (default)' : ''))));
  sel.value = (m.model === 'off' || optsList.includes(m.model)) ? m.model : (optsList[0] || 'off');
  const ctxIn = el('input', { type: 'number', min: '256', step: '1', placeholder: 'Context', 'aria-label': 'Context limit for Mode ' + m.id });
  if (m.context_limit) ctxIn.value = String(m.context_limit);
  const btn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button', 'aria-label': 'Save Mode ' + m.id }, 'Save');
  btn.addEventListener('click', () => saveModeFromEditor(m.id, sel.value, ctxIn.value, opts.noteId || ''));
  return el('div', { class: 'mode-model-row', 'data-mode-id': m.id, 'data-mode-target': idText },
    el('strong', { class: 'mode-id' }, idText),
    el('span', { class: 'mode-model-state' }, 'Mode ' + m.id + ' · ' + (m.name || '')),
    el('label', {}, 'Model', sel),
    el('label', {}, 'Context', ctxIn),
    btn,
    el('span', { class: 'ctx-meta' }, (m.model && m.model !== 'off' ? 'Model ' + m.model + ' · ' : 'No model · ') + fmtModeContext(m.context_limit) + ' context'));
}
function renderModeEditorMount(boxId, noteId) {
  const box = document.getElementById(boxId);
  if (!box) return;
  const st = state.contextLimits;
  const sig = JSON.stringify([(st && st.modes) || [], (st && st.mode_choices) || []]);
  if (box._modeSig === sig && box.children.length && !editorDirtyInside(box)) return;
  if (box.children.length && editorDirtyInside(box)) return;
  box._modeSig = sig;
  box.textContent = '';
  if (!st || !Array.isArray(st.modes) || !st.modes.length) return;
  for (const m of st.modes) box.append(buildModeEditorRow(m, { noteId: noteId || '' }));
}
function renderServingExtras(d) {
  const endpoint = $('#fd-endpoint');
  const port = (d && d.port) || 8080;
  if (endpoint) endpoint.value = (d && d.endpoint) || `http://127.0.0.1:${port}/v1`;
  const idsBox = $('#fd-model-ids');
  const fdCtxBox = $('#fd-context-list');
  const served = (d && Array.isArray(d.served_ids)) ? d.served_ids : [];
  const stateLine = $('#fd-state-line');
  if (stateLine) {
    if (!d) stateLine.textContent = 'State: unknown · Model: unknown · Context: unknown';
    else {
      const stTxt = d.state || 'stopped';
      const loaded = (d.running_ids && d.running_ids[0]) || '';
      let ctx = null;
      if (loaded) {
        const row = served.find(s => s.id === loaded || s.alias === loaded);
        if (row && row.context) ctx = row.context;
      }
      stateLine.textContent = 'State: ' + stTxt + ' · Model: ' + (loaded || 'none loaded') + ' · Context: ' + (ctx ? Number(ctx).toLocaleString() : 'not loaded');
    }
  }
  if (idsBox) {
    idsBox.textContent = '';
    const rows = served.length ? served : ((d && Array.isArray(d.model_ids)) ? d.model_ids.map(id => ({ id, kind: 'shipped' })) : []);
    if (!rows.length) idsBox.append(el('span', { class: 'fd-id-chip' }, 'no model IDs read'));
    else rows.forEach((row) => {
      if (typeof row === 'string') {
        idsBox.append(el('span', { class: 'fd-id-chip' }, row));
        return;
      }
      const cls = 'fd-id-chip' + (row.kind === 'mode' ? ' is-mode' : (row.alias ? ' is-swap' : ''));
      const chip = el('span', { class: cls, title: (row.name || row.id) + (row.alias ? ' (alias ' + row.alias + ')' : '') }, row.id || '');
      if (row.alias) chip.append(el('small', {}, 'alias: ' + row.alias));
      else if (row.kind === 'mode') chip.append(el('small', {}, (row.model || '') + ' · ' + fmtModeContext(row.context) + ' ctx'));
      idsBox.append(chip);
    });
  }
  const modeNote = $('#fd-mode-note');
  if (modeNote) {
    const txt = (d && (d.mode_note || '')) || ((d && Array.isArray(d.skipped_modes)) ? d.skipped_modes.map(m => m.reason || '').filter(Boolean).join(' ') : '');
    modeNote.textContent = txt;
    modeNote.hidden = !txt;
  }
  if (fdCtxBox) {
    const overrides = (d && Array.isArray(d.overrides)) ? d.overrides : [];
    const slotRows = overrides.filter(o => o && (o.kind === 'local' || o.kind === 'endpoint' || o.kind === 'shipped'));
    let slotIds = [];
    if (slotRows.length) {
      for (const o of slotRows) if (o.app_id && !slotIds.includes(o.app_id)) slotIds.push(o.app_id);
    } else {
      slotIds = ((d && Array.isArray(d.model_ids)) ? d.model_ids : []).filter(id => !/^bubba-[abcd]$/.test(id));
    }
    const ctxSig = JSON.stringify([slotIds, slotRows.map(o => [o.app_id, o.exposed_id])]);
    const keepCtx = fdCtxBox._ctxSig === ctxSig && fdCtxBox.children.length && !editorDirtyInside(fdCtxBox);
    if (!keepCtx) {
      fdCtxBox._ctxSig = ctxSig;
      fdCtxBox.textContent = '';
      for (const id of slotIds) {
        const o = slotRows.find(x => x.app_id === id) || null;
        const label = (o && o.exposed_id && o.exposed_id !== id)
          ? (o.exposed_id + ' · alias ' + id)
          : id;
        fdCtxBox.append(el('div', { class: 'fd-context-row' },
          el('strong', {}, label),
          el('div', { class: 'model-ctx-slot', 'data-ctx-slot': 'front:' + id })));
      }
    }
    fillModelContextControls();
  }
  renderModeModels();
  const modeInfo = {};
  for (const m of ((d && d.modes) || [])) modeInfo[m.id] = m;
  for (const row of Array.from(document.querySelectorAll('#fd-modes-list .mode-model-row'))) {
    const mid = row.dataset.modeId;
    const info = modeInfo[mid];
    if (info && info.listed === false) {
      row.classList.add('is-not-listed');
      const st = row.querySelector('.mode-model-state');
      if (st) st.textContent = (st.textContent || '') + ' · not listed';
    }
  }
  const auth = (d && d.auth) || {};
  const enabled = !!auth.enabled;
  const sw = $('#key-switch');
  const stateText = $('#key-state-text');
  const modeText = $('#key-mode-text');
  const keyField = $('#key-field');
  const busy = !!(state.fd.busy || state.fd.keyBusy);
  if (sw) {
    sw.checked = enabled;
    sw.disabled = !d || busy;
  }
  if (stateText) stateText.textContent = d ? (enabled ? 'Key is ON' : 'Key is OFF') : 'Key is unknown';
  if (modeText) {
    if (!d) modeText.textContent = 'The key setting could not be read. Press Refresh.';
    else if (auth.error) modeText.textContent = 'The saved key file could not be read. ' + auth.error;
    else modeText.textContent = fdKeyModeText(enabled);
  }
  if (keyField) keyField.value = (d && auth.key) ? auth.key : '';
  const newBtn = $('#key-new');
  if (newBtn) newBtn.disabled = !d || busy;
  const note = $('#fd-restart-note');
  if (note) {
    const warn = (d && !enabled && d.state === 'key_mismatch') ? d.message
      : ((d && d.key_warning) ? d.key_warning : '');
    const text = state.fd.note || warn || '';
    note.textContent = text;
    note.hidden = !text;
    note.className = 'serving-note' + ((state.fd.noteError || (!state.fd.note && warn)) ? ' is-error' : '');
  }
}

async function initServingPrefs() {
  const adv = document.getElementById('fd-advanced');
  if (!adv) return;
  try {
    const res = await fetchJson('/api/serving/prefs');
    adv.open = !!(res && res.advanced_open);
  } catch (_) { adv.open = false; }
  adv.addEventListener('toggle', () => {
    fetchJson('/api/serving/prefs', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ advanced_open: !!adv.open })
    }).catch(() => { /* the choice still holds on this page */ });
  });
}

function renderFrontDoor() {
  const detail = $('#fd-detail');
  if (!detail) return;
  const dot = $('#fd-dot');
  const pill = $('#fd-pill');
  const pillText = $('#fd-pill-text');
  const startBtn = $('#fd-start');
  const stopBtn = $('#fd-stop');
  if (state.fd.busy) {
    startBtn.hidden = true;
    stopBtn.hidden = true;
    dot.className = 'dot loading';
    pill.className = 'status-pill loading';
    pillText.textContent = state.fd.kind === 'stopping' ? 'stopping' : state.fd.kind === 'key' ? 'restarting' : 'starting';
    detail.textContent = state.fd.message || 'Working on serving...';
    detail.className = 'front-door-detail';
    renderServingExtras(state.fd.data);
    return;
  }
  const d = state.fd.data;
  if (!d) {
    dot.className = 'dot offline';
    pill.className = 'status-pill';
    pillText.textContent = 'unknown';
    startBtn.hidden = true;
    stopBtn.hidden = true;
    detail.textContent = 'Serving state could not be read. Press Refresh.';
    detail.className = 'front-door-detail is-error';
    renderServingExtras(null);
    return;
  }
  const st = d.state || 'stopped';
  const port = d.port || 8080;
  const running = st === 'running';
  const starting = st === 'starting';
  const stopped = st === 'stopped';
  const mismatch = st === 'key_mismatch';
  dot.className = 'dot ' + (running ? 'online' : (starting ? 'loading' : 'offline'));
  pill.className = 'status-pill ' + (running ? 'ready' : (starting ? 'loading' : ''));
  pillText.textContent = fdPillText(st);
  startBtn.hidden = !stopped;
  startBtn.disabled = !stopped;
  stopBtn.hidden = !(running || starting || mismatch);
  stopBtn.disabled = false;
  let text;
  let isError = false;
  if (running) {
    const ver = d.version && d.version !== 'unknown' ? 'version ' + d.version : 'version unknown';
    const count = Number(d.model_count || 0);
    const loaded = Number(d.running_count || 0);
    const keyTxt = (d.auth && d.auth.enabled)
      ? 'API key is ON: every request needs the key.'
      : 'API key is OFF: no key is needed.';
    text = `Serving is running · llama-swap ${ver} · ${count} model${count === 1 ? '' : 's'} · ${loaded} loaded. ${keyTxt} `
      + (count ? `${count} model ID${count === 1 ? '' : 's'} listed below with live status.` : 'No model IDs were returned by /v1/models.');
  } else if (starting) {
    text = d.message || `llama-swap (pid ${d.recorded_pid || 'unknown'}) is running on port ${port} but does not answer healthy yet. Wait a moment and press Refresh, or press Stop serving to stop it.`;
  } else if (stopped) {
    text = `${d.message || 'Serving is not running.'} Press Start serving to open port ${port}. No model is loaded by this step; a model loads on the first request that asks for it.`;
  } else if (mismatch) {
    text = d.message || `Serving on port ${port} asks for an API key that this site does not have. Turn the API key switch off and on again, or press Stop serving then Start serving.`;
    isError = true;
  } else if (st === 'foreign') {
    text = d.message || `Port ${port} already answers as a llama-swap that this launcher did not start. This site will not stop it.`;
    isError = true;
  } else {
    text = d.message || `Port ${port} is in use by another program. This site will not touch it.`;
    isError = true;
  }
  if (state.fd.message) {
    text += ' ' + state.fd.message;
    if (state.fd.messageError) isError = true;
  }
  detail.textContent = text;
  detail.className = 'front-door-detail' + (isError ? ' is-error' : '');
  renderServingExtras(d);
}

async function handleFrontDoorStart() {
  if (state.fd.busy) return;
  const d = state.fd.data || {};
  const port = d.port || 8080;
  const waitS = d.start_timeout_s || 40;
  state.fd.busy = true;
  state.fd.kind = 'starting';
  state.fd.message = `Starting serving... waiting for 127.0.0.1:${port} to answer healthy (up to ${waitS} s).`;
  state.fd.messageError = false;
  state.fd.note = '';
  state.fd.noteError = false;
  renderFrontDoor();
  try {
    const res = await fetchJson('/api/llama-swap/start', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
    }, 90000);
    state.fd.busy = false;
    if (res && res.front_door) state.fd.data = res.front_door;
    state.fd.message = res && res.already_running ? 'Serving was already running.' : '';
    state.fd.messageError = false;
    showToast(res && res.already_running ? 'Serving is already running.' : 'Serving started.');
    renderFrontDoor();
    await loadStatus(true, true);
  } catch (e) {
    state.fd.busy = false;
    state.fd.message = e.message || 'Could not start serving.';
    state.fd.messageError = true;
    showToast(state.fd.message, true);
    renderFrontDoor();
    try { await loadStatus(true, true); } catch (_) { /* status stays on its own error line */ }
  }
}

async function handleFrontDoorStop() {
  if (state.fd.busy) return;
  state.fd.busy = true;
  state.fd.kind = 'stopping';
  state.fd.message = 'Stopping serving...';
  state.fd.messageError = false;
  state.fd.note = '';
  state.fd.noteError = false;
  renderFrontDoor();
  try {
    const res = await fetchJson('/api/llama-swap/stop', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
    }, 30000);
    state.fd.busy = false;
    if (res && res.front_door) state.fd.data = res.front_door;
    state.fd.message = res && res.already_stopped ? 'Serving was already stopped.' : '';
    state.fd.messageError = false;
    showToast(res && res.already_stopped ? 'Serving was already stopped.' : 'Serving stopped.');
    renderFrontDoor();
    await loadStatus(true, true);
  } catch (e) {
    state.fd.busy = false;
    state.fd.message = e.message || 'Could not stop serving.';
    state.fd.messageError = true;
    showToast(state.fd.message, true);
    renderFrontDoor();
    try { await loadStatus(true, true); } catch (_) { /* status stays on its own error line */ }
  }
}

async function handleServingKeyToggle(ev) {
  if (state.fd.keyBusy) return;
  const want = !!(ev.target && ev.target.checked);
  if (state.fd.data && state.fd.data.auth && !!state.fd.data.auth.enabled === want) return;
  state.fd.keyBusy = true;
  state.fd.busy = true;
  state.fd.kind = 'key';
  state.fd.message = want
    ? 'Turning the API key ON and restarting serving...'
    : 'Turning the API key OFF and restarting serving...';
  state.fd.messageError = false;
  state.fd.note = '';
  state.fd.noteError = false;
  renderFrontDoor();
  try {
    const res = await fetchJson('/api/llama-swap/key', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled: want })
    }, 120000);
    state.fd.keyBusy = false;
    state.fd.busy = false;
    if (res && res.front_door) state.fd.data = res.front_door;
    state.fd.message = '';
    state.fd.note = (res && (res.message || res.note)) || '';
    state.fd.noteError = false;
    showToast(state.fd.note || (want ? 'API key is ON.' : 'API key is OFF.'));
    renderFrontDoor();
    await loadStatus(true, true);
  } catch (e) {
    state.fd.keyBusy = false;
    state.fd.busy = false;
    state.fd.note = e.message || 'Could not change the API key switch.';
    state.fd.noteError = true;
    showToast(state.fd.note, true);
    renderFrontDoor();
    try { await loadStatus(true, true); } catch (_) { /* status stays on its own error line */ }
  }
}

async function handleServingKeyNew() {
  if (state.fd.keyBusy) return;
  const cur = !!(state.fd.data && state.fd.data.auth && state.fd.data.auth.enabled);
  const msg = cur
    ? 'Make a new API key? Serving restarts with the new key and the old key stops working at once.'
    : 'Make a new API key? The key switch is off, so no request needs it until you turn the switch on.';
  if (!window.confirm(msg)) return;
  state.fd.keyBusy = true;
  state.fd.busy = true;
  state.fd.kind = 'key';
  state.fd.message = cur ? 'Making a new key and restarting serving...' : 'Making a new key...';
  state.fd.messageError = false;
  state.fd.note = '';
  state.fd.noteError = false;
  renderFrontDoor();
  try {
    const res = await fetchJson('/api/llama-swap/key/new', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
    }, 120000);
    state.fd.keyBusy = false;
    state.fd.busy = false;
    if (res && res.front_door) state.fd.data = res.front_door;
    state.fd.message = '';
    state.fd.note = (res && (res.message || res.note)) || 'New key made.';
    state.fd.noteError = false;
    showToast(state.fd.note);
    renderFrontDoor();
    await loadStatus(true, true);
  } catch (e) {
    state.fd.keyBusy = false;
    state.fd.busy = false;
    state.fd.note = e.message || 'Could not make a new key.';
    state.fd.noteError = true;
    showToast(state.fd.note, true);
    renderFrontDoor();
    try { await loadStatus(true, true); } catch (_) { /* status stays on its own error line */ }
  }
}

/* ---------------- Actions ---------------- */

function armUnloadButton() {
  state.unloadArmed = true;
  const btn = $('#unload-btn');
  btn.textContent = 'Click again to unload llama-swap models';
  btn.classList.add('confirm');
  btn.disabled = false;
  clearTimeout(state.unloadTimer);
  state.unloadTimer = setTimeout(() => {
    state.unloadArmed = false;
    btn.classList.remove('confirm');
    btn.textContent = 'Unload llama-swap models';
    if (state.status) renderModels(state.status.llama_swap || {}, (state.status.llama_swap || {}).models || [], (state.status.llama_swap || {}).running_ids || []);
  }, 4000);
}

async function handleUnload() {
  if (!state.unloadArmed) {
    armUnloadButton();
    showToast('Click the button again to unload the llama-swap models.');
    return;
  }
  clearTimeout(state.unloadTimer);
  state.unloadArmed = false;
  const btn = $('#unload-btn');
  btn.classList.remove('confirm');
  btn.disabled = true;
  btn.textContent = 'Unloading...';
  try {
    const res = await fetchJson('/api/models/unload', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res && res.ok === true && Array.isArray(res.running) && res.running.length === 0) {
      showToast('Llama-swap models unloaded.');
    } else {
      showToast((res && res.error) || 'Unload not confirmed: llama-swap did not report an empty running list.', true);
    }
    btn.textContent = 'Unload llama-swap models';
    await loadStatus(true);
  } catch (e) {
    showToast(e.message || 'Unload failed', true);
    btn.textContent = 'Unload llama-swap models';
    await loadStatus(true);
  }
}

async function refreshAll(show = false) {
  if (state.siteClosing || state.siteClosed) return;
  await Promise.all([loadStatus(show), loadGraph(), loadFolders()]);
  if (show) showToast('State refreshed.');
}

/* ---------------- Stop all services ---------------- */

function renderKillResult(res, opts = {}) {
  const box = $('#kill-result');
  const body = $('#kill-result-body');
  if (!box || !body) return;
  body.textContent = '';
  const steps = res && Array.isArray(res.steps) ? res.steps : [];
  for (const step of steps) {
    const closed = Array.isArray(step.closed) ? step.closed : [];
    const refused = Array.isArray(step.refused) ? step.refused : [];
    const notes = Array.isArray(step.notes) ? step.notes : [];
    const lines = [];
    if (closed.length) lines.push('Closed: ' + closed.join('; ') + '.');
    for (const r of refused) {
      lines.push('Not closed: ' + (r.name || 'item') + ' - ' + (r.why || 'refused') + '.');
    }
    if (!lines.length) lines.push(notes.length ? notes[0] : 'Nothing was running.');
    body.append(el('p', { class: 'kill-step' + (refused.length ? ' has-refused' : '') },
      el('strong', {}, step.label || step.step || 'Step'), ' - ' + lines.join(' ')));
  }
  if (res && res.message && !steps.length) {
    body.append(el('p', { class: 'kill-step has-refused' }, res.message));
  }
  const title = $('#kill-result-title');
  if (title) title.textContent = opts.refused ? 'Stop all services refused' : 'Website closed';
  const restart = $('#kill-restart');
  if (restart) restart.hidden = !!opts.refused;
  const logNote = $('#kill-log-note');
  if (logNote) logNote.hidden = false;
  box.hidden = false;
  try { box.scrollIntoView({ block: 'start' }); } catch (_) { /* older browsers */ }
}

function markSiteClosed() {
  state.siteClosing = true;
  state.siteClosed = true;
  const pill = $('#status-pill');
  if (pill) setPill(pill, 'SITE CLOSED', 'pill-bad');
  const btn = $('#kill-website');
  if (btn) { btn.disabled = true; btn.textContent = 'Site closed'; }
}

async function confirmKillWebsite() {
  if (state.siteClosing || state.siteClosed) return;
  state.siteClosing = true;
  const btn = $('#kill-website');
  if (btn) { btn.disabled = true; btn.textContent = 'Closing...'; }
  try {
    const res = await fetchJson('/api/site/kill', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
    }, 60000);
    renderKillResult(res);
    markSiteClosed();
    const restart = $('#kill-restart');
    if (restart && res && res.message) restart.textContent = res.message;
  } catch (e) {
    if (e && e.data && e.data.site_closing) {
      renderKillResult(e.data);
      markSiteClosed();
      return;
    }
    if (e && e.data && e.data.message) {
      state.siteClosing = false;
      if (btn) { btn.disabled = false; btn.textContent = 'Stop all services'; }
      renderKillResult(e.data, { refused: true });
      showToast(e.data.message, true);
      return;
    }
    // No reply reached the page: check whether the site is really gone.
    let alive = false;
    try {
      const h = await fetchJson('/health', {}, 2000);
      alive = Boolean(h && h.ok !== false);
    } catch (_) {
      alive = false;
    }
    if (alive) {
      state.siteClosing = false;
      if (btn) { btn.disabled = false; btn.textContent = 'Stop all services'; }
      const msg = 'Stop all services did not finish: the site gave no answer (' +
        (e && e.message ? e.message : 'network error') + '). The site is still running. Details are in logs/site-kill.log';
      renderKillResult({ steps: [], refused: [{ name: 'Stop all services', why: msg }],
        message: msg }, { refused: true });
      showToast(msg, true);
      return;
    }
    markSiteClosed();
    renderKillResult({ steps: [], refused: [], message: 'The site is closed. You can start it again with Start-Bubba.cmd.' });
  }
}

function handleKillWebsite() {
  if (state.siteClosing || state.siteClosed) return;
  const dlg = $('#kill-dialog');
  if (dlg && typeof dlg.showModal === 'function') {
    if (!dlg.open) dlg.showModal();
    return;
  }
  if (window.confirm('This stops all services: the website, the front door and every local service. Continue?')) {
    confirmKillWebsite();
  }
}

function bindEvents() {
  $('#refresh-btn').addEventListener('click', () => {
    state.fd.message = '';
    state.fd.messageError = false;
    refreshAll(true);
  });
  $('#graph-refresh').addEventListener('click', () => loadGraph());
  $('#folders-refresh').addEventListener('click', () => loadFolders());
  $('#unload-btn').addEventListener('click', handleUnload);
  const fdStart = $('#fd-start');
  if (fdStart) fdStart.addEventListener('click', handleFrontDoorStart);
  const fdStop = $('#fd-stop');
  if (fdStop) fdStop.addEventListener('click', handleFrontDoorStop);
  const keySwitch = $('#key-switch');
  if (keySwitch) keySwitch.addEventListener('change', handleServingKeyToggle);
  const keyNew = $('#key-new');
  if (keyNew) keyNew.addEventListener('click', handleServingKeyNew);
  const keyCopy = $('#key-copy');
  if (keyCopy) keyCopy.addEventListener('click', () => copyServingField('key-field', 'key-copy', 'API key copied.'));
  const keyShow = $('#key-show');
  if (keyShow) keyShow.addEventListener('click', () => {
    const field = $('#key-field');
    if (!field) return;
    const show = field.type === 'password';
    field.type = show ? 'text' : 'password';
    keyShow.textContent = show ? 'Hide' : 'Show';
    keyShow.setAttribute('aria-pressed', show ? 'true' : 'false');
    keyShow.setAttribute('aria-label', show ? 'Hide API key' : 'Show API key');
    field.setAttribute('aria-label', show ? 'Your API key' : 'Your API key, hidden');
  });
  const epCopy = $('#fd-endpoint-copy');
  if (epCopy) epCopy.addEventListener('click', () => copyServingField('fd-endpoint', 'fd-endpoint-copy', 'Base URL copied.'));
  const killBtn = $('#kill-website');
  if (killBtn) killBtn.addEventListener('click', handleKillWebsite);
  const restartAllBtn = $('#settings-restart-all');
  if (restartAllBtn) restartAllBtn.addEventListener('click', handleKillWebsite);
  const killCancel = $('#kill-cancel');
  if (killCancel) killCancel.addEventListener('click', () => {
    const dlg = $('#kill-dialog');
    if (dlg && dlg.close) dlg.close();
  });
  const killConfirm = $('#kill-confirm');
  if (killConfirm) killConfirm.addEventListener('click', () => {
    const dlg = $('#kill-dialog');
    if (dlg && dlg.close) dlg.close();
    confirmKillWebsite();
  });
  $('#chat-clear').addEventListener('click', clearChat);
  const chatNewBtn = $('#chat-new');
  if (chatNewBtn) chatNewBtn.addEventListener('click', startNewChat);
  const chatRecentSel = $('#chat-recent');
  if (chatRecentSel) chatRecentSel.addEventListener('change', () => {
    if (state.busy) { chatRecentSel.value = state.chatId || ''; return; }
    if (chatRecentSel.value) loadChatHistory(chatRecentSel.value);
  });
  const chatPickBtn = $('#chat-pick-again');
  if (chatPickBtn) chatPickBtn.addEventListener('click', pickAgain);
  const chatStopBtn = $('#chat-stop');
  if (chatStopBtn) chatStopBtn.addEventListener('click', stopChatTurn);
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') return;
    const pop = $('#model-add-popup');
    if (pop && !pop.hidden) {
      ev.preventDefault();
      closeModelAddPopup();
      return;
    }
    if (state.chatStream && !state.chatStream.stopping && !state.chatStream.switching) {
      ev.preventDefault();
      stopChatTurn();
      return;
    }
    if (typeof CW !== 'undefined' && CW.chatBusy && !CW.chatStopping) {
      const btn = cwEl('cw-chat-stop');
      if (btn && !btn.disabled) { ev.preventDefault(); btn.click(); }
    }
  });
  const chatModeSel = $('#chat-mode');
  if (chatModeSel) chatModeSel.addEventListener('change', () => {
    savePrefsSoon('chat');
    const hint = $('#chat-mode-hint');
    if (hint) {
      hint.textContent = chatModeSel.value === 'auto'
        ? 'Auto picks Mode A, B, C or D from your message, then keeps it for this chat.'
        : (chatModeSel.value === 'off'
          ? 'Off: no mode rules. Your model and reasoning picks are used as they are.'
          : 'This chat stays on Mode ' + chatModeSel.value + ' until you change it.');
    }
  });
  const chatModelSel = $('#chat-model');
  if (chatModelSel) chatModelSel.addEventListener('change', () => {
    if (chatModelSel.value === ADD_MODEL_VALUE) {
      chatModelSel.value = chatModelSel.dataset.prev || 'auto';
      openModelAddPopup('chat');
      return;
    }
    if (state.chatStream) {
      handleChatModelChange(chatModelSel.value, chatModelSel);
      return;
    }
    chatModelSel.dataset.prev = chatModelSel.value;
    updateChatModelNote();
    savePrefsSoon('chat');
  });
  const chatReasonSel = $('#chat-reasoning');
  if (chatReasonSel) chatReasonSel.addEventListener('change', () => savePrefsSoon('chat'));
  const chatToolSel = $('#chat-tool');
  if (chatToolSel) chatToolSel.addEventListener('change', () => savePrefsSoon('chat'));
  const chatAccSel = $('#chat-acceptance');
  if (chatAccSel) chatAccSel.addEventListener('change', () => savePrefsSoon('chat'));
  const chatProjSel = $('#chat-project');
  if (chatProjSel) chatProjSel.addEventListener('change', async () => {
    savePrefsSoon('chat');
    renderChatFolders();
    if (!state.chatId) { showToast('Project link saves with the first message.'); return; }
    try {
      await fetchJson('/api/chat/project', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: state.chatId, project_id: chatProjSel.value || '' })
      });
      showToast(chatProjSel.value ? 'Chat linked to the project.' : 'Chat unlinked from the project.');
    } catch (e) { showToast(e.message || 'Could not save the project link', true); }
  });

  $('#chat-form').addEventListener('submit', (ev) => {
    ev.preventDefault();
    sendChat($('#chat-input').value);
  });
  const chatEditCancel = document.getElementById('chat-edit-cancel');
  if (chatEditCancel) chatEditCancel.addEventListener('click', () => cancelEditMode('chat'));
  const cwEditCancel = document.getElementById('cw-edit-cancel');
  if (cwEditCancel) cwEditCancel.addEventListener('click', () => cancelEditMode('coding'));
  const chatBranchBtn = document.getElementById('chat-branch-restore');
  if (chatBranchBtn) chatBranchBtn.addEventListener('click', () => restoreLatestBranch('chat'));
  const cwBranchBtn = cwEl('cw-branch-restore');
  if (cwBranchBtn) cwBranchBtn.addEventListener('click', () => restoreLatestBranch('coding'));
  $('#chat-input').addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && CHAT_EDIT && CHAT_EDIT.tab === 'chat') {
      ev.preventDefault(); ev.stopPropagation(); cancelEditMode('chat'); return;
    }
    if (cmdKeyDown('chat', ev)) return;
    if (ev.key === 'Enter' && !ev.shiftKey) {
      ev.preventDefault();
      sendChat($('#chat-input').value);
    }
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !state.siteClosing && !state.siteClosed) refreshAll(false);
  });

  const ftForm = $('#ft-form');
  if (ftForm) ftForm.addEventListener('submit', startFtRun);
  const ftModelSel = $('#ft-model');
  if (ftModelSel) ftModelSel.addEventListener('change', () => { if ($('#ft-model-custom')) $('#ft-model-custom').value = ''; refreshFtSuggest(true); });
  const ftModelCustom = $('#ft-model-custom');
  if (ftModelCustom) ftModelCustom.addEventListener('change', () => refreshFtSuggest(true));
  const ftTargetSel = $('#ft-target');
  if (ftTargetSel) ftTargetSel.addEventListener('change', () => {
    populateFtContext(state.ftOptions || {});
    renderFtTargetInfo();
    refreshFtSuggest(true);
  });
  const ftCtx = $('#ft-context');
  if (ftCtx) ftCtx.addEventListener('change', () => refreshFtSuggest(true));
  const ftEng = $('#ft-engine');
  if (ftEng) ftEng.addEventListener('change', () => { updateFtEngineNote(); renderFtTargetInfo(); });
  const ftDsSel = $('#ft-dataset');
  if (ftDsSel) ftDsSel.addEventListener('change', () => { if ($('#ft-dataset-path')) $('#ft-dataset-path').value = ''; });
  const ftDsSave = $('#ft-dataset-save');
  if (ftDsSave) ftDsSave.addEventListener('click', saveFtDataset);
  const ftDsFile = $('#ft-dataset-file');
  if (ftDsFile) ftDsFile.addEventListener('change', () => loadFtDatasetFile(ftDsFile.files && ftDsFile.files[0]));
  const ftRam = $('#ft-ram');
  if (ftRam) ftRam.addEventListener('input', () => { if ($('#ft-ram-val')) $('#ft-ram-val').textContent = ftRam.value + '%'; });
  const ftBrowseBtn = $('#ft-output-browse');
  if (ftBrowseBtn) ftBrowseBtn.addEventListener('click', openFtBrowser);

  const bmForm = $('#bm-form');
  if (bmForm) bmForm.addEventListener('submit', (ev) => ev.preventDefault());
  const bmGpuBtn = $('#bm-run-gpu');
  if (bmGpuBtn) bmGpuBtn.addEventListener('click', () => bmStart(false));
  const bmDryBtn = $('#bm-run-dry');
  if (bmDryBtn) bmDryBtn.addEventListener('click', () => bmStart(true));
  const bmAll = $('#bm-select-all');
  if (bmAll) bmAll.addEventListener('change', () => {
    $$('#bm-test-form input[type="checkbox"]').forEach(b => {
      b.checked = bmAll.checked;
      state.bmChecked[b.value] = bmAll.checked;
    });
    syncBmSelectAll();
  });
  const bmBaseSel = $('#bm-base-run');
  if (bmBaseSel) bmBaseSel.addEventListener('change', loadBenchmarkCompare);
  const bmFineSel = $('#bm-fine-run');
  if (bmFineSel) bmFineSel.addEventListener('change', loadBenchmarkCompare);
  const bmFullBaseSel = $('#bm-full-base-run');
  if (bmFullBaseSel) bmFullBaseSel.addEventListener('change', loadFullBenchmarkCompare);
  const bmFullFineSel = $('#bm-full-fine-run');
  if (bmFullFineSel) bmFullFineSel.addEventListener('change', loadFullBenchmarkCompare);
  for (const id of ['bm-kind-part', 'bm-kind-full']) {
    const radio = $('#' + id);
    if (radio) radio.addEventListener('change', syncBmKind);
  }
  const bmFullMode = $('#bm-full-mode');
  if (bmFullMode) bmFullMode.addEventListener('change', updateBmFullModeNote);
  const bmFullGpuBtn = $('#bm-full-run-gpu');
  if (bmFullGpuBtn) bmFullGpuBtn.addEventListener('click', () => bmFullStart(false));
  const bmFullDryBtn = $('#bm-full-run-dry');
  if (bmFullDryBtn) bmFullDryBtn.addEventListener('click', () => bmFullStart(true));
  const bmRefreshBtn = $('#bm-refresh');
  if (bmRefreshBtn) bmRefreshBtn.addEventListener('click', async () => {
    await loadBenchmarkRuns();
    await loadBenchmarksOptions();
    await loadPublicBench(true);
    showToast('Benchmark list refreshed.');
  });
  const pbPick = $('#pb-pick');
  if (pbPick) pbPick.addEventListener('change', () => { state.pbPick = pbPick.value; renderPublicBench(); });
  for (const id of ['pb-run-bench', 'pb-run-size']) {
    const node = $('#' + id);
    if (node) node.addEventListener('change', () => {
      pbSaveRunForm(id === 'pb-run-bench' ? { bench: node.value } : { size: node.value });
      updatePublicRunNote();
    });
  }
  const pbConfigSel = $('#pb-run-config');
  if (pbConfigSel) pbConfigSel.addEventListener('change', () => { pbSyncConfigFields(); renderPublicReady(); });
  const pbModeSel = $('#pb-run-mode');
  if (pbModeSel) pbModeSel.addEventListener('change', renderPublicReady);
  const pbModel = $('#pb-run-model');
  if (pbModel) pbModel.addEventListener('change', pbSyncStartButton);
  const pbForm = $('#pb-form');
  if (pbForm) pbForm.addEventListener('submit', (ev) => ev.preventDefault());
  const pbStartBtn = $('#pb-run-start');
  if (pbStartBtn) pbStartBtn.addEventListener('click', () => startPublicRun(''));
  const pbStopBtn = $('#pb-run-stop');
  if (pbStopBtn) pbStopBtn.addEventListener('click', () => pbControlRun('stop'));
  const pbPauseBtn = $('#pb-run-pause');
  if (pbPauseBtn) pbPauseBtn.addEventListener('click', () => pbControlRun('pause'));
  const pbResumeBtn = $('#pb-run-resume');
  if (pbResumeBtn) pbResumeBtn.addEventListener('click', pbResumeRun);
  const dgForm = $('#dg-form');
  if (dgForm) dgForm.addEventListener('submit', (ev) => ev.preventDefault());
  const dgSuiteSel = $('#dg-suite');
  if (dgSuiteSel) dgSuiteSel.addEventListener('change', () => { state.dgSuite = dgSuiteSel.value; dgUpdateNote(); });
  const dgSizeSel = $('#dg-size');
  if (dgSizeSel) dgSizeSel.addEventListener('change', dgUpdateNote);
  const dgConfigSel = $('#dg-config');
  if (dgConfigSel) dgConfigSel.addEventListener('change', () => { dgSyncFields(); dgUpdateNote(); });
  const dgModeSel = $('#dg-mode');
  if (dgModeSel) dgModeSel.addEventListener('change', dgUpdateNote);
  const dgJudgeOnEl = $('#dg-judge-on');
  if (dgJudgeOnEl) dgJudgeOnEl.addEventListener('change', dgSyncJudge);
  const dgJudgeMethodEl = $('#dg-judge-method');
  if (dgJudgeMethodEl) dgJudgeMethodEl.addEventListener('change', dgSyncJudge);
  const dgRunBtn = $('#dg-run');
  if (dgRunBtn) dgRunBtn.addEventListener('click', () => startDiagRun(''));
  const dgRefreshBtn = $('#dg-refresh');
  if (dgRefreshBtn) dgRefreshBtn.addEventListener('click', () => loadDiagBench(true));
}

/* ---------------- Coding workspace (pass 98) ---------------- */

const CW_ICONS = {
  chevronRight: '<svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true"><path d="M4 2l4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  chevronDown: '<svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true"><path d="M2 4l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  folder: '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M2 4h4l1.5 1.5H14V13H2Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>',
  folderOpen: '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M2 4h4l1.5 1.5H13V7H4.2L2.4 13H2Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M4.2 7H14l-1.7 6H2.4Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>',
  file: '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 2h5l3 3v9H4Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M9 2v3h3" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>',
  filePlus: '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M4 2h5l3 3v9H4Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M8 7.5v4M6 9.5h4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>',
  folderPlus: '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M2 4h4l1.5 1.5H14V13H2Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M8 7v4M6 9h4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>',
  pencil: '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M3 13l1-3 7-7 2 2-7 7Z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>',
  trash: '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M3 5h10M6 5V3h4v2M5 5l.7 8h4.6L11 5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>'
};

const CW_TYPE = {
  py: 'Python', pyw: 'Python', js: 'JavaScript', mjs: 'JavaScript', cjs: 'JavaScript', jsx: 'JavaScript',
  ts: 'TypeScript', tsx: 'TypeScript', json: 'JSON', jsonl: 'JSON lines', md: 'Markdown', markdown: 'Markdown',
  txt: 'Text', html: 'HTML', htm: 'HTML', css: 'CSS', svg: 'SVG', xml: 'XML', yaml: 'YAML', yml: 'YAML',
  toml: 'TOML', ini: 'INI', cfg: 'Config', sh: 'Shell script', cmd: 'Command script', bat: 'Command script',
  ps1: 'PowerShell script', sql: 'SQL', c: 'C', h: 'C', cpp: 'C++', hpp: 'C++', cs: 'C#', java: 'Java',
  go: 'Go', rs: 'Rust', rb: 'Ruby', php: 'PHP', lua: 'Lua'
};
const CW_ENC = new TextEncoder();

const CW_SIDE_TABS = ['chat', 'history', 'mission', 'agents', 'computer'];
const CW_SIDE_TAB_KEY = 'bubba-coding-side-tab';

const CW = {
  inited: false,
  loaded: false,
  sideTab: 'chat',
  projects: [],
  current: null,
  tree: [],
  flat: [],
  expanded: new Set(),
  showHidden: false,
  openTabs: [],
  active: '',
  cm: null,
  cmMode: 'none',
  sidebarWidth: 260,
  sidebarCollapsed: false,
  sideTool: 'files',
  searchMode: 'files',
  nameResults: [],
  nameSel: 0,
  nameSeq: 0,
  nameAbort: null,
  nameTimer: null,
  contentSeq: 0,
  contentAbort: null,
  contentBusy: false,
  findMatches: [],
  findPos: -1,
  prompt: null,
  confirm: null,
  saveTimer: null,
  treeFocus: '',
  statusNote: '',
  defaultParent: '',
  chatWidth: 420,
  chatId: null,
  chatPin: null,
  chatVotes: {},
  chatHistory: [],
  chatBusy: false,
  chatAbort: null,
  chatTurnId: null,
  chatLastContext: null,
  chatContextDismissed: false,
  chatCtxSig: '',
  chatDetailsOpen: false,
  changes: [],
  diffOpen: '',
  diffData: null,
  mission: null,
  missionEvents: [],
  missionFinished: 0,
  missionSig: '',
  missionGoalDraft: '',
  histArchived: false,
  histChats: [],
  histTotal: 0,
  histHasMore: false,
  histTimer: null,
  histSeq: 0,
  chatPickDefaults: null
};

function cwEl(id) { return document.getElementById(id); }
function cwPost(path, body, extra = {}) {
  return fetchJson('/api/coding/' + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {}),
    ...extra
  });
}
function cwBaseName(path) { return String(path || '').split('/').pop(); }
function cwDirName(path) { const p = String(path || ''); const i = p.lastIndexOf('/'); return i < 0 ? '' : p.slice(0, i + 1); }
function cwTypeLabel(path) {
  const base = cwBaseName(path);
  const dot = base.lastIndexOf('.');
  if (dot <= 0) return 'File';
  return CW_TYPE[base.slice(dot + 1).toLowerCase()] || 'Text';
}
function cwSetNote(text) {
  CW.statusNote = text || '';
  const n = cwEl('cw-status-note');
  if (n) n.textContent = text || '';
}
function cwMsg(target, text, cls = '') {
  const n = typeof target === 'string' ? cwEl(target) : target;
  if (!n) return;
  n.textContent = text || '';
  n.className = 'cw-note' + (cls ? ' ' + cls : '');
}
function cwSetEmptyText(text) { const p = cwEl('cw-editor-empty-text'); if (p) p.textContent = text; }

/* ----- dialogs ----- */

function cwShowDialog(id) {
  const d = cwEl(id);
  if (!d) return;
  if (typeof d.showModal === 'function') { if (!d.open) d.showModal(); }
  else d.setAttribute('open', '');
}
function cwHideDialog(id) {
  const d = cwEl(id);
  if (!d) return;
  if (typeof d.close === 'function' && d.open) d.close();
  else d.removeAttribute('open');
}
function cwOpenPrompt(opts) {
  CW.prompt = opts;
  cwEl('cw-prompt-title').textContent = opts.title || 'Name';
  cwEl('cw-prompt-text').textContent = opts.text || '';
  cwEl('cw-prompt-label').textContent = opts.label || 'Name';
  cwEl('cw-prompt-error').textContent = '';
  cwEl('cw-prompt-ok').textContent = opts.okLabel || 'OK';
  const input = cwEl('cw-prompt-input');
  input.value = opts.value || '';
  cwShowDialog('cw-prompt-dialog');
  setTimeout(() => { try { input.focus(); input.select(); } catch (e) { /* focus is optional */ } }, 20);
}
async function cwPromptSubmit(ev) {
  if (ev) ev.preventDefault();
  const p = CW.prompt;
  if (!p || !p.onOk) return;
  const value = cwEl('cw-prompt-input').value;
  const errBox = cwEl('cw-prompt-error');
  errBox.textContent = '';
  try {
    const res = await p.onOk(value);
    if (res !== false) { CW.prompt = null; cwHideDialog('cw-prompt-dialog'); }
  } catch (e) {
    errBox.textContent = (e && e.message) ? e.message : 'That did not work.';
  }
}
function cwOpenConfirm(opts) {
  CW.confirm = opts;
  cwEl('cw-confirm-title').textContent = opts.title || 'Are you sure?';
  cwEl('cw-confirm-text').textContent = opts.text || '';
  const ok = cwEl('cw-confirm-ok');
  ok.textContent = opts.okLabel || 'OK';
  ok.className = 'btn btn-sm ' + (opts.danger === false ? 'btn-primary' : 'btn-danger');
  cwShowDialog('cw-confirm-dialog');
}
async function cwConfirmOk() {
  const c = CW.confirm;
  if (!c || !c.onOk) return;
  cwHideDialog('cw-confirm-dialog');
  CW.confirm = null;
  try { await c.onOk(); }
  catch (e) { showToast(e && e.message ? e.message : 'That did not work.', true); }
}
function cwDirtyTabs() { return CW.openTabs.filter(t => t.dirty); }
function cwGuardDirty(title, text, okLabel, cont) {
  if (!cwDirtyTabs().length) { cont(); return; }
  cwOpenConfirm({ title: title || 'Unsaved changes', text: text || 'Some open files have unsaved changes. Continue and lose them?', okLabel: okLabel || 'Continue', onOk: cont });
}

/* ----- projects ----- */

function cwOnShow() {
  if (!CW.inited) return;
  if (!CW.loaded) cwLoadProjects();
}
async function cwLoadProjects(wantedId = '') {
  try {
    const res = await fetchJson('/api/coding/projects');
    CW.projects = res.projects || [];
    CW.loaded = true;
    cwRenderProjects();
    if (wantedId) {
      const hit = CW.projects.find(p => p.id === wantedId);
      if (hit) { await cwActivateProject(hit); return; }
    }
    if (!CW.current && CW.projects.length) await cwActivateProject(CW.projects[0]);
    else if (!CW.current) { cwRenderTree(); cwRenderTabs(); cwAttachActive(); cwUpdateStatus(); }
  } catch (e) {
    cwMsg('cw-tree-note', 'Could not read projects: ' + (e.message || 'server error'), 'is-error');
  }
}
function cwRenderProjects() {
  const nameEl = cwEl('cw-project-name');
  if (nameEl) nameEl.textContent = CW.current ? CW.current.name : 'No project';
  if (typeof renderCwHistProjects === 'function') renderCwHistProjects();
  cwRenderChatProjectPick();
  const list = cwEl('cw-projects');
  if (!list) return;
  list.textContent = '';
  if (!CW.projects.length) {
    list.append(el('p', { class: 'cw-note' }, 'No projects yet. Press New project or Open folder.'));
    return;
  }
  for (const p of CW.projects) {
    const pick = el('button', {
      class: 'cw-project-pick', type: 'button', role: 'option', title: p.path,
      'aria-selected': CW.current && CW.current.id === p.id ? 'true' : 'false',
      onclick: () => cwPickProject(p)
    },
      el('strong', {}, p.name + (p.exists === false ? ' (missing)' : '')),
      el('small', {}, p.path));
    const forget = el('button', {
      class: 'cw-row-act', type: 'button', title: 'Forget this project (files stay)',
      'aria-label': 'Forget project ' + p.name, html: CW_ICONS.trash,
      onclick: (ev) => { ev.stopPropagation(); cwAskForget(p); }
    });
    list.append(el('div', { class: 'cw-project-item' }, pick, forget));
  }
}
function cwToggleProjects(force) {
  const list = cwEl('cw-projects');
  const btn = cwEl('cw-project-toggle');
  if (!list || !btn) return;
  const show = typeof force === 'boolean' ? force : list.hidden;
  list.hidden = !show;
  btn.setAttribute('aria-expanded', show ? 'true' : 'false');
}
function cwPickProject(p) {
  cwToggleProjects(false);
  if (CW.current && CW.current.id === p.id) return;
  cwGuardDirty('Switch project?', 'Some open files have unsaved changes. Switch project and lose them?', 'Switch without saving',
    () => { cwActivateProject(p); });
}
function cwDefaultParent() {
  if (CW.current && CW.current.path) {
    const p = CW.current.path.replace(/[\\/]+$/, '');
    const i = Math.max(p.lastIndexOf('\\'), p.lastIndexOf('/'));
    if (i > 0) return p.slice(0, i);
  }
  return '';
}
async function cwActivateProject(p) {
  CW.current = p;
  CW.openTabs = [];
  CW.active = '';
  CW.tree = [];
  CW.flat = [];
  CW.expanded = new Set();
  CW.nameResults = [];
  CW.changes = [];
  CW.diffOpen = '';
  CW.diffData = null;
  CW.chatId = null;
  CW.chatPin = null;
  CW.chatVotes = {};
  CW.chatHistory = [];
  CW.chatLastContext = null;
  CW.chatContextDismissed = false;
  CW.chatCtxSig = '';
  cwRenderChanges();
  cwRenderContextDetails();
  CW.nameSeq += 1;
  CW.contentSeq += 1;
  if (CW.contentAbort) { try { CW.contentAbort.abort(); } catch (e) { /* already done */ } CW.contentAbort = null; }
  CW.treeFocus = '';
  cwEl('cw-name-results').textContent = '';
  cwEl('cw-content-results').textContent = '';
  cwEl('cw-name-input').value = '';
  cwEl('cw-content-note').className = 'cw-note';
  cwEl('cw-content-note').textContent = 'Searches files in this project. Ignored folders are skipped.';
  cwRenderProjects();
  if (!p.exists) {
    cwMsg('cw-tree-note', 'This project folder is missing on disk: ' + p.path, 'is-error');
    cwRenderTree(); cwRenderTabs(); cwAttachActive(); cwUpdateStatus();
    cwResetCodingChatBox();
    cwRenderContextChip();
    return;
  }
  try {
    const st = await fetchJson('/api/coding/state?id=' + encodeURIComponent(p.id));
    CW.sidebarWidth = typeof st.sidebarWidth === 'number' ? Math.max(200, Math.min(560, st.sidebarWidth)) : 260;
    CW.chatWidth = typeof st.chatWidth === 'number' ? Math.max(280, Math.min(640, st.chatWidth)) : 420;
    CW.sidebarCollapsed = !!st.sidebarCollapsed;
    CW.showHidden = !!st.showHidden;
    cwEl('cw-show-hidden').checked = CW.showHidden;
    cwApplyLayout();
    await cwReloadTree(true);
    const tabs = Array.isArray(st.openTabs) ? st.openTabs : [];
    const skipped = [];
    for (const path of tabs) {
      try { await cwOpenFile(path, { silent: true }); }
      catch (e) { skipped.push(path); }
    }
    CW.active = (st.active && CW.openTabs.some(t => t.path === st.active)) ? st.active
      : (CW.openTabs.length ? CW.openTabs[0].path : '');
    cwRenderProjects();
    cwRenderTabs();
    cwAttachActive();
    cwRenderTree();
    cwUpdateStatus();
    cwSetNote(skipped.length ? ('Skipped missing files: ' + skipped.join(', ')) : '');
    if (!CW.openTabs.length) cwSetEmptyText('Pick a file in the tree, or search by name or content.');
    cwRenderContextChip();
    await loadCwHist(false);
    const firstChat = (CW.histChats || [])[0];
    await Promise.all([cwLoadCodingChat(firstChat ? firstChat.chat_id : undefined), cwLoadChanges(), cwLoadMission()]);
  } catch (e) {
    showToast(e.message || 'Could not open the project', true);
    cwMsg('cw-tree-note', 'Could not open the project: ' + (e.message || 'error'), 'is-error');
  }
}
function cwAskForget(p) {
  cwOpenConfirm({
    title: 'Forget project?',
    text: 'Remove "' + p.name + '" from the project list? The folder and its files are not touched.',
    okLabel: 'Forget project',
    onOk: async () => {
      await cwPost('projects/forget', { id: p.id });
      showToast('Project removed from the list. Files stay.');
      if (CW.current && CW.current.id === p.id) {
        CW.current = null;
        CW.openTabs = [];
        CW.active = '';
        CW.tree = [];
        CW.flat = [];
        CW.expanded = new Set();
        cwApplyLayout();
        cwRenderTree(); cwRenderTabs(); cwAttachActive(); cwUpdateStatus();
        cwSetEmptyText('Press New project or Open folder to start.');
      }
      await cwLoadProjects();
    }
  });
}
function cwStoredSideTab() {
  try {
    const v = window.localStorage.getItem(CW_SIDE_TAB_KEY);
    return CW_SIDE_TABS.includes(v) ? v : 'chat';
  } catch (e) { return 'chat'; }
}
function cwSideTab(name, opts = {}) {
  const want = CW_SIDE_TABS.includes(name) ? name : 'chat';
  CW.sideTab = want;
  if (opts.save !== false) {
    try { window.localStorage.setItem(CW_SIDE_TAB_KEY, want); } catch (e) { /* storage is optional */ }
  }
  for (const key of CW_SIDE_TABS) {
    const btn = cwEl('cw-side-tab-' + key);
    const panel = cwEl('cw-side-panel-' + key);
    const on = key === want;
    if (btn) {
      btn.setAttribute('aria-selected', on ? 'true' : 'false');
      btn.tabIndex = on ? 0 : -1;
    }
    if (panel) panel.hidden = !on;
  }
  if (want === 'chat' && typeof fdSurfaceOpened === 'function') fdSurfaceOpened('coding');
  return want;
}
function cwSideTabKeydown(ev) {
  const cur = CW.sideTab || 'chat';
  const i = CW_SIDE_TABS.indexOf(cur);
  let next = null;
  if (ev.key === 'ArrowRight') next = CW_SIDE_TABS[(i + 1) % CW_SIDE_TABS.length];
  else if (ev.key === 'ArrowLeft') next = CW_SIDE_TABS[(i - 1 + CW_SIDE_TABS.length) % CW_SIDE_TABS.length];
  else if (ev.key === 'Home') next = CW_SIDE_TABS[0];
  else if (ev.key === 'End') next = CW_SIDE_TABS[CW_SIDE_TABS.length - 1];
  else if (ev.key === 'Enter' || ev.key === ' ') {
    const focused = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.cwTab : '';
    if (focused && CW_SIDE_TABS.includes(focused)) {
      ev.preventDefault();
      cwSideTab(focused);
    }
    return;
  } else return;
  if (next) {
    ev.preventDefault();
    const tab = cwSideTab(next);
    const btn = cwEl('cw-side-tab-' + tab);
    if (btn) btn.focus();
  }
}
function cwSyncComputerNote() {
  const note = cwEl('cw-computer-empty');
  const be = cwEl('cw-browser-panel');
  const ce = cwEl('cw-computer-panel');
  if (note && be && ce) note.hidden = !(be.hidden && ce.hidden);
}
function cwApplyLayout() {
  const ws = cwEl('coding-workspace');
  const side = cwEl('cw-side');
  if (!ws || !side) return;
  ws.dataset.side = CW.sidebarCollapsed ? 'collapsed' : 'open';
  ws.classList.toggle('side-collapsed', CW.sidebarCollapsed);
  side.style.width = CW.sidebarWidth + 'px';
  const chat = cwEl('cw-chat');
  if (chat) chat.style.width = CW.chatWidth + 'px';
  const expand = cwEl('cw-expand');
  if (expand) expand.hidden = !CW.sidebarCollapsed;
}
function cwSaveStateSoon() {
  clearTimeout(CW.saveTimer);
  CW.saveTimer = setTimeout(() => { cwSaveState(); }, 350);
}
async function cwSaveState() {
  if (!CW.current) return;
  try {
    await cwPost('state', {
      id: CW.current.id,
      openTabs: CW.openTabs.map(t => t.path),
      active: CW.active || '',
      sidebarWidth: CW.sidebarWidth,
      sidebarCollapsed: CW.sidebarCollapsed,
      showHidden: CW.showHidden,
      chatWidth: CW.chatWidth
    });
  } catch (e) { /* project state is a convenience; a failed save does not stop editing */ }
}

/* ----- new project and open folder ----- */

function cwOpenNewDialog() {
  cwEl('cw-new-name').value = '';
  cwEl('cw-new-parent').value = CW.defaultParent || cwDefaultParent();
  cwEl('cw-new-error').textContent = '';
  cwEl('cw-new-browser').hidden = true;
  cwEl('cw-new-browser').textContent = '';
  cwShowDialog('cw-new-dialog');
  setTimeout(() => { try { cwEl('cw-new-name').focus(); } catch (e) { /* focus is optional */ } }, 20);
}
async function cwCreateProject() {
  const err = cwEl('cw-new-error');
  err.textContent = '';
  const name = cwEl('cw-new-name').value;
  const parent = cwEl('cw-new-parent').value;
  if (!name.trim()) { err.textContent = 'Type a project name.'; return; }
  if (!parent.trim()) { err.textContent = 'Pick a parent folder (press Browse).'; return; }
  try {
    const res = await cwPost('projects/create', { name, parent });
    cwHideDialog('cw-new-dialog');
    CW.defaultParent = parent.trim();
    showToast('Project created: ' + res.project.name);
    await cwLoadProjects(res.project.id);
  } catch (e) { err.textContent = e.message || 'Could not create the project.'; }
}
function cwOpenOpenDialog() {
  cwEl('cw-open-error').textContent = '';
  cwEl('cw-open-path').value = CW.current ? CW.current.path : (CW.defaultParent || cwDefaultParent());
  cwShowDialog('cw-open-dialog');
  cwLoadPicker('cw-open-browser', cwEl('cw-open-path').value, cwEl('cw-open-path'), false);
}
async function cwOpenFolderAsProject() {
  const err = cwEl('cw-open-error');
  err.textContent = '';
  const path = cwEl('cw-open-path').value.trim();
  if (!path) { err.textContent = 'Type or pick a folder path.'; return; }
  try {
    const res = await cwPost('projects/open', { path });
    cwHideDialog('cw-open-dialog');
    showToast(res.reopened ? ('Reopened ' + res.project.name) : ('Opened ' + res.project.name));
    await cwLoadProjects(res.project.id);
  } catch (e) { err.textContent = e.message || 'Could not open the folder.'; }
}
function cwLoadPicker(boxId, path, inputEl, hideOnUse) {
  const box = cwEl(boxId);
  if (!box) return;
  box.hidden = false;
  const url = '/api/paths/browse' + (path ? '?path=' + encodeURIComponent(path) : '');
  fetchJson(url).then(data => cwRenderPicker(boxId, data, inputEl, hideOnUse)).catch(e => {
    box.textContent = '';
    box.append(el('p', { class: 'cw-note is-error' }, e.message || 'Could not open the folder.'));
  });
}
function cwRenderPicker(boxId, data, inputEl, hideOnUse) {
  const box = cwEl(boxId);
  if (!box) return;
  box.textContent = '';
  box.hidden = false;
  const row = el('div', { class: 'cw-picker-row' },
    el('button', {
      class: 'btn btn-ghost btn-xs', type: 'button',
      onclick: () => { if (inputEl) inputEl.value = data.path || ''; if (hideOnUse) box.hidden = true; }
    }, 'Use this folder'),
    data.parent ? el('button', { class: 'btn btn-ghost btn-xs', type: 'button', onclick: () => cwLoadPicker(boxId, data.parent, inputEl, hideOnUse) }, 'Up one level') : null
  );
  const pathLine = el('p', { class: 'cw-picker-path' }, data.path || '—');
  const list = el('div', { class: 'cw-picker-list' });
  for (const d of (data.drives || [])) list.append(el('button', { type: 'button', onclick: () => cwLoadPicker(boxId, d, inputEl, hideOnUse) }, 'Drive ' + d));
  for (const f of (data.folders || [])) list.append(el('button', { type: 'button', onclick: () => cwLoadPicker(boxId, f.path, inputEl, hideOnUse) }, f.name + '/'));
  if (!(data.drives || []).length && !(data.folders || []).length) {
    list.append(el('span', { class: 'cw-note' }, 'No subfolders here. Press Use this folder to pick this one.'));
  }
  box.append(row, pathLine, list);
}

/* ----- file tree ----- */

function cwFindNode(path, nodes = CW.tree) {
  for (const n of nodes || []) {
    if (n.path === path) return n;
    if (n.children && n.children.length) {
      const hit = cwFindNode(path, n.children);
      if (hit) return hit;
    }
  }
  return null;
}
function cwTreeIndex() {
  const rows = [];
  const walk = (nodes, depth) => {
    for (const n of nodes || []) {
      rows.push({ node: n, depth });
      if (n.type === 'dir' && !n.ignored && n.children && n.children.length && CW.expanded.has(n.path)) {
        walk(n.children, depth + 1);
      }
    }
  };
  walk(CW.tree || [], 0);
  CW.flat = rows;
  return rows;
}
async function cwReloadTree(initial = false) {
  if (!CW.current) { CW.tree = []; CW.flat = []; cwRenderTree(); return; }
  try {
    const res = await cwPost('tree', { id: CW.current.id, showHidden: CW.showHidden });
    CW.tree = res.tree || [];
    const note = cwEl('cw-tree-note');
    if (res.truncated) cwMsg(note, res.message || 'Tree is truncated.', 'is-error');
    else if (!initial) cwMsg(note, res.entries + ' entries' + (CW.showHidden ? ' (hidden shown)' : ''));
    else cwMsg(note, '');
    cwRenderTree();
  } catch (e) {
    cwMsg('cw-tree-note', e.message || 'Could not read the file tree.', 'is-error');
  }
}
function cwFocusTreeRow(path) {
  for (const node of $$('#cw-tree .cw-row')) {
    if (node.dataset.path === path) { try { node.focus(); } catch (e) { /* focus is optional */ } return; }
  }
}
function cwRenderTree() {
  const box = cwEl('cw-tree');
  if (!box) return;
  box.textContent = '';
  if (!CW.current) {
    box.append(el('p', { class: 'cw-note cw-tree-empty' }, 'No project open yet.'));
    return;
  }
  const rows = cwTreeIndex();
  if (!rows.length) {
    box.append(el('p', { class: 'cw-note cw-tree-empty' }, 'This folder is empty. Use + File or + Folder to add something.'));
    return;
  }
  if (!CW.treeFocus || !rows.some(r => r.node.path === CW.treeFocus)) CW.treeFocus = rows[0].node.path;
  for (const row of rows) {
    const n = row.node;
    const isDir = n.type === 'dir';
    const expanded = isDir && !n.ignored && n.children && n.children.length && CW.expanded.has(n.path);
    const hasKids = isDir && !n.ignored && n.children && n.children.length > 0;
    const activeFile = !isDir && n.path === CW.active;
    const cls = ['cw-row'];
    if (isDir) cls.push('is-dir');
    if (n.hidden) cls.push('is-hidden-file');
    if (n.ignored) cls.push('is-ignored');
    if (activeFile) cls.push('is-active');
    if (n.path === CW.treeFocus) cls.push('is-focus');
    const chevron = el('span', { class: 'cw-row-chevron', html: isDir ? (expanded ? CW_ICONS.chevronDown : (hasKids || n.ignored ? CW_ICONS.chevronRight : '')) : '' });
    const icon = el('span', { class: 'cw-row-icon', html: isDir ? (expanded ? CW_ICONS.folderOpen : CW_ICONS.folder) : CW_ICONS.file });
    const name = el('span', { class: 'cw-row-name' }, n.name + (isDir ? '/' : ''));
    const badge = n.ignored ? el('span', { class: 'cw-row-badge' }, 'ignored') : (n.link ? el('span', { class: 'cw-row-badge' }, 'link') : null);
    const acts = el('span', { class: 'cw-row-actions' });
    if (isDir && !n.ignored) {
      acts.append(
        el('button', { class: 'cw-row-act', type: 'button', title: 'New file in ' + n.name, 'aria-label': 'New file in ' + n.name, html: CW_ICONS.filePlus, onclick: (ev) => { ev.stopPropagation(); cwPromptNewEntry(n.path, 'file'); } }),
        el('button', { class: 'cw-row-act', type: 'button', title: 'New folder in ' + n.name, 'aria-label': 'New folder in ' + n.name, html: CW_ICONS.folderPlus, onclick: (ev) => { ev.stopPropagation(); cwPromptNewEntry(n.path, 'folder'); } })
      );
    }
    acts.append(
      el('button', { class: 'cw-row-act', type: 'button', title: 'Rename ' + n.name + ' (F2)', 'aria-label': 'Rename ' + n.name, html: CW_ICONS.pencil, onclick: (ev) => { ev.stopPropagation(); cwPromptRename(n); } }),
      el('button', { class: 'cw-row-act', type: 'button', title: 'Delete ' + n.name + ' (Delete)', 'aria-label': 'Delete ' + n.name, html: CW_ICONS.trash, onclick: (ev) => { ev.stopPropagation(); cwConfirmDelete(n); } })
    );
    const rowEl = el('div', {
      class: cls.join(' '), role: 'treeitem', 'aria-level': String(row.depth + 1),
      'aria-expanded': isDir ? (expanded ? 'true' : 'false') : null,
      'aria-selected': activeFile ? 'true' : 'false',
      dataset: { path: n.path, type: n.type },
      tabindex: n.path === CW.treeFocus ? '0' : '-1'
    },
      el('span', { class: 'cw-row-indent', style: 'width:' + (row.depth * 12) + 'px' }), chevron, icon, name, badge, acts);
    rowEl.addEventListener('click', (ev) => { if (ev.target.closest('.cw-row-act')) return; cwTreeActivate(n); });
    box.append(rowEl);
  }
}
function cwTreeActivate(n) {
  CW.treeFocus = n.path;
  if (n.type === 'dir') {
    if (n.ignored) { cwMsg('cw-tree-note', 'Ignored folder (node_modules, .git, __pycache__, .venv) is not walked.'); return; }
    if (!n.children || !n.children.length) return;
    if (CW.expanded.has(n.path)) CW.expanded.delete(n.path); else CW.expanded.add(n.path);
    cwRenderTree();
    cwFocusTreeRow(n.path);
    return;
  }
  cwOpenFile(n.path).then(() => cwRenderTree()).catch(e => showToast(e.message || 'Could not open the file', true));
}
function cwTreeKeydown(ev) {
  const rows = CW.flat;
  if (!rows.length) return;
  let idx = rows.findIndex(r => r.node.path === CW.treeFocus);
  if (idx < 0) idx = 0;
  const cur = rows[idx];
  const move = (next) => {
    ev.preventDefault();
    const r = rows[Math.max(0, Math.min(rows.length - 1, next))];
    CW.treeFocus = r.node.path;
    cwRenderTree();
    cwFocusTreeRow(CW.treeFocus);
  };
  if (ev.key === 'ArrowDown') { move(idx + 1); return; }
  if (ev.key === 'ArrowUp') { move(idx - 1); return; }
  if (ev.key === 'Home') { move(0); return; }
  if (ev.key === 'End') { move(rows.length - 1); return; }
  if (ev.key === 'ArrowRight') {
    ev.preventDefault();
    const n = cur.node;
    if (n.type === 'dir' && !n.ignored && n.children && n.children.length) {
      if (!CW.expanded.has(n.path)) { CW.expanded.add(n.path); cwRenderTree(); cwFocusTreeRow(n.path); }
      else if (idx + 1 < rows.length && rows[idx + 1].depth > cur.depth) {
        CW.treeFocus = rows[idx + 1].node.path;
        cwRenderTree();
        cwFocusTreeRow(CW.treeFocus);
      }
    }
    return;
  }
  if (ev.key === 'ArrowLeft') {
    ev.preventDefault();
    const n = cur.node;
    if (n.type === 'dir' && CW.expanded.has(n.path)) { CW.expanded.delete(n.path); cwRenderTree(); cwFocusTreeRow(n.path); }
    else if (cur.depth > 0) {
      for (let i = idx - 1; i >= 0; i--) {
        if (rows[i].depth < cur.depth) { CW.treeFocus = rows[i].node.path; cwRenderTree(); cwFocusTreeRow(CW.treeFocus); break; }
      }
    }
    return;
  }
  if (ev.key === 'Enter') { ev.preventDefault(); cwTreeActivate(cur.node); return; }
  if (ev.key === 'F2') { ev.preventDefault(); cwPromptRename(cur.node); return; }
  if (ev.key === 'Delete') { ev.preventDefault(); cwConfirmDelete(cur.node); return; }
}

/* ----- editor ----- */

function cwInitEditor() {
  if (CW.cmMode !== 'none') return;
  const host = cwEl('cw-cm-host');
  if (window.BubbaCM && typeof window.BubbaCM.create === 'function' && host) {
    try {
      CW.cm = window.BubbaCM.create({
        parent: host,
        doc: '',
        lang: '',
        onChange: (text) => cwEditorChanged(text),
        onCursor: (info) => cwEditorCursor(info),
        onSave: () => { cwSaveActive(); }
      });
      CW.cmMode = 'codemirror';
      return;
    } catch (e) { CW.cm = null; }
  }
  CW.cmMode = 'textarea';
  const ta = cwEl('cw-textarea');
  ta.addEventListener('input', () => { cwEditorChanged(ta.value); cwUpdateGutter(ta.value); });
  ta.addEventListener('keydown', cwTextareaKeydown);
  ta.addEventListener('keyup', cwTextareaCursor);
  ta.addEventListener('click', cwTextareaCursor);
  ta.addEventListener('select', cwTextareaCursor);
  ta.addEventListener('scroll', () => { const g = cwEl('cw-gutter'); if (g) g.scrollTop = ta.scrollTop; });
}
function cwActiveTab() { return CW.openTabs.find(t => t.path === CW.active) || null; }
function cwEditorChanged(text) {
  const tab = cwActiveTab();
  if (!tab) return;
  tab.content = text;
  if (CW.cmMode === 'codemirror' && CW.cm) tab.state = CW.cm.getState();
  const dirty = text !== tab.saved;
  if (dirty !== tab.dirty) { tab.dirty = dirty; cwUpdateDirtyMark(tab); cwUpdateToolbar(); }
  tab.size = CW_ENC.encode(text).length;
  cwUpdateStatus();
}
function cwEditorCursor(info) {
  const tab = cwActiveTab();
  if (!tab) return;
  tab.cursor = { line: info.line || 1, col: info.col || 1 };
  cwUpdateStatus();
  cwContextMaybeChanged();
}
function cwTextareaKeydown(ev) {
  const ta = ev.target;
  if (ev.key === 'Tab' && !ev.ctrlKey && !ev.altKey && !ev.metaKey) {
    ev.preventDefault();
    ta.setRangeText('    ', ta.selectionStart, ta.selectionEnd, 'end');
    ta.dispatchEvent(new Event('input'));
    return;
  }
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (ev.key === 's' || ev.key === 'S')) {
    ev.preventDefault();
    cwSaveActive();
    return;
  }
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (ev.key === 'f' || ev.key === 'F')) {
    ev.preventDefault();
    cwOpenFind();
    return;
  }
  if (ev.key === 'Escape' && !cwEl('cw-findbar').hidden) { ev.preventDefault(); cwCloseFind(); }
}
function cwTextareaCursor() {
  const tab = cwActiveTab();
  if (!tab) return;
  if (CW.cmMode === 'codemirror') return;
  const ta = cwEl('cw-textarea');
  const pos = ta.selectionStart || 0;
  const before = ta.value.slice(0, pos);
  const line = before.split('\n').length;
  const lastNl = before.lastIndexOf('\n');
  const col = pos - lastNl;
  tab.cursor = { line, col };
  cwUpdateStatus();
  cwContextMaybeChanged();
}
function cwUpdateGutter(text) {
  const g = cwEl('cw-gutter');
  if (!g) return;
  const lines = String(text || '').split('\n').length;
  let s = '';
  for (let i = 1; i <= lines; i++) s += i + '\n';
  g.textContent = s;
}
function cwUpdateDirtyMark(tab) {
  for (const node of $$('#cw-tabs .cw-tab')) {
    if (node.dataset.path !== tab.path) continue;
    const dot = node.querySelector('.cw-tab-dirty');
    if (dot) dot.hidden = !tab.dirty;
    node.title = tab.path + (tab.dirty ? ' (unsaved changes)' : '');
  }
}
function cwUpdateToolbar() {
  const tab = cwActiveTab();
  const pathEl = cwEl('cw-editor-path');
  const dirty = cwEl('cw-editor-dirty');
  if (pathEl) pathEl.textContent = tab ? tab.path : 'No file open';
  if (dirty) dirty.hidden = !(tab && tab.dirty);
  const save = cwEl('cw-save');
  if (save) save.disabled = !tab;
}
function cwUpdateStatus() {
  const tab = cwActiveTab();
  const pathEl = cwEl('cw-status-path');
  const posEl = cwEl('cw-status-pos');
  const sizeEl = cwEl('cw-status-size');
  const typeEl = cwEl('cw-status-type');
  if (!pathEl) return;
  if (!tab) {
    pathEl.textContent = 'No file open';
    pathEl.title = '';
    posEl.textContent = 'Ln 1, Col 1';
    sizeEl.textContent = '';
    typeEl.textContent = '';
    return;
  }
  pathEl.textContent = tab.path;
  pathEl.title = CW.current ? (CW.current.path.replace(/[\\/]+$/, '') + '\\' + tab.path.replace(/\//g, '\\')) : tab.path;
  posEl.textContent = 'Ln ' + (tab.cursor.line || 1) + ', Col ' + (tab.cursor.col || 1);
  sizeEl.textContent = fmtBytes(tab.size || 0);
  typeEl.textContent = tab.type || cwTypeLabel(tab.path);
}
function cwRenderTabs() {
  const box = cwEl('cw-tabs');
  if (!box) return;
  box.textContent = '';
  if (!CW.openTabs.length) {
    box.append(el('span', { class: 'cw-tabs-empty' }, CW.current ? 'No open files' : 'No project open'));
    return;
  }
  for (const tab of CW.openTabs) {
    const name = cwBaseName(tab.path);
    const active = tab.path === CW.active;
    const tabEl = el('div', {
      class: 'cw-tab', role: 'tab', 'aria-selected': active ? 'true' : 'false', tabindex: active ? '0' : '-1',
      title: tab.path + (tab.dirty ? ' (unsaved changes)' : ''), dataset: { path: tab.path }
    },
      el('span', { class: 'cw-tab-name' }, name),
      el('span', { class: 'cw-tab-dirty', 'aria-label': 'Unsaved changes', hidden: !tab.dirty }, '\u25CF'),
      el('button', { class: 'cw-tab-close', type: 'button', title: 'Close ' + name, 'aria-label': 'Close ' + name, onclick: (ev) => { ev.stopPropagation(); cwCloseTab(tab.path); } }, '\u00D7')
    );
    tabEl.addEventListener('click', () => {
      if (CW.active === tab.path) return;
      CW.active = tab.path;
      cwAttachActive(); cwRenderTabs(); cwRenderTree(); cwSaveStateSoon();
    });
    tabEl.addEventListener('mousedown', (ev) => { if (ev.button === 1) { ev.preventDefault(); cwCloseTab(tab.path); } });
    box.append(tabEl);
  }
}
function cwFocusTab(path) {
  for (const node of $$('#cw-tabs .cw-tab')) {
    if (node.dataset.path === path) { try { node.focus(); } catch (e) { /* focus is optional */ } return; }
  }
}
function cwTabsKeydown(ev) {
  const tabs = CW.openTabs;
  if (!tabs.length) return;
  let idx = tabs.findIndex(t => t.path === CW.active);
  if (idx < 0) idx = 0;
  let next = null;
  if (ev.key === 'ArrowRight') next = (idx + 1) % tabs.length;
  else if (ev.key === 'ArrowLeft') next = (idx - 1 + tabs.length) % tabs.length;
  else if (ev.key === 'Home') next = 0;
  else if (ev.key === 'End') next = tabs.length - 1;
  if (next === null) return;
  ev.preventDefault();
  CW.active = tabs[next].path;
  cwAttachActive(); cwRenderTabs(); cwRenderTree(); cwSaveStateSoon();
  cwFocusTab(CW.active);
}
function cwExpandParents(path) {
  const parts = String(path || '').split('/');
  parts.pop();
  let acc = '';
  for (const p of parts) { acc = acc ? acc + '/' + p : p; CW.expanded.add(acc); }
}
async function cwOpenFile(path, opts = {}) {
  if (!CW.current) { showToast('Open or create a project first.', true); return null; }
  const hit = CW.openTabs.find(t => t.path === path);
  if (hit) {
    if (!opts.silent) { CW.active = path; cwAttachActive(); cwRenderTabs(); cwRenderTree(); cwSaveStateSoon(); }
    return hit;
  }
  const res = await cwPost('read', { id: CW.current.id, path });
  const tab = {
    path: res.path || path, content: res.content, saved: res.content, dirty: false, state: null,
    cursor: { line: 1, col: 1 }, size: res.size, type: res.type || cwTypeLabel(path)
  };
  CW.openTabs.push(tab);
  if (Number(res.size) > 2 * 1024 * 1024) {
    const noteTxt = 'This file is large (' + fmtBytes(res.size) + '). The editor opened the whole file; very large files can be slow.';
    cwSetNote(noteTxt);
    showToast(noteTxt);
  }
  cwExpandParents(tab.path);
  if (!opts.silent) {
    CW.active = tab.path;
    cwAttachActive(); cwRenderTabs(); cwRenderTree(); cwUpdateStatus();
    cwSaveStateSoon();
    cwSetNote('');
  }
  return tab;
}
function cwAttachActive() {
  cwInitEditor();
  const diff = cwEl('cw-diff');
  if (diff) diff.hidden = true;
  CW.diffOpen = '';
  const tab = cwActiveTab();
  const empty = cwEl('cw-editor-empty');
  const cmHost = cwEl('cw-cm-host');
  const taWrap = cwEl('cw-textarea-wrap');
  const ta = cwEl('cw-textarea');
  const findbar = cwEl('cw-findbar');
  if (findbar) findbar.hidden = true;
  CW.findMatches = [];
  CW.findPos = -1;
  if (!tab) {
    if (empty) empty.hidden = false;
    if (cmHost) cmHost.hidden = true;
    if (taWrap) taWrap.hidden = true;
    cwRenderContextChip();
    cwUpdateToolbar();
    cwUpdateStatus();
    return;
  }
  if (empty) empty.hidden = true;
  if (CW.cmMode === 'codemirror' && CW.cm) {
    if (cmHost) cmHost.hidden = false;
    if (taWrap) taWrap.hidden = true;
    if (!tab.state) tab.state = CW.cm.makeState(tab.content, tab.path);
    CW.cm.setState(tab.state);
    try { CW.cm.focus(); } catch (e) { /* focus is optional */ }
  } else {
    if (cmHost) cmHost.hidden = true;
    if (taWrap) taWrap.hidden = false;
    ta.value = tab.content;
    cwUpdateGutter(tab.content);
    try { ta.focus(); } catch (e) { /* focus is optional */ }
  }
  cwUpdateToolbar();
  cwUpdateStatus();
  cwRenderContextChip();
}
async function cwSaveActive() {
  const tab = cwActiveTab();
  if (!tab || !CW.current) return;
  if (!tab.dirty) { cwSetNote('No changes to save.'); return; }
  try {
    const res = await cwPost('write', { id: CW.current.id, path: tab.path, content: tab.content });
    tab.saved = tab.content;
    tab.dirty = false;
    tab.size = res.size;
    tab.type = res.type || tab.type;
    cwUpdateDirtyMark(tab);
    cwUpdateToolbar();
    cwUpdateStatus();
    cwSetNote('Saved ' + tab.path + ' (' + fmtBytes(res.size) + ')');
    showToast('Saved ' + tab.path);
  } catch (e) {
    cwSetNote('Save failed: ' + (e.message || 'error'));
    showToast(e.message || 'Could not save the file', true);
  }
}
function cwCloseTab(path, force = false) {
  const tab = CW.openTabs.find(t => t.path === path);
  if (!tab) return;
  const drop = () => {
    const idx = CW.openTabs.findIndex(t => t.path === path);
    if (idx < 0) return;
    CW.openTabs.splice(idx, 1);
    if (CW.active === path) {
      const next = CW.openTabs[Math.min(idx, CW.openTabs.length - 1)];
      CW.active = next ? next.path : '';
      cwAttachActive();
    }
    cwRenderTabs(); cwRenderTree(); cwUpdateStatus(); cwSaveStateSoon();
  };
  if (tab.dirty && !force) {
    cwOpenConfirm({ title: 'Close without saving?', text: tab.path + ' has unsaved changes. Close it and lose them?', okLabel: 'Close without saving', onOk: drop });
    return;
  }
  drop();
}
function cwSetTextareaCursor(line, col) {
  const ta = cwEl('cw-textarea');
  if (!ta) return;
  const lines = ta.value.split('\n');
  const ln = Math.max(1, Math.min(lines.length, line));
  let offset = 0;
  for (let i = 0; i < ln - 1; i++) offset += lines[i].length + 1;
  const pos = offset + Math.max(0, Math.min(lines[ln - 1].length, col - 1));
  ta.focus();
  ta.setSelectionRange(pos, pos);
  ta.scrollTop = Math.max(0, (ln - 3) * 21);
  const tab = cwActiveTab();
  if (tab) tab.cursor = { line: ln, col: pos - offset + 1 };
  cwUpdateStatus();
}
async function cwOpenFileAt(path, line, col) {
  try {
    const tab = await cwOpenFile(path);
    if (!tab) return;
    cwRenderTabs(); cwRenderTree();
    const ln = Math.max(1, Number(line) || 1);
    const cl = Math.max(1, Number(col) || 1);
    if (CW.cmMode === 'codemirror' && CW.cm) {
      CW.cm.setCursor(ln, cl);
      CW.cm.focus();
      tab.cursor = { line: ln, col: cl };
      tab.state = CW.cm.getState();
    } else {
      cwSetTextareaCursor(ln, cl);
    }
    cwUpdateStatus();
    cwSetNote('Opened ' + path + ' at line ' + ln);
  } catch (e) {
    showToast(e.message || 'Could not open the file', true);
  }
}
function cwOpenFind() {
  if (!cwActiveTab()) { cwSetNote('Open a file first.'); return; }
  if (CW.cmMode === 'codemirror' && CW.cm) {
    try { CW.cm.openSearch(); } catch (e) { /* search panel is optional */ }
    return;
  }
  const bar = cwEl('cw-findbar');
  bar.hidden = false;
  const inp = cwEl('cw-find-input');
  inp.focus();
  inp.select();
  cwRunFind(0);
}
function cwCloseFind() {
  cwEl('cw-findbar').hidden = true;
  if (CW.cmMode === 'textarea') { try { cwEl('cw-textarea').focus(); } catch (e) { /* focus is optional */ } }
}
function cwRunFind(dir) {
  if (CW.cmMode !== 'textarea') return;
  const ta = cwEl('cw-textarea');
  const q = cwEl('cw-find-input').value;
  const note = cwEl('cw-find-note');
  if (!q) { CW.findMatches = []; CW.findPos = -1; note.textContent = ''; return; }
  const hay = ta.value.toLowerCase();
  const needle = q.toLowerCase();
  const matches = [];
  let from = 0;
  while (matches.length < 5000) {
    const at = hay.indexOf(needle, from);
    if (at < 0) break;
    matches.push(at);
    from = at + Math.max(1, needle.length);
  }
  CW.findMatches = matches;
  if (!matches.length) { CW.findPos = -1; note.textContent = 'No matches'; return; }
  if (dir === 0) {
    const cur = ta.selectionStart;
    let idx = matches.findIndex(m => m >= cur);
    if (idx < 0) idx = 0;
    CW.findPos = idx;
  } else {
    CW.findPos = CW.findPos <= 0 && dir < 0 ? matches.length - 1 : (CW.findPos + dir + matches.length) % matches.length;
  }
  const at = matches[CW.findPos];
  const lineNo = ta.value.slice(0, at).split('\n').length;
  ta.setSelectionRange(at, at + q.length);
  ta.scrollTop = Math.max(0, (lineNo - 3) * 21);
  note.textContent = (CW.findPos + 1) + ' of ' + matches.length;
  cwTextareaCursor();
  ta.focus();
}

/* ----- entry actions ----- */

function cwPromptNewEntry(parentPath, kind) {
  if (!CW.current) { showToast('Open a project first.', true); return; }
  const where = parentPath ? parentPath : 'the project root';
  cwOpenPrompt({
    title: kind === 'folder' ? 'New folder' : 'New file',
    text: 'Inside ' + where + ' (' + CW.current.name + ').',
    label: kind === 'folder' ? 'Folder name' : 'File name',
    value: '',
    okLabel: 'Create',
    onOk: async (value) => {
      const res = await cwPost('create', { id: CW.current.id, path: parentPath, name: String(value || '').trim(), kind });
      if (parentPath) CW.expanded.add(parentPath);
      await cwReloadTree(true);
      CW.treeFocus = res.path;
      cwRenderTree();
      cwFocusTreeRow(res.path);
      if (kind === 'file') { await cwOpenFile(res.path); cwSetNote('Created ' + res.path); }
      else cwSetNote('Created folder ' + res.path);
      showToast('Created ' + res.path);
      return true;
    }
  });
}
function cwRemapPathList(oldPath, newPath) {
  if (oldPath === newPath) return;
  const remap = (p) => p === oldPath ? newPath : (p.startsWith(oldPath + '/') ? newPath + p.slice(oldPath.length) : p);
  for (const t of CW.openTabs) t.path = remap(t.path);
  CW.active = remap(CW.active);
  const nextExp = new Set();
  for (const e of CW.expanded) nextExp.add(remap(e));
  CW.expanded = nextExp;
  CW.treeFocus = remap(CW.treeFocus);
  cwRenderTabs();
  cwAttachActive();
  cwRenderContextChip();
  cwUpdateStatus();
  cwSaveStateSoon();
}
function cwPromptRename(node) {
  if (!CW.current) return;
  const isDir = node.type === 'dir';
  cwOpenPrompt({
    title: 'Rename ' + (isDir ? 'folder' : 'file'),
    text: 'Current path: ' + node.path,
    label: 'New name',
    value: node.name,
    okLabel: 'Rename',
    onOk: async (value) => {
      const newName = String(value || '').trim();
      if (newName === node.name) return true;
      const res = await cwPost('rename', { id: CW.current.id, path: node.path, newName });
      cwRemapPathList(res.oldPath, res.path);
      await cwReloadTree(true);
      CW.treeFocus = res.path;
      cwRenderTree();
      cwFocusTreeRow(res.path);
      cwSetNote('Renamed to ' + res.path);
      showToast('Renamed to ' + res.path);
      return true;
    }
  });
}
function cwConfirmDelete(node) {
  if (!CW.current) return;
  const isDir = node.type === 'dir';
  cwOpenConfirm({
    title: 'Delete ' + (isDir ? 'folder' : 'file') + '?',
    text: 'Delete ' + node.path + ' from this project? ' + (isDir ? 'Everything inside the folder is deleted. ' : '') + 'This cannot be undone.',
    okLabel: 'Delete',
    onOk: async () => {
      await cwPost('delete', { id: CW.current.id, path: node.path });
      const gone = (p) => p === node.path || p.startsWith(node.path + '/');
      const activeGone = gone(CW.active);
      CW.openTabs = CW.openTabs.filter(t => !gone(t.path));
      if (activeGone) CW.active = '';
      for (const p of Array.from(CW.expanded)) { if (gone(p)) CW.expanded.delete(p); }
      if (gone(CW.treeFocus)) CW.treeFocus = '';
      await cwReloadTree(true);
      cwRenderTabs();
      if (activeGone) cwAttachActive();
      cwRenderContextChip();
      cwUpdateStatus();
      cwSaveStateSoon();
      cwSetNote('Deleted ' + node.path);
      showToast('Deleted ' + node.path);
    }
  });
}

/* ----- per-project memory ----- */

async function cwOpenMemory() {
  if (!CW.current) { showToast('Open a project first.', true); return; }
  const note = cwEl('cw-memory-note');
  const input = cwEl('cw-memory-input');
  cwMsg(note, 'Reading BUBBA.md...');
  try {
    const res = await fetchJson('/api/coding/memory?id=' + encodeURIComponent(CW.current.id));
    input.value = res.exists ? res.content : (res.template || '');
    cwEl('cw-memory-text').textContent = res.exists
      ? ('This is the project file BUBBA.md of ' + CW.current.name + '. Save it to keep the text in the file and add or update one memory row under the label project:' + CW.current.id + '.')
      : ('BUBBA.md is missing in ' + CW.current.name + '. Saving creates the file and one memory row under the label project:' + CW.current.id + '.');
    cwMsg(note, res.memoryFactId ? ('Memory row id: ' + res.memoryFactId + '. Session label: project:' + CW.current.id) : ('No memory row saved yet. Session label: project:' + CW.current.id));
    cwShowDialog('cw-memory-dialog');
    setTimeout(() => { try { input.focus(); } catch (e) { /* focus is optional */ } }, 20);
  } catch (e) {
    showToast(e.message || 'Could not read BUBBA.md', true);
  }
}
async function cwSaveMemory() {
  if (!CW.current) return;
  const input = cwEl('cw-memory-input');
  const note = cwEl('cw-memory-note');
  cwMsg(note, 'Saving BUBBA.md and the memory row...');
  try {
    const res = await cwPost('memory', { id: CW.current.id, content: input.value });
    const mem = res.memory || {};
    cwMsg(note, res.note || 'BUBBA.md saved.', mem.saved ? 'is-ok' : 'is-error');
    showToast(res.note || 'BUBBA.md saved.', !mem.saved);
    const tab = CW.openTabs.find(t => t.path === res.path);
    if (tab && !tab.dirty) {
      tab.content = input.value;
      tab.saved = input.value;
      tab.size = res.size;
      tab.state = null;
      if (CW.active === tab.path) cwAttachActive();
    }
    await cwReloadTree(true);
  } catch (e) {
    cwMsg(note, e.message || 'Could not save BUBBA.md', 'is-error');
    showToast(e.message || 'Could not save BUBBA.md', true);
  }
}

/* ----- search ----- */

function cwSetSideTool(tool) {
  CW.sideTool = (tool === 'search' || tool === 'changes') ? tool : 'files';
  if (CW.sidebarCollapsed) { CW.sidebarCollapsed = false; cwApplyLayout(); cwSaveStateSoon(); }
  for (const key of ['files', 'search', 'changes']) {
    const on = CW.sideTool === key;
    const btn = cwEl('cw-tool-' + key);
    if (btn) {
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    const pane = cwEl('cw-' + key + '-pane');
    if (pane) pane.hidden = !on;
  }
  if (CW.sideTool === 'search') { try { (CW.searchMode === 'content' ? cwEl('cw-content-input') : cwEl('cw-name-input')).focus(); } catch (e) { /* focus is optional */ } }
  if (CW.sideTool === 'changes') cwLoadChanges();
}
function cwSetSearchMode(mode) {
  CW.searchMode = mode === 'content' ? 'content' : 'files';
  cwEl('cw-search-mode-files').classList.toggle('is-active', CW.searchMode === 'files');
  cwEl('cw-search-mode-content').classList.toggle('is-active', CW.searchMode === 'content');
  cwEl('cw-search-mode-files').setAttribute('aria-pressed', CW.searchMode === 'files' ? 'true' : 'false');
  cwEl('cw-search-mode-content').setAttribute('aria-pressed', CW.searchMode === 'content' ? 'true' : 'false');
  cwEl('cw-name-search').hidden = CW.searchMode !== 'files';
  cwEl('cw-content-search').hidden = CW.searchMode !== 'content';
  try { (CW.searchMode === 'content' ? cwEl('cw-content-input') : cwEl('cw-name-input')).focus(); } catch (e) { /* focus is optional */ }
}
function cwNameSearchSoon() {
  clearTimeout(CW.nameTimer);
  CW.nameTimer = setTimeout(cwNameSearch, 140);
}
async function cwNameSearch() {
  const query = cwEl('cw-name-input').value.trim();
  const box = cwEl('cw-name-results');
  const note = cwEl('cw-name-note');
  if (!CW.current) { box.textContent = ''; cwMsg(note, 'Open a project first.'); return; }
  if (!query) { CW.nameResults = []; box.textContent = ''; cwMsg(note, 'Type a few letters. Enter opens the first match.'); return; }
  const seq = ++CW.nameSeq;
  if (CW.nameAbort) { try { CW.nameAbort.abort(); } catch (e) { /* already done */ } }
  const ctrl = new AbortController();
  CW.nameAbort = ctrl;
  cwMsg(note, 'Searching file names...');
  try {
    const res = await cwPost('search/files', { id: CW.current.id, query, showHidden: CW.showHidden }, { signal: ctrl.signal });
    if (seq !== CW.nameSeq) return;
    CW.nameResults = res.hits || [];
    CW.nameSel = 0;
    cwRenderNameResults(res);
  } catch (e) {
    if (e && e.name === 'AbortError') return;
    if (seq !== CW.nameSeq) return;
    CW.nameResults = [];
    box.textContent = '';
    cwMsg(note, e.message || 'File name search failed.', 'is-error');
  }
}
function cwHighlightPath(path, positions) {
  const wrap = el('span', { class: 'cw-result-path' });
  const set = new Set(positions || []);
  const dir = cwDirName(path);
  if (dir) wrap.append(el('span', { class: 'cw-result-dir' }, dir));
  const base = cwBaseName(path);
  const baseStart = path.length - base.length;
  let buf = '';
  let bufMark = null;
  const flush = () => {
    if (!buf) return;
    if (bufMark) wrap.append(el('mark', {}, buf));
    else wrap.append(document.createTextNode(buf));
    buf = '';
  };
  for (let i = baseStart; i < path.length; i++) {
    const isMark = set.has(i);
    if (bufMark === null) bufMark = isMark;
    if (isMark !== bufMark) { flush(); bufMark = isMark; }
    buf += path[i];
  }
  flush();
  return wrap;
}
function cwRenderNameResults(res) {
  const box = cwEl('cw-name-results');
  const note = cwEl('cw-name-note');
  box.textContent = '';
  const hits = res.hits || [];
  if (!hits.length) { cwMsg(note, 'No file name matches "' + (res.query || '') + '".'); return; }
  cwMsg(note, hits.length + ' match' + (hits.length === 1 ? '' : 'es') + (res.truncated ? ' (showing the first ' + res.cap + ')' : '') + '. Enter opens the first match.');
  hits.forEach((h, i) => {
    const btn = el('button', {
      class: 'cw-result' + (i === CW.nameSel ? ' is-sel' : ''), type: 'button', role: 'option',
      title: h.path, dataset: { index: String(i) }
    }, cwHighlightPath(h.path, h.positions));
    btn.addEventListener('click', () => { cwOpenFileAt(h.path, 1, 1); });
    box.append(btn);
  });
}
function cwNameKeydown(ev) {
  if (ev.key === 'Enter') {
    ev.preventDefault();
    if (!CW.nameResults.length) { cwNameSearch(); return; }
    const pick = CW.nameResults[CW.nameSel] || CW.nameResults[0];
    if (pick) cwOpenFileAt(pick.path, 1, 1);
    return;
  }
  if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
    if (!CW.nameResults.length) return;
    ev.preventDefault();
    CW.nameSel = Math.max(0, Math.min(CW.nameResults.length - 1, CW.nameSel + (ev.key === 'ArrowDown' ? 1 : -1)));
    let selNode = null;
    $$('#cw-name-results .cw-result').forEach((n, i) => {
      const on = i === CW.nameSel;
      n.classList.toggle('is-sel', on);
      if (on) selNode = n;
    });
    if (selNode && selNode.scrollIntoView) selNode.scrollIntoView({ block: 'nearest' });
  }
}
async function cwRunContentSearch() {
  const note = cwEl('cw-content-note');
  const box = cwEl('cw-content-results');
  if (!CW.current) { cwMsg(note, 'Open a project first.'); return; }
  const query = cwEl('cw-content-input').value;
  if (!query) { cwMsg(note, 'Type the text to find first.', 'is-error'); return; }
  if (CW.contentAbort) { try { CW.contentAbort.abort(); } catch (e) { /* already done */ } }
  const seq = ++CW.contentSeq;
  const ctrl = new AbortController();
  CW.contentAbort = ctrl;
  CW.contentBusy = true;
  box.textContent = '';
  cwMsg(note, 'Searching...');
  try {
    const res = await cwPost('search/content', {
      id: CW.current.id, query,
      regex: cwEl('cw-content-regex').checked,
      caseSensitive: cwEl('cw-content-case').checked,
      include: cwEl('cw-content-include').value,
      exclude: cwEl('cw-content-exclude').value
    }, { signal: ctrl.signal });
    if (seq !== CW.contentSeq) return;
    CW.contentBusy = false;
    CW.contentHits = res.hits || [];
    CW.contentShown = 0;
    CW.contentRes = res;
    cwRenderContentResults(res);
  } catch (e) {
    if (e && e.name === 'AbortError') return;
    if (seq !== CW.contentSeq) return;
    CW.contentBusy = false;
    cwMsg(note, e.message || 'Content search failed.', 'is-error');
  }
}
function cwCancelContentSearch() {
  CW.contentSeq += 1;
  if (CW.contentAbort) { try { CW.contentAbort.abort(); } catch (e) { /* already done */ } CW.contentAbort = null; }
  CW.contentBusy = false;
  cwMsg('cw-content-note', 'Search cancelled.');
}
const CW_CONTENT_PAGE = 2000;
function cwRenderContentResults(res) {
  const box = cwEl('cw-content-results');
  const note = cwEl('cw-content-note');
  box.textContent = '';
  const hits = res.hits || [];
  if (!hits.length) { cwMsg(note, 'No matches for "' + res.query + '".'); return; }
  const total = typeof res.total === 'number' ? res.total : hits.length;
  const engineText = res.engine === 'ripgrep' ? 'ripgrep' : 'plain Python scan';
  const text = total + ' match' + (total === 1 ? '' : 'es') + ' in ' + (res.files || 0) + ' file' + ((res.files || 0) === 1 ? '' : 's') + ' (' + engineText + ').';
  cwMsg(note, text, '');
  CW.contentCounts = new Map();
  for (const h of hits) CW.contentCounts.set(h.path, (CW.contentCounts.get(h.path) || 0) + 1);
  CW.contentShown = 0;
  cwAppendContentPage();
}
function cwAppendContentPage() {
  const box = cwEl('cw-content-results');
  const hits = CW.contentHits || [];
  const start = CW.contentShown || 0;
  const end = Math.min(hits.length, start + CW_CONTENT_PAGE);
  if (end <= start) return;
  const frag = document.createDocumentFragment();
  const counts = CW.contentCounts || new Map();
  let curPath = null;
  let head = null;
  for (let i = start; i < end; i++) {
    const h = hits[i];
    if (h.path !== curPath) {
      curPath = h.path;
      head = el('div', { class: 'cw-group-head' }, el('span', {}, h.path), el('span', {}, String(counts.get(curPath) || 1)));
      frag.append(head);
    }
    const btn = el('button', { class: 'cw-hit', type: 'button', title: h.path + ' line ' + h.line },
      el('span', { class: 'cw-hit-ln' }, String(h.line)),
      el('span', { class: 'cw-hit-text' }, h.text || ''));
    btn.addEventListener('click', () => cwOpenFileAt(h.path, h.line, h.col || 1));
    frag.append(btn);
  }
  box.append(frag);
  CW.contentShown = end;
}
function cwContentResultsScrolled() {
  const box = cwEl('cw-content-results');
  if (!box || !CW.contentHits || (CW.contentShown || 0) >= CW.contentHits.length) return;
  if (box.scrollTop + box.clientHeight >= box.scrollHeight - 200) cwAppendContentPage();
}

/* ----- coding chat, change log and diff (pass 99) ----- */

function cwChatCtx() {
  return { getChatId: () => CW.chatId, tab: 'coding', projectId: CW.current ? CW.current.id : null,
           votes: CW.chatVotes, summaryElId: null };
}
function cwResetCodingChatBox() {
  const box = cwEl('cw-chat-messages');
  if (!box) return;
  box.textContent = '';
  box.append(el('div', { class: 'cw-chat-empty', id: 'cw-chat-empty' },
    el('div', { class: 'cw-chat-empty-mark', 'aria-hidden': 'true' }, 'B'),
    el('h3', {}, 'Ask about this project'),
    el('p', {}, 'Bubba can read and change files in the open project through tools. Every change shows in the Change log with Keep and Undo.')
  ));
}
function cwCurrentSelection() {
  const tab = cwActiveTab();
  if (!tab) return null;
  if (CW.cmMode === 'codemirror' && CW.cm) {
    try {
      const st = CW.cm.getState();
      const r = st.selection.main;
      if (!r || r.empty) return null;
      const from = Math.min(r.from, r.to);
      const to = Math.max(r.from, r.to);
      return { startLine: st.doc.lineAt(from).number, endLine: st.doc.lineAt(to).number, text: st.sliceDoc(from, to) };
    } catch (e) { return null; }
  }
  const ta = cwEl('cw-textarea');
  if (!ta) return null;
  const a = ta.selectionStart || 0;
  const b = ta.selectionEnd || 0;
  if (a === b) return null;
  const value = ta.value || '';
  const from = Math.min(a, b), to = Math.max(a, b);
  return { startLine: value.slice(0, from).split('\n').length, endLine: value.slice(0, to).split('\n').length,
           text: value.slice(from, to) };
}
function cwContextMaybeChanged() {
  const tab = cwActiveTab();
  const sel = cwCurrentSelection();
  const sig = (tab ? tab.path : '') + '|' + (sel ? sel.startLine + '-' + sel.endLine : '');
  if (sig !== CW.chatCtxSig) { CW.chatCtxSig = sig; CW.chatContextDismissed = false; }
  cwRenderContextChip();
}
function cwRenderContextChip() {
  const chip = cwEl('cw-chat-chip');
  const drop = cwEl('cw-chat-chip-drop');
  if (!chip) return;
  const tab = cwActiveTab();
  chip.classList.remove('is-off');
  if (!tab) {
    chip.textContent = 'No file open';
    chip.title = '';
    if (drop) drop.hidden = true;
    return;
  }
  if (CW.chatContextDismissed) {
    chip.textContent = 'Context dropped for the next message';
    chip.classList.add('is-off');
    chip.title = 'The open file and selection are not sent with the next message.';
    if (drop) drop.hidden = true;
    return;
  }
  const sel = cwCurrentSelection();
  chip.textContent = tab.path + (sel ? (' · lines ' + sel.startLine + '-' + sel.endLine) : '');
  chip.title = 'Sent with the next message: open file ' + tab.path
    + (sel ? (' and selected lines ' + sel.startLine + '-' + sel.endLine) : '') + ', plus BUBBA.md (capped).';
  if (drop) drop.hidden = false;
}
function cwRenderContextDetails() {
  const box = cwEl('cw-chat-context-details');
  if (!box) return;
  box.textContent = '';
  const ctx = CW.chatLastContext;
  if (!ctx) {
    box.append(el('p', { class: 'cw-chat-details-note' }, 'No reply yet. The context that was sent with the last reply shows here.'));
    return;
  }
  const caps = ctx.caps || {};
  const add = (label, note, text) => {
    box.append(el('div', { class: 'cw-chat-details-head' }, label));
    if (note) box.append(el('div', { class: 'cw-chat-details-note' }, note));
    box.append(el('pre', { class: 'cw-chat-details-text' }, text || '(empty)'));
  };
  if (ctx.open_file) {
    const note = ctx.open_file_error ? ('Error: ' + ctx.open_file_error)
      : ((ctx.open_file_chars || 0) + ' characters sent; cap ' + caps.open_file + (ctx.open_file_truncated ? ' (clipped to the cap)' : ''));
    add('Open file: ' + ctx.open_file, note, ctx.open_file_text);
  } else {
    add('Open file', 'No open file was sent.', '');
  }
  const sel = ctx.selection;
  if (sel && (sel.text || sel.chars)) {
    const lines = sel.startLine ? (' lines ' + sel.startLine + '-' + sel.endLine) : '';
    add('Selected text' + lines, (sel.chars || 0) + ' characters sent; cap ' + caps.selection + (sel.truncated ? ' (clipped to the cap)' : ''), sel.text);
  } else {
    add('Selected text', 'No text was selected.', '');
  }
  const mem = ctx.memory || {};
  add('Project memory (' + (mem.path || 'BUBBA.md') + ')',
    mem.exists ? ((mem.chars || 0) + ' characters sent; cap ' + caps.memory + (mem.truncated ? ' (clipped to the cap)' : ''))
      : 'BUBBA.md is missing in this project.', mem.text);
}
async function loadCwHist(append = false) {
  const box = cwEl('cw-hist-list');
  if (!box) return;
  if (!CW.current) {
    CW.histChats = []; CW.histTotal = 0; CW.histHasMore = false;
    renderCwHist();
    return;
  }
  const offset = append ? (CW.histChats || []).length : 0;
  try {
    const data = await fetchJson('/api/coding/chats?id=' + encodeURIComponent(CW.current.id)
      + '&limit=50&offset=' + offset + '&archived=' + (CW.histArchived ? '1' : '0'));
    const rows = Array.isArray(data.chats) ? data.chats : [];
    CW.histChats = append ? (CW.histChats || []).concat(rows) : rows;
    CW.histTotal = Number(data.total) || CW.histChats.length;
    CW.histHasMore = !!data.has_more;
    renderCwHist();
  } catch (e) { histNote('cw-hist-note', e.message || 'Could not read project chats', true); }
}

function renderCwHistProjects() {
  const box = cwEl('cw-hist-projects');
  if (!box) return;
  box.textContent = '';
  if (!(CW.projects || []).length) {
    box.append(el('p', { class: 'hist-empty' }, 'No projects yet.'));
    return;
  }
  for (const p of CW.projects) {
    const isCur = CW.current && CW.current.id === p.id;
    const row = el('div', { class: 'hist-proj-row' + (isCur ? ' is-active' : ''), role: 'listitem' },
      el('button', {
        type: 'button', class: 'hist-proj-pick', title: p.path,
        onclick: () => histPickProject(p)
      }, p.name + (p.exists === false ? ' (missing)' : '')),
      el('button', {
        type: 'button', class: 'hist-proj-pin',
        'aria-label': (p.pinned ? 'Unpin folder ' : 'Pin folder ') + p.name,
        onclick: (ev) => { ev.stopPropagation(); histPinProject(p, 'coding'); }
      }, p.pinned ? 'Unpin' : 'Pin'),
      el('button', {
        type: 'button', class: 'hist-proj-new',
        onclick: (ev) => { ev.stopPropagation(); histNewChatInProject(p); }
      }, 'New chat')
    );
    box.append(row);
  }
}

async function histPickProject(p) {
  if (CW.current && CW.current.id === p.id) return;
  if (CW.chatBusy) { showToast('Wait for the current reply to finish.', true); return; }
  const hit = (CW.projects || []).find(x => x.id === p.id);
  if (hit) await cwActivateProject(hit);
}

async function histNewChatInProject(p) {
  if (CW.chatBusy) { showToast('Wait for the current reply to finish.', true); return; }
  if (!CW.current || CW.current.id !== p.id) {
    const hit = (CW.projects || []).find(x => x.id === p.id);
    if (hit) await cwActivateProject(hit);
  }
  cwNewCodingChat();
  renderCwHist();
  const inp = cwEl('cw-chat-input');
  if (inp) { try { inp.focus(); } catch (e) { /* ok */ } }
}

function renderCwHist() {
  renderCwHistProjects();
  const box = cwEl('cw-hist-list');
  if (!box) return;
  box.textContent = '';
  const more = cwEl('cw-hist-more');
  if (more) more.hidden = !CW.histHasMore;
  const search = (cwEl('cw-hist-search') || {}).value || '';
  if (search.trim().length >= 2) return;
  if (!CW.current) {
    histNote('cw-hist-note', 'Open a project to see its chats.');
    box.append(el('p', { class: 'hist-empty' }, 'No project open.'));
    return;
  }
  const chats = CW.histChats || [];
  histNote('cw-hist-note', CW.histArchived
    ? ('Archived chats: ' + chats.length + '. Restore brings a chat back with its messages.')
    : (chats.length ? ('Chats in ' + CW.current.name + ': ' + chats.length + ' of ' + CW.histTotal)
      : 'No saved chats in this project yet.'));
  if (!chats.length) {
    box.append(el('p', { class: 'hist-empty' }, CW.histArchived ? 'No archived chats.' : 'Start a chat in this project and it shows here.'));
    return;
  }
  const buckets = histGroupChats(chats);
  for (const name of Object.keys(buckets)) {
    const rows = buckets[name];
    if (!rows.length) continue;
    box.append(el('div', { class: 'hist-group-head' }, name));
    for (const c of rows) {
      box.append(histBuildRow('coding', c, CW.chatId === c.chat_id && CW.current && CW.current.id === c.project_id));
    }
  }
}

async function cwLoadCodingChat(chatId) {
  if (!CW.current) { cwResetCodingChatBox(); cwRenderContextDetails(); return; }
  cancelEditMode('coding', false);
  const box = cwEl('cw-chat-messages');
  try {
    let url = '/api/coding/chat/history?id=' + encodeURIComponent(CW.current.id);
    if (chatId) url += '&chat_id=' + encodeURIComponent(chatId);
    const data = await fetchJson(url);
    CW.chatId = data.chat_id || null;
    CW.chatPin = data.auto_pin || null;
    CW.chatVotes = data.votes && typeof data.votes === 'object' ? data.votes : {};
    CW.chatHistory = [];
    CW.chatLastContext = null;
    cwResetCodingChatBox();
    const ctx = cwChatCtx();
    let lastModelReq = null;
    for (const m of (data.messages || [])) {
      if (m.role === 'user') {
        const umsg = appendUserMessage(m.content || '', { box, messageId: m.message_id, edited: !!m.edited, tab: 'coding', attachments: m.attachments || [] });
        const uent = { role: 'user', content: m.content || '' };
        CW.chatHistory.push(uent);
        umsg._histRef = uent;
        if (m.model_requested) lastModelReq = m.model_requested;
      } else if (m.role === 'assistant') {
        const amsg = appendAssistantMessage(m, { box, ctx, vote: m.vote || CW.chatVotes[m.message_id] || null });
        const aent = { role: 'assistant', content: m.reply || m.content || '' };
        CW.chatHistory.push(aent);
        if (amsg) amsg._histRef = aent;
        if (m.context) CW.chatLastContext = m.context;
      }
    }
    const prefs = data.prefs && typeof data.prefs === 'object' ? data.prefs : {};
    const wantModel = prefs.model || lastModelReq || 'auto';
    const cwModelSel = cwEl('cw-chat-model');
    const cwModelOpts = cwModelSel ? Array.from(cwModelSel.options).map(o => o.value) : [];
    cwSetSelectValue('cw-chat-model', cwModelOpts.includes(wantModel) ? wantModel : 'auto');
    const modePin = data.mode_pin && typeof data.mode_pin === 'object' ? data.mode_pin : null;
    const wantMode = prefs.mode || (modePin && modePin.manual ? modePin.mode : 'auto');
    cwSetSelectValue('cw-chat-mode', wantMode || 'auto');
    const picks = data.defaults_picks || {};
    cwSetSelectValue('cw-chat-tool', prefs.tool || picks.tool || 'auto');
    CW.chatDefaults = data.defaults || CW.chatDefaults || null;
    cwSetSelectValue('cw-chat-acceptance', prefs.acceptance || data.acceptance || (CW.chatDefaults || {}).acceptance || 'ask');
    cwSetSelectValue('cw-chat-thinking', prefs.reasoning || data.thinking || (CW.chatDefaults || {}).thinking || 'medium');
    cwUpdateModeBadge();
    cwUpdateReasoningHint();
    renderCwHist();
    cwRenderContextDetails();
    const note = cwEl('cw-chat-note');
    if (note && data.messages && data.messages.length) {
      note.classList.remove('is-error');
      note.textContent = 'Restored chat · ' + data.messages.length + ' message' + (data.messages.length === 1 ? '' : 's');
    }
    refreshBranchRestore('coding');
  } catch (e) {
    cwResetCodingChatBox();
    const note = cwEl('cw-chat-note');
    if (note) { note.textContent = e.message || 'Could not read the coding chat.'; note.classList.add('is-error'); }
  }
}
function cwNewCodingChat() {
  if (CW.chatBusy) return;
  cancelEditMode('coding', false);
  CW.chatId = null;
  CW.chatPin = null;
  CW.chatVotes = {};
  CW.chatHistory = [];
  CW.chatLastContext = null;
  cwResetCodingChatBox();
  cwRenderContextDetails();
  refreshBranchRestore('coding');
  const defs = CW.chatPickDefaults || {};
  const cwModelSel = cwEl('cw-chat-model');
  const cwModelOpts = cwModelSel ? Array.from(cwModelSel.options).map(o => o.value) : [];
  const wantModel = defs.model || 'auto';
  cwSetSelectValue('cw-chat-model', cwModelOpts.includes(wantModel) ? wantModel : 'auto');
  cwSetSelectValue('cw-chat-mode', defs.mode || 'auto');
  cwSetSelectValue('cw-chat-tool', defs.tool || 'auto');
  cwSetSelectValue('cw-chat-acceptance', defs.acceptance || (CW.chatDefaults || {}).acceptance || 'ask');
  cwSetSelectValue('cw-chat-thinking', defs.reasoning || (CW.chatDefaults || {}).thinking || 'medium');
  cwUpdateModeBadge();
  cwUpdateReasoningHint();
  renderCwHist();
  const note = cwEl('cw-chat-note');
  if (note) { note.textContent = 'New chat.'; note.classList.remove('is-error'); }
}
function cwClearCodingChat() {
  if (CW.chatBusy) return;
  const picks = {
    model: (cwEl('cw-chat-model') || {}).value || 'auto',
    mode: (cwEl('cw-chat-mode') || {}).value || 'auto',
    reasoning: (cwEl('cw-chat-thinking') || {}).value || 'medium',
    tool: (cwEl('cw-chat-tool') || {}).value || 'auto',
    acceptance: (cwEl('cw-chat-acceptance') || {}).value || 'ask',
    project_id: CW.current ? CW.current.id : ''
  };
  const next = cmdAfterClear(picks);
  CW.chatId = next.chatId;
  CW.chatPin = next.chatPin;
  CW.chatVotes = next.chatVotes;
  CW.chatHistory = next.history;
  CW.chatLastContext = null;
  cwResetCodingChatBox();
  cwRenderContextDetails();
  cwSetSelectValue('cw-chat-model', next.picks.model);
  cwSetSelectValue('cw-chat-mode', next.picks.mode || 'auto');
  cwSetSelectValue('cw-chat-tool', next.picks.tool);
  cwSetSelectValue('cw-chat-acceptance', next.picks.acceptance);
  cwSetSelectValue('cw-chat-thinking', next.picks.reasoning);
  cwUpdateModeBadge();
  cwUpdateReasoningHint();
  renderCwHist();
  const note = cwEl('cw-chat-note');
  if (note) { note.textContent = 'Chat cleared. Picks kept.'; note.classList.remove('is-error'); }
}
function cwSetSelectValue(id, value) {
  const sel = cwEl(id);
  if (!sel) return;
  const opts = Array.from(sel.options).map(o => o.value);
  if (opts.includes(value)) sel.value = value;
  if (sel.id) modelPickRefresh(sel.id);
}
function cwUpdateReasoningHint() {
  const sel = cwEl('cw-chat-thinking');
  const hint = cwEl('cw-chat-reasoning-hint');
  if (!sel) return;
  const opt = sel.options[sel.selectedIndex];
  const text = opt ? opt.textContent : '';
  const bit = text.includes('·') ? text.split('·').slice(1).join('·').trim() : text;
  if (hint) hint.textContent = bit;
}
function cwUpdateModeBadge() {
  const badge = cwEl('cw-chat-mode-badge');
  if (!badge) return;
  const acc = (cwEl('cw-chat-acceptance') || {}).value || 'ask';
  const th = (cwEl('cw-chat-thinking') || {}).value || 'medium';
  const accWord = acc === 'ask' ? 'every time' : (acc === 'ask_once' ? 'once per action type' : 'auto approval');
  const thWord = th === 'auto' ? 'Auto (default)' : (th ? (th.charAt(0).toUpperCase() + th.slice(1)) : 'Medium');
  badge.textContent = 'Approval: ' + accWord + ' · Reasoning: ' + thWord;
  badge.title = acc === 'ask'
    ? 'Every model file action waits as pending in the Change log with its diff until you Keep it.'
    : (acc === 'ask_once'
      ? 'The first action of each kind in this chat waits for Keep; later ones of that kind apply straight away.'
      : 'Every model file action applies straight away and can still be undone in the Change log.')
    + (th === 'bubba'
      ? ' Bubba thinking works only on our own stack endpoint; on any other endpoint Ultra is used and the reply meta line says so.'
      : ' Thinking tier ' + thWord + ' sets rounds, output tokens, history and search width.');
}
async function cwRefreshTabsFromChanges(changes) {
  if (!CW.current) return;
  for (const c of (Array.isArray(changes) ? changes : [])) {
    if (!c || c.applied === false) continue;
    if ((c.action === 'rename' || c.action === 'move') && c.oldPath && c.path) {
      cwRemapPathList(c.oldPath, c.path);
    } else if (c.action === 'delete' && c.path) {
      const gone = (p) => p === c.path || p.startsWith(c.path + '/');
      if (gone(CW.active)) CW.active = '';
      CW.openTabs = CW.openTabs.filter(t => !gone(t.path));
      for (const p of Array.from(CW.expanded)) { if (gone(p)) CW.expanded.delete(p); }
      if (gone(CW.treeFocus)) CW.treeFocus = '';
    }
  }
  const paths = changes ? new Set((changes || []).map(c => c.path)) : null;
  for (const tab of CW.openTabs) {
    if (paths && !paths.has(tab.path)) continue;
    if (tab.dirty) continue;
    try {
      const res = await cwPost('read', { id: CW.current.id, path: tab.path });
      tab.content = res.content;
      tab.saved = res.content;
      tab.size = res.size;
      tab.type = res.type || tab.type;
      tab.state = null;
    } catch (e) { /* a file removed by Undo stays in its tab until the user closes it */ }
  }
  cwRenderTabs();
  if (!CW.active || !CW.diffOpen) cwAttachActive();
  cwRenderContextChip();
}
async function cwSendCodingChat(overrideText, opts = {}) {
  const fromQueue = !!(opts && opts.fromQueue);
  const edit = (CHAT_EDIT && CHAT_EDIT.tab === 'coding') ? CHAT_EDIT : null;
  const input = cwEl('cw-chat-input');
  const text = String(overrideText != null ? overrideText : (input ? input.value : '')).trim();
  if (CW.chatBusy) {
    if (!text) { emptySendPrompt(input); return; }
    if (!CW.current) {
      cwSetNote('Press New project or Open folder first.');
      showToast('Press New project or Open folder first.', true);
      return;
    }
    if (edit) { cwRefuseBusyRunning(); return; }
    msgQueueAdd('coding', text);
    if (!fromQueue && input) input.value = '';
    return;
  }
  if (!CW.current) {
    cwSetNote('Press New project or Open folder first.');
    showToast('Press New project or Open folder first.', true);
    return;
  }
  if (!text) { emptySendPrompt(input); return; }
  if (!edit) {
    if (handleLeadingCommand('coding', text)) return;
  }
  cmdClose('coding');
  const model = (cwEl('cw-chat-model') || {}).value || 'bubba-4b-coding';
  const tool = (cwEl('cw-chat-tool') || {}).value || 'auto';
  const acceptance = (cwEl('cw-chat-acceptance') || {}).value || 'ask';
  const thinking = (cwEl('cw-chat-thinking') || {}).value || 'medium';
  const tab = cwActiveTab();
  const sel = cwCurrentSelection();
  const useContext = !CW.chatContextDismissed;
  const openFile = useContext && tab ? tab.path : null;
  const selection = useContext && sel ? { startLine: sel.startLine, endLine: sel.endLine, text: sel.text } : null;
  let prior;
  let editOf = '';
  if (edit) {
    if (edit.chatId && CW.chatId && edit.chatId !== CW.chatId) {
      cancelEditMode('coding');
      showToast('This message belongs to another chat. Open that chat to edit it.', true);
      return;
    }
    const after = editFollowingMessages(edit.msg);
    if (after.length && !window.confirm(editConfirmText(after))) return;
    editOf = edit.messageId;
    truncateHistoryFrom('coding', edit.msg);
    prior = CW.chatHistory.slice(-20);
    removeThreadFrom(edit.msg);
    cancelEditMode('coding', false);
  } else {
    prior = CW.chatHistory.slice(-20);
  }
  const ctx = cwChatCtx();
  const atts = attachSnapshot('coding');
  const box = cwEl('cw-chat-messages');
  const sendBtn = cwEl('cw-chat-send');
  const stopBtn = cwEl('cw-chat-stop');
  const note = cwEl('cw-chat-note');
  CW.chatBusy = true;
  CW.chatTurnFailed = false;
  CW.chatTurnStopped = false;
  if (!fromQueue && input) input.value = '';
  if (atts.length) attachClear('coding');
  if (sendBtn) sendBtn.disabled = true;
  if (stopBtn) stopBtn.hidden = false;
  msgQueueRender('coding');
  const umsg = appendUserMessage(text, { box, edited: !!editOf, tab: 'coding', attachments: atts });
  const uent = { role: 'user', content: text };
  CW.chatHistory.push(uent);
  umsg._histRef = uent;
  const typing = appendTyping({ box, id: 'cw-typing-msg' });
  if (note) { note.textContent = 'Bubba is working...'; note.classList.remove('is-error'); }
  const ctrl = new AbortController();
  CW.chatAbort = ctrl;
  // Pass 102: the page wait matches the selected thinking tier (rounds plus self check or review pass).
  const roundsByTier = { auto: 4, low: 2, medium: 4, high: 6, ultra: 10, bubba: 16 };
  const waitRounds = (roundsByTier[thinking] || 4) + 2;
  const abortMs = waitRounds * 300000 + 15000;
  const timer = setTimeout(() => { try { ctrl.abort(); } catch (e) { /* already stopped */ } }, abortMs);
  try {
    const mode = (cwEl('cw-chat-mode') || {}).value || 'auto';
    const turnId = newTurnId();
    CW.chatTurnId = turnId;
    const payload = { project_id: CW.current.id, message: text, model, mode, tool, acceptance, thinking,
                      history: prior, open_file: openFile, selection, subagent: (cwEl('cw-chat-agent') || {}).value || '',
                      skills: pickedSkills('coding').slice(), turn_id: turnId };
    const cwLimEl = cwEl('cw-chat-token-limit');
    if (cwLimEl) payload.token_limit = String(cwLimEl.value || '').trim() === '' ? '' : Number(String(cwLimEl.value).trim());
    if (editOf) payload.edit_message_id = editOf;
    if (atts.length) payload.attachments = atts;
    if (CW.chatId) payload.chat_id = CW.chatId;
    CW.chatLastText = text;
    const res = await fetchJson('/api/coding/chat', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: ctrl.signal
    });
    clearTimeout(timer);
    typing.remove();
    if (res.stopped) CW.chatTurnStopped = true;
    if (res.chat_id) CW.chatId = res.chat_id;
    if (res.auto_pin !== undefined) CW.chatPin = res.auto_pin;
    if (res.context) CW.chatLastContext = res.context;
    if (res.user_message_id) assignUserMessageId(umsg, res.user_message_id);
    clearPickedSkills('coding');
    const amsg = appendAssistantMessage(res, { box, ctx });
    const aent = { role: 'assistant', content: res.reply || '' };
    CW.chatHistory.push(aent);
    if (amsg) amsg._histRef = aent;
    if (res.paused) showLimitPause('coding', res); else clearLimitPause('coding');
    loadAgentRun();
    cwRenderContextDetails();
    if (note) {
      note.classList.remove('is-error');
      const used = res.tool_calls && res.tool_calls.length
        ? (res.tool_calls.length + ' tool call' + (res.tool_calls.length === 1 ? '' : 's')) : 'no tool calls';
      const chg = res.changes && res.changes.length
        ? (' · ' + res.changes.length + ' change' + (res.changes.length === 1 ? '' : 's')) : '';
      const th = res.thinking_mode ? (' · thinking ' + res.thinking_mode) : '';
      note.textContent = 'Done in ' + res.elapsed_s + ' s · ' + used + chg + th + (res.model ? ' · ' + res.model : '');
    }
    if (res.changes && res.changes.length) {
      await cwReloadTree(true);
      await cwRefreshTabsFromChanges(res.changes);
      await cwLoadChanges();
    }
    loadCwHist(false);
    refreshBranchRestore('coding');
  } catch (e) {
    clearTimeout(timer);
    typing.remove();
    if (ctrl.signal.aborted) {
      CW.chatTurnStopped = true;
      const stopLine = CW.stopKept ? 'Stopped by you. The server turn ended and the text so far is kept in History.' : 'Stopped by you. The server turn ended.';
      if (note) { note.classList.remove('is-error'); note.textContent = stopLine; }
    } else {
      CW.chatTurnFailed = true;
      appendAssistantMessage({ error: e.message || 'Request failed', next_step: e.nextStep || '', details: e.details || '' }, { box });
      CW.chatHistory.push({ role: 'assistant', content: 'Error: ' + (e.message || 'Request failed') });
      if (note) { note.classList.add('is-error'); note.textContent = 'Request failed: ' + (e.message || 'unknown error'); }
      showToast(e.message || 'Coding chat request failed', true);
    }
  } finally {
    CW.chatBusy = false;
    CW.chatAbort = null;
    CW.chatStopping = false;
    CW.stopKept = false;
    if (sendBtn) sendBtn.disabled = false;
    if (stopBtn) { stopBtn.hidden = true; stopBtn.disabled = false; stopBtn.textContent = 'Stop'; }
    if (input) { try { input.focus(); } catch (e) { /* focus is optional */ } }
    const outcome = CW.chatTurnFailed ? 'error' : (CW.chatTurnStopped ? 'stopped' : 'ok');
    msgQueueAfterTurn('coding', outcome);
  }
}
/* ----- long missions (pass 100b) ----- */

const CW_MISSION_WORD = {
  queued: 'Queued', planning: 'Planning', running: 'Running', paused: 'Paused',
  waiting_user: 'Waiting for you', verifying: 'Verifying', done: 'Done', failed: 'Failed',
  cancelled: 'Cancelled'
};
function cwMissionActive(status) {
  return ['queued', 'planning', 'running', 'paused', 'waiting_user', 'verifying'].includes(status);
}
async function cwLoadMission() {
  if (!CW.current) {
    CW.mission = null; CW.missionEvents = []; CW.missionFinished = 0;
    cwRenderMission();
    return;
  }
  const pid = CW.current.id;
  try {
    const res = await fetchJson('/api/coding/mission/state?id=' + encodeURIComponent(pid));
    if (!CW.current || CW.current.id !== pid) return;
    CW.mission = res.mission || null;
    CW.missionEvents = res.events || [];
    CW.missionFinished = res.finished_count || 0;
    cwRenderMission();
    const m = CW.mission;
    const sig = (m ? m.id + ':' + m.status + ':' + (m.pending_changes || []).join(',') + ':' + m.updated : '') + ':' + CW.missionFinished;
    if (sig !== CW.missionSig) {
      const hadPending = CW.missionSig.indexOf(':waiting_user:') >= 0 || CW.missionSig.indexOf(':running:') >= 0;
      CW.missionSig = sig;
      if (m && (m.pending_changes || []).length) await cwLoadChanges();
      else if (hadPending && m && ['waiting_user', 'done', 'failed', 'cancelled', 'paused'].includes(m.status)) {
        await cwLoadChanges();
        try { await cwReloadTree(true); } catch (e) { /* tree refresh is optional */ }
      }
    }
  } catch (e) {
    if (!CW.current || CW.current.id !== pid) return;
    cwMsg('cw-mission-note', 'Could not read the mission: ' + (e.message || 'server error'), 'is-error');
  }
}
function cwMissionStatusWord(m) {
  if (!m) return CW.missionFinished ? (CW.missionFinished + ' finished') : 'No mission';
  const base = CW_MISSION_WORD[m.status] || m.status || 'queued';
  return base + (m.pause_requested && m.status !== 'paused' ? ' · pause asked' : '')
    + (m.stop_requested && !['cancelled', 'done', 'failed'].includes(m.status) ? ' · stop asked' : '');
}
function cwRenderMission() {
  const m = CW.mission;
  const statusEl = cwEl('cw-mission-status');
  const metaEl = cwEl('cw-mission-meta');
  const stepsEl = cwEl('cw-mission-steps');
  const noteEl = cwEl('cw-mission-note');
  const goalEl = cwEl('cw-mission-goal');
  const startBtn = cwEl('cw-mission-start');
  const pauseBtn = cwEl('cw-mission-pause');
  const stopBtn = cwEl('cw-mission-stop');
  const resumeBtn = cwEl('cw-mission-resume');
  const clearBtn = cwEl('cw-mission-clear');
  if (!statusEl || !stepsEl) return;
  if (goalEl && document.activeElement !== goalEl && goalEl.value !== CW.missionGoalDraft) {
    goalEl.value = CW.missionGoalDraft;
  }
  const st = m ? m.status : '';
  statusEl.textContent = cwMissionStatusWord(m);
  statusEl.className = 'cw-mission-status' + (st ? ' st-' + st : '');
  const active = m ? cwMissionActive(st) : false;
  const finished = m ? ['done', 'failed', 'cancelled'].includes(st) : false;
  if (startBtn) startBtn.disabled = !CW.current || active || !!CW.current.exists === false;
  if (pauseBtn) pauseBtn.disabled = !m || !active || st === 'paused';
  if (stopBtn) stopBtn.disabled = !m || finished;
  if (resumeBtn) resumeBtn.disabled = !m || !(st === 'paused' || st === 'failed');
  if (clearBtn) clearBtn.disabled = !(CW.missionFinished > 0) || !CW.current;
  if (metaEl) {
    if (!m) {
      metaEl.textContent = CW.current
        ? 'No mission yet. Type a goal and press Start. The server runs it step by step and keeps its state on a page reload.'
        : 'Open a project first.';
    } else {
      const plan = m.plan || [];
      const doneSteps = plan.filter(s => s.state === 'done').length;
      metaEl.textContent = 'Step ' + Math.min(doneSteps + (active ? 1 : 0), plan.length || 0) + ' of ' + plan.length
        + ' · rounds ' + (m.rounds_used || 0)
        + ' · wall ' + (m.wall_time_s || 0) + ' s'
        + ' · actions ' + (m.actions_applied || 0)
        + ' · approval ' + (m.acceptance || 'ask') + ' · thinking ' + (m.thinking || 'medium');
    }
  }
  stepsEl.textContent = '';
  const plan = m ? (m.plan || []) : [];
  for (const s of plan) {
    const stateWord = (s.kind === 'check' ? 'check · ' : '') + (s.state === 'pending' ? 'pending' : (s.state || 'pending'))
      + (s.state === 'running' ? ' · current' : '');
    const li = el('li', {
      class: 'cw-mission-step st-' + (s.state || 'pending'), dataset: { step: String(s.index) },
      title: s.error || s.note || s.title
    },
      el('span', { class: 'cw-mission-step-no' }, String((s.index || 0) + 1)),
      el('span', { class: 'cw-mission-step-title' }, s.title || ('Step ' + ((s.index || 0) + 1))),
      el('span', { class: 'cw-mission-step-sub' }, stateWord + ' · r' + (s.rounds || 0) + ' · ' + Number(s.elapsed_s || 0).toFixed(2) + ' s'));
    stepsEl.append(li);
  }
  if (noteEl) {
    const okWords = !CW.missionNoteIsError;
    noteEl.className = 'cw-note' + (okWords ? '' : ' is-error');
    const evs = CW.missionEvents || [];
    const last = evs.length ? evs[evs.length - 1] : null;
    if (last && last.text) {
      noteEl.textContent = last.text;
    } else if (m && m.pending_changes && m.pending_changes.length) {
      noteEl.textContent = m.pending_changes.length + ' pending change(s) wait for Keep or Undo in the Change log.';
    } else if (m) {
      noteEl.textContent = 'Goal: ' + m.goal;
    } else {
      noteEl.textContent = '';
    }
  }
}
async function cwMissionAction(verb) {
  if (!CW.current) return;
  const note = cwEl('cw-mission-note');
  const body = { project_id: CW.current.id };
  if (CW.mission && CW.mission.id) body.mission_id = CW.mission.id;
  if (verb === 'start') {
    const goalEl = cwEl('cw-mission-goal');
    const goal = String(goalEl ? goalEl.value : '').trim();
    if (!goal) {
      CW.missionNoteIsError = true;
      if (note) { note.textContent = 'Type the mission goal first.'; note.className = 'cw-note is-error'; }
      return;
    }
    const limEl = cwEl('cw-mission-token-limit');
    if (limEl) {
      const raw = String(limEl.value || '').trim();
      try {
        await fetchJson('/api/limits', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ scope: 'mission', id: CW.current.id, token_limit: raw === '' ? '' : Number(raw) }) });
      } catch (e) { showToast(e.message || 'Mission token limit refused', true); return; }
    }
    body.goal = goal;
    body.model = (cwEl('cw-chat-model') || {}).value || 'auto';
    body.acceptance = (cwEl('cw-chat-acceptance') || {}).value || 'ask';
    body.thinking = (cwEl('cw-chat-thinking') || {}).value || 'medium';
    body.subagent = (cwEl('cw-chat-agent') || {}).value || '';
    body.skills = pickedSkills('coding').slice();
  }
  if (verb === 'clear') delete body.mission_id;
  const paths = { start: 'mission/start', pause: 'mission/pause', stop: 'mission/stop',
                  resume: 'mission/resume', clear: 'mission/clear' };
  try {
    await cwPost(paths[verb] || ('mission/' + verb), body);
    if (verb === 'start') clearPickedSkills('coding');
    CW.missionNoteIsError = false;
    if (verb === 'start' && goalElValue()) { CW.missionGoalDraft = ''; goalElValue(''); }
    showToast({ start: 'Mission started on the server.', pause: 'Pause asked; it lands at the end of the current step.',
      stop: 'Stop asked; completed work is kept.', resume: 'Resume asked; it continues from the last checkpoint.',
      clear: 'Finished mission records cleared.' }[verb] || ('Mission ' + verb + ' done.'));
  } catch (e) {
    CW.missionNoteIsError = true;
    if (note) { note.textContent = e.message || ('Mission ' + verb + ' failed'); note.className = 'cw-note is-error'; }
    showToast(e.message || ('Mission ' + verb + ' failed'), true);
  }
  await cwLoadMission();
  if (verb === 'start' || verb === 'resume' || verb === 'stop' || verb === 'pause') {
    try { await cwLoadChanges(); } catch (e) { /* optional refresh */ }
  }
}
function goalElValue(v) {
  const goalEl = cwEl('cw-mission-goal');
  if (!goalEl) return '';
  if (arguments.length) { goalEl.value = v; return v; }
  return goalEl.value;
}
async function cwLoadChanges() {
  if (!CW.current) { CW.changes = []; cwRenderChanges(); return; }
  try {
    const res = await fetchJson('/api/coding/changes?id=' + encodeURIComponent(CW.current.id));
    CW.changes = res.changes || [];
    cwRenderChanges();
  } catch (e) {
    cwMsg('cw-changes-note', e.message || 'Could not read the change log.', 'is-error');
  }
}
function cwRenderChanges() {
  const badge = cwEl('cw-changes-badge');
  const pending = (CW.changes || []).filter(c => c.state === 'pending').length;
  if (badge) { badge.textContent = String(pending); badge.hidden = pending === 0; }
  const box = cwEl('cw-changes-list');
  if (!box) return;
  box.textContent = '';
  if (!CW.changes.length) {
    box.append(el('p', { class: 'cw-note' }, CW.current
      ? 'No model changes in this project yet. Ask the coding chat to change a file.'
      : 'Open a project first.'));
    return;
  }
  const groups = new Map();
  for (const ch of CW.changes) {
    const key = ch.message_id || 'none';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(ch);
  }
  for (const [mid, list] of groups) {
    const groupPending = list.filter(c => c.state === 'pending');
    const head = el('div', { class: 'cw-change-group-head' },
      el('span', {}, (mid === 'none' ? 'Change' : 'Message ' + String(mid).slice(-6)) + ' · ' + fmtWhen(list[0].createdAt)),
      groupPending.length ? el('span', { class: 'cw-change-group-actions' },
        el('button', { class: 'btn btn-ghost btn-xs', type: 'button', title: 'Keep all pending changes of this message',
          onclick: () => cwChangeAction('keep', { messageId: mid }) }, 'Keep all'),
        el('button', { class: 'btn btn-ghost btn-xs', type: 'button', title: 'Undo all pending changes of this message',
          onclick: () => cwChangeAction('undo', { messageId: mid }) }, 'Undo all')
      ) : null
    );
    const groupEl = el('div', { class: 'cw-change-group' }, head);
    for (const ch of list) {
      const applied = ch.applied !== false;
      const stateWord = ch.isUndo ? 'undo' : (ch.state === 'pending' ? (applied ? 'applied · undoable' : 'pending approval') : ch.state);
      const row = el('div', {
        class: 'cw-change-item' + (CW.diffOpen === ch.id ? ' is-open' : ''), role: 'button', tabindex: '0',
        title: 'Open the diff for ' + ch.path, dataset: { changeId: ch.id }
      },
        el('div', { class: 'cw-change-top' },
          el('span', { class: 'cw-change-path' }, ch.path),
          el('span', { class: 'cw-change-counts' },
            el('span', { class: 'cw-add' }, '+' + (ch.added || 0)), ' ',
            el('span', { class: 'cw-del' }, '-' + (ch.removed || 0)))
        ),
        el('div', { class: 'cw-change-sub' },
          el('span', {}, (ch.tool || 'tool') + (ch.isFolder ? ' (folder)' : '')),
          el('span', { class: 'cw-change-state st-' + (ch.state || 'pending') }, stateWord),
          ch.state === 'pending' ? el('span', { class: 'cw-change-actions' },
            el('button', { class: 'btn btn-ghost btn-xs', type: 'button',
              onclick: (ev) => { ev.stopPropagation(); cwChangeAction('keep', { changeId: ch.id }); } }, 'Keep'),
            el('button', { class: 'btn btn-ghost btn-xs', type: 'button',
              onclick: (ev) => { ev.stopPropagation(); cwChangeAction('undo', { changeId: ch.id }); } }, 'Undo')
          ) : null
        )
      );
      row.addEventListener('click', () => { cwOpenDiff(ch.id).catch(e => showToast(e.message || 'Could not open the diff', true)); });
      row.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          cwOpenDiff(ch.id).catch(e => showToast(e.message || 'Could not open the diff', true));
        }
      });
      groupEl.append(row);
    }
    box.append(groupEl);
  }
}
async function cwChangeAction(action, opts) {
  if (!CW.current) return;
  const body = { id: CW.current.id };
  if (opts.changeId) body.change_id = opts.changeId;
  if (opts.messageId) body.message_id = opts.messageId;
  try {
    const res = await cwPost('changes/' + action, body);
    if (action === 'undo') {
      const done = res.undone || 0;
      const refused = res.refused || [];
      showToast('Undid ' + done + ' change' + (done === 1 ? '' : 's')
        + (refused.length ? ('; ' + refused.length + ' refused: ' + refused[0].error) : ''), refused.length > 0);
      await cwReloadTree(true);
      await cwLoadChanges();
      await cwRefreshTabsFromChanges(null);
    } else {
      const kept = res.kept || 0;
      showToast('Kept ' + kept + ' change' + (kept === 1 ? '' : 's') + '. Snapshots dropped.');
      await cwReloadTree(true);
      await cwLoadChanges();
      await cwRefreshTabsFromChanges(null);
    }
    if (CW.diffOpen) {
      try { await cwOpenDiff(CW.diffOpen); } catch (e) { cwCloseDiff(); }
    }
  } catch (e) {
    showToast(e.message || 'That change action failed', true);
    await cwLoadChanges();
  }
}
async function cwOpenDiff(changeId) {
  if (!CW.current) return;
  const data = await fetchJson('/api/coding/changes/get?id=' + encodeURIComponent(CW.current.id)
    + '&change_id=' + encodeURIComponent(changeId));
  CW.diffOpen = changeId;
  CW.diffData = data;
  cwRenderDiff(data);
  const diff = cwEl('cw-diff');
  const empty = cwEl('cw-editor-empty');
  const cmHost = cwEl('cw-cm-host');
  const taWrap = cwEl('cw-textarea-wrap');
  const findbar = cwEl('cw-findbar');
  if (findbar) findbar.hidden = true;
  if (empty) empty.hidden = true;
  if (cmHost) cmHost.hidden = true;
  if (taWrap) taWrap.hidden = true;
  if (diff) diff.hidden = false;
  cwRenderChanges();
}
function cwCloseDiff() {
  CW.diffOpen = '';
  CW.diffData = null;
  const diff = cwEl('cw-diff');
  if (diff) diff.hidden = true;
  cwAttachActive();
  cwRenderChanges();
}
function cwDiffOps(before, after) {
  const a = String(before || '').split('\n');
  const b = String(after || '').split('\n');
  if (String(before || '') === '' && a.length === 1 && a[0] === '') a.length = 0;
  if (String(after || '') === '' && b.length === 1 && b[0] === '') b.length = 0;
  let pre = 0;
  while (pre < a.length && pre < b.length && a[pre] === b[pre]) pre++;
  let suf = 0;
  while (suf < a.length - pre && suf < b.length - pre && a[a.length - 1 - suf] === b[b.length - 1 - suf]) suf++;
  const ops = [];
  for (let i = 0; i < pre; i++) ops.push({ t: ' ', text: a[i], oldNo: i + 1, newNo: i + 1 });
  const am = a.slice(pre, a.length - suf);
  const bm = b.slice(pre, b.length - suf);
  if (am.length * bm.length <= 1500000) {
    const n = am.length, m = bm.length;
    const dp = new Array((n + 1) * (m + 1)).fill(0);
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        dp[i * (m + 1) + j] = am[i] === bm[j]
          ? dp[(i + 1) * (m + 1) + (j + 1)] + 1
          : Math.max(dp[(i + 1) * (m + 1) + j], dp[i * (m + 1) + j + 1]);
      }
    }
    let i = 0, j = 0;
    while (i < n && j < m) {
      if (am[i] === bm[j]) { ops.push({ t: ' ', text: am[i], oldNo: pre + i + 1, newNo: pre + j + 1 }); i++; j++; }
      else if (dp[(i + 1) * (m + 1) + j] >= dp[i * (m + 1) + j + 1]) {
        ops.push({ t: '-', text: am[i], oldNo: pre + i + 1, newNo: null }); i++;
      } else {
        ops.push({ t: '+', text: bm[j], oldNo: null, newNo: pre + j + 1 }); j++;
      }
    }
    while (i < n) { ops.push({ t: '-', text: am[i], oldNo: pre + i + 1, newNo: null }); i++; }
    while (j < m) { ops.push({ t: '+', text: bm[j], oldNo: null, newNo: pre + j + 1 }); j++; }
  } else {
    for (let i = 0; i < am.length; i++) ops.push({ t: '-', text: am[i], oldNo: pre + i + 1, newNo: null });
    for (let j = 0; j < bm.length; j++) ops.push({ t: '+', text: bm[j], oldNo: null, newNo: pre + j + 1 });
  }
  for (let k = 0; k < suf; k++) {
    ops.push({ t: ' ', text: a[a.length - suf + k], oldNo: a.length - suf + k + 1, newNo: b.length - suf + k + 1 });
  }
  return ops;
}
function cwRenderDiff(d) {
  const title = cwEl('cw-diff-title');
  const kind = cwEl('cw-diff-kind');
  const meta = cwEl('cw-diff-meta');
  const body = cwEl('cw-diff-body');
  if (!body) return;
  body.textContent = '';
  if (title) title.textContent = 'Diff: ' + (d.path || '');
  if (kind) kind.textContent = (d.isFolder ? 'folder' : (d.kind || 'modified')) + ' · ' + (d.isUndo ? 'undo entry' : (d.state || 'pending'));
  if (meta) {
    meta.textContent = 'tool ' + (d.tool || '?') + ' · ' + fmtWhen(d.createdAt)
      + ' · +' + (d.added || 0) + ' -' + (d.removed || 0) + (d.note ? ' · ' + d.note : '');
  }
  if (d.isFolder) {
    body.append(el('p', { class: 'cw-diff-empty' }, 'This change made a folder. There is no file text to compare.'));
    return;
  }
  if (!d.snapshots && !d.before && !d.after) {
    body.append(el('p', { class: 'cw-diff-empty' }, d.note || 'No snapshot is kept for this change.'));
    return;
  }
  const ops = cwDiffOps(d.before || '', d.after || '');
  if (!ops.length) {
    body.append(el('p', { class: 'cw-diff-empty' }, 'No line differs between before and after.'));
    return;
  }
  const limit = 4000;
  for (const op of ops.slice(0, limit)) {
    const cls = op.t === '+' ? 'cw-diff-line cw-diff-add'
      : op.t === '-' ? 'cw-diff-line cw-diff-del' : 'cw-diff-line cw-diff-ctx';
    const sign = op.t === '+' ? '+' : op.t === '-' ? '-' : ' ';
    body.append(el('div', { class: cls },
      el('span', { class: 'cw-diff-sign' }, sign),
      el('span', { class: 'cw-diff-no' }, String(op.oldNo || op.newNo || '')),
      el('span', { class: 'cw-diff-text' }, op.text || ' ')));
  }
  if (ops.length > limit) {
    body.append(el('p', { class: 'cw-diff-empty' }, 'Diff is long: showing the first ' + limit + ' of ' + ops.length + ' lines.'));
  }
}
function cwStartChatResize(ev) {
  ev.preventDefault();
  const startX = ev.clientX;
  const startW = CW.chatWidth;
  const resizer = cwEl('cw-chat-resizer');
  resizer.classList.add('is-dragging');
  const move = (e) => {
    CW.chatWidth = Math.max(280, Math.min(640, Math.round(startW - (e.clientX - startX))));
    const chat = cwEl('cw-chat');
    if (chat) chat.style.width = CW.chatWidth + 'px';
  };
  const up = () => {
    resizer.classList.remove('is-dragging');
    document.removeEventListener('pointermove', move);
    document.removeEventListener('pointerup', up);
    cwSaveStateSoon();
  };
  document.addEventListener('pointermove', move);
  document.addEventListener('pointerup', up);
}

/* ----- sidebar resize and wiring ----- */

function cwStartResize(ev) {
  if (CW.sidebarCollapsed) return;
  ev.preventDefault();
  const startX = ev.clientX;
  const startW = CW.sidebarWidth;
  const resizer = cwEl('cw-resizer');
  resizer.classList.add('is-dragging');
  const move = (e) => {
    CW.sidebarWidth = Math.max(200, Math.min(560, Math.round(startW + (e.clientX - startX))));
    cwEl('cw-side').style.width = CW.sidebarWidth + 'px';
  };
  const up = () => {
    resizer.classList.remove('is-dragging');
    document.removeEventListener('pointermove', move);
    document.removeEventListener('pointerup', up);
    cwSaveStateSoon();
  };
  document.addEventListener('pointermove', move);
  document.addEventListener('pointerup', up);
}

function initCoding() {
  if (CW.inited) return;
  CW.inited = true;
  cwInitEditor();
  cwApplyLayout();
  cwRenderProjects();
  cwRenderTree();
  cwRenderTabs();
  cwUpdateToolbar();
  cwUpdateStatus();

  cwRenderContextChip();
  cwRenderChanges();
  cwRenderContextDetails();

  cwEl('cw-tool-files').addEventListener('click', () => cwSetSideTool('files'));
  cwEl('cw-tool-search').addEventListener('click', () => cwSetSideTool('search'));
  cwEl('cw-tool-changes').addEventListener('click', () => cwSetSideTool('changes'));
  cwEl('cw-changes-reload').addEventListener('click', cwLoadChanges);
  cwEl('cw-chat-new').addEventListener('click', cwNewCodingChat);
  cwEl('cw-chat-stop').addEventListener('click', async () => {
    const ctrl = CW.chatAbort;
    const turnId = CW.chatTurnId || '';
    const stopBtn = cwEl('cw-chat-stop');
    if (!ctrl || CW.chatStopping) return;
    CW.chatStopping = true;
    if (stopBtn) { stopBtn.disabled = true; stopBtn.textContent = 'Stopping...'; }
    let ended = false;
    try {
      const stopRes = await fetchJson('/api/coding/chat/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ turn_id: turnId, chat_id: CW.chatId || '',
          project_id: CW.current ? CW.current.id : '' })
      }, 8000);
      ended = !!(stopRes && stopRes.ended);
      CW.stopKept = !!(stopRes && stopRes.partial_chars > 0);
    } catch (e) { /* stop in the page still runs */ }
    if (ended) {
      if (CW.chatAbort === ctrl) { try { ctrl.abort(); } catch (e) { /* already stopped */ } }
      return;
    }
    setTimeout(() => {
      if (CW.chatAbort === ctrl && CW.chatTurnId === turnId) { try { ctrl.abort(); } catch (e) { /* already stopped */ } }
    }, 8000);
  });
  cwEl('cw-chat-form').addEventListener('submit', (ev) => { ev.preventDefault(); cwSendCodingChat(); });
  cwEl('cw-chat-input').addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && CHAT_EDIT && CHAT_EDIT.tab === 'coding') {
      ev.preventDefault(); ev.stopPropagation(); cancelEditMode('coding'); return;
    }
    if (cmdKeyDown('coding', ev)) return;
    if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); cwSendCodingChat(); }
  });
  initCommandsFor('coding');
  initCommandsFor('chat');
  cwEl('cw-chat-chip-drop').addEventListener('click', () => { CW.chatContextDismissed = true; cwRenderContextChip(); });
  cwEl('cw-chat-acceptance').addEventListener('change', () => { cwUpdateModeBadge(); savePrefsSoon('coding'); });
  cwEl('cw-chat-thinking').addEventListener('change', () => { cwUpdateModeBadge(); cwUpdateReasoningHint(); savePrefsSoon('coding'); });
  const cwModeSel = cwEl('cw-chat-mode');
  if (cwModeSel) cwModeSel.addEventListener('change', () => {
    const hint = cwEl('cw-chat-mode-hint');
    if (hint) {
      hint.textContent = cwModeSel.value === 'auto'
        ? 'Auto picks Mode A, B, C or D from your message, then keeps it for this chat.'
        : (cwModeSel.value === 'off'
          ? 'Off: no mode rules. Your model and reasoning picks are used as they are.'
          : 'This chat stays on Mode ' + cwModeSel.value + ' until you change it.');
    }
    savePrefsSoon('coding');
  });
  const cwModelSel = cwEl('cw-chat-model');
  if (cwModelSel) cwModelSel.addEventListener('change', () => {
    if (cwModelSel.value === ADD_MODEL_VALUE) {
      cwModelSel.value = cwModelSel.dataset.prev || 'auto';
      openModelAddPopup('coding');
      return;
    }
    cwModelSel.dataset.prev = cwModelSel.value;
    savePrefsSoon('coding');
  });
  const cwToolSel = cwEl('cw-chat-tool');
  if (cwToolSel) cwToolSel.addEventListener('change', () => savePrefsSoon('coding'));
  cwUpdateModeBadge();
  cwUpdateReasoningHint();
  cwEl('cw-mission-goal').addEventListener('input', (ev) => { CW.missionGoalDraft = ev.target.value; });
  cwEl('cw-mission-start').addEventListener('click', () => cwMissionAction('start'));
  cwEl('cw-mission-pause').addEventListener('click', () => cwMissionAction('pause'));
  cwEl('cw-mission-stop').addEventListener('click', () => cwMissionAction('stop'));
  cwEl('cw-mission-resume').addEventListener('click', () => cwMissionAction('resume'));
  cwEl('cw-mission-clear').addEventListener('click', () => cwMissionAction('clear'));
  cwRenderMission();
  cwEl('cw-chat-details-btn').addEventListener('click', () => {
    const btn = cwEl('cw-chat-details-btn');
    const box = cwEl('cw-chat-context-details');
    const open = btn.getAttribute('aria-expanded') === 'true';
    btn.setAttribute('aria-expanded', open ? 'false' : 'true');
    box.hidden = open;
    if (!open) cwRenderContextDetails();
  });
  cwEl('cw-diff-close').addEventListener('click', cwCloseDiff);
  cwEl('cw-chat-resizer').addEventListener('pointerdown', cwStartChatResize);
  cwEl('cw-chat-resizer').addEventListener('dblclick', () => { CW.chatWidth = 420; cwApplyLayout(); cwSaveStateSoon(); });
  cwSideTab(cwStoredSideTab(), { save: false });
  cwEl('cw-side-tabs').addEventListener('click', (ev) => {
    const btn = ev.target.closest ? ev.target.closest('.cw-side-tab') : null;
    if (btn && btn.dataset.cwTab) cwSideTab(btn.dataset.cwTab);
  });
  cwEl('cw-side-tabs').addEventListener('keydown', cwSideTabKeydown);
  cwEl('cw-project-toggle').addEventListener('click', (ev) => { ev.stopPropagation(); cwToggleProjects(); });
  const cwProjSel = cwEl('cw-chat-project');
  if (cwProjSel) cwProjSel.addEventListener('change', (ev) => {
    const p = (CW.projects || []).find(x => x.id === ev.target.value);
    if (p) cwPickProject(p);
  });
  document.addEventListener('click', (ev) => {
    const list = cwEl('cw-projects');
    if (!list || list.hidden) return;
    if (ev.target.closest && (ev.target.closest('#cw-projects') || ev.target.closest('#cw-project-toggle'))) return;
    cwToggleProjects(false);
  });
  cwEl('cw-collapse').addEventListener('click', () => { CW.sidebarCollapsed = true; cwApplyLayout(); cwSaveStateSoon(); });
  cwEl('cw-expand').addEventListener('click', () => { CW.sidebarCollapsed = false; cwApplyLayout(); cwSaveStateSoon(); });
  cwEl('cw-new-project').addEventListener('click', cwOpenNewDialog);
  cwEl('cw-open-folder').addEventListener('click', cwOpenOpenDialog);
  cwEl('cw-new-file').addEventListener('click', () => cwPromptNewEntry('', 'file'));
  cwEl('cw-new-folder').addEventListener('click', () => cwPromptNewEntry('', 'folder'));
  cwEl('cw-refresh-tree').addEventListener('click', async () => { await cwReloadTree(false); });
  cwEl('cw-show-hidden').addEventListener('change', (ev) => { CW.showHidden = !!ev.target.checked; cwReloadTree(false); cwSaveStateSoon(); });
  cwEl('cw-tree').addEventListener('keydown', cwTreeKeydown);
  cwEl('cw-tabs').addEventListener('keydown', cwTabsKeydown);
  cwEl('cw-save').addEventListener('click', cwSaveActive);
  cwEl('cw-find').addEventListener('click', cwOpenFind);
  cwEl('cw-find-input').addEventListener('input', () => cwRunFind(0));
  cwEl('cw-find-input').addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); cwRunFind(ev.shiftKey ? -1 : 1); }
    else if (ev.key === 'Escape') { ev.preventDefault(); cwCloseFind(); }
  });
  cwEl('cw-find-next').addEventListener('click', () => cwRunFind(1));
  cwEl('cw-find-prev').addEventListener('click', () => cwRunFind(-1));
  cwEl('cw-find-close').addEventListener('click', cwCloseFind);
  cwEl('cw-resizer').addEventListener('pointerdown', cwStartResize);
  cwEl('cw-resizer').addEventListener('dblclick', () => { CW.sidebarWidth = 260; cwApplyLayout(); cwSaveStateSoon(); });

  cwEl('cw-prompt-form').addEventListener('submit', cwPromptSubmit);
  cwEl('cw-prompt-cancel').addEventListener('click', () => { CW.prompt = null; cwHideDialog('cw-prompt-dialog'); });
  cwEl('cw-confirm-cancel').addEventListener('click', () => { CW.confirm = null; cwHideDialog('cw-confirm-dialog'); });
  cwEl('cw-confirm-ok').addEventListener('click', cwConfirmOk);

  cwEl('cw-new-browse').addEventListener('click', () => cwLoadPicker('cw-new-browser', cwEl('cw-new-parent').value.trim(), cwEl('cw-new-parent'), true));
  cwEl('cw-new-create').addEventListener('click', cwCreateProject);
  cwEl('cw-new-cancel').addEventListener('click', () => cwHideDialog('cw-new-dialog'));
  cwEl('cw-new-name').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); cwCreateProject(); } });
  cwEl('cw-new-parent').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); cwCreateProject(); } });

  cwEl('cw-open-go').addEventListener('click', () => cwLoadPicker('cw-open-browser', cwEl('cw-open-path').value.trim(), cwEl('cw-open-path'), false));
  cwEl('cw-open-use').addEventListener('click', cwOpenFolderAsProject);
  cwEl('cw-open-cancel').addEventListener('click', () => cwHideDialog('cw-open-dialog'));
  cwEl('cw-open-path').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); cwOpenFolderAsProject(); } });

  cwEl('cw-memory-open').addEventListener('click', cwOpenMemory);
  cwEl('cw-memory-save').addEventListener('click', cwSaveMemory);
  cwEl('cw-memory-close').addEventListener('click', () => cwHideDialog('cw-memory-dialog'));

  cwEl('cw-search-mode-files').addEventListener('click', () => cwSetSearchMode('files'));
  cwEl('cw-search-mode-content').addEventListener('click', () => cwSetSearchMode('content'));
  cwEl('cw-name-input').addEventListener('input', cwNameSearchSoon);
  cwEl('cw-name-input').addEventListener('keydown', cwNameKeydown);
  cwEl('cw-content-run').addEventListener('click', cwRunContentSearch);
  cwEl('cw-content-stop').addEventListener('click', cwCancelContentSearch);
  cwEl('cw-content-input').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); cwRunContentSearch(); } });
  cwEl('cw-content-results').addEventListener('scroll', cwContentResultsScrolled);

  window.addEventListener('beforeunload', (ev) => {
    if (!cwDirtyTabs().length) return undefined;
    ev.preventDefault();
    ev.returnValue = '';
    return '';
  });
  if (state.activeTab === 'coding') cwOnShow();
}

/* ---------------- Pass 104: FreeDive computer use ---------------- */

/* Pass 142c: the friendly FreeDive reminder wording lives here only. */
const FD_BANNER_TEXT = 'FreeDive is on. Bubba can control this PC: screen, mouse, keyboard and apps. Turn it off any time in the FreeDive switch.';
const FD = { state: { on: false, enabled: false }, escAt: 0, busy: false, noticeHidden: { chat: false, cw: false } };

function fdById(id) { return document.getElementById(id); }

function fdBanner(id) {
  return fdById(id === 'chat' ? 'freedive-banner' : id + '-freedive-banner');
}

function fdRenderNotice(key, on) {
  const banner = fdBanner(key);
  if (!banner) return;
  const text = banner.querySelector('.fd-banner-text');
  if (text) text.textContent = FD_BANNER_TEXT;
  banner.hidden = !on || !!FD.noticeHidden[key];
}

/* Closing only hides the reminder for this visit. FreeDive stays on and nothing is saved. */
function fdDismissNotice(key) {
  if (!FD.state || !FD.state.on) return;
  FD.noticeHidden[key] = true;
  const banner = fdBanner(key);
  if (banner) banner.hidden = true;
}

/* Opening Chat or Coding (or the Coding chat side tab) shows the reminder again if FreeDive is on. */
function fdSurfaceOpened(tab) {
  const key = tab === 'coding' ? 'cw' : (tab === 'chat' ? 'chat' : '');
  if (!key) return;
  FD.noticeHidden[key] = false;
  fdRenderNotice(key, !!(FD.state && FD.state.on));
}

function fdApplyState(st) {
  const on = !!(st && st.on);
  FD.state = st || { on: false, enabled: false };
  for (const key of ['chat', 'cw']) {
    const btn = fdById(key + '-freedive-toggle');
    if (btn) {
      btn.classList.toggle('is-on', on);
      btn.classList.toggle('is-off', !on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.textContent = on ? 'FreeDive: ON' : 'FreeDive: OFF';
      btn.setAttribute('aria-label', on ? 'FreeDive computer control is on. Turn off.'
        : 'FreeDive computer control is off. Turn on.');
    }
    fdRenderNotice(key, on);
    const orch = fdById(key + '-orchestrate');
    if (orch) {
      orch.disabled = false;
      orch.classList.add('is-on');
      orch.classList.remove('is-off');
      orch.title = 'Orchestrate: the project manager that directs the other agents. Without FreeDive: files, code, commands and agents. With FreeDive: full control of the PC (screen, mouse, keyboard, apps).';
    }
    const why = fdById(key + '-orchestrate-why');
    if (why) why.hidden = on;
  }
  const dlg = fdById('freedive-consent-dialog');
  if (!on && dlg && dlg.open) { try { dlg.close(); } catch (e) { /* dialog already closed */ } }
}

async function fdLoadState() {
  try {
    const st = await fetchJson('/api/freedive/state');
    fdApplyState(st);
  } catch (e) {
    fdApplyState({ on: false, enabled: false });
  }
}

async function fdLoadScope() {
  const list = fdById('freedive-scope-list');
  if (!list) return;
  try {
    const res = await fetchJson('/api/computer/scope');
    const places = Array.isArray(res.places) ? res.places : [];
    if (places.length) {
      list.textContent = 'Places on your deny list: ' + places.join(', ');
    } else {
      list.textContent = 'Your deny list is empty until you add folders or paths in Settings.';
    }
    list.hidden = false;
  } catch (e) {
    list.hidden = true;
  }
}

function fdOpenConsent() {
  const dlg = fdById('freedive-consent-dialog');
  if (!dlg) return;
  const agree = fdById('freedive-consent-agree');
  const whole = fdById('freedive-consent-whole');
  const ok = fdById('freedive-consent-ok');
  if (agree) agree.checked = false;
  if (whole) whole.checked = false;
  if (ok) ok.disabled = true;
  fdLoadScope();
  try { dlg.showModal(); } catch (e) { dlg.setAttribute('open', ''); }
  if (agree) { try { agree.focus(); } catch (e) { /* focus is optional */ } }
}

async function fdTurnOn(wholeScreen) {
  const modelSel = fdById('chat-model') || fdById('cw-chat-model');
  const model = modelSel && modelSel.value ? modelSel.value : 'auto';
  try {
    const res = await fetchJson('/api/freedive/toggle', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ on: true, consent: true, whole_screen_consent: !!wholeScreen, model })
    });
    FD.noticeHidden = { chat: false, cw: false };
    fdApplyState(res);
    showToast('FreeDive is on. Press Esc twice or click Stop to stop it.');
  } catch (e) {
    showToast(e.message || 'FreeDive did not turn on', true);
  }
}

async function fdStop() {
  if (FD.busy) return;
  FD.busy = true;
  try {
    const res = await fetchJson('/api/freedive/stop', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
    });
    fdApplyState({ on: false, enabled: true });
    const released = Array.isArray(res.released) ? res.released : [];
    const tail = released.length ? (' Released: ' + released.join(', ') + '.') : ' No held keys or buttons.';
    showToast((res.message || 'FreeDive stopped.') + tail);
    await fdLoadState();
  } catch (e) {
    showToast(e.message || 'FreeDive stop failed', true);
  } finally {
    FD.busy = false;
  }
}

function fdWireButton(btnId) {
  const btn = fdById(btnId);
  if (!btn) return;
  btn.addEventListener('click', async () => {
    if (FD.state.on) { await fdStop(); }
    else { fdOpenConsent(); }
  });
}

async function fdInit() {
  fdWireButton('chat-freedive-toggle');
  fdWireButton('cw-freedive-toggle');
  for (const id of ['chat-freedive-stop', 'cw-freedive-stop']) {
    const el = fdById(id);
    if (el) el.addEventListener('click', fdStop);
  }
  for (const key of ['chat', 'cw']) {
    const closeBtn = fdById(key === 'chat' ? 'chat-freedive-banner-close' : 'cw-freedive-banner-close');
    if (closeBtn) closeBtn.addEventListener('click', () => fdDismissNotice(key));
  }
  const agree = fdById('freedive-consent-agree');
  const ok = fdById('freedive-consent-ok');
  const whole = fdById('freedive-consent-whole');
  const cancel = fdById('freedive-consent-cancel');
  if (agree && ok) agree.addEventListener('change', () => { ok.disabled = !agree.checked; });
  if (ok) {
    ok.addEventListener('click', async () => {
      if (!agree || !agree.checked) return;
      const dlg = fdById('freedive-consent-dialog');
      if (dlg && dlg.open) { try { dlg.close(); } catch (e) { /* already closed */ } }
      await fdTurnOn(whole && whole.checked);
    });
  }
  if (cancel) {
    cancel.addEventListener('click', () => {
      const dlg = fdById('freedive-consent-dialog');
      if (dlg && dlg.open) { try { dlg.close(); } catch (e) { /* already closed */ } }
    });
  }
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape' || !FD.state.on) return;
    const dlg = fdById('freedive-consent-dialog');
    if (dlg && dlg.open) return;
    const now = Date.now();
    if (now - FD.escAt <= 1000) {
      FD.escAt = 0;
      ev.preventDefault();
      fdStop();
    } else {
      FD.escAt = now;
    }
  }, true);
  await fdLoadState();
}

function fdShotUrl(tc) {
  let data = null;
  try { data = JSON.parse(tc.response_preview || tc.response || ''); } catch (e) { data = null; }
  if (!data || data.ok !== true) return '';
  const url = typeof data.url === 'string' ? data.url : '';
  if (/^\/api\/freedive\/shot\?id=[a-z0-9]{4,64}$/.test(url)) return url;
  const sid = typeof data.shot_id === 'string' ? data.shot_id : '';
  if (/^[a-z0-9]{4,64}$/.test(sid)) return '/api/freedive/shot?id=' + sid;
  return '';
}

async function fdSettle(changeId, action, row) {
  const label = row.querySelector('.fd-pending-text');
  const btns = row.querySelectorAll('button');
  btns.forEach(b => { b.disabled = true; });
  try {
    const url = action === 'keep' ? '/api/freedive/keep' : '/api/freedive/undo';
    const res = await fetchJson(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ change_id: changeId })
    });
    if (label) label.textContent = 'FreeDive: ' + (action === 'keep' ? 'kept.' : 'undone.');
    btns.forEach(b => b.remove());
    if (res && res.ok === false) showToast(res.error || 'FreeDive action failed', true);
  } catch (e) {
    btns.forEach(b => { b.disabled = false; });
    showToast(e.message || 'FreeDive action failed', true);
  }
}

function appendFreediveExtras(msg, res) {
  for (const tc of (res.tool_calls || [])) {
    if (tc.name !== 'freedive_screenshot') continue;
    const url = fdShotUrl(tc);
    if (!url) continue;
    const img = el('img', { class: 'fd-shot', alt: 'FreeDive screenshot' });
    img.src = url;
    msg.append(img);
  }
  const rows = Array.isArray(res.freedive_changes) && res.freedive_changes.length
    ? res.freedive_changes
    : (res.changes || []).filter(c => c && c.kind === 'freedive');
  for (const c of rows) {
    if (!c || c.kind !== 'freedive' || c.state !== 'pending') continue;
    const row = el('div', { class: 'fd-pending' });
    row.dataset.changeId = c.id;
    row.append(el('span', { class: 'fd-pending-text' }, 'FreeDive: ' + (c.tool_name || c.action || 'action') + ' is waiting for approval.'));
    const keep = el('button', { type: 'button' }, 'Keep');
    const undo = el('button', { type: 'button' }, 'Undo');
    keep.addEventListener('click', () => fdSettle(c.id, 'keep', row));
    undo.addEventListener('click', () => fdSettle(c.id, 'undo', row));
    row.append(keep, undo);
    msg.append(row);
  }
}

/* ---------------- Pass 105: Agent Hub ---------------- */

function agentById(id) {
  return (state.agents || []).find(a => a.id === id) || null;
}

function fillAgentModelSelect(sel, current) {
  if (!sel) return;
  sel.textContent = '';
  sel.append(el('option', { value: 'auto' }, 'Auto'));
  const local = (state.agentModels && state.agentModels.local) || [];
  const localPicks = local.filter(m => !HELPER_MODEL_IDS.includes(m));
  if (localPicks.length) {
    const grp = el('optgroup', { label: 'Local models' });
    for (const m of localPicks) grp.append(el('option', { value: m }, m + ctxSuffixForSelect(m)));
    sel.append(grp);
  }
  for (const ep of ((state.agentModels && state.agentModels.endpoints) || [])) {
    if (!ep.models || !ep.models.length) continue;
    const grp = el('optgroup', { label: 'Endpoint · ' + (ep.name || ep.id) });
    for (const m of ep.models) grp.append(el('option', { value: 'endpoint:' + ep.id + ':' + m }, m + ctxSuffixForSelect('endpoint:' + ep.id + ':' + m)));
    sel.append(grp);
  }
  sel.append(el('option', { value: ADD_MODEL_VALUE }, 'Add Model...'));
  const vals = Array.from(sel.options).map(o => o.value);
  if (current && current !== ADD_MODEL_VALUE && !vals.includes(current)) sel.append(el('option', { value: current }, current));
  sel.value = (current && current !== ADD_MODEL_VALUE) ? current : (sel.dataset.prev && sel.dataset.prev !== ADD_MODEL_VALUE ? sel.dataset.prev : 'auto');
  sel.dataset.prev = sel.value;
  if (sel.id) modelSearchSync(sel.id);
}

function fillAgentPickers() {
  for (const selId of ['chat-agent', 'cw-chat-agent']) {
    const sel = document.getElementById(selId);
    if (!sel) continue;
    const keep = sel.value;
    sel.textContent = '';
    sel.append(el('option', { value: '' }, 'None'));
    for (const a of (state.agents || [])) {
      const role = String(a.role || '').trim();
      const label = (role && role.toLowerCase() !== String(a.name || '').trim().toLowerCase())
        ? a.name + ' · ' + role : a.name;
      sel.append(el('option', { value: a.id }, label));
    }
    const vals = Array.from(sel.options).map(o => o.value);
    sel.value = vals.includes(keep) ? keep : '';
  }
}

function renderAgentsList() {
  const list = document.getElementById('agents-list');
  if (!list) return;
  list.textContent = '';
  for (const a of (state.agents || [])) {
    const btn = el('button', {
      type: 'button', class: 'agents-row' + (a.id === state.agentSelected ? ' is-active' : ''),
      'aria-pressed': a.id === state.agentSelected ? 'true' : 'false'
    });
    btn.append(
      el('span', { class: 'agents-row-top' },
        el('strong', {}, a.name),
        a.is_template ? el('span', { class: 'agents-tag', title: 'This agent uses the shipped template. Edit the text and press Save to make it yours.' }, 'Template') : null),
      el('span', { class: 'agents-row-role' }, a.role),
      el('span', { class: 'agents-row-meta' }, (a.model || 'auto') + ' · ' + (a.reasoning || 'medium'))
    );
    btn.addEventListener('click', () => {
      state.agentSelected = a.id;
      renderAgentsList();
      renderAgentEditor();
    });
    const del = el('button', {
      type: 'button', class: 'agents-row-del', title: 'Delete ' + a.name,
      'aria-label': 'Delete agent ' + a.name, 'data-agent-id': a.id
    }, 'Delete');
    del.addEventListener('click', (ev) => {
      ev.stopPropagation();
      askDeleteAgent(a);
    });
    list.append(el('div', { class: 'agents-row-wrap', role: 'listitem' }, btn, del));
  }
}

function fillAgentNewSelects() {
  fillAgentModelSelect(document.getElementById('agents-new-model'), 'auto');
  const reasonSel = document.getElementById('agents-new-reasoning');
  if (!reasonSel) return;
  const cur = reasonSel.value;
  reasonSel.textContent = '';
  for (const r of (state.agentReasoningChoices || ['auto', 'low', 'medium', 'high', 'ultra', 'bubba'])) {
    reasonSel.append(el('option', { value: r }, r.charAt(0).toUpperCase() + r.slice(1)));
  }
  reasonSel.value = Array.from(reasonSel.options).some(o => o.value === cur) ? cur : 'medium';
}

function renderAgentTemplates() {
  const box = document.getElementById('agents-template-picks');
  if (!box) return;
  box.textContent = '';
  const tpls = state.agentTemplates || [];
  const src = document.getElementById('agents-template-source');
  if (src) src.textContent = state.templateSource || 'Templates live in the app code and are always available, even if you delete an agent.';
  for (const t of tpls) {
    const b = el('button', { type: 'button', class: 'agents-template-pick', 'data-template-id': t.id, title: 'Fill the form from the ' + t.name + ' template' }, t.name);
    b.addEventListener('click', () => applyAgentTemplate(t));
    box.append(b);
  }
}

function applyAgentTemplate(t) {
  if (!t) return;
  const set = (id, v) => { const n = document.getElementById(id); if (n) n.value = v || ''; };
  set('agents-new-name', t.name);
  set('agents-new-role', t.role);
  set('agents-new-job', t.job || '');
  set('agents-new-text', t.text || '');
  const modelSel = document.getElementById('agents-new-model');
  if (modelSel) { fillAgentModelSelect(modelSel, t.model || 'auto'); }
  const reasonSel = document.getElementById('agents-new-reasoning');
  if (reasonSel) reasonSel.value = t.reasoning || 'medium';
  for (const id of ['agents-new-memory', 'agents-new-jspace', 'agents-new-graph']) {
    const c = document.getElementById(id);
    if (c) c.checked = true;
  }
  const note = document.getElementById('agents-new-note');
  if (note) note.textContent = 'Filled from the ' + t.name + ' template. Press Create agent to add it back.';
}

function openAgentCreate(show) {
  const panel = document.getElementById('agents-create');
  if (!panel) return;
  panel.hidden = show === false;
  if (show !== false) {
    fillAgentNewSelects();
    renderAgentTemplates();
    const n = document.getElementById('agents-new-note');
    if (n) n.textContent = '';
    const name = document.getElementById('agents-new-name');
    if (name) { try { name.focus(); } catch (e) { /* optional */ } }
  }
}

function askDeleteAgent(a) {
  const count = (state.agents || []).length;
  let text = 'Delete ' + a.name + ' from the agents list? Its memory store stays, and its saved chat files stay.';
  if (count <= 1) {
    text += ' Warning: this is the last agent. Orchestrate and delegation need at least one agent, so the list cannot be empty. Delete will be refused.';
  } else if (count === 2) {
    text += ' Warning: only one agent will stay, and orchestrate needs at least one agent.';
  }
  cwOpenConfirm({
    title: 'Delete agent ' + a.name + '?',
    text,
    okLabel: 'Delete agent',
    onOk: async () => {
      if ((state.agents || []).length <= 1) {
        agentNote('The last agent cannot be deleted. Orchestrate and delegation need at least one agent, so the list cannot be empty. Add another agent first.', true);
        showToast('The last agent cannot be deleted.', true);
        return;
      }
      try {
        const res = await fetchJson('/api/agents/delete', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: a.id })
        });
        state.agents = res.agents || [];
        applyAgentListMeta(res);
        if (state.agentSelected === a.id) state.agentSelected = state.agents.length ? state.agents[0].id : null;
        renderAgentsList();
        renderAgentEditor();
        fillAgentPickers();
        loadAgentRun();
        agentNote(res.note || ('Deleted ' + a.name + '. Its memory store and chat files were kept.'));
        showToast('Agent deleted. Its memory store and chat files were kept.');
      } catch (e) { agentNote(e.message || 'Delete failed', true); showToast(e.message || 'Delete failed', true); }
    }
  });
}

function renderAgentEditor() {
  const a = agentById(state.agentSelected);
  const nameEl = document.getElementById('agents-name');
  const roleEl = document.getElementById('agents-role');
  const jobEl = document.getElementById('agents-job');
  const tag = document.getElementById('agents-template-tag');
  const textEl = document.getElementById('agents-text');
  const pathEl = document.getElementById('agents-file-path');
  const modelSel = document.getElementById('agents-model');
  const reasonSel = document.getElementById('agents-reasoning');
  const roleInput = document.getElementById('agents-role-input');
  const chatName = document.getElementById('agents-chat-name');
  if (!a) {
    if (nameEl) nameEl.textContent = 'No agent';
    if (roleEl) roleEl.textContent = '';
    if (roleInput) roleInput.value = '';
    if (jobEl) jobEl.textContent = 'The Agent Hub has no agents. Chat and coding use the current model and built-in template.';
    if (tag) tag.hidden = true;
    const hint0 = document.getElementById('agents-template-hint');
    if (hint0) hint0.hidden = true;
    if (textEl) textEl.value = '';
    if (chatName) chatName.textContent = 'no agent';
    return;
  }
  if (nameEl) nameEl.textContent = a.name;
  if (roleEl) roleEl.textContent = 'Role: ' + (a.role || '');
  if (roleInput) roleInput.value = a.role || '';
  if (jobEl) jobEl.textContent = a.job || '';
  if (tag) tag.hidden = !a.is_template;
  const hint = document.getElementById('agents-template-hint');
  if (hint) hint.hidden = !a.is_template;
  if (textEl) textEl.value = a.text || '';
  if (pathEl) pathEl.textContent = 'agents/' + a.id + '/agents.md';
  fillAgentModelSelect(modelSel, a.model);
  if (reasonSel) {
    reasonSel.textContent = '';
    reasonSel.append(el('option', { value: a.reasoning || 'auto' }, (a.reasoning || 'auto').charAt(0).toUpperCase() + (a.reasoning || 'auto').slice(1)));
    reasonSel.value = a.reasoning || 'auto';
    loadAgentReasoning(a.reasoning || 'auto');
  }
  const limEl = document.getElementById('agents-token-limit');
  if (limEl) {
    const lim = (state.agentLimits || {})['agent:' + a.id];
    limEl.value = lim ? String(lim) : '';
  }
  const mcEl = document.getElementById('agents-max-concurrent');
  if (mcEl) {
    const mc = ((state.agentConcurrency || {}).perAgent || {})[a.id];
    mcEl.value = mc ? String(mc) : '';
  }
  if (chatName) chatName.textContent = a.name;
  if (state.agentChats[a.id] === undefined) {
    loadAgentChat(a.id).then(() => { if (state.agentSelected === a.id) renderAgentChat(); });
  } else {
    renderAgentChat();
  }
}

async function loadAgentChat(aid) {
  const a = agentById(aid);
  if (!a) return;
  try {
    const res = await fetchJson('/api/chat/history?chat_id=' + encodeURIComponent('agent-' + aid));
    const msgs = Array.isArray(res.messages) ? res.messages : [];
    state.agentChats[aid] = msgs.map(m => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      name: m.role === 'user' ? undefined : a.name,
      content: String(m.content || m.reply || '')
    }));
  } catch (e) {
    state.agentChats[aid] = [];
  }
}

function renderAgentChat() {
  const box = document.getElementById('agents-chat-messages');
  if (!box || !state.agentSelected) return;
  const rows = state.agentChats[state.agentSelected] || [];
  box.textContent = '';
  if (!rows.length) {
    box.append(el('p', { class: 'agents-empty' }, 'No messages yet. Pick a model and reasoning tier, then ask this agent.'));
    return;
  }
  for (const m of rows) {
    const row = el('div', { class: 'agents-msg ' + (m.role === 'user' ? 'is-user' : 'is-agent') });
    row.append(el('span', { class: 'agents-msg-role' }, m.role === 'user' ? 'You' : (m.name || 'Agent')));
    row.append(el('div', { class: 'agents-msg-text' }, m.content || ''));
    if (m.meta) row.append(el('div', { class: 'agents-msg-meta' }, m.meta));
    box.append(row);
  }
  box.scrollTop = box.scrollHeight;
}

function agentNote(text, isError = false) {
  const n = document.getElementById('agents-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'agents-note' + (isError ? ' is-error' : '');
}

function fillAgentRoleList() {
  const list = document.getElementById('agents-role-list');
  if (!list) return;
  list.textContent = '';
  for (const p of (state.rolePresets || [])) {
    list.append(el('option', { value: p.name }));
  }
}

function applyPresetRoleTemplate(name) {
  const key = String(name || '').trim().toLowerCase();
  if (!key) return false;
  const preset = (state.rolePresets || []).find(p => p.name.toLowerCase() === key);
  if (!preset) return false;
  const textEl = document.getElementById('agents-text');
  if (textEl) textEl.value = preset.text || '';
  agentNote('Filled the ' + preset.name + ' role template. Press Save to keep it.');
  return true;
}

function initAgents() {
  const agentModelSel = document.getElementById('agents-model');
  if (agentModelSel) agentModelSel.addEventListener('change', () => {
    if (agentModelSel.value === ADD_MODEL_VALUE) {
      agentModelSel.value = agentModelSel.dataset.prev || 'auto';
      openModelAddPopup('agents');
      return;
    }
    agentModelSel.dataset.prev = agentModelSel.value;
    loadAgentReasoning('auto');
  });
  const addAgentModel = document.getElementById('agents-add-model');
  if (addAgentModel) addAgentModel.addEventListener('click', () => openModelAddPopup('agents'));
  const roleInput = document.getElementById('agents-role-input');
  if (roleInput) roleInput.addEventListener('change', () => applyPresetRoleTemplate(roleInput.value));
  const save = document.getElementById('agents-save');
  if (save) save.addEventListener('click', async () => {
    const a = agentById(state.agentSelected);
    if (!a) return;
    const body = {
      id: a.id,
      role: String(((document.getElementById('agents-role-input') || {}).value || a.role || '')).trim(),
      model: (document.getElementById('agents-model') || {}).value || 'auto',
      reasoning: (document.getElementById('agents-reasoning') || {}).value || 'medium',
      text: (document.getElementById('agents-text') || {}).value || ''
    };
    const mcEl = document.getElementById('agents-max-concurrent');
    if (mcEl) body.max_concurrent = String(mcEl.value || '').trim() === '' ? '' : Number(String(mcEl.value).trim());
    try {
      const res = await fetchJson('/api/agents/save', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
      });
      const limEl = document.getElementById('agents-token-limit');
      if (limEl) {
        const raw = String(limEl.value || '').trim();
        await fetchJson('/api/limits', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ scope: 'agent', id: a.id, token_limit: raw === '' ? '' : Number(raw) }) });
      }
      state.agents = res.agents || [];
      state.agentConcurrency = res.concurrency || state.agentConcurrency;
      applyAgentListMeta(res);
      fillAgentPickers();
      agentNote(res.note || 'Saved.');
      showToast('Agent saved.');
      renderAgentsList();
      renderAgentEditor();
      loadAgentRun();
    } catch (e) { agentNote(e.message || 'Save failed', true); }
  });
  const addBtn = document.getElementById('agents-add');
  if (addBtn) addBtn.addEventListener('click', () => openAgentCreate(true));
  const cancelBtn = document.getElementById('agents-new-cancel');
  if (cancelBtn) cancelBtn.addEventListener('click', () => openAgentCreate(false));
  const newModelSel = document.getElementById('agents-new-model');
  if (newModelSel) newModelSel.addEventListener('change', () => {
    if (newModelSel.value === ADD_MODEL_VALUE) {
      newModelSel.value = newModelSel.dataset.prev || 'auto';
      openModelAddPopup('agents');
    }
  });
  const createBtn = document.getElementById('agents-new-save');
  if (createBtn) createBtn.addEventListener('click', async () => {
    const val = (id) => String(((document.getElementById(id) || {}).value) || '').trim();
    const body = {
      name: val('agents-new-name'),
      role: val('agents-new-role'),
      job: val('agents-new-job'),
      model: (document.getElementById('agents-new-model') || {}).value || 'auto',
      reasoning: (document.getElementById('agents-new-reasoning') || {}).value || 'medium',
      text: val('agents-new-text'),
      memory: !!((document.getElementById('agents-new-memory') || {}).checked),
      jspace: !!((document.getElementById('agents-new-jspace') || {}).checked),
      graph: !!((document.getElementById('agents-new-graph') || {}).checked)
    };
    const note = document.getElementById('agents-new-note');
    if (!body.name || !body.role) {
      if (note) { note.textContent = 'Name and role are required.'; note.className = 'agents-note is-error'; }
      return;
    }
    try {
      const res = await fetchJson('/api/agents/add', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
      });
      state.agents = res.agents || [];
      applyAgentListMeta(res);
      if (res.agent && res.agent.id) state.agentSelected = res.agent.id;
      openAgentCreate(false);
      renderAgentsList();
      renderAgentEditor();
      fillAgentPickers();
      loadAgentRun();
      agentNote(res.note || 'Agent added.');
      showToast('Agent added.');
    } catch (e) {
      if (note) { note.textContent = e.message || 'Could not add the agent'; note.className = 'agents-note is-error'; }
    }
  });
  const reset = document.getElementById('agents-reset');
  if (reset) reset.addEventListener('click', () => {
    const a = agentById(state.agentSelected);
    if (!a) return;
    cwOpenConfirm({
      title: 'Reset this agent to the shipped template?',
      text: 'This replaces ' + a.name + '’s text with the shipped template. Your edits are lost.',
      okLabel: 'Reset to template',
      onOk: async () => {
        try {
          const res = await fetchJson('/api/agents/reset', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: a.id })
          });
          state.agents = res.agents || [];
          applyAgentListMeta(res);
          fillAgentPickers();
          agentNote(res.note || 'Reset to template.');
          showToast('Agent reset to template.');
          renderAgentsList();
          renderAgentEditor();
        } catch (e) { agentNote(e.message || 'Reset failed', true); }
      }
    });
  });
  const clear = document.getElementById('agents-chat-clear');
  if (clear) clear.addEventListener('click', () => {
    const a = agentById(state.agentSelected);
    if (!a) return;
    cwOpenConfirm({
      title: 'Clear ' + a.name + ' chat?',
      text: 'This deletes the saved chat for ' + a.name + ' on this PC. This cannot be undone.',
      okLabel: 'Clear chat',
      onOk: async () => {
        try {
          await fetchJson('/api/chat/delete', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tab: 'chat', chat_id: 'agent-' + a.id, confirm: 'DELETE' })
          });
        } catch (e) { showToast(e.message || 'Could not clear the chat', true); return; }
        state.agentChats[a.id] = [];
        renderAgentChat();
        agentNote('Cleared the saved chat for ' + a.name + '.');
      }
    });
  });
  const stopBtn = document.getElementById('agents-chat-stop');
  if (stopBtn) stopBtn.addEventListener('click', async () => {
    const a = agentById(state.agentSelected);
    const ctrl = state.agentAbort;
    const turnId = state.agentTurnId || '';
    if (!a || !ctrl) return;
    stopBtn.disabled = true;
    let ended = false;
    try {
      const stopRes = await fetchJson('/api/chat/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: 'agent-' + a.id, turn_id: turnId })
      }, 8000);
      ended = !!(stopRes && stopRes.ended);
      state.agentStoppedKept = !!(stopRes && stopRes.partial_chars > 0);
    } catch (e) { /* stop in the page still runs */ }
    if (ended) {
      if (state.agentAbort === ctrl) { try { ctrl.abort(); } catch (e) { /* already stopped */ } }
      stopBtn.disabled = false;
      return;
    }
    setTimeout(() => {
      if (state.agentAbort === ctrl && state.agentTurnId === turnId) { try { ctrl.abort(); } catch (e) { /* already stopped */ } }
      stopBtn.disabled = false;
    }, 8000);
  });
  const form = document.getElementById('agents-chat-form');
  if (form) form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    if (state.agentAbort) return;
    const a = agentById(state.agentSelected);
    const input = document.getElementById('agents-chat-input');
    const msg = String((input || {}).value || '').trim();
    if (!a) return;
    if (!msg) { emptySendPrompt(input); return; }
    const rows = state.agentChats[a.id] || (state.agentChats[a.id] = []);
    rows.push({ role: 'user', content: msg });
    input.value = '';
    renderAgentChat();
    const metaEl = document.getElementById('agents-chat-meta');
    if (metaEl) metaEl.textContent = a.name + ' is thinking...';
    const history = rows.slice(-8).filter(r => r.role === 'user' || r.role === 'assistant').slice(0, -1)
      .map(r => ({ role: r.role, content: r.content }));
    const stopBtnEl = document.getElementById('agents-chat-stop');
    const sendBtnEl = document.getElementById('agents-chat-send');
    const ctrl = new AbortController();
    const turnId = 'agent-' + a.id + '-' + Date.now();
    state.agentAbort = ctrl;
    state.agentTurnId = turnId;
    if (stopBtnEl) { stopBtnEl.hidden = false; stopBtnEl.disabled = false; }
    if (sendBtnEl) sendBtnEl.disabled = true;
    try {
      const res = await fetchJson('/api/agents/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: a.id, chat_id: 'agent-' + a.id, turn_id: turnId, message: msg, history }),
        signal: ctrl.signal
      }, 600000);
      const bits = [];
      if (res.model) bits.push(res.model_source === 'endpoint' ? ((res.endpoint_name || 'endpoint') + ' / ' + res.model) : res.model);
      if (res.reasoning) bits.push('reasoning: ' + res.reasoning);
      if (res.agent_note) bits.push(res.agent_note);
      if (Array.isArray(res.skills_attached) && res.skills_attached.length) {
        bits.push('skills: ' + res.skills_attached.map(s => (s.name || s.id) + ' (' + s.source + ')').join(', '));
      }
      const tot = res.usage_total && res.usage_total.total_tokens ? res.usage_total.total_tokens : 0;
      if (tot) bits.push(tot + ' tokens');
      if (res.elapsed_s != null) bits.push(res.elapsed_s + ' s');
      const meta = bits.join(' · ');
      let content = res.reply || '(empty reply)';
      if (!content && res.error) content = res.error;
      rows.push({ role: 'assistant', name: a.name, content, meta });
      if (res.tools_banner) rows.push({ role: 'assistant', name: a.name, content: res.tools_banner, meta: 'tools notice' });
      if (metaEl) metaEl.textContent = meta;
      renderAgentChat();
      if (res.fallback) showToast('Agent Hub fallback used.', true);
      loadUsage();
    } catch (e) {
      if (ctrl.signal.aborted) {
        const stopLine = state.agentStoppedKept ? 'Stopped by you. The server turn ended and the text so far is kept in History.' : 'Stopped by you. The server turn ended.';
        rows.push({ role: 'assistant', name: a.name, content: stopLine, meta: 'stopped' });
        if (metaEl) metaEl.textContent = 'Stopped by you.';
        renderAgentChat();
      } else {
        const errMsg = e.message || 'Agent chat failed';
        rows.push({ role: 'assistant', name: a.name, content: errMsg, meta: 'not sent · error' });
        if (metaEl) metaEl.textContent = 'Not sent: ' + errMsg;
        renderAgentChat();
        showToast('Agent chat failed: ' + errMsg, true);
      }
    } finally {
      state.agentAbort = null;
      state.agentTurnId = '';
      state.agentStoppedKept = false;
      if (stopBtnEl) { stopBtnEl.hidden = true; stopBtnEl.disabled = false; }
      if (sendBtnEl) sendBtnEl.disabled = false;
    }
  });
}

function applyAgentListMeta(res) {
  const badge = document.getElementById('agents-badge');
  if (badge) { badge.hidden = true; badge.textContent = ''; }
  const cnt = document.getElementById('agents-template-count');
  if (cnt) cnt.textContent = res.template_count ? res.template_count + ' on template' : 'All edited';
  const sum = document.getElementById('agents-summary');
  if (sum) sum.textContent = (res.available ? (res.agents || []).length + ' agents ready · ' : 'No agents · ') +
    ((res.template_count || 0) ? (res.template_count || 0) + ' on template' : 'all edited');
}

async function loadAgents() {
  try {
    const res = await fetchJson('/api/agents');
    state.agents = Array.isArray(res.agents) ? res.agents : [];
    state.agentModels = res.models || { local: [], endpoints: [] };
    state.agentReasoningChoices = res.reasoning_choices || state.agentReasoningChoices;
    state.rolePresets = Array.isArray(res.role_presets) ? res.role_presets : state.rolePresets;
    state.agentTemplates = Array.isArray(res.templates) ? res.templates : (state.agentTemplates || []);
    state.templateSource = res.template_source || state.templateSource || '';
    state.agentConcurrency = res.concurrency || state.agentConcurrency;
    fillAgentRoleList();
    renderAgentTemplates();
    try { const lim = await fetchJson('/api/limits'); state.agentLimits = lim.limits || {}; } catch (e) { /* optional */ }
    state.agentsLoaded = true;
    if (!state.agentSelected || !state.agents.some(a => a.id === state.agentSelected)) {
      state.agentSelected = state.agents.length ? state.agents[0].id : null;
    }
    applyAgentListMeta(res);
    renderAgentsList();
    fillAgentPickers();
    renderAgentEditor();
    if (!document.getElementById('agents-create') || document.getElementById('agents-create').hidden) renderAgentTemplates();
  } catch (e) {
    const sum = document.getElementById('agents-summary');
    if (sum) sum.textContent = 'Could not read the Agent Hub: ' + (e.message || 'error');
  }
}

/* ---------------- Pass 111: uploaded themes in Settings and top bar ---------------- */

function themeNote(text, isError = false) {
  const n = document.getElementById('theme-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'settings-note' + (isError ? ' is-error' : '');
}

function renderTopbarThemes() {
  const pick = document.getElementById('theme-pick');
  if (!pick) return;
  for (const b of Array.from(pick.querySelectorAll('.theme-btn-uploaded'))) b.remove();
  for (const t of (state.customThemes || [])) {
    const btn = el('button', {
      type: 'button', class: 'theme-btn theme-btn-uploaded',
      'data-theme-choice': 'theme:' + t.id,
      'aria-pressed': themeChoice() === 'theme:' + t.id ? 'true' : 'false',
      title: 'Use the uploaded theme ' + t.name
    }, t.name);
    pick.append(btn);
  }
}

function applyPreviewThemeVars(node, theme) {
  if (!node || !theme) return;
  const colors = theme.colors || {};
  for (const slot of Object.keys(colors)) {
    const cssVar = THEME_COLOR_VARS[slot];
    if (cssVar && /^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$/.test(String(colors[slot]))) node.style.setProperty(cssVar, colors[slot]);
  }
  const styles = theme.styles || {};
  if (Number.isInteger(styles.radius)) node.style.setProperty('--theme-radius', styles.radius + 'px');
  if (Number.isInteger(styles.borderWidth)) node.style.setProperty('--theme-border', styles.borderWidth + 'px');
  const fonts = { serif: 'var(--serif)', sans: 'var(--sans)', mono: 'var(--mono)' };
  if (styles.headingFont && fonts[styles.headingFont]) node.style.setProperty('--theme-heading', fonts[styles.headingFont]);
}

function renderThemePreview(theme) {
  const box = document.getElementById('theme-preview');
  if (!box) return;
  box.textContent = '';
  if (!theme) { box.hidden = true; return; }
  box.hidden = false;
  box.append(el('p', { class: 'theme-preview-title' }, 'Preview: ' + theme.name + ' (base: ' + (theme.base || 'light') + '). Nothing is saved yet.'));
  const card = el('div', { class: 'theme-preview-card' });
  applyPreviewThemeVars(card, theme);
  card.append(el('strong', { class: 'theme-preview-heading' }, 'Sample heading'),
    el('p', { class: 'theme-preview-text' }, 'Sample body text on this theme.'),
    el('span', { class: 'theme-preview-chip' }, 'Sample chip'));
  box.append(card);
  const slots = el('p', { class: 'theme-preview-slots' }, 'Colour slots: ' + Object.keys(theme.colors || {}).join(', ') +
    (Object.keys(theme.styles || {}).length ? ' · Style slots: ' + Object.entries(theme.styles || {}).map(([k, v]) => k + '=' + v).join(', ') : ''));
  box.append(slots);
}

function renderThemeList() {
  const box = document.getElementById('theme-list');
  if (!box) return;
  box.textContent = '';
  const cur = themeChoice();
  const builtinRow = el('div', { class: 'theme-row theme-row-builtin' },
    el('strong', {}, 'Built-in themes'),
    el('span', { class: 'theme-row-meta' }, 'System, Light and Dark stay safe and cannot be overwritten.'));
  box.append(builtinRow);
  if (!(state.customThemes || []).length) {
    box.append(el('p', { class: 'theme-empty' }, 'No uploaded themes yet. Choose a JSON theme file above.'));
    return;
  }
  for (const t of state.customThemes) {
    const row = el('div', { class: 'theme-row', role: 'listitem' });
    const nameInput = el('input', { type: 'text', class: 'theme-name-input', maxlength: '40', spellcheck: 'false', 'aria-label': 'Theme name' });
    nameInput.value = t.name || '';
    const activate = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, cur === 'theme:' + t.id ? 'Active' : 'Activate');
    const rename = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Rename');
    const del = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Delete');
    activate.addEventListener('click', () => {
      activateUploadedTheme(t);
      renderTopbarThemes();
      renderThemeList();
      themeNote('Activated theme ' + t.name + '.');
      showToast('Theme applied.');
    });
    rename.addEventListener('click', async () => {
      try {
        const res = await fetchJson('/api/themes/rename', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: t.id, name: nameInput.value.trim() })
        });
        state.customThemes = Array.isArray(res.themes) ? res.themes : state.customThemes;
        const fresh = state.customThemes.find(x => x.id === t.id);
        if (fresh && themeChoice() === 'theme:' + t.id) {
          try { window.localStorage.setItem(THEME_CUSTOM_KEY, JSON.stringify(fresh)); } catch (e) { /* optional */ }
          applyTheme('theme:' + t.id);
        }
        renderTopbarThemes();
        renderThemeList();
        themeNote(res.note || 'Theme renamed.');
      } catch (e) { themeNote(e.message || 'Rename failed', true); }
    });
    del.addEventListener('click', () => {
      cwOpenConfirm({
        title: 'Delete theme ' + (t.name || t.id) + '?',
        text: 'Delete the saved theme "' + (t.name || t.id) + '"? This cannot be undone.',
        okLabel: 'Delete theme',
        onOk: async () => {
          try {
            const active = themeChoice() === 'theme:' + t.id;
            const res = await fetchJson('/api/themes/delete', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: t.id })
            });
            state.customThemes = Array.isArray(res.themes) ? res.themes : state.customThemes;
            if (active) {
              try { window.localStorage.setItem(THEME_KEY, 'system'); window.localStorage.removeItem(THEME_CUSTOM_KEY); } catch (e) { /* optional */ }
              applyTheme('system');
            }
            renderTopbarThemes();
            renderThemeList();
            themeNote(res.note || 'Theme deleted.');
            showToast('Theme deleted.');
          } catch (e) { themeNote(e.message || 'Delete failed', true); }
        }
      });
    });
    row.append(nameInput, activate, rename, del,
      el('span', { class: 'theme-row-meta' }, (t.base || 'light') + ' base · ' + Object.keys(t.colors || {}).length + ' colour slot(s)'));
    box.append(row);
  }
}

async function loadThemes() {
  try {
    const res = await fetchJson('/api/themes');
    state.customThemes = Array.isArray(res.themes) ? res.themes : [];
    renderTopbarThemes();
    renderThemeList();
    const cur = themeChoice();
    if (themeCustomChoice(cur)) {
      const tid = cur.slice('theme:'.length);
      const found = state.customThemes.find(t => t.id === tid);
      if (found) {
        try { window.localStorage.setItem(THEME_CUSTOM_KEY, JSON.stringify(found)); } catch (e) { /* optional */ }
        applyTheme(cur);
      } else {
        try { window.localStorage.setItem(THEME_KEY, 'system'); window.localStorage.removeItem(THEME_CUSTOM_KEY); } catch (e) { /* optional */ }
        applyTheme('system');
      }
    }
  } catch (e) {
    const box = document.getElementById('theme-list');
    if (box) box.textContent = 'Could not read themes: ' + (e.message || 'error');
  }
}

function initThemes() {
  const file = document.getElementById('theme-upload-file');
  if (file) file.addEventListener('change', async () => {
    const f = file.files && file.files[0];
    if (!f) return;
    const text = await f.text();
    file.value = '';
    try {
      const res = await fetchJson('/api/themes/preview', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: text })
      });
      state.themePending = res.theme;
      renderThemePreview(res.theme);
      const save = document.getElementById('theme-save');
      if (save) save.disabled = false;
      themeNote('Theme file is valid. Check the preview, then press Save theme.');
    } catch (e) {
      state.themePending = null;
      renderThemePreview(null);
      const save = document.getElementById('theme-save');
      if (save) save.disabled = true;
      themeNote(e.message || 'Theme file refused', true);
    }
  });
  const save = document.getElementById('theme-save');
  if (save) save.addEventListener('click', async () => {
    if (!state.themePending) return;
    try {
      const res = await fetchJson('/api/themes/save', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: state.themePending })
      });
      state.customThemes = Array.isArray(res.themes) ? res.themes : state.customThemes;
      state.themePending = null;
      save.disabled = true;
      renderThemePreview(null);
      renderTopbarThemes();
      renderThemeList();
      if (res.theme) activateUploadedTheme(res.theme);
      themeNote(res.note || 'Theme saved and applied.');
      showToast('Theme saved and applied.');
    } catch (e) { themeNote(e.message || 'Save failed', true); }
  });
}

/* ---------------- Pass 105: Settings, Usage and local presets ---------------- */

function buildSettingList(input, row, values) {
  input.textContent = '';
  const kind = row.item_type || 'string';
  input.dataset.itemType = kind;
  const rows = Array.isArray(values) ? values : [];
  const addRow = (val) => {
    let field;
    if (kind === 'json') {
      // Lists of objects (for example the benchmark test catalog) are edited in
      // their config file. Show a readable label and keep the full JSON for save.
      const obj = (val && typeof val === 'object') ? val : {};
      const labelText = (obj.id ? String(obj.id) : 'item') + (obj.title ? (' — ' + String(obj.title)) : (obj.name ? (' — ' + String(obj.name)) : ''));
      field = el('div', { class: 'setting-list-item setting-list-json', 'aria-label': row.label + ' item', title: 'Edit this structured item in ' + (row.file || 'its config file') }, labelText);
      field.dataset.json = JSON.stringify(val);
    } else {
      field = el('input', { type: 'text', class: 'setting-list-item', spellcheck: 'false', 'aria-label': row.label + ' item' });
      field.value = val === null || val === undefined ? '' : String(val);
    }
    const del = el('button', { type: 'button', class: 'btn btn-ghost btn-xs setting-list-remove', title: 'Remove this item' }, 'Remove');
    const line = el('div', { class: 'setting-list-row' }, field, del);
    del.addEventListener('click', () => line.remove());
    input.append(line);
  };
  rows.forEach(addRow);
  if (kind === 'json') {
    input.append(el('p', { class: 'setting-list-note' }, 'Structured items cannot be edited here. Remove deletes one when you Save; edit values in ' + (row.file || 'the config file') + '.'));
    return;
  }
  const add = el('button', { type: 'button', class: 'btn btn-ghost btn-xs setting-list-add' }, 'Add item');
  add.addEventListener('click', () => {
    addRow('');
    const fields = input.querySelectorAll('.setting-list-item');
    if (fields.length) fields[fields.length - 1].focus();
  });
  input.append(add);
}

function fillSettingInput(row, input, value) {
  if (row.type === 'bool') { input.checked = !!value; return; }
  if (row.type === 'list') { buildSettingList(input, row, value); return; }
  if (row.type === 'object') { input.value = JSON.stringify(value); return; }
  input.value = (value === null || value === undefined) ? '' : String(value);
}

function settingInputFor(row) {
  const id = 'set-' + row.id.replace(/[^a-zA-Z0-9_-]/g, '-');
  let input;
  if (row.type === 'bool') {
    input = el('input', { class: 'setting-input setting-switch', type: 'checkbox', role: 'switch', 'aria-label': row.label });
    input.checked = !!row.value;
  } else if (row.type === 'int' || row.type === 'float') {
    const attrs = { class: 'setting-input', type: 'number', step: row.step || (row.type === 'float' ? 'any' : '1'), 'aria-label': row.label };
    if (row.min !== undefined && row.min !== null) attrs.min = String(row.min);
    if (row.max !== undefined && row.max !== null) attrs.max = String(row.max);
    input = el('input', attrs);
    input.value = row.value === null || row.value === undefined ? '' : String(row.value);
  } else if (Array.isArray(row.choices) && row.choices.length) {
    input = el('select', { class: 'setting-input', 'aria-label': row.label });
    for (const c of row.choices) input.append(el('option', { value: c }, c));
    input.value = String(row.value);
  } else if (row.type === 'list') {
    input = el('div', { class: 'setting-input setting-list' });
    buildSettingList(input, row, row.value);
  } else if (row.type === 'object') {
    input = el('textarea', { class: 'setting-input setting-json', rows: 2, spellcheck: 'false', 'aria-label': row.label });
    input.value = JSON.stringify(row.value);
  } else if (String(row.value || '').length > 120) {
    input = el('textarea', { class: 'setting-input setting-json', rows: 2, spellcheck: 'false', 'aria-label': row.label });
    input.value = String(row.value || '');
  } else {
    input = el('input', { class: 'setting-input', type: 'text', spellcheck: 'false', 'aria-label': row.label });
    input.value = String(row.value || '');
  }
  input.id = id;
  return input;
}

function readSettingInput(row, input) {
  if (row.type === 'bool') return !!input.checked;
  if (row.type === 'int') {
    if (!/^-?\d+$/.test(String(input.value).trim())) throw new Error('value must be a whole number');
    return parseInt(input.value, 10);
  }
  if (row.type === 'float') {
    const n = Number(String(input.value).trim());
    if (!Number.isFinite(n)) throw new Error('value must be a number');
    return n;
  }
  if (row.type === 'list') {
    const kind = input.dataset.itemType || 'string';
    const out = [];
    for (const field of Array.from(input.querySelectorAll('.setting-list-item'))) {
      if (kind === 'json') {
        try { out.push(JSON.parse(field.dataset.json || 'null')); } catch (e) { throw new Error('a structured list item is not valid JSON'); }
        continue;
      }
      const raw = String(field.value || '');
      if (kind === 'int') {
        if (!/^-?\d+$/.test(raw.trim())) throw new Error('every list item must be a whole number');
        out.push(parseInt(raw.trim(), 10));
      } else if (kind === 'float') {
        const n = Number(raw.trim());
        if (raw.trim() === '' || !Number.isFinite(n)) throw new Error('every list item must be a number');
        out.push(n);
      } else {
        out.push(raw);
      }
    }
    return out;
  }
  if (row.type === 'object') {
    try { return JSON.parse(input.value); } catch (e) { throw new Error('value is not valid JSON: ' + e.message); }
  }
  return input.value;
}

function renderSettings(data) {
  const box = document.getElementById('settings-sections');
  const sum = document.getElementById('settings-summary');
  if (!box) return;
  box.textContent = '';
  const sections = (data && data.sections) || [];
  const searching = !!(data && data.query);
  if (sum) sum.textContent = sections.length ? (data.total + ' settings in ' + sections.length + ' section' + (sections.length === 1 ? '' : 's')) : (searching ? 'No setting matched that search.' : 'No settings were loaded.');
  const listNote = document.getElementById('settings-note');
  if (listNote && data && data.note) listNote.textContent = data.note;
  for (const sec of sections) {
    const det = el('details', { class: 'settings-section' });
    if (searching) det.open = true;
    const summary = el('summary', { class: 'settings-section-head' },
      el('strong', {}, sec.name), el('span', { class: 'settings-count' }, String(sec.count)));
    det.append(summary);
    const body = el('div', { class: 'settings-section-body' });
    for (const row of sec.settings) {
      const wrap = el('div', { class: 'setting-row', dataset: { settingId: row.id } });
      const badge = row.restart ? el('span', { class: 'setting-restart-badge', title: row.restart_note || '' },
        row.needs_rebuild ? 'Needs a restart · Rebuilds llama-swap' : 'Needs a restart') : null;
      const head = el('div', { class: 'setting-head' },
        el('strong', { class: 'setting-label' }, row.label),
        el('code', { class: 'setting-key' }, row.key),
        el('span', { class: 'setting-file' }, row.file),
        badge);
      const help = el('p', { class: 'setting-help' }, row.help);
      const input = settingInputFor(row);
      const err = el('p', { class: 'setting-error', role: 'alert', hidden: true });
      const save = el('button', { type: 'button', class: 'btn btn-primary btn-xs' }, 'Save');
      const reset = el('button', { type: 'button', class: 'btn btn-ghost btn-xs', title: 'Reset this setting to the shipped default' }, 'Reset to default');
      const line = el('div', { class: 'setting-line' }, input, save, reset);
      const setErr = (msg) => { err.textContent = msg || ''; err.hidden = !msg; };
      save.addEventListener('click', async () => {
        let value;
        try { value = readSettingInput(row, input); } catch (e) { setErr(e.message); return; }
        try {
          const res = await fetchJson('/api/settings/save', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: row.id, value })
          });
          setErr('');
          if (res.setting) {
            row.value = res.setting.value;
            row.default = res.setting.default;
            fillSettingInput(row, input, row.value);
          }
          const note = document.getElementById('settings-note');
          if (note) note.textContent = 'Saved ' + row.key + ' in ' + row.file + '. ' + (res.restart_note || '');
          showToast('Setting saved.');
          loadUsage();
        } catch (e) { setErr(e.message || 'Value refused'); }
      });
      reset.addEventListener('click', async () => {
        if (!window.confirm('Reset ' + row.key + ' to the shipped default?')) return;
        try {
          const res = await fetchJson('/api/settings/reset', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: row.id })
          });
          setErr('');
          if (res.setting) {
            row.value = res.setting.value;
            row.default = res.setting.default;
            fillSettingInput(row, input, row.value);
          }
          const note = document.getElementById('settings-note');
          if (note) note.textContent = 'Reset ' + row.key + ' to the shipped default. ' + (res.restart_note || '');
          showToast('Setting reset.');
        } catch (e) { setErr(e.message || 'Reset failed'); }
      });
      wrap.append(head, help, line, err);
      body.append(wrap);
    }
    det.append(body);
    box.append(det);
  }
  filterSettingsPages(searching ? String((data && data.query) || '').trim().toLowerCase() : '');
  fillPresetButtons(data && data.presets);
}

function filterSettingsPages(query) {
  for (const det of Array.from(document.querySelectorAll('details.settings-page'))) {
    const hay = ((det.dataset.search || '') + ' ' + det.dataset.pageSection + ' ' + det.textContent.slice(0, 400)).toLowerCase();
    const hit = !query || hay.includes(query);
    det.hidden = !hit;
    if (query && hit) det.open = true;
  }
}

/* ---------------- Pass 108: MCP tool servers ---------------- */

async function mcpSettle(id, action, row) {
  const label = row.querySelector('.mcp-pending-text');
  const btns = row.querySelectorAll('button');
  btns.forEach(b => { b.disabled = true; });
  try {
    const url = action === 'keep' ? '/api/mcp/keep' : '/api/mcp/undo';
    const res = await fetchJson(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id })
    });
    if (label) {
      if (action === 'keep') {
        const out = res.result || {};
        const srv = out.server_name || out.server || 'tool server';
        const text = out.result ? ' Result: ' + String(out.result).slice(0, 240) : '';
        label.textContent = 'Tool: ran on ' + srv + '.' + text;
      } else {
        label.textContent = 'Tool: denied. It did not run.';
      }
    }
    btns.forEach(b => b.remove());
  } catch (e) {
    btns.forEach(b => { b.disabled = false; });
    if (label) label.textContent = 'Tool: ' + (e.message || 'approval failed');
  }
}

function appendMcpExtras(msg, res) {
  const rows = Array.isArray(res.mcp_pending) ? res.mcp_pending : [];
  for (const c of rows) {
    if (!c || c.kind !== 'mcp' || c.state !== 'pending') continue;
    const row = el('div', { class: 'mcp-pending' });
    row.dataset.approvalId = c.id;
    const srv = c.server_name || c.server || 'tool server';
    row.append(el('span', { class: 'mcp-pending-text' },
      'Tool: ' + (c.tool || 'tool') + ' on ' + srv + ' is waiting for your approval. Nothing ran yet.'));
    const yes = el('button', { type: 'button' }, 'Yes, run it');
    const no = el('button', { type: 'button' }, 'No');
    yes.addEventListener('click', () => mcpSettle(c.id, 'keep', row));
    no.addEventListener('click', () => mcpSettle(c.id, 'undo', row));
    row.append(yes, no);
    msg.append(row);
  }
  for (const n of (Array.isArray(res.mcp_notes) ? res.mcp_notes : [])) {
    if (n) msg.append(el('p', { class: 'mcp-note-line' }, n));
  }
}

/* ---------------- Pass 107: Skills editor in Settings ---------------- */

function skillsNote(text, isError = false) {
  const n = document.getElementById('skills-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'skills-note' + (isError ? ' is-error' : '');
}

function skillById(id) {
  return (state.skills || []).find(s => s.id === id) || null;
}

function renderSkillsList() {
  const list = document.getElementById('skills-list');
  if (!list) return;
  list.textContent = '';
  if (trashArmed) trashReset();
  const rows = state.skills || [];
  if (!rows.length) {
    list.append(el('p', { class: 'skills-empty' }, 'No skills yet. Press New skill to add one.'));
  }
  for (const s of rows) {
    const active = s.id === state.skillSelected;
    const label = s.name || s.id;
    const wrap = el('div', { class: 'skills-row-wrap', role: 'listitem', dataset: { skillId: s.id } });
    const btn = el('button', {
      type: 'button', class: 'skills-row' + (active ? ' is-active' : '') +
        (s.enabled === false ? ' is-off' : ''),
      'aria-pressed': active ? 'true' : 'false',
      dataset: { skillId: s.id }
    },
      el('span', { class: 'skills-row-top' },
        el('strong', {}, label),
        s.builtin ? el('span', { class: 'skills-tag' }, 'Built-in') : el('span', { class: 'skills-tag is-custom' }, 'Custom'),
        el('span', { class: 'skills-state' + (s.enabled === false ? ' is-off' : '') }, s.enabled === false ? 'Off' : 'On')),
      el('span', { class: 'skills-row-desc' }, s.description || ''),
      el('span', { class: 'skills-row-id' }, '/' + s.id));
    btn.addEventListener('click', () => {
      state.skillSelected = s.id;
      renderSkillsList();
      renderSkillEditor();
    });
    wrap.append(btn);
    if (s.builtin) {
      wrap.append(trashButton('skill', s.id, label,
        { disabled: true, disabledTitle: 'Built-in skills cannot be deleted. Select it and use Reset built-in.' }));
    } else {
      const t = trashButton('skill', s.id, label, {});
      t.addEventListener('click', (ev) => trashClick('skill', s.id, label, ev));
      wrap.append(t);
    }
    wrap.addEventListener('mouseenter', () => {
      if (trashArmed && !(trashArmed.kind === 'skill' && trashArmed.id === s.id)) {
        trashApply({ type: 'leave', kind: 'skill', id: s.id });
      }
    });
    list.append(wrap);
  }
  const pathEl = document.getElementById('skills-path');
  if (pathEl) pathEl.textContent = 'Skill files live in ' + (state.skillsDir || 'website/data/skills') + '. Up to ' + (state.skillsMaxAttach || 3) + ' attach to one message.';
}

function renderSkillEditor() {
  const s = skillById(state.skillSelected);
  const nameEl = document.getElementById('skills-name');
  const descEl = document.getElementById('skills-description');
  const kwEl = document.getElementById('skills-keywords');
  const enEl = document.getElementById('skills-enabled');
  const instEl = document.getElementById('skills-instructions');
  const delBtn = document.getElementById('skills-delete');
  const resetBtn = document.getElementById('skills-reset');
  if (nameEl) nameEl.value = s ? (s.name || '') : '';
  if (descEl) descEl.value = s ? (s.description || '') : '';
  if (kwEl) kwEl.value = s ? (s.keywords || []).join(', ') : '';
  if (enEl) enEl.checked = s ? s.enabled !== false : true;
  if (instEl) instEl.value = s ? (s.instructions || '') : '';
  if (delBtn) delBtn.disabled = !s || !!s.builtin;
  if (resetBtn) resetBtn.disabled = !(s && s.builtin);
}

function initSkills() {
  const newBtn = document.getElementById('skills-new');
  if (newBtn) newBtn.addEventListener('click', () => {
    state.skillSelected = null;
    renderSkillsList();
    renderSkillEditor();
    skillsNote('New skill: fill the fields and press Save.');
    const nameEl = document.getElementById('skills-name');
    if (nameEl) nameEl.focus();
  });
  const saveBtn = document.getElementById('skills-save');
  if (saveBtn) saveBtn.addEventListener('click', async () => {
    const body = {
      name: (document.getElementById('skills-name') || {}).value || '',
      description: (document.getElementById('skills-description') || {}).value || '',
      keywords: (document.getElementById('skills-keywords') || {}).value || '',
      enabled: !!((document.getElementById('skills-enabled') || {}).checked),
      instructions: (document.getElementById('skills-instructions') || {}).value || ''
    };
    if (state.skillSelected) body.id = state.skillSelected;
    try {
      const res = await fetchJson('/api/skills', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      state.skills = Array.isArray(res.skills) ? res.skills : [];
      state.skillSelected = res.skill ? res.skill.id : state.skillSelected;
      renderSkillsList();
      renderSkillEditor();
      for (const tab of ['chat', 'coding']) { if (CMD_UI[tab].open) cmdInputChanged(tab); renderPickedSkills(tab); }
      skillsNote(res.note || 'Skill saved.');
      showToast('Skill saved.');
    } catch (e) { skillsNote(e.message || 'Could not save the skill', true); }
  });
  const delBtn = document.getElementById('skills-delete');
  if (delBtn) delBtn.addEventListener('click', () => {
    const id = state.skillSelected;
    if (!id) return;
    const sk = (state.skills || []).find(s => s.id === id);
    const label = (sk && sk.name) || id;
    cwOpenConfirm({
      title: 'Delete skill ' + label + '?',
      text: 'Delete the skill "' + label + '"? This cannot be undone.',
      okLabel: 'Delete skill',
      onOk: async () => {
        try {
          const res = await fetchJson('/api/skills/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) });
          state.skills = Array.isArray(res.skills) ? res.skills : [];
          state.skillSelected = null;
          renderSkillsList();
          renderSkillEditor();
          for (const tab of ['chat', 'coding']) { if (CMD_UI[tab].open) cmdInputChanged(tab); renderPickedSkills(tab); }
          skillsNote(res.note || 'Skill deleted.');
          showToast('Skill deleted.');
        } catch (e) { skillsNote(e.message || 'Could not delete the skill', true); }
      }
    });
  });
  const resetBtn = document.getElementById('skills-reset');
  if (resetBtn) resetBtn.addEventListener('click', async () => {
    const id = state.skillSelected;
    if (!id) return;
    try {
      const res = await fetchJson('/api/skills/reset', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) });
      state.skills = Array.isArray(res.skills) ? res.skills : [];
      renderSkillsList();
      renderSkillEditor();
      skillsNote(res.note || 'Built-in skill reset.');
      showToast('Built-in skill reset.');
    } catch (e) { skillsNote(e.message || 'Could not reset the skill', true); }
  });
  const uploadBtn = document.getElementById('skills-upload');
  const uploadInput = document.getElementById('skills-upload-input');
  if (uploadBtn && uploadInput) {
    uploadBtn.addEventListener('click', () => uploadInput.click());
    uploadInput.addEventListener('change', async () => {
      const file = (uploadInput.files || [])[0];
      if (!file) return;
      await skillsUploadSend(file, false);
      uploadInput.value = '';
    });
  }
}

/* ---------------- Pass 142r: skill upload and two-click trashcan delete ---------------- */

let trashArmed = null;

function trashKindWord(kind) {
  return kind === 'skill' ? 'skill' : 'tool server';
}

function trashTitle(kind, label, armed) {
  if (armed) return 'Click again to delete this ' + trashKindWord(kind) + ' "' + label + '".';
  return 'Delete this ' + trashKindWord(kind) + ' "' + label + '".';
}

/* Pure state machine for the two-click trashcan: first click arms, second click deletes,
   any click elsewhere, Escape or moving to another box resets with nothing deleted. */
function trashNextState(cur, action) {
  const act = action || {};
  if (act.type === 'click') {
    if (cur && cur.kind === act.kind && cur.id === act.id) {
      return { state: null, delete: { kind: cur.kind, id: cur.id, label: cur.label || cur.id } };
    }
    return { state: { kind: act.kind, id: act.id, label: act.label || act.id }, delete: null };
  }
  if (act.type === 'escape' || act.type === 'other') return { state: null, delete: null };
  if (act.type === 'leave') {
    if (cur && (cur.kind !== act.kind || cur.id !== act.id)) return { state: null, delete: null };
    return { state: cur, delete: null };
  }
  return { state: cur, delete: null };
}

function trashButton(kind, id, label, opts = {}) {
  const btn = el('button', {
    type: 'button', class: 'trash-btn',
    title: opts.disabled ? (opts.disabledTitle || 'Cannot delete this item.')
      : trashTitle(kind, label, false),
    'aria-label': opts.disabled ? (label + ' cannot be deleted')
      : ('Delete ' + trashKindWord(kind) + ' ' + label),
    'aria-pressed': 'false'
  }, '\uD83D\uDDD1');
  btn.setAttribute('data-trash-kind', kind);
  btn.setAttribute('data-trash-id', id);
  btn.setAttribute('data-trash-label', label);
  if (opts.disabled) btn.disabled = true;
  return btn;
}

function trashPaint() {
  document.querySelectorAll('.trash-btn').forEach((b) => {
    if (b.disabled) return;
    const kind = b.getAttribute('data-trash-kind') || '';
    const id = b.getAttribute('data-trash-id') || '';
    const label = b.getAttribute('data-trash-label') || id;
    const armed = !!(trashArmed && trashArmed.kind === kind && trashArmed.id === id);
    b.classList.toggle('is-armed', armed);
    b.title = trashTitle(kind, label, armed);
    const word = trashKindWord(kind);
    b.setAttribute('aria-label', armed ? ('Click again to delete ' + word + ' ' + label) : ('Delete ' + word + ' ' + label));
    b.setAttribute('aria-pressed', armed ? 'true' : 'false');
  });
}

function trashNote(kind, text, isError = false) {
  const n = document.getElementById(kind === 'skill' ? 'skills-upload-note' : 'mcp-trash-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'skills-note' + (isError ? ' is-error' : '');
}

function trashClearNote(kind) {
  const n = document.getElementById(kind === 'skill' ? 'skills-upload-note' : 'mcp-trash-note');
  if (n && (n.textContent || '').indexOf('Click the red trashcan again') === 0) {
    n.textContent = '';
    n.className = 'skills-note';
  }
}

function trashApply(action) {
  const prev = trashArmed;
  const next = trashNextState(prev, action);
  if (next.delete) {
    trashArmed = null;
    trashPaint();
    if (prev) trashClearNote(prev.kind);
    trashDoDelete(next.delete.kind, next.delete.id, next.delete.label || (prev && prev.label) || next.delete.id);
    return true;
  }
  if (prev && (!next.state || next.state.kind !== prev.kind || next.state.id !== prev.id)) {
    trashClearNote(prev.kind);
  }
  trashArmed = next.state;
  trashPaint();
  return false;
}

function trashReset() {
  if (!trashArmed) return;
  trashApply({ type: 'other' });
}

function trashClick(kind, id, label, ev) {
  if (ev) { ev.preventDefault(); ev.stopPropagation(); }
  if (trashApply({ type: 'click', kind, id, label })) return;
  trashNote(kind, 'Click the red trashcan again to delete "' + label + '".');
}

function cmdRefreshSkillsUi() {
  if (typeof cmdInputChanged === 'function') {
    for (const tab of ['chat', 'coding']) { if (CMD_UI[tab].open) cmdInputChanged(tab); }
  }
  if (typeof renderPickedSkills === 'function') {
    for (const tab of ['chat', 'coding']) renderPickedSkills(tab);
  }
}

async function refreshLocalSkillsList() {
  if (typeof skillsMarketState !== 'function' || typeof renderLocalSkills !== 'function') return;
  try {
    const tc = await fetchJson('/api/skills-market/this-computer');
    const st = skillsMarketState();
    st.local = Array.isArray(tc.local) ? tc.local : [];
    st.builtins = Array.isArray(tc.builtins) ? tc.builtins : [];
    renderLocalSkills();
  } catch (e) { /* the main list above is already up to date */ }
}

async function trashDoDelete(kind, id, label) {
  if (kind === 'skill') {
    try {
      const res = await fetchJson('/api/skills/delete', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id })
      });
      state.skills = Array.isArray(res.skills) ? res.skills : [];
      if (state.skillSelected === id) state.skillSelected = null;
      renderSkillsList();
      renderSkillEditor();
      cmdRefreshSkillsUi();
      const note = res.note || 'Skill deleted.';
      skillsNote(note);
      trashNote('skill', note + (res.backup ? ' Backup saved first in ' + res.backup + '.' : ''));
      showToast('Skill deleted.');
      await refreshLocalSkillsList();
    } catch (e) { trashNote('skill', e.message || 'Could not delete the skill.', true); }
    return;
  }
  try {
    const res = await fetchJson('/api/mcp/delete', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id })
    });
    state.mcpServers = Array.isArray(res.servers) ? res.servers : [];
    if (state.mcpSelected === id) state.mcpSelected = null;
    delete state.mcpTest[id];
    renderMcpList();
    renderMcpEditor();
    const note = res.note || 'Tool server deleted.';
    mcpNote(note);
    trashNote('mcp', note + (res.backup ? ' Backup saved first in ' + res.backup + '.' : ''));
    showToast('Tool server deleted.');
  } catch (e) { trashNote('mcp', e.message || 'Could not delete the tool server.', true); }
}

function initTrashDelete() {
  document.addEventListener('pointerdown', (ev) => {
    if (!trashArmed) return;
    const t = ev.target && ev.target.closest ? ev.target.closest('.trash-btn') : null;
    if (t && t.dataset.trashKind === trashArmed.kind && t.dataset.trashId === trashArmed.id) return;
    trashApply({ type: 'other' });
  }, true);
  document.addEventListener('click', (ev) => {
    if (!trashArmed) return;
    const t = ev.target && ev.target.closest ? ev.target.closest('.trash-btn') : null;
    if (t) return;
    trashApply({ type: 'other' });
  });
  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && trashArmed) trashApply({ type: 'escape' });
  });
}

function skillsUploadNote(text, isError = false) {
  const n = document.getElementById('skills-upload-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'skills-note' + (isError ? ' is-error' : '');
}

async function skillsUploadSend(file, overwrite) {
  const name = (file && file.name) ? String(file.name) : '';
  if (!name) { skillsUploadNote('Choose a Markdown skill file (.md) to upload.', true); return; }
  if (Number(file && file.size) > 64 * 1024) {
    skillsUploadNote(name + ' is too big. A skill file can be at most 64 KB.', true);
    return;
  }
  let data;
  try {
    data = await fileToBase64(file, name + ' could not be read.',
      name + ' is too big to upload. A skill file can be at most 64 KB.');
  } catch (e) {
    skillsUploadNote(e.message || (name + ' could not be read.'), true);
    return;
  }
  skillsUploadNote('Uploading ' + name + '...');
  try {
    const res = await fetchJson('/api/skills/upload', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, data, overwrite: !!overwrite, confirm: overwrite ? 'OVERWRITE' : '' })
    });
    state.skills = Array.isArray(res.skills) ? res.skills : [];
    if (res.dir) state.skillsDir = res.dir;
    state.skillSelected = res.skill ? res.skill.id : state.skillSelected;
    renderSkillsList();
    renderSkillEditor();
    cmdRefreshSkillsUi();
    const note = res.note || 'Skill uploaded.';
    skillsNote(note);
    skillsUploadNote(note);
    showToast(res.overwritten ? 'Skill replaced.' : 'Skill uploaded.');
    await refreshLocalSkillsList();
  } catch (e) {
    const d = e && e.data ? e.data : null;
    if (e && e.status === 409 && d && d.exists) {
      const existing = d.existing_name || d.skill_id || 'this skill';
      skillsUploadNote((e && e.message) ? e.message : ('A skill named "' + existing + '" already exists.'), true);
      cwOpenConfirm({
        title: 'Replace skill ' + existing + '?',
        text: 'A skill named "' + existing + '" already exists. Replace it with the file "' + name + '"? Other skills stay the same.',
        okLabel: 'Overwrite skill',
        onOk: () => skillsUploadSend(file, true)
      });
      return;
    }
    skillsUploadNote((e && e.message) ? e.message : (name + ' could not be uploaded.'), true);
  }
}

/* ---------------- Pass 108: MCP tool servers in Settings ---------------- */

function mcpNote(text, isError = false) {
  const n = document.getElementById('mcp-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'skills-note' + (isError ? ' is-error' : '');
}

function mcpById(id) {
  return (state.mcpServers || []).find(s => s.id === id) || null;
}

function mcpValue(id) {
  const n = document.getElementById(id);
  return n ? String(n.value || '') : '';
}

function mcpSplitArgs(text) {
  return String(text || '').split(/\r?\n/).map(x => x.trim()).filter(x => x !== '');
}

function mcpFormBody() {
  const body = {
    name: mcpValue('mcp-name'),
    transport: mcpValue('mcp-transport') || 'stdio',
    command: mcpValue('mcp-command'),
    args: mcpSplitArgs(mcpValue('mcp-args')),
    url: mcpValue('mcp-url'),
    env: mcpValue('mcp-env'),
    env_file: mcpValue('mcp-env-file'),
    enabled: !!((document.getElementById('mcp-enabled') || {}).checked),
    auto_approve: !!((document.getElementById('mcp-auto') || {}).checked)
  };
  const timeout = mcpValue('mcp-timeout').trim();
  if (timeout !== '') body.timeout = Number(timeout);
  if (state.mcpSelected) body.id = state.mcpSelected;
  return body;
}

function mcpApplyTransportVisibility() {
  const kind = mcpValue('mcp-transport') || 'stdio';
  const stdio = document.getElementById('mcp-stdio-fields');
  const http = document.getElementById('mcp-http-fields');
  if (stdio) stdio.hidden = kind !== 'stdio';
  if (http) http.hidden = kind !== 'http';
}

function renderMcpList() {
  const list = document.getElementById('mcp-list');
  if (!list) return;
  list.textContent = '';
  const rows = state.mcpServers || [];
  if (!rows.length) {
    list.append(el('p', { class: 'skills-empty' }, 'No tool servers yet. Press New server to add one.'));
  }
  if (trashArmed) trashReset();
  for (const s of rows) {
    const where = s.transport === 'http' ? (s.url || 'http') : ([s.command || ''].concat(s.args || []).join(' ') || 'stdio');
    const label = s.name || s.id;
    const active = s.id === state.mcpSelected;
    const wrap = el('div', { class: 'mcp-row-wrap skills-row-wrap', role: 'listitem', dataset: { serverId: s.id } });
    const btn = el('button', {
      type: 'button', class: 'skills-row' + (active ? ' is-active' : '') +
        (s.enabled === false ? ' is-off' : ''),
      'aria-pressed': active ? 'true' : 'false',
      dataset: { serverId: s.id }
    },
      el('span', { class: 'skills-row-top' },
        el('strong', {}, label),
        el('span', { class: 'skills-tag' }, s.transport || 'stdio'),
        s.auto_approve ? el('span', { class: 'skills-tag is-custom' }, 'Auto') : null,
        el('span', { class: 'skills-state' + (s.enabled === false ? ' is-off' : '') }, s.enabled === false ? 'Off' : 'On')),
      el('span', { class: 'skills-row-desc' }, where.slice(0, 120)),
      el('span', { class: 'skills-row-id' }, s.id));
    btn.addEventListener('click', () => {
      state.mcpSelected = s.id;
      renderMcpList();
      renderMcpEditor();
    });
    wrap.append(btn);
    const t = trashButton('mcp', s.id, label, {});
    t.addEventListener('click', (ev) => trashClick('mcp', s.id, label, ev));
    wrap.append(t);
    wrap.addEventListener('mouseenter', () => {
      if (trashArmed && !(trashArmed.kind === 'mcp' && trashArmed.id === s.id)) {
        trashApply({ type: 'leave', kind: 'mcp', id: s.id });
      }
    });
    list.append(wrap);
  }
  const pathEl = document.getElementById('mcp-path');
  if (pathEl) pathEl.textContent = 'Servers live in ' + (state.mcpConfigFile || 'website/data/mcp/servers.json') + '. Env values stay on disk and are never shown back.';
}

function renderMcpTest(id) {
  const box = document.getElementById('mcp-test-result');
  const toolsEl = document.getElementById('mcp-tools');
  if (!box || !toolsEl) return;
  box.textContent = '';
  toolsEl.textContent = '';
  const key = id || '__new';
  const res = (state.mcpTest || {})[key];
  if (!res) {
    box.append(el('p', { class: 'footnote' }, 'Test connection to see the server name, version and its tools.'));
    return;
  }
  if (!res.ok) {
    box.className = 'mcp-test-result is-error';
    box.append(el('p', {}, 'Test failed: ' + (res.error || 'could not connect')));
    return;
  }
  box.className = 'mcp-test-result is-ok';
  const ver = res.version ? (' version ' + res.version) : '';
  box.append(el('p', {}, 'Server: ' + (res.name || '') + ver + ' · ' + (res.tool_count || 0) + ' tool' + ((res.tool_count || 0) === 1 ? '' : 's')));
  if (res.resources_offered) {
    box.append(el('p', { class: 'footnote' }, 'Resources offered: ' + (res.resource_count || 0)));
  }
  for (const t of (res.tools || [])) {
    const row = el('div', { class: 'mcp-tool-row' });
    row.append(el('strong', {}, t.name || ''));
    row.append(el('span', { class: 'mcp-tool-desc' }, t.description || 'No description.'));
    toolsEl.append(row);
  }
  if (!(res.tools || []).length) {
    toolsEl.append(el('p', { class: 'footnote' }, 'This server reported no tools.'));
  }
}

function renderMcpEditor() {
  const s = mcpById(state.mcpSelected);
  const set = (id, val) => { const n = document.getElementById(id); if (n) n.value = val == null ? '' : val; };
  set('mcp-name', s ? s.name : '');
  set('mcp-transport', s ? (s.transport || 'stdio') : 'stdio');
  set('mcp-command', s ? (s.command || '') : '');
  set('mcp-args', s ? (s.args || []).join('\n') : '');
  set('mcp-url', s ? (s.url || '') : '');
  set('mcp-env', s ? (s.env_keys || []).map(k => k + '=').join('\n') : '');
  set('mcp-env-file', s ? (s.env_file || '') : '');
  set('mcp-timeout', s ? String(s.timeout || 30) : '');
  const en = document.getElementById('mcp-enabled');
  const au = document.getElementById('mcp-auto');
  if (en) en.checked = s ? s.enabled !== false : true;
  if (au) au.checked = s ? !!s.auto_approve : false;
  const del = document.getElementById('mcp-delete');
  if (del) del.disabled = !s;
  mcpApplyTransportVisibility();
  renderMcpTest(state.mcpSelected || '__new');
}

async function loadMcp() {
  try {
    const res = await fetchJson('/api/mcp');
    state.mcpServers = Array.isArray(res.servers) ? res.servers : [];
    state.mcpConfigFile = res.config_file || '';
  } catch (e) {
    state.mcpServers = [];
  }
  if (state.mcpSelected && !mcpById(state.mcpSelected)) state.mcpSelected = null;
  if (typeof renderMcpList === 'function') renderMcpList();
  if (typeof renderMcpEditor === 'function') renderMcpEditor();
}

function initMcp() {
  const newBtn = document.getElementById('mcp-new');
  if (newBtn) newBtn.addEventListener('click', () => {
    state.mcpSelected = null;
    renderMcpList();
    renderMcpEditor();
    mcpNote('New tool server: fill the fields and press Save.');
    const nameEl = document.getElementById('mcp-name');
    if (nameEl) nameEl.focus();
  });
  const transport = document.getElementById('mcp-transport');
  if (transport) transport.addEventListener('change', mcpApplyTransportVisibility);
  const saveBtn = document.getElementById('mcp-save');
  if (saveBtn) saveBtn.addEventListener('click', async () => {
    const body = mcpFormBody();
    try {
      const res = await fetchJson('/api/mcp', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      state.mcpServers = Array.isArray(res.servers) ? res.servers : [];
      state.mcpSelected = res.server ? res.server.id : state.mcpSelected;
      renderMcpList();
      renderMcpEditor();
      mcpNote(res.note || 'Tool server saved.');
      showToast('Tool server saved.');
    } catch (e) { mcpNote(e.message || 'Could not save the tool server', true); }
  });
  const testBtn = document.getElementById('mcp-test');
  if (testBtn) testBtn.addEventListener('click', async () => {
    const body = mcpFormBody();
    const key = body.id || '__new';
    mcpNote('Testing connection...');
    try {
      const res = await fetchJson('/api/mcp/test', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      state.mcpTest[key] = res;
      renderMcpTest(key);
      if (res.ok) mcpNote(res.note || 'Connected.'); else mcpNote(res.error || 'Test failed', true);
    } catch (e) { mcpNote(e.message || 'Test failed', true); }
  });
  const delBtn = document.getElementById('mcp-delete');
  if (delBtn) delBtn.addEventListener('click', () => {
    const id = state.mcpSelected;
    if (!id) return;
    const srv = (state.mcpServers || []).find(s => s.id === id);
    const label = (srv && srv.name) || id;
    cwOpenConfirm({
      title: 'Delete tool server ' + label + '?',
      text: 'Delete the tool server "' + label + '"? Agents and chats that picked it lose its tools. This cannot be undone.',
      okLabel: 'Delete tool server',
      onOk: async () => {
        try {
          const res = await fetchJson('/api/mcp/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) });
          state.mcpServers = Array.isArray(res.servers) ? res.servers : [];
          state.mcpSelected = null;
          delete state.mcpTest[id];
          renderMcpList();
          renderMcpEditor();
          mcpNote(res.note || 'Tool server deleted.');
          showToast('Tool server deleted.');
        } catch (e) { mcpNote(e.message || 'Could not delete the tool server', true); }
      }
    });
  });
}

let settingsSearchTimer = null;
async function loadSettings(query) {
  try {
    const res = await fetchJson('/api/settings' + (query ? '?q=' + encodeURIComponent(query) : ''));
    state.settings = res;
    renderSettings(res);
    renderSettingEndpoints(res.endpoints || []);
  } catch (e) {
    const sum = document.getElementById('settings-summary');
    if (sum) {
      sum.textContent = 'Could not read settings: ' + (e.message || 'error') + ' ';
      const retry = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Try again');
      retry.addEventListener('click', () => loadSettings());
      sum.append(retry);
    }
  }
  loadScopePanel();
}

/* ---------------- Pass 110b: do-not-touch list in Settings ---------------- */
const SCOPE_KEYS = {
  path: 'paths', pathPattern: 'pathPatterns', window: 'windows',
  process: 'processes', folder: 'folders', drive: 'drives'
};
let scopeCache = null;
function scopeNote(text, isError) {
  const n = document.getElementById('scope-note');
  if (!n) return;
  n.textContent = text || '';
  n.className = 'settings-note' + (isError ? ' is-error' : '');
}
async function loadScopePanel() {
  const box = document.getElementById('settings-scope');
  if (!box) return;
  try {
    const res = await fetchJson('/api/computer/scope');
    scopeCache = res;
    renderScopePanel(res);
  } catch (e) {
    const d = document.getElementById('scope-defaults');
    if (d) d.textContent = 'Could not read the do-not-touch list: ' + (e.message || 'error');
  }
}
function renderScopePanel(res) {
  const box = document.getElementById('scope-defaults');
  const ownerBox = document.getElementById('scope-owner-list');
  const errBox = document.getElementById('scope-errors');
  if (!box) return;
  box.textContent = '';
  const activeLine = document.getElementById('scope-active');
  if (activeLine) {
    activeLine.textContent = res.active_list || ('Active list: ' + (res.os || 'this operating system') + ' rules');
  }
  const rows = Array.isArray(res.defaults) ? res.defaults : [];
  const byCat = new Map();
  for (const row of rows) {
    const cat = row.category || 'Rules';
    if (!byCat.has(cat)) byCat.set(cat, []);
    byCat.get(cat).push(row);
  }
  if (res.defaults_error) {
    box.append(el('p', { class: 'scope-error-line' }, res.defaults_error));
  }
  if (!rows.length && !res.defaults_error) {
    box.append(el('p', { class: 'footnote' }, 'No default rules were loaded.'));
  }
  for (const [cat, list] of byCat) {
    const group = el('div', { class: 'scope-group' }, el('h5', {}, cat));
    for (const row of list) {
      const targets = Array.isArray(row.targets) && row.targets.length
        ? el('span', { class: 'scope-targets' }, row.targets.join(' · ')) : null;
      const tag = row.mode ? (row.mode + (row.risk ? ' · ' + row.risk : '') + ' · read-only') : 'Built-in · read-only';
      const item = el('div', { class: 'scope-rule', role: 'listitem' },
        el('code', { class: 'scope-rule-id' }, row.id),
        el('span', { class: 'scope-badge' }, tag),
        el('span', { class: 'scope-reason' }, row.reason || ''),
        targets);
      group.append(item);
    }
    box.append(group);
  }
  if (errBox) {
    const errs = Array.isArray(res.owner_errors) ? res.owner_errors : [];
    errBox.textContent = '';
    errBox.hidden = !errs.length;
    for (const msg of errs) errBox.append(el('p', {}, msg));
  }
  if (!ownerBox) return;
  ownerBox.textContent = '';
  const entries = (res.owner && res.owner.entries) || {};
  const labels = { drives: 'Drive', folders: 'Folder name', paths: 'Full path',
    pathPatterns: 'Folder name pattern', windows: 'Window title', processes: 'Process' };
  let total = 0;
  for (const key of Object.keys(labels)) {
    for (const item of (entries[key] || [])) {
      total += 1;
      const remove = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Remove');
      remove.addEventListener('click', async () => {
        const current = ((scopeCache && scopeCache.owner && scopeCache.owner.entries) || {})[key] || [];
        const next = current.filter(x => x !== item);
        try {
          await fetchJson('/api/settings/save', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: 'computer-scope.json::' + key, value: next })
          });
          scopeNote('Removed your entry from ' + key + '.');
          showToast('Your entry removed.');
          await loadScopePanel();
        } catch (e) { scopeNote(e.message || 'Could not remove the entry', true); }
      });
      ownerBox.append(el('div', { class: 'scope-owner-row' },
        el('span', { class: 'scope-badge is-owner' }, labels[key]),
        el('code', {}, item), remove));
    }
  }
  if (!total) ownerBox.append(el('p', { class: 'footnote' }, 'Your own list is empty until you add folders, paths or other entries. The built-in default rules above always apply.'));
}
async function addScopeEntry() {
  const kindEl = document.getElementById('scope-entry-kind');
  const valEl = document.getElementById('scope-entry-value');
  if (!kindEl || !valEl) return;
  const kind = kindEl.value;
  const value = String(valEl.value || '').trim();
  const key = SCOPE_KEYS[kind] || 'paths';
  if (!value) { scopeNote('Type an entry first.', true); return; }
  const current = ((scopeCache && scopeCache.owner && scopeCache.owner.entries) || {})[key] || [];
  if (current.includes(value)) { scopeNote('That entry is already on your list.', true); return; }
  try {
    await fetchJson('/api/settings/save', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: 'computer-scope.json::' + key, value: current.concat([value]) })
    });
    valEl.value = '';
    scopeNote('Added your entry. It only adds protection; default rules cannot be changed here.');
    showToast('Do-not-touch entry added.');
    await loadScopePanel();
  } catch (e) { scopeNote(e.message || 'Could not add the entry', true); }
}
function initScopePanel() {
  const add = document.getElementById('scope-add');
  if (add) add.addEventListener('click', addScopeEntry);
  const val = document.getElementById('scope-entry-value');
  if (val) val.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); addScopeEntry(); } });
}

function renderSettingEndpoints(list) {
  const box = document.getElementById('preset-results');
  if (!box) return;
  if (!list.length) return;
  box.textContent = '';
  box.append(el('p', { class: 'preset-line' }, 'Saved endpoints: ' + list.map(e => e.name + ' (' + e.base_url + ')').join(' · ')));
}

function renderImportPreview(res) {
  const box = document.getElementById('settings-import-preview');
  if (!box) return;
  box.textContent = '';
  box.hidden = false;
  const head = el('div', { class: 'import-head' },
    el('strong', {}, res.dry_run ? 'Import preview (dry run)' : 'Import applied'),
    el('span', { class: 'import-counts' }, (res.counts.change || 0) + ' to change · ' + (res.counts.same || 0) + ' same · ' + (res.counts.error || 0) + ' refused'));
  box.append(head);
  const list = el('div', { class: 'import-list' });
  for (const ch of (res.changes || [])) {
    const row = el('div', { class: 'import-row is-' + ch.status });
    const label = (ch.file || ch.id) + ' · ' + (ch.key || '');
    const detail = ch.status === 'error' ? ('refused: ' + ch.reason) :
      (ch.status === 'same' ? 'no change' : (JSON.stringify(ch.old) + ' → ' + JSON.stringify(ch.new)));
    row.append(el('strong', {}, label), el('span', {}, detail));
    list.append(row);
  }
  box.append(list);
  if (res.dry_run && (res.counts.change || 0) > 0) {
    const apply = el('button', { type: 'button', class: 'btn btn-primary btn-sm' }, 'Apply import');
    apply.addEventListener('click', () => applyImport());
    box.append(apply);
  }
  const note = document.getElementById('settings-note');
  if (note) note.textContent = res.note || '';
}

let pendingImportText = '';
async function applyImport() {
  try {
    const res = await fetchJson('/api/settings/import', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ data: pendingImportText, apply: true })
    });
    renderImportPreview(res);
    showToast('Settings imported.');
    await loadSettings(($('#settings-search') || {}).value || '');
    loadUsage();
    loadEndpoints();
  } catch (e) {
    const note = document.getElementById('settings-note');
    if (note) note.textContent = e.message || 'Import failed';
  }
}

function initSettings() {
  const search = document.getElementById('settings-search');
  if (search) search.addEventListener('input', () => {
    clearTimeout(settingsSearchTimer);
    settingsSearchTimer = setTimeout(() => loadSettings(search.value.trim()), 220);
  });
  const exp = document.getElementById('settings-export');
  if (exp) exp.addEventListener('click', async () => {
    try {
      const res = await fetchJson('/api/settings/export');
      const text = JSON.stringify(res, null, 2);
      const blob = new Blob([text], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'bubba-settings-' + new Date().toISOString().slice(0, 10) + '.json';
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      const note = document.getElementById('settings-note');
      if (note) note.textContent = 'Exported ' + res.count + ' settings to one JSON file.';
    } catch (e) { const note = document.getElementById('settings-note'); if (note) note.textContent = e.message || 'Export failed'; }
  });
  const imp = document.getElementById('settings-import-file');
  if (imp) imp.addEventListener('change', async () => {
    const file = imp.files && imp.files[0];
    if (!file) return;
    pendingImportText = await file.text();
    imp.value = '';
    try {
      const res = await fetchJson('/api/settings/import', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: pendingImportText, apply: false })
      });
      renderImportPreview(res);
    } catch (e) {
      const pv = document.getElementById('settings-import-preview'); if (pv) { pv.textContent = ''; pv.hidden = true; }
      const note = document.getElementById('settings-note'); if (note) note.textContent = e.message || 'Import preview failed';
    }
  });
  const win = document.getElementById('usage-window');
  if (win) win.addEventListener('change', () => loadUsage(win.value));
  const scan = document.getElementById('settings-scan');
  if (scan) scan.addEventListener('click', scanPresets);
  for (const btn of Array.from(document.querySelectorAll('.preset-btn'))) {
    btn.addEventListener('click', () => {
      const id = btn.dataset.preset;
      if (id === 'custom') {
        const input = document.getElementById('preset-custom-name');
        if (input) input.focus();
        const note = document.getElementById('preset-note');
        if (note) note.textContent = 'Type a name, base URL and model id for a custom local server.';
        return;
      }
      addPreset(id, {});
    });
  }
  const form = document.getElementById('preset-custom-form');
  if (form) form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    addPreset('custom', {
      name: (document.getElementById('preset-custom-name') || {}).value || '',
      base_url: (document.getElementById('preset-custom-url') || {}).value || '',
      model: (document.getElementById('preset-custom-model') || {}).value || ''
    });
  });
}

function fillPresetButtons(presets) {
  if (!Array.isArray(presets)) return;
  for (const p of presets) {
    const btn = document.getElementById('preset-' + p.id);
    if (!btn) continue;
    btn.dataset.port = p.port || '';
  }
}

function presetStatusText(msg) {
  return String(msg || '').trim().replace(/\s*Use (?:port )?\d+ instead\.?\s*$/i, '').trim();
}

async function addPreset(id, extra) {
  const note = document.getElementById('preset-note');
  if (note) { note.textContent = 'Adding local server...'; note.className = 'serving-note'; }
  try {
    const res = await fetchJson('/api/settings/presets/add', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.assign({ preset_id: id }, extra || {}))
    });
    if (note) { note.textContent = res.note || 'Local server added.'; note.className = 'serving-note'; }
    showToast('Local server added.');
    await loadEndpoints();
    if (state.activeTab === 'settings') await loadSettings(($('#settings-search') || {}).value || '');
  } catch (e) {
    const rawMsg = e.message || 'Could not add the server';
    const msg = presetStatusText(rawMsg) || rawMsg;
    if (note) {
      note.textContent = msg;
      note.className = 'serving-note is-error';
      if (id === 'llamacpp' && /8093/.test(rawMsg)) {
        const alt = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Use 8093 instead');
        alt.addEventListener('click', () => addPreset('llamacpp', { use_alt: true }));
        note.append(' ', alt);
      }
    }
    showToast(msg, true);
  }
}

async function scanPresets() {
  const box = document.getElementById('preset-results');
  const note = document.getElementById('preset-note');
  if (note) { note.className = 'serving-note'; note.textContent = 'Scanning loopback ports...'; }
  try {
    const res = await fetchJson('/api/settings/scan', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
    });
    if (!box) return;
    box.textContent = '';
    for (const p of (res.presets || [])) {
      const row = el('div', { class: 'preset-line' + (p.answering ? ' is-answering' : '') });
      const status = p.answering ? ('answering · ' + (p.models.length ? p.models.join(', ') : 'no model ids')) : (presetStatusText(p.note) || 'no answer');
      row.append(el('strong', {}, p.name), el('span', {}, (p.port ? 'port ' + p.port + ' · ' : '') + status));
      if (p.answering && p.models && p.models.length) {
        const add = el('button', { type: 'button', class: 'btn btn-primary btn-xs' }, 'Add');
        add.addEventListener('click', () => addPreset(p.id, { model: p.models[0], models: p.models }));
        row.append(add);
      }
      if (p.busy && p.alt_port) {
        const alt = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Use ' + p.alt_port + ' instead');
        alt.addEventListener('click', () => addPreset(p.id, { use_alt: true }));
        row.append(alt);
      }
      box.append(row);
    }
    if (note) note.textContent = res.note || 'Scan done.';
  } catch (e) {
    if (note) note.textContent = e.message || 'Scan failed';
  }
}

function usageBar(value, max) {
  const bar = el('div', { class: 'usage-bar', 'aria-hidden': 'true' });
  const fill = el('span', { class: 'usage-bar-fill' });
  const pct = max > 0 ? Math.max(2, Math.min(100, Math.round((value / max) * 100))) : 0;
  fill.style.width = pct + '%';
  bar.append(fill);
  return bar;
}

function renderUsage(res) {
  const storage = document.getElementById('usage-storage');
  const tables = document.getElementById('usage-tables');
  const note = document.getElementById('usage-note');
  if (!res || !res.groups) return;
  if (note) note.textContent = (res.window_label || res.window) + ' · ' + res.total_rows + ' row' + (res.total_rows === 1 ? '' : 's') + (res.estimated_rows ? ' · ' + res.estimated_rows + ' estimated' : '');
  if (storage) {
    storage.textContent = '';
    const st = res.storage || {};
    const disk = st.disk || {};
    const ram = st.ram || {};
    const backups = st.backups || {};
    const ramUsed = ram.used_gb != null ? Number(ram.used_gb).toFixed(2) + ' GB' : (ram.used_bytes != null ? fmtBytes(ram.used_bytes) : '—');
    const ramTotal = ram.total_gb != null ? Number(ram.total_gb).toFixed(2) + ' GB' : (ram.total_bytes != null ? fmtBytes(ram.total_bytes) : '—');
    const ramLimit = ram.limit_gb != null ? ' (limit ' + Number(ram.limit_gb).toFixed(1) + ' GB)' : '';
    const items = [
      ['RAM', ramUsed + ' of ' + ramTotal + ramLimit],
      ['Disk free', disk.free_bytes != null ? fmtBytes(disk.free_bytes) + (disk.total_bytes ? ' of ' + fmtBytes(disk.total_bytes) : '') : '—'],
      ['Backups', backups.bytes != null ? fmtBytes(backups.bytes) + ' · ' + backups.files + ' files' : '—'],
      ['Computer actions', String(res.computer_actions != null ? res.computer_actions : 0)]
    ];
    for (const [k, v] of items) {
      storage.append(el('div', { class: 'usage-store' }, el('span', { class: 'usage-store-key' }, k), el('strong', {}, v)));
    }
  }
  const modelBox = document.getElementById('usage-model-totals');
  if (modelBox) {
    modelBox.textContent = '';
    const rows = Array.isArray(res.model_totals) ? res.model_totals.slice() : [];
    if (!rows.length) modelBox.append(el('p', { class: 'usage-model-empty' }, 'No saved usage records yet.'));
    const maxTotal = rows.reduce((m, r) => Math.max(m, Number(r.total_tokens) || 0), 0);
    for (const r of rows) {
      const del = el('button', { class: 'usage-model-del', type: 'button', title: 'Delete all saved records for ' + r.model, 'aria-label': 'Delete usage records for ' + r.model }, '\u2715');
      del.addEventListener('click', async () => {
        const ok = window.confirm('Delete all token records for "' + r.model + '"? Every other model stays.');
        if (!ok) return;
        try {
          const out = await fetchJson('/api/usage/model/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ model: r.model }) });
          showToast(out.note || ('Deleted the records for ' + r.model + '.'));
          await loadUsage();
        } catch (e) { showToast(e.message || 'Could not delete the records for this model.', true); }
      });
      modelBox.append(el('div', { class: 'usage-model-row', 'data-model': r.model },
        el('span', { class: 'usage-model-name' }, r.model + (r.estimated_rows ? ' (est.)' : '')),
        usageBar(Number(r.total_tokens) || 0, maxTotal),
        el('strong', { class: 'usage-model-num' }, (Number(r.total_tokens) || 0).toLocaleString('en-US') + ' tokens'),
        del));
    }
  }
  if (!tables) return;
  tables.textContent = '';
  for (const gname of ['WORK', 'SEPARATE']) {
    const g = res.groups[gname];
    if (!g) continue;
    const block = el('div', { class: 'usage-group' });
    const title = gname === 'WORK' ? 'WORK · chat, agents, sub-agents, coding, tools, missions' : 'SEPARATE · benchmarks, judge, fine-tuning';
    block.append(el('div', { class: 'usage-group-head' }, el('h4', {}, title),
      el('span', {}, g.total_tokens.toLocaleString('en-US') + ' tokens · ' + g.rows + ' rows')));
    const table = el('table', { class: 'usage-table' });
    table.append(el('thead', {}, el('tr', {},
      el('th', {}, 'Source'), el('th', {}, 'Tokens'), el('th', {}, 'Rows'), el('th', {}, 'Share'))));
    const tbody = el('tbody', {});
    for (const s of g.sources) {
      const tr = el('tr', {});
      const srcCell = el('td', { class: 'usage-src' },
        el('strong', {}, s.source),
        s.estimated_rows ? el('span', { class: 'usage-est', title: 'Some rows are estimated' }, 'est.') : null);
      tr.append(srcCell,
        el('td', {}, s.total_tokens.toLocaleString('en-US')),
        el('td', {}, String(s.rows) + (s.estimated_rows ? ' (' + s.estimated_rows + ' est.)' : '')),
        el('td', { class: 'usage-bar-cell' }, usageBar(s.total_tokens, g.total_tokens)));
      tbody.append(tr);
      if (s.rows > 0) {
        const detail = el('tr', { class: 'usage-detail-row' });
        const cell = el('td', { colspan: '4' });
        const bits = [];
        for (const m of (s.models || [])) bits.push('model ' + m.model + ': ' + m.total_tokens.toLocaleString('en-US') + (m.estimated_rows ? ' est.' : ''));
        for (const a of (s.agents || [])) bits.push('agent ' + a.agent + ': ' + a.total_tokens.toLocaleString('en-US'));
        cell.append(el('div', { class: 'usage-breakdown' }, bits.join(' · ') || 'no model recorded'));
        detail.append(cell);
        tbody.append(detail);
      }
    }
    table.append(tbody);
    block.append(table);
    if (!g.rows) block.append(el('p', { class: 'usage-empty' }, 'No rows in this window.'));
    tables.append(block);
  }
}

async function loadUsage(window) {
  const win = window || (document.getElementById('usage-window') || {}).value || state.usageWindow || '1d';
  state.usageWindow = win;
  const sel = document.getElementById('usage-window');
  if (sel && sel.value !== win) sel.value = win;
  try {
    const res = await fetchJson('/api/usage?window=' + encodeURIComponent(win));
    state.usage = res;
    renderUsage(res);
  } catch (e) {
    const note = document.getElementById('usage-note');
    if (note) note.textContent = 'Could not read usage: ' + (e.message || 'error');
  }
}

/* ---------------- Pass 105b: reasoning, token limits, agent run panel, orchestrator ---------------- */

function fillReasoningSelect(sel, data, preferred) {
  if (!sel) return;
  const keep = preferred || sel.value || 'auto';
  sel.textContent = '';
  for (const c of ((data && data.choices) || [{ id: 'auto', label: 'Auto', hint: '' }])) {
    const label = c.id === 'auto' ? 'Auto' : (c.label + (c.hint ? ' · ' + c.hint : ''));
    sel.append(el('option', { value: c.id }, label));
  }
  const vals = Array.from(sel.options).map(o => o.value);
  sel.value = vals.includes(keep) ? keep : 'auto';
}

async function refreshReasoning(selId, model, preferred) {
  const sel = document.getElementById(selId);
  if (!sel) return null;
  const noteEl = selId === 'chat-reasoning' ? document.getElementById('chat-reasoning-note') :
    (selId === 'cw-chat-thinking' ? document.getElementById('cw-chat-reasoning-hint') : null);
  if (noteEl) { noteEl.hidden = true; noteEl.textContent = ''; }
  try {
    const data = await fetchJson('/api/reasoning?model=' + encodeURIComponent(model || 'auto'));
    fillReasoningSelect(sel, data, preferred);
    sel.title = data.declared
      ? ('Real levels for ' + data.model + '. True top level: ' + data.top + '.')
      : (data.note || 'Plain list: this source did not say which levels it has.');
    return data;
  } catch (e) {
    const why = e.message || 'Reasoning list failed to load';
    fillReasoningSelect(sel, { choices: [{ id: 'auto', label: 'Auto', hint: 'reasoning list did not load' }] }, 'auto');
    sel.title = why;
    if (noteEl) { noteEl.textContent = 'Reasoning list did not load: ' + why; noteEl.hidden = false; }
    return null;
  }
}

async function loadAgentReasoning(preferred) {
  const modelSel = document.getElementById('agents-model');
  const reasonSel = document.getElementById('agents-reasoning');
  if (!reasonSel) return null;
  const want = preferred || reasonSel.value || 'auto';
  const data = await refreshReasoning('agents-reasoning', modelSel ? modelSel.value : 'auto', want);
  return data;
}

function limitPauseEl(tab) {
  return document.getElementById(tab === 'chat' ? 'chat-limit-pause' : 'cw-limit-pause');
}

function clearLimitPause(tab) {
  const box = limitPauseEl(tab);
  if (box) { box.hidden = true; box.textContent = ''; }
}

function showLimitPause(tab, res) {
  const box = limitPauseEl(tab);
  const lp = res && res.limit_pause;
  if (!box || !lp) return;
  box.textContent = '';
  box.hidden = false;
  box.append(el('strong', {}, 'Token limit reached'));
  box.append(el('p', {}, lp.message || 'The turn paused at the token limit.'));
  box.append(el('p', { class: 'limit-numbers' },
    'Limit ' + lp.limit + ' · used ' + lp.used + ' · prompt ' + lp.prompt_tokens
    + ' · completion ' + lp.completion_tokens + ' · remaining ' + lp.remaining));
  const row = el('div', { class: 'limit-choices' });
  for (const c of (lp.choices || [])) {
    const b = el('button', { type: 'button', class: 'btn btn-xs' + (c.id === 'continue' ? ' btn-primary' : ' btn-ghost') }, c.label);
    b.title = c.hint || '';
    b.addEventListener('click', () => limitChoice(tab, c.id, res));
    row.append(b);
  }
  box.append(row);
}

async function limitChoice(tab, action, res) {
  const lp = (res && res.limit_pause) || {};
  const isChat = tab === 'chat';
  const chatId = isChat ? (state.chatId || '') : (CW.chatId || '');
  const projectId = isChat ? (($('#chat-project') || {}).value || '') : (CW.current ? CW.current.id : '');
  const model = isChat ? (($('#chat-model') || {}).value || 'auto') : ((cwEl('cw-chat-model') || {}).value || 'auto');
  const reasoning = isChat ? (($('#chat-reasoning') || {}).value || 'auto') : ((cwEl('cw-chat-thinking') || {}).value || 'auto');
  const body = {
    action, tab: isChat ? 'chat' : 'coding', chat_id: chatId || '', project_id: projectId,
    scope: 'chat', id: chatId || projectId || 'latest', limit: lp.limit, tokens_used: lp.used,
    model, reasoning
  };
  if (action === 'save_state') body.goal = isChat ? (state.chatLastText || '') : (CW.chatLastText || '');
  try {
    const out = await fetchJson('/api/limits/action', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    if (action === 'save_state') {
      clearLimitPause(tab);
      showToast(out.note || 'State saved. Send continue later to resume.');
      return;
    }
    if (action === 'continue') {
      const inp = isChat ? $('#chat-token-limit') : cwEl('cw-chat-token-limit');
      if (inp) inp.value = String(out.token_limit);
    }
    if (action === 'use_bubba') {
      const sel = isChat ? $('#chat-reasoning') : cwEl('cw-chat-thinking');
      if (sel && Array.from(sel.options).some(o => o.value === 'bubba')) sel.value = 'bubba';
    }
    if (action === 'switch_model') {
      const sel = isChat ? $('#chat-model') : cwEl('cw-chat-model');
      if (sel && res.model && sel.value === res.model) {
        showToast('Pick another model in the Model list first, then press Switch again.', true);
        return;
      }
    }
    clearLimitPause(tab);
    const text = isChat ? (state.chatLastText || 'continue') : (CW.chatLastText || 'continue');
    if (isChat) await sendChat(text);
    else {
      const inp = cwEl('cw-chat-input');
      if (inp) inp.value = text;
      await cwSendCodingChat();
    }
  } catch (e) {
    showToast(e.message || 'Limit choice failed', true);
  }
}

function renderAgentRun(data) {
  const running = (data && data.running) || [];
  const queued = (data && data.queued) || [];
  const rows = running.concat(queued);
  for (const pair of [['chat', 'chat-agent-run', 'chat-agent-run-list', 'chat-agent-run-note'],
                      ['cw', 'cw-agent-run', 'cw-agent-run-list', 'cw-agent-run-note']]) {
    const panel = document.getElementById(pair[1]);
    const list = document.getElementById(pair[2]);
    const note = document.getElementById(pair[3]);
    if (!panel || !list) continue;
    panel.hidden = rows.length === 0;
    if (pair[1] === 'cw-agent-run') {
      const cwEmpty = document.getElementById('cw-agent-empty');
      if (cwEmpty) cwEmpty.hidden = rows.length > 0;
    }
    const noteText = rows.length ? (data.waiting_text || (queued.length ? 'Agents are waiting for resources.'
      : (running.length + ' running · ' + queued.length + ' queued'))) : '';
    const sig = JSON.stringify({ rows: rows.map(r => [r.task_id, r.agent_name || r.agent || '', r.model || '',
      r.state || '', r.reason || '']), note: noteText });
    if (note) note.textContent = noteText;
    if (list.dataset.sig === sig) continue;
    list.dataset.sig = sig;
    list.textContent = '';
    if (!rows.length) continue;
    for (const r of rows) {
      const stop = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Stop');
      stop.addEventListener('click', async () => {
        try {
          await fetchJson('/api/concurrency/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task_id: r.task_id }) });
          loadAgentRun();
        } catch (e) { showToast(e.message || 'Stop failed', true); }
      });
      list.append(el('div', { class: 'agent-run-row' },
        el('strong', {}, r.agent_name || r.agent || 'agent'),
        el('span', { class: 'agent-run-model' }, r.model || ''),
        el('span', { class: 'agent-run-state is-' + (r.state || 'queued') }, r.state + (r.reason ? ' · ' + r.reason : '')),
        stop));
    }
    if (note) note.textContent = noteText;
  }
}

async function loadAgentRun() {
  if (document.hidden || state.siteClosing || state.siteClosed) return;
  try {
    const data = await fetchJson('/api/concurrency');
    renderAgentRun(data);
  } catch (e) {
    const msg = 'Agent run status failed: ' + (e.message || 'no answer');
    for (const id of ['chat-agent-run-note', 'cw-agent-run-note']) {
      const n = document.getElementById(id);
      if (n) n.textContent = msg;
    }
  }
}

async function stopAllAgents() {
  try {
    await fetchJson('/api/concurrency/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ all: true }) });
    loadAgentRun();
  } catch (e) { showToast(e.message || 'Stop failed', true); }
}

function appendDelegationRows(box, res) {
  if (!box) return;
  const rows = res.delegation_rows || res.rows || res.steps || [];
  if (!rows.length) return;
  const wrap = el('div', { class: 'delegation-rows' });
  for (const r of rows) {
    wrap.append(el('div', { class: 'delegation-row' },
      el('span', { class: 'delegation-n' }, String(r.n || '')),
      el('strong', {}, r.agent || 'agent'),
      el('span', { class: 'delegation-model' }, r.model || ''),
      el('span', { class: 'delegation-did' }, r.did || r.status || ''),
      el('span', { class: 'delegation-state' }, r.status || '')));
  }
  box.append(wrap);
  scrollBox(box);
}

async function orchestrateGoal(tab) {
  const isChat = tab === 'chat';
  const input = isChat ? $('#chat-input') : cwEl('cw-chat-input');
  const goal = input ? String(input.value || '').trim() : '';
  if (!goal) { showToast('Type a goal first.', true); return; }
  const body = {
    goal,
    chat_id: isChat ? (state.chatId || '') : (CW.chatId || ''),
    project_id: isChat ? (($('#chat-project') || {}).value || '') : (CW.current ? CW.current.id : '')
  };
  try {
    const res = await fetchJson('/api/freedive/orchestrate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    });
    if (isChat) {
      appendUserMessage(goal, { editable: false });
      if (input) input.value = '';
      if (res.chat_id) state.chatId = res.chat_id;
      appendDelegationRows($('#chat-messages'), res);
      loadChatList();
    } else {
      appendUserMessage(goal, { box: cwEl('cw-chat-messages'), editable: false });
      if (input) input.value = '';
      appendDelegationRows(cwEl('cw-chat-messages'), res);
    }
    showToast((res.mode === 'agents_only' ? 'Orchestrate (without FreeDive) ran ' : 'Orchestrate with FreeDive ran ')
      + (res.step_count || 0) + ' step(s).');
  } catch (e) {
    showToast(e.message || 'Orchestrate failed.', true);
  }
}

function initReasoningAndRuns() {
  const cm = $('#chat-model');
  if (cm) cm.addEventListener('change', () => refreshReasoning('chat-reasoning', cm.value, 'auto'));
  const cwm = cwEl('cw-chat-model');
  if (cwm) cwm.addEventListener('change', () => refreshReasoning('cw-chat-thinking', cwm.value, 'auto'));
  refreshReasoning('chat-reasoning', cm ? cm.value : 'auto', (($('#chat-reasoning') || {}).value) || 'auto');
  refreshReasoning('cw-chat-thinking', cwm ? cwm.value : 'auto', ((cwEl('cw-chat-thinking') || {}).value) || 'auto');
  for (const id of ['chat-orchestrate', 'cw-orchestrate']) {
    const b = document.getElementById(id);
    if (b) b.addEventListener('click', () => orchestrateGoal(id === 'chat-orchestrate' ? 'chat' : 'coding'));
  }
  for (const id of ['chat-agent-run-stop-all', 'cw-agent-run-stop-all']) {
    const b = document.getElementById(id);
    if (b) b.addEventListener('click', stopAllAgents);
  }
  loadAgentRun();
  setInterval(loadAgentRun, 1500);
}

/* ---------------- Pass 109: built-in browser panel ---------------- */

const BROWSER_UI = { chat: { open: false }, coding: { open: false } };

function browserPrefix(tab) { return tab === 'coding' ? 'cw' : 'chat'; }

function browserChatId(tab) {
  return tab === 'coding' ? (CW.chatId || '') : (state.chatId || '');
}

function browserRender(tab, data) {
  const pre = browserPrefix(tab);
  const d = data || {};
  const panel = document.getElementById(pre + '-browser-panel');
  if (!panel) return;
  const mode = document.getElementById(pre + '-browser-mode');
  if (mode) mode.textContent = d.available ? 'real browser' : 'fetch mode';
  const img = document.getElementById(pre + '-browser-shot');
  if (img) {
    if (d.shot_id) {
      img.src = '/api/browser/shot?id=' + encodeURIComponent(d.shot_id) + '&chat_id=' + encodeURIComponent(browserChatId(tab));
      img.hidden = false;
    } else {
      img.hidden = true;
      img.removeAttribute('src');
    }
  }
  const url = document.getElementById(pre + '-browser-url');
  if (url) url.textContent = d.url || 'No page open yet.';
  const title = document.getElementById(pre + '-browser-title');
  if (title) title.textContent = d.title || '';
  const last = document.getElementById(pre + '-browser-last');
  if (last) last.textContent = 'Last action: ' + (d.last_action || 'none') + (d.busy ? ' (busy)' : '');
  const stop = document.getElementById(pre + '-browser-stop');
  if (stop) stop.disabled = !d.open;
}

async function browserRefresh(tab) {
  if (!BROWSER_UI[tab] || !BROWSER_UI[tab].open) return;
  try {
    const res = await fetchJson('/api/browser/state?chat_id=' + encodeURIComponent(browserChatId(tab)) +
      '&tab=' + encodeURIComponent(tab));
    browserRender(tab, res);
  } catch (e) {
    const pre = browserPrefix(tab);
    const last = document.getElementById(pre + '-browser-last');
    if (last) last.textContent = 'Last action: ' + (e.message || 'could not read browser state');
  }
}

function browserToggle(tab, forceOpen) {
  const pre = browserPrefix(tab);
  const panel = document.getElementById(pre + '-browser-panel');
  const btn = document.getElementById(pre + '-browser-btn');
  if (!panel) return;
  const want = typeof forceOpen === 'boolean' ? forceOpen : !BROWSER_UI[tab].open;
  BROWSER_UI[tab].open = want;
  panel.hidden = !want;
  if (btn) btn.setAttribute('aria-expanded', want ? 'true' : 'false');
  if (tab === 'coding') {
    if (want) cwSideTab('computer');
    cwSyncComputerNote();
  }
  if (want) browserRefresh(tab);
}

async function browserStop(tab) {
  try {
    const res = await fetchJson('/api/browser/stop', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: browserChatId(tab), tab })
    });
    showToast(res.message || 'Browser stopped.');
    await browserRefresh(tab);
  } catch (e) {
    showToast(e.message || 'Could not stop the browser.');
  }
}

async function browserSettle(id, action, row) {
  const label = row.querySelector('.browser-pending-text');
  const btns = row.querySelectorAll('button');
  btns.forEach(b => { b.disabled = true; });
  try {
    const url = action === 'keep' ? '/api/browser/keep' : '/api/browser/undo';
    const res = await fetchJson(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id })
    });
    if (label) {
      if (action === 'keep') {
        const out = res.result || {};
        const bits = [];
        if (out.clicked) bits.push('clicked ' + out.clicked);
        if (out.typed) bits.push('typed ' + out.typed);
        if (out.url) bits.push('at ' + out.url);
        label.textContent = 'Browser: ran. ' + bits.join(', ');
      } else {
        label.textContent = 'Browser: denied. Nothing was clicked or typed.';
      }
    }
    btns.forEach(b => b.remove());
  } catch (e) {
    btns.forEach(b => { b.disabled = false; });
    if (label) label.textContent = 'Browser: ' + (e.message || 'approval failed');
  }
  browserRefresh('chat');
  browserRefresh('coding');
}

function appendBrowserExtras(msg, res) {
  const rows = Array.isArray(res.browser_pending) ? res.browser_pending : [];
  for (const c of rows) {
    if (!c || c.kind !== 'browser' || c.state !== 'pending') continue;
    const row = el('div', { class: 'browser-pending' });
    row.dataset.approvalId = c.id;
    row.append(el('span', { class: 'browser-pending-text' },
      'Browser: ' + (c.summary || c.tool || 'action') + ' is waiting for your approval. Nothing ran yet.'));
    const yes = el('button', { type: 'button' }, 'Yes, run it');
    const no = el('button', { type: 'button' }, 'No');
    yes.addEventListener('click', () => browserSettle(c.id, 'keep', row));
    no.addEventListener('click', () => browserSettle(c.id, 'undo', row));
    row.append(yes, no);
    msg.append(row);
  }
  if (res.browser_state && res.browser_state.shot_id) {
    const tab = res.tab === 'coding' ? 'coding' : 'chat';
    const pre = browserPrefix(tab);
    const img = document.getElementById(pre + '-browser-shot');
    if (img && BROWSER_UI[tab].open) browserRefresh(tab);
  }
}

function initBrowser() {
  for (const tab of ['chat', 'coding']) {
    const pre = browserPrefix(tab);
    const btn = document.getElementById(pre + '-browser-btn');
    if (btn) btn.addEventListener('click', () => browserToggle(tab));
    const hide = document.getElementById(pre + '-browser-hide');
    if (hide) hide.addEventListener('click', () => browserToggle(tab, false));
    const stop = document.getElementById(pre + '-browser-stop');
    if (stop) stop.addEventListener('click', () => browserStop(tab));
  }
  setInterval(() => {
    if (document.hidden || state.siteClosing || state.siteClosed) return;
    if (state.activeTab === 'chat') browserRefresh('chat');
    if (state.activeTab === 'coding') browserRefresh('coding');
  }, 2500);
}

/* ---------------- Pass 110: Computer Use panel (stop, read-only, window, action log) ---------------- */

const COMPUTER_UI = { chat: { open: false }, coding: { open: false } };

function computerPrefix(tab) { return tab === 'coding' ? 'cw' : 'chat'; }

function computerChatId(tab) {
  return tab === 'coding' ? (CW.chatId || '') : (state.chatId || '');
}

function computerRender(tab, data) {
  const pre = computerPrefix(tab);
  const d = data || {};
  const status = document.getElementById(pre + '-computer-status');
  if (status) status.textContent = d.on ? (d.read_only ? 'on · read-only' : 'on') : 'off';
  const win = document.getElementById(pre + '-computer-window');
  if (win) win.textContent = d.window ? d.window : (d.on ? 'No window name yet.' : 'No window read yet (computer use is off).');
  const ro = document.getElementById(pre + '-computer-readonly');
  if (ro) ro.checked = !!d.read_only;
  const count = document.getElementById(pre + '-computer-count');
  if (count) count.textContent = String(d.computer_actions != null ? d.computer_actions : (d.action_count != null ? d.action_count : 0));
  const note = document.getElementById(pre + '-computer-note');
  if (note) {
    const bits = [];
    if (d.steps_used != null) bits.push('steps this chat: ' + d.steps_used + (d.max_actions_in_row ? ' of ' + d.max_actions_in_row : ''));
    if (d.shot_count != null) bits.push('screenshots kept: ' + d.shot_count + (d.max_shots_per_chat ? ' of ' + d.max_shots_per_chat : ''));
    if (d.needs_continue) bits.push('Step limit reached: press Carry on to allow more actions.');
    note.textContent = bits.join(' · ');
  }
  const carry = document.getElementById(pre + '-computer-carry-on');
  if (carry) carry.hidden = !d.needs_continue;
  const log = document.getElementById(pre + '-computer-log');
  if (log) {
    log.textContent = '';
    const rows = Array.isArray(d.action_log) ? d.action_log : [];
    if (!rows.length) log.append(el('p', { class: 'computer-log-empty' }, 'No computer actions in this chat yet.'));
    for (const r of rows) {
      const row = el('div', { class: 'computer-log-row' + (r.allowed ? ' is-allowed' : ' is-denied') });
      row.append(
        el('span', { class: 'computer-log-time' }, r.time || ''),
        el('span', { class: 'computer-log-action' }, r.action || ''),
        el('span', { class: 'computer-log-detail' }, r.detail || ''),
        el('span', { class: 'computer-log-meta' },
          'window: ' + (r.window || '(unknown)') + ' · ' + (r.allowed ? 'allowed' : 'not allowed') +
          ' · ' + (r.approval || ''))
      );
      log.append(row);
    }
  }
}

async function computerRefresh(tab) {
  if (!COMPUTER_UI[tab] || !COMPUTER_UI[tab].open) return;
  try {
    const res = await fetchJson('/api/computer/state?chat_id=' + encodeURIComponent(computerChatId(tab)) +
      '&tab=' + encodeURIComponent(tab));
    computerRender(tab, res);
  } catch (e) {
    const pre = computerPrefix(tab);
    const note = document.getElementById(pre + '-computer-note');
    if (note) note.textContent = e.message || 'Could not read computer-use state.';
  }
}

function computerToggle(tab, forceOpen) {
  const pre = computerPrefix(tab);
  const panel = document.getElementById(pre + '-computer-panel');
  const btn = document.getElementById(pre + '-computer-btn');
  if (!panel) return;
  const want = typeof forceOpen === 'boolean' ? forceOpen : !COMPUTER_UI[tab].open;
  COMPUTER_UI[tab].open = want;
  panel.hidden = !want;
  if (btn) btn.setAttribute('aria-expanded', want ? 'true' : 'false');
  if (tab === 'coding') {
    if (want) cwSideTab('computer');
    cwSyncComputerNote();
  }
  if (want) computerRefresh(tab);
}

async function computerEmergencyStop(tab) {
  try {
    const res = await fetchJson('/api/computer/emergency-stop', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: computerChatId(tab) })
    });
    fdApplyState({ on: false, enabled: true });
    showToast(res.message || 'Stopped by the user: emergency stop. Every computer action stopped.');
    await fdLoadState();
    await computerRefresh(tab);
  } catch (e) {
    showToast(e.message || 'Emergency stop failed', true);
  }
}

async function computerSetReadOnly(tab, on) {
  try {
    const res = await fetchJson('/api/computer/readonly', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ read_only: !!on })
    });
    showToast(res.message || ('Read-only mode: ' + (on ? 'on' : 'off') + '.'));
    await computerRefresh(tab);
  } catch (e) {
    showToast(e.message || 'Could not change read-only mode', true);
    await computerRefresh(tab);
  }
}

async function computerCarryOn(tab) {
  try {
    const res = await fetchJson('/api/computer/continue', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: computerChatId(tab) })
    });
    showToast(res.message || 'Carry on allowed by the user.');
    await computerRefresh(tab);
  } catch (e) {
    showToast(e.message || 'Could not allow carrying on', true);
  }
}

async function computerSaveLog(tab) {
  const pre = computerPrefix(tab);
  const log = document.getElementById(pre + '-computer-log');
  if (log && !log.querySelector('.computer-log-row')) {
    showToast('No computer actions to save yet.');
    return;
  }
  try {
    const res = await fetchJson('/api/computer/log/save', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: computerChatId(tab) })
    });
    showToast('Action log saved: ' + (res.file || 'text file'));
    await computerRefresh(tab);
  } catch (e) {
    showToast(e.message || 'Could not save the action log', true);
  }
}

function initComputerPanel() {
  for (const tab of ['chat', 'coding']) {
    const pre = computerPrefix(tab);
    const btn = document.getElementById(pre + '-computer-btn');
    if (btn) btn.addEventListener('click', () => computerToggle(tab));
    const hide = document.getElementById(pre + '-computer-hide');
    if (hide) hide.addEventListener('click', () => computerToggle(tab, false));
    const emergency = document.getElementById(pre + '-computer-emergency');
    if (emergency) emergency.addEventListener('click', () => computerEmergencyStop(tab));
    const ro = document.getElementById(pre + '-computer-readonly');
    if (ro) ro.addEventListener('change', () => computerSetReadOnly(tab, ro.checked));
    const carry = document.getElementById(pre + '-computer-carry-on');
    if (carry) carry.addEventListener('click', () => computerCarryOn(tab));
    const save = document.getElementById(pre + '-computer-log-save');
    if (save) save.addEventListener('click', () => computerSaveLog(tab));
  }
  const emptyBrowser = document.getElementById('cw-empty-browser');
  if (emptyBrowser) emptyBrowser.addEventListener('click', () => browserToggle('coding'));
  const emptyComputer = document.getElementById('cw-empty-computer');
  if (emptyComputer) emptyComputer.addEventListener('click', () => computerToggle('coding'));
  setInterval(() => {
    if (document.hidden || state.siteClosing || state.siteClosed) return;
    if (state.activeTab === 'chat') computerRefresh('chat');
    if (state.activeTab === 'coding') computerRefresh('coding');
  }, 2000);
}

async function init() {
  initTheme();
  initThemes();
  initTabs();
  bindEvents();
  msgQueueInit();
  initAttachments();
  initEndpoints();
  initServingPrefs();
  initModelAddPopup();
  bindSwapDialog();
  initModelSearch();
  await loadCommands();
  await loadSkills();
  await loadMcp();
  await loadEndpoints();
  await loadPrefsDefaults();
  initAgents();
  initSettings();
  initScopePanel();
  initSkills();
  initMcp();
  initTrashDelete();
  await loadAgents();
  await loadThemes();
  await loadSettings('');
  await loadUsage();
  initHistoryUi();
  initFinetune();
  initBenchmarks();
  await initChat();
  initCoding();
  await fdInit();
  initBrowser();
  initComputerPanel();
  initReasoningAndRuns();
  await refreshAll(false);
  setInterval(() => {
    if (document.hidden || state.siteClosing || state.siteClosed) return;
    loadStatus();
    if (state.activeTab === 'settings' && state.settingsPage === 'page-benchmarks' && bmKind() === 'full' && state.bmLoaded && !state.bmStarting && !state.bmOptsBusy) {
      loadBenchmarksOptions();
    }
  }, 5000);
  setInterval(() => {
    if (!document.hidden && !state.siteClosing && !state.siteClosed) loadGraph();
  }, 30000);
  setInterval(() => {
    if (document.hidden || state.siteClosing || state.siteClosed) return;
    if (state.activeTab !== 'finetune' && !(state.activeTab === 'settings' && state.settingsPage === 'page-finetune')) return;
    loadFtRuns();
    if (state.ftSelected) loadFtRunDetail(state.ftSelected, true);
  }, 1400);
  setInterval(() => {
    if (document.hidden || state.siteClosing || state.siteClosed) return;
    if (state.activeTab !== 'benchmarks' && !(state.activeTab === 'settings' && state.settingsPage === 'page-benchmarks')) return;
    loadBmProgress();
  }, 1500);
  setInterval(() => {
    if (document.hidden || state.siteClosing || state.siteClosed || state.activeTab !== 'coding' || !CW.current) return;
    cwLoadMission();
  }, 2000);
}

/* ---------------- Pass 138b: context limits, mode models, Orchestrate help ---------------- */
function ctxMaxText(t) {
  if (!t) return '';
  const parts = [];
  if (t.max) parts.push('max ' + Number(t.max).toLocaleString() + ' tokens');
  if (t.context && t.max && t.context !== t.max) parts.push('limit ' + Number(t.context).toLocaleString());
  return parts.join(' · ');
}
function contextTargetByKey(key) {
  const st = state.contextLimits;
  return (st && Array.isArray(st.targets)) ? st.targets.find(t => t.key === key) : null;
}
function ctxSuffixForSelect(value) {
  const st = state.contextLimits;
  if (!st || !Array.isArray(st.targets)) return '';
  let t = null;
  if (String(value).startsWith('endpoint:')) {
    const rest = String(value).slice(9);
    const i = rest.indexOf(':');
    const eid = rest.slice(0, i), mid = rest.slice(i + 1);
    const ep = (state.endpoints || []).find(x => x.id === eid) || {};
    let base = String(ep.base_url || '').trim().replace(/\/+$/, '').toLowerCase();
    if (base && !base.endsWith('/v1')) base += '/v1';
    t = st.targets.find(x => x.kind === 'endpoint' && x.model === mid && (!base || x.key.toLowerCase().startsWith('endpoint:' + base + '|')));
  } else {
    t = st.targets.find(x => x.key === 'front:' + value) || st.targets.find(x => x.key === 'local:' + value);
  }
  const txt = ctxMaxText(t);
  return txt ? ' · ' + txt : '';
}
function contextMaxForApp(appId) {
  const t = contextTargetByKey('front:' + appId);
  if (!t || !t.max) return '';
  return 'max ' + Number(t.max).toLocaleString() + ' context' + (t.user_set && t.context ? ' · set ' + Number(t.context).toLocaleString() : '');
}
function cwRenderChatProjectPick() {
  const psel = document.getElementById('cw-chat-project');
  if (!psel) return;
  psel.textContent = '';
  const cur = CW.current ? CW.current.id : '';
  if (!(CW.projects || []).length) psel.append(el('option', { value: '' }, 'None'));
  for (const p of (CW.projects || [])) psel.append(el('option', { value: p.id }, p.name + (p.exists === false ? ' (missing)' : '')));
  psel.value = cur;
  if (psel.value !== cur) psel.value = '';
}
function applyModeCatalogLabels(modes) {
  const map = {};
  for (const m of (modes || [])) map[m.id] = m;
  for (const selId of ['chat-mode', 'cw-chat-mode']) {
    const sel = document.getElementById(selId);
    if (!sel) continue;
    for (const opt of Array.from(sel.options)) {
      const m = map[opt.value];
      if (!m) continue;
      const ctx = m.context_limit ? ' · ' + Number(m.context_limit).toLocaleString() + ' context' : '';
      opt.textContent = 'Mode ' + m.id + ' · ' + (m.name || '') + ' — ' + (m.desc || '') + ' Uses ' + (m.model || '') + ctx + '.';
    }
  }
}
async function loadContextLimits() {
  try {
    const res = await fetchJson('/api/context-limits');
    if (!res || !res.ok) return;
    state.contextLimits = res;
    populateModelSelects();
    applyModeCatalogLabels(res.modes || []);
    renderContextLimits();
    renderModeModels();
    fillModelContextControls();
  } catch (e) { /* keep the old labels */ }
}
function ctxSourceText(t) {
  if (!t) return '';
  if (t.max) return 'Maximum ' + Number(t.max).toLocaleString() + ' tokens · ' + (t.source_text || t.source || 'scanned');
  return 'Maximum not scanned yet. Press Scan. ' + (t.source_text || '');
}
/* Pass 139: one shared context control builder used by Settings > Models and 03 Models. */
function buildContextControl(t, opts) {
  opts = opts || {};
  const input = el('input', { type: 'number', min: '256', step: '1', placeholder: 'Use default', 'aria-label': 'Context limit for ' + t.label });
  if (opts.idx != null) input.id = 'ctx-limit-' + opts.idx;
  if (opts.compact) input.title = 'Saved context limit for ' + t.label;
  if (t.context) input.value = String(t.context);
  input.addEventListener('input', () => { input.dataset.dirty = '1'; });
  const scanBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button', title: 'Scan this model file to find its real maximum context' }, t.max ? 'Scan again' : 'Scan');
  const saveBtn = el('button', { class: 'btn btn-primary btn-xs', type: 'button', title: 'Save this limit in the same store Settings > Models uses' }, 'Save limit');
  const clearBtn = el('button', { class: 'btn btn-ghost btn-xs', type: 'button', title: 'Clear the saved limit and use the default' }, 'Use default');
  const warn = el('span', { class: 'ctx-warn', role: 'status' });
  const updateWarn = () => {
    const v = parseInt(input.value, 10);
    warn.textContent = (t.max && v > t.max) ? (v.toLocaleString() + ' is above the scanned maximum of ' + Number(t.max).toLocaleString() + '. It may fail or cut off on this machine; some setups can do more.') : '';
  };
  input.addEventListener('input', updateWarn);
  updateWarn();
  scanBtn.addEventListener('click', async () => {
    const note = document.getElementById('model-context-note');
    try {
      const res = await fetchJson('/api/context-limits/scan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key: t.key }) });
      if (note) note.textContent = (res.source_text || 'Scan finished.') + ' Press Save limit to store a value.';
      await loadContextLimits();
    } catch (e) { if (note) note.textContent = e.message || 'The scan failed.'; }
  });
  saveBtn.addEventListener('click', async () => {
    const note = document.getElementById('model-context-note');
    const raw = input.value.trim();
    const body = { key: t.key, context: raw === '' ? null : parseInt(raw, 10) };
    if (raw !== '' && (!Number.isFinite(body.context) || body.context < 256)) { if (note) note.textContent = 'Enter a whole number of 256 or more.'; return; }
    if (t.max) { body.max = t.max; body.source = t.source; body.source_text = t.source_text; }
    try {
      const res = await fetchJson('/api/context-limits/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      delete input.dataset.dirty;
      const act = res.front_door_action || {};
      if (note) note.textContent = 'Saved ' + t.label + '.' + (res.warning ? ' ' + res.warning : '') + (act.notice ? ' ' + act.notice : '');
      await loadContextLimits();
      await loadStatus(true);
    } catch (e) { if (note) note.textContent = e.message || 'The limit could not be saved.'; }
  });
  clearBtn.addEventListener('click', async () => {
    const note = document.getElementById('model-context-note');
    try {
      const res = await fetchJson('/api/context-limits/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key: t.key, context: null }) });
      delete input.dataset.dirty;
      const act = res.front_door_action || {};
      if (note) note.textContent = 'Cleared the saved limit for ' + t.label + '.' + (act.notice ? ' ' + act.notice : '');
      await loadContextLimits();
      await loadStatus(true);
    } catch (e) { if (note) note.textContent = e.message || 'The limit could not be cleared.'; }
  });
  return { input, scanBtn, saveBtn, clearBtn, warn };
}
function modelContextBlock(t) {
  if (!t) return null;
  const ctl = buildContextControl(t, { compact: true });
  const savedTxt = t.user_set
    ? ('saved limit ' + Number(t.context || 0).toLocaleString())
    : ('saved default' + (t.context ? ' ' + Number(t.context).toLocaleString() : ''));
  return el('div', { class: 'model-ctx', 'data-ctx-key': t.key },
    el('div', { class: 'ctx-head' },
      el('strong', {}, 'Context'),
      el('span', { class: 'ctx-meta' }, (t.max ? 'scanned max ' + Number(t.max).toLocaleString() + ' tokens' : 'not scanned yet') + ' · ' + savedTxt),
      ctl.scanBtn),
    el('div', { class: 'ctx-controls' }, ctl.input, ctl.saveBtn, ctl.clearBtn),
    el('span', { class: 'ctx-meta' }, ctxSourceText(t)),
    ctl.warn);
}
function fillModelContextControls() {
  for (const slot of document.querySelectorAll('.model-ctx-slot[data-ctx-slot]')) {
    const key = slot.dataset.ctxSlot;
    const t = contextTargetByKey(key);
    const sig = JSON.stringify(t ? [t.key, t.max, t.context, t.user_set, t.source_text, t.source] : null);
    if (slot._ctxSig === sig && slot.childNodes.length && !editorDirtyInside(slot)) continue;
    if (slot.childNodes.length && editorDirtyInside(slot)) continue;
    slot._ctxSig = sig;
    slot.textContent = '';
    if (!t) continue;
    const block = modelContextBlock(t);
    if (block) slot.append(block);
  }
}
function renderContextLimits() {
  const box = document.getElementById('model-context-list');
  if (!box) return;
  const st = state.contextLimits;
  box.textContent = '';
  if (!st || !Array.isArray(st.targets) || !st.targets.length) {
    box.append(el('p', { class: 'footnote' }, 'No models were found yet.'));
    return;
  }
  st.targets.forEach((t, idx) => {
    const ctl = buildContextControl(t, { idx });
    box.append(el('div', { class: 'model-context-row', 'data-key': t.key },
      el('strong', { class: 'ctx-label' }, t.label + (t.user_set ? ' · limit set' : '')),
      el('span', { class: 'ctx-key' }, t.key),
      ctl.input, ctl.scanBtn, ctl.saveBtn, ctl.clearBtn,
      el('span', { class: 'ctx-meta' }, ctxSourceText(t)),
      ctl.warn));
  });
}
function renderModeModels() {
  // Pass 140: one shared mode editor mounted in Settings > Modes, 03 Models,
  // the serving section and both chat mode rows; all read and write one store.
  for (const pair of [['mode-model-list', 'mode-model-note'], ['models-modes-list', 'models-modes-note'],
                      ['fd-modes-list', ''], ['chat-mode-edit-list', ''], ['cw-mode-edit-list', '']]) {
    renderModeEditorMount(pair[0], pair[1]);
  }
}
(function wireOrchestrateHelp() {
  for (const id of ['chat-freedive-on', 'cw-freedive-on']) {
    const b = document.getElementById(id);
    if (b) b.addEventListener('click', () => fdOpenConsent());
  }
})();

document.addEventListener('DOMContentLoaded', init);
