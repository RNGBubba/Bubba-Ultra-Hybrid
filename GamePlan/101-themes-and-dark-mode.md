# Pass 101: themes and dark mode for the whole website

Date: 2026-12-27. Status: done. Commit locally, nothing pushed. The live stack on ports 8080, 8084, 8087, 8088 and 8089 was not stopped, restarted or changed. No model was loaded, no GPU work ran, and the full benchmark and offline smoke scripts stay deferred. No files were written outside the allowed project folders; all QA and test files lived under `tmp\\` and the browser profile and temp site copy were removed after the run.

## What the owner asked for

1. A theme selector in the top bar on every page, next to the tabs, with **System** (follows the operating system), **Light** and **Dark**. The choice is saved in the browser across pages and reloads; default is System. No wrong-theme flash on load: a small same-origin script file in head sets the theme before first paint, with no inline script and the CSP unchanged.
2. Real dark mode across all nine pages: page background, panels, cards, tables, forms, buttons, badges, chips, status bar, toasts, file tree, editor, search results, Change log and its diffs, Mission panel, chat bubbles, vote buttons, graph page, fine-tuner and benchmark panels. One set of colour variables for both themes and no hardcoded colour literal left in the theme-driven CSS, `index.html` or `app.js` (chart bar colours read `--bench-*` variables).
3. Hand-made, clean and polished: warm dark greys, one accent colour, never pure black and never the default editor dark theme. Tested text pairs, chart bars and CodeMirror syntax colours are 4.5:1 or better in both themes, and colour is never the only signal (diff lines keep their `+`, `-` or space marker).
4. A new `scripts\\website_theme_test.py`; `scripts\\coding_chat_test.py`, `scripts\\coding_workspace_test.py` and `scripts\\coding_mission_test.py` stay green.
5. Headless Chromium browser QA on a temp site copy with a temp data folder: screenshots of every page in both themes at 1920x1080 and 1366x768, viewed, faults fixed, no old screenshots were replaced or deleted.
6. Docs: this report, a Themes section in `vault\\60 Website\\Trainer Website.md`, new Words List rows, `GamePlan\\README.md` still 80 lines.

## Backup

`python -B scripts/backup.py --label pass101-docs` passed before the doc edits: `logs\\backup-20261226-231141.txt`, slot1/2026-12-26, 296 files copied, tree hashes match for vault, scripts, config and website, backup size 17,153,102 bytes, total backup size 241,024,589 bytes against the 429,496,729,600-byte cap. The earlier pass 101 source backup also passed before the source edits; the main backup was never deleted.

## Theme selector and boot script

- New `website\\theme-boot.js`, a small same-origin script file loaded in `<head>` before `/styles.css`. It reads browser storage key `bubba-theme` (`system`, `light` or `dark`, default `system`), resolves the operating-system choice with `prefers-color-scheme`, and sets `data-theme` and `data-theme-choice` on `<html>` immediately. The first paint therefore already has the right theme; no inline script or handler was added and the CSP stays `script-src 'self'`.
- Top bar: `#theme-pick` with three buttons, **System**, **Light** and **Dark**, next to the page tabs. Each button has `data-theme-choice` and `aria-pressed`; the active choice is marked. The choice is saved under `bubba-theme` and honoured on every page and reload.
- `website\\index.html`: meta `color-scheme` is `light dark`, the theme selector is in the top bar, and the brand SVG uses classes instead of fixed fills.
- `website\\app.js`: `THEME_KEY`, `THEME_CHOICES`, `themeChoice`, `themeResolved`, `applyTheme` and `initTheme`, with `initTheme()` called first in `init()`. The benchmark chart fallback colour changed from a hardcoded value to `var(--chart-default)`.

## Colour variables and dark mode

- One set of **146 colour variables** (127 plus the 19 `--bench-*` chart colours added in pass 102) is defined in `:root` (light, `color-scheme: light`) and in `:root[data-theme="dark"]` (dark); every variable the site uses is present in both. Outside those two blocks there are 0 hardcoded colour literals in the theme-driven CSS, `index.html` and `app.js`; `--pb-bench` is set from run data with a variable fallback.
- Dark mode is a warm dark grey set, not pure black and not an editor default: the dark page is built from dark warm surfaces such as `#1c1b15` and `#2b2721`, with warm cream text and one accent colour, vermilion (`#e06a3f` in dark, `#b83b17` in light; the light accent was darkened from `#c3411c` so accent text on paper passes 4.5:1).
- `--ink` stays the text and rule colour (cream on dark). New `--ink-surface` and `--on-ink` variables give dark surfaces (toolbar, footer, active tab, primary buttons, toasts, status bar, user bubble, logo) proper dark-mode colours, so dark mode has no light patches. `--on-accent` is `#fff8ea` in light and `#1a120e` in dark.
- All nine tabs are covered: Overview metrics and bars, Chat bubbles, quick prompts, tool calls, vote buttons, reason chips, vote box and reply panels, Coding file tree, tabs, CodeMirror editor, search results, Change log, diff view and Mission panel, Models serving box and model cards, Services cards, Graph path/notes, Folders forms, Fine-tuner forms and run cards, and Benchmarks cards, progress block and chart. Diff lines keep their `+`, `-` or space sign as well as colour.
- CodeMirror: the vendored bundle `website\\vendor\\codemirror.bundle.js` theme, syntax highlight style and bracket theme blocks were changed from fixed colours to CSS `var(--cm-...)` and site variables (no hex or rgba left in those blocks), with extra CSS overrides under `.cw-cm-host .cm-editor` in `styles.css`. The editor now has a matching warm dark theme with readable syntax colours, gutter, selection and search highlight.
- Search result highlights use the shared `--mark-bg` and `--ink` variables for both file-name and content hits (found during QA; see below).

