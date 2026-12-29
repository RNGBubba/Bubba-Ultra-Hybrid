# 11 — Swarm Audit Round 3 A of 3: Code Re-audit After Fix Pass 2 (2026-12-21)

Status: read-only code re-audit of the fix pass 2 build (llama.cpp b13435, CUDA, llama-swap v284). No code, config or data was changed by me. No model was loaded, no speed test was run, and the stack was not started. The only file written is this one. The no-GPU test scripts were run; they rewrite their own logs under `logs/` and temp files under `tmp/` (all under the project root), and no process or port was left open.
Related: [[README]], [[09-swarm-audit-a-code]], [[10-swarm-round2-a-code]], [[Decision - Paths and Setup]], [[Server and Ports]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Trainer Website]].

Plain words used here:
- **Guard:** `scripts/service_guard.py`, the shared Host, Origin, Content-Type and body-size check.
- **Root:** the main folder from `config/paths.json` key `root`.
- **Tool service:** memory (8084), J-Space (8087), graph (8088).
- **CSRF:** a web page on another site makes the browser send a request to a local service.
- **WAL:** SQLite's write-ahead log mode. It adds `-wal` and `-shm` side files.
- **Generator:** `scripts/phase3_slot_config.py`, which writes `config/llama-swap.yaml`.
- **Slot:** the drafter model entry picked by `drafter.model`.
- **PID:** the number Windows gives one running process.
- **UNC path:** a network folder path that starts with two backslashes or two forward slashes.
- **Stage copy:** a temporary copy made outside `backups/` and checked before any old backup is deleted.

Severity: same scale as rounds 1 and 2.
- **FAIL:** fix before publishing.
- **WARN:** real risk or gap. Fix before publishing if time allows.
- **NOTE:** small issue, stale text or observation.

