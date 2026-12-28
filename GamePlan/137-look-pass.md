# Pass 137 - full look pass over the BubbaAI website

Date: 2026-12-28. Branch `main`. HEAD at start and code base: `c1ea014e3a9cba83bcea96f4d136b2f9bb0399bb` (not pushed). Report status: **READY** for the release-to-do look pass, with 4 minor items and 2 environment notes left open below.

## 1. Setup, backup and method

- **Backup first:** `python -B scripts/backup.py --label "pre-137"` returned **PASS**: slot1/2026-12-28, 537 files, 24,535,119 bytes, backup total 248,410,563 bytes, cap 429,496,729,600 bytes, 429,248,319,037 bytes left.
- **Isolated dry-run stack:** a gitignored copy at `E:\Bubba\tmp\pass137-stack` with fresh data and no model files, ports shifted +10000 (18080-18092). No model was loaded, no GPU test or training ran, no heavy Python ran on the live stack.
- **Live stack:** the owner's live stack came up outside this pass at 10:31:55 (services on 8080/8084/8087/8088/8089/8090-8092). This pass did not start, stop or touch it. At the end the dry-run ports 18080, 18084, 18087, 18088, 18089, 18090, 18091 and 18092 were all closed, and the live ports 8080/8084/8087/8088/8089/8090 still answered; 8091 and 8092 are closed.
- **Harness:** `scripts/qa_137_look_browser.py` extends and reuses the pass 134b headless Chromium CDP harness (`logs/qa_134b_browser.py` and `scripts/browser_service.py`); it is not a second harness. It runs headless Brave/Chromium on this PC and injects settle CSS (no transitions, animations or smooth scroll) before measuring.
- **Final run:** 10:57:32-11:07:47, 33 entities x 3 widths (1920x1080, 1366x768, 390x844) x 2 themes (light, dark) = **198 shots** in `logs/qa/final/`, plus 4 top-bar sweep shots and 2 coding phone-proof support shots (204 files). JSON: `logs/pass137-look.json` (merged with the re-shoot). Log: `tmp/pass137-look-final.txt`.
- **Re-shoot after late minor fixes:** 11:10:19, 18 shots for `settings-usage`, `settings-config-benchmarks` and `settings-theme-editor` at all three widths and both themes, written over the same final files and merged into `logs/pass137-look.json` (`tmp/pass137-fix.json` is the raw record).
- **What was measured for each shot:** horizontal overflow (`scrollWidth` vs `innerWidth`), off-screen/clipped/spilled elements, visible text contrast pairs (minimum ratio and pair count; text 4.5:1, large text 3:1, interface parts 3:1), top-bar fit (one row, no overlap, clip or parts outside), hover style change on a picked control, keyboard focus rings on at least 7 tab stops, console errors and failed requests, and the empty state that shows. Hover, focus, overflow and contrast are automated DOM/style checks; I also viewed the key shots image by image (all fixed pages, the top-bar sweep, the phone top bar, Chat, Coding, Add Model, Usage, Benchmarks, theme editor, plus the other tab and Settings shots listed in the work log).
- **Limit:** the page was checked with the dry-run empty data set and no models loaded, so chat replies, loaded-model cards and benchmark runs are not in these shots (covered by the functional suites). The dry-run Models shot shows the warning that port 18080 answers as a llama-swap that the launcher did not start, because `stack_ctl.py` starts llama-swap directly; this is a dry-run artifact, not a site fault.

## 2. One row per page, width and theme (198 rows)

Columns: overflow/spill = page horizontal overflow, off-screen or clipped elements, or element spill; contrast = lowest measured ratio and number of pairs checked (0 failing pairs in all 198 shots); top bar = fits and tab rows; hover = style changed; focus = ring seen on every real stop; console/failed = console errors / failed requests.