## Checks run

- New `scripts\\website_theme_test.py`: 28 checks at pass 101 (now **35/35 PASS** after pass 102; logs `logs\\pass101-website-theme-test.txt` at pass 101, and the pass 102 run is in `GamePlan\\102-audit-fixes.md`). It checks: light and dark define every colour variable (146 colour vars each, every used variable defined, a missing variable is caught, no named colour or hardcoded hex/rgba in theme rules, app.js, index.html; CodeMirror theme uses variables; CSS overrides present; chart fallback uses a variable); saved choice is respected; boot script is in head before the stylesheet, sets the theme immediately, has no inline script or handlers, and is served same origin; theme selector has three choices; site assets and strict CSP on all assets are unchanged; contrast for main text, muted text, buttons, diff lines, accent text, chart bars and CodeMirror syntax colours; and a Node run of the real theme-selector click save path.
- Contrast from the test: light minimum **4.84**, dark minimum **5.03**. Key ratios (light / dark): ink on paper 14.62 / 14.50; muted on paper 6.11 / 8.36; on-ink on ink-surface 15.30 / 13.05; on-accent on vermilion 5.40 / 5.54; diff add 10.41 / 10.29; diff delete 9.61 / 9.65.
- `scripts\\coding_chat_test.py`: **103/103 PASS** (`logs\\pass101-coding-chat-test-run.txt`).
- `scripts\\coding_workspace_test.py`: **119/119 PASS** (`logs\\pass101-coding-workspace-test-run.txt`).
- `scripts\\coding_mission_test.py`: **33/33 PASS** (`logs\\pass101-coding-mission-test-run.txt`).
- `node --check` on `website\\app.js`, `website\\theme-boot.js` and `website\\vendor\\codemirror.bundle.js`: exit 0.
- Deferred, as asked: full `scripts\\finetune_bench_test.py`, `scripts\\phase8_smoke.py`, and all real model calls.

## Browser QA

Headless Chromium (`chrome-headless-shell` build 1255) on a temporary site copy under `tmp\\`, a temporary data folder, a temporary auth folder, a dead-port upstream and an offline front-door fixture, so the live stack was not called and no real key was shown. The temporary profile, site copy and data folder were removed after the run.

- **40 screenshots** saved in `logs\\qa\\`: the nine tabs (`overview`, `chat`, `coding`, `models`, `services`, `graph`, `folders`, `finetune`, `benchmarks`) in Light and Dark at 1920x1080 and 1366x768 (36 images), plus coding content-search and coding Change log/diff states at 1920x1080 in both themes (4 images).
- All 40 images were viewed. Layout check on every shot found no horizontal overflow (`scrollWidth` never exceeded `clientWidth`). Sample content was seeded into the temp copy for components that need live data (chat bubbles and votes, file tree, editor text, search results, diff lines, Mission panel, service cards, graph path, folder rows, run card); panels showed both themes cleanly, with readable dark editor text, diff signs, buttons, badges, toasts and status bars, and no light patches.
- Fault found and fixed: content-search `<mark>` hits fell back to the browser's bright yellow highlight in dark mode. `styles.css` now styles `.cw-result mark, .cw-hit mark` with `var(--mark-bg)` and `var(--ink)`. QA was re-run, and the affected screenshots (coding-search dark/light and the four Models screenshots after isolating the QA fixture) were viewed again.
- No old screenshots were replaced: earlier pass screenshots (`logs\\qa\\pass98-*`, `pass99-*`, `pass99b-*`, `pass100a-*`, `pass100b-*`) stay with their reports, and the new pass 101 images use unique `pass101-*` names.

## Files changed

- New `website\\theme-boot.js` (no-flash boot script).
- `website\\index.html`: editable theme meta, boot script in head, brand SVG classes, top-bar theme selector `#theme-pick`.
- `website\\styles.css`: full light and dark colour-variable blocks (127 variables each), all colour rules moved to variables, `--ink-surface`/`--on-ink` surfaces, theme selector styles, brand SVG colours, CodeMirror override rules, `--mark-bg` search highlights.
- `website\\app.js`: theme storage and selector logic, `initTheme()` first in `init()`, chart fallback variable.
- `website\\vendor\\codemirror.bundle.js`: theme, syntax highlight and bracket theme blocks use CSS variables.
- New `scripts\\website_theme_test.py` (28 checks).
- `vault\\60 Website\\Trainer Website.md` (Themes section), `vault\\90 Reference\\Terms\\Words List.md` (theme words), `GamePlan\\README.md` (last loop-log row updated, still 80 lines), this report.
- QA screenshots `logs\\qa\\pass101-*.png` (40 files); logs `logs\\pass101-website-theme-test.txt/.json`, `logs\\pass101-coding-chat-test-run.txt`, `logs\\pass101-coding-workspace-test-run.txt`, `logs\\pass101-coding-mission-test-run.txt`, `logs\\backup-20261226-231141.txt`.

## What the owner must do

- Restart the website service on port 8089 when convenient so the live site picks up the new boot script, styles, bundle and selector. Until then the live page keeps the old look.
- Open the site, use the **System / Light / Dark** selector next to the tabs in the top bar and check a few pages in both themes (Chat, Coding with an open file and diff, Graph, Fine-tuner, Benchmarks). The choice is saved in this browser and follows the operating-system setting when **System** is picked.
- No model or GPU is needed to look at the themes. When convenient, stop the stack and run the two deferred scripts (`scripts\\finetune_bench_test.py` and `scripts\\phase8_smoke.py`).
