# Pass 105b — Reasoning levels per model, token limits, concurrency and the FreeDive orchestrator

Date: 2026-12-27. Base commit before this pass: `e349515`. This pass makes reasoning levels come from each model, adds the optional token limit catch with saved resume state, adds max concurrent agents with a resource guard and an Agent run panel, and turns FreeDive into an orchestrator when its toggle is on.

## Backup, safety and data integrity

- Backup before edits: `python -B scripts/backup.py --label "pass105b before edits" --date 2026-12-27 --log logs/pass105b-backup.txt` → PASS, slot 1 / 2026-12-27, 395 files, 19,799,399 bytes; backups total 243,671,902 bytes (under the 400 GB cap); main slot untouched.
- Stack left running on 8080/8084/8087/8088/8089/8090. Only light tests: no model load, no GPU work, no fine-tune, no long Python. Full `finetune_bench_test.py` and `phase8_smoke.py` stay deferred.
- Real data after pass 105 cleanup: `website\data` has **16 files**, identical to `backups\slot1\2026-12-27\website\data` (`diff -rq` exit 0). Chat files **0**, votes **0**, coding files **0** in both live data and the backup. The 16 files are benchmark records, 8 command markdown files and `freedive\state.json`.
- Data guard: new check `no_suite_deletes_real_website_data` in `scripts/website_reasoning_test.py` hashes real `website\data` before and after the suite and scans all `scripts/*test*.py` for any delete of the real data folder. `website_limits_test.py` and `website_concurrency_test.py` also hash real data before and after. Every suite uses a temp data folder under `tmp\`.
- No external services, stdlib Python only, loopback only, CSP `script-src 'self'`, no inline script or handler, `textContent` only, `website\data\` never served. Both themes use CSS variables only; theme test 35/35 (min contrast 4.84 light / 5.03 dark).

## A. Reasoning levels per model

- New `scripts/model_reasoning.py` resolves the real levels for one model:
  - Local model: `config/coding.json` (`modelReasoning` per model or default), then `config/model-cards.json`, then llama-swap `/v1/models` reasoning metadata (`reasoning_levels` or a `reasoning` object with levels, top and supports_extra).
  - chat-completions compatible endpoint: asks `GET <base>/models` (or `/v1/models`) and reads documented reasoning metadata. If the source does not say, a plain list (`plainEndpointLevels`, default low/medium/high/ultra) is shown and the response is marked `declared: false` with a plain note.
- Only real levels are shown. Each level has a plain hint from `reasoningHints` plus built-in hints. The composer row in 02 Chat and 03 Coding and the Agents picker refresh from `GET /api/reasoning?model=...`; no fixed list remains in the page.
- **Bubba** is the top option only when the model's true highest level can be pushed further (`supports_extra`). On Bubba the model runs at its own highest real level (for the shipped local models, `ultra`) and our extras run on top: agent loop, self-check, review pass, sub-agents, widest memory and graph. The reply carries `reasoning_true_top`, `reasoning_extras` and `reasoning_note`, for example `Model true top reasoning level: ultra. Bubba extras ran on top: agent loop, self-check, review pass, sub-agents, widest memory and graph.`
- A source that cannot take extras runs at its highest real level and says so plainly: `Bubba extras cannot run on this source, so the model ran at its highest real level (<top>).`
- A refused level is rejected with HTTP 400 and a reason naming the model and the levels it offers. Saving an agent with an unreal level for its model is refused the same way.
- Ships with `config/model-cards.json` and reasoning entries in `config/coding.json`. Routes: `GET /api/reasoning?model=<pick>`.

## B. Token limit catch and saved resume

- New `scripts/token_limits.py`. A token limit is optional per chat, per agent and per mission; empty means off. Limits live in `website\data\usage\limits.json` under keys `chat:<chat id>`, `agent:<agent id>` and `mission:<project id>`.
- The catch is active only when a limit is set. With no limit there is no pause and no cap. With a limit, each model call is capped to the remaining tokens; when usage reaches the limit the turn pauses before another call and never spends past the limit without the user's answer.
- Pause response carries `limit`, `used`, `prompt_tokens`, `completion_tokens`, `remaining`, numbers in a plain message (`Token limit reached: used 60 of 50 tokens ...`), and four choices: **Continue**, **Switch to another model**, **Use Bubba to continue**, **Save current state until I resume**.
- `POST /api/limits/action`:
  - `continue`: raises the limit (by `raise_by` or to `new_limit`) and the next send carries on.
  - `switch_model`: validates the model pick and returns it.
  - `use_bubba`: returns Bubba with its true top level, or refuses when the source cannot take extras.
  - `save_state`: writes goal, everything done, what was in progress, what was next and the to-do list to `website\data\usage\resume_state.json` (per tab/chat plus a latest key).
- A later message `continue` or `resume` pops the saved state on any model, even after a restart, and names what it resumed in the reply meta line and in the prompt (`Resumed saved work. Goal: ... Done: ... In progress: ... Next: ... To-do: ...`). The saved state is consumed once.
- Page: Token limit fields in 02 Chat, 03 Coding chat, mission panel and Agents editor; pause cards `#chat-limit-pause` and `#cw-limit-pause` show the numbers and four buttons. Routes: `GET /api/limits`, `POST /api/limits` (`scope`, `id`, `token_limit`), `POST /api/limits/action`.

