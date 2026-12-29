# 18. Swarm audit round 7 — code (2026-12-21)

Read-only audit of `the project root` at HEAD `a1068a4` (fix pass 6 commits `18479ba`, `a1068a4`; tree clean, no remote, nothing pushed). No GPU work, no model load, no stack start. The one file written is this report. Suites ran one at a time with `python -B`.

**Verdict: CLEAN — 0 FAIL / 1 WARN / 4 NOTE (new).**
Previous round-6 code findings are all fixed. Round-4 items N1, N7, N8 and N18 stay OPEN; N9, N14 and N17 stay PARTLY; the `ConnectionAbortedError` item stays OPEN (not isolated).

One suite failed once in this audit and passed twice on rerun: memory tools, first run exit 1 at the check after `http_bad_host_403`; rerun and third run PASS 68/68 (see NOTE 4).

## 1. Fix pass 6 claims checked against the live tree

| Claim in `17-fix-pass6.md` | State | Evidence (file:line) |
| --- | --- | --- |
| J-Space step text over 8,000 chars refused with HTTP 400, not cut | **Verified** | `scripts/jspace_service.py:14-17` docstring; `:164` limit 8,000; `:335-336` raises `ValueError`; `:519-520` maps `ValueError` to 400. Guard checks 8,001 → 400 and 8,000 stored whole: `scripts/phase9_service_guard_test.py:188-203`; guard 43/43 PASS. |
| J-Space 200-workspace cap prunes oldest file and reports `pruned_workspaces` | **Verified** (new WARN 1 below) | `scripts/jspace_service.py:231-251` `_oldest_workspace`; `:275-289` prune loop, `pruned_total += 1`, log `prune workspace=...`; `:312-314` reply fields; `:398` stats `pruned_total`. Guard runs with `max_workspaces=2` (`phase9_service_guard_test.py:147,205-215`); guard 43/43 PASS. |
| Memory `memory_update` text capped at 2,000 and shared `clean_tags` used by save and update | **Verified** | `scripts/memory_service.py:219` `MAX_FACT_CHARS=2000`; `:252-270` `clean_tags` (None → `[]`; must be list; ≤50 items; each non-empty string ≤200 chars); update: `:1210-1213` text cap 2,000 and `clean_tags` on tags, `:1224-1225` updates tags only when given; save uses the same function at `:792`. Memory suite has 5 update 400 checks (`phase9_memory_tools_test.py:199-203`) and PASS 68/68. |
| Graph `hops` and `k` accept only a true integer (not bool, string or float) | **Verified** | `scripts/graph_service.py:759-770` `_hops`; `:815-823` `k`; raises `ValueError`. Graph suite checks bool hops, bool k, string hops, float k → 400 (`phase9_graph_tools_test.py:109-118`); graph 20/20 PASS. |
| `Stop-Bubba.cmd` passes the stop script exit code | **Verified** | `Stop-Bubba.cmd:10-17`: `if errorlevel 1` prints a failure line, pauses, `exit /b 1`; `exit /b 0` only on success. Read only; not executed (it would act on the live desktop). No other script calls it; `START.md` only says to double-click it. |
| Per-process temp folders and ports in Phase 9 suites; per-run log writes | **Verified in part** (N2, N3) | Guard: `scripts/phase9_service_guard_test.py:23-37` (`_phase9_guard_test_<pid>`, ports 20000+ offset), `write_out` `:33-37`. Memory: `phase9_memory_tools_test.py:28-39`; graph: `phase9_graph_tools_test.py:22-33`; paths web: `phase9_paths_web_test.py:25-36`; config: `phase9_config_validate_test.py:30-40`; stop ownership: `phase9_stop_ownership_test.py:27-36`; logic temp config: `phase8_logic_check.py:16-25,103`; smoke log write: `phase8_smoke.py:22-29,256-257`; vault log: `phase2_vault_check.py:216-220`. Residuals: NOTE 2 and NOTE 3. |
| Per-PID stop-ownership folder | **Verified** | `scripts/phase9_stop_ownership_test.py:28-36`; stop 26/26 PASS. |
| `phase8_clean_stop.py` opens live DBs with `mode=ro&immutable=1` | **Verified** | `scripts/phase8_clean_stop.py:112-113` (graph) and `:137-138` (memory). Static check `scripts/phase9_stop_ownership_test.py:290-293`; stop 26/26 PASS. |
| Docs rows in section 3 (5,911 bytes, README order, C1/C4/C5, counts, J-Space note) | **Verified** (spot check) | 5,911 bytes in `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:37,108` and `vault\80 Work on the project\Logs\Phase 9 - Log.md:780,808,945`; README order `README.md:21-22`; `Benchmarks.md:298,316,1043`; `Start Here.md:49`; `Phase 9 - Tests and Benchmarks.md:26`; `vault\40 J-Space\J-Space.md:38,83,263-265`. Vault check 0 missing log refs and 0 forbidden-name hits. |
| Git records | **Verified** | `git log --oneline -3`: `a1068a4`, `18479ba`, `7574919`; author `MrBubba <mrbubba@localhost>`; no remote. |

