# Pass 140: exposed model ids, serving fold and Bubba Mode ids

Date: 2026-12-28. Owner: the project root (one writer), main at `fe6d675056929f8a0a5e0861d727d7a9ab624a6f`, local only, no remotes.

## Backup

`python -B scripts/backup.py --label "pre-140"` passed before any edit:

- Run slot: `slot1/2026-12-28`
- Files: 571 files, 29,493,144 bytes
- Total before: 249,620,361 bytes
- Total after: 253,369,396 bytes
- Tree: vault 71 files, scripts 392, config 40, website 67

## What changed

### 1. Exposed model ids follow the model served

- `scripts/front_door_config.py`: `target_model_id()` turns the scanned target model id or name into an id: lowercased, only letters, digits, dot, dash and underscore kept, spaces changed to dash, `None` when nothing clear remains. No name is invented.
- A swapped slot now writes its runtime entry under the target id, with the slot name in `aliases:` and top-level `includeAliasesInList: true`. The old slot block is removed, and routing group members are remapped to the new id (llama-swap v284 rejects an alias as a group member).
- Both ids appear in `/v1/models`, on the 03 Models card (`deepseek-v4` with `alias: bubba-4b`) and in the serving section chips. `/api/model-sources` and `/api/model-sources/map` return `exposed_id`, `alias` and `id_note` per mapped slot.
- An unclear target name (for example `***`) keeps the slot id, writes no alias, and sets a plain note: the card, row and state say there was no clear name. Swap back removes the alias and restores the slot block.

### 2. Serving section advanced fold

- `website/index.html`: the top advanced block (slot rows, runtime config view, port, API key, extras) is inside one small closed `<details id="fd-advanced">` with summary **Advanced serving settings**.
- Start/Stop, served ids with alias and the one-line state (`State: ... · Model: ... · Context: ...`) stay visible above the fold.
- The fold state is saved under `website/data/serving-prefs.json` through `GET/POST /api/serving/prefs`, separate from the theme editor prefs store.

### 3. Bubba Modes A-D as pointable ids

- Each set mode is an entry `bubba-a` to `bubba-d` in the generated runtime config with `--ctx-size <mode context>` and `--alias bubba-<letter>`; it follows the saved mode model and context in the one store `website/data/model-sources/mode-models.json` (`POST /api/model-modes/save`, which also regenerates the front door).
- A mode that is off, empty, missing or unavailable is not listed. `/api/llama-swap/status` returns `modes` (`listed`, `model`, `context`, `reason`), `skipped_modes`, `mode_note`, `served_ids` and `model_ids`; the serving section shows one line such as `Mode C (Deep) is off, so bubba-c is not listed.`
- One row builder is mounted on Settings > Modes (`#page-modes`, new), 03 Models (`#models-modes-list`), the serving section (`#fd-modes-list`), the Chat mode row (`#chat-mode-edit-list`) and the Coding mode row (`#cw-mode-edit-list`). Each row shows the mode id, its mode name, model picker, context box and a `Model <id> · <context> context` line; skipped modes are dimmed and marked `not listed`.
- Settings > Models keeps a one-line pointer to Settings > Modes instead of the old mode editor.

## Proof and test counts

All checks are real runs on 2026-12-28; no model was loaded and no GPU work was done. The only llama-swap runs were `-validate` and one short `-watch-config` run with a fake chat-completions compatible endpoint.

