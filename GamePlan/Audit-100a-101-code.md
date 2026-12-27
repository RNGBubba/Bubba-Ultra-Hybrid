# Code audit of passes 100a, 100b and 101

Date: 2026-12-27. HEAD 9b477e3. Read-only code audit for the owner. I changed nothing except creating this report file. No backup, no model load, no GPU work, no long Python, no test run. All findings come from source reads plus small read-only shell and Node checks (grep, sed, git log, node one-liners).

Files audited: `scripts/coding_workspace.py`, `scripts/coding_mission.py`, `scripts/website_service.py` (coding chat, new mission routes, docs list, static guard), `scripts/benchmark_service.py` (`acquire_service_lock`, `release_service_lock`, `_register_run`), `website/app.js`, `website/theme-boot.js`, `website/styles.css`, `website/index.html`, `website/vendor/codemirror.bundle.js`, `config/coding.json`. I also read the three pass reports (`GamePlan/100a-approval-and-thinking-modes.md`, `GamePlan/100b-long-missions.md`, `GamePlan/101-themes-and-dark-mode.md`), the three test files for their claims, `scripts/service_guard.py` (`read_json_object_to_file`), `scripts/finetune_service.py` (`start_run`, `export_run`), `scripts/public_bench.py` (`BENCH_COLORS`) and `scripts/memory_service.py` / `scripts/graph_service.py` tool schemas.

## One file in the task list does not exist

`scripts/coding_chat.py` is not in the tree at HEAD 9b477e3 and never existed in git history. The coding chat loop is `WebsiteService.coding_chat` in `scripts/website_service.py:2910`, and the approval modes, tools and change log are in `scripts/coding_workspace.py`. `scripts/coding_chat_test.py` is the test file. All pass 100a chat findings below point at those two files.

## Blockers

### B1. Read-only mission calls still accept all ten file tools with auto approval

Files: `scripts/website_service.py:3016-3020`, `:3130`; `scripts/coding_mission.py:807`, `:983`, `:1022`; `scripts/coding_workspace.py:2055`.

What the report says (100b): each work step runs a check call with "only the five read tools `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files` attached, so no file can change". Planning is also sent as read-only.

What the code does:

- `coding_chat` reads `read_only = bool(body.get("read_only"))` (`website_service.py:2919`).
- The tool list sent to the model is filtered to the five read tools (`:3018-3019`).
- But the dispatch set is not filtered: `file_tool_names = set(cw.FILE_TOOL_NAMES)` (`:3020`), all ten tools.
- Tool calls are dispatched with `if name in file_tool_names:` (`:3130`) and passed to `self.coding.run_file_tool(pid, name, args, chat_id, assistant_message_id, acceptance)` (`:3131-3132`). `run_file_tool` accepts every name in `FILE_TOOL_NAMES` (`coding_workspace.py:2055-2094`).
- Planning passes `"read_only": True, "acceptance": "auto"` (`coding_mission.py:807-808`). The step check and the final check also pass `"read_only": True, "acceptance": "auto"` (`:983-984`, `:1022-1023`).

So a model that emits a `write_file`, `edit_file`, `create_folder`, `rename_file` or `delete_file` call during planning or a check call gets it executed at once on disk, with no Keep and with `acceptance: "auto"`. The tools list sent to llama.cpp is only a hint; the site does not enforce it. This defeats the mission approval mode (a mission in `ask` mode can still have files written or deleted by a check call) and breaks the read-only promise.

Smallest fix: at `website_service.py:3020` use `file_tool_names = set(cw.READ_ONLY_FILE_TOOLS if read_only else cw.FILE_TOOL_NAMES)`, and in the dispatch at `:3130` refuse a non read-only tool when `read_only` is true with a plain `{"ok": False, "error": "tool is not allowed in a read-only call"}`. Add a test where the fake model calls `write_file` inside a check call and assert the file is absent and the change log is empty.

## Major

### M1. Mission chat id is returned as the project coding chat; ask_once approval scope leaks into the user chat

Files: `scripts/coding_mission.py:376`, `:807`, `:945`, `:983`, `:1022`; `scripts/website_service.py:2825-2829`, `:3042`, `:3268`; `website/app.js:6552-6553`; `scripts/coding_workspace.py:1764-1773`.

What happens:

