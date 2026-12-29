# 10 — Swarm Audit B, Round 2: Tests and Evidence after Fix Pass 1

Date: 2026-12-21. Read-only. No GPU, no model load, no service start or stop, no live DB write. I read files and logs only.
Scope: re-audit the fix pass 1 test claims, the test scripts behind them, the backup / hash / "0 E:" claims, and the round 1 findings.

## 1. Claimed results against logs

All five JSON logs exist under `logs/` and were written at 2026-12-20 19:54:31–39, after the last code edits of the pass (files at 19:54:06–30). So the logs are current. But four claimed counts are wrong, one check is not a real boolean, and one test has no log at all.

| ID | Severity | Claim | What the log shows | Why it matters | Fix |
| --- | --- | --- | --- | --- | --- |
| R1 | **FAIL** | `phase9-service-guard-test.json` 28/28 | Log has **26** checks, all true, `pass: true`. The script contains no other checks. | The reported count is 2 too high. A reader cannot match the claim to the log. | Correct the count to 26/26 in the fix report, `Phase 9 - Log.md` §14 (line 785) and `Decision - Paths and Setup.md`. |
| R2 | **FAIL** | `phase9-memory-tools-test.json` 21/21 | Log has **19** checks, all true, `pass: true`. | Same cause: count includes no extra checks. Reported count is 2 too high. | Correct to 19/19 in the report, `Phase 9 - Log.md` §14 and `Decision - Paths and Setup.md`. |
| R3 | **FAIL** | `phase8_smoke.py` 33/33 | Log has **31** checks, all true. The script defines 31 checks. | False count. Also `Decision - Paths and Setup.md:29` and `Phase 9 - Log.md:789` repeat 33/33; Benchmarks still says 31/31. | Correct to 31/31 everywhere. |
| R4 | **FAIL** | `phase9-config-validate-test.json` 17/17 (fix report); 16/16 (`Decision - Paths and Setup.md:28`) | Log has **18** checks, all true. `Phase 9 - Log.md:785` just says PASS. | Three different counts for one log. | Use 18/18 in every place. |
| R5 | **FAIL** | `phase9-paths-web-test.json` 12/12 | Log has 12 keys: **11 are `true`**, and `get_paths_has_root_and_labels` is the string `"the project root"`. `pass` is true only because a non-empty string is truthy. The script line `(a == b or a)` returns the path, not a boolean. | The check never fails when the path is non-empty, and it does not check labels at all. "12/12" is not 12 true checks. | Make the check return `True`/`False` and test the label text. Then rerun and re-count. |
| R6 | **FAIL** | `phase2_vault_check.py` 0 unresolved links | **No log exists.** `logs/` has no `phase2_vault_check*` file. `Decision - Paths and Setup.md:33` says "run output in this pass log", but `Phase 9 - Log.md` only has the one-line claim at line 789. | A claimed result with no evidence file. The 0 is unverified. | Save the script output to `logs/phase2-vault-check.txt` and link it; then quote the counts. |

Passed claims that do match their logs:

- `phase9_graph_tools_test.py` 16/16: log has 16 checks, all true.
- `phase8_logic_check.py` 20/20: log `logs/phase8-logic-check.json` has 20 checks, all true, at 19:54:40.

## 2. Test script review: where a pass can be empty or weak

