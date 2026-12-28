# Pass 112: Coding sidebar tabs

Date: 2026-12-27. Scope: the right sidebar of the 03 Coding tab in the website. The website stays offline with content security policy `script-src 'self'`. No external script, font or call was added.

## Panel list before

The right sidebar (`#cw-chat`) stacked six panels in one long scroll column:

1. Coding chat header (title, New chat, approval mode and mode badge).
2. Coding chat history (`#cw-hist`), two levels with search.
3. Long mission (`#cw-mission`), goal box, controls and step list.
4. Agent run (`#cw-agent-run`), the running and waiting agents list.
5. Browser view (`#cw-browser-panel`), opened by the Browser button.
6. Computer Use panel (`#cw-computer-panel`), opened by the Computer Use button.

The chat messages, context chip and composer form also sat in the same column. The FreeDive banner and the token-limit pause alert were in that column too.

## Panel list after

The right sidebar now has a short tab strip at the top with five tabs. Only one tab is shown at a time. Each tab gets the full width and height of the sidebar and its body scrolls inside the tab.

| Tab | Panels inside | Controls kept |
| --- | --- | --- |
| Chat | Chat header, FreeDive banner, token-limit pause, messages, context chip and details, composer form, note | All model, reasoning, agent, tools, token limit, FreeDive, command, Browser, Computer Use and Send controls |
| History | Coding chat history | Search all chats, Archived, project list, chat list, Show older |
| Mission | Long mission | Goal box, Start, Pause, Stop, Resume, Clear finished, status, meta, steps, token limit, note |
| Agents | Agent run | Running and waiting list, Stop all, note, and an empty note when no agent runs |
| Computer | Browser view and Computer Use panel | Browser stop and hide, Computer Use emergency stop, hide, read-only, window, action count, log and save log |

## Why these were grouped

Browser view and Computer Use are two small panels that both appear only from buttons in the composer and both concern screen control. They sit together in the Computer tab, so neither gets a tab of its own. The chat header moved into the Chat tab because it holds chat-only controls. The FreeDive banner and the token-limit alert sit at the top of the Chat tab. The composer markup and behaviour are unchanged; it stays at the bottom of the Chat tab.

## Tab layout

- Tab strip: `#cw-side-tabs` with `role="tablist"` and five buttons with `role="tab"` (`cw-side-tab-chat`, `cw-side-tab-history`, `cw-side-tab-mission`, `cw-side-tab-agents`, `cw-side-tab-computer`).
- Panels: `cw-side-panel-chat`, `cw-side-panel-history`, `cw-side-panel-mission`, `cw-side-panel-agents`, `cw-side-panel-computer`, each with `role="tabpanel"` and `aria-labelledby`.
- The selected tab has `aria-selected="true"` and `tabindex="0"`; the others have `aria-selected="false"` and `tabindex="-1"`.
- Pressing Browser or Computer Use in the composer switches the sidebar to the Computer tab and opens that panel.
- The sidebar stays resizable from 280 to 640 px. Its default width moved from 380 to 420 px in `website/styles.css`, `website/app.js` and `scripts/coding_workspace.py`, so a tab has more room.
- Tab colours use four theme variables defined in both the light and dark theme blocks: `--cw-tab-bg`, `--cw-tab-fg`, `--cw-tab-active-bg`, `--cw-tab-active-fg`. No hard-coded colour is used in the tab rules.

## Keyboard and storage

- Click a tab to select it.
- Tab key reaches the active tab. Left and Right arrow keys move to the next or previous tab and select it. Home and End jump to the first or last tab. Enter and Space select the focused tab. The keys are handled by `cwSideTabKeydown` on the tab strip.
- The selected tab is saved in `window.localStorage` under `bubba-coding-side-tab`. On page load `cwStoredSideTab` reads it; an unknown or missing value falls back to `chat`. The value is stored per browser, like the theme choice.
- `theme-boot.js` was not changed. No storage write happens when the stored value is restored at start.

## Tests