| # | Page / entity | Width | Theme | Shot | Overflow / clip / spill | Min contrast (pairs) | Top bar | Hover | Focus | Console / failed | Empty state shown | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Overview (landing) | 1920x1080 | light | `logs/qa/final/overview-1920x1080-light.png` | hero plate-stamp +11 px (decorative) | 4.84:1 (68) | yes, 1 row | yes | yes | 0 / 0 | landing hero; 0 models loaded | PASS |
| 2 | Overview (landing) | 1920x1080 | dark | `logs/qa/final/overview-1920x1080-dark.png` | hero plate-stamp +11 px (decorative) | 5.03:1 (68) | yes, 1 row | yes | yes | 0 / 0 | landing hero; 0 models loaded | PASS |
| 3 | Overview (landing) | 1366x768 | light | `logs/qa/final/overview-1366x768-light.png` | hero plate-stamp +11 px (decorative) | 4.84:1 (49) | yes, 1 row | yes | yes | 0 / 0 | landing hero; 0 models loaded | PASS |
| 4 | Overview (landing) | 1366x768 | dark | `logs/qa/final/overview-1366x768-dark.png` | hero plate-stamp +11 px (decorative) | 5.03:1 (49) | yes, 1 row | yes | yes | 0 / 0 | landing hero; 0 models loaded | PASS |
| 5 | Overview (landing) | 390x844 | light | `logs/qa/final/overview-390x844-light.png` | none | 4.84:1 (23) | yes, 1 row | yes | yes | 0 / 0 | landing hero; 0 models loaded | PASS |
| 6 | Overview (landing) | 390x844 | dark | `logs/qa/final/overview-390x844-dark.png` | none | 5.47:1 (23) | yes, 1 row | yes | yes | 0 / 0 | landing hero; 0 models loaded | PASS |
| 7 | Chat | 1920x1080 | light | `logs/qa/final/chat-1920x1080-light.png` | none | 5.12:1 (43) | yes, 1 row | yes | yes | 0 / 0 | Ready. No conversation yet.; chat empty note | PASS |
| 8 | Chat | 1920x1080 | dark | `logs/qa/final/chat-1920x1080-dark.png` | none | 5.52:1 (43) | yes, 1 row | yes | yes | 0 / 0 | Ready. No conversation yet.; chat empty note | PASS |
| 9 | Chat | 1366x768 | light | `logs/qa/final/chat-1366x768-light.png` | none | 5.12:1 (37) | yes, 1 row | yes | yes | 0 / 0 | Ready. No conversation yet.; chat empty note | PASS |
| 10 | Chat | 1366x768 | dark | `logs/qa/final/chat-1366x768-dark.png` | none | 5.52:1 (37) | yes, 1 row | yes | yes | 0 / 0 | Ready. No conversation yet.; chat empty note | PASS |
| 11 | Chat | 390x844 | light | `logs/qa/final/chat-390x844-light.png` | none | 5.12:1 (29) | yes, 1 row | yes | yes | 0 / 0 | Ready. No conversation yet.; chat empty note | PASS |
| 12 | Chat | 390x844 | dark | `logs/qa/final/chat-390x844-dark.png` | none | 5.52:1 (29) | yes, 1 row | yes | yes | 0 / 0 | Ready. No conversation yet.; chat empty note | PASS |
| 13 | Add Model modal (from Chat) | 1920x1080 | light | `logs/qa/final/add-model-1920x1080-light.png` | none | 5.12:1 (53) | yes, 1 row | yes | yes | 0 / 0 | full form visible; no empty bar | PASS |
| 14 | Add Model modal (from Chat) | 1920x1080 | dark | `logs/qa/final/add-model-1920x1080-dark.png` | none | 5.52:1 (53) | yes, 1 row | yes | yes | 0 / 0 | full form visible; no empty bar | PASS |
| 15 | Add Model modal (from Chat) | 1366x768 | light | `logs/qa/final/add-model-1366x768-light.png` | none | 5.12:1 (47) | yes, 1 row | yes | yes | 0 / 0 | full form visible; no empty bar | PASS |
| 16 | Add Model modal (from Chat) | 1366x768 | dark | `logs/qa/final/add-model-1366x768-dark.png` | none | 5.52:1 (47) | yes, 1 row | yes | yes | 0 / 0 | full form visible; no empty bar | PASS |
| 17 | Add Model modal (from Chat) | 390x844 | light | `logs/qa/final/add-model-390x844-light.png` | none | 5.12:1 (39) | yes, 1 row | yes | yes | 0 / 0 | full form visible; no empty bar | PASS |
| 18 | Add Model modal (from Chat) | 390x844 | dark | `logs/qa/final/add-model-390x844-dark.png` | none | 5.52:1 (39) | yes, 1 row | yes | yes | 0 / 0 | full form visible; no empty bar | PASS |
| 19 | Coding (03) | 1920x1080 | light | `logs/qa/final/coding-1920x1080-light.png` | none | 4.98:1 (75) | yes, 1 row | yes | yes | 0 / 0 | No project open yet.; Open a file to start | PASS |
| 20 | Coding (03) | 1920x1080 | dark | `logs/qa/final/coding-1920x1080-dark.png` | none | 6.13:1 (75) | yes, 1 row | yes | yes | 0 / 0 | No project open yet.; Open a file to start | PASS |
| 21 | Coding (03) | 1366x768 | light | `logs/qa/final/coding-1366x768-light.png` | none | 4.98:1 (70) | yes, 1 row | yes | yes | 0 / 0 | No project open yet.; Open a file to start | PASS |
| 22 | Coding (03) | 1366x768 | dark | `logs/qa/final/coding-1366x768-dark.png` | none | 6.13:1 (70) | yes, 1 row | yes | yes | 0 / 0 | No project open yet.; Open a file to start | PASS |
| 23 | Coding (03) | 390x844 | light | `logs/qa/final/coding-390x844-light.png` | none | 5.38:1 (38) | yes, 1 row | yes | yes | 0 / 0 | No project open yet.; Open a file to start | PASS |
| 24 | Coding (03) | 390x844 | dark | `logs/qa/final/coding-390x844-dark.png` | none | 6.13:1 (38) | yes, 1 row | yes | yes | 0 / 0 | No project open yet.; Open a file to start | PASS |
| 25 | Models | 1920x1080 | light | `logs/qa/final/models-1920x1080-light.png` | none | 5.18:1 (92) | yes, 1 row | yes | yes | 0 / 0 | 7 listed, 0 loaded | PASS |
| 26 | Models | 1920x1080 | dark | `logs/qa/final/models-1920x1080-dark.png` | none | 5.03:1 (92) | yes, 1 row | yes | yes | 0 / 0 | 7 listed, 0 loaded | PASS |
| 27 | Models | 1366x768 | light | `logs/qa/final/models-1366x768-light.png` | none | 5.18:1 (54) | yes, 1 row | yes | yes | 0 / 0 | 7 listed, 0 loaded | PASS |
| 28 | Models | 1366x768 | dark | `logs/qa/final/models-1366x768-dark.png` | none | 5.03:1 (54) | yes, 1 row | yes | yes | 0 / 0 | 7 listed, 0 loaded | PASS |
| 29 | Models | 390x844 | light | `logs/qa/final/models-390x844-light.png` | none | 5.33:1 (31) | yes, 1 row | yes | yes | 0 / 0 | 7 listed, 0 loaded | PASS |
| 30 | Models | 390x844 | dark | `logs/qa/final/models-390x844-dark.png` | none | 5.03:1 (31) | yes, 1 row | yes | yes | 0 / 0 | 7 listed, 0 loaded | PASS |
| 31 | Agents | 1920x1080 | light | `logs/qa/final/agents-1920x1080-light.png` | none | 4.98:1 (78) | yes, 1 row | yes | yes | 0 / 0 | 8 agents on template; no messages | PASS |
| 32 | Agents | 1920x1080 | dark | `logs/qa/final/agents-1920x1080-dark.png` | none | 5.00:1 (78) | yes, 1 row | yes | yes | 0 / 0 | 8 agents on template; no messages | PASS |
| 33 | Agents | 1366x768 | light | `logs/qa/final/agents-1366x768-light.png` | none | 4.98:1 (60) | yes, 1 row | yes | yes | 0 / 0 | 8 agents on template; no messages | PASS |
| 34 | Agents | 1366x768 | dark | `logs/qa/final/agents-1366x768-dark.png` | none | 5.00:1 (60) | yes, 1 row | yes | yes | 0 / 0 | 8 agents on template; no messages | PASS |
| 35 | Agents | 390x844 | light | `logs/qa/final/agents-390x844-light.png` | none | 4.98:1 (43) | yes, 1 row | yes | yes | 0 / 0 | 8 agents on template; no messages | PASS |
| 36 | Agents | 390x844 | dark | `logs/qa/final/agents-390x844-dark.png` | none | 5.00:1 (43) | yes, 1 row | yes | yes | 0 / 0 | 8 agents on template; no messages | PASS |
| 37 | Settings overview | 1920x1080 | light | `logs/qa/final/settings-overview-1920x1080-light.png` | none | 5.18:1 (86) | yes, 1 row | yes | yes | 0 / 0 | Usage 0 rows; no MCP servers | PASS |
| 38 | Settings overview | 1920x1080 | dark | `logs/qa/final/settings-overview-1920x1080-dark.png` | none | 6.01:1 (86) | yes, 1 row | yes | yes | 0 / 0 | Usage 0 rows; no MCP servers | PASS |
| 39 | Settings overview | 1366x768 | light | `logs/qa/final/settings-overview-1366x768-light.png` | none | 5.18:1 (76) | yes, 1 row | yes | yes | 0 / 0 | Usage 0 rows; no MCP servers | PASS |
| 40 | Settings overview | 1366x768 | dark | `logs/qa/final/settings-overview-1366x768-dark.png` | none | 6.01:1 (76) | yes, 1 row | yes | yes | 0 / 0 | Usage 0 rows; no MCP servers | PASS |
| 41 | Settings overview | 390x844 | light | `logs/qa/final/settings-overview-390x844-light.png` | none | 5.48:1 (37) | yes, 1 row | yes | yes | 0 / 0 | Usage 0 rows; no MCP servers | PASS |
| 42 | Settings overview | 390x844 | dark | `logs/qa/final/settings-overview-390x844-dark.png` | none | 6.01:1 (37) | yes, 1 row | yes | yes | 0 / 0 | Usage 0 rows; no MCP servers | PASS |
| 43 | Settings > Usage | 1920x1080 | light | `logs/qa/final/settings-usage-1920x1080-light.png` | none | 5.18:1 (94) | yes, 1 row | yes | yes | 0 / 0 | No rows in this window (both tables) | PASS |
| 44 | Settings > Usage | 1920x1080 | dark | `logs/qa/final/settings-usage-1920x1080-dark.png` | none | 6.01:1 (94) | yes, 1 row | yes | yes | 0 / 0 | No rows in this window (both tables) | PASS |
| 45 | Settings > Usage | 1366x768 | light | `logs/qa/final/settings-usage-1366x768-light.png` | none | 5.18:1 (83) | yes, 1 row | yes | yes | 0 / 0 | No rows in this window (both tables) | PASS |
| 46 | Settings > Usage | 1366x768 | dark | `logs/qa/final/settings-usage-1366x768-dark.png` | none | 6.01:1 (83) | yes, 1 row | yes | yes | 0 / 0 | No rows in this window (both tables) | PASS |
| 47 | Settings > Usage | 390x844 | light | `logs/qa/final/settings-usage-390x844-light.png` | none | 5.48:1 (58) | yes, 1 row | yes | yes | 0 / 0 | No rows in this window (both tables) | PASS |
| 48 | Settings > Usage | 390x844 | dark | `logs/qa/final/settings-usage-390x844-dark.png` | none | 6.01:1 (58) | yes, 1 row | yes | yes | 0 / 0 | No rows in this window (both tables) | PASS |
| 49 | Settings > Appearance | 1920x1080 | light | `logs/qa/final/settings-appearance-1920x1080-light.png` | none | 5.18:1 (63) | yes, 1 row | yes | yes | 0 / 0 | Change a role to check contrast. | PASS |
| 50 | Settings > Appearance | 1920x1080 | dark | `logs/qa/final/settings-appearance-1920x1080-dark.png` | none | 5.54:1 (63) | yes, 1 row | yes | yes | 0 / 0 | Change a role to check contrast. | PASS |
| 51 | Settings > Appearance | 1366x768 | light | `logs/qa/final/settings-appearance-1366x768-light.png` | none | 5.18:1 (47) | yes, 1 row | yes | yes | 0 / 0 | Change a role to check contrast. | PASS |
| 52 | Settings > Appearance | 1366x768 | dark | `logs/qa/final/settings-appearance-1366x768-dark.png` | none | 5.54:1 (47) | yes, 1 row | yes | yes | 0 / 0 | Change a role to check contrast. | PASS |
| 53 | Settings > Appearance | 390x844 | light | `logs/qa/final/settings-appearance-390x844-light.png` | none | 5.40:1 (19) | yes, 1 row | yes | yes | 0 / 0 | Change a role to check contrast. | PASS |
| 54 | Settings > Appearance | 390x844 | dark | `logs/qa/final/settings-appearance-390x844-dark.png` | none | 5.54:1 (19) | yes, 1 row | yes | yes | 0 / 0 | Change a role to check contrast. | PASS |
| 55 | Settings > Appearance > Theme editor | 1920x1080 | light | `logs/qa/final/settings-theme-editor-1920x1080-light.png` | none | 5.18:1 (82) | yes, 1 row | yes | yes | 0 / 0 | 114 checked pairs; warnings listed | PASS |
| 56 | Settings > Appearance > Theme editor | 1920x1080 | dark | `logs/qa/final/settings-theme-editor-1920x1080-dark.png` | none | 5.54:1 (82) | yes, 1 row | yes | yes | 0 / 0 | 114 checked pairs; warnings listed | PASS |
| 57 | Settings > Appearance > Theme editor | 1366x768 | light | `logs/qa/final/settings-theme-editor-1366x768-light.png` | none | 5.18:1 (67) | yes, 1 row | yes | yes | 0 / 0 | 114 checked pairs; warnings listed | PASS |
| 58 | Settings > Appearance > Theme editor | 1366x768 | dark | `logs/qa/final/settings-theme-editor-1366x768-dark.png` | none | 5.54:1 (67) | yes, 1 row | yes | yes | 0 / 0 | 114 checked pairs; warnings listed | PASS |
| 59 | Settings > Appearance > Theme editor | 390x844 | light | `logs/qa/final/settings-theme-editor-390x844-light.png` | none | 5.40:1 (20) | yes, 1 row | yes | yes | 0 / 0 | 114 checked pairs; warnings listed | PASS |
| 60 | Settings > Appearance > Theme editor | 390x844 | dark | `logs/qa/final/settings-theme-editor-390x844-dark.png` | none | 5.54:1 (20) | yes, 1 row | yes | yes | 0 / 0 | 114 checked pairs; warnings listed | PASS |
| 61 | Settings > Do-not-touch list | 1920x1080 | light | `logs/qa/final/settings-do-not-touch-1920x1080-light.png` | none | 4.98:1 (61) | yes, 1 row | yes | yes | 0 / 0 | built-in defaults listed | PASS |
| 62 | Settings > Do-not-touch list | 1920x1080 | dark | `logs/qa/final/settings-do-not-touch-1920x1080-dark.png` | none | 6.01:1 (61) | yes, 1 row | yes | yes | 0 / 0 | built-in defaults listed | PASS |
| 63 | Settings > Do-not-touch list | 1366x768 | light | `logs/qa/final/settings-do-not-touch-1366x768-light.png` | none | 4.98:1 (45) | yes, 1 row | yes | yes | 0 / 0 | built-in defaults listed | PASS |
| 64 | Settings > Do-not-touch list | 1366x768 | dark | `logs/qa/final/settings-do-not-touch-1366x768-dark.png` | none | 6.01:1 (45) | yes, 1 row | yes | yes | 0 / 0 | built-in defaults listed | PASS |
| 65 | Settings > Do-not-touch list | 390x844 | light | `logs/qa/final/settings-do-not-touch-390x844-light.png` | none | 4.98:1 (16) | yes, 1 row | yes | yes | 0 / 0 | built-in defaults listed | PASS |
| 66 | Settings > Do-not-touch list | 390x844 | dark | `logs/qa/final/settings-do-not-touch-390x844-dark.png` | none | 6.01:1 (16) | yes, 1 row | yes | yes | 0 / 0 | built-in defaults listed | PASS |
| 67 | Settings > Config: General | 1920x1080 | light | `logs/qa/final/settings-config-general-1920x1080-light.png` | none | 5.18:1 (90) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 68 | Settings > Config: General | 1920x1080 | dark | `logs/qa/final/settings-config-general-1920x1080-dark.png` | none | 5.66:1 (90) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 69 | Settings > Config: General | 1366x768 | light | `logs/qa/final/settings-config-general-1366x768-light.png` | none | 5.18:1 (69) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 70 | Settings > Config: General | 1366x768 | dark | `logs/qa/final/settings-config-general-1366x768-dark.png` | none | 5.66:1 (69) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 71 | Settings > Config: General | 390x844 | light | `logs/qa/final/settings-config-general-390x844-light.png` | none | 5.48:1 (36) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 72 | Settings > Config: General | 390x844 | dark | `logs/qa/final/settings-config-general-390x844-dark.png` | none | 5.66:1 (36) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 73 | Settings > Config: Models | 1920x1080 | light | `logs/qa/final/settings-config-models-1920x1080-light.png` | none | 5.18:1 (74) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 74 | Settings > Config: Models | 1920x1080 | dark | `logs/qa/final/settings-config-models-1920x1080-dark.png` | none | 5.66:1 (74) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 75 | Settings > Config: Models | 1366x768 | light | `logs/qa/final/settings-config-models-1366x768-light.png` | none | 5.18:1 (58) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 76 | Settings > Config: Models | 1366x768 | dark | `logs/qa/final/settings-config-models-1366x768-dark.png` | none | 5.66:1 (58) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 77 | Settings > Config: Models | 390x844 | light | `logs/qa/final/settings-config-models-390x844-light.png` | none | 5.48:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 78 | Settings > Config: Models | 390x844 | dark | `logs/qa/final/settings-config-models-390x844-dark.png` | none | 5.66:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 79 | Settings > Config: Endpoints | 1920x1080 | light | `logs/qa/final/settings-config-endpoints-1920x1080-light.png` | none | 5.18:1 (79) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 80 | Settings > Config: Endpoints | 1920x1080 | dark | `logs/qa/final/settings-config-endpoints-1920x1080-dark.png` | none | 5.66:1 (79) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 81 | Settings > Config: Endpoints | 1366x768 | light | `logs/qa/final/settings-config-endpoints-1366x768-light.png` | none | 5.18:1 (64) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 82 | Settings > Config: Endpoints | 1366x768 | dark | `logs/qa/final/settings-config-endpoints-1366x768-dark.png` | none | 5.66:1 (64) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 83 | Settings > Config: Endpoints | 390x844 | light | `logs/qa/final/settings-config-endpoints-390x844-light.png` | none | 5.48:1 (30) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 84 | Settings > Config: Endpoints | 390x844 | dark | `logs/qa/final/settings-config-endpoints-390x844-dark.png` | none | 5.66:1 (30) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 85 | Settings > Config: Chat | 1920x1080 | light | `logs/qa/final/settings-config-chat-1920x1080-light.png` | none | 5.18:1 (82) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 86 | Settings > Config: Chat | 1920x1080 | dark | `logs/qa/final/settings-config-chat-1920x1080-dark.png` | none | 5.66:1 (82) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 87 | Settings > Config: Chat | 1366x768 | light | `logs/qa/final/settings-config-chat-1366x768-light.png` | none | 5.18:1 (67) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 88 | Settings > Config: Chat | 1366x768 | dark | `logs/qa/final/settings-config-chat-1366x768-dark.png` | none | 5.66:1 (67) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 89 | Settings > Config: Chat | 390x844 | light | `logs/qa/final/settings-config-chat-390x844-light.png` | none | 5.48:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 90 | Settings > Config: Chat | 390x844 | dark | `logs/qa/final/settings-config-chat-390x844-dark.png` | none | 5.66:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 91 | Settings > Config: Coding | 1920x1080 | light | `logs/qa/final/settings-config-coding-1920x1080-light.png` | none | 5.18:1 (80) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 92 | Settings > Config: Coding | 1920x1080 | dark | `logs/qa/final/settings-config-coding-1920x1080-dark.png` | none | 5.66:1 (80) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 93 | Settings > Config: Coding | 1366x768 | light | `logs/qa/final/settings-config-coding-1366x768-light.png` | none | 5.18:1 (62) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 94 | Settings > Config: Coding | 1366x768 | dark | `logs/qa/final/settings-config-coding-1366x768-dark.png` | none | 5.66:1 (62) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 95 | Settings > Config: Coding | 390x844 | light | `logs/qa/final/settings-config-coding-390x844-light.png` | none | 5.48:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 96 | Settings > Config: Coding | 390x844 | dark | `logs/qa/final/settings-config-coding-390x844-dark.png` | none | 5.66:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 97 | Settings > Config: Agents | 1920x1080 | light | `logs/qa/final/settings-config-agents-1920x1080-light.png` | none | 5.18:1 (80) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 98 | Settings > Config: Agents | 1920x1080 | dark | `logs/qa/final/settings-config-agents-1920x1080-dark.png` | none | 5.66:1 (80) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 99 | Settings > Config: Agents | 1366x768 | light | `logs/qa/final/settings-config-agents-1366x768-light.png` | none | 5.18:1 (62) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 100 | Settings > Config: Agents | 1366x768 | dark | `logs/qa/final/settings-config-agents-1366x768-dark.png` | none | 5.66:1 (62) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 101 | Settings > Config: Agents | 390x844 | light | `logs/qa/final/settings-config-agents-390x844-light.png` | none | 5.48:1 (31) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 102 | Settings > Config: Agents | 390x844 | dark | `logs/qa/final/settings-config-agents-390x844-dark.png` | none | 5.66:1 (31) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 103 | Settings > Config: Tools | 1920x1080 | light | `logs/qa/final/settings-config-tools-1920x1080-light.png` | none | 5.18:1 (89) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 104 | Settings > Config: Tools | 1920x1080 | dark | `logs/qa/final/settings-config-tools-1920x1080-dark.png` | none | 5.66:1 (89) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 105 | Settings > Config: Tools | 1366x768 | light | `logs/qa/final/settings-config-tools-1366x768-light.png` | none | 5.18:1 (68) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 106 | Settings > Config: Tools | 1366x768 | dark | `logs/qa/final/settings-config-tools-1366x768-dark.png` | none | 5.66:1 (68) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 107 | Settings > Config: Tools | 390x844 | light | `logs/qa/final/settings-config-tools-390x844-light.png` | none | 5.48:1 (35) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 108 | Settings > Config: Tools | 390x844 | dark | `logs/qa/final/settings-config-tools-390x844-dark.png` | none | 5.66:1 (35) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 109 | Settings > Config: Memory | 1920x1080 | light | `logs/qa/final/settings-config-memory-1920x1080-light.png` | none | 5.18:1 (79) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 110 | Settings > Config: Memory | 1920x1080 | dark | `logs/qa/final/settings-config-memory-1920x1080-dark.png` | none | 5.66:1 (79) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 111 | Settings > Config: Memory | 1366x768 | light | `logs/qa/final/settings-config-memory-1366x768-light.png` | none | 5.18:1 (61) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 112 | Settings > Config: Memory | 1366x768 | dark | `logs/qa/final/settings-config-memory-1366x768-dark.png` | none | 5.66:1 (61) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 113 | Settings > Config: Memory | 390x844 | light | `logs/qa/final/settings-config-memory-390x844-light.png` | none | 5.48:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 114 | Settings > Config: Memory | 390x844 | dark | `logs/qa/final/settings-config-memory-390x844-dark.png` | none | 5.66:1 (32) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 115 | Settings > Config: Missions | 1920x1080 | light | `logs/qa/final/settings-config-missions-1920x1080-light.png` | none | 5.18:1 (78) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 116 | Settings > Config: Missions | 1920x1080 | dark | `logs/qa/final/settings-config-missions-1920x1080-dark.png` | none | 5.66:1 (78) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 117 | Settings > Config: Missions | 1366x768 | light | `logs/qa/final/settings-config-missions-1366x768-light.png` | none | 5.18:1 (62) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 118 | Settings > Config: Missions | 1366x768 | dark | `logs/qa/final/settings-config-missions-1366x768-dark.png` | none | 5.66:1 (62) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 119 | Settings > Config: Missions | 390x844 | light | `logs/qa/final/settings-config-missions-390x844-light.png` | none | 5.48:1 (31) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 120 | Settings > Config: Missions | 390x844 | dark | `logs/qa/final/settings-config-missions-390x844-dark.png` | none | 5.66:1 (31) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 121 | Settings > Config: Benchmarks | 1920x1080 | light | `logs/qa/final/settings-config-benchmarks-1920x1080-light.png` | none | 5.18:1 (79) | yes, 1 row | yes | yes | 0 / 0 | Tests: 8 readable labels | PASS |
| 122 | Settings > Config: Benchmarks | 1920x1080 | dark | `logs/qa/final/settings-config-benchmarks-1920x1080-dark.png` | none | 5.66:1 (79) | yes, 1 row | yes | yes | 0 / 0 | Tests: 8 readable labels | PASS |
| 123 | Settings > Config: Benchmarks | 1366x768 | light | `logs/qa/final/settings-config-benchmarks-1366x768-light.png` | none | 5.18:1 (66) | yes, 1 row | yes | yes | 0 / 0 | Tests: 8 readable labels | PASS |
| 124 | Settings > Config: Benchmarks | 1366x768 | dark | `logs/qa/final/settings-config-benchmarks-1366x768-dark.png` | none | 5.66:1 (66) | yes, 1 row | yes | yes | 0 / 0 | Tests: 8 readable labels | PASS |
| 125 | Settings > Config: Benchmarks | 390x844 | light | `logs/qa/final/settings-config-benchmarks-390x844-light.png` | none | 5.48:1 (39) | yes, 1 row | yes | yes | 0 / 0 | Tests: 8 readable labels | PASS |
| 126 | Settings > Config: Benchmarks | 390x844 | dark | `logs/qa/final/settings-config-benchmarks-390x844-dark.png` | none | 5.66:1 (39) | yes, 1 row | yes | yes | 0 / 0 | Tests: 8 readable labels | PASS |
| 127 | Settings > Config: Fine-Tune | 1920x1080 | light | `logs/qa/final/settings-config-fine-tune-1920x1080-light.png` | none | 5.18:1 (74) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 128 | Settings > Config: Fine-Tune | 1920x1080 | dark | `logs/qa/final/settings-config-fine-tune-1920x1080-dark.png` | none | 5.66:1 (74) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 129 | Settings > Config: Fine-Tune | 1366x768 | light | `logs/qa/final/settings-config-fine-tune-1366x768-light.png` | none | 5.18:1 (58) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 130 | Settings > Config: Fine-Tune | 1366x768 | dark | `logs/qa/final/settings-config-fine-tune-1366x768-dark.png` | none | 5.66:1 (58) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 131 | Settings > Config: Fine-Tune | 390x844 | light | `logs/qa/final/settings-config-fine-tune-390x844-light.png` | none | 5.48:1 (34) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 132 | Settings > Config: Fine-Tune | 390x844 | dark | `logs/qa/final/settings-config-fine-tune-390x844-dark.png` | none | 5.66:1 (34) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 133 | Settings > Config: Backups | 1920x1080 | light | `logs/qa/final/settings-config-backups-1920x1080-light.png` | none | 4.98:1 (93) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 134 | Settings > Config: Backups | 1920x1080 | dark | `logs/qa/final/settings-config-backups-1920x1080-dark.png` | none | 5.66:1 (93) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 135 | Settings > Config: Backups | 1366x768 | light | `logs/qa/final/settings-config-backups-1366x768-light.png` | none | 5.18:1 (66) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 136 | Settings > Config: Backups | 1366x768 | dark | `logs/qa/final/settings-config-backups-1366x768-dark.png` | none | 5.66:1 (66) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 137 | Settings > Config: Backups | 390x844 | light | `logs/qa/final/settings-config-backups-390x844-light.png` | none | 5.48:1 (39) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 138 | Settings > Config: Backups | 390x844 | dark | `logs/qa/final/settings-config-backups-390x844-dark.png` | none | 5.66:1 (39) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 139 | Settings > Config: Advanced | 1920x1080 | light | `logs/qa/final/settings-config-advanced-1920x1080-light.png` | none | 5.18:1 (74) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 140 | Settings > Config: Advanced | 1920x1080 | dark | `logs/qa/final/settings-config-advanced-1920x1080-dark.png` | none | 5.66:1 (74) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 141 | Settings > Config: Advanced | 1366x768 | light | `logs/qa/final/settings-config-advanced-1366x768-light.png` | none | 5.18:1 (57) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 142 | Settings > Config: Advanced | 1366x768 | dark | `logs/qa/final/settings-config-advanced-1366x768-dark.png` | none | 5.66:1 (57) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 143 | Settings > Config: Advanced | 390x844 | light | `logs/qa/final/settings-config-advanced-390x844-light.png` | none | 5.48:1 (34) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 144 | Settings > Config: Advanced | 390x844 | dark | `logs/qa/final/settings-config-advanced-390x844-dark.png` | none | 5.66:1 (34) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 145 | Settings > Services | 1920x1080 | light | `logs/qa/final/settings-page-services-1920x1080-light.png` | none | 5.18:1 (109) | yes, 1 row | yes | yes | 0 / 0 | service register with dry-run warning | PASS |
| 146 | Settings > Services | 1920x1080 | dark | `logs/qa/final/settings-page-services-1920x1080-dark.png` | none | 5.85:1 (109) | yes, 1 row | yes | yes | 0 / 0 | service register with dry-run warning | PASS |
| 147 | Settings > Services | 1366x768 | light | `logs/qa/final/settings-page-services-1366x768-light.png` | none | 5.18:1 (89) | yes, 1 row | yes | yes | 0 / 0 | service register with dry-run warning | PASS |
| 148 | Settings > Services | 1366x768 | dark | `logs/qa/final/settings-page-services-1366x768-dark.png` | none | 5.91:1 (89) | yes, 1 row | yes | yes | 0 / 0 | service register with dry-run warning | PASS |
| 149 | Settings > Services | 390x844 | light | `logs/qa/final/settings-page-services-390x844-light.png` | none | 5.48:1 (31) | yes, 1 row | yes | yes | 0 / 0 | service register with dry-run warning | PASS |
| 150 | Settings > Services | 390x844 | dark | `logs/qa/final/settings-page-services-390x844-dark.png` | none | 5.91:1 (31) | yes, 1 row | yes | yes | 0 / 0 | service register with dry-run warning | PASS |
| 151 | Settings > Models page | 1920x1080 | light | `logs/qa/final/settings-page-models-1920x1080-light.png` | none | 5.18:1 (48) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 152 | Settings > Models page | 1920x1080 | dark | `logs/qa/final/settings-page-models-1920x1080-dark.png` | none | 6.01:1 (48) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 153 | Settings > Models page | 1366x768 | light | `logs/qa/final/settings-page-models-1366x768-light.png` | none | 5.18:1 (35) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 154 | Settings > Models page | 1366x768 | dark | `logs/qa/final/settings-page-models-1366x768-dark.png` | none | 6.01:1 (35) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 155 | Settings > Models page | 390x844 | light | `logs/qa/final/settings-page-models-390x844-light.png` | none | 5.48:1 (14) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 156 | Settings > Models page | 390x844 | dark | `logs/qa/final/settings-page-models-390x844-dark.png` | none | 6.01:1 (14) | yes, 1 row | yes | yes | 0 / 0 | config rows with defaults | PASS |
| 157 | Settings > Graph | 1920x1080 | light | `logs/qa/final/settings-page-graph-1920x1080-light.png` | none | 4.98:1 (84) | yes, 1 row | yes | yes | 0 / 0 | No linked path with two or more notes yet. | PASS |
| 158 | Settings > Graph | 1920x1080 | dark | `logs/qa/final/settings-page-graph-1920x1080-dark.png` | none | 5.85:1 (84) | yes, 1 row | yes | yes | 0 / 0 | No linked path with two or more notes yet. | PASS |
| 159 | Settings > Graph | 1366x768 | light | `logs/qa/final/settings-page-graph-1366x768-light.png` | none | 5.18:1 (60) | yes, 1 row | yes | yes | 0 / 0 | No linked path with two or more notes yet. | PASS |
| 160 | Settings > Graph | 1366x768 | dark | `logs/qa/final/settings-page-graph-1366x768-dark.png` | none | 5.85:1 (60) | yes, 1 row | yes | yes | 0 / 0 | No linked path with two or more notes yet. | PASS |
| 161 | Settings > Graph | 390x844 | light | `logs/qa/final/settings-page-graph-390x844-light.png` | none | 5.48:1 (32) | yes, 1 row | yes | yes | 0 / 0 | No linked path with two or more notes yet. | PASS |
| 162 | Settings > Graph | 390x844 | dark | `logs/qa/final/settings-page-graph-390x844-dark.png` | none | 5.85:1 (32) | yes, 1 row | yes | yes | 0 / 0 | No linked path with two or more notes yet. | PASS |
| 163 | Settings > Folders | 1920x1080 | light | `logs/qa/final/settings-page-folders-1920x1080-light.png` | none | 5.18:1 (75) | yes, 1 row | yes | yes | 0 / 0 | folders from config/paths.json | PASS |
| 164 | Settings > Folders | 1920x1080 | dark | `logs/qa/final/settings-page-folders-1920x1080-dark.png` | none | 6.01:1 (75) | yes, 1 row | yes | yes | 0 / 0 | folders from config/paths.json | PASS |
| 165 | Settings > Folders | 1366x768 | light | `logs/qa/final/settings-page-folders-1366x768-light.png` | none | 5.18:1 (57) | yes, 1 row | yes | yes | 0 / 0 | folders from config/paths.json | PASS |
| 166 | Settings > Folders | 1366x768 | dark | `logs/qa/final/settings-page-folders-1366x768-dark.png` | none | 6.01:1 (57) | yes, 1 row | yes | yes | 0 / 0 | folders from config/paths.json | PASS |
| 167 | Settings > Folders | 390x844 | light | `logs/qa/final/settings-page-folders-390x844-light.png` | none | 5.48:1 (22) | yes, 1 row | yes | yes | 0 / 0 | folders from config/paths.json | PASS |
| 168 | Settings > Folders | 390x844 | dark | `logs/qa/final/settings-page-folders-390x844-dark.png` | none | 6.01:1 (22) | yes, 1 row | yes | yes | 0 / 0 | folders from config/paths.json | PASS |
| 169 | Settings > Fine-tuner | 1920x1080 | light | `logs/qa/final/finetune-1920x1080-light.png` | none | 4.98:1 (73) | yes, 1 row | yes | yes | 0 / 0 | No runs yet. | PASS |
| 170 | Settings > Fine-tuner | 1920x1080 | dark | `logs/qa/final/finetune-1920x1080-dark.png` | none | 6.01:1 (73) | yes, 1 row | yes | yes | 0 / 0 | No runs yet. | PASS |
| 171 | Settings > Fine-tuner | 1366x768 | light | `logs/qa/final/finetune-1366x768-light.png` | none | 4.98:1 (61) | yes, 1 row | yes | yes | 0 / 0 | No runs yet. | PASS |
| 172 | Settings > Fine-tuner | 1366x768 | dark | `logs/qa/final/finetune-1366x768-dark.png` | none | 6.01:1 (61) | yes, 1 row | yes | yes | 0 / 0 | No runs yet. | PASS |
| 173 | Settings > Fine-tuner | 390x844 | light | `logs/qa/final/finetune-390x844-light.png` | none | 4.98:1 (24) | yes, 1 row | yes | yes | 0 / 0 | No runs yet. | PASS |
| 174 | Settings > Fine-tuner | 390x844 | dark | `logs/qa/final/finetune-390x844-dark.png` | none | 6.01:1 (24) | yes, 1 row | yes | yes | 0 / 0 | No runs yet. | PASS |
| 175 | Settings > Benchmarks | 1920x1080 | light | `logs/qa/final/benchmarks-1920x1080-light.png` | none | 4.98:1 (83) | yes, 1 row | yes | yes | 0 / 0 | 8 tests listed; no runs yet | PASS |
| 176 | Settings > Benchmarks | 1920x1080 | dark | `logs/qa/final/benchmarks-1920x1080-dark.png` | none | 6.01:1 (83) | yes, 1 row | yes | yes | 0 / 0 | 8 tests listed; no runs yet | PASS |
| 177 | Settings > Benchmarks | 1366x768 | light | `logs/qa/final/benchmarks-1366x768-light.png` | none | 4.98:1 (72) | yes, 1 row | yes | yes | 0 / 0 | 8 tests listed; no runs yet | PASS |
| 178 | Settings > Benchmarks | 1366x768 | dark | `logs/qa/final/benchmarks-1366x768-dark.png` | none | 6.01:1 (72) | yes, 1 row | yes | yes | 0 / 0 | 8 tests listed; no runs yet | PASS |
| 179 | Settings > Benchmarks | 390x844 | light | `logs/qa/final/benchmarks-390x844-light.png` | none | 4.98:1 (22) | yes, 1 row | yes | yes | 0 / 0 | 8 tests listed; no runs yet | PASS |
| 180 | Settings > Benchmarks | 390x844 | dark | `logs/qa/final/benchmarks-390x844-dark.png` | none | 6.01:1 (22) | yes, 1 row | yes | yes | 0 / 0 | 8 tests listed; no runs yet | PASS |
| 181 | Settings > Skills | 1920x1080 | light | `logs/qa/final/settings-skills-1920x1080-light.png` | none | 4.98:1 (96) | yes, 1 row | yes | yes | 0 / 0 | No skills yet. | PASS |
| 182 | Settings > Skills | 1920x1080 | dark | `logs/qa/final/settings-skills-1920x1080-dark.png` | none | 5.85:1 (96) | yes, 1 row | yes | yes | 0 / 0 | No skills yet. | PASS |
| 183 | Settings > Skills | 1366x768 | light | `logs/qa/final/settings-skills-1366x768-light.png` | none | 4.98:1 (80) | yes, 1 row | yes | yes | 0 / 0 | No skills yet. | PASS |
| 184 | Settings > Skills | 1366x768 | dark | `logs/qa/final/settings-skills-1366x768-dark.png` | none | 5.85:1 (80) | yes, 1 row | yes | yes | 0 / 0 | No skills yet. | PASS |
| 185 | Settings > Skills | 390x844 | light | `logs/qa/final/settings-skills-390x844-light.png` | none | 5.48:1 (43) | yes, 1 row | yes | yes | 0 / 0 | No skills yet. | PASS |
| 186 | Settings > Skills | 390x844 | dark | `logs/qa/final/settings-skills-390x844-dark.png` | none | 5.85:1 (43) | yes, 1 row | yes | yes | 0 / 0 | No skills yet. | PASS |
| 187 | Settings > MCP tool servers | 1920x1080 | light | `logs/qa/final/settings-mcp-1920x1080-light.png` | none | 4.98:1 (81) | yes, 1 row | yes | yes | 0 / 0 | No tool servers yet. | PASS |
| 188 | Settings > MCP tool servers | 1920x1080 | dark | `logs/qa/final/settings-mcp-1920x1080-dark.png` | none | 5.85:1 (81) | yes, 1 row | yes | yes | 0 / 0 | No tool servers yet. | PASS |
| 189 | Settings > MCP tool servers | 1366x768 | light | `logs/qa/final/settings-mcp-1366x768-light.png` | none | 4.98:1 (64) | yes, 1 row | yes | yes | 0 / 0 | No tool servers yet. | PASS |
| 190 | Settings > MCP tool servers | 1366x768 | dark | `logs/qa/final/settings-mcp-1366x768-dark.png` | none | 5.85:1 (64) | yes, 1 row | yes | yes | 0 / 0 | No tool servers yet. | PASS |
| 191 | Settings > MCP tool servers | 390x844 | light | `logs/qa/final/settings-mcp-390x844-light.png` | none | 4.98:1 (25) | yes, 1 row | yes | yes | 0 / 0 | No tool servers yet. | PASS |
| 192 | Settings > MCP tool servers | 390x844 | dark | `logs/qa/final/settings-mcp-390x844-dark.png` | none | 6.01:1 (25) | yes, 1 row | yes | yes | 0 / 0 | No tool servers yet. | PASS |
| 193 | Settings > Add local server | 1920x1080 | light | `logs/qa/final/settings-add-local-server-1920x1080-light.png` | none | 4.98:1 (78) | yes, 1 row | yes | yes | 0 / 0 | preset buttons listed | PASS |
| 194 | Settings > Add local server | 1920x1080 | dark | `logs/qa/final/settings-add-local-server-1920x1080-dark.png` | none | 5.85:1 (78) | yes, 1 row | yes | yes | 0 / 0 | preset buttons listed | PASS |
| 195 | Settings > Add local server | 1366x768 | light | `logs/qa/final/settings-add-local-server-1366x768-light.png` | none | 4.98:1 (58) | yes, 1 row | yes | yes | 0 / 0 | preset buttons listed | PASS |
| 196 | Settings > Add local server | 1366x768 | dark | `logs/qa/final/settings-add-local-server-1366x768-dark.png` | none | 5.85:1 (58) | yes, 1 row | yes | yes | 0 / 0 | preset buttons listed | PASS |
| 197 | Settings > Add local server | 390x844 | light | `logs/qa/final/settings-add-local-server-390x844-light.png` | none | 4.98:1 (25) | yes, 1 row | yes | yes | 0 / 0 | preset buttons listed | PASS |
| 198 | Settings > Add local server | 390x844 | dark | `logs/qa/final/settings-add-local-server-390x844-dark.png` | none | 5.85:1 (25) | yes, 1 row | yes | yes | 0 / 0 | preset buttons listed | PASS |

