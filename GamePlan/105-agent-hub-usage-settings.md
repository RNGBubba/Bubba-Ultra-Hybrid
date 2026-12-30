# Pass 105 — Agent Hub, token counter, Settings and local server presets

Date: 2026-12-27. Base commit before this pass: `06e0024`. This was the big usability pass for the local website: tab **10 Agents** (Agent Hub), one central **token counter** with a **Usage** view, and tab **11 Settings** that edits every config value and adds local server presets. All earlier behaviour was kept (composer row, history list, slash commands, FreeDive toggle, themes, both skins).

## Backup and safety

- Backup before edits: `python -B scripts/backup.py --label "..." --date 2026-12-27 --log logs/pass105-backup.txt` → PASS, slot 1 / 2026-12-27, 378 files, 19,266,651 bytes; total backups 243,138,849 bytes, under the 400 GB cap; main slot untouched.
- Stack left running on 8080/8084/8087/8088/8089. Only light tests: no model load, no GPU work, no fine-tune, no long Python. Full `finetune_bench_test.py` and `phase8_smoke.py` stay deferred because the live stack is up.
- No external services, stdlib Python only, loopback only, CSP `script-src 'self'`, no inline script or handler, `textContent` only, `website\data\` never served. Both themes use variables only; contrast minimum 4.84 light / 5.03 dark (theme test 35/35).

## A. Agent Hub (tab 10 Agents)

- New `scripts/agent_hub.py` and `config/agents.json`. Eight preset agents: Brain (Planner), Code (Coder), Reviewer (Code reviewer), QA (Quality checks), Critic (Critic), User Tester (User tester), Security (Security reviewer), Vulnerability Checker (Vulnerability checker). Each has its own `website\data\agents\<id>\agents.md` file and `website\data\agents\agents.json` store, a name, a role, a job description, a model pick (Auto, local models, endpoint models), a default reasoning tier (`medium` by default) and template text ready on first run.
- Tab 10 shows the agent list with a small "!" per template agent and a "!" badge on the tab while any agent is still on template text. Editing and saving one agent clears its mark only; the tab badge hides when all eight are edited. **Reset to template** restores the template text and the default model pick and tier.
- Editor form: name, role, job description, model pick, reasoning tier, `agents.md` text box with its relative path, **Save** and **Reset to template**. Validation refuses an unknown model or tier with a plain inline reason.
- Chat with one agent at a time on the tab; the call uses the agent's own model and reasoning tier (`high` = thinking on, 1536 tokens in the test).
- Sub-agent pickers: 02 Chat and 03 Coding composer rows gain an **Agent** pick list (None by default, then the eight agents). The pick is sent as `subagent` with chat, coding chat and mission start; `scripts/coding_mission.py` passes it to all planning, work and check model calls.
- Fallback: when the hub has no agents at all or the picked id is not found, the server uses the current model plus the built-in template and says which happened in the reply meta line (`The Agent Hub has no agents, so the current model and the built-in template were used.` / `Agent Hub pick '<id>' was not found, so the current model and the built-in template were used.`). Hub use says `used Agent Hub agent <name> with its own model and reasoning`.
- Routes: `GET /api/agents`, `POST /api/agents/save`, `POST /api/agents/reset`, `POST /api/agents/chat`. `data/agents` returns 404 through the site.

## B. Token counter and Usage

- New `scripts/token_counter.py` with one `TokenCounter` service. Row fields: source, model, agent, prompt tokens, completion tokens, total tokens, elapsed seconds, reported flag, short note, time stamp. Rows go to `website\data\usage\usage.jsonl`.
- Callers report to it: chat, coding chat, agents, sub-agents, tool calls, missions, benchmark runs, judge pass, fine-tune starts, and memory embed and rerank calls (`scripts/memory_service.py`, source `Tools`, agent `memory service`). Model replies with `usage` are stored as reported; calls without usage (tool calls, benchmark dry run, judge estimate, dry-run fine-tune) are marked estimated (`reported: false`) with the note `estimated: prompt characters divided by four`.
- Two groups that never mix: **WORK** = Chat, Agents, Sub-agents, Coding, Tools, Missions. **SEPARATE** = Benchmarks, Judge, Fine-Tuning. A record in the wrong group is refused with `ValueError`.
- Usage card in Settings > Usage: RAM used and limit, disk free, backup size and file count beside a Time window dropdown in the required order: 1 Day (default, on top), 7 Days, 14 Days, 30 Days, Total (bottom). One table per group with source, tokens, rows (estimated count), share bar, and model and agent breakdown under each source; footnote says estimated rows are marked `est.` and that prompt characters divided by four is one estimate. Rows filter by their time stamp for each window; a bad window returns 400 with a plain error.
- `GET /api/usage` and `GET /api/usage?window=1d|7d|14d|30d|total`. Endpoint API keys never appear in the usage file, website log or request log.

## C. Settings (tab 11) and local server presets

- New `scripts/website_settings.py`. Settings catalog reads every non-underscore leaf of every `config/*.json` except `serving-auth.json` and `llama-swap.runtime.yaml`: **533 settings in 13 sections** in the required order (General, Models, Endpoints, Chat, Coding, Agents, Tools, Memory, Missions, Benchmarks, Fine-Tune, Backups, Advanced). Sections are collapsible `<details>` and closed by default.
- Search box filters by label, key, file, help text and section, opening matches. Each row shows a plain-word explanation, config key, file, current value, Save, Reset this setting, and an inline reason when a value is refused (for example `host must be 127.0.0.1, because the site stays on this PC only`, `service.max_tokens must be a whole number of 1 or more`, `defaultAcceptanceMode must be one of: ask, ask_once, auto`). Defaults are snapshotted at `website\data\settings\defaults.json`.
- Export writes all settings to one JSON file (API keys are not exported). Import returns a dry-run preview first: rows are `change`, `same` or `error` with reason, old and new values, counts, and nothing is written until Apply. Apply writes only valid changes to the config files and calls `apply_config_change` on the live service where possible; a clean export/import round trip reports 0 changes.
- "Add a local server" presets: Ollama 11434, LM Studio 1234, llama.cpp 8080 (when 8080 is busy it says so and offers 8093; the test machine's live front door holds 8080), vLLM 8000 and a custom entry. Scan checks loopback ports and lists the model ids each answering server returns. Presets reuse the endpoint store from 04 Models: any local server is just another source and gets chat, coding, memory, graph, J-Space, tools and themes. No key is needed for a local server, and a key is never logged. The LM Studio preset id is `lm-studio` with the label `LM Studio · 1234` so the public page does not carry the private folder string checked by `freedive_test`.
- Routes: `GET /api/settings`, `GET /api/settings/export`, `POST /api/settings/save`, `POST /api/settings/reset`, `POST /api/settings/import`, `POST /api/settings/scan`, `POST /api/settings/presets/add`.

## Fixes found while checking

- `status_cache_s` is a float (`2.0`) and `context_presets` is a list of integers; validation wrongly treated both as whole numbers, so a clean export/import showed two false errors. Both now validate by their real type.
- Settings help text fell back to a generic sentence for 504 rows. Added context-aware plain-word help for common keys and a typed fallback; no row says "Value for ..." any more.
- The LM Studio preset id had the private folder string in `index.html`; renamed to `lm-studio` (label unchanged), fixing `freedive_test` check 11.
- Tab panels for Agents and Settings were placed after Models in the DOM; moved after Benchmarks so DOM order, eyebrow numbers and tab order are 01 to 11.
- `scripts/launcher_check.py` extended to 11 tabs and its `live_website_data_untouched` check now snapshots the real `website\data` tree before and after instead of assuming an empty folder.
- `scripts/coding_workspace_test.py` tab checks updated from 9 to 11 tabs (01 to 11).
- Old `GamePlan/13-fix-pass4-a-code-tests.md` line reference for `health_payload_ok` moved from line 415 to 418 after `website_service.py` changed.
- During an intermediate cleanup a test command removed the pre-existing `website\data` folder; it was restored from `backups\slot1\2026-12-27\website\data` before continuing, and the usage test now writes its project under `tmp/`.

## Check numbers (all real, from this pass)

| Suite | Result | Log |
| --- | --- | --- |
| `scripts/website_agents_test.py` (new) | 22/22 PASS | `logs\pass105-website-agents-test.txt`, `.json` |
| `scripts/website_usage_test.py` (new) | 28/28 PASS | `logs\pass105-website-usage-test.txt`, `.json` |
| `scripts/website_settings_test.py` (new) | 27/27 PASS | `logs\pass105-website-settings-test.txt`, `.json` |
| `scripts/coding_chat_test.py` | 112/112 PASS | `logs\pass105-coding-chat.txt` |
| `scripts/coding_workspace_test.py` | 119/119 PASS | `logs\pass105-coding-workspace.txt` |
| `scripts/coding_mission_test.py` | 46/46 PASS | `logs\pass105-coding-mission.txt` |
| `scripts/website_theme_test.py` | 35/35 PASS (min contrast 4.84 light / 5.03 dark) | `logs\pass105-theme.txt` |
| `scripts/website_commands_test.py` | 46/46 PASS | `logs\pass105-commands.txt` |
| `scripts/website_history_test.py` | 44/44 PASS | `logs\pass105-history.txt` |
| `scripts/freedive_test.py` | 14/14 PASS | `logs\pass105-freedive.txt` |
| `scripts/phase8_logic_check.py` | PASS (22 True checks) | `logs\pass105-phase8-logic.txt` |
| `scripts/phase9_service_guard_test.py` | PASS (194 True checks) | `logs\pass105-guard.txt` |
| `scripts/phase2_vault_check.py` | PASS | run output and `logs\phase2-vault-check.json` |
| `scripts/launcher_check.py` | 27/27 PASS | `logs\pass105-launcher-check.txt` |
| `py_compile` affected scripts | PASS | `logs\pass105-pycompile.txt` |
| `node --check website\app.js` | PASS | `logs\pass105-node-check.txt` |

The new suites prove: eight agents exist with files, a model and a tier each; the template badge clears on edit and Reset restores the template; agent chat uses its own model and tier; a missing hub or pick falls back with the right meta line; rows are written for chat, coding, a tool call, an agent, a real mission run, a benchmark dry run and an estimated source; memory embed and rerank report to Tools; WORK and SEPARATE never mix; each dropdown window returns the right rows; keys are never written to logs; settings list, search, save, refused value with reason, reset one setting, export/import round trip with dry-run preview; local preset list and scan with a fake server on 11434 and llama.cpp 8080 busy offering 8093.

## Browser QA (temp copy, 28 screenshots, all viewed)

Runner and script: `tmp/qa105_run.py` and `tmp/qa105_cdp.js` (temporary; removed after the pass). Headless Brave via CDP on a temp copy of the site and a temp config folder, fake local model server on 11434, seeded usage rows. Shots at 1920x1080 and 1366x768 in light and dark, 7 per skin and size, in `logs\qa\`: `pass105-agents-<size>-<theme>.png` (tab badge "!", eight rows with "!"), `pass105-agents-file-<size>-<theme>.png` (Code agent with `agents/code/agents.md` open), `pass105-agents-cleared-<size>-<theme>.png` (badge gone after editing all eight), `pass105-settings-refused-<size>-<theme>.png` (General open, refused host value with inline reason), `pass105-usage-1d-<size>-<theme>.png` and `pass105-usage-total-<size>-<theme>.png` (dropdown on 1 Day and Total, both group tables), `pass105-presets-scan-<size>-<theme>.png` (Ollama answering with model ids, LM Studio and vLLM no answer, llama.cpp busy with 8093 offer). Result JSON: `logs\qa\pass105-qa-result.json`; run log: `logs\pass105-qa-run.txt`. All 28 viewed; 0 horizontal overflow; dark and light consistent; issues found and fixed along the way (QA config folder copy to show all 13 sections, theme switch before page load, longer wait for scan, plain-word help text).

## Files changed

- New: `scripts/token_counter.py`, `scripts/agent_hub.py`, `scripts/website_settings.py`, `config/agents.json`, `scripts/website_agents_test.py`, `scripts/website_usage_test.py`, `scripts/website_settings_test.py`.
- Edited: `scripts/website_service.py`, `scripts/coding_mission.py`, `scripts/memory_service.py`, `scripts/launcher_check.py`, `scripts/phase8_logic_check.py`, `scripts/coding_workspace_test.py`, `website/index.html`, `website/app.js`, `website/styles.css`, `GamePlan/README.md`, `GamePlan/13-fix-pass4-a-code-tests.md`, `vault/Index.md`, `vault/90 Reference/Terms/Words List.md`, `vault/60 Website/Trainer Website.md`, `vault/60 Website/Coding Workspace.md`.
- New vault notes: `vault/60 Website/Agent Hub.md`, `vault/60 Website/Token Usage Counter.md`.
- New report: `GamePlan/105-agent-hub-usage-settings.md` (this file).
- New data on first real run: `website\data\agents\`, `website\data\usage\usage.jsonl`, `website\data\settings\defaults.json` (created when the live site starts; no test writes the real data folder).

## What the owner must do

1. Restart the website service so it loads the new code and routes: run `Stop-Bubba.cmd`, then `Start-Bubba.cmd` (or restart only the website child through the launcher). The other services on 8084/8087/8088 can stay up; restart memory on 8084 as well if you want its embed and rerank calls counted from the first call.
2. Open `http://127.0.0.1:8089/#agents`: the eight agents are ready on template text; edit any agent's file and press Save; the "!" clears for that agent.
3. Open `http://127.0.0.1:8089/#settings`: open a section, try a refused value, try Export and Import preview, and press Scan loopback ports. Add a local server only if you have one running; no key is needed.
4. Optional live check: chat with an agent and open Settings > Usage to see the first real rows; mission and memory rows are marked estimated when the server gives no usage block.
5. Nothing was pushed. Commit is local only. The full `finetune_bench_test.py` and `phase8_smoke.py` remain deferred while the stack is up.