## 2. Earlier open items

| Item | State | Evidence |
| --- | --- | --- |
| Round-6 C-WARN-1, C-WARN-2, C-WARN-3, C-NOTE-1, C-NOTE-3, C-NOTE-4, T-WARN-1, T-WARN-2, T-WARN-3 | **CLOSED** | Section 1 rows; all suites pass; doc lines checked. |
| Round-6 C-NOTE-2 shared temp/ports/logs | **PARTLY** | Phase 9 guard, graph, memory, config, paths, stop, logic, vault and stop logs use per-PID temp folders, ports and atomic log writes. Residual: `phase8_smoke.py` still uses fixed website port 8089 and fixed log name (NOTE 2), and `phase9_jspace_fix_check.py` still uses fixed port 8087 and fixed temp names (NOTE 3). |
| Round-4 N1 router availability is config-only | **OPEN** (by design) | `scripts/router.py:40-63` docstring says `available` does not probe HTTP; `:148-150` built once at import. Matches documented behavior. |
| Round-4 N7 memory delete orphan rows / update no summary refresh | **OPEN** | `scripts/memory_service.py:1199-1245` `update_fact` edits the fact, chunks, labels and optional tags only; no summary refresh or entity re-extract. `:1247-1269` `delete_fact` removes graph nodes/edges, chunks and the fact row; `raw`, `episodes`, `summaries`, `entities` and `searches` rows stay. |
| Round-4 N8 memory search reads all chunks; no retention | **OPEN** | `scripts/memory_service.py:956-960` selects every chunk with `ORDER BY c.id`; no prune path for `searches`, `episodes`, `raw`, `facts` or `chunks`. |
| Round-4 N18 old Phase 3–6 scripts keep folder/model literals | **OPEN** | `scripts/phase2_common.py:22-29` (`ROOT / "models"`, `"logs"`, `"tmp"`, model file literal); `scripts/phase6_common.py:21-22` (`SERVICE_PORT = 8087`, memory URL port literal). Not in the Start/Stop path. |
| Round-4 N9 WAL read-only handling | **PARTLY** | The round-6 residual `phase8_clean_stop.py` is CLOSED (`:112-113,137-138`). Plain `mode=ro` live-DB reads remain in the clean-stop helpers and graph helper, which delete sidecars afterwards: `scripts/phase9_clean_stop_part2b.py:180`, `scripts/phase9_clean_stop_part3.py:176`, `scripts/phase9_clean_stop_jspace_fix.py:193`, `scripts/phase9_graph.py:88`. Services use `PRAGMA query_only=ON` by design (`scripts/website_service.py:620-623`). Not the larger policy fix. |
| Round-4 N14 vault check skips unknown suffixes / line-by-line scan | **PARTLY** | `scripts/phase2_vault_check.py:71-72` `TEXT_EXT`; `:88,108` skip unknown suffix; line-by-line loop around `:178`. Drift floors present (`:35-39,195-201`); vault 7/7 PASS. |
| Round-4 N17 commit attribution mismatch (historical) | **PARTLY** | Old pass record is history and is not rewritten. Current history is correct: `git log` shows only `MrBubba <mrbubba@localhost>` commits, tree clean except this batch's new audit reports. |
| One `ConnectionAbortedError` in the first new J-Space guard check (fix pass 6) | **OPEN** (not reproduced) | Guard passed every run in this audit (43/43; two fresh runs plus reruns). This audit saw one different transient: memory suite first run failed once at the next check, then passed 68/68 twice (NOTE 4). Cause not isolated. |

## 3. Findings

### WARN

#### W1. WARN — J-Space prune deletes a workspace a caller may still hold