Files read for this re-audit: `GamePlan/09-swarm-audit-a-code.md`, `GamePlan/10-swarm-round2-a-code.md`; `scripts/stop_bubba.py`, `backup.py`, `service_guard.py`, `bubba_paths.py`, `start_bubba.py`, `phase2_vault_check.py`, `phase3_slot_config.py`, `memory_service.py`, `jspace_service.py`, `graph_service.py`, `website_service.py`, `router.py`, `phase3_common.py`, `phase5_common.py`, `phase8_clean_stop.py`, `phase9_part3_backup.py`, `phase9_memory_backup.py`, `phase9_jspace_fix_backup.py`, and the no-GPU test scripts; `config/paths.json`, `website-prompts.json`, `memory.json`, `drafter.json`, `ornith.json`, `website.json`, `jspace.json`, `graph.json`, `llama-swap.yaml`; `website/app.js`; `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `START.md`, `.gitignore`, `private/machine-rules.md`; `GamePlan/README.md`, `backups/README.md`; `logs/phase9-fixpass2-backup.txt`, `logs/phase2-vault-check.json`, and the nine test logs.

Checks run:
- Read-only `code_search`, `read_files` and `find`/`ls`/`grep`.
- One read-only `netstat -ano` port check before and after the tests (no stack port or test port was open at either end).
- The nine no-GPU test scripts, run with `python -B`: `phase9_service_guard_test.py`, `phase9_graph_tools_test.py`, `phase9_memory_tools_test.py`, `phase9_config_validate_test.py`, `phase9_paths_web_test.py`, `phase9_stop_ownership_test.py`, `phase8_logic_check.py`, `phase8_smoke.py`, `phase2_vault_check.py`. All exited 0 on the first run. The vault check was re-run after this file was written and then exited 1 because of three drive-ban hits in the parallel `GamePlan/11-swarm-round3-c-docs.md` (see Part 3). Details are in Part 3.
- One read-only `grep` over public folders (excluding the private, research, backup, log, temp, model, tool, memory, graph and J-Space folders) for the forbidden personal name: 0 hits.

---

## Part 1 — Earlier items: recheck

### Round 1 (`09-swarm-audit-a-code.md`): 4 FAIL / 10 WARN / 7 NOTE

| Round 1 item | State | Proof in code and logs |
| --- | --- | --- |
| FAIL 1 CSRF hole on memory, J-Space, graph | **CLOSED** | `memory_service.py:1206-1260`; `jspace_service.py:396-448`; `graph_service.py:915-969`; `website_service.py:984-1063` all check Host on GET and POST, Origin on GET and POST (website 8089 only for tool services), JSON Content-Type on POST and the 2,000,000-byte body cap. `service_guard.py:16-90`. Guard test 38/38 PASS. |
| FAIL 2 Memory loopback and inside-root check; generator check | **CLOSED** | `memory_service.py:244-285` checks host `127.0.0.1`, database, data folder, model paths and service log inside root; `jspace_service.py:136-170`, `graph_service.py:253-286`, `website_service.py:201-245` do the same. Generator: `phase3_slot_config.py:56-69,152-196,197-233,234-276,277-341`. Guard test proves a `0.0.0.0` bind and an outside path are refused. |
| FAIL 3 Generator writes live config before validation | **CLOSED** | `phase3_slot_config.py:576-598`: writes `*.tmp-<pid>.yaml`, runs `llama-swap -config <tmp> -validate`, removes the temp in `finally`, copies the old file to `backups/config-history`, then `os.replace`. Config test proves invalid output keeps the old file and removes the temp. |
| FAIL 4 Hardcoded `the project root` and no fresh-install guide | **PARTLY CLOSED** | Runtime scripts and configs use `bubba_paths.py`; `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `start_bubba.py` and `stop_bubba.py` exist. The live generated config holds quoted absolute paths built from the root in `paths.json` (`config/llama-swap.yaml:61-164`), as intended. Still open: old phase scripts keep the project drive checks and `df`/`du` (Round 1 WARN 5/NOTE 16 below), several shared helpers ignore the `tools`, `logs`, `models` and `memory` keys (new W7), and `GamePlan/README.md` is stale (new N10). |
| WARN 5 Clean stop does not fail closed; kills by image name | **PARTLY CLOSED** | New `stop_bubba.py:251-296` uses recorded PIDs, `/admin/shutdown`, waits for all seven ports and returns 1 if one stays open. Test 11/11 PASS. Still open: `phase3_common.py:123-131` `kill_all()` still force-kills every `llama-server.exe`/`llama-swap.exe` by image for old scripts, and `phase8_clean_stop.py:43` calls it (new W8). |
| WARN 6 Memory stats/manager state without lock | **CLOSED** | `memory_service.py:597-612` `manager_state()` takes `self.lock`; `stats()` calls it (`:1153-1173`); `/health` copies `procs` keys under the lock (`:1221-1223`). |
| WARN 7 Unbounded bodies and weak input checks | **CLOSED** | `service_guard.py:67-90` caps bodies and requires a JSON object on all four services. `memory_service.py:233-240` `bounded_int` rejects wrong types and clamps 1-50; `search` uses it for `k` and `candidate_k` (`:821-823`); `save` requires list `triples` of three non-empty strings and list `entities` of non-empty strings (`:684-711`). Memory test 32/32 PASS. A new size gap in `save` is W6. |
| WARN 8 Memory cleanup kills any PID on 8085/8086 | **CLOSED** | `memory_service.py:403-431` stops a listener only when its PID is in `logs/memory-children.json`, its tasklist image is `llama-server.exe`, and the recorded port matches. `stop_bubba.py:223-248` stops recorded memory children only when the image is `llama-server.exe` and the model path is in the command line. Stop test PASS. Small residual: N13. |
| WARN 9 No port-conflict check; child health accepts any listener | **PARTLY CLOSED** | `memory_service.py:455-461` now rejects an exited child (`proc.poll()`), but there is still no pre-bind or pre-`Popen` port-owner check in any service or launcher, `healthy()` accepts any HTTP 200 (`start_bubba.py:36-42,142-145`), and `_start_model` accepts any `/health` 200 (`:463`). New W1. |
| WARN 10 Website graph snapshot path cap and slow titles | **PARTLY CLOSED** | `_longest_path` returns only the best path (`website_service.py:577-607`), but it still appends every path to `paths` with no cap, sorts them all, and calls the linear `_title()` scan inside every step (`:593-600,610-614`). New W3. |
| WARN 11 Test keywords, prompts, router rule 6 false availability | **CLOSED** | Prompts and keywords now live in `config/website-prompts.json` (no test fixture words); `website_service.py:66-90,222,618-626` loads and validates that file. `router.py:420-424` uses `MEMORY_SERVICE["available"]` in the rule 6 reason and `:353-357` only sets address/available for rule 3. Config test proves the rule 6/3 true and false cases. Small residual: N1. |
| WARN 12 Generator misses drafter/Ornith host, port and quoting | **CLOSED** | Slot host checked (`:107`), slot port range/reserved (`:86-93,108`), Ornith host/port (`:131-135`, rechecked at `:569` against all service ports), model paths inside root and quoted absolute in the command (`:343-402`), YAML names escaped (`:361-364`). Config test PASS. Minor type gaps remain in N2. |
| WARN 13 Manual backup rotation, no oldest pick, no 400 GB cap | **PARTLY CLOSED** | New `backup.py` requires a dated `backups/main` (`:121-123`), uses five slots, picks a free slot or the oldest slot (`:83-98`), stages and verifies the copy before deleting the old slot (`:158-192`), and checks the 400 GB cap before and after (`:145-151,199-205`). The old phase backup scripts are now wrappers (`phase9_part3_backup.py:12-14` and the other two). Log `logs/phase9-fixpass2-backup.txt` says PASS. Residual: no automatic `backups/README.md` record and `--date` validation (N3). |
| WARN 14 llama-swap has no file log | **PARTLY CLOSED** | `start_bubba.py:162-207` redirects llama-swap stdout/stderr to `logs/bubba-llama-swap.stdout.log`. `config/llama-swap.yaml` still sets no log file, and the manual start command in `vault/20 Server and engine/Server and Ports.md:41` has no redirect. New W9. |
| NOTE 15 WAL read with `mode=ro` | **OPEN** | `website_service.py:545` still opens `file:...?mode=ro`. N9. |
| NOTE 16 Clean stop opens DB read-write; `df`/`du`; English `LISTENING`; drive check | **OPEN** | `phase8_clean_stop.py:43` calls `kill_all()`; `:58` matches English `LISTENING`; `:78` checks `startswith('E:')`; `:92,114` use `sqlite3.connect` (read-write); `:123-126` runs `df -h /e /f`; `:153-160` runs `du`. Also cited in W8. |
| NOTE 17 Chat error leaves bubble; no client timeout | **OPEN** | `website/app.js:739` pushes the user turn, `:759` pops it on error while the bubble stays; no `AbortController` or timeout exists in the file. N5. |
| NOTE 18 Request logs appended without a lock | **CLOSED** | `memory_service.py:1201-1204` uses `manager._log_lock`; `jspace_service.py:176-180` and `graph_service.py:307-312` use `_log_lock`; website uses `_log_lock` (`:295-303`). |
| NOTE 19 Memory search reads all chunks; no retention | **OPEN** | `memory_service.py:841-842` still selects every chunk and embedding row and scores them all in Python; no prune exists. N8. |
| NOTE 20 Unload-all leaves memory pair on GPU | **OPEN** | `website_service.py:860-901` proxies llama-swap only and never calls memory `/admin/unload`; the button says "Unload all models" (`website/app.js:387,794,817`). N6. |
| NOTE 21 Stale plan README state | **PARTLY CLOSED** | `GamePlan/README.md:7-8,17-18,69` still says "Awaiting audit 4" and the file table omits 06–11. `backups/README.md` now records fix pass 1 and fix pass 2, but still says "backups ... on E:" and has a duplicated slot1 rotate paragraph. N10. |