## C. Max concurrent agents and resource guard

- New `scripts/agent_concurrency.py` and `config/concurrency.json`, editable in tab 11 Settings:
  - `defaults.local` 2, `defaults.endpoint` **32** (chat-completions compatible sources are not on this PC), `defaults.bubba` 1.
  - `perAgent.<agent id>` override per agent, also saved from the Agents editor (`max_concurrent` field; empty removes the override).
  - `resources.vramPct` 90, `resources.gpuUtilPct` 90, `resources.systemRamPct` 80 and `queueWhenBusy` true; `pollS` 0.05.
- Before each new local or Bubba agent, the manager probes GPU VRAM in use, GPU utilisation and system RAM. At a threshold the new agent is queued instead of started; status says `Agents are waiting for resources.` with the threshold reason (for example `GPU VRAM in use is 95% (threshold 90%)`). Endpoint agents do not probe this PC.
- Max concurrent slots per source and per agent also queue extra agents. When resources free or a slot opens, the monitor starts queued agents; none is lost. Stop removes one or all tasks cleanly. A queued agent never holds the shared model-load lock, so it cannot deadlock a running agent; the existing shared model-load lock in `scripts/benchmark_service.py` stays in use.
- UI: compact **Agent run** panel in 02 Chat and 03 Coding (`#chat-agent-run`, `#cw-agent-run`) polls `GET /api/concurrency` every 1.5 s, lists running and queued agents with model, state and reason, has Stop per row and Stop all, and stays hidden when nothing is running. Routes: `GET /api/concurrency`, `POST /api/concurrency/stop`.

## D. FreeDive as orchestrator

- New `scripts/freedive_orchestrator.py`. With the FreeDive toggle on and consent given, `POST /api/freedive/orchestrate` takes a goal, splits it into steps (injectable planner helper for tests; plain sentence splitting otherwise), and delegates each step to an Agent Hub agent or a FreeDive tool.
- Each delegated step returns a small row: agent, model, what it did, status and token count. The chat renders these as compact rows (`appendDelegationRows`). Approval modes, token rows, Stop now and Esc-twice stop stay the same. A running delegation shares the stop event and calls the bridge stop, so it stops cleanly with the others.
- With the toggle off, `GET /api/freedive/orchestrator` reports unavailable and `POST /api/freedive/orchestrate` refuses with: `FreeDive orchestrator is unavailable while FreeDive is off. Turn on the FreeDive toggle and give consent first.`
- Buttons: `#chat-orchestrate`, `#cw-orchestrate` beside the composer; enabled by FreeDive state.