- **Where:** `scripts/jspace_service.py:231-251` (`_oldest_workspace`), `:275-289` (prune loop in `open_workspace`), `:209-213` (`_load` raises `WorkspaceNotFound` → 404 at `:521-522`).
- **Why it matters:** When the folder is at the cap (200 by default), `jspace_open` deletes the oldest workspace file immediately. There is no age check, no in-use check and no lock held by other callers. A caller that still holds that workspace id (a long task in progress, or a handoff between tools) gets 404 `workspace ... not found` on the next `jspace_write_step` or `jspace_read`, and its saved steps are gone. The reply lists the id in `pruned_workspaces`, but only after the delete. The guard test proves the cap and the report, not the safety of a held workspace.
- **Smallest real fix:** Keep the prune, but only delete a workspace that has been idle for a set grace time (for example `updated` older than N minutes, or `updated` older than the new task start). If no workspace is old enough, refuse `jspace_open` with a clear 409/400 error and do not delete. Add one guard check: a freshly updated workspace is not pruned.

### NOTE

#### N1. NOTE — `requested_workspace_existed` can be wrong after prune

- **Where:** `scripts/jspace_service.py:289` computes `requested_in_use` after the prune loop; `:292` then reuses a requested label that was just deleted; `:312` reports `requested_workspace_existed` from that post-prune value.
- **Why it matters:** A caller that asks for a label that equaled the pruned victim gets `requested_workspace_existed: false` even though the same id is in `pruned_workspaces`, and that old id is then reused for a new workspace. This can hide the loss from a client that reads both fields.
- **Smallest real fix:** Record the set of pruned ids, and exclude or report a requested label that was pruned (for example set `requested_workspace_existed = true` and add `requested_workspace_pruned = true`, or never reuse a pruned label in the same call).

#### N2. NOTE — Phase 8 smoke test still uses a fixed port and fixed log name

- **Where:** `scripts/phase8_common.py:21-22` (`SERVICE_PORT = sg.PORTS["website"]`, port 8089), `:43-45` default log names; `scripts/phase8_smoke.py:44-52` (`stack_ports_free` check), `:68` fixed log name `phase8-smoke-website.stdout.log`.
- **Why it matters:** Two smoke runs cannot run at the same time: the second sees port 8089 open and refuses at `stack_ports_free`. So the "two suites can run at once" claim in fix pass 6 does not cover smoke, and a smoke run plus a live website on 8089 also refuses.
- **Smallest real fix:** Use the same per-PID port and per-PID log name pattern as the Phase 9 suites for the smoke run (or state in the report that smoke is always serial).

#### N3. NOTE — `phase9_jspace_fix_check.py` keeps fixed port 8087 and fixed temp names

- **Where:** `scripts/phase9_jspace_fix_check.py:19-40` (`TMP_DIR`, `TMP_CFG`, `OUT_*`, `SERVICE_LOG`, `REQUEST_LOG`, `BASE = http://127.0.0.1:8087`), `:55` sets port 8087.
- **Why it matters:** This helper is not one of the nine suites, but two runs collide on the same folder, port and logs, and it conflicts with a live J-Space service on 8087.
- **Smallest real fix:** Add a `--pid` or PID suffix to the folder/log names and pick a free loopback port, or mark the script manual-only in its docstring.

#### N4. NOTE — Transient HTTP connection failure in the no-GPU suites; weak diagnostics

- **Where:** `scripts/phase9_memory_tools_test.py:50-61` (`request`, no retry), `:144-149` (the request after `http_bad_host_403`), `:380-382` (handler stores only type + message in `res["error"]`, check `error=False`); `scripts/phase9_service_guard_test.py:51-61` (`request`, no retry), `:220-222` (same handler).
- **What happened here:** Memory suite run 1 (13:40:38) exited 1 after `http_bad_host_403: True`: `error: False`, `RESULT: FAIL`. The next request (`http_bad_origin_403`) never set its check. Rerun at 13:41:55 PASS 68/68, third run PASS 68/68. Guard run 13:40:29 PASS 43/43, rerun PASS 43/43. The failed run's JSON error text was overwritten by the rerun, and the console copy prints only `error: False`, so the exception type is lost.
- **Why it matters:** This is the second suite to show a one-off connection-level failure (fix pass 6 saw `ConnectionAbortedError` in guard). It is likely a test-harness race on Windows loopback, not a product route, but a flaky suite hides real failures and costs reruns. The suite also throws away the evidence needed to fix it.
- **Smallest real fix:** In both tests, print `res.get("error")` and the traceback on failure, and add one short retry in `request()` for connection errors (`ConnectionAbortedError`, `ConnectionResetError`, `RemoteDisconnected`) only. On repeated failure, include the child service log tail.

## 4. Regression checks from the task