New checks were added to `scripts/coding_workspace_test.py`:

- `cw_side_tab_strip_buttons`: five tab buttons in order Chat, History, Mission, Agents, Computer.
- `cw_side_tab_default_selected`: only Chat is selected at start and the other four panels start hidden.
- `cw_side_panel_order`: panel order matches the tab order.
- `cw_side_every_panel_in_one_tab`: every listed control is present once and inside its own tab panel.
- `cw_side_no_panel_in_two_tabs`: no control sits in two tabs.
- `cw_side_tab_js_default_and_storage`: the default tab, the storage key, the read and write calls and the restore call are in `website/app.js`.
- `cw_side_tab_js_keyboard`: arrow keys, Home, End, Enter, Space, focus and selection markers are in `website/app.js`.
- `cw_side_tab_css_markers`: the tab rules, scrolling and theme variable use are in `website/styles.css`.

New checks were added to `scripts/website_theme_test.py`:

- `coding_sidebar_tab_colours_both_themes`: both theme blocks define the four tab colour variables and the tab rules use them.
- `coding_tabs` contrast group: tab text passes 4.5:1 contrast in both themes.

## Results

All checks were run on 2026-12-27 after the edits.

- `node --check website/app.js` and `node --check website/theme-boot.js`: PASS.
- `python scripts/coding_workspace_test.py`: PASS, 128/128 checks (includes the 8 new pass 112 checks).
- `python scripts/website_settings_v2_test.py`: PASS, 35/35 checks.
- `python scripts/website_settings_test.py`: PASS, 27/27 checks.
- `python scripts/website_theme_test.py`: PASS, 38/38 checks (includes the new tab colour check and the `coding_tabs` contrast group; light contrast minimum 4.84, dark contrast minimum 5.03).
- `python scripts/coding_chat_test.py`: PASS, 112/112 checks (page and script markers still hold).
- `python scripts/phase2_vault_check.py`: PASS.

The theme test also found four older hard-coded fallback colours and two undefined variable names in the `.scope-*` rules of `website/styles.css` (from pass 110b). Those were changed to the existing theme variables `--line`, `--vermilion`, `--danger` and `--muted` so the theme test passes. No tab rule uses a hard-coded colour.

No browser check or screenshot was taken in this pass.

## Files changed

- Edited: `website/index.html`, `website/app.js`, `website/styles.css`, `scripts/coding_workspace.py`, `scripts/coding_workspace_test.py`, `scripts/website_theme_test.py`, `Vault/60 Website/Coding Workspace.md`.
- New: `GamePlan/112-coding-sidebar-tabs.md`.
- Backup: `backups/slot1/2026-12-27/pass112/` (backup rotated out in pass 127).

## What the owner must try by hand

1. Restart the website service and open the 03 Coding tab in a project.
2. Check the right sidebar shows a short tab strip: Chat, History, Mission, Agents, Computer. Only one tab shows at a time.
3. On Chat, check the messages, input box, Model, Reasoning, Agent, Tools, token limit, FreeDive, Edit commands, Browser, Computer Use and Send controls work as before.
4. Open History: check search, Archived, project list, saved chats and Show older work and the list scrolls inside the tab.
5. Open Mission: check the goal box, Start, Pause, Stop, Resume and Clear finished are there and the steps list scrolls.
6. Open Agents: check the empty note shows when no agent runs; start a sub-agent and check the list shows in this tab.
7. Open Computer: press Browser and Computer Use in the composer; check the sidebar switches to Computer and the matching panel opens. Check Stop, Hide, Emergency stop, read-only and Save log still work.
8. Select History, refresh the page, and check History is still the selected tab. Select another tab and refresh again.
9. Put the focus on the selected tab in the tab strip. Use Left and Right arrows and check the tab changes; use Home and End; use Tab to reach the strip and Enter to select.
10. Switch between Light and Dark themes and check the tab strip colours are readable in both.
11. Drag the sidebar edge and check the wider width is kept after a reload; double-click the edge to reset to 420 px.