- Each mission uses `"chat_id": f"mission-{mid}"` (`coding_mission.py:376`) for planning, work and check calls.
- `coding_chat` writes every user and assistant record into the same per-project file `website/data/coding/chat/<project id>.jsonl` (`website_service.py:2741-2743`, `:3042`, `:3268`) with that chat id.
- `GET /api/coding/chat/history?id=<pid>` with no `chat_id` picks the chat id of the newest `message` record, whatever its chat id is (`website_service.py:2825-2829`).
- The page calls that URL on project open and takes the returned id as its current chat (`app.js:6552-6553`; send uses `if (CW.chatId) payload.chat_id = CW.chatId` at `:6686`).

Effect: after any mission has run in a project, opening or reloading the Coding tab shows the mission's planning prompt, step prompts and check prompts as the user's chat, and the next user message is appended to the `mission-...` chat id. Because `ask_once` approval is keyed on `chat_id` (`coding_workspace.py:1764-1773`), a kind kept while the mission waited in `ask_once` then applies straight away in what the page shows as the user's chat (and the reverse). This is the concrete answer to "can ask_once leak approval across chats": the code scoping is right, but the mission chat id becomes the project chat through the history route.

Smallest fix: skip mission chats when picking the default chat in `get_coding_chat`, at `website_service.py:2827`: `if rec.get("type") == "message" and rec.get("chat_id") and not str(rec.get("chat_id")).startswith("mission-"):`. A cleaner fix is a separate hidden store or file for mission chat records.

### M2. Fine-tune training and export do not take the shared service lock; the report claim is false

Files: `scripts/benchmark_service.py:1725-1746`, `:1958-1970`; `scripts/finetune_service.py:975`, `:1140`, `:1162-1163`; `scripts/website_service.py:4087-4102`.

Report 100b: "A coding mission also makes benchmark runs and fine-tune exports see the GPU as busy."

Code:

- `acquire_service_lock` checks `self._active_gpu` and `self._finetune_busy()` (`benchmark_service.py:1725-1746`). That blocks a mission behind a running fine-tune run and behind benchmarks.
- `_register_run` checks `_active_gpu` and `_finetune_busy()` under the same condition (`:1958-1970`). So a mission and a benchmark cannot both hold the lock.
- Nothing in the other direction exists. `FinetuneService.start_run` (`finetune_service.py:975`) and `FinetuneService.export_run` (`:1140`), and their routes (`website_service.py:4087-4102`), never read `benchmarks._active_gpu`, `acquire_service_lock`, or any busy flag. `export_run` just takes `self._export_lock` (`:1162-1163`) and runs the export subprocess.

Effect: while a mission holds the lock and uses the GPU, the owner can start a fine-tune run or an export and both use the GPU at once. Report wording must be corrected, and the code should block.

Smallest fix: in `export_run`, before `with self._export_lock`, and in `start_run`, before spawning the worker, refuse when the shared lock is held. The least invasive route is in `WebsiteService` `do_POST` for the two fine-tune routes: try `self.benchmarks.acquire_service_lock("finetune-...")`, release in `finally`, and return 409 with the plain "another run is already using the GPU" sentence when busy. Note `export_run` blocks until the export finishes, so the lock must be released after it returns or raises.

### M3. The 4-hour mission budget is only checked at step boundaries; one step can overrun by hours

Files: `scripts/coding_mission.py:547-555`, `:834`, `:922`, `:976`, `:1015`; `scripts/website_service.py:2918`, `:3058`, `:3071`, `:3218`.

Code:

- `_time_left` subtracts `counters.wall_time_s` from `max_seconds` (`coding_mission.py:547-549`). `wall_time_s` is only updated after a chat call returns (`_add_model_result`, `:561-579`).
- The only check of `_time_left(...) <= 0` is at the top of the step loop (`:834`). `_call_timeout` (`:551-555`) is computed once at step start and passed as `timeout_override` to `coding_chat`.
- `coding_chat` reuses that one timeout for every tier round (`website_service.py:2918`, loop `:3058`, HTTP call `:3071`, auto-fallback retry `:3087`) and for the Ultra/Bubba self-check or review call (`:3218`). Each round can take up to the full timeout.