| ID | Severity | Where | Problem | Test to add / fix |
| --- | --- | --- | --- | --- |
| W1 | **WARN** | `scripts/phase9_service_guard_test.py` | (a) `graph_website_origin_ok`, `memory_website_origin_ok`, `jspace_website_origin_ok` pass on `st in (200, 400)`. A 400 from a bad tool argument also counts as pass. (b) The `live_*_db_unchanged` checks hash only `memory.db` / `graph.db`, not `-wal`. SQLite can change only the WAL file. (c) The logs record only `true/false`, no hash value. | Assert `st == 200` and check the JSON body (`ok` / expected field). Hash `*.db` and `*.db-wal`, and write both hashes to the log. |
| W2 | **WARN** | `scripts/phase9_memory_tools_test.py` | The edit and delete paths are called on the manager object (`mgr.update_fact`, `mgr.delete_fact`) with `mgr.embed` replaced by a lambda (`[0.1, 0.2, 0.3, 0.4]`). The HTTP service is only probed for 403 and 415 on `/tools/memory_update`; the HTTP 200 path for `memory_update` and `memory_delete` is never called. | Add an HTTP test that posts a real `memory_update` and `memory_delete` to a temp memory service and checks the 200 body and the temp DB. |
| W3 | **WARN** | `scripts/memory_service.py` (`update_fact`, `delete_fact`) | No test checks search or recall after an edit or delete. `update_fact` changes `facts.text`, `chunks`, and graph node labels, but leaves `raw.text` and the entity links from the old text. `delete_fact` removes the fact, chunks and graph nodes/edges, but leaves `raw`, `episodes`, `summaries` rows and `entities.mentions` counts. | With the real embed model on a temp DB: save a fact, update it, run `memory_search` and check the new text is found and the old text is not; delete it and check search/recall no longer returns it. Decide in the plan if orphan `raw`/`episodes` rows and stale entity counts are acceptable. |
| W4 | **WARN** | `scripts/website_service.py:64–80` (`SYSTEM_PROMPTS`) | The website chat prompt tells the model to use `memory_save` and `memory_search` only. It gives no instruction for `memory_update`, `memory_delete`, `graph_add_note` or `graph_add_link`. Tools are pulled from `/tools`, so the model can see them, but the prompt gives no reason to call them. | Add one sentence for each edit/delete/add tool to the prompts, then test model-driven calls (see list in section 5). |
| W5 | **WARN** | Round 1 WARN 5 (clean-stop ownership checks in helpers): `scripts/phase9_clean_stop_part3.py` fixed, others not | `part3` now excludes its own PID, its parent, and its own name. The Python process check in `part3` (and in `part2a`, `part2b`, `mem_end`, `jspace_fix`) excludes only `os.getpid()`. The PowerShell blocks in `part2a:83`, `part2b:88`, `mem_end:82` exclude only `$me`, not the parent. A helper started from another Python test would count or kill its parent. | Put one shared helper function in a module and test it: start a dummy parent Python that launches the clean stop, assert `py_other` is 0 and the parent survives. Use it in all helpers. |
| W6 | **WARN** | Round 1 WARN 7 (memory input clamps): `scripts/memory_service.py:606,714–720` | Good: `service_guard.read_json_object` now caps the body at 2,000,000 bytes and requires a JSON object for all three services. Still open: `k` and `candidate_k` are read with `int(req.get(...))` and not clamped (negative or huge values accepted). `entities` is iterated without a type check, so a string gives one entity per character. | Clamp `k` and `candidate_k` to 1–50, and require a list for `entities` and `triples` (return 400 otherwise). Add checks to `phase9_memory_tools_test.py`. |

## 3. Backup, "0 E:" and live DB hash claims

| ID | Severity | Claim checked | Result |
| --- | --- | --- | --- |
| N1 | **NOTE** | Backup in `backups/slot2/2026-12-21` | **True.** Contents match `logs/phase9-fixpass1-backup-check.txt`: vault 44 files / 1,138,112 B; scripts 83 / 1,199,669 B; config 24 / 64,958 B; website 4 / 85,611 B; no `config/paths.json`, no `bubba_paths.py`, no `service_guard.py`; `du -sk backups` = 12,757 KB. Rotation: before the pass slot2 held the 2026-12-19 Ornith long-read copy; slot2 and slot3 are both dated 2026-12-19, so "slot2 was the oldest" is plausible from the README but cannot be proved from folder dates alone. The backup folder date (2026-12-21) is one day after the record time (2026-12-20 19:20). No defect; the record is consistent. |
| N2 | **NOTE** | Live config has "0 E:" text | **True for the live generated config.** `config/llama-swap.yaml` is 5,565 bytes and has 0 matches for the project drive (matches the Decision note). The whole `config/` folder has 1 match: `config/paths.json:3` `"root": "the project root"`, which is the intended user root. The test `generated_header_no_hardcoded_e` only looks for the exact string the project drive; lowercase or other spellings are not checked (low risk). |
| N3 | **NOTE** | Live `memory.db` and `graph.db` hashes unchanged | **True.** Current hashes: memory `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, graph `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. Both match the 19:20 record and the clean-stop values. Both `-wal` files are 0 bytes (empty-file hash). The test logs record only `true`, not the hash; see W1. |
| N4 | **NOTE** | Logs are current for the pass | **True.** Scripts and website files were last edited at 19:54:06–30; the five test logs were written at 19:54:31–39, the Phase 8 logs at 19:54:40–52. Test temp dirs under `tmp/` were removed (none left). |