| Suite | Result |
| --- | --- |
| `scripts/pass140_test.py` (new) | 25/25 checks passed |
| `scripts/qa_140_browser.py` (new, real headless browser) | `ok: true`, no console or CDP errors |
| `scripts/front_door_swap_test.py` (pass 138; superseded assertions updated) | 41/41 checks passed |
| `scripts/pass138b_test.py` (superseded context-count assertion updated) | 51/51 checks passed |
| `scripts/pass138c_test.py` | 52/52 checks passed |
| `scripts/pass139_test.py` | 44/44 checks passed |
| `scripts/pass139b_test.py` | 7/7 checks passed |
| `scripts/modes_test.py` | 37/37 checks passed |
| `scripts/model_sources_test.py` | 63/63 checks passed |
| `scripts/website_settings_test.py` | passed, 27 checks |
| `scripts/website_settings_v2_test.py` | 48/48 checks passed |
| `scripts/website_theme_test.py` | 39/39 checks passed |
| `scripts/website_theme_v2_test.py` | 44/44 checks passed |
| `scripts/launcher_check.py` | 35/35 checks passed |
| `scripts/website_data_check.py` | passed, snapshot hash `5081f579cdcdb1dd9d5b2ce527a6bf2076370178ab3e437424979bb784aecb8e`, live data untouched |
| `scripts/banned_names_scan_test.py` | 1/1 checks passed |
| `scripts/doc_truth_checks.py` | passed |
| `scripts/phase2_vault_check.py` | PASS (`RESULT: PASS`) |
| `scripts/no_hardcoded_pc_test.py` | 3 of 4 checks passed; the 1 failure is pre-existing in tracked `GamePlan/136-n7-n8-n11-fixes.md` and `GamePlan/139-qol-fixes.md` (drive-letter ban wording), not touched by pass 140 |

`pass140_test.py` covers: the id rule table; real llama-swap `-validate` of the swapped config; the live fake endpoint run where `/v1/models` lists `deepseek-v4` and `bubba-4b` (alias `modelID: deepseek-v4`) and both chat requests return 200 while the upstream receives `model: deepseek-v4` twice with the saved key; swap back to `bubba-4b` while serving; the unclear-name fallback with its plain note; a local GGUF swap using the scanned name; the API map details and state; the mode store, mode ids with model/context, skipped mode reasons and one-line note; mode save changing `bubba-a` to the new model/context; the serving fold default closed, saved and surviving a new service instance; UI markers; and the browser report.

Superseded assertions updated only as needed for the new rules: pass 138 expected the old slot id in the runtime config, 7 models in `/v1/models`, and no runtime file with no mappings; pass 138b expected the old `--ctx-size` counts (mode entries now add copies). The `mapped_count` value now counts only user mappings, not generated mode entries.

Real browser screenshots (headless Chromium, temp website service and fake swap):

- `logs/qa/pass140/serving-closed.png` - fold closed, Start/Stop, state line, served chips with `deepseek-v4` + `alias: bubba-4b`, mode ids and note.
- `logs/qa/pass140/serving-open.png` - fold open with slot rows, port, key and runtime view; saved pref `advanced_open: true`.
- `logs/qa/pass140/models-id-alias.png` - 03 Models cards, including `deepseek-v4` with `alias: bubba-4b` and the mode rows.

Reports: `logs/pass140-test.txt`, `logs/pass140-test.json`, `logs/pass140-browser.json`.

## Docs and vault

- `README.md`: six sections, 77 lines; pass 140 notes in the model-sources and Modes bullets.
- `vault/60 Website/Models and Endpoints.md`: pass 140 section for exposed ids, fold, mode ids and proof.
- `vault/60 Website/Bubba Modes and Stop.md`: pass 140 section for pointable ids, skipped modes and shared editors.
- `vault/60 Website/Settings.md`: pass 140 section for Settings > Modes and the serving fold.
- `vault/60 Website/Token Limits and Resume.md`: pass 140 note linking mode context to the mode store.
- Old tracked GamePlan line references to `scripts/website_service.py` that shifted because of pass 140 edits were updated to the new line numbers so `phase2_vault_check.py` stays green.

## Needs from the owner

- Nothing to unblock pass 140. On the next real start, confirm the serving section opens with the fold closed, and swap `bubba-4b` to a real endpoint to see both ids on the real front door; this pass used a fake endpoint and real llama-swap only.
