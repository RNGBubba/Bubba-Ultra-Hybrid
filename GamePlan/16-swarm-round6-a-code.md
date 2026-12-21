# 16 — Swarm Audit Round 6 A: Code Re-audit After Fix Pass 5

Date: 2026-12-21. Read-only code audit of HEAD `7574919` (fix-pass-5 commits `19dece1`, `ec72a66`, `7574919`; working tree clean, no remote, nothing pushed). No code, config, data, model, vault note or existing GamePlan file was edited. The only new project file written is this note. No GPU work, no model load, no stack start, no service on 8080–8089. I ran the nine no-GPU suites; they rewrote their own evidence logs under `logs/`. No listener was open before or after; no Python or llama process was left running.

**Verdict: CLEAN — 0 FAIL / 3 WARN / 4 NOTE (new findings).**

Plain words:
- **Guard:** `scripts/service_guard.py`, the shared port map, Host/Origin/Content-Type check and health helpers.
- **Root:** the main folder from `config/paths.json` key `root` (`"."` resolves to the project folder).
- **PID:** the number Windows gives one running process.
- **Sidecar:** an extra SQLite file (`-wal`, `-shm`) beside a database.

Files read for this audit: `GamePlan/README.md`, `01-gameplan.md`, `14-swarm-round5-a-code.md`, `15-fix-pass5.md`, `12-swarm-round4-a-code.md`; `scripts/service_guard.py`, `bubba_paths.py`, `start_bubba.py`, `stop_bubba.py`, `memory_service.py`, `jspace_service.py`, `graph_service.py`, `website_service.py`, `phase3_slot_config.py`, `phase3_common.py`, `phase2_common.py`, `phase5_common.py`, `phase7_common.py`, `phase8_common.py`, `phase8_clean_stop.py`, `phase8_logic_check.py`, `router.py`, `backup.py`, the five `phase9_clean_stop_*` helpers, `phase2_vault_check.py`, the six `phase9_*_test.py` suites, `phase9_jspace_fix_check.py`; `website/app.js`, `website/index.html`; `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `START.md`, `.gitignore`; all `config/*.json`, `config/llama-swap.yaml`; `backups/README.md`; `vault/20 Server and engine/Server and Ports.md`.

---

## Part 1 — Closure table

### Round-5 code items (`14-swarm-round5-a-code.md`)

| Item | State | Proof in live code (file:line) and fresh run |
| --- | --- | --- |
| WARN 1 `backup.py` bad `--date` crashed | **CLOSED** | `backup.py:110-128`: `log_file`, `lines` and `def fail` (line 115) come before the shape check (123-124) and the real-date check (125-128); `fail` writes `RESULT: FAIL` and returns 1. Evidence logs exist: `logs/fix-pass5-backup-baddate.out`, `logs/fix-pass5-backup-baddate2.out`. Not rerun (it would write a log file); checked by code reading. |
| WARN 2 `split_facts` silently dropped facts after 50 | **CLOSED** | `memory_service.py:223-249`: the single end check at 247-248 raises `ValueError` when the split has more than `MAX_FACTS`; call at 761. Tests `phase9_memory_tools_test.py:178` (55-sentence HTTP save expects 400) and `:338-343` (51 raises, 50 passes); memory suite 63/63 PASS. |
| WARN 3 website unload/chat accepted any 200 | **CLOSED** | `website_service.py:134-146` `swap_running_shape`; `unload_models` at 949-1001 requires `/health` ok (952) and `/running` list shape (957-961), sets `ok = post_status == 200 and confirmed` (995), `running` stays `None` when unconfirmed, error text set (999-1002); route returns 200 only when ok, else 502 (`:1178`); `chat` requires health ok and `/running` shape (`:813-821`); browser `website/app.js:828-831` checks `res.ok === true`, `res.running` list and length 0. Paths-web suite 40/40 PASS includes 9 unload/chat checks (`phase9_paths_web_test.py:67-220`). |
| NOTE 1 helpers logged whole-drive used space as backups size | **CLOSED** | All five use `bk.dir_bytes(...)`: `phase9_clean_stop_part2a.py:155`, `part2b.py:231`, `mem_end.py:183`, `jspace_fix.py:322`, `part3.py:224`. Stop-ownership suite 25/25 PASS includes `backups_dir_bytes_matches_walk` (`phase9_stop_ownership_test.py:284`) and the static check at `:275`. |
| NOTE 2 port literals in `phase3_common.py` / `phase2_common.py`; weak `health_ok` | **CLOSED** | `phase3_common.py:32-33` uses `sg.PORTS["llama_swap"]` and `sg.PORTS["model_4b"]`; `phase2_common.py:31` `PORT = sg.PORTS["model_4b"]`; `phase3_common.py:170-179` `health_ok` calls `sg.swap_healthy` on the llama-swap port and `sg.service_healthy` on others. Both files are in `stack_modules` (`phase9_config_validate_test.py:224-226`). Config suite 79/79 PASS. |
| NOTE 3 initial HTML button label | **CLOSED** | `website/index.html:219` "Unload llama-swap models"; `:224` footnote "Unload llama-swap". |
| NOTE 4 memory model flags not checked | **CLOSED** | `phase3_slot_config.py:226-235`: alias must be a non-empty string without newlines or double quotes; flag fields must be lists; `check_flags` called at 234. Tests `phase9_config_validate_test.py:127-132`; config suite 79/79 PASS. |

### Round-4 code items still open or partly open after round 5 (`12-swarm-round4-a-code.md`, status from `14-swarm-round5-a-code.md`)

| Round-4 item | State | Proof in live code (file:line) |
| --- | --- | --- |
| W3 website status/unload accept any 200 | **CLOSED** | `website_service.py:114-126` `health_payload_ok`; `:489-527` `get_llama_swap_state` requires health ok plus `/running` list; `:536-570` `get_service_state` uses `sg.SERVICE_NAMES` and `sg.SERVICE_PORTS`; unload and chat as in round-5 WARN 3 above. |
| N2 generator input weaknesses | **CLOSED** | `phase3_slot_config.py:92-98` `check_flags`; slot 127; Ornith flags/entries 155-187 (entry key shape, name, ctx positive int, mtp bool); memory alias + flags 226-235; aliases written quoted at 439. Config suite 79/79 PASS. |
| N3 `backup.py` date shape, stale stage, README | **CLOSED** | `backup.py:123-128` date checks; stale `.backup-stage-*` prune at 129-131; README record appended at 229-231; `backups/README.md:1-23` rewritten (path from `config/paths.json`, size limit enforced in `scripts/backup.py`, no slot counts). |
| N9 WAL read-only / helper opens / `du` | **PARTLY** (one residual: new NOTE 3) | `du` gone (five helpers listed above). SQLite reads stay `PRAGMA query_only=ON` on purpose; reason recorded at `website_service.py:620-622`; five helpers at `part2a.py:140`, `part2b.py:159`, `mem_end.py:152`, `jspace_fix.py:173`, `part3.py:156`. Residual: `phase8_clean_stop.py:112,136` still opens live DBs with `mode=ro`, the form the fix-pass-5 note says leaves sidecars on this SQLite/Windows build. |
| N10 stale backup README and manual start command | **PARTLY** | README fixed (`backups/README.md:1-23`). The manual start command did not change: `vault/20 Server and engine/Server and Ports.md:41` still starts `llama-swap.exe -config ... -listen 127.0.0.1:8080` with no stdout redirect. Fix-pass-5 says "the manual start command is START.md and was checked by the docs pass"; the old note line is still there. Doc item; not a code fault. |
| N12 memory child ownership details | **CLOSED** | `memory_service.py:493-506` requires the exact `tools/llama.cpp/b13435/llama-server.exe` image path and a non-empty recorded model in the command line; `:468-480` uses `sg.port_owner` and the recorded port; `stop_bubba.py:270-282` requires the exact image path through `_norm` and a non-empty recorded model. Stop-ownership suite 25/25 PASS includes wrong-path, wrong-image and missing-model refusals (`phase9_stop_ownership_test.py:141-149,175-190`). |
| N14 vault check skips unknown suffixes / line-wrapped names | **PARTLY** | Still `TEXT_EXT` only (`phase2_vault_check.py:71,88,108`) and line-by-line scan (`:178`). Drift floors added (`:35-39,195-201`); vault suite 7/7 PASS (42 notes, 203 public files before this note, 1,466 log refs, 0 hits). |
| N17 commit attribution mismatch (historical) | **PARTLY** | Old pass record is history and is not rewritten. New local history is correct: `git log --oneline` shows `19dece1` (fix pass 5), `ec72a66` (record hash), `7574919` (post-audit fixes, HEAD); `git show --stat HEAD` lists the 7 files the report names; `git status --short` is empty. |
| N1 router availability is config-only | **OPEN** (left on purpose) | `router.py:43-63` docstrings say `available` does not probe HTTP; `:148-150` built once at import. Matches documented behavior. |
| N7 memory delete orphan rows / update summaries | **OPEN** (left by design) | `memory_service.py:1196-1241` `update_fact` edits the fact, chunks, labels and optional tags only; no summary refresh or entity re-extract. `:1243-1267` `delete_fact` removes graph nodes/edges, chunks and the fact row; `raw`, `episodes`, `summaries`, `entities` and `searches` rows stay. |
| N8 memory search reads all chunks; no retention | **OPEN** (left by design) | `memory_service.py:952-960` selects every chunk joined to facts/raw and scores in Python (`ORDER BY c.id`); no prune path exists for `searches`, `episodes`, `raw`, `facts` or `chunks`. |
| N18 old phase scripts keep folder/model literals | **OPEN** (left) | `phase2_common.py:24-29` (`ROOT / "models"`, `"logs"`, `"tmp"`, model filename literal); `phase6_common.py:21-23` (`SERVICE_PORT = 8087`, `MEMORY_URL = ...:8084`); old benchmark scripts also keep literal model ports (for example `phase3_final_check.py:35-36`, `phase4_final_check.py:42-74`, `phase5_memory_tests.py:290`). Not in the Start/Stop runtime path. `phase2_common.py:31` `PORT` now comes from the port map. |

Already CLOSED in round 5 and not reopened: round-4 W1, W2, N4, N5, N11, N13, N15, N16.

### Fix-pass-5 claims checked against the live tree

- Commits: `19dece1`, `ec72a66`, `7574919` exist; HEAD is `7574919`; working tree clean.
- Fresh suite counts match `15-fix-pass5.md` section 4 exactly: guard 39/39, graph 16/16, memory 63/63, config 79/79, paths web 40/40, stop ownership 25/25, logic 20/20, smoke 34/34, vault 7/7.
- `tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` exits 0: `config is valid: 7 model(s), 0 peer(s)`.
- The N10 "CLOSED" row is not fully supported by the live vault note (see Part 1, N10 PARTLY).

---

## Part 2 — New findings

### Must fix before publishing (FAIL)

None.

### WARN

#### W1. WARN — J-Space `jspace_write_step` silently cuts step text at 8,000 chars

- **Where:** `scripts/jspace_service.py:293-294` (`if len(text) > self.max_text: text = text[: self.max_text]`); `max_text` comes from `max_text_chars` (`:160`, value 8,000 in `config/jspace.json`).
- **What it does:** a step longer than 8,000 chars is stored cut in half, `ok: true` is returned, and no flag says text was lost. `jspace_open` rejects an over-long task instead (`:240-241`), and memory `save` rejects over-long text (`memory_service.py:756-757`).
- **Why it matters:** J-Space is the tool that stores the model's computed steps. Silent truncation can drop the computed value at the end of a long step while the reply looks successful.
- **Smallest real fix:** reject instead of cut: `raise ValueError(f"text is too long (max {self.max_text} chars)")` (the handler returns 400, line 483), or keep the cut but return `"truncated": true` and log it. Add a no-side-effect 400 check to `phase9_service_guard_test.py` or a J-Space check.

#### W2. WARN — `memory_update` bypasses the fact-text and tags caps that `memory_save` enforces

- **Where:** `scripts/memory_service.py:1208-1210` allows a 8,000-char fact text (save caps each fact at `MAX_FACT_CHARS = 2000`, `:219,237-245,767-768`); `:1220-1221` stores `req["tags"]` as any JSON list with no type, count or length check (save validates 50 items x 200 chars at `:772-790`).
- **What it does:** `POST /tools/memory_update` (and `/memory/update`) can turn a normal fact into an 8,000-char fact and store a tags list of any size up to the 2 MB body cap. Search then returns that long text; `get_fact` returns the unchecked tags. Tests cover only the happy-path update (`phase9_memory_tools_test.py:154-166`), not caps.
- **Why it matters:** the cap contract is only on one write path. A tool call or script can break the fact-size invariant the rest of the service relies on.
- **Smallest real fix:** in `update_fact`, replace the 8,000 check with the `MAX_FACT_CHARS` limit ("text is too long (max 2000 chars)") and validate `tags` with the same helper the save path uses (list, at most 50 non-empty strings, each at most 200 chars). Add two HTTP 400 checks.

#### W3. WARN — J-Space has a 200-workspace cap and no delete or prune path

- **Where:** `scripts/jspace_service.py:248-250` raises `ValueError("workspace limit reached")` when `len(self._files()) >= self.max_workspaces` (200 in `config/jspace.json`); the routes at `:448-468` offer only open, write, read and list, and `config/jspace.json` lists only those four tools. Every `jspace_open` always creates a fresh workspace (Phase 9 fix and `:252-253`).
- **What it does:** when the J-Space folder holds 200 workspace files, every later `jspace_open` returns HTTP 400 with "workspace limit reached". Nothing in the service, tool list or website removes a workspace; the user must delete files by hand.
- **Why it matters:** because `jspace_open` never reuses a workspace, normal tool use fills the folder one task at a time; after that the J-Space tool stops working for a stranger until manual cleanup.
- **Smallest real fix:** add a `jspace_delete` endpoint/tool (validated workspace id, `path.unlink()`, 404 when missing) or an admin prune (for example keep the newest `max_workspaces`); alternatively, when full, delete the oldest workspace file instead of refusing. Add one test: fill past the cap (temporary config with a small `max_workspaces`) and prove the tool still opens.

### NOTE

#### N1. NOTE — `Stop-Bubba.cmd` hides `stop_bubba.py`'s exit code

- **Where:** `Stop-Bubba.cmd:10-12`: `python -B scripts\stop_bubba.py`, then `pause`, then `exit /b 0`. `Start-Bubba.cmd:11-17` does check errorlevel and exits 1 on failure.
- **What it does:** if `stop_bubba.py` exits 1 because stack ports stay open (`stop_bubba.py:365-370`), the wrapper still exits 0. The `[FAIL]` text is printed and the pause holds the window, so a double-click user sees the message, but a script or caller cannot see the failure in the exit code.
- **Why it matters:** the stop check's return code is lost; this matches the item fix pass 5 listed under "Needs the owner" (optional items).
- **Smallest fix:** `python -B scripts\stop_bubba.py` / `if errorlevel 1 ( echo Stop failed: one or more stack ports are still open. & pause & exit /b 1 )` / `pause` / `exit /b 0`.

#### N2. NOTE — The no-GPU suites are not safe to run at the same time

- **Where:** fixed temp folders `scripts/phase9_service_guard_test.py:29` (`tmp/_phase9_guard_test`), `phase9_stop_ownership_test.py:22`, `phase9_paths_web_test.py:30`, `phase9_graph_tools_test.py:22`, `phase9_memory_tools_test.py` (`tmp/_phase9_memory_tools_test`); fixed test ports 18084/18087/18088 (`phase9_service_guard_test.py:111-114`) and 18089 (`phase9_paths_web_test.py:31`); fixed log targets `logs/phase9-*.json`.
- **What it does:** two suite runs at the same time share those folders and ports. Each suite deletes its `TEST_DIR` at start and end, so the other run loses its config files; services collide on the fixed test ports; and both overwrite the same JSON logs.
- **Observed this round:** my first batch at 11:23–11:24 ran while another audit process was running `phase9_stop_ownership_test.py` (`tmp/_audit6` was being written and port 8089 was held by its paths-web test). Three suites failed spuriously: guard crashed with `FileNotFoundError: tmp/_phase9_guard_test/memory.json` at `phase9_service_guard_test.py:189`; stop-ownership failed `kill_all_leaves_foreign_server_alive_no_post` and `recorded_stop_posts_shutdown_to_own_pid`; smoke refused to start because `website:8089` was open. A quiet sequential rerun at 11:28–11:29 passed all nine (Part 4).
- **Why it matters:** the owner's audit loop can run several chats at once; a parallel run produces false FAILs and overwrites evidence.
- **Smallest fix:** make `TEST_DIR` include the process id (for example `tmp/_phase9_guard_test_<pid>`) and pick free ports from one helper (or make the test ports depend on the PID within 18100–18999); or, as a minimal step, take one lock file in `tmp/` for the suite run and fail fast if it is held. Also write per-run log names only if parallel evidence is wanted.

#### N3. NOTE — `phase8_clean_stop.py` still opens the live DBs with `mode=ro`

- **Where:** `scripts/phase8_clean_stop.py:112` (`graph.db`) and `:136` (`memory.db`) use `sqlite3.connect(f"file:...?mode=ro", uri=True)`. Fix-pass-5's note at `website_service.py:620-622` says a `mode=ro` URI open leaves `-shm`/`-wal` sidecars on this SQLite/Windows build, which is why the website and the five `phase9_clean_stop_*` helpers use `sqlite3.connect(...)` plus `PRAGMA query_only=ON`.
- **What it does:** this old clean-stop check is the one reader not switched; it also has no code to remove the empty sidecar files. It is not in the static helper check (`phase9_stop_ownership_test.py:272-278`).
- **Why it matters:** a clean-stop run can leave empty `graph.db-shm`/`-wal` or `memory.db-shm`/`-wal` files beside live databases (no row content change, but stray files appear in the data folders that the other checks assert are clean).
- **Smallest fix:** use the same `sqlite3.connect(str(path))` + `PRAGMA query_only=ON` pattern as the other helpers, or reuse `service_guard`/`backup` read-only helpers, and add `phase8_clean_stop.py` to the `query_only` static check list.

#### N4. NOTE — Graph service accepts a JSON true/false for `hops` and `k`

- **Where:** `scripts/graph_service.py:759-768` `_hops` uses `int(raw)`; `:815-819` `search` uses `int(req.get("k"))`. In Python `int(True) == 1`, so `"hops": true` is accepted as 1 and `"k": true` is accepted as 1. Memory `bounded_int` explicitly rejects bool (`memory_service.py:265-273`; test `graph_lookup_rejects_bool_hops`).
- **What it does:** a wrong-type request is accepted instead of returning 400. No data change, small contract mismatch.
- **Why it matters:** consistency of the tool contracts; a model that sends a boolean gets a silent clamp instead of a clear error.
- **Smallest fix:** reject `isinstance(raw, bool)` in `_hops` and in the `k` parse with `raise ValueError("hops must be an integer")` / `"k must be an integer"`; add one check to `phase9_graph_tools_test.py`.

---

## Part 3 — Checks in the named areas (what is fine)

- **Host/Origin/Content-Type guards:** memory, J-Space and graph share `sg.host_allowed`, `sg.origin_allowed(..., allowed_ports=(sg.WEBSITE_PORT,))`, `sg.content_type_is_json`, `sg.read_json_object` (`memory_service.py:1163-1170,1229-1240`, `jspace_service.py:390-397,428-440`, `graph_service.py:906-913,943-963`); website uses its own port only (`website_service.py:1071-1100`). Guard suite 39/39 checks bad Host, bad Origin, own-port Origin and text/plain on all three services, plus website-origin GET/POST success. No user-controlled path in any request handler.
- **Path handling and hardcoded drives:** no `E:\Bubba` literal in any runtime script, config or `.cmd` file (grep). Start/Stop use `%~dp0`, `bubba_paths.load_paths()` and `config/paths.json` (`start_bubba.py:27-45,136-230`, `stop_bubba.py:31-37`); `config/llama-swap.yaml` uses relative paths and validates. Root `"."` resolves to the install folder (`bubba_paths.py:79-87`). Old phase scripts keep folder literals (round-4 N18, still OPEN).
- **Stop ownership:** recorded PIDs only; exact image path plus script/config check (`stop_bubba.py:118-136`); shutdown POST only after ownership and port-owner check (`:183-205`); memory children require exact `llama-server.exe` image path, recorded model in command line, recorded port and port owner (`stop_bubba.py:250-297`, `memory_service.py:462-506`); corrupt PID values refused (`stop_bubba.py:310-340`). Stop suite 25/25 PASS with a live foreign listener that stays alive.
- **Config generator validation before write:** all six config files load and check hosts, ports against `sg.PORTS`, paths inside root, tool lists and model IDs (`phase3_slot_config.py:110-370`); the new YAML goes to a temp file and `llama-swap -validate` must exit 0 before backup and `os.replace` (`:610-640`); no skip flag (config test `no_validate_flag_rejected`). Generator output equals live config (`llama-swap -validate` exit 0; clean-stop helpers compare SHA-256).
- **One port map:** runtime files (`start_bubba.py`, `stop_bubba.py`, four services, generator, router, website upstreams) use `service_guard.PORTS`/`FIXED_PORTS`; config test `stack_modules_no_literal_ports` covers the six shared helpers including `phase3_common.py` and `phase2_common.py` (79/79). Literal ports remain only in old Phase 3–6 helper/test scripts (round-4 N18, OPEN).
- **Memory and graph tool contracts:** save caps (text 8000, facts 50, fact 2000, triples 100 x 1000, entities 100 x 200, session/source 200, tags 50 x 200), split-fact error over 50, bounded `k`/`candidate_k`/`hops` with bool rejection, graph note/link add/update/delete with 404s and cascade delete, graph hop clamp, path caps. Only the `memory_update` cap gap (new W2) and graph bool acceptance (new N4) were found.
- **Website unload and chat health checks:** fixed as in round-5 WARN 3; browser checks `res.ok` and the confirmed empty running list (`website/app.js:828-831`).
- **Error handling and exit codes:** test suites use `bool(checks) and all(...)` and `sys.exit(main())`; `start_bubba.py` returns 1 when any service fails and `Start-Bubba.cmd` propagates it; `stop_bubba.py` returns 1 if any stack port stays open. The one masked exit code is `Stop-Bubba.cmd` (new N1). Service handlers return JSON 400/403/404/413/415/500/502/503 as appropriate.
- **Resource handling:** service sockets use `LocalHTTPServer` with exclusive bind on Windows (`service_guard.py:57-70`); database connections closed in `contextmanager` (`memory_service.py:336-343`), graph connection closed on shutdown (`graph_service.py:1050-1052`); daemon threads; thread-pool executors used as context managers in status calls.
- **Fresh-clone behavior:** `START.md` steps match the code: one-time `python -B scripts/phase3_slot_config.py`, then `Start-Bubba.cmd`; launcher checks required tool and model files and names what is missing (`start_bubba.py:110-152`); generator failure keeps the old config. No new blocker found in the start path.

---

## Part 4 — No-GPU suites run fresh

All nine were run with `python -B` from the project folder on 2026-12-21 (machine clock). Clean sequential run 11:28:24–11:29:25. No listener on 8080–8089 before or after (`service_guard.port_open` returned `[]`); no Python or llama process left. The first attempt at 11:23–11:24 collided with another audit process (see new NOTE 2) and is not counted.

| Suite | Log | Started–finished | Checks | Exit |
| --- | --- | --- | --- | --- |
| `scripts/phase9_service_guard_test.py` | `logs/phase9-service-guard-test.json` | 11:28:24–11:28:30 | **39/39 PASS** | 0 |
| `scripts/phase9_graph_tools_test.py` | `logs/phase9-graph-tools-test.json` | 11:28:30–11:28:32 | **16/16 PASS** | 0 |
| `scripts/phase9_memory_tools_test.py` | `logs/phase9-memory-tools-test.json` | 11:28:32–11:28:35 | **63/63 PASS** | 0 |
| `scripts/phase9_config_validate_test.py` | `logs/phase9-config-validate-test.json` | 11:28:35–11:28:35 | **79/79 PASS** | 0 |
| `scripts/phase9_paths_web_test.py` | `logs/phase9-paths-web-test.json` | 11:28:36–11:28:40 | **40/40 PASS** (`non_bool_checks: []`) | 0 |
| `scripts/phase9_stop_ownership_test.py` | `logs/phase9-stop-ownership-test.json` | 11:28:41–11:29:04 | **25/25 PASS** | 0 |
| `scripts/phase8_logic_check.py` | `logs/phase8-logic-check.json` | 11:29:04–11:29:04 | **20/20 PASS** | 0 |
| `scripts/phase8_smoke.py` | `logs/phase8-smoke.json` | 11:29:04–11:29:24 | **34/34 PASS** | 0 |
| `scripts/phase2_vault_check.py` | `logs/phase2-vault-check.json` | 11:29:24–11:29:25 | **7/7 PASS** | 0 |

Vault check details from that run: 42 vault notes (1,258,545 bytes); 203 public files scanned (before this note); 1,466 log references, 0 missing; 0 unresolved wikilinks; 0 forbidden-name hits; 0 drive-restriction hits; backup bytes 29,720,302. After this note was written, `python -B scripts/phase2_vault_check.py` was run again: `RESULT: PASS`, exit 0, 7/7, 204 public files scanned (this note is file 204), 0 forbidden-name hits, 0 drive-restriction hits, 1,466 log references, 0 missing; its run updated `logs/phase2-vault-check.json`. `tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` exited 0 (`config is valid: 7 model(s), 0 peer(s)`). No suite temp folder remained; `tmp/` holds only `_audit6/` (created 11:24 by another process, left untouched) and the pre-existing `phase9-image-red-square.png`.

---

## Part 5 — What I could not check without a GPU or the owner

- Real stack start and stop (`Start-Bubba.cmd`, `Stop-Bubba.cmd`, `start_bubba.py`, `stop_bubba.py main()`), real memory child start/stop on 8085/8086, real llama-swap unload and chat, and real tool calls with the embed/rerank pair.
- GPU work: model load, Mode A–D budgets, VRAM/RAM limits, idle unload, crash/restart persistence.
- A successful `backup.py` run (it would write a backup); only code reading and the kept bad-date evidence logs.
- Browser/UI behavior of the website after the label change (the smoke test checks served files and API, not visual render).
- Docs and licence items (owner decisions), and the old phase benchmark scripts beyond targeted searches.
- The owner's other audit folder `tmp/_audit6`.

---

## Summary

- Round-5 code items: W1, W2, W3, N1, N2, N3, N4 **CLOSED**.
- Round-4 items after fix pass 5: W3, N2, N3, N12 **CLOSED**; N9, N10, N14, N17 **PARTLY**; N1, N7, N8, N18 **OPEN** (left on purpose or old scripts).
- New findings: **FAIL 0, WARN 3 (W1–W3), NOTE 4 (N1–N4)**.
- Fresh suites: guard 39/39, graph 16/16, memory 63/63, config 79/79, paths web 40/40, stop ownership 25/25, logic 20/20, smoke 34/34, vault 7/7; all exit 0. Matches the fix-pass-5 table.
- HEAD `7574919`, working tree clean, nothing committed or pushed by this audit.

**Verdict: CLEAN — 0 FAIL / 3 WARN / 4 NOTE.**

Top fixes for the next pass:
1. `scripts/jspace_service.py:293-294` — reject over-long step text (400) instead of cutting it silently.
2. `scripts/memory_service.py:1208-1221` — apply the fact-text cap (2,000 chars) and the save tags validation to `memory_update`.
3. `scripts/jspace_service.py:248-250,448-468` — add a J-Space delete or oldest-prune path so the 200-workspace cap is not a dead end.
4. `Stop-Bubba.cmd:10-12` — propagate `stop_bubba.py`'s exit code.
5. Small notes: make suite temp folders/ports per-run or locked (`phase9_*_test.py`), switch `phase8_clean_stop.py:112,136` to `query_only`, reject bool for graph `hops`/`k` (`graph_service.py:759-768,815-819`), and fix the old manual start line in `vault/20 Server and engine/Server and Ports.md:41` or record why it stays.

File written: `E:\Bubba\GamePlan\16-swarm-round6-a-code.md` (only new file).