## Checks (all real, from this pass)

| Suite | Result | Log |
| --- | --- | --- |
| `scripts/website_reasoning_test.py` (new) | **13/13 PASS** | `logs\pass105b-website-reasoning-test.txt` / `.json` |
| `scripts/website_limits_test.py` (new) | **14/14 PASS** | `logs\pass105b-website-limits-test.txt` / `.json` |
| `scripts/website_concurrency_test.py` (new) | **16/16 PASS** | `logs\pass105b-website-concurrency-test.txt` / `.json` |
| `scripts/coding_chat_test.py` | **112/112 PASS** | `logs\pass105b-coding_chat_test.txt` |
| `scripts/coding_workspace_test.py` | **119/119 PASS** | `logs\pass105b-coding_workspace_test.txt` |
| `scripts/coding_mission_test.py` | **46/46 PASS** | `logs\pass105b-coding_mission_test.txt` |
| `scripts/website_theme_test.py` | **35/35 PASS** | `logs\pass105b-website_theme_test.txt` |
| `scripts/website_commands_test.py` | **46/46 PASS** | `logs\pass105b-website_commands_test.txt` |
| `scripts/website_history_test.py` | **44/44 PASS** | `logs\pass105b-website_history_test.txt` |
| `scripts/website_agents_test.py` | **22/22 PASS** | `logs\pass105b-website_agents_test.txt` |
| `scripts/website_usage_test.py` | **28/28 PASS** | `logs\pass105b-website_usage_test.txt` |
| `scripts/website_settings_test.py` | **27/27 PASS** | `logs\pass105b-website_settings_test.txt` |
| `scripts/freedive_test.py` | **14/14 PASS** | `logs\pass105b-freedive_test.txt` |
| `scripts/freedive_runtime_test.py` | **8/8 PASS** | `logs\pass105b-freedive_runtime_test.txt` |
| `scripts/phase8_logic_check.py` | **PASS** (22 True checks) | `logs\pass105b-phase8_logic_check.txt` |
| `scripts/phase9_service_guard_test.py` | **PASS** (194 True checks) | `logs\pass105b-phase9_service_guard_test.txt` |
| `scripts/phase2_vault_check.py` | **PASS** | `logs\pass105b-phase2_vault_check.txt`, `logs\phase2-vault-check.json` |
| `scripts/launcher_check.py` | **27/27 PASS** | `logs\pass105b-launcher_check.txt` |
| `py_compile` affected scripts | **PASS** | run output this pass |
| `node --check website\app.js` | **PASS** | run output this pass |

The new suites prove: only a model's real levels are shown and never invented; endpoints with metadata show their real levels and endpoints without metadata get a plain list; Bubba appears only when the model supports extras and the meta line names the true top level and extras; a source without extras falls back and says so; refused levels are rejected with a reason for chat and agent save; a set limit pauses at the limit with four choices and numbers and no call past it; no limit means no pause; Continue raises the limit; Save writes goal, done, in progress, next and to-do; a fresh service (restart) resumes on `continue` and names what it resumed once; limits save per agent and per mission and clear when empty; source defaults and per-agent overrides; all thresholds and queue behaviour save and validate; a resource threshold queues an agent and none is lost; max slots queue extra work and Stop removes a queued agent cleanly; the shared model-load lock remains; the orchestrator is unavailable when FreeDive is off, splits a goal into steps with a fake helper, shows rows and stops cleanly; the Agent run panel markers show and hide correctly; real website data is untouched.

## Browser QA (temp copy, 24 screenshots, all viewed)

