# Pass 111 — One Settings home, uploadable themes and agent roles

Date: 2026-12-27. Start HEAD: `0de5883` (pass 110). Light checks only: no GPU, no stack start, no real model calls, no internet calls. Tests ran in temp folders under `tmp/` and removed them at the end. Real `config/*.json` and real `website/data` were not changed (the new suite compares both before and after). Commit is local only as `MrBubba <mrbubba@localhost>`, nothing pushed.

The research note `research/chat-ui-patterns-2026.md` was not present in this checkout (searched the whole tree: no such file), so this pass followed the existing GamePlan reports `105-agent-hub-usage-settings.md`, `107-skills.md`, `109-browser.md`, `110-computer-use-extras.md` and `101-themes-and-dark-mode.md`.

## 1. Top bar and Settings home

- The top bar now has five tabs only, in order: **01 Chat**, **02 Coding**, **03 Models**, **04 Agents** and **05 Settings**. Overview stays as the landing panel (brand link and `#overview`), with no tab in the bar.
- **Folders**, **Fine-tuner** and **Benchmarks** moved into Settings as their own collapsible sections in that order after the 13 config sections. Services and Graph moved there as sections too, so no existing page was lost. Each moved page keeps its original controls and element ids (`folders-list`, `ft-form`, `bm-summary`, ...) and every route under `/api/paths`, `/api/finetune/*`, `/api/benchmarks/*`, `/api/services`, `/api/graph`.
- Old links `#folders`, `#finetune`, `#benchmarks`, `#services` and `#graph` go straight to the matching Settings section (`LEGACY_PAGES`, `openSettingsPage` in `website/app.js`). The Settings search box also filters the moved page sections.
- The panel eyebrows were renumbered to the five tabs; moved page eyebrows keep plain page labels inside Settings.

## 2. Settings covers the whole local PC

- The settings catalog still reads every non-underscore leaf of every `config/*.json` file except `serving-auth.json` and `llama-swap.runtime.yaml`: **605 rows in 13 collapsible config sections** at this pass.
- Each row has a plain-word help line, its config key, file, current value, Save and **Reset to default** with an inline refusal reason.
- Controls are typed: a **switch** for true/false, a **number box** with the safe range (`min`/`max`/`step` from the server catalog; over 60 named ranges plus safe type defaults), a **select** for fixed choices, **rows with Add item and Remove** for lists (text, whole number or number items), a JSON box for objects and text boxes for text. Blank list items are added by the user and refused on save with a plain reason.
- Server validation now returns a range sentence (`... must be between A and B`) after the existing type checks, so older plain reasons stay the same. Keys whose own name holds a dot (for example `drafter.json::models.bubba-0.8b.port`) now resolve and save back correctly (`_resolve_key_parts`).
- Coverage in the Settings page: Usage card, **Appearance and themes** card, General, Models (chat models, auto roles, **reasoning levels**), Endpoints and local server presets, Chat (prompts, token limits), Coding, Agents (concurrency and resource guards), Tools (prompts, tool order, J-Space and graph keys), Memory, Missions, **Benchmarks** and judge settings, **Fine-Tune**, Backups, Advanced (browser, computer use limits, FreeDive, skills, MCP), Skills card, MCP card, and the moved **Folders**, **Fine-tuner** and **Benchmarks** pages. Every save writes the same config file the code already reads.

## 3. Uploadable themes

- New `scripts/theme_store.py` with `ThemeStore` under `website/data/themes/themes.json`. Built-in System, Light and Dark stay in the page and cannot be overwritten, renamed or deleted.
- A theme file is a small JSON object: `name`, optional `base` (`light` or `dark`), `colors` (named slots such as `paper`, `sheet`, `field`, `ink`, `inkSurface`, `onInk`, `muted`, `accent`, `onAccent`, `pine`, `danger`, `line`, `codeBg`, `codeFg`), and optional `styles` (`radius` 0-24, `borderWidth` 0-4, `headingFont` serif/sans/mono).
- Validation refuses bad JSON, unknown keys or slots, non-hex colours, link or script text in any value, HTML in the name, and out-of-range style values, each with a plain reason. No theme can carry scripts, links, remote fonts or images; the page CSP is unchanged (`script-src 'self'`).
- Settings > Appearance: choose a file, preview it on the page (sample card with the theme slots, nothing saved yet), then **Save theme**. The saved theme is activated, listed with Activate, Rename and Delete, and added to the top bar theme list beside System, Light and Dark. Activating stores the chosen theme and a local copy in browser storage; `website/theme-boot.js` applies the cached colours and styles before first paint on every page, and `website/styles.css` uses `--theme-radius`, `--theme-border` and `--theme-heading` for the style slots.
- Routes: `GET /api/themes`, `POST /api/themes/preview`, `POST /api/themes/save`, `POST /api/themes/rename`, `POST /api/themes/delete`. All are listed in `/docs`.

## 4. Agent roles and templates