### Round 2 (`10-swarm-round2-a-code.md`): 0 FAIL / 12 WARN / 8 NOTE

| Round 2 item | State | Proof in code and logs |
| --- | --- | --- |
| WARN 1 Stop script trusts PID file, can kill an unrelated process, misses memory child ports | **PARTLY CLOSED** | `stop_bubba.py:58-78` parses the CSV PID column exactly; `:79-117` reads image path and command line; `:119-145` matches image + script/config path; `:165-197` requires recorded ownership and matching port owner before any POST; `:251-296` checks services, memory children and llama-swap, then all seven ports, and returns 1 if one stays open. Test 11/11 PASS. `start_bubba.py:63-64,145,154,160,175,206` writes PIDs after each start. Still open: `phase3_common.py:123-131` kills by image name for old scripts (W8). |
| WARN 2 Memory search unbounded `k`/`candidate_k`; unchecked `entities`/`triples` | **CLOSED** | `memory_service.py:233-240,821-823,684-711`. Memory test PASS. New adjacent size gap: W6. |
| WARN 3 Memory startup kills any process on 8085/8086 | **CLOSED** | `memory_service.py:403-431`; stop test calls `_cleanup_stale_children()` against a foreign listener and proves both the unrecorded and wrong-image cases refuse. Residual: N13. |
| WARN 4 No port-conflict check; launcher and child health accept any 200 | **OPEN** | Same code paths as Round 1 WARN 9: no pre-bind check at `website_service.py:1127`, `jspace_service.py:507`, `graph_service.py:1038`, `memory_service.py:1317`; `healthy()` any 200 at `start_bubba.py:36-42`; skip path at `:142-145`; `record_skipped` at `:67-84` only drops the PID entry and prints a note, it does not set `failed`, so `:207` can return 0 while a foreign process owns a stack port. W1. |
| WARN 5 Website graph snapshot unbounded and slow | **OPEN** | `website_service.py:577-613` unchanged in kind: every 1-hop and 2-hop path is stored, sorted, and `_title()` scans the notes list per call; `/api/graph` is called every 30 s (`website/app.js:870-871`). W3. |
| WARN 6 Test keywords, prompts, router rule 6 | **CLOSED** | `config/website-prompts.json` holds general prompts and keywords; `website_service.py:66-90,222,618-626`; `router.py:420-424,353-357`. Config test PASS. N1 records that availability is config-only. |
| WARN 7 Generator misses slot host/ports, quoting, relative cwd | **CLOSED** | `phase3_slot_config.py:86-108,128-150,343-402,569`; the live config uses quoted absolute paths (`config/llama-swap.yaml:61-164`). Minor input-type gaps remain (N2). |
| WARN 8 Backup rotation manual, no oldest pick, no 400 GB cap | **PARTLY CLOSED** | `backup.py:83-98,121-151,158-205`; wrappers use it; `logs/phase9-fixpass2-backup.txt` RESULT PASS (total 11,976,720 bytes). Residual: N3 (README not updated by the tool, `--date` unchecked, stale stage on hard kill). |
| WARN 9 llama-swap no file log; manual start has no redirect | **OPEN** | `config/llama-swap.yaml` has only `logLevel`/`logToStdout` (generator `:478-480`); only `start_bubba.py:162-207` redirects; `vault/20 Server and engine/Server and Ports.md:41` still starts llama-swap in a console with no redirect. W9. |
| WARN 10 Folders browse/save allow UNC, other drives, any root, temp write on GET | **PARTLY CLOSED** | UNC refused in `bubba_paths.py:104-107,131-133` and `website_service.py:353-359`; `check_dir()` is read-only (`bubba_paths.py:95-101`); root must hold `scripts/bubba_paths.py` and `config/paths.json` (`:143-147`); GET does not write (paths test 24/24 PASS). Still open: browse lists any local drive and can walk to any folder with no timeout (`website_service.py:352-385`); saving a new `root` validates only the keys in that one update, so old absolute folder values can sit outside the new root (`bubba_paths.py:118-171`); `read_paths()` accepts a hand-edited UNC or outside value (`:34-48`); `writable` uses `os.access` (`:100`), which is weak on Windows. W5. |
| WARN 11 Generator first-run crash, temp leak, `--no-validate` | **PARTLY CLOSED** | First-run crash fixed (`phase3_slot_config.py:627-640` uses `out.exists()`), temp cleaned in `finally` (`:598-604`), validation before replace (`:580-598`). Still open: `--no-validate` (`:556,581-583`) writes the live config with no validation, while `START.md` section 5 says "A bad config never lands on disk". W4. |
| WARN 12 Ports hardcoded, not read from config | **OPEN** | `service_guard.py:17`; `start_bubba.py:28-33`; `stop_bubba.py:32-36`; `website_service.py:49`; `memory_service.py:1218-1219`; `jspace_service.py:403,442`; `graph_service.py:922,963`; generator allows a nonstandard service port (`phase3_slot_config.py:168-169,220-222,262-264,306-308`) and checks website upstreams only against the fixed map (`:76,327`). W2. |
| NOTE 13 Graph read uses `mode=ro` on WAL | **OPEN** | `website_service.py:545`. N9. |
| NOTE 14 Old clean stop opens DB read-write, shell tools, English text | **OPEN** | `phase8_clean_stop.py:43,58,78,92,114,123-126,153-160`. W8. |
| NOTE 15 Chat failure leaves bubble; no client timeout | **OPEN** | `website/app.js:739,759`; no `AbortController`. N5. |
| NOTE 16 Memory `/health` reads `procs` without lock | **CLOSED** | `memory_service.py:1221-1223` copies keys under `manager.lock`. |
| NOTE 17 Memory delete leaves orphan rows; update does not refresh summaries | **OPEN** | `delete_fact` (`memory_service.py:1129-1152`) deletes graph nodes/edges, chunks and facts only; `update_fact` (`:1082-1128`) updates facts, chunks and graph labels only. N7. |
| NOTE 18 Folder save note says only main folder / stale paths | **CLOSED** | `website_service.py:334-350` now says "Saved. Restart the services to use new folders." Static/data/log paths still need the restart the note names. |
| NOTE 19 Launcher hardcodes main 4B model file name | **PARTLY CLOSED** | `start_bubba.py:26` and `phase3_slot_config.py:53` still repeat the literal model file name; PID file is now written after each start. N11. |
| NOTE 20 Stale text and doc/code mismatches | **PARTLY CLOSED** | `GamePlan/README.md:7-8,17-18,69` stale; `backups/README.md` records fix pass 2 but keeps old wording; `config/website.json` and `phase3_common.py`/`phase5_common.py` docstrings are updated; `backups/config-history` is counted in the cap (`backup.py:145-146`) but not rotated. N10. |