**Aggregate (source `logs/pass137-look.json`, 198 shots):** horizontal overflow 0, off-screen 0, clipped 0; only spill is the decorative `plate-stamp` crossing `.hero-visual` by 11 px in the 4 overview 1920/1366 shots; contrast minimum 4.84:1 (overview-1366x768-light, large display text; all normal-text pairs pass), highest per-shot minimum 6.13:1 (coding-390x844-dark), failing pairs 0; hover changed in 198/198; focus rings on every real tab stop in 198/198; top bar fits in one row in 198/198 (including all 390 shots); console errors 0; failed requests 0; shot pixel size matches the requested width/height in 198/198.

## 3. Fault list with severity, fixes, before and after proof

**Counts:** 0 blocker, 7 major (7 fixed), 12 minor (8 fixed, 4 open), 2 environment notes. **15 of 19 faults fixed**; every fixed item has an after shot in `logs/qa/final/` and a before shot in `logs/qa/before/` (23 before files).

| ID | Severity | Fault | Before shot(s) | Fix | After shot(s) | Status |
| --- | --- | --- | --- | --- | --- | --- |
| F137-01 | major | Add Model modal was trapped inside `<main>` under the top bar (`main` z-index 1, top bar z-index 50): at 390 the dialog title, Source and Close were hidden behind the top bar and the backdrop did not cover it; at 1920 the backdrop started below the top bar. | `logs/qa/before/add-model-390x844-light.png`, `logs/qa/before/add-model-390x844-dark.png`, `logs/qa/before/add-model-1920x1080-light.png` | `website/index.html`: moved `#model-add-popup` after `</main>` so its backdrop covers the top bar; empty `.serving-note` hidden. | `logs/qa/final/add-model-1920x1080-{light,dark}.png`, `logs/qa/final/add-model-1366x768-{light,dark}.png`, `logs/qa/final/add-model-390x844-{light,dark}.png` | fixed |
| F137-02 | major | Top bar wrapped to 2 rows between 1101 and 1179 px (row count 2, fits False at 1101 and 1140 in the sweep). | `logs/qa/before/topbar-1101x768-light.png`, `logs/qa/before/topbar-1101x768-dark.png` | `website/styles.css`: `@media (max-width:1179px) and (min-width:1101px)` compresses gaps and hides tab numbers. | `logs/qa/final/topbar-1101x768-{light,dark}.png`, `logs/qa/final/topbar-1366x768-{light,dark}.png`; sweep below | fixed |
| F137-03 | major | Phone top bar had 6 items (Home + 5 tabs) in a 5-column grid, so the last tab wrapped to a second row (fits False, tabRows 2 at 390). | `logs/qa/before/overview-390x844-light.png`, `logs/qa/before/chat-390x844-light.png`, `logs/qa/before/chat-390x844-dark.png` | `website/styles.css`: both phone `.tabs` grid rules now use `repeat(6, minmax(0, 1fr))`. | `logs/qa/final/overview-390x844-{light,dark}.png`, `logs/qa/final/chat-390x844-{light,dark}.png` | fixed |
| F137-04 | major | Chat composer mode row spilled on the phone: child `label.composer-pick.composer-mode` reached right 465 against a 390 viewport (parent 26-364); `NEW CHAT` wrapped; chat panel scroll width 451. | `logs/qa/before/chat-390x844-light.png`, `logs/qa/before/chat-390x844-dark.png` | `website/styles.css`: chat toolbar ghost button nowrap; composer mode row wraps; mode select takes the row width; phone composer mode row/select full width. | `logs/qa/final/chat-390x844-light.png`, `logs/qa/final/chat-390x844-dark.png` | fixed |
| F137-05 | major | Coding chat column clipped at 1366 and 1920: the composer mode row spilled 17 px past its parent at 1920 (child 1213-1621, parent 1201-1604) and 12 px at 1366 (child 927-1335, parent 915-1318); mode hint was ellipsized and the right chat column was narrower than its content (scroll 428 vs client 419). | `logs/qa/before/coding-1920x1080-light.png`, `logs/qa/before/coding-1366x768-light.png`, `logs/qa/before/coding-1366x768-dark.png` | `website/styles.css`: coding form mode row/select full width, composer hint wraps normally, toolbar buttons do not shrink. | `logs/qa/final/coding-1920x1080-{light,dark}.png`, `logs/qa/final/coding-1366x768-{light,dark}.png`, `logs/qa/final/coding-390x844-{light,dark}.png` | fixed |
| F137-06 | major | Settings > Config > Benchmarks Tests list showed `[object Object]` on all 8 test rows. | `logs/qa/before/settings-config-benchmarks-1920x1080-light.png`, `logs/qa/before/settings-config-benchmarks-390x844-light.png` | `scripts/website_settings.py`: list `item_type` is `json` for dict/list items; `website/app.js` `buildSettingList`/`readSettingInput`: render structured rows as `id - title` labels with full JSON in `dataset.json` and note the config file. | `logs/qa/final/settings-config-benchmarks-{1920x1080,1366x768,390x844}-{light,dark}.png` | fixed |
| F137-07 | major | Theme editor mode switch showed Light pressed in dark mode and did not sync `aria-pressed` on load or theme change. | `logs/qa/before/settings-theme-editor-1920x1080-dark.png`, `logs/qa/before/settings-theme-editor-1920x1080-light.png` | `website/theme-editor.js`: added `themeSyncModeButtons()`, called from `themeSetMode`, `loadThemeIntoEditor` and `initThemes`. | `logs/qa/final/settings-theme-editor-{1920x1080,1366x768,390x844}-{light,dark}.png` | fixed |
| F137-08 | minor | Theme editor contrast panel was blank on first load until a role changed. | `logs/qa/before/settings-theme-editor-1920x1080-light.png`, `logs/qa/before/settings-theme-editor-1920x1080-dark.png` | `website/theme-editor.js`: `renderThemeContrast(null)` on load shows `Change a role to check contrast.` | `logs/qa/final/settings-appearance-{1920x1080,1366x768,390x844}-{light,dark}.png`, `logs/qa/final/settings-theme-editor-1920x1080-light.png` | fixed |
| F137-09 | minor | Theme mode buttons had no hover style (hover check False). | `logs/qa/before/settings-theme-editor-1920x1080-dark.png` | `website/styles.css`: `.theme-mode-btn:hover` and pressed-hover rule. | `logs/qa/final/settings-theme-editor-{1920x1080,1366x768,390x844}-{light,dark}.png` | fixed |
| F137-10 | minor | Theme role colour (rgba) text inputs clipped the full value at 9rem. | `logs/qa/before/settings-theme-editor-1920x1080-light.png`, `logs/qa/before/settings-theme-editor-1366x768-light.png` | `website/styles.css`: `.theme-role-input input[type="text"]` width 12rem. | `logs/qa/final/settings-theme-editor-1920x1080-light.png`, `logs/qa/final/settings-theme-editor-1366x768-light.png` | fixed |
| F137-11 | minor | At 390 the theme editor `Page` label was orphaned on one line and its select wrapped to the next line. | `logs/qa/before/settings-theme-editor-390x844-light.png`, `logs/qa/before/settings-theme-editor-390x844-dark.png` | `website/index.html`: wrapped label and select in `.theme-page-field`; `website/styles.css`: inline-flex field rule. | `logs/qa/final/settings-theme-editor-390x844-light.png`, `logs/qa/final/settings-theme-editor-390x844-dark.png` | fixed |
| F137-12 | minor | Empty `.serving-note` bar with a stray tick showed in the Add Model modal and Add local server card. | `logs/qa/before/add-model-1920x1080-light.png`, `logs/qa/before/add-model-390x844-light.png` | `website/styles.css`: `.serving-note:empty{display:none}`. | `logs/qa/final/add-model-{1920x1080,1366x768,390x844}-{light,dark}.png`, `logs/qa/final/settings-add-local-server-{1920x1080,1366x768,390x844}-{light,dark}.png` | fixed |
| F137-13 | minor | Coding light theme FreeDive OFF and Orchestrate toggles failed contrast at 4.39:1 (needed 4.5:1), 2 failing pairs. | `logs/qa/before/coding-1920x1080-light.png`, `logs/qa/before/coding-1366x768-light.png`, `logs/qa/before/coding-390x844-light.png` | `website/styles.css`: `.fd-toggle` / `.is-off` text uses `--muted` instead of `--dim`; final coding light minimum is 4.98:1 with 0 failing pairs. | `logs/qa/final/coding-{1920x1080,1366x768,390x844}-light.png` | fixed |
| F137-14 | minor | At 390 the Usage group heading split the count text (`0 tokens · 0` / `rows`) beside a wrapping label. | `logs/qa/before/settings-usage-390x844-light.png`, `logs/qa/before/settings-usage-390x844-dark.png` | `website/styles.css`: `.usage-group-head` wraps, `h4` min-width 0, count `span` nowrap (whole count moves to its own line). | `logs/qa/final/settings-usage-{1920x1080,1366x768,390x844}-{light,dark}.png` | fixed |
| F137-15 | minor | Config Benchmarks note said structured items were read-only while each row still had a working Remove button (Remove deletes on Save). | `logs/qa/before/settings-config-benchmarks-1920x1080-light.png`, `logs/qa/before/settings-config-benchmarks-390x844-light.png` | `website/app.js` `buildSettingList`: note now says structured items cannot be edited here, Remove deletes one when you Save, and values are edited in the named config file. Text-only change below the crop; entity re-shot clean. | `logs/qa/final/settings-config-benchmarks-{1920x1080,1366x768,390x844}-{light,dark}.png` | fixed |
| O-01 | minor | Chat composer mode select truncates the tail of the long hint text at 1920 and 1366 (native select width; usable, full option list readable). | `logs/qa/final/chat-1920x1080-light.png`, `logs/qa/final/chat-1366x768-light.png` | Not changed in this pass (browser-native select behaviour; the phone width now fits the text). | - | open |
| O-02 | minor | At 1366x768 the coding chat column needs an inner scroll to reach the FreeDive/Orchestrate toggles; they sit at the bottom edge of the chat panel (all controls reachable, Send visible). | `logs/qa/final/coding-1366x768-light.png`, `logs/qa/final/coding-1366x768-dark.png` | Not changed in this pass. | - | open |
| O-03 | minor | Decorative `plate-stamp` crosses the `.hero-visual` box by 11 px at 1366 and 1920 (intentional stamp look; no overflow, clip or page scroll). | `logs/qa/final/overview-1366x768-light.png`, `logs/qa/final/overview-1920x1080-light.png` | Accepted as decorative; listed so it is not mistaken for a layout fault. | - | open (accepted) |
| O-04 | minor | Built-in Light theme state-colour pairs give warning-only ratios in the editor checker: warning colour #ad7714 on page background #f2ecdb is 3.28:1, and on warning background 2.99:1 (text target 4.5:1). Saving is still allowed by design. | `logs/qa/final/settings-theme-editor-1920x1080-light.png`, `logs/qa/final/settings-theme-editor-1920x1080-dark.png` | Not changed in this pass; warning-only per the theme editor rules. | - | open |
| O-05 | note | Dry-run Models page says port 18080 already answers as a llama-swap that this launcher did not start, and will not stop it (`stack_ctl.py` starts llama-swap directly). | `logs/qa/final/models-1920x1080-light.png`, `logs/qa/final/models-1366x768-light.png` | Dry-run artifact, not a site fault; verify the warning text on the next normal launcher start. | - | open note |
| O-06 | note | Owner's live stack came up externally at 10:31:55 and was never started, stopped or touched by this pass; QA ran only on 18080-18092. | - | Dry-run stack stopped; all dry-run ports closed; live ports remained open. | - | recorded |

