# Pass 107 — Safe website data check, then Skills

Date: 2026-12-27. Start HEAD: `e32a18f` (pass 106a). Light checks only: no GPU, no stack start, no real model calls, real `website/data` never written. Commit is local only as MrBubba, nothing pushed.

## Part A — Website data check is safe

### What was wrong
- Pass 105b added a guard check in `scripts/website_reasoning_test.py` that hashed real `website/data` and scanned `rmtree` lines. That guard was not enough: four suites still created test project folders under the real `website/data/coding/test-projects` and deleted them in cleanup:
  - `scripts/coding_chat_test.py`
  - `scripts/coding_workspace_test.py`
  - `scripts/website_commands_test.py`
  - `scripts/website_history_test.py`
  Their `PARENT` folders lived inside real `website/data` and cleanup removed `PARENT` and tried to remove `website/data/coding/test-projects` and `website/data/coding` when empty.
- `scripts/phase9_config_validate_test.py` check `service_has_no_prompts_or_test_words` failed because the `coding_system` prompt text "You are Bubba, ..." was still hard-coded in `scripts/website_service.py` while the other prompts had moved to `config/website-prompts.json`.

### What changed
- All four suites now use `TEST_PROJECTS = TEST_DIR / "test-projects"`, under the per-run temp folder in `tmp/`. They no longer create or delete anything under real `website/data`.
- New `scripts/website_data_check.py`: read-only report script and reusable module.
  - `snapshot(base)` records every file's name, size and SHA-256; `diff_snapshots` reports added, removed and changed files; `snapshot_hash` is one value for the whole folder.
  - `counts(base)` reports real counts: chats, votes, coding projects and coding chats, commands, agents and usage rows, plus a total.
  - `scan_test_sources(root)` scans `scripts/*test*.py` for any code that can write or delete inside real `website/data`.
  - CLI: `python scripts/website_data_check.py [--json] [--dir DIR]`.
- New `scripts/website_data_check_test.py` (6 checks): temp copy with sample data reports the exact non-zero counts; read-only report keeps the snapshot; a simulated cleanup that removes chat and vote files is detected as a snapshot removal with counts dropping to zero; real report is not missing; no test source writes real data; real data hash is the same before and after.
- `scripts/website_reasoning_test.py` guard now uses `website_data_check.scan_test_sources` and keeps the old `rmtree` scan.
- Coding prompt moved to `config/website-prompts.json` field `coding_system`; new `load_coding_prompt()` in `scripts/website_service.py`; `CODING_SYSTEM_PROMPT` removed from source. The config check now passes honestly (no word list weakened).

### Real website/data state now (read-only check)
- Folder: `E:\Bubba\website\data` — **16 files, 586,834 bytes**.
- Counts: chats 0, votes 0, coding projects 0, coding chats 0, commands 8, agents 0, usage rows 0.
- Snapshot hash: `8933e1c576b02cda161d7de9719e7e6faa89e18f8ea63065af2b0f297ddf8f2d`.
- Same 16 files as before this pass (benchmark records, 8 command markdown files, `freedive/state.json`), matching `backups/slot1`. Nothing was restored.

## Part B — Skills

### Store and format
- New `scripts/skills_store.py`. A skill is a Markdown file at `website/data/skills/<id>/SKILL.md` (or a single `website/data/skills/<id>.md`, or a folder set by `skills.dir` in `config/website.json`). Front matter holds `name`, `description`, `keywords`, `enabled`, `builtin`; the body is the instruction pack.
- Six built-in starter skills ship and are seeded on first run: **Memory Use**, **Coding**, **Agentic Workflow**, **Sub-agents**, **Reasoning**, **Tool Use**. Each has a real, short instruction pack. Users can add, edit, disable and delete their own; built-ins can be edited, disabled, reset to the shipped pack, and cannot be deleted.
- Config: `config/website.json` `skills.dir` (empty means `data_dir/skills`) and `skills.max_attach` (default **3**).
- Matching: explicit manual picks (`skills: [id, ...]`) attach first, then the message is matched against skill names, descriptions and keywords; only enabled skills attach; skipped ids report not found, disabled or cap. The total is capped at `max_attach`. Disabled skills never attach.
- Attach: the skill instructions are appended to the system prompt as `Skills attached for this message: ## Skill: ...` before the model call. This works the same for 02 Chat, 03 Coding, missions, Agent Hub agent chats, local models and chat-completions compatible endpoint models (endpoint models without tools still get the text in the prompt).