No fix is claimed only in a log: every fix pass 2 claim checked above is present in the code.

---

## Part 2 — New and remaining findings

### Must fix before publishing (FAIL)

None. All four Round 1 FAIL items are closed or (for item 4) closed for the runtime stack with smaller follow-up items below. The security guard, ownership checks, generator order and backup core hold in code and in the tests I ran.

### WARN

#### W1. WARN — No port-conflict check; launcher and child health accept any HTTP 200

- **What and where:** `start_bubba.py:36-42` `healthy()` returns true for any HTTP 200 on a stack port, and `:142-145` skips starting our service when that happens. `record_skipped()` (`:67-84`) prints a note for a foreign listener but never sets `failed`, so `:207` returns 0. `memory_service.py:441-480` starts its child with no check that the child port is free and accepts any `/health` 200 while the child is alive (`:463`), so a foreign listener can be taken as our model server. The four services call `ThreadingHTTPServer((host, port), ...)` directly (`website_service.py:1127`, `jspace_service.py:507`, `graph_service.py:1038`, `memory_service.py:1317`) with no pre-bind check; Python's `HTTPServer` sets `allow_reuse_address = 1`, which is risky on Windows.
- **Why it matters:** a wrong or foreign listener is reported as a healthy stack; the real service is never started, or memory sends embed/rerank calls to the wrong server. `Start-Bubba.cmd` can exit 0 on a broken stack.
- **Smallest fix:** before bind, try `socket.create_connection((host, port))`; if it connects, print one clear line and exit 1. Set `allow_reuse_address = False` (or `SO_EXCLUSIVEADDRUSE` on Windows). Make `healthy()` check a service-specific field (`/health` already returns `service`), and set `failed = True` when a stack port is owned by a foreign process. In `_start_model`, require the child port to be closed before `Popen` and check the child process is still alive after the health reply.

#### W2. WARN — Ports are still hardcoded in the guard, launchers and website; the generator accepts nonstandard service ports

- **What and where:** `service_guard.py:17` hardcodes `WEBSITE_PORT = 8089`; the tool services allow only that Origin (`memory_service.py:1218-1219`, `jspace_service.py:403,442`, `graph_service.py:922,963`). `start_bubba.py:28-33` and `stop_bubba.py:32-36` hardcode 8084/8087/8088/8089 (and 8080/8085/8086). `website_service.py:49` fixes upstreams to 8080/8084/8087/8088. The generator rejects only ports that collide with its reserved sets: memory accepts any other port (`phase3_slot_config.py:166-190`), J-Space/graph/website accept any other port (`:220-222,262-264,306-308`), and `load_website` checks upstream URLs only against the fixed map (`:76,327`), not against the memory/J-Space/graph service ports.
- **Why it matters:** a user can set a nonstandard port in `config/*.json`; the generator accepts it and writes a config, but the website still calls the fixed ports and the tool services reject the website Origin. The launcher and stop script also watch the wrong ports.
- **Smallest fix:** pick one rule and enforce it in code. Either require the fixed map (memory 8084, J-Space 8087, graph 8088, website 8089, children 8085/8086) in the generator, or read the ports from the config files in the guard, launchers, stop script and website upstream checks and cross-check website upstreams against the service ports.

#### W3. WARN — Website graph snapshot still builds every path with no cap and scans titles linearly

- **What and where:** `website_service.py:577-607` (`_longest_path`) appends one dict per 1-hop and 2-hop path from every note to `paths` and sorts the full list. `_title()` (`:610-614`) scans the whole notes list on each call inside those loops. `/api/graph` runs on each page refresh (`website/app.js:870-871`). `config/graph.json` allows 2,000 notes and 8,000 links.
- **Why it matters:** a dense graph makes `/api/graph` do a large amount of work every 30 seconds beside the model stack. This was tested with 3 notes only.
- **Smallest fix:** build `titles = {n["id"]: n["title"] for n in notes}` once and pass it in; stop adding paths after a fixed budget (for example keep only the best candidate by hops and display text under one comparison) instead of storing and sorting every path.