Code changes: `website/styles.css`, `website/index.html`, `website/theme-editor.js`, `website/app.js`, `scripts/website_settings.py`; QA harness `scripts/qa_137_look_browser.py` (new).

## 4. F3 proofs

### 4.1 Top bar from 1101 to 1366 px (both themes)

Sweep at 768 px height in `logs/pass137-look.json` `topbar_sweep`; before the fix 1101 and 1140 reported `fits=False, tabRows=2` in both themes, 1180 and above were one row. Final sweep (all 16 entries) has `fits=True`, `tabRows=1`, no overlap, no clipped tab, no part outside the bar, and no page overflow:

| Width | Theme | Fits | Tab rows | Overlaps | Tabs clipped | Parts outside | Page overflow |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1101 | light | True | 1 | 0 | 0 | 0 | False |
| 1101 | dark | True | 1 | 0 | 0 | 0 | False |
| 1140 | light | True | 1 | 0 | 0 | 0 | False |
| 1140 | dark | True | 1 | 0 | 0 | 0 | False |
| 1180 | light | True | 1 | 0 | 0 | 0 | False |
| 1180 | dark | True | 1 | 0 | 0 | 0 | False |
| 1220 | light | True | 1 | 0 | 0 | 0 | False |
| 1220 | dark | True | 1 | 0 | 0 | 0 | False |
| 1260 | light | True | 1 | 0 | 0 | 0 | False |
| 1260 | dark | True | 1 | 0 | 0 | 0 | False |
| 1300 | light | True | 1 | 0 | 0 | 0 | False |
| 1300 | dark | True | 1 | 0 | 0 | 0 | False |
| 1333 | light | True | 1 | 0 | 0 | 0 | False |
| 1333 | dark | True | 1 | 0 | 0 | 0 | False |
| 1366 | light | True | 1 | 0 | 0 | 0 | False |
| 1366 | dark | True | 1 | 0 | 0 | 0 | False |