### Routes and usage
- New routes: `GET /api/skills`, `POST /api/skills` (create/edit), `POST /api/skills/delete`, `POST /api/skills/reset` (built-in only). Validation refuses missing name, missing description, empty instructions, bad ids and duplicate ids with a plain reason.
- Replies carry `skills_attached` (id, name, source `manual` or `auto`) and `skills_note`. Chat and coding user records save the attached skill ids.
- Token counter: skill text is part of the system prompt, so prompt tokens include it (reported by the model or estimated from the full prompt text). Usage rows from model calls carry `skills` (names) and `skill_source` (`manual`, `auto` or `manual+auto`). `scripts/token_counter.py` gained optional `skills` and `skill_source` fields.
- Missions: `CodingMissionService.start` saves the picked skill ids on the mission record and passes them to every coding chat call (work, verify and final check).

### UI
- "/" menu in 02 Chat and 03 Coding now lists enabled skills beside commands with a **Skills** badge. Enter or click on a skill attaches it to the next message; typing `/skill-id some text` attaches the skill and keeps the text as the message. Picked skills show as removable chips near the composer (`#chat-skills-picked`, `#cw-skills-picked`). Disabled skills do not appear, and a picked skill that is disabled or deleted drops out.
- Reply meta line shows attached skills with how each attached, e.g. `skills: Coding (auto), Memory Use (manual)`. Agent chat meta line shows them too.
- Settings tab has a **Skills** card (`#settings-skills`): list with Built-in/Custom tag and On/Off state, editor for name, one-line description, keywords, Enabled box and Markdown instructions, plus Save, New skill, Reset built-in (built-ins only) and Delete (own only). All rendering uses `textContent`/`textContent`-only helpers, no inline script or handler, CSP unchanged, and colours use theme variables only (light and dark).

## Files changed
- New: `scripts/skills_store.py`, `scripts/website_data_check.py`, `scripts/website_data_check_test.py`, `scripts/website_skills_test.py`, `GamePlan/107-skills.md`, `vault/60 Website/Skills.md`.
- Edited: `scripts/website_service.py`, `scripts/coding_mission.py`, `scripts/token_counter.py`, `scripts/website_reasoning_test.py`, `scripts/coding_chat_test.py`, `scripts/coding_workspace_test.py`, `scripts/website_commands_test.py`, `scripts/website_history_test.py`, `config/website.json`, `config/website-prompts.json`, `website/index.html`, `website/app.js`, `website/styles.css`, `GamePlan/README.md`, `GamePlan/13-fix-pass4-a-code-tests.md`, `vault/60 Website/Trainer Website.md`, `vault/90 Reference/Words List.md`, `vault/Index.md`.

## Checks (light, real results)

| Check | Result |
| --- | --- |
| `py_compile` affected scripts + `node --check website/app.js` | PASS |
| `scripts/website_data_check.py` | 16 files, counts: chats 0, votes 0, coding projects 0, coding chats 0, commands 8, agents 0, usage rows 0 |
| `scripts/website_data_check_test.py` | 6/6 PASS |
| `scripts/website_skills_test.py` | 22/22 PASS |
| `scripts/phase9_config_validate_test.py` | PASS (service_has_no_prompts_or_test_words now true) |
| `scripts/website_commands_test.py` | PASS |
| `scripts/website_agents_test.py` | PASS |
| `scripts/website_settings_test.py` | PASS |
| `scripts/website_usage_test.py` | PASS |
| `scripts/website_theme_test.py` | PASS |
| `scripts/website_history_test.py` | PASS |
| `scripts/coding_chat_test.py` | PASS |
| `scripts/coding_workspace_test.py` | PASS |
| `scripts/coding_mission_test.py` | PASS |
| `scripts/website_reasoning_test.py` | PASS |
| `scripts/website_limits_test.py` | PASS |
| `scripts/website_concurrency_test.py` | PASS |
| `scripts/no_hardcoded_pc_test.py` | PASS |
| `scripts/phase8_logic_check.py` | PASS |
| `scripts/launcher_check.py` | PASS |
| `scripts/phase9_paths_web_test.py` | PASS |
| `scripts/phase9_service_guard_test.py` | PASS after the vault line-ref fix |
| `scripts/phase2_vault_check.py` | PASS |
| Real `website/data` before vs after the full run | identical snapshot hash `8933e1c576b02cda161d7de9719e7e6faa89e18f8ea63065af2b0f297ddf8f2d` |

Not run: no model load, no GPU work, no stack start, no real model call, full `finetune_bench_test.py` and `phase8_smoke.py` stay deferred while the stack is up.

## What the owner must do
1. Restart the website service to load the new routes, config and UI: run `Stop-Bubba.cmd`, then `Start-Bubba.cmd` (or restart only the website child).
2. Open Settings > Skills to check the six built-in packs, edit one, add a skill or disable one. Type `/` in 02 Chat or 03 Coding to pick an enabled skill by hand.
3. Nothing was restored or changed in `website/data`; the new built-in skill files will be created under `website/data/skills/` by the website service on first start (tests used temp folders only).
4. Commit is local only with MrBubba identity; nothing pushed.
