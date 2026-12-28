/* BubbaAI theme boot: sets the theme before first paint. No external calls.
   The server renders the active theme id and mode on <html> and on the head
   stylesheet link, so a fresh browser uses the saved mode. The legacy
   bubba-theme-custom key is cleared and never read. */
(function () {
  'use strict';
  var KEY = 'bubba-theme';
  var CUSTOM_KEY = 'bubba-theme-custom';
  function readChoice() {
    try {
      var v = window.localStorage.getItem(KEY);
      if (v === 'light' || v === 'dark' || v === 'system') return v;
      if (typeof v === 'string' && v.indexOf('theme:') === 0) return v;
      return null;
    } catch (e) {
      return null;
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
  function activeInfo() {
    var root = document.documentElement;
    var id = '';
    var mode = '';
    try {
      if (root && typeof root.getAttribute === 'function') {
        id = String(root.getAttribute('data-theme-active') || '');
        mode = String(root.getAttribute('data-theme-mode') || '');
      }
    } catch (e) { id = ''; mode = ''; }
    try {
      if ((!id || !mode) && typeof document.querySelector === 'function') {
        var link = document.querySelector('link[data-theme-active]');
        if (link) {
          if (!id) id = String(link.getAttribute('data-theme-active') || '');
          if (!mode) mode = String(link.getAttribute('data-theme-mode') || '');
        }
      }
    } catch (e) { /* link is optional */ }
    return { id: id, mode: (mode === 'light' || mode === 'dark') ? mode : '' };
  }
  function apply() {
    try { window.localStorage.removeItem(CUSTOM_KEY); } catch (e) { /* storage is optional */ }
    var choice = readChoice();
    var info = activeInfo();
    var root = document.documentElement;
    var resolved;
    var shown;
    if (choice === 'light' || choice === 'dark' || choice === 'system') {
      resolved = resolve(choice);
      shown = choice;
    } else if (choice && choice.indexOf('theme:') === 0) {
      resolved = info.mode || resolve('system');
      shown = choice;
    } else {
      resolved = info.mode || resolve('system');
      shown = (info.id && info.id !== 'system' && info.id !== 'light' && info.id !== 'dark')
        ? ('theme:' + info.id) : 'system';
    }
    root.setAttribute('data-theme', resolved);
    root.setAttribute('data-theme-choice', shown);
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
    var onChange = function () { if (readChoice() === 'system' || readChoice() === null) apply(); };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange);
  } catch (e) { /* matchMedia is optional */ }
  window.addEventListener('storage', function (ev) {
    if (ev.key === KEY) apply();
  });
})();