Proof shots: `logs/qa/final/topbar-1101x768-light.png`, `logs/qa/final/topbar-1101x768-dark.png`, `logs/qa/final/topbar-1366x768-light.png`, `logs/qa/final/topbar-1366x768-dark.png` (before: `logs/qa/before/topbar-1101x768-light.png`, `logs/qa/before/topbar-1101x768-dark.png`). All 198 entity shots also report a one-row fitting top bar, including every 390 shot.

### 4.2 Coding workspace on a phone (390 wide) and at desktop

- **390x844 light and dark:** the four workspace parts stack vertically at full available width instead of squeezing into unusable columns. Measured in `logs/pass137-look.json`: workspace box left 13, width 364, height 1464; `.cw-strip` 362x49, `#cw-side` 362x219, `.cw-main` 362x380, `#cw-chat` 362x814; all four visible columns listed; `minVisibleWidth` 362; `docOverflow` false. Light shot parts start at page tops 373, 422, 641 and 1021; dark chat proof scrolled to the chat panel has top offsets -640, -591, -372 and 8.
- **Proof shots:** `logs/qa/final/coding-390x844-light.png`, `logs/qa/final/coding-390x844-dark.png` (top: parts and first panel) and `logs/qa/final/coding-390x844-light-chat.png`, `logs/qa/final/coding-390x844-dark-chat.png` (phone proof: full-width chat panel with composer and Send, no unusable columns). Recorded under `phone_proofs` in `logs/pass137-look.json`.
- **Desktop:** at 1366x768 four columns 48/260/563/420 px wide (workspace 1303 px, height 528) and at 1920x1080 48/260/580/420 px (workspace 1320 px, height 840), both themes; no clipped or spilled parts in any of the six coding shots after the fix.

