/* BubbaAI theme boot: sets the theme before first paint. No external calls. */
(function () {
  'use strict';
  var KEY = 'bubba-theme';
  var CUSTOM_KEY = 'bubba-theme-custom';
  var COLOR_VARS = {
    paper: '--paper', sheet: '--sheet', field: '--field', ink: '--ink', inkSurface: '--ink-surface',
    onInk: '--on-ink', muted: '--muted', dim: '--dim', accent: '--vermilion',
    accentStrong: '--vermilion-deep', onAccent: '--on-accent', pine: '--pine', danger: '--danger',
    line: '--line', lineStrong: '--line-strong', topbar: '--topbar-bg', assistant: '--assistant-bg',
    codeBg: '--cm-bg', codeFg: '--cm-fg'
  };
  function readChoice() {
    try {
      var v = window.localStorage.getItem(KEY);
      if (v === 'light' || v === 'dark' || v === 'system') return v;
      if (typeof v === 'string' && v.indexOf('theme:') === 0) return v;
      return 'system';
    } catch (e) {
      return 'system';
    }
  }
  function resolve(choice) {
    if (choice === 'light' || choice === 'dark') return choice;
    try {
      return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    } catch (e) {
      return 'light';
    }
  }
  function custom(choice) {
    try {
      var raw = window.localStorage.getItem(CUSTOM_KEY);
      var theme = raw ? JSON.parse(raw) : null;
      if (!theme || theme.id !== choice.slice(6)) return null;
      return theme;
    } catch (e) {
      return null;
    }
  }
  function applyVars(theme) {
    var root = document.documentElement;
    if (!root || !root.style) return;
    var colors = theme.colors || {};
    Object.keys(colors).forEach(function (slot) {
      var name = COLOR_VARS[slot];
      var val = String(colors[slot] || '');
      if (name && /^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$/.test(val)) root.style.setProperty(name, val);
    });
    var styles = theme.styles || {};
    if (Number.isInteger(styles.radius)) root.style.setProperty('--theme-radius', String(styles.radius) + 'px');
    if (Number.isInteger(styles.borderWidth)) root.style.setProperty('--theme-border', String(styles.borderWidth) + 'px');
    var fonts = { serif: 'var(--serif)', sans: 'var(--sans)', mono: 'var(--mono)' };
    if (styles.headingFont && fonts[styles.headingFont]) root.style.setProperty('--theme-heading', fonts[styles.headingFont]);
  }
  function apply() {
    var choice = readChoice();
    var root = document.documentElement;
    if (choice.indexOf('theme:') === 0) {
      var theme = custom(choice);
      if (theme) {
        applyVars(theme);
        root.setAttribute('data-theme', theme.base === 'dark' ? 'dark' : 'light');
      } else {
        root.setAttribute('data-theme', resolve('system'));
      }
    } else {
      root.setAttribute('data-theme', resolve(choice));
    }
    root.setAttribute('data-theme-choice', choice);
    var page = 'overview';
    try {
      var hash = (typeof window !== 'undefined' && window.location && window.location.hash) ? String(window.location.hash) : '';
      hash = hash.replace(/^#/, '').split(/[/?]/)[0];
      var legacy = { folders: 'settings', finetune: 'settings', benchmarks: 'settings', services: 'settings', graph: 'settings' };
      if (hash) page = legacy[hash] || hash;
      if (['overview', 'chat', 'coding', 'models', 'agents', 'settings'].indexOf(page) < 0) page = 'overview';
    } catch (e) { page = 'overview'; }
    root.setAttribute('data-page', page);
  }
  apply();
  try {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    var onChange = function () { if (readChoice() === 'system') apply(); };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange);
  } catch (e) { /* matchMedia is optional */ }
  window.addEventListener('storage', function (ev) {
    if (ev.key === KEY || ev.key === CUSTOM_KEY) apply();
  });
})();