#### W4. WARN — `--no-validate` still writes the live config with no validation

- **What and where:** `phase3_slot_config.py:556` adds `--no-validate`; `:581-583` skips `validate()` and because `validate_exit` stays 0 the script replaces the live config (`:583-596`). `START.md` section 5 says "A bad config never lands on disk."
- **Why it matters:** the test-only flag can be used by mistake and puts an unchecked config in place; the doc and code disagree.
- **Smallest fix:** remove `--no-validate`, or allow it only when `--out` is not the default live path. Update `START.md` if the flag stays.

#### W5. WARN — Folder changes: root change does not recheck old keys; browse has no limit; hand-edited paths are not validated

- **What and where:** `bubba_paths.py:118-171` validates only the keys present in `updates`. If the user saves a new `root`, existing absolute values for other keys stay as written and can now sit outside the new root; the services then refuse to start. `website_service.py:352-385` lists drives A–Z and walks `parent` to the drive root with no timeout, so a dead mapped drive can block the request thread. `bubba_paths.py:34-48` (`read_paths`) accepts a UNC path or an outside path edited into the file by hand; only `save_paths` refuses UNC. `check_dir` uses `os.access(W_OK)` (`:100`), which is weak for Windows ACLs.
- **Why it matters:** the Folders tab can save a root that breaks every other folder on the next start; browsing can hang; a hand-edited UNC value bypasses the "UNC refused" rule until a service refuses it.
- **Smallest fix:** when `root` changes, revalidate every stored key (reject or convert to relative names). Add a short existence/read check with a timeout, skip unavailable drives, and do not let browse go above the drive root. Refuse UNC and outside-root values in `read_paths` too. Say in the UI that `writable` is a best-effort check.

#### W6. WARN — Memory `save` has no text or list-size limits; `graph_lookup` hops unclamped

- **What and where:** `memory_service.py:667-711`: `text` has no length cap (compare `update_fact` at `:1094-1095`, max 8000 chars), `facts` as a caller-supplied list has no count or item-length cap, and `triples`/`entities` lists have no count cap. Only the shared 2,000,000-byte body cap limits them. `graph_lookup` at `:1026` does `int(req.get("hops") or 2)` with no type or range check.
- **Why it matters:** one request can create thousands of facts, entity rows and graph edges, and run one embedding call per fact, filling the database and blocking the memory lock. A non-integer `hops` gives a 400 (handled) but the value is not bounded.
- **Smallest fix:** cap `text` at 8000 chars (as update does), cap `facts` (for example 50), item length (for example 2000 chars), `triples` and `entities` count (for example 100 each); clamp `hops` to 1–4 with a type check.

#### W7. WARN — Several shared helpers ignore the folder keys from `config/paths.json`

- **What and where:** `phase3_common.py:17-24` builds `LOGS`, `TMP`, `CONFIGS`, `SWAP_BIN`, `SERVER_BIN`, `MODELS` and `MODEL_4B` as `ROOT / "<name>"` instead of using `bp.LOGS`, `bp.TEMP`, `bp.TOOLS`, `bp.MODELS`. `phase5_common.py:13-16,27` re-exports those and adds `MEMORY_DIR = ROOT / "memory"`. `memory_service.py:59` sets `SERVER_BIN = p.SERVER_BIN`, so a changed `tools` key is ignored for the memory child binary. `router.py:35` writes decisions to `ROOT / "logs/router-decisions.jsonl"`, ignoring the `logs` key.
- **Why it matters:** the Folders tab and `START.md` say every folder key can be changed, but changing `tools`, `models`, `memory` or `logs` leaves some code on the old folder under the root. The generator uses `bp.TOOLS` while memory uses `ROOT/tools`; the two can point at different binaries.
- **Smallest fix:** replace those `ROOT / "<name>"` values with the `bp` constants (`bp.LOGS`, `bp.TEMP`, `bp.CONFIG`, `bp.TOOLS`, `bp.MODELS`, `bp.MEMORY`), and update `router.py` to use `bp.LOGS`.

#### W8. WARN — Old stop path still kills by image name; old clean-stop script and its doc instructions are still wrong

- **What and where:** `phase3_common.py:123-131` `kill_all()` runs `taskkill /F /IM llama-server.exe` and `llama-swap.exe` for every process on the PC. `phase8_clean_stop.py:43` calls it; `:58` matches the English word `LISTENING`; `:78` checks `startswith('E:')`; `:92,114` open the databases read-write; `:123-126` runs `df -h /e /f`; `:153-160` runs `du`. `vault/20 Server and engine/Server and Ports.md:64` still tells the user to run `phase8_clean_stop.py` for a full stop.
- **Why it matters:** a user who follows the note, or any old script that calls `kill_all()`, can kill another llama.cpp server on the same PC. The old script also fails quietly on a normal Windows PC without Unix `df`/`du` and still has a drive letter check.
- **Smallest fix:** make `phase3_common.kill_all()` delegate to recorded PIDs (or only stop children the caller started); retire `phase8_clean_stop.py` or mark it test-only and switch the vault note to `Stop-Bubba.cmd`; use `mode=ro`, `shutil.disk_usage()` and Python file counts.

#### W9. WARN — llama-swap still has no file log; the manual start command keeps no log