## 5. F4 QA screenshot cleanup

- **Kept top-level files (33):** every one of the 31 old QA files cited by exact name in a GamePlan report, vault note or README, plus the 2 files named in the pass brief. No shot cited by exact name was deleted. Result records cited by name are kept too.
- **Kept sets:** `logs/qa/final/` (204 files: the 198 entity shots, 4 top-bar sweep shots and 2 coding phone-proof shots - the final set) and `logs/qa/before/` (23 before-fix shots cited in section 3). QA harness files outside `logs/qa/` (`logs/qa_134b_browser.py`, `logs/qa_132c_theme_browser.py` and others) were not touched.
- **Deleted (195 files, 21,484,941 bytes):** old top-level QA files not cited by exact name, including the wildcard-referenced historical sets (`pass101-*.png` 40 files, `pass102-*.png` 38 files, the remaining `pass103a-*`, `pass103b-*`, `pass104-*`, `pass105-*`, `pass105b-*` shots, and 5 other `134b-settings-*` variants). Wildcard mentions such as `pass101-*.png` or "names start pass102-" are not citations by file name; those sets are superseded by the final set. Old reports remain as history; the vault lines that said those sets live in `logs/qa/` were updated to point at the final set.
- **Git:** `.gitignore` ignores `/logs/`; `git ls-files` shows no `logs/qa` file tracked now or in history, so these QA images were never committed by the repo. They stay on disk in `logs/qa/final/` (and `logs/qa/before/`, the kept cited files). No screenshot was force-added to git.

Kept top-level files (33):

```
logs/qa/134b-settings-1920.png
logs/qa/134b-settings-390.png
logs/qa/pass100a-1366x768.png
logs/qa/pass100a-1920x1080.png
logs/qa/pass100b-1366x768.png
logs/qa/pass100b-1920x1080.png
logs/qa/pass102-qa-result.json
logs/qa/pass103a-qa-result.json
logs/qa/pass103b-qa-result.json
logs/qa/pass104-qa-result.json
logs/qa/pass105-agents-1920x1080-light.png
logs/qa/pass105-agents-cleared-1920x1080-light.png
logs/qa/pass105-agents-file-1920x1080-light.png
logs/qa/pass105-qa-result.json
logs/qa/pass105-usage-1d-1920x1080-light.png
logs/qa/pass105-usage-total-1920x1080-light.png
logs/qa/pass105b-qa-run.txt
logs/qa/pass132b-1920x1080-dark-editor.png
logs/qa/pass132b-1920x1080-light-builtin-editor.png
logs/qa/pass132b-1920x1080-light-edited-bad-upload.png
logs/qa/pass132b-1920x1080-light-page-override.png
logs/qa/pass132b-390x844-phone-editor.png
logs/qa/pass132c-1920x1080-dark-saved.png
logs/qa/pass132c-1920x1080-page-upload.png
logs/qa/pass132c-390x844-phone.png
logs/qa/pass134-1920x1080.png
logs/qa/pass134-390-chat.png
logs/qa/pass98-1366x768.png
logs/qa/pass98-1920x1080.png
logs/qa/pass99-1366x768.png
logs/qa/pass99-1920x1080.png
logs/qa/pass99b-1366x768.png
logs/qa/pass99b-1920x1080.png
```

Deleted top-level files (195):