Example: a Bubba mission with 10 seconds left starts a work step. Each of up to 16 rounds gets 10 s, plus the review pass, so the step can run about 170 s past the budget, and the following step check is not started only after the boundary check. With 3 hours 50 minutes left, one Bubba step can run 17 times 600 s, about 2.8 hours, so a 4-hour mission can run close to 7 hours before the budget line appears.

Report 100b says the 4-hour wall-time budget stops the mission with a budget line. That is only true at a step boundary. The test only covers this weakly (see test section).

Smallest fix: pass an absolute deadline into `coding_chat` (for example `body["deadline_ts"]`), and inside the round loop and before the self-check call compute `timeout = min(call_timeout, deadline_ts - time.time())`; when the remainder is zero or less, stop and raise a budget error that the mission turns into the existing budget line. Also check `_time_left` between work call and check call in `_run_work_step`.

### M4. Coding chat page aborts at 305 s while High, Ultra and Bubba tiers can run for 30 to 85 minutes; server keeps working after the page says Stopped

Files: `website/app.js:6682`, `:6700-6724`; `scripts/website_service.py:2918`, `:3058`, `:3064`, `:3218`; `config/coding.json` (`thinkingTiers`).

Code:

- The page sets one abort timer of 305000 ms for every coding chat turn (`app.js:6682`), independent of the thinking tier.
- On abort it shows "Stopped. The reply was cancelled in the page." (`:6718-6720`), clears busy, and does not reload the tree, tabs or change log.
- The server keeps running: tiers allow rounds 6 (High), 10 (Ultra), 16 (Bubba) (`config/coding.json`), each HTTP call with `timeout=call_timeout` = `chat_timeout_s` (300 s, `website_service.py:2918`), plus the self-check or review call (`:3218`). A High turn can take 30 minutes, Ultra about 55 minutes, Bubba about 85 minutes.

Effect: a multi-round Ultra or Bubba turn that takes longer than about 5 minutes makes the page say Stopped, while the server continues calling tools. In `auto` or `ask_once` mode (or `ask` for a pending change that is kept later) files can change with no reply shown and no change log refresh. Report 100a does not mention raising this timer.

Smallest fix: compute the timer from the selected tier (for example `(rounds + 1) * chat_timeout_s * 1000 + 5000`, capped) or remove the automatic abort for coding chat and rely on the Stop button. Report 100a only claims 20-message history and payload changes in `app.js`; the timer was not listed.

## Minor

### m1. Rejecting a pending change leaves its snapshots behind and adds two empty undo snapshots

Files: `scripts/coding_workspace.py:1699-1700`, `:1900-1910`.

`_record_change` writes `<cid>.before` and `<cid>.after` for every non-folder change (`:1699-1700`). `keep_change` unlinks both when the change is kept (`:1881-1888`). `_undo_one` for a pending, not applied change just sets state undone and calls `_record_change` for the undo entry with empty before and after (`:1900-1910`); the original two snapshot files stay on disk, and the undo entry gets its own two empty snapshot files. Answer to the audit question: a rejected change does not leave a temp file, but it does leave snapshots behind.

Smallest fix: in that branch, unlink the original `<cid>.before` and `<cid>.after`, set `rec["snapshots"] = False`, and record the undo entry with `folder: True` (or a no-snapshot flag) so it writes no empty snapshot files.

### m2. The waiting_user checkpoint overwrites last_good_state with an unverified step summary

Files: `scripts/coding_mission.py:958-960`, `:464-465`, `:634-640`, `:755-760`.

When a work step has pending changes, `wait_prep` calls `_write_checkpoint(r, {"step": idx + 1, ..., "summary": summary, "waiting_user": True})` before the step's check has run (`:958-960`). On resume, `rec["last_good_state"] = cp["last_good_state"]` (`:464-465`), and `_build_resume_prompt` prints `Last good state: <summary>` (`:634-640`). After a restart or pause while waiting, the resume prompt calls the unverified model summary the last good state, replacing the previous passing step's state. The report does say a progress checkpoint is written while waiting, but its "last good state" label is then wrong.

Smallest fix: in `wait_prep`, pass the existing `r.get("last_good_state")` to `_write_checkpoint`; store the waiting summary only in the plan step note.

### m3. Soft cap note says 15 more steps are allowed, but the code allows 30 and the hard cap of 60 cannot be reached

