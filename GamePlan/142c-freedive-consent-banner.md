# Pass 142c: FreeDive saved consent and friendly reminder

Date: 2026-12-29. Repo: `the project root`, branch `main`, start HEAD `f3ca22a`. No push. Landing commit stays on `main` as MrBubba; pushed: no.

## Outcome

Pass 142c. The owner's two decisions are implemented: FreeDive and its consent stay on across restarts, stops, crashes and FreeDive helper restarts once the user has consented, and a small closable friendly reminder sits above the chat while FreeDive is on. A live browser walk at 1366x768 and 390x844 passed 39/39 checks with 0 console errors, plus a separate 390-wide Coding extra check 3/3 with 0 console errors. `freedive_test` passed 20/20 (six new persistence and release-only checks). The stack is left running and healthy on 8080, 8084, 8087, 8088, 8089 and 8090, with FreeDive off and consent cleared.

## Backup

`python -B scripts/backup.py --label "pre-142c-freedive"` printed `RESULT: PASS`. Backup size 590 files / 30,067,648 bytes; backups total after = 253,945,259 bytes (253.9 MB).

## Where FreeDive state and consents were stored before

- File: `website\data\freedive\state.json` (the bridge's `state_file`, inside `data_dir\freedive`).
- Keys: `on`, `consent`, `whole_screen_consent`, `model`, `turned_on_at`.
- Before this pass the bridge `FreediveBridge.__init__` always set `on`, `consent` and `whole_screen_consent` to false and wrote the file on every start, and `FreediveBridge.shutdown()` cleared them. The file existed, but a restart turned FreeDive off and cleared consent.
- Routes: `GET /api/freedive/state` returns `on`, `consent`, `whole_screen_consent`; `POST /api/freedive/toggle` takes `on`, `consent`, `whole_screen_consent`, `model`; turning on without `consent: true` is refused with HTTP 400 `consent is required to turn on FreeDive`.

## What changed

- `_load_saved_state` (`scripts/freedive_bridge.py:179`) reads `state.json`; `FreediveBridge.__init__` restores `on: true`, `consent: true`, `whole_screen_consent`, `model` and `turned_on_at` only when the saved file has both `on` true and `consent` true. A fresh install with no file, a corrupt file, or saved `on` without consent starts off with no consent. `_write_state` (`scripts/freedive_bridge.py:186`) now writes through a temp file and `os.replace`.
- `shutdown` (`scripts/freedive_bridge.py:676`) asks the helper to stop and close, then writes the saved state back unchanged. It no longer sets `on` or `consent` false, so a stop, restart or crash keeps them. Only the user's off action calls `stop` (`scripts/freedive_bridge.py:625`), which is reached from `toggle` (`scripts/freedive_bridge.py:604`) with `on: false`, Stop now, Esc twice or emergency stop; it clears `consent` and `whole_screen_consent` and saves the off state.
- `release_input` (`scripts/freedive_bridge.py:644`) sends the helper stop and releases held input without touching `on` or `consent`. The model tool branch `freedive_stop` (`scripts/freedive_bridge.py:771`) and the orchestrator `stop()` (`scripts/freedive_orchestrator.py:145`) both use it, so neither can turn FreeDive off or clear consent. Only the user turns FreeDive off.
- The stale `SWITCH_TEXT` constant and the old `banner` field in `state_public()` were removed, so the reminder wording lives only in `FD_BANNER_TEXT`.
- Banner wording is in one constant, `FD_BANNER_TEXT` (`website/app.js:10335`): `FreeDive is on. Bubba can control this PC: screen, mouse, keyboard and apps. Turn it off any time in the FreeDive switch.` `fdRenderNotice` (`website/app.js:10344`) fills both banners, `fdDismissNotice` (`website/app.js:10353`) hides only that visit with no toast, `fdSurfaceOpened` (`website/app.js:10361`) shows the reminder again when Chat or Coding is opened, and `fdApplyState` (`website/app.js:10368`) keeps banner visibility tied to `on`. Both banners have a close button with `aria-label="Close FreeDive reminder"` and keep the existing `Stop now` button; role is `status` with `aria-live="polite"`.
- `website/index.html` adds the close buttons, the empty `.fd-banner-text` filled from `FD_BANNER_TEXT`, the sentence `Stays on across restarts until you turn it off.` beside both toggles, and the sentence `FreeDive stays on across restarts and crashes until you turn it off yourself. Closing a reminder does not turn it off.` in the consent dialog. `website/styles.css` makes the banner smaller and lets it wrap at 390 without covering the composer.
- `config/freedive.json` comment now says state and consent stay saved until the user turns FreeDive off. `scripts/freedive_test.py` has six new checks 12a to 12f and updated site wording checks.
- `scripts/doc_truth_checks.py` current-count table was brought to real totals (`freedive_test.py` 20/20, `website_settings_v2_test.py` 48/48, `website_settings_test.py` 27/27) and old report and vault count lines now say 48/48 and 20/20, because the vault check reads those current counts.
- Vault updated: [[FreeDive Computer Use]] and [[Computer Use Scope and Stop]]. Public `README.md` stays 77 lines; `GamePlan/README.md` stays 80 lines.

## Live walk rows (39/39 PASS, 0 console errors)

Evidence: `logs/qa/user-test-2026-12-28/c-freedive/walk.json`. Screenshots are in `logs/qa/user-test-2026-12-28/c-freedive/`.

| Check | Result | Exact state or text seen | Screenshot |
| --- | --- | --- | --- |
| A1 FreeDive off: no Chat banner | PASS | Chat banner visible false; `#chat-freedive-toggle` text `FreeDive: OFF`, `aria-pressed="false"`, class `fd-toggle is-off`; state `on:false, consent:false`. | 01-chat-freedive-off-1366x768.png |
| A2 Remember sentence beside both toggles | PASS | Chat and Coding both read `Stays on across restarts until you turn it off.` | 15-chat-freedive-off-after-toggle-1366x768.png |
| A3 Toggle on without consent refused | PASS | `POST /api/freedive/toggle {"on":true}` gave HTTP 400 `{"ok": false, "error": "consent is required to turn on FreeDive"}`; state stayed `on:false, consent:false`. | none (API response in walk.json) |
| A4 FreeDive off: no Coding banner | PASS | Coding banner visible false; `#cw-freedive-toggle` text `FreeDive: OFF`, `aria-pressed="false"`. | 02-coding-freedive-off-1366x768.png |
| A5 Console errors zero while off | PASS | `console_errors=[]`. | none (JSON) |
| B1 Consent dialog opens with remember sentence | PASS | Dialog open true; text `FreeDive stays on across restarts and crashes until you turn it off yourself. Closing a reminder does not turn it off.`; `I agree — turn on FreeDive` disabled true. | 03-consent-dialog-1366x768.png |
| B2 Agree button enables after tick | PASS | `ok_disabled=False` after ticking agree and whole-screen lines. | none (JSON) |
| B3 Turn on with consent: state and Chat banner | PASS | State `on:true, consent:true, whole_screen_consent:true, service_online:true`; banner visible true with exact `FD_BANNER_TEXT`; toggle `FreeDive: ON`, `aria-pressed="true"`; close label `Close FreeDive reminder`. | 04-chat-banner-on-1366x768.png |
| C1 Close hides Chat banner only | PASS | Chat banner visible false; state still `on:true, consent:true`; toggle `FreeDive: ON`, `aria-pressed="true"`; toast before and after text `FreeDive is on. Press Esc twice or click Stop to stop it.` with class `toast` (no new toast). | 05-chat-banner-closed-still-on-1366x768.png |
| D1 Banner shows on Coding while on | PASS | Coding banner visible true with exact `FD_BANNER_TEXT`; toggle `FreeDive: ON`; close label `Close FreeDive reminder`. | 06-coding-banner-on-1366x768.png |
| D2 Close hides Coding banner only | PASS | Coding banner visible false; state still `on:true, consent:true`; toggle `FreeDive: ON`. | 07-coding-banner-closed-still-on-1366x768.png |
| D3 Banner shows again on next open Chat | PASS | After switching to Chat, banner visible true with exact `FD_BANNER_TEXT`. | 08-chat-banner-shows-again-1366x768.png |
| D4 Banner shows again on next open Coding | PASS | After switching back to Coding, banner visible true. | none separate (state in walk.json; see 06) |
| D5 Console errors zero on close flow | PASS | `console_errors=[]`. | none (JSON) |
| E1 390 wide Chat: banner small, no cover, no overflow | PASS | Banner visible, height 54.5 px, top 485.31 bottom 539.81 left 14 right 376; composer form top 874.81, no overlap; `scrollWidth=390`, `innerWidth=390`. | 09-chat-banner-on-390x844.png |
| E2 390 wide Coding: banner visible, no overflow | PASS | Coding banner visible true, height 54.5 px; `scrollWidth=390`, `innerWidth=390`. The 10 shot is the top of the stacked Coding page; the in-view banner shot is 10b. | 10b-coding-banner-on-390x844.png |
| E3 Console errors zero at 390 wide | PASS | `console_errors=[]`. | none (JSON) |
| F1 Saved state survives full stop | PASS | After `stop_bubba.py`, `state.json` = `on:true, consent:true, whole_screen_consent:true, model:auto, turned_on_at:2026-12-28 21:43:16`. | none (state file in walk.json) |
| F2 Full start keeps on and consent | PASS | All six ports up; API `on:true, consent:true, whole_screen_consent:true, service_online:true`. | none (API in walk.json) |
| F3 Banner shows again on Chat after restart | PASS | Fresh browser page: banner visible true with exact `FD_BANNER_TEXT`; toggle `FreeDive: ON`. | 11-chat-banner-after-restart-1366x768.png |
| F4 Banner shows again on Coding after restart | PASS | Fresh browser page: Coding banner visible true with exact text; toggle `FreeDive: ON`. | 12-coding-banner-after-restart-1366x768.png |
| F5 Console errors zero after restart | PASS | `console_errors=[]`. | none (JSON) |
| G1 Kill FreeDive helper keeps on and consent | PASS | Killed helper pid 11860 with `taskkill /F`; port 8090 closed; API `on:true, consent:true, whole_screen_consent:true, service_online:false`. | none (API in walk.json) |
| G2 Start helper again keeps on and consent | PASS | `start_bubba.py --no-browser` started helper; port 8090 up; API `on:true, consent:true, whole_screen_consent:true, service_online:true`. | none (API in walk.json) |
| G3 Banner still shows after helper restart | PASS | Reloaded Chat: banner visible true with exact text; toggle `FreeDive: ON`. | 13-chat-banner-after-helper-restart-1366x768.png |
| H1 Website crash leaves saved on and consent | PASS | Killed website pid 3444 with `taskkill /F`; port 8089 closed; `state.json` still `on:true, consent:true, whole_screen_consent:true`. | none (state file in walk.json) |
| H2 Start after crash keeps on and consent | PASS | `start_bubba.py` restored website; API `on:true, consent:true, whole_screen_consent:true, service_online:true`. | none (API in walk.json) |
| H3 Banner shows after crash restart | PASS | Fresh browser page: banner visible true; toggle `FreeDive: ON`, `aria-pressed="true"`. | 14-chat-banner-after-website-crash-restart-1366x768.png |
| H4 Console errors zero on crash restart page | PASS | `console_errors=[]` on the fresh page after restart. | none (JSON) |
| I1 User off at toggle: off, consent cleared, banner gone | PASS | API `on:false, consent:false, whole_screen_consent:false`; `state.json` same with `turned_on_at:null`; Chat banner visible false; toggle `FreeDive: OFF`. | 15-chat-freedive-off-after-toggle-1366x768.png |
| I2 Coding banner gone after toggle off | PASS | Coding banner visible false; toggle `FreeDive: OFF`. | 16-coding-freedive-off-after-toggle-1366x768.png |
| I3 Console errors zero after toggle off | PASS | `console_errors=[]`. | none (JSON) |
| J1 Restart after off stays off with no consent | PASS | After stop and start: file `on:false, consent:false, whole_screen_consent:false`; API `on:false, consent:false, whole_screen_consent:false`. | none (state in walk.json) |
| J2 No Chat banner after off restart | PASS | Fresh page: Chat banner visible false; toggle `FreeDive: OFF`. | 17-chat-no-banner-after-off-restart-1366x768.png |
| J3 No Coding banner after off restart | PASS | Coding banner visible false; toggle `FreeDive: OFF`. | 16-coding-freedive-off-after-toggle-1366x768.png |
| J4 Console errors zero on off restart | PASS | `console_errors=[]`. | none (JSON) |
| K1 Fresh install with no state file starts off | PASS | Moved `state.json` aside, stopped and started; API `on:false, consent:false, whole_screen_consent:false`; new `state.json` `on:false, consent:false, whole_screen_consent:false`. | none (state in walk.json) |
| K2 Fresh install no banner, toggle off | PASS | Fresh page: Chat banner visible false; toggle `FreeDive: OFF`. | 18-fresh-install-chat-no-banner-1366x768.png |
| K3 Console errors zero on fresh install | PASS | `console_errors=[]`. | none (JSON) |

## Extra 390-wide Coding check (3/3 PASS)

Evidence: `logs/qa/user-test-2026-12-28/c-freedive/phone-extra.json`.

| Check | Result | Exact state or text seen | Screenshot |
| --- | --- | --- | --- |
| X1 390 Coding banner above composer, no overlap, close 24 px | PASS | Banner visible true, top 401 bottom 455.5 height 54.5, left 14 right 376; Coding composer form top 759.59; overlap false; close button 24 x 19.39 px with label `Close FreeDive reminder`; `scrollWidth=390`, `innerWidth=390`. | 10b-coding-banner-on-390x844.png |
| X2 Turn FreeDive off again after extra check | PASS | State `on:false, consent:false, whole_screen_consent:false`; toggle off. | none (state in phone-extra.json) |
| X3 Console errors zero on extra check | PASS | `console_errors=[]`. | none (JSON) |

## Final smoke after the review fixes (5/5 PASS)

After the review sub-agent found latent `FreediveOrchestrator.stop()` and stale `banner` API field gaps, those were fixed and the stack was restarted on the final code. A quick browser smoke at 1366x768 (`logs/qa/user-test-2026-12-28/c-freedive/final-smoke.json`) passed 5/5: Chat off has no banner and toggle `FreeDive: OFF`, Coding off has no banner, both pages have `console_errors=[]`, and `/api/freedive/state` has `on:false, consent:false, whole_screen_consent:false, service_online:true` with no `banner` field. All six ports answered 200 and the stack was left with FreeDive off and consent cleared.

## Suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/freedive_test.py` | 20/20 PASS (14 earlier checks plus 12a to 12f persistence and release-only checks) |
| `scripts/website_theme_test.py` | 39/39 PASS |
| `scripts/website_settings_v2_test.py` | 48/48 PASS |
| `scripts/pass138c_test.py` | 57/57 PASS |
| `scripts/pass139_test.py` | 44/44 PASS |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `scripts/banned_names_scan_test.py` | PASS 1/1 |
| `scripts/phase2_vault_check.py` | PASS |
| `scripts/pass138b_test.py` (extra, touched site wording) | 51/51 PASS |
| `scripts/computer_use_extras_test.py` (extra, touched bridge) | 18/18 PASS |
| `scripts/website_concurrency_test.py` (extra, touched bridge stop) | 17/17 PASS |
| `scripts/do_not_touch_test.py` (extra, touched bridge) | 327/327 PASS |
| `scripts/coding_workspace_test.py` (extra, touched coding shell HTML) | 128/128 PASS |
| `node --check website/app.js` | PASS |

## Limits

- The live walk used harmless checks only: no real mouse or keyboard input, no click outside the app, no other program opened. The real FreeDive helper was never started with an acting tool; only the helper service on 8090 was killed and started again.
- The no-consent refusal was checked from the server API from outside the page, so its intentional HTTP 400 did not add a browser console line. The first walk attempt used an in-page fetch for that check and showed one expected failed-resource log line for the 400; the rerun uses the API directly and the page console stayed at 0.
- The crash check killed the website process while the test page was closed, because requests from an open page during server downtime would log failed requests. A fresh browser page after restart showed the banner with 0 console errors.
- The fresh-install check moved the already-off `state.json` aside, stopped and started the stack, and let the bridge create a new default off file. The moved copy was deleted; the generated file is the normal off state with `consent:false`.
- Closing the reminder hides it until the page is reloaded or the user opens Chat or Coding again; that is the "for that visit" behaviour tested. It is not saved to disk, so nothing else clears or keeps it.
- The `Stop now` button and Esc twice still turn FreeDive off and clear consent as user stop actions; the model tool `freedive_stop` no longer does. The owner's wording was about the user's own off action, so this split is recorded here in case the owner wants emergency stop to keep consent instead.
- No banned product name is used in this report. Public `README.md` is 77 lines; `GamePlan/README.md` is 80 lines.

## Needs from the owner

- Confirm that Stop now / Esc twice / emergency stop should clear consent like the FreeDive toggle does. They are user stop actions today; if consent should stay after an emergency stop, that is a small follow-up.
