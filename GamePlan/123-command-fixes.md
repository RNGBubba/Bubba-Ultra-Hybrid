# Pass 123 — command fixes (2026-12-27)

Date: 2026-12-27. Start HEAD: `27ae08e6a0acda4dd065bd7d3827dcecca4efe48` (pass 122). Backup before edits: `backups/slot1/2026-12-27/pass123/` (backup rotated out in pass 127). Scope: website command core (`website/app.js`), built-in command seed/help (`scripts/website_service.py`), its test (`scripts/website_commands_test.py`), the doc count registry (`scripts/doc_truth_checks.py`), the matching vault note (`vault/60 Website/Chat Model Choice Votes Panels.md`) and this report. No model load, no GPU work, no push. Files kept out of this pass: `scripts/finetune_service.py`, `scripts/finetune_bench_test.py` and the benchmark service.

## 1. `/clear` clears the conversation only

- Before: `cmdRunAction` sent both `/new` and `/clear` to `startNewChat()` / `cwNewCodingChat()`, which reset the model, reasoning, tool and project picks to defaults. The `Clear chat` button called `clearChat()` which also called `startNewChat()`.
- Now: `cmdRunAction` splits the two. `/new` keeps its old reset behavior (`startNewChat` / `cwNewCodingChat` unchanged). `/clear` calls `clearChatKeepPicks()` in 02 Chat and `cwClearCodingChat()` in 02 Coding.
- What clear does: sets the chat id, pin and votes to empty, clears the conversation history and the message box, and keeps the selected model, reasoning, tool and project picks. Coding chat also keeps its acceptance pick and open project. The new state comes from the shared core helper `cmdAfterClear`, which copies every pick unchanged and clears `chatId`, `chatPin`, `chatVotes` and `history`.
- The `Clear chat` button now uses `clearChatKeepPicks()` too. `New chat`, Ctrl+N and other separate reset paths still call `startNewChat` / `cwNewCodingChat` and are left as they were.
- Help text updated in `BUILTIN_COMMANDS`: hint `Clear the chat messages (keep model, reasoning, tool and project picks)` and instructions `Clear the chat messages only. Keep the model, reasoning, tool and project picks.` The local seed `website/data/commands/clear.md` (ignored data) was updated to the same text; fresh test data seeds it from `BUILTIN_COMMANDS`.

## 2. Leading-text command matching is case-insensitive

- `cmdLeading` now accepts upper, lower and mixed case and returns the name in lower case.
- New `cmdLeadingMatch(commands, text)` finds the command by name without case sensitivity and returns the matched command plus its arguments.
- `handleLeadingCommand` now uses `cmdLeadingMatch`. A typed `/PLAN my task` works the same as `/plan my task`; every built-in works in any case, with or without an argument. Unknown leading text in any case returns no match and falls through to the plain chat message path, as pass 118 intended. The menu path already lowercased its query and still works.

## 3. Dead line removed

- Removed the unused line `const sel = cmdEl(tab, tab === 'chat' ? 'input' : 'input') ? null : null;` from `cmdSetModel`.

## Tests added

`scripts/website_commands_test.py` grew from 47 to **51** top-level checks. New checks:

| Check | What it proves |
|---|---|
| `command_case_insensitive_all_builtins` | Node harness runs every one of the eight built-in commands in lower, upper and mixed case, without and with the argument `my task`; each resolves to the right command and arguments. |
| `clear_command_keeps_picks_clears_messages` | Node harness feeds `cmdAfterClear` a model, reasoning, tool, project and acceptance pick; all picks come back unchanged and chat id, pin, votes and history are empty. |
| `unknown_command_case_falls_through` | Node harness checks `/zzz`, `/ZZZ`, `/ZzZ` and each with arguments: no command matches, Enter is not swallowed and there is no run, fill, complete or skill. |
| `clear_help_text_and_wiring` | Live command list hint and instructions say they clear the messages and keep the picks; app source contains `clearChatKeepPicks`, `cwClearCodingChat`, `cmdLeadingMatch` and `cmdAfterClear`; the Python plain-chat check sends `/zzz`, `/ZZZ` and `/ZzZ` texts and the fake model receives each literal text. |

The existing `command_core_node_harness` and all earlier checks stay green.

## Checks run

| Check | Result |
|---|---|
| `website_commands_test.py` | **PASS 51/51** (was 47/47 at pass 122) |
| `do_not_touch_test.py` | PASS 327/327 |
| `coding_workspace_test.py` | PASS 128/128 |
| `website_settings_v2_test.py` | PASS 35/35 |
| `website_settings_test.py` | PASS 27/27 |
| `freedive_test.py` | PASS 14/14 |
| `computer_use_extras_test.py` | PASS 18/18 |
| `public_suites_test.py` | PASS 9/9 |
| `walkthrough_fixes_test.py` | PASS 3/3 |
| `notices_test.py` | PASS 16/16 |
| `public_bench_controls_test.py` | PASS 10/10 |
| `node --check website/app.js` | exit 0 |
| `phase2_vault_check.py` | FAIL only in `report_line_refs`: 16 old refs in `GamePlan/78-outsider-audit-of-fine-tuner-honesty.md` and `GamePlan/81-outside-audit-of-pass-80.md` because another chat has uncommitted `scripts/finetune_service.py` changes. Not touched. `doc_test_counts`: 0 issues; `report_line_refs_past_end`: 0 misses; all other checks pass. |

Logs: `logs/pass123-final-*.txt`, `logs/pass123-commands-after.txt`, `logs/pass123-vault-pre.txt` and `logs/phase2-vault-check.json`.

No model was loaded. Nothing was pushed.