- `scripts/agent_hub.py` now holds 14 role presets in the requested order: Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker, Researcher, Planner, Docs Writer, Data Analyst, Designer, Debugger.
- Each preset template describes only the role: **Job**, **What to check**, **What not to do**, **How to report**, **When to hand back**. No template names BubbaAI, this project, a person, a path or a product; the same preset fits an unrelated project by any user.
- Every template, preset or typed custom role, ends with the general section **Working with memory, J-Space, the graph and extras**: when to look in memory, when a live check wins over a memory row, when to use J-Space and the graph, when to use skills, tools, browser and tool servers, when to call a sub-agent, and never copying secrets into a reply. Existing agent files receive this section once on the next start.
- Agent Hub editor has a **Role** input with the preset list and free typing. Picking a preset fills `agents.md` with that role template; typing your own role keeps the typed role. Save stores the role, and editing model, tier or text keeps the role-template text unless the user changes it. The role shows in the agent list row, the panel heading (`Role: ...`) and the sub-agent pickers. Reset to template restores the agent's default role and template.
- Routes unchanged (`GET /api/agents` also returns `role_presets` and `role_names`; `POST /api/agents/save` accepts `role`).

## 5. Tests

New `scripts/website_settings_v2_test.py`: **35/35 PASS** (logs `logs/pass111-website-settings-v2-test.txt`, `.json`). It checks: five top bar tabs; Folders, Fine-tuner and Benchmarks inside Settings in order with controls kept; old links route to Settings sections; every config key in the page model with typed controls; all 605 settings save back; bad values refused with a message; Reset to default; theme preview/save/rename/delete; bad theme files rejected (scripts, links, HTML, unknown slots, bad JSON); built-ins protected; theme applies before paint (Node run of the real boot script); all 14 role presets present and fill templates; typed role kept; edit keeps role text; role text has no product, project, person or path names; every built-in agent.md has the memory/J-Space/graph/extras section; Reset restores role and section; CSP and no inline script; real website data and config unchanged.

| Suite | Result |
| --- | --- |
| `scripts/website_settings_v2_test.py` (new) | 35/35 PASS |
| `scripts/website_settings_test.py` | 27/27 PASS |
| `scripts/website_theme_test.py` | 35/35 PASS (min contrast 4.84 light / 5.03 dark) |
| `scripts/website_agents_test.py` | 22/22 PASS |
| `scripts/coding_chat_test.py` | 112/112 PASS |
| `scripts/coding_workspace_test.py` | 120/120 PASS (tabs updated to 5, moved page checks) |
| `scripts/coding_mission_test.py` | 46/46 PASS |
| `scripts/website_commands_test.py` | 46/46 PASS |
| `scripts/website_history_test.py` | 44/44 PASS |
| `scripts/website_usage_test.py` | 28/28 PASS |
| `scripts/website_reasoning_test.py` | 13/13 PASS |
| `scripts/website_limits_test.py` | 14/14 PASS |
| `scripts/website_concurrency_test.py` | 16/16 PASS |
| `scripts/website_mcp_test.py` | 27/27 PASS |
| `scripts/website_skills_test.py` | 22/22 PASS |
| `scripts/website_data_check_test.py` | 6/6 PASS |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `scripts/launcher_check.py` | 27/27 PASS (tab check updated to the five-tab bar and moved pages) |
| `scripts/phase9_config_validate_test.py` | PASS |
| `scripts/phase9_service_guard_test.py` | PASS (line reference updated to `website_service.py:432`) |
| `scripts/phase2_vault_check.py` | PASS (wikilinks, README line count, GamePlan README 80 lines) |
| `py_compile` affected scripts, `node --check website/app.js website/theme-boot.js` | PASS |

Not run: no model load, no GPU work, no stack start, no real model call, no internet call, no browser QA screenshots this pass. Full `finetune_bench_test.py` and `phase8_smoke.py` stay deferred while the stack is up.

## 6. Files changed

- New: `scripts/theme_store.py`, `scripts/website_settings_v2_test.py`, `GamePlan/111-settings-themes-agent-roles.md`, `vault/60 Website/Settings.md`, `vault/60 Website/Themes.md`.
- Edited: `scripts/agent_hub.py`, `scripts/website_service.py`, `scripts/website_settings.py`, `website/index.html`, `website/app.js`, `website/styles.css`, `website/theme-boot.js`, `scripts/website_settings_test.py`, `scripts/website_theme_test.py`, `scripts/website_agents_test.py`, `scripts/coding_workspace_test.py`, `scripts/launcher_check.py`, `GamePlan/13-fix-pass4-a-code-tests.md`, `GamePlan/README.md`, `README.md`, `vault/60 Website/Agent Hub.md`, `vault/60 Website/Trainer Website.md`, `vault/90 Reference/Terms/Words List.md`, `vault/Index.md`.

## 7. What the owner must try by hand

1. Restart the website service (`Stop-Bubba.cmd`, then `Start-Bubba.cmd`, or only the website child) so it loads the new routes and page.
2. Check the top bar: Chat, Coding, Models, Agents and Settings only. Open Settings and check Folders, Fine-tuner and Benchmarks sections in that order; open an old link (`#folders`, `#finetune`, `#benchmarks`) and confirm it lands on the matching Settings section.
3. In Settings, try a switch, a number box with a bad value, a list row add/remove and Reset to default on one row in light and dark.
4. Settings > Appearance: upload a small theme JSON (for example `{"name":"Desk","colors":{"paper":"#f4efe0","ink":"#1c1b15","accent":"#b83b17"},"styles":{"radius":6}}`), preview it, save it, check it appears in the top bar and applies on another tab, rename it, activate a built-in, then delete it. Try a file with a link or script and check the clear refusal.
5. Agents: pick Reviewer on one agent and check the template fills `agents.md`; type your own role and save; check the role shows in the list and panel; reset it; pick an agent in Chat as a sub-agent.
6. Nothing was pushed. Commit is local only.
