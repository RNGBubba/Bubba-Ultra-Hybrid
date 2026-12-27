/* BubbaAI theme boot: sets the theme before first paint. No external calls. */
(function () {
  'use strict';
  var KEY = 'bubba-theme';
  function readChoice() {
    try {
      var v = window.localStorage.getItem(KEY);
      return v === 'light' || v === 'dark' || v === 'system' ? v : 'system';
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
  function apply() {
    var choice = readChoice();
    var root = document.documentElement;
    root.setAttribute('data-theme', resolve(choice));
    root.setAttribute('data-theme-choice', choice);
  }
  apply();
  try {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    var onChange = function () { if (readChoice() === 'system') apply(); };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange);
  } catch (e) { /* matchMedia is optional */ }
  window.addEventListener('storage', function (ev) {
    if (ev.key === KEY) apply();
  });
})();
