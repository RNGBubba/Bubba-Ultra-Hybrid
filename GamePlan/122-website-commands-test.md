# Pass 122 — website commands test (2026-12-27)

Date: 2026-12-27. Start HEAD: `8244d76d029e5eeda85359155a67e66cb7a726c6` (pass 119). Backup before edits: `backups/slot1/2026-12-27/pass122/` (backup rotated out in pass 127). No model load, no GPU work, no push. Files kept out of this pass: `scripts/finetune_bench_test.py`, the benchmark service, the website page files, and the docs finished in pass 119.

## Failure and truth

`python -B scripts/website_commands_test.py` was 45/46. The one failure was `command_core_node_harness`, sub-check `no_match_enter_no_run: false`.

Pass 118 changed `cmdKeyResult` in `website/app.js` on purpose: Enter on a value with no matching command now returns `handled: false` instead of `handled: true`. That lets the key event fall through to the chat key handler, which calls `sendChat` with the literal text; `handleLeadingCommand` finds no command and returns false, so `sendChat` closes the menu and sends the text as a normal chat message. This is the pass 118 walkthrough fix for "Unknown slash command + Enter does nothing" and is documented in `GamePlan/118-walkthrough-fixes.md`.

The test still asserted the old shape `handled && !run && !fill` (it wanted Enter swallowed with no action). That is why it failed. **The test was stale; the site is right.**

Truth checks:
- Node core, called the way the harness calls it: `cmdKeyResult('Enter', {value:'/zzz', commands:list, active:-1})` returns `{handled: false}` with no `run`, `fill`, `complete` or `skill`.
- Full website route: added a test check that posts `message: "/zzz not a command"` to `/api/chat` with the fake model; the fake model receives the literal text and the route returns the normal reply (200). The check passed.

## Fix

- `scripts/website_commands_test.py`:
  - `no_match_enter_no_run` now asserts the real intent: no command runs or fills, and the key is not swallowed (`!r.handled && !r.run && !r.fill && !r.complete && !r.skill`).
  - Added top-level check `unknown_slash_message_plain_chat`, which proves the live chat route accepts an unknown slash text as a plain message. Total is now **47/47 PASS**.
  - Updated the docstring wording for no-match Enter.
- `scripts/doc_truth_checks.py`: the `website_commands_test.py` real count changed from 46 checks to 47 checks, so the doc count check stays green.
- `vault/60 Website/Chat Model Choice Votes Panels.md`: pass 103a line now points to the current count; new "Current count (pass 122)" bullet records 47/47 PASS and the pass 118/119/122 history.

No product code or website page file changed.

## Whole command path by hand

Built-ins are defined in `scripts/website_service.py` (`BUILTIN_COMMANDS`) and seeded as markdown files in `data/commands/`; the page loads them from `GET /api/commands` at start and after edits. The menu and leading-text paths both use the same command records.

| Command | Kind | Hint / help text | Actual behavior | Reachable | Matches label |
|---|---|---|---|---|---|
| `/new` | action | Start a new chat | Clears input, calls `startNewChat`: new chat id, empty history, default picks | Menu, leading text | Yes |
| `/model` | action | Set the model for this chat | With argument, `cmdSetModel` picks a matching option in the active tab; without argument fills `/model `; missing model shows plain toast | Menu, leading text | Yes |
| `/plan` | prompt | Ask Bubba to plan a task first | Fills instructions, plus typed arguments after a blank line; sends only when the user sends | Menu, leading text | Yes |
| `/review` | prompt | Ask Bubba to review the current work | Fills review instructions; optional arguments appended | Menu, leading text | Yes |
| `/clear` | action | Clear this chat | Same code path as `/new`: starts a new chat and resets model/reasoning/tool/project picks to defaults | Menu, leading text | Label is partly true; see observation below |
| `/compact` | prompt | Summarise the chat so far | Fills summary instructions; optional arguments appended | Menu, leading text | Yes |
| `/rename` | action | Rename this chat | Without argument fills `/rename `; with argument calls `/api/chat/rename`; no saved chat shows plain toast | Menu, leading text | Yes |
| `/help` | action | List the slash commands | Clears input and appends a Commands message listing every command and skill with its hint | Menu, leading text | Yes |
| Custom commands | prompt | Saved hint, or "Custom command" | Saved as markdown via `POST /api/commands`; loaded from disk; fills saved instructions; built-in delete refused; custom delete works | Menu, leading text | Yes |
| Skills | skill | Skill description | Shown with Skills badge in the same menu; Enter attaches it to the next message | Menu, leading text | Yes |

Seeded markdown files for all eight built-ins match the API hints, kinds and instructions. Bad names and empty instructions return 400. Built-in delete returns 400. The API and test cover reload from a fresh service and a hand-dropped markdown file.

### Spotted, not fixed

- **`/clear` label:** it starts a new chat and resets the model, reasoning, tool and project picks to defaults, exactly like `/new`. The hint "Clear this chat" does not say it resets picks or starts a new chat id. This is an existing wording/product decision, not part of the 45/46 failure; left for the owner.
- **Uppercase command with arguments:** menu matching lowercases the query, so `/PLAN` in the open menu works, but `/PLAN my task` sent directly fails the lowercase `cmdLeading` pattern and goes as plain text. Lowercase commands work as designed; left unchanged to keep this pass narrow.
- **Dead line in `cmdSetModel`:** `const sel = cmdEl(tab, tab === 'chat' ? 'input' : 'input') ? null : null;` computes null and is unused. Harmless; not changed.

## Checks run

| Check | Result |
|---|---|
| `website_commands_test.py` | **PASS 47/47** (was 45/46) |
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
| `phase2_vault_check.py` | FAIL on the live worktree, not from pass 122: `doc_test_counts` PASS (15 counts, 0 issues) and `report_line_refs_past_end` PASS, but `report_line_refs` has 16 misses in `GamePlan/78-outsider-audit-of-fine-tuner-honesty.md` and `GamePlan/81-outside-audit-of-pass-80.md` because another chat has uncommitted changes in `scripts/finetune_service.py` that moved its lines. The pass 119 run on HEAD passed and pass 122 changed no refs in those docs. |
| `node --check website/app.js` | exit 0 (no JS changed; checked anyway) |

Logs: `logs/pass122-commands-before.txt`, `logs/pass122-commands-after.txt`, `logs/pass122-final-*.txt` and `logs/phase2-vault-check.json`.

## Other chat's in-flight file

`scripts/finetune_bench_test.py` and `scripts/finetune_service.py` were modified by another chat during this pass. I did not read, edit, stage or commit them. The only suite effect was the `phase2_vault_check.py` line-reference misses listed above (old GamePlan audit notes point at lines that their uncommitted fine-tune service moves). My own four files pass the new count and past-end checks.

No model was loaded. Nothing was pushed.