```
logs/qa/134b-settings-1920-wide.png
logs/qa/134b-settings-1920-wide2.png
logs/qa/134b-settings-1920-wide3.png
logs/qa/134b-settings-390-v2.png
logs/qa/134b-settings-confirm-1920.png
logs/qa/pass101-benchmarks-dark-1366x768.png
logs/qa/pass101-benchmarks-dark-1920x1080.png
logs/qa/pass101-benchmarks-light-1366x768.png
logs/qa/pass101-benchmarks-light-1920x1080.png
logs/qa/pass101-chat-dark-1366x768.png
logs/qa/pass101-chat-dark-1920x1080.png
logs/qa/pass101-chat-light-1366x768.png
logs/qa/pass101-chat-light-1920x1080.png
logs/qa/pass101-coding-changes-dark-1920x1080.png
logs/qa/pass101-coding-changes-light-1920x1080.png
logs/qa/pass101-coding-dark-1366x768.png
logs/qa/pass101-coding-dark-1920x1080.png
logs/qa/pass101-coding-light-1366x768.png
logs/qa/pass101-coding-light-1920x1080.png
logs/qa/pass101-coding-search-dark-1920x1080.png
logs/qa/pass101-coding-search-light-1920x1080.png
logs/qa/pass101-finetune-dark-1366x768.png
logs/qa/pass101-finetune-dark-1920x1080.png
logs/qa/pass101-finetune-light-1366x768.png
logs/qa/pass101-finetune-light-1920x1080.png
logs/qa/pass101-folders-dark-1366x768.png
logs/qa/pass101-folders-dark-1920x1080.png
logs/qa/pass101-folders-light-1366x768.png
logs/qa/pass101-folders-light-1920x1080.png
logs/qa/pass101-graph-dark-1366x768.png
logs/qa/pass101-graph-dark-1920x1080.png
logs/qa/pass101-graph-light-1366x768.png
logs/qa/pass101-graph-light-1920x1080.png
logs/qa/pass101-models-dark-1366x768.png
logs/qa/pass101-models-dark-1920x1080.png
logs/qa/pass101-models-light-1366x768.png
logs/qa/pass101-models-light-1920x1080.png
logs/qa/pass101-overview-dark-1366x768.png
logs/qa/pass101-overview-dark-1920x1080.png
logs/qa/pass101-overview-light-1366x768.png
logs/qa/pass101-overview-light-1920x1080.png
logs/qa/pass101-services-dark-1366x768.png
logs/qa/pass101-services-dark-1920x1080.png
logs/qa/pass101-services-light-1366x768.png
logs/qa/pass101-services-light-1920x1080.png
logs/qa/pass102-benchmarks-dark-1366x768.png
logs/qa/pass102-benchmarks-dark-1920x1080.png
logs/qa/pass102-benchmarks-light-1366x768.png
logs/qa/pass102-benchmarks-light-1920x1080.png
logs/qa/pass102-chat-dark-1366x768.png
logs/qa/pass102-chat-dark-1920x1080.png
logs/qa/pass102-chat-light-1366x768.png
logs/qa/pass102-chat-light-1920x1080.png
logs/qa/pass102-coding-changes-dark-1920x1080.png
logs/qa/pass102-coding-changes-light-1920x1080.png
logs/qa/pass102-coding-dark-1366x768.png
logs/qa/pass102-coding-dark-1920x1080.png
logs/qa/pass102-coding-light-1366x768.png
logs/qa/pass102-coding-light-1920x1080.png
logs/qa/pass102-finetune-dark-1366x768.png
logs/qa/pass102-finetune-dark-1920x1080.png
logs/qa/pass102-finetune-light-1366x768.png
logs/qa/pass102-finetune-light-1920x1080.png
logs/qa/pass102-folders-dark-1366x768.png
logs/qa/pass102-folders-dark-1920x1080.png
logs/qa/pass102-folders-light-1366x768.png
logs/qa/pass102-folders-light-1920x1080.png
logs/qa/pass102-graph-dark-1366x768.png
logs/qa/pass102-graph-dark-1920x1080.png
logs/qa/pass102-graph-light-1366x768.png
logs/qa/pass102-graph-light-1920x1080.png
logs/qa/pass102-models-dark-1366x768.png
logs/qa/pass102-models-dark-1920x1080.png
logs/qa/pass102-models-light-1366x768.png
logs/qa/pass102-models-light-1920x1080.png
logs/qa/pass102-overview-dark-1366x768.png
logs/qa/pass102-overview-dark-1920x1080.png
logs/qa/pass102-overview-light-1366x768.png
logs/qa/pass102-overview-light-1920x1080.png
logs/qa/pass102-services-dark-1366x768.png
logs/qa/pass102-services-dark-1920x1080.png
logs/qa/pass102-services-light-1366x768.png
logs/qa/pass102-services-light-1920x1080.png
logs/qa/pass103a-chat-custom-dark-1366x768.png
logs/qa/pass103a-chat-custom-dark-1920x1080.png
logs/qa/pass103a-chat-custom-light-1366x768.png
logs/qa/pass103a-chat-custom-light-1920x1080.png
logs/qa/pass103a-chat-menu-dark-1366x768.png
logs/qa/pass103a-chat-menu-dark-1920x1080.png
logs/qa/pass103a-chat-menu-light-1366x768.png
logs/qa/pass103a-chat-menu-light-1920x1080.png
logs/qa/pass103a-coding-menu-dark-1366x768.png
logs/qa/pass103a-coding-menu-dark-1920x1080.png
logs/qa/pass103a-coding-menu-light-1366x768.png
logs/qa/pass103a-coding-menu-light-1920x1080.png
logs/qa/pass103a-coding-pending-dark-1366x768.png
logs/qa/pass103a-coding-pending-dark-1920x1080.png
logs/qa/pass103a-coding-pending-light-1366x768.png
logs/qa/pass103a-coding-pending-light-1920x1080.png
logs/qa/pass103a-models-endpoint-dark-1366x768.png
logs/qa/pass103a-models-endpoint-dark-1920x1080.png
logs/qa/pass103a-models-endpoint-light-1366x768.png
logs/qa/pass103a-models-endpoint-light-1920x1080.png
logs/qa/pass103b-chat-delete-dark-1366x768.png
logs/qa/pass103b-chat-delete-dark-1920x1080.png
logs/qa/pass103b-chat-delete-light-1366x768.png
logs/qa/pass103b-chat-delete-light-1920x1080.png
logs/qa/pass103b-chat-list-dark-1366x768.png
logs/qa/pass103b-chat-list-dark-1920x1080.png
logs/qa/pass103b-chat-list-light-1366x768.png
logs/qa/pass103b-chat-list-light-1920x1080.png
logs/qa/pass103b-chat-menu-dark-1366x768.png
logs/qa/pass103b-chat-menu-dark-1920x1080.png
logs/qa/pass103b-chat-menu-light-1366x768.png
logs/qa/pass103b-chat-menu-light-1920x1080.png
logs/qa/pass103b-chat-pinned-dark-1366x768.png
logs/qa/pass103b-chat-pinned-dark-1920x1080.png
logs/qa/pass103b-chat-pinned-light-1366x768.png
logs/qa/pass103b-chat-pinned-light-1920x1080.png
logs/qa/pass103b-chat-search-dark-1366x768.png
logs/qa/pass103b-chat-search-dark-1920x1080.png
logs/qa/pass103b-chat-search-light-1366x768.png
logs/qa/pass103b-chat-search-light-1920x1080.png
logs/qa/pass103b-coding-levels-dark-1366x768.png
logs/qa/pass103b-coding-levels-dark-1920x1080.png
logs/qa/pass103b-coding-levels-light-1366x768.png
logs/qa/pass103b-coding-levels-light-1920x1080.png
logs/qa/pass104-chat-off-1366x768-dark.png
logs/qa/pass104-chat-off-1366x768-light.png
logs/qa/pass104-chat-off-1920x1080-dark.png
logs/qa/pass104-chat-off-1920x1080-light.png
logs/qa/pass104-chat-on-1366x768-dark.png
logs/qa/pass104-chat-on-1366x768-light.png
logs/qa/pass104-chat-on-1920x1080-dark.png
logs/qa/pass104-chat-on-1920x1080-light.png
logs/qa/pass104-coding-on-1366x768-dark.png
logs/qa/pass104-coding-on-1366x768-light.png
logs/qa/pass104-coding-on-1920x1080-dark.png
logs/qa/pass104-coding-on-1920x1080-light.png
logs/qa/pass104-consent-1366x768-dark.png
logs/qa/pass104-consent-1366x768-light.png
logs/qa/pass104-consent-1920x1080-dark.png
logs/qa/pass104-consent-1920x1080-light.png
logs/qa/pass104-tool-rows-1366x768-dark.png
logs/qa/pass104-tool-rows-1366x768-light.png
logs/qa/pass104-tool-rows-1920x1080-dark.png
logs/qa/pass104-tool-rows-1920x1080-light.png
logs/qa/pass105-agents-1366x768-dark.png
logs/qa/pass105-agents-1366x768-light.png
logs/qa/pass105-agents-1920x1080-dark.png
logs/qa/pass105-agents-cleared-1366x768-dark.png
logs/qa/pass105-agents-cleared-1366x768-light.png
logs/qa/pass105-agents-cleared-1920x1080-dark.png
logs/qa/pass105-agents-file-1366x768-dark.png
logs/qa/pass105-agents-file-1366x768-light.png
logs/qa/pass105-agents-file-1920x1080-dark.png
logs/qa/pass105-presets-scan-1366x768-dark.png
logs/qa/pass105-presets-scan-1366x768-light.png
logs/qa/pass105-presets-scan-1920x1080-dark.png
logs/qa/pass105-presets-scan-1920x1080-light.png
logs/qa/pass105-settings-refused-1366x768-dark.png
logs/qa/pass105-settings-refused-1366x768-light.png
logs/qa/pass105-settings-refused-1920x1080-dark.png
logs/qa/pass105-settings-refused-1920x1080-light.png
logs/qa/pass105-usage-1d-1366x768-dark.png
logs/qa/pass105-usage-1d-1366x768-light.png
logs/qa/pass105-usage-1d-1920x1080-dark.png
logs/qa/pass105-usage-total-1366x768-dark.png
logs/qa/pass105-usage-total-1366x768-light.png
logs/qa/pass105-usage-total-1920x1080-dark.png
logs/qa/pass105b-1366x768-dark-agent-run-queued.png
logs/qa/pass105b-1366x768-dark-limit-pause.png
logs/qa/pass105b-1366x768-dark-reasoning-bubba.png
logs/qa/pass105b-1366x768-dark-reasoning-no-bubba.png
logs/qa/pass105b-1366x768-dark-settings-concurrency.png
logs/qa/pass105b-1366x768-dark-settings-thresholds.png
logs/qa/pass105b-1366x768-light-agent-run-queued.png
logs/qa/pass105b-1366x768-light-limit-pause.png
logs/qa/pass105b-1366x768-light-reasoning-bubba.png
logs/qa/pass105b-1366x768-light-reasoning-no-bubba.png
logs/qa/pass105b-1366x768-light-settings-concurrency.png
logs/qa/pass105b-1366x768-light-settings-thresholds.png
logs/qa/pass105b-1920x1080-dark-agent-run-queued.png
logs/qa/pass105b-1920x1080-dark-limit-pause.png
logs/qa/pass105b-1920x1080-dark-reasoning-bubba.png
logs/qa/pass105b-1920x1080-dark-reasoning-no-bubba.png
logs/qa/pass105b-1920x1080-dark-settings-concurrency.png
logs/qa/pass105b-1920x1080-dark-settings-thresholds.png
logs/qa/pass105b-1920x1080-light-agent-run-queued.png
logs/qa/pass105b-1920x1080-light-limit-pause.png
logs/qa/pass105b-1920x1080-light-reasoning-bubba.png
logs/qa/pass105b-1920x1080-light-reasoning-no-bubba.png
logs/qa/pass105b-1920x1080-light-settings-concurrency.png
logs/qa/pass105b-1920x1080-light-settings-thresholds.png
logs/qa/pass134-390.png
```

Before-fix files under `logs/qa/before/` (23):

```
logs/qa/before/add-model-1920x1080-light.png
logs/qa/before/add-model-390x844-dark.png
logs/qa/before/add-model-390x844-light.png
logs/qa/before/chat-390x844-dark.png
logs/qa/before/chat-390x844-light.png
logs/qa/before/coding-1366x768-dark.png
logs/qa/before/coding-1366x768-light.png
logs/qa/before/coding-1920x1080-light.png
logs/qa/before/coding-390x844-dark.png
logs/qa/before/coding-390x844-light.png
logs/qa/before/overview-390x844-light.png
logs/qa/before/settings-appearance-1920x1080-light.png
logs/qa/before/settings-config-benchmarks-1920x1080-light.png
logs/qa/before/settings-config-benchmarks-390x844-light.png
logs/qa/before/settings-theme-editor-1366x768-light.png
logs/qa/before/settings-theme-editor-1920x1080-dark.png
logs/qa/before/settings-theme-editor-1920x1080-light.png
logs/qa/before/settings-theme-editor-390x844-dark.png
logs/qa/before/settings-theme-editor-390x844-light.png
logs/qa/before/settings-usage-390x844-dark.png
logs/qa/before/settings-usage-390x844-light.png
logs/qa/before/topbar-1101x768-dark.png
logs/qa/before/topbar-1101x768-light.png
```

Final set files under `logs/qa/final/` (204):