Runner and script were temporary under `tmp\qa105b\` (removed after the pass): real website service on temp port 18189, fake model server on temp port 18180, temp copy of config and data, fake resource probe at 95% VRAM to hold a queued agent, headless Brave via CDP. No live stack port called, no GPU or model work, no real data touched. Screenshots in `logs\qa\`:

- `pass105b-<size>-<theme>-reasoning-bubba.png`: `bubba-4b` list with Auto, Low, Medium, High, Ultra and Bubba with plain hints.
- `pass105b-<size>-<theme>-reasoning-no-bubba.png`: `bubba-4b-coding` limited to Low and Medium, no Bubba and no invented levels.
- `pass105b-<size>-<theme>-limit-pause.png`: pause card with `Token limit reached: used 60 of 50 tokens (prompt 30, completion 30)`, the numbers line and four choices.
- `pass105b-<size>-<theme>-agent-run-queued.png`: Agent run panel with a queued Code agent, model, state and threshold reason, Stop and Stop all, and `Agents are waiting for resources.`
- `pass105b-<size>-<theme>-settings-concurrency.png`: Settings Agents section with local 1, endpoint 32, Bubba 1 and per-agent override rows.
- `pass105b-<size>-<theme>-settings-thresholds.png`: queue behaviour and GPU utilisation, system RAM and GPU VRAM thresholds with Save and Reset.

Sizes and skins: 1920x1080 and 1366x768, light and dark (6 shots each, 24 total). Run log: `logs\qa\pass105b-qa-run.txt`. Fixes made from the screenshots: reasoning select width raised so selected hint text is readable (`#chat-reasoning`, `#agents-reasoning`); Agent run note falls back to the waiting sentence if server text is absent; QA script fixed to reload after theme change and scroll the settings rows into view.

## Files changed

- New: `scripts/model_reasoning.py`, `scripts/token_limits.py`, `scripts/agent_concurrency.py`, `scripts/freedive_orchestrator.py`, `config/concurrency.json`, `config/model-cards.json`, `scripts/website_reasoning_test.py`, `scripts/website_limits_test.py`, `scripts/website_concurrency_test.py`.
- Edited: `scripts/website_service.py`, `scripts/website_settings.py`, `scripts/coding_chat_test.py`, `scripts/website_commands_test.py`, `scripts/website_agents_test.py`, `config/coding.json`, `config/freedive.json`, `website/index.html`, `website/app.js`, `website/styles.css`, `GamePlan/README.md`, `GamePlan/13-fix-pass4-a-code-tests.md`.
- New vault notes: `vault\60 Website\Model Reasoning Levels.md`, `vault\60 Website\Token Limits and Resume.md`, `vault\60 Website\Agent Concurrency and Resource Guard.md`.
- Updated vault notes: `vault\60 Website\Agent Hub.md`, `vault\60 Website\Token Usage Counter.md`, `vault\60 Website\FreeDive Computer Use.md`, `vault\60 Website\Trainer Website.md`, `vault\90 Reference\Terms\Words List.md`, `vault\Index.md`.
- New report: `GamePlan\105b-reasoning-limits-concurrency.md` (this file).
- New data on first real run: `website\data\usage\limits.json` and `resume_state.json` when limits are used (created in temp only by tests; no test writes real data).

## What the owner must do

1. Restart the website service so it loads the new code and routes: run `Stop-Bubba.cmd`, then `Start-Bubba.cmd` (or restart only the website child through the launcher). llama-swap, memory, J-Space, graph and FreeDive services can stay as they are.
2. Open `http://127.0.0.1:8089/#chat`, pick a model and check the Reasoning list: real levels plus Bubba where the model allows extras. Try an endpoint on 04 Models to see either its reported levels or the plain list note.
3. Optional limit check: type a small number in Token limit, send a message, and try Continue, Switch model, Use Bubba and Save current state; send `continue` later to resume.
4. Check Settings > Agents for max concurrent defaults, per-agent override, the three resource thresholds and queue behaviour; start two agents to see the Agent run panel.
5. Turn FreeDive on with consent and use the Orchestrate button beside the composer to see delegated rows; turn it off to see the unavailable message.
6. Nothing was pushed. Commit is local only. The full `finetune_bench_test.py` and `phase8_smoke.py` remain deferred while the stack is up.