- **What and where:** `config/llama-swap.yaml` and the generator (`phase3_slot_config.py:478-480`) set `logLevel`, `logTimeFormat` and `logToStdout` but no log file. `start_bubba.py:162-207` redirects stdout/stderr to `logs/bubba-llama-swap.stdout.log`, but the manual start command in `vault/20 Server and engine/Server and Ports.md:41` has no redirect.
- **Why it matters:** the plan says every load and unload is logged on disk. A user who follows the manual command loses the log when the window closes.
- **Smallest fix:** add a file log setting to the generated config if llama-swap v284 supports it; otherwise change the note to use `Start-Bubba.cmd` or add the redirect to the command.

#### W10. WARN — Public-set check can still miss a forbidden name or a drive rule

- **What and where:** `phase2_vault_check.py:44-49` scans only `scripts`, `GamePlan`, `vault`, `config`, `website` plus root text files. `:77` skips any file whose suffix is not in `TEXT_EXT` (this skips `.gitignore`, extensionless files and unknown extensions); `:141-142` silently skips files over 2,000,000 bytes after counting them as scanned; `:56-84` skips subfolders named like `data`, `private`, `logs`, etc. anywhere in those trees. Scan is line by line (`:148-152`), so a name or rule split across two lines is missed. `C_BAN_PATTERNS` (`:35-42`) needs a drive letter with a colon and a negative word within 40 characters, so a sentence such as "do not use the C drive" (no colon) or "the C drive is off limits" (no colon) is not caught.
- **Why it matters:** this is the release gate for the owner's public-name and private-drive-rule rules. A violation in `.gitignore`, a large file, an extensionless file or a line-wrapped sentence would pass.
- **Smallest fix:** scan every non-binary public file regardless of suffix, report skipped large files as a failure (or scan them in chunks), add `.gitignore` and the root folder files by name, remove the global `data`/`private` skip from inside public dirs (keep only the real exclusion list), scan joined text for line-wrapped names, and add colon-free drive-phrase patterns.

### NOTE

#### N1. NOTE — Router availability is config-file state, not live service health

- **What and where:** `router.py:39-62` `load_memory_service()` sets `available` from whether `config/memory.json` parses and has a loopback host and a port; its docstring says it does not probe the service. `MEMORY_SERVICE` is built once at import (`:147`). Rule 6 reason prints that value (`:420-424`); rule 3 (`:353-357`) uses the same value for `available`.
- **Why it matters:** rule 6 can say "memory service available: true" while the memory service is stopped, and a config edit needs a restart to show up. The test in `phase9_config_validate_test.py` checks this config-based behavior.
- **Smallest fix:** rename the field to `configured` or probe `GET /health` with a short timeout for the rule reason.

#### N2. NOTE — Generator input weaknesses: Ornith entry types and unquoted alias

- **What and where:** `phase3_slot_config.py:128-150` requires `name` and `ctx` in each Ornith entry but never checks their types, the entry key characters, or `mtp`; `:397` writes `--alias {alias}` without quotes (the 4B and slot aliases are literals, but an Ornith entry key becomes the alias). `load_memory`/`load_jspace`/`load_graph`/`load_website` parse their service port with bare `int(svc["port"])` (`:167-168,220,262,306`), so a text port raises a traceback instead of a clean message, and a port of 0 or above 65535 passes the collision check. Flags are checked as non-empty strings but may contain newlines or quotes.
- **Why it matters:** a malformed hand-edited `ornith.json` or service config can pass the generator or crash it with a traceback; the generated command can break.
- **Smallest fix:** validate entry keys with the same lowercase-id regex used for tools, require integer `ctx` > 0 and boolean `mtp`, quote the alias, use `check_port()` for every service port (with the chosen fixed map), and reject flags containing newlines or quotes.

#### N3. NOTE — `backup.py` edge cases

- **What and where:** `backup.py:216` accepts any `--date` string; `dest = slot_dir / date` (`:127-128`) is used without checking the `YYYY-MM-DD` shape or path separators, so `--date` with `..` or slashes can place the copy outside the slot. `:130` only refuses a date already in the oldest slot; a caller can pass an older date and cause a newer slot to be deleted. `:158` stage folders under `tmp/` are not removed if the process is killed (a new PID gives a new name next time). `:186-192` deletes the oldest dated folders before `shutil.move`; a move failure after that point can leave no new copy in the slot. `:199-205` deletes the new copy on a post-move cap failure after the old slot was already deleted. `backups/README.md` is copied into the backup but never updated by the tool.
- **Why it matters:** normal use is safe (verified log, cap check, main check), but a mistyped `--date` or a crash at the wrong moment can lose or misplace a slot copy.
- **Smallest fix:** require `^\d{4}-\d{2}-\d{2}$` for `--date`, refuse a date older than the slot being rotated, remove stale `.backup-stage-*` folders at start, and append a one-line record to `backups/README.md` on PASS.

#### N4. NOTE — `.gitignore` lacks Python cache files and is not scanned by the public-set check

- **What and where:** `.gitignore:1-24` ignores `private/`, `BaseResearch/`, model/tool/backup/log/temp folders and the databases, but not `scripts/__pycache__/` or `*.pyc`. The public-set check skips `.gitignore` because it has no suffix (`phase2_vault_check.py:47-48,77`).
- **Why it matters:** a normal Python run without `-B` leaves cache files that a public commit could include, and `.gitignore` itself is unchecked.
- **Smallest fix:** add `__pycache__/` and `*.pyc` to `.gitignore`, and include `.gitignore` in the public scan.

#### N5. NOTE — Chat failure still removes history but leaves the user bubble; no client timeout

- **What and where:** `website/app.js:739` adds the user turn to history and shows the bubble; `:759` pops the history on error while the bubble stays. No `AbortController` or timeout is in the file.
- **Why it matters:** history and screen disagree after a failed request; a long server call has no cancel.
- **Smallest fix:** keep the user turn in history, or remove the bubble too; add an `AbortController` near the server chat timeout.