## 4. Round 1 findings: status

| Round 1 ID | Status | Proof / reason |
| --- | --- | --- |
| C1 FAIL quiet Modes A–D 4/4 | **OPEN** | `Benchmarks.md:454,466,1004` still quote the overwritten 11:33 pass with no log. Not touched by fix pass 1. |
| C2 WARN Ornith XML detector / wording | **PARTLY CLOSED** | Detector fixed (`scripts/phase9_preflight.py:170–175` now checks `<function_calls` and `</function_calls`; unit checks in `logs/phase9-config-validate-test.json` true). Wording fixed in `Phase 9 - Log.md:82` and `Decision - Paths and Setup.md`. Pre-flight was not rerun (no new `logs/phase9-preflight.json`), so no live evidence yet. |
| C3 WARN quiet plan 11:48 overwritten | **OPEN** | `Benchmarks.md:439` still quotes the overwritten pass. |
| C4 NOTE cap4096 file not named | **OPEN** | No `cap4096` mention in `Benchmarks.md` found. |
| C5 NOTE Phase 5 two GPU fields | **OPEN** | `Benchmarks.md:277` still shows 1521 without naming the field. |
| G1 FAIL Mode B over 11250 MiB | **OPEN** | No rerun. The mark is still 11250 in the Mode scripts; Mode B config unchanged (`bubba-9b` MTP on, 32k). |
| G2 FAIL crash/restart persistence | **OPEN** | No new test script or log after 19:20. Existing clean-stop scripts only check files/hashes. |
| G3 FAIL graph/memory update/delete missing | **PARTLY CLOSED** | Implemented in `scripts/graph_service.py` (4 new tools), `scripts/memory_service.py` (`memory_update`, `memory_delete`), `config/graph.json`, `scripts/router.py`, generator and website (dynamic `/tools` pull). Tested no-model: graph 16/16, memory 19/19 (embed stubbed). Open: real embed model edit/delete, HTTP 200 path for memory edit/delete, search after edit/delete, model-driven use (see W2, W3, W4). |
| G4 FAIL model-driven graph add/link | **OPEN** | No model test. Also covers new graph/memory tools. |
| G5 WARN RAM climb / Mode B RAM | **OPEN** | `Phase 9 - Log.md:688` still only a watch note; no soak test. |
| G6 WARN live error paths | **OPEN** | Only the old offline smoke (31/31). No live service-down / swap-down / timeout test. |
| G7 WARN real phones / browsers / 320 px | **OPEN** | No browser log after the fix pass. New six-tab row at 320–375 px untested. |
| G8 WARN concurrency | **OPEN** | No new test. |
| G9 WARN graph chats Modes B/C/D | **OPEN** | No new test. |
| G10 WARN website chat matrix per mode | **OPEN** | No new test. |
| G11 WARN Ornith coding task on Mode B | **OPEN** | No new test. |
| G12 WARN memory/graph near-capacity | **OPEN** | Limits exist in code (`graph_service.py:544–545,590–591`) but no test. |
| G13 NOTE Ornith edge loop fallback | **OPEN** | No model rerun. |
| G14 NOTE concurrent/interrupted writes | **OPEN** | No test. |
| G15 NOTE optional 261k J-Space task | **OPEN** | Optional; not run. |

Round 1 totals: **0 CLOSED, 2 PARTLY CLOSED (C2, G3), 18 OPEN** (plus round 1 WARN 5 and WARN 7 from the code audit: both PARTLY CLOSED, see W5 and W6).

## 5. Still not covered at all

None of these has a test or log in fix pass 1:

1. Folders tab (06) never clicked in a browser. API is tested (`logs/phase9-paths-web-test.json`, with the R5 false check); `website/index.html`, `app.js`, `styles.css` changed at 19:54 and 19:38 with no browser run.
2. Six-tab row at 320–375 px never measured. The old five-tab check and the 1 px overflow note (`Phase 8 - Website.md:98`) no longer match the new six-tab HTML/CSS.
3. Launchers `Start-Bubba.cmd` / `Stop-Bubba.cmd` (`scripts/start_bubba.py`, `scripts/stop_bubba.py`) never executed. No log exists.
4. Model-driven calls of `memory_update`, `memory_delete`, `graph_add_note`, `graph_add_link`, `graph_update_*`, `graph_delete_*` never tested (and the website prompt does not mention them, W4).
5. Memory edit and delete with the real embed model on a temp DB never tested (embed was stubbed, W2/W3).
6. Crash and restart persistence never tested (write → stop → restart → read; kill mid-write) for memory, graph and J-Space.
7. Mode B 11250 MiB mark never rerun; no change to config or mark, no quiet-desktop log.
8. Clean-stop ownership checks (WARN 5) and memory `k` / `candidate_k` / `entities` clamps (WARN 7) are only partly fixed and have no test.
9. Open round 1 gaps G4–G14 above: live error paths, concurrency, graph chats in B/C/D, website chat matrix per mode, Ornith coding on Mode B, near-capacity, Ornith #32348 tool-loop fallback.