Files: `scripts/coding_mission.py:39`, `:841-859`; `config/coding.json` (`missionSoftCapSteps` 30, `missionExtraSteps` 15, `missionHardCapSteps` 60).

The soft cap note is computed as `extra = max(0, min(hard_cap, soft_cap + extra_steps) - soft_cap)` = 15 and logged once ("15 more steps are allowed"). The stop check only compares `used >= self.hard_cap` (`:846-850`); nothing stops at 45. Also `parse_plan_text` caps a plan at `PLAN_MAX_STEPS = 40` (plus an appended check step at most), so a normal plan never reaches step 60. Report 100b says "At 30 steps the log gets one soft-cap note that 15 more steps are allowed; at 60 steps the mission stops", which matches the code, but the owner request ("soft cap 30 steps, then 15 more with a note") is not enforced and the hard cap is effectively dead unless a plan is longer than the parser allows.

Smallest fix: stop with `failed` at `soft_cap + extra_steps` (and keep hard cap as an upper bound), or change the note to say the mission may run to the hard cap. Align the report and test.

### m4. Stop or pause requested during the final check step still marks the mission done

Files: `scripts/coding_mission.py:862-879`.

The worker checks stop and pause flags only at the step loop top. If the final check step returns `CHECK: PASS`, the code goes straight to `rec["status"] = "done"` without re-reading the flags. A Stop pressed during that last call is ignored, and the mission reports Done (the `stop_requested` flag stays true in the record but the page hides it for done). Completed work is kept either way, so this is minor, but the report says stop sets cancelled.

Smallest fix: after `_run_check_step` returns True and before setting done, read the record under the lock and if `stop_requested` call `self._cancel(pid, mid)` instead, or if `pause_requested` set paused so a resume can re-run the final check.

### m5. Mission lock owner is put into benchmark `_active`, so benchmark views treat a mission as a benchmark run

Files: `scripts/benchmark_service.py:1740`, `:1518-1524`, `:1546-1555`, `:1852-1857`.

`acquire_service_lock` adds the owner (`coding-mission:<id>`) to both `_active_gpu` and `_active` (`:1740`). `_active` is the benchmark run set:

- `cancel_active` during website shutdown returns sorted `_active` ids as "cancelled benchmark runs" (`:1546-1555`), so the shutdown result lists the mission as a benchmark and `wait_idle` may report not idle while the mission call is still running.
- `_progress_dir_for` picks the newest `_active` id when no run id is given and finds no run folder for the mission (`:1518-1524`).
- `gpu_wait_state` and start refusals tell the owner "benchmark run coding-mission:... is already using the GPU. Next step: wait for it to finish or stop it on the Benchmarks tab" (`:1852-1857`, `:2783-2788`), but the control is on the Coding tab.

Smallest fix: only add the owner to `_active_gpu` in `acquire_service_lock` (and only discard from `_active_gpu` in `release_service_lock`); `_active` is only needed for benchmark run ids.

### m6. A corrupt mission record vanishes silently and cannot be resumed or cleared

Files: `scripts/coding_mission.py:52-56`, `:167-173`, `:186-192`, `:314-329`, `:333-346`, `:440-447`.

`_read_json` returns `None` on any parse error (`:52-56`). `_all_records` and `_project_records` skip such a file without a log line (`:186-192`). So a corrupt record is missing from the mission list, `_recover_on_start` never touches it (`:314-329`), and `start` does not see it either (it also skips it), so it does not block a new mission. But `resume` calls `_read_record`, which raises "mission not found" (`:440-447`), and `clear` also loops `_project_records`, so it skips the corrupt record and leaves its files in place (`:484-496`). The owner cannot resume or clear it from the page, and nothing is logged about the unreadable file. Ranked minor because `_atomic_write_json` (`:47-57`) writes through a temp file and `os.replace`, so a half-written main record should not occur in normal use. Resume reading a half-written checkpoint is safe: `_read_checkpoint` returns None and resume falls back to the record's plan (`:450-476`).

Smallest fix: in `_all_records` and `_project_records`, when `_read_json` returns `None` for a file that is not a checkpoint, log a plain line with the file name; and in `clear`, allow removing a file whose record cannot be parsed.

### m7. mission_id validation only blocks slashes and backslashes

Files: `scripts/coding_mission.py:167-170`, `:89-93`.