#### N6. NOTE — "Unload all models" still leaves the memory pair loaded

- **What and where:** `website_service.py:860-901` proxies only llama-swap's unload; `website/app.js:387,794,817` labels the button "Unload all models".
- **Why it matters:** the page shows zero models while the embed/rerank pair can hold VRAM until idle unload (up to 120 s) or a tight-mode trigger.
- **Smallest fix:** after a successful unload, call memory `POST /admin/unload` when memory is online, or label the button "Unload chat models" and say the memory pair is separate.

#### N7. NOTE — Memory delete leaves orphan rows; update does not refresh summaries

- **What and where:** `memory_service.py:1129-1152` removes the fact, chunks, graph nodes and graph edges, but leaves its `raw` row, `episodes` row, summary rows, searches references and entity rows. `update_fact` (`:1082-1128`) updates the fact, chunks and graph labels but not the session summary text.
- **Why it matters:** counts, summaries and entity mentions keep stale data after edit or delete.
- **Smallest fix:** either document that delete is partial, or also clear the orphan summary/episode links and rebuild the session summary on update and delete.

#### N8. NOTE — Memory search reads all chunks and embeddings; no retention limits

- **What and where:** `memory_service.py:841-842` loads every chunk joined to its fact and raw row, parses each JSON vector and scores them all; there is no prune for `raw`, `episodes`, `facts`, `chunks`, `episodes` or `searches`.
- **Why it matters:** search time and RAM grow with saved facts. Current test data is small.
- **Smallest fix:** add a cap or age prune for `searches`/`episodes` and consider a chunk limit or cached vector array.

#### N9. NOTE — Website graph read still uses `mode=ro` on a WAL database

- **What and where:** `website_service.py:545` opens `graph.db` read-only while the graph service sets WAL (`graph_service.py:328-329`).
- **Why it matters:** SQLite may need to create or touch the `-shm` side file; opening read-only can fail on a read-only folder.
- **Smallest fix:** open read-write with `PRAGMA query_only=ON`, or use `immutable=1` only when the graph service is stopped.

#### N10. NOTE — Stale text in the plan README, backup README and Server and Ports note

- **What and where:** `GamePlan/README.md:7-8` still says "Awaiting audit 4" and line 69 repeats it; the file table (`:13-19`) omits `06-audit-2.md` through `11-swarm-round3-a-code.md`. `backups/README.md:1` says "backups ... on E:", and its `slot1` bullet repeats the rotate sentence twice with different old copy names (Phase 6 and Phase 9 Part 1). `backups/config-history` grows one file per generator run and is counted in the cap (`backup.py:145-146`) but never rotated. `vault/20 Server and engine/Server and Ports.md:64` still names the old clean stop script.
- **Why it matters:** a new reader sees the wrong loop state and an old stop command; the backup history folder grows without a count rule.
- **Smallest fix:** update `GamePlan/README.md` loop state and file table; clean the `backups/README.md` slot1 text and the drive wording; add a small rotation or count for `config-history`; update the Server and Ports stop line.

#### N11. NOTE — The main 4B model file name is still a literal in two places

- **What and where:** `start_bubba.py:26` and `phase3_slot_config.py:53` both write `Qwen3.5-4B-Q4_K_M.gguf`.
- **Why it matters:** if the main model file name changes, the two checks can drift; the launcher check can be wrong while the generator is updated, or the reverse.
- **Smallest fix:** keep one constant (for example in `bubba_paths.py`) and use it in both scripts.

#### N12. NOTE — Memory HTTP handler has no request timeout

- **What and where:** `memory_service.py:1181-1184` `Handler` sets `server_version` but no `timeout`; `website_service.py:947`, `jspace_service.py:386` and `graph_service.py:901` set `timeout = ...request_timeout_s`.
- **Why it matters:** a local client that sends a `Content-Length` larger than the bytes it sends can hold one request thread until the socket closes. `daemon_threads = True` lets the process exit, but threads can pile up while it runs.
- **Smallest fix:** set `timeout = float(manager.svc.get("request_timeout_s", 180))` on the memory handler.

#### N13. NOTE — Memory stale-child cleanup checks image and port, not the model path; dead child entries stay

- **What and where:** `memory_service.py:403-431` stops a recorded PID when its image is `llama-server.exe` and its recorded port matches the listening port; it does not check that the command line holds the recorded model path. `_forget_child` is called only when a child is stopped (`:378-381,427,460,480,502`), so entries for children that crashed or exited are never pruned.
- **Why it matters:** narrow: another `llama-server.exe` that reuses the same PID and port as a recorded entry could be stopped. Dead entries make the state file grow slowly.
- **Smallest fix:** also require the recorded model path in the command line (as `stop_bubba.py:239-241` does), and prune entries whose PID is gone.

---

## Part 3 — What the no-GPU test suite says (run for this audit)

All nine scripts were run with `python -B` from `the project root`. No listener was open on 8080, 8084–8089 or the test ports 18084/18087/18088/18089 before or after. No model was loaded; `phase8_smoke.py` only reads GPU/RAM telemetry (`nvidia-smi`, `GlobalMemoryStatusEx`). The scripts rewrote their own JSON logs in `logs/` at 21:07–21:12 on 2026-12-20.