## 6. Ordered list for one GPU pass (one model load at a time)

Run the no-model steps first. Then load one model set at a time, run every test for that load, and stop cleanly before the next load.

1. **No model** — Fix the six evidence faults: R1–R4 counts in docs, R5 boolean check and label check in `phase9_paths_web_test.py`, R6 save `phase2_vault_check.py` output to a log. Rerun the no-model tests after the edits.
2. **No model** — Fix W5 (shared clean-stop ownership helper) and W6 (clamp `k`, `candidate_k`, require list for `entities`/`triples`); add unit checks for both to the no-model tests.
3. **No model** — Browser check of the Folders tab: open tab 06, Browse, pick a folder, Save (temp paths file), error on bad path; screenshot; zero console errors. Same run: six-tab row at 320, 360, 375, 1280 px; check `scrollWidth <= innerWidth` on every tab; fix the 320 px overflow.
4. **No model** — Persistence and restart on temp copies: write a graph note + link and a J-Space workspace; stop; restart; read back. Then kill mid-write and check SQLite integrity and JSON file; repeat for graph limits (2000 notes / 8000 links refusals).
5. **No model** — Error-path API checks with services down (already partly in smoke); add a missing-tool-service call through the website loop with llama-swap stopped and check the error text and time.
6. **Launchers, no model load** — Run `Start-Bubba.cmd` (starts the three tool services, website and llama-swap, no model loaded), check `/health` on 8080/8084/8087/8088/8089, then run `Stop-Bubba.cmd` and check all five ports close and no llama process stays. Log both.
7. **Load Mode A (4B + slot, plus memory pair on GPU)** — (a) 50-turn tool-chat RAM soak with per-process sampling (G5); (b) model-driven `memory_save`, `memory_update`, `memory_delete`, `memory_search` on a temp DB with the real embed model, and search-after-edit/delete checks (W2, W3, G4); (c) model-driven `graph_add_note` + `graph_add_link` on a temp graph copy, then `graph_get` read-back (G4); (d) website chat matrix: plain, memory, graph, J-Space, 3 runs each; (e) kill one tool service mid-chat, kill llama-swap mid-chat, force a timeout, then recover (G6); (f) 3–5 concurrent chats from two browser sessions (G8); (g) memory write → stop → restart → recall on temp DB (G2).
8. **Load Mode B (Ornith + 4B coding, MTP on)** — (a) quiet-desktop budget rerun: record desktop baseline and net VRAM, compare with 11250 and RAM 19.2 GB; decide mark or config change (G1, G5); (b) Ornith coding task, 3 runs thinking off + 1 run thinking on, record passes/lines/time/flags (G11); (c) graph two-hop plan chat, 3 runs on temp graph copy (G9); (d) website chats in Mode B (part of G10).
9. **Load Mode C (Ornith 256k long)** — (a) graph two-hop chat, 3 runs (G9); (b) website chat matrix in Mode C (G10); (c) rerun Ornith #32348 edge prompt thinking off/on and the website tool-loop fallback; confirm the fixed detector flags the XML block (C2, G13).
10. **Load Mode D (4B 256k + slot)** — (a) graph two-hop chat, 3 runs (G9); (b) website chat matrix in Mode D (G10); (c) optional J-Space multi-step task at 261k (G15).
11. **Any one load or no model** — Concurrent/interrupted writes (G14): parallel save + search on temp copies and kill during a write; check integrity and counts. This fits beside step 7(g).
12. **After all runs** — Update the round 1 status table with the new logs; keep the Mode B FAIL and every kept failure visible.

## 7. Verdict

**NOT CLEAN** — new findings: **FAIL 6, WARN 6, NOTE 4**; round 1: 0 closed, 2 partly closed, 18 open.