```
logs/qa/final/add-model-1366x768-dark.png
logs/qa/final/add-model-1366x768-light.png
logs/qa/final/add-model-1920x1080-dark.png
logs/qa/final/add-model-1920x1080-light.png
logs/qa/final/add-model-390x844-dark.png
logs/qa/final/add-model-390x844-light.png
logs/qa/final/agents-1366x768-dark.png
logs/qa/final/agents-1366x768-light.png
logs/qa/final/agents-1920x1080-dark.png
logs/qa/final/agents-1920x1080-light.png
logs/qa/final/agents-390x844-dark.png
logs/qa/final/agents-390x844-light.png
logs/qa/final/benchmarks-1366x768-dark.png
logs/qa/final/benchmarks-1366x768-light.png
logs/qa/final/benchmarks-1920x1080-dark.png
logs/qa/final/benchmarks-1920x1080-light.png
logs/qa/final/benchmarks-390x844-dark.png
logs/qa/final/benchmarks-390x844-light.png
logs/qa/final/chat-1366x768-dark.png
logs/qa/final/chat-1366x768-light.png
logs/qa/final/chat-1920x1080-dark.png
logs/qa/final/chat-1920x1080-light.png
logs/qa/final/chat-390x844-dark.png
logs/qa/final/chat-390x844-light.png
logs/qa/final/coding-1366x768-dark.png
logs/qa/final/coding-1366x768-light.png
logs/qa/final/coding-1920x1080-dark.png
logs/qa/final/coding-1920x1080-light.png
logs/qa/final/coding-390x844-dark-chat.png
logs/qa/final/coding-390x844-dark.png
logs/qa/final/coding-390x844-light-chat.png
logs/qa/final/coding-390x844-light.png
logs/qa/final/finetune-1366x768-dark.png
logs/qa/final/finetune-1366x768-light.png
logs/qa/final/finetune-1920x1080-dark.png
logs/qa/final/finetune-1920x1080-light.png
logs/qa/final/finetune-390x844-dark.png
logs/qa/final/finetune-390x844-light.png
logs/qa/final/models-1366x768-dark.png
logs/qa/final/models-1366x768-light.png
logs/qa/final/models-1920x1080-dark.png
logs/qa/final/models-1920x1080-light.png
logs/qa/final/models-390x844-dark.png
logs/qa/final/models-390x844-light.png
logs/qa/final/overview-1366x768-dark.png
logs/qa/final/overview-1366x768-light.png
logs/qa/final/overview-1920x1080-dark.png
logs/qa/final/overview-1920x1080-light.png
logs/qa/final/overview-390x844-dark.png
logs/qa/final/overview-390x844-light.png
logs/qa/final/settings-add-local-server-1366x768-dark.png
logs/qa/final/settings-add-local-server-1366x768-light.png
logs/qa/final/settings-add-local-server-1920x1080-dark.png
logs/qa/final/settings-add-local-server-1920x1080-light.png
logs/qa/final/settings-add-local-server-390x844-dark.png
logs/qa/final/settings-add-local-server-390x844-light.png
logs/qa/final/settings-appearance-1366x768-dark.png
logs/qa/final/settings-appearance-1366x768-light.png
logs/qa/final/settings-appearance-1920x1080-dark.png
logs/qa/final/settings-appearance-1920x1080-light.png
logs/qa/final/settings-appearance-390x844-dark.png
logs/qa/final/settings-appearance-390x844-light.png
logs/qa/final/settings-config-advanced-1366x768-dark.png
logs/qa/final/settings-config-advanced-1366x768-light.png
logs/qa/final/settings-config-advanced-1920x1080-dark.png
logs/qa/final/settings-config-advanced-1920x1080-light.png
logs/qa/final/settings-config-advanced-390x844-dark.png
logs/qa/final/settings-config-advanced-390x844-light.png
logs/qa/final/settings-config-agents-1366x768-dark.png
logs/qa/final/settings-config-agents-1366x768-light.png
logs/qa/final/settings-config-agents-1920x1080-dark.png
logs/qa/final/settings-config-agents-1920x1080-light.png
logs/qa/final/settings-config-agents-390x844-dark.png
logs/qa/final/settings-config-agents-390x844-light.png
logs/qa/final/settings-config-backups-1366x768-dark.png
logs/qa/final/settings-config-backups-1366x768-light.png
logs/qa/final/settings-config-backups-1920x1080-dark.png
logs/qa/final/settings-config-backups-1920x1080-light.png
logs/qa/final/settings-config-backups-390x844-dark.png
logs/qa/final/settings-config-backups-390x844-light.png
logs/qa/final/settings-config-benchmarks-1366x768-dark.png
logs/qa/final/settings-config-benchmarks-1366x768-light.png
logs/qa/final/settings-config-benchmarks-1920x1080-dark.png
logs/qa/final/settings-config-benchmarks-1920x1080-light.png
logs/qa/final/settings-config-benchmarks-390x844-dark.png
logs/qa/final/settings-config-benchmarks-390x844-light.png
logs/qa/final/settings-config-chat-1366x768-dark.png
logs/qa/final/settings-config-chat-1366x768-light.png
logs/qa/final/settings-config-chat-1920x1080-dark.png
logs/qa/final/settings-config-chat-1920x1080-light.png
logs/qa/final/settings-config-chat-390x844-dark.png
logs/qa/final/settings-config-chat-390x844-light.png
logs/qa/final/settings-config-coding-1366x768-dark.png
logs/qa/final/settings-config-coding-1366x768-light.png
logs/qa/final/settings-config-coding-1920x1080-dark.png
logs/qa/final/settings-config-coding-1920x1080-light.png
logs/qa/final/settings-config-coding-390x844-dark.png
logs/qa/final/settings-config-coding-390x844-light.png
logs/qa/final/settings-config-endpoints-1366x768-dark.png
logs/qa/final/settings-config-endpoints-1366x768-light.png
logs/qa/final/settings-config-endpoints-1920x1080-dark.png
logs/qa/final/settings-config-endpoints-1920x1080-light.png
logs/qa/final/settings-config-endpoints-390x844-dark.png
logs/qa/final/settings-config-endpoints-390x844-light.png
logs/qa/final/settings-config-fine-tune-1366x768-dark.png
logs/qa/final/settings-config-fine-tune-1366x768-light.png
logs/qa/final/settings-config-fine-tune-1920x1080-dark.png
logs/qa/final/settings-config-fine-tune-1920x1080-light.png
logs/qa/final/settings-config-fine-tune-390x844-dark.png
logs/qa/final/settings-config-fine-tune-390x844-light.png
logs/qa/final/settings-config-general-1366x768-dark.png
logs/qa/final/settings-config-general-1366x768-light.png
logs/qa/final/settings-config-general-1920x1080-dark.png
logs/qa/final/settings-config-general-1920x1080-light.png
logs/qa/final/settings-config-general-390x844-dark.png
logs/qa/final/settings-config-general-390x844-light.png
logs/qa/final/settings-config-memory-1366x768-dark.png
logs/qa/final/settings-config-memory-1366x768-light.png
logs/qa/final/settings-config-memory-1920x1080-dark.png
logs/qa/final/settings-config-memory-1920x1080-light.png
logs/qa/final/settings-config-memory-390x844-dark.png
logs/qa/final/settings-config-memory-390x844-light.png
logs/qa/final/settings-config-missions-1366x768-dark.png
logs/qa/final/settings-config-missions-1366x768-light.png
logs/qa/final/settings-config-missions-1920x1080-dark.png
logs/qa/final/settings-config-missions-1920x1080-light.png
logs/qa/final/settings-config-missions-390x844-dark.png
logs/qa/final/settings-config-missions-390x844-light.png
logs/qa/final/settings-config-models-1366x768-dark.png
logs/qa/final/settings-config-models-1366x768-light.png
logs/qa/final/settings-config-models-1920x1080-dark.png
logs/qa/final/settings-config-models-1920x1080-light.png
logs/qa/final/settings-config-models-390x844-dark.png
logs/qa/final/settings-config-models-390x844-light.png
logs/qa/final/settings-config-tools-1366x768-dark.png
logs/qa/final/settings-config-tools-1366x768-light.png
logs/qa/final/settings-config-tools-1920x1080-dark.png
logs/qa/final/settings-config-tools-1920x1080-light.png
logs/qa/final/settings-config-tools-390x844-dark.png
logs/qa/final/settings-config-tools-390x844-light.png
logs/qa/final/settings-do-not-touch-1366x768-dark.png
logs/qa/final/settings-do-not-touch-1366x768-light.png
logs/qa/final/settings-do-not-touch-1920x1080-dark.png
logs/qa/final/settings-do-not-touch-1920x1080-light.png
logs/qa/final/settings-do-not-touch-390x844-dark.png
logs/qa/final/settings-do-not-touch-390x844-light.png
logs/qa/final/settings-mcp-1366x768-dark.png
logs/qa/final/settings-mcp-1366x768-light.png
logs/qa/final/settings-mcp-1920x1080-dark.png
logs/qa/final/settings-mcp-1920x1080-light.png
logs/qa/final/settings-mcp-390x844-dark.png
logs/qa/final/settings-mcp-390x844-light.png
logs/qa/final/settings-overview-1366x768-dark.png
logs/qa/final/settings-overview-1366x768-light.png
logs/qa/final/settings-overview-1920x1080-dark.png
logs/qa/final/settings-overview-1920x1080-light.png
logs/qa/final/settings-overview-390x844-dark.png
logs/qa/final/settings-overview-390x844-light.png
logs/qa/final/settings-page-folders-1366x768-dark.png
logs/qa/final/settings-page-folders-1366x768-light.png
logs/qa/final/settings-page-folders-1920x1080-dark.png
logs/qa/final/settings-page-folders-1920x1080-light.png
logs/qa/final/settings-page-folders-390x844-dark.png
logs/qa/final/settings-page-folders-390x844-light.png
logs/qa/final/settings-page-graph-1366x768-dark.png
logs/qa/final/settings-page-graph-1366x768-light.png
logs/qa/final/settings-page-graph-1920x1080-dark.png
logs/qa/final/settings-page-graph-1920x1080-light.png
logs/qa/final/settings-page-graph-390x844-dark.png
logs/qa/final/settings-page-graph-390x844-light.png
logs/qa/final/settings-page-models-1366x768-dark.png
logs/qa/final/settings-page-models-1366x768-light.png
logs/qa/final/settings-page-models-1920x1080-dark.png
logs/qa/final/settings-page-models-1920x1080-light.png
logs/qa/final/settings-page-models-390x844-dark.png
logs/qa/final/settings-page-models-390x844-light.png
logs/qa/final/settings-page-services-1366x768-dark.png
logs/qa/final/settings-page-services-1366x768-light.png
logs/qa/final/settings-page-services-1920x1080-dark.png
logs/qa/final/settings-page-services-1920x1080-light.png
logs/qa/final/settings-page-services-390x844-dark.png
logs/qa/final/settings-page-services-390x844-light.png
logs/qa/final/settings-skills-1366x768-dark.png
logs/qa/final/settings-skills-1366x768-light.png
logs/qa/final/settings-skills-1920x1080-dark.png
logs/qa/final/settings-skills-1920x1080-light.png
logs/qa/final/settings-skills-390x844-dark.png
logs/qa/final/settings-skills-390x844-light.png
logs/qa/final/settings-theme-editor-1366x768-dark.png
logs/qa/final/settings-theme-editor-1366x768-light.png
logs/qa/final/settings-theme-editor-1920x1080-dark.png
logs/qa/final/settings-theme-editor-1920x1080-light.png
logs/qa/final/settings-theme-editor-390x844-dark.png
logs/qa/final/settings-theme-editor-390x844-light.png
logs/qa/final/settings-usage-1366x768-dark.png
logs/qa/final/settings-usage-1366x768-light.png
logs/qa/final/settings-usage-1920x1080-dark.png
logs/qa/final/settings-usage-1920x1080-light.png
logs/qa/final/settings-usage-390x844-dark.png
logs/qa/final/settings-usage-390x844-light.png
logs/qa/final/topbar-1101x768-dark.png
logs/qa/final/topbar-1101x768-light.png
logs/qa/final/topbar-1366x768-dark.png
logs/qa/final/topbar-1366x768-light.png
```

## 6. Console errors and failed requests

- Final 198-shot run, re-shoot 18 shots and pre-fix run: **0 console errors, 0 page errors, 0 failed requests** across all shots (`logs/pass137-look.json`: `page_errors {}`, `failed_requests {}`, per-shot `page_console_errors` and `page_failed_requests` all empty). Console error list: none.

## 7. Checks after the code changes

- `node --check website/app.js` and `node --check website/theme-editor.js`: PASS; `python -B -m py_compile scripts/qa_137_look_browser.py scripts/website_settings.py`: PASS; HTML parser check on `website/index.html`: empty stack, no errors.
- `scripts/website_settings_v2_test.py`: 44/44 PASS; `scripts/website_theme_test.py`: 39/39 PASS (`WEBSITE THEME RESULT: PASS`); `scripts/banned_names_scan_test.py`: 1/1 PASS.
- Harness final run: 198 shots, `QA137 DONE shots 198`; re-shoot: 18 shots, `QA137 DONE shots 18`; both exit 0.
- `scripts/phase2_vault_check.py`: **PASS** after the vault, README and report edits (`report_line_refs` 0 misses after re-pointing one stale reference in `GamePlan/113-user-walkthrough.md` that the settings edit moved); root `README.md` is 76 lines with six `##` sections; `GamePlan/README.md` is 80 lines with six `##` sections after the new row.

## 8. Still open, and what needs the owner's own eyes

Open items are in section 3 (O-01 to O-06). Owner's eyes short list:
1. Top bar at 1101-1366 px in a normal (non-maximised) desktop window in both themes, and the 6-tab phone top bar at 390.
2. Phone 390: Chat composer, Add Model modal, Coding stacked workspace and chat, Settings > Usage heading wrap, and the theme editor Page row.
3. Coding chat column at 1366x768 (bottom FreeDive/Orchestrate toggles need inner scroll) and the truncated composer mode hint at 1920/1366.
4. Theme editor Light built-in state-colour warnings (3.28:1 and 2.99:1 warning-only) and whether to adjust the built-in colours.
5. Models warning on a normal launcher start (the dry-run message was caused by `stack_ctl.py`, not the launcher).

## 9. Commits

Committed locally as MrBubba in small steps, not pushed: code fixes `b1ba3d9`, QA harness `a9bf6f6`, and this report plus vault and README updates in the last commit of the pass (hash reported in the pass reply).