| Script | Log | Result (what the log says) |
| --- | --- | --- |
| `phase9_service_guard_test.py` | `logs/phase9-service-guard-test.json` | **PASS**, 38/38 checks true. Host/Origin/Content-Type checks for graph, memory and J-Space; live memory and graph DB hashes unchanged; memory refuses a `0.0.0.0` host and a path outside root. |
| `phase9_graph_tools_test.py` | `logs/phase9-graph-tools-test.json` | **PASS**, 16/16 checks true. Add/update/delete note and link on a temp copy; missing ids return 404; live graph DB hash unchanged. |
| `phase9_memory_tools_test.py` | `logs/phase9-memory-tools-test.json` | **PASS**, 32/32 checks true. Real HTTP routes update/delete on a temp DB with stubbed models; `k`/`candidate_k` clamp 1–50 and reject string/bool/float; `entities`/`triples` type checks leave the DB unchanged; rejects non-loopback host; live memory DB hash unchanged. |
| `phase9_config_validate_test.py` | `logs/phase9-config-validate-test.json` | **PASS**, 48/48 checks true. Failed validation keeps the old file and removes the temp; first-run failure exits cleanly; real `-validate` returns "config is valid: 7 model(s), 0 peer(s)"; quoted absolute server/model paths; rejects bad memory/slot/Ornith host and port cases; prompts file valid and free of test fixtures; rule 6/3 true and false cases; `save_paths` rejects missing, `..` and outside; XML detector checks. |
| `phase9_paths_web_test.py` | `logs/phase9-paths-web-test.json` | **PASS**, 24/24 checks true, `non_bool_checks: []`. GET `/api/paths` returns all 12 keys with boolean flags and writes nothing in a folder; UNC browse/save refused; root must hold `scripts/bubba_paths.py` and `config/paths.json`; bad Host/Origin/Content-Type refused; live `paths.json` hash unchanged. |
| `phase9_stop_ownership_test.py` | `logs/phase9-stop-ownership-test.json` | **PASS**, 11/11 checks true. A foreign listener gets no shutdown POST and is not killed for no PID, wrong image, wrong script or wrong memory-child image; a correctly recorded entry gets one POST; memory startup cleanup refuses an unrecorded or wrong-image listener. |
| `phase8_logic_check.py` | `logs/phase8-logic-check.json` | **PASS**, 20/20 checks true. Tool precedence, auto keyword match, unknown tool 400, strict host/origin guard, two-hop graph path, generator accepts the real config and rejects a wrong upstream port and an unknown chat model. |
| `phase8_smoke.py` | `logs/phase8-smoke.json` | **PASS**, 33/33 checks true. Website starts on 8089 without models; static files served; offline status/models/services panels; graph snapshot readable; host/origin/Content-Type/traversal guards; chat and unload return 503 when llama-swap is offline; shutdown exits 0 and health is gone after. |
| `phase2_vault_check.py` | `logs/phase2-vault-check.json` | **PASS**, 7/7 checks true: 41 vault notes (1,169,491 bytes), 183 public files scanned, 519 log references with 0 missing, 0 unresolved wikilinks, 0 forbidden-name hits, 0 drive-ban hits. The first run was before this file was written. Re-run after this file was written: 185 public files scanned and the check is **FAIL** with 3 drive-ban hits in `GamePlan/11-swarm-round3-c-docs.md:11,32,52` (a parallel docs-audit file, not this file). This file has 0 forbidden-name hits and 0 drive-ban hits (checked with `grep`); my separate `grep` of the public folders also found 0 forbidden-name hits. |

---

## What I could not check

- I did not run `Start-Bubba.cmd`, `Stop-Bubba.cmd` or `stop_bubba.py` `main()` against a real stack, so the full stop flow (real service shutdown, real memory child stop, real llama-swap tree stop) is unproven. The stop test covers the ownership helpers only; it does not prove a positive memory-child kill or the final port check path.
- I did not load a model, run a real memory embed/rerank request, test GPU/CPU placement, idle unload, VRAM/RAM policy, llama-swap swap/unload, or any chat/tool loop. Those need the GPU and the model files.
- I did not run `scripts/backup.py` because it would create a backup; I checked it by reading the code and the existing `logs/phase9-fixpass2-backup.txt` PASS record. The 400 GB cap path when hit was not run with real data.
- I did not open the Folders tab or any page in a browser; the paths checks are through the HTTP API and the test log.
- I did not test a real UNC path, a dead mapped drive, a Windows ACL read-only folder, or a symlink/junction.
- I did not re-audit every old phase test script beyond the the project drive/`df`/`taskkill` references found by search.

---

## Summary

- **FAIL: 0** — the code is CLEAN on the FAIL scale. Round 1 FAIL 1–3 are closed; FAIL 4 is closed for the runtime stack with open follow-up WARN/NOTE items. Round 2 had 0 FAIL and still has 0.
- **WARN: 10** — W1 port-conflict/any-200 health and false launcher success; W2 hardcoded ports vs config and generator acceptance of nonstandard ports; W3 unbounded graph snapshot and linear title scan; W4 `--no-validate`; W5 folder path gaps (root change, browse, `read_paths`, `os.access`); W6 memory `save` size and `hops` cap; W7 folder keys ignored by shared helpers/router; W8 old image-name kill and old clean-stop script/doc; W9 llama-swap file log missing and manual command unredirected; W10 public-set check blind spots.
- **NOTE: 13** — N1 config-only router availability; N2 generator input types/alias/port parsing; N3 backup `--date`/stage/README edges; N4 `.gitignore` cache files; N5 chat error bubble and no abort; N6 unload-all leaves memory pair; N7 memory delete/update orphans; N8 memory search all chunks/no retention; N9 WAL `mode=ro`; N10 stale docs; N11 duplicated 4B model literal; N12 memory handler timeout; N13 memory child cleanup model-path/dead entries.

Verdict: **CLEAN — 0 FAIL, 10 WARN, 13 NOTE** (open WARN items remain; fix them before publishing if time allows).