`_check_pid` uses `PROJECT_ID_RE = ^[A-Za-z0-9._-]+$` (`:43`), but `_read_record` only rejects an empty id, `/` and `\`. Values like `..`, `C:x` or `foo:bar` reach `self._record_path(pid, mid)` -> `pdir / f"{mid}.json"`. A path with a drive prefix on Windows can make `Path` drop `pdir` and look for `<drive>:x.json`; the record must still have `"id" == mid` to be accepted, so this is a read oracle only, not a write. Still, every other id check in the project is a full regex.

Smallest fix: in `_read_record`, use `if not isinstance(mid, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", mid) or ".." in mid:` and raise the same plain error.

### m8. Ultra and Bubba read-only mission checks still attach memory_search and graph_search

Files: `scripts/website_service.py:3008-3013`; `scripts/coding_mission.py:807`, `:983`, `:1022`.

`key` is forced to None when `read_only` (`:3005`), but the tier branch that turns on memory and graph for an Auto tools pick does not test `read_only`:

```
if (tier.get("memoryAndGraph") and not tools_off and isinstance(raw_tool, str)
        and raw_tool.strip().lower() == "auto"):
    service_keys = ["memory", "graph"]
```

So with thinking `ultra` or `bubba`, a mission planning call uses the low tier (no effect), but every step check and the final check got `memory_search` and `graph_search` attached (both read-only services, so no file change). Report 100b says the check call has "only the five read tools attached". Also `thinking: "low"` on planning means this does not hit planning; any tier with memoryAndGraph true hits the checks.

Smallest fix: add `and not read_only` to the condition at `:3008`, or update the report and state that read-only checks also get read-only memory and graph tools.

### m9. Latest-mission pick can pick the older of two missions created in the same second

Files: `scripts/coding_mission.py:205`, `:207-209`, `:223-224`.

`_project_records` sorts by `(created, id)`. `created` comes from `_now_iso()` with `timespec="seconds"` (`:45-46`), and ids are `m-YYYYMMDD-HHMMSS-<random hex>`. Two missions in the same second (for example stop, then start again quickly) are ordered by the random hex, so `state` and `_resolve` (`:223-229`, used when a request omits `mission_id`) can pick the older one. The page sends `mission_id` for actions, so the impact is limited to the state poll and resumes without an id.

Smallest fix: store `created` with microseconds, or sort by the file's mtime, or use a monotonic counter in the id.

### m10. Benchmark chart bar colours are fixed hex from Python, not theme variables; 7 of 19 are under 3:1 on the dark page

Files: `scripts/public_bench.py:47-59`; `website/app.js:2998`, `:3005`, `:3087`, `:3270`; `website/styles.css:1682-1694`, `:1691`, `:1781-1782`.

Report 101 says "One set of colour variables for both themes and no hardcoded colour left" and "the only remaining literal is the data variable value passed into the chart from JS". The CSS and `app.js` scans are clean (I found 0 hex/rgba literals outside the two `:root` blocks in `styles.css`, none in `index.html`, none in `app.js`), but the chart bar and swatch colours come from `BENCH_COLORS` in `scripts/public_bench.py:47-59` (fixed hex, 18 entries plus `DEFAULT_BENCH_COLOR`), passed as the inline `--pb-bench` value (`app.js:3005`, `:3087`) and as `background:${g.color}` swatches (`:2998`, `:3270`). They are the same in light and dark.

Contrast against the dark page background `#171513` (computed from the values): gpqa `#2f5d50` 2.43, mmlu_redux `#3c5f8a` 2.77, supergpqa `#7a4f8f` 2.90, aa_lcr `#55606b` 2.84, bfcl `#5d5a8c` 2.87, hle `#6a5a4a` 2.75, default `#5a564a` 2.48. Bars sit on `.pb-row-track` (`--paper-2` dark `#232019`, similar). The bars still carry text labels, so colour is not the only signal, but the dark hatching in `.pb-key-ours` / `.pb-bar.is-ours` is low contrast. The theme test only checks CSS/JS variables and text pairs, so it does not catch this.

Smallest fix: return CSS variable names from `bench_color` (for example `var(--bench-gpqa_diamond)`) and define the 18 colours in both `:root` blocks with a lighter dark set, or use `color-mix(in srgb, var(--pb-bench) 70%, var(--paper))` style adjustments is not enough for contrast; explicit dark values are cleanest.

### m11. Light CodeMirror syntax colours are below 4.5:1 on the light editor background

Files: `website/styles.css:129`, `:132`, `:137` (light), `:106` (`--cm-bg: #fbf7ea`).

Report 101 says "Text contrast 4.5:1 or better in both themes" and the theme test's contrast groups do not include syntax colours. Computed contrast against `--cm-bg` in light: `--cm-regexp #ee4400` 3.59, `--cm-type #008855` 4.21, `--cm-invalid #ff0000` 3.73. Dark syntax colours are all above 6.0. All 127 colour variables are present in both blocks; `--serif`, `--sans`, `--mono` exist only in `:root` and inherit, so no colour variable is missing in one theme.

Smallest fix: darken the three light values (for example `#c23a00`, `#006b44`, `#c00000` or similar to reach 4.5) and add a `syntax` group to the contrast loop in `scripts/website_theme_test.py:240-258`.

## Notes

### n1. Settings record is saved before the model value is checked

`scripts/website_service.py:2946-2947` appends the `settings` record right after tier resolution, before `model_requested` is validated at `:2950-2953`. A request refused with HTTP 400 for a bad model still saves `acceptance` and `thinking` for that chat. Smallest fix: move the append after model validation (or after all validation, before the user message). Note this also means the settings are saved when the upstream is down (503), which may be intended.

### n2. Keep of a pending write whose after snapshot is missing writes an empty file

`scripts/coding_workspace.py:1782-1784` (`_snapshot_text` returns `""` when the file is missing) and `:1844-1848` (`_apply_change_to_disk` writes `after` with no presence or hash check). Snapshots are only removed by Keep, so this needs outside deletion or a partial write; still, an integrity check (refuse when the after snapshot file is missing for non-folder changes) is cheap.

### n3. Undo of an applied delete or write skips the free-space check

`scripts/coding_workspace.py:1945` (delete undo writes the before text) and `:1990` (write/create undo restores before text) call `_atomic_write_text` directly with no `_check_free_space`. `_apply_change_to_disk` (Keep) does call `_check_free_space` (`:1841-1843`). This is pre-existing pass 99 behaviour, but the pass 100a promise "Keep checks the disk first ... then writes through the same temp-file swap and free-space check" holds only for Keep, not for Undo.

### n4. waiting_user holds the shared GPU lock for as long as the user takes

The mission worker takes the lock before planning and releases it only in the `finally` (`scripts/coding_mission.py:774-784`, `:892-899`). In `ask` mode the mission can sit in `waiting_user` for hours while the owner reads the Change log; all benchmark runs stay queued or refused for that whole time. The report states the lock is held from planning to done, stop or pause, so this is by design, but the owner should know a pending Keep blocks every benchmark. The test suite also covers this only with a prompt Keep.

### n5. `_wait_for_changes` treats a missing change id as resolved without a count

`scripts/coding_mission.py:711-714`: if `change_public` raises or returns None, the loop `continue`s; the id is not added to `still`, so the wait ends and the log line counts the change as neither kept nor rejected. Smallest fix: count it as rejected or keep waiting.

### n6. Pause during planning is honoured after the plan call returns, not before

This matches the report ("lands at the end of the current step, never mid-write"), so no code change needed; noted because a pause pressed during planning can wait up to the 10-minute call timeout.

## Where the reports claim more than the code does

- 100b: "only the five read tools `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files` are attached, so no file can change". The list is filtered, the dispatch is not, and planning and check calls pass `acceptance: "auto"` (B1). Also, for Ultra and Bubba the check calls get memory and graph tools too (m8).
- 100b: "A coding mission also makes benchmark runs and fine-tune exports see the GPU as busy." Benchmark runs yes (`_register_run`), fine-tune start and export no (M2).
- 100b: "4 hours per mission ... the 4-hour wall-time budget stops the mission with a budget line." Only checked at step boundaries; a multi-round step can overrun it by hours (M3).
- 100b: "a checkpoint file is written after a passing check with the plan, progress and last good state." A checkpoint is also written before the check on `waiting_user`, and on resume it replaces `last_good_state` with the unverified summary (m2). The report says a progress checkpoint is written while waiting, so this is a wording issue in the step section, not a hidden write.
- 100b: "soft cap 30 steps, then 15 more with a note; hard cap 60 steps." The soft cap note says 15 more; the code allows up to 60, and a plan is capped at 40 steps by `PLAN_MAX_STEPS`, so the hard cap is not reachable in normal runs (m3).
- 100a: "Keep ... writes through the same temp-file swap and free-space check." True for Keep on write, create and edit (`coding_workspace.py:1786-1850`). Delete, rename and make folder do not need free space; Undo of applied delete or write skips the free-space check (n3).
- 101: "One set of colour variables for both themes and no hardcoded colour left" and "Text contrast 4.5:1 or better in both themes". True for the CSS variable blocks and the tested text pairs; the chart bar colours are fixed hex data from Python with several under 3:1 on dark (m10), and three light CodeMirror syntax colours are under 4.5:1 (m11). All colour variables are present in both themes.

## Checks the tests claim but do not prove

- `scripts/coding_mission_test.py:660-671` (`time_budget_stops_mission`): uses `max_seconds=0.0`, so it only shows the mission fails before planning or the first step. It never exercises a running multi-round step, and that path is not bounded (M3).
- `scripts/coding_mission_test.py:366-372` (`checkpoint_written_after_passing_step`): reads only the final checkpoint after the mission is done. It does not check that no checkpoint existed before the check passed (the code does write one in `waiting_user`, `coding_mission.py:958-960`).
- `scripts/coding_chat_test.py:963-968` (`ask_once_approval_is_chat_scoped`): sends a request with no `acceptance`, so it tests that a new chat falls back to the default `ask`, not that a second chat in `ask_once` mode asks again. The code's chat filter is correct, but the test name overstates it.
- `scripts/coding_chat_test.py:1072-1085` (`bubba_falls_back_to_ultra`): fakes the stack endpoint by setting `svc.own_stack_ports = {model_port}`. It tests a port mismatch; it does not test the host check. That is acceptable because start-up validation pins every upstream to `http://127.0.0.1:<fixed port>` (`website_service.py:1625-1635`), which also answers "can it be fooled on a non-loopback URL": no, the config refuses a non-loopback URL at start and `is_our_stack_endpoint` (`:2805-2813`) checks scheme `http`, host `127.0.0.1` or `localhost`, and port in `{8080}`.
- `scripts/website_theme_test.py:206-212`: scans only `styles.css`, `app.js` and `index.html` text for hex literals; it cannot see colours that arrive as data from `public_bench.py` (m10). `:240-258` contrast groups cover main, muted, buttons, diff and accent text only; not CodeMirror syntax tokens (m11) and not chart bars or swatches.
- No test sends a write, rename or delete tool call during a planning or check (read-only) call, so B1 is not covered by the 33 mission checks or the 103 chat checks.
- `scripts/coding_mission_test.py` has no test that a second fine-tune run or export is refused while a mission holds the lock (M2), and no test with a real fine-tune service.

## Direct answers to the numbered questions

1. Approval modes: a pending change never touches the project folder before Keep (`write_file`, `edit_file`, `create_folder`, `rename_file`, `delete_file` in `coding_workspace.py:2277-2481` only record and write snapshots under the data folder). A rejected change leaves its two snapshots behind and adds two empty ones (m1). `ask_once` approval is scoped by project, chat id and action kind in the change log (`coding_workspace.py:1764-1773`), but leaks through the mission chat id becoming the project chat (M1), and a chat switched from `ask` to `ask_once` inherits kinds kept earlier in that same chat. Keep applies the free-space check and the temp-file swap for write, create and edit (`coding_workspace.py:1841-1848`), and conflicts with the disk are refused by before-hash (`:1830-1840`). Two Keeps on the same change cannot double-apply: both hold the workspace lock, the second sees `state == "kept"` and gets a plain 400 (`:1867-1871`). Keep on delete and rename checks the disk first (`:1799-1827`).
2. Mission worker: thread state is guarded by `self._lock` (RLock) for records, events and the thread map; record and checkpoint writes are temp-file plus `os.replace` (`coding_mission.py:47-57`), so the poll endpoint does not see a half-written JSON, and events are appended and re-read under the lock. Benchmarks and missions are mutually exclusive through `_active_gpu` (`benchmark_service.py:1725-1746`, `:1958-1970`), and the lock is released in `finally` (`coding_mission.py:892-899`), so no leak on exceptions. Fine-tune start and export are not excluded (M2). Stop lands at the step boundary and keeps work; the only gap is the final check turning into done (m4). A checkpoint is written before a step check only in `waiting_user`, and its last_good_state label is wrong (m2). The hard cap is checked at each step and the plan cap makes it unreachable; the 4-hour cap is only checked at step boundaries (M3). Done can only be reached through a final step with `kind: "check"` passing `CHECK: PASS` (`:862-875`, `:1000-1035`); the worker fails a plan that ends without one (`:842-844`). A corrupt record is skipped without a log line (m6); the latest-mission sort has a one-second tie (m9).
3. Thinking tiers: rounds, max tokens and history window are applied in `coding_chat` (`website_service.py:2963-2964`, `:3058`, `:3064`). Widths are filled with `setdefault`, so a model that sends its own `k`, `candidate_k` or `hops` keeps it; `candidate_k` is not in the `memory_search` schema (`memory_service.py:94-108`) but the memory service reads it (`:951`). Bubba fallback cannot be fooled on a non-loopback URL: upstreams are validated at start (`website_service.py:1625-1635`) and the check is `:2805-2813`. No tier turns memory off; all five tiers have a positive width and only Ultra and Bubba add memory and graph on an Auto pick. The only tool surprise is Ultra and Bubba checks getting memory and graph while read-only (m8).
4. Themes: no hardcoded colour is left in `styles.css` rules, `index.html` or `app.js` (my scan and the test agree). Every colour variable used in CSS, `app.js` and the CodeMirror bundle is defined in both `:root` and `:root[data-theme="dark"]` (127 colour variables each); the three font variables live only in `:root` and inherit. CodeMirror variables are all defined in both themes. `theme-boot.js` is in `<head>` before `/styles.css` with no defer or async, and `index.html` is the only HTML page, so it runs before first paint. No inline script and no `on...=` handler exists; the `onclick:` keys in `app.js` are wired by `addEventListener` in `el()` (`app.js:135-151`); the CSP is unchanged and allows only same-origin scripts. Colours that break in one theme: the fixed chart bar hexes in dark mode (m10) and three light CodeMirror syntax colours (m11). No rule was found that only works in light mode. One cosmetic leftover: the light `--accent-soft/mid/line`, `--mark-bg` and `--accent-mid` values still use the old accent base `rgba(195, 65, 28, ...)` while `--vermilion` is now `#b83b17` (`styles.css:61-65`, `:66-68`).
5. Cross-cutting: the six mission routes take only a JSON body or `?id=`, validate the project id through `workspace.project_record` (`coding_mission.py:121-125`, `:152-158`, `:216-219`), and register `mission_id` only through `_read_record` (m7). The missions folder is under `data_dir`, and `_static_target` blocks `api`, `admin` and `data` as the first path part (`website_service.py:3705-3712`), so `/data/...` stays 404. The streamed write route (`read_json_object_to_file`, `service_guard.py:1263-1400`) writes to `website/data/coding/tmp` (`coding_workspace.py:567`), removes the temp file in `finally`, and enforces the cap. No key or secret is logged on the new routes or in mission events; logs carry goal text and tool names only. No name other than Bubba/MrBubba appears in the audited code or the three reports. No drive path is hardcoded in the audited code. One safety note on default chat lookup (M1) and one on `cancel_active` listing mission owners (m5).
6. Fresh machine: the new module and `theme-boot.js` are plain stdlib and static files with no new dependencies; config defaults exist in `coding_workspace.py:50-95` if `config/coding.json` is missing; mission folders and the temp folder are created on demand; `website/vendor/codemirror.bundle.js` is committed. Nothing here should fail on a fresh machine. Checks that overstate their proof are listed above.

## Count by rank

- Blocker: 1
- Major: 4
- Minor: 11
- Note: 6

## The three worst

1. B1: a mission planning or check call can still write, rename or delete files with auto approval because the read-only filter is on the sent tool list but not on the dispatch or on `run_file_tool`.
2. M1: the mission chat id becomes the project's coding chat through the history route, showing mission prompts as the user's chat and sharing `ask_once` approval scope between mission and user chat.
3. M2: fine-tune start and export never check the shared service lock, so they can run on the GPU while a mission holds it, contrary to the pass 100b report.