- **Prune deletes a held workspace?** Yes, see W1.
- **`clean_tags` rejects valid old input?** No. The rules match the old save path (None → none; list; ≤50 items; each non-empty string ≤200 chars; strips whitespace). Update now applies the same rules as save. Tags `None` / absent still means "leave tags unchanged" in update. Memory suite 68/68 PASS, including 5 new 400 checks (`phase9_memory_tools_test.py:199-203`).
- **Integer check breaks graph callers or tests?** No. All callers and tests send JSON integers; graph suite 20/20 PASS, including the 4 new 400 checks (`phase9_graph_tools_test.py:109-118`).
- **Exit-code change breaks a caller or doc?** No. Only `START.md` mentions `Stop-Bubba.cmd`, and only as a double-click step; no script calls it. The change is in `Stop-Bubba.cmd:10-17`.
- **Can two suites run at once?** Mostly for the Phase 9 suites: per-PID temp folders, per-PID log temp names and per-PID loopback ports. Limits: smoke still uses fixed port 8089 and fixed log name (N2); `phase9_jspace_fix_check.py` fixed port 8087 (N3); port offsets are `(pid % 700) * 40`, so two runs whose PIDs match mod 700 can collide (low chance); runs of the same suite still share the same JSON log path, so the last writer wins (bytes are not mixed, but the earlier log is lost). No two suites were run at the same time in this audit.

## 5. Suites, validate, live state

Sequential runs, 2026-12-21 (machine clock):

| Suite | Result | Count | Log |
| --- | --- | --- | --- |
| Service guard | PASS (run 13:40:29; rerun PASS) | 43/43 | `logs\phase9-service-guard-test.json` |
| Graph tools | PASS (13:40:36) | 20/20 | `logs\phase9-graph-tools-test.json` |
| Memory tools | **FAIL exit 1** (13:40:38, `error: False` after `http_bad_host_403`), then **PASS** (rerun 13:41:55 and third run) | 68/68 on both passes | `logs\phase9-memory-tools-test.json` |
| Config validate | PASS (13:40:38) | 79/79 | `logs\phase9-config-validate-test.json` |
| Paths web | PASS (13:40:39) | 40/40 | `logs\phase9-paths-web-test.json` |
| Stop ownership | PASS (13:40:44) | 26/26 | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | PASS (13:41:08) | 20/20 | `logs\phase8-logic-check.json` |
| Phase 8 smoke | PASS (13:41:09) | 34/34 | `logs\phase8-smoke.json` |
| Vault check | PASS (after this report) | 7/7 | `logs\phase2-vault-check.json` |

Counts match `17-fix-pass6.md` section 4 (guard 43, graph 20, memory 68, config 79, paths 40, stop 26, logic 20, smoke 34, vault 7).

- `tools\llama-swap\v284\llama-swap.exe -config config/llama-swap.yaml -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Live DBs unchanged: `memory\memory.db` 434,176 B sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 B sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`; no `-wal` / `-shm` files in `memory\` or `graph\`.
- No listener on 8080–8089 after the runs; no Python or llama process left from this audit.
- Vault check result after this report: see the final line below.

## 6. Not checked (needs live stack, GPU, real embed model or browser)

- Live stack start/stop, launcher commands, `Start-Bubba.cmd` / `Stop-Bubba.cmd` execution, live `/health` and `/running` behavior.
- Any real model load, llama-swap request, GPU use, VRAM/RAM measurement or model benchmark.
- Real embed/rerank memory checks: `memory_update` and `memory_delete` parity, orphan-row cleanup (N7), real-embed search recall.
- Model-driven graph tool calls (`graph_add_note` / `graph_add_link` / update / delete), graph tool chats in Modes B/C/D, near-capacity graph storage.
- Website browser checks: Folders tab, six tabs, all widths, unload/chat error paths in a browser.
- Crash/restart and interrupted-write recovery, RAM soak, live concurrency between services.
- J-Space prune behavior with a real long-running caller (W1 is from reading the code and the guard test with `max_workspaces=2`).
- The old helper scripts with literal ports/folders (N18) were not executed.

Final vault check (`python -B scripts/phase2_vault_check.py`, after this report was written): exit 0, `RESULT: PASS`, 7/7; 42 vault notes (1,268,014 bytes); 209 public files scanned (includes this report and another untracked round-7 report present in `GamePlan\`); 1,485 log refs checked, 0 missing; 0 unresolved wikilinks; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/50/1. It rewrote `logs\phase2-vault-check.json`.
