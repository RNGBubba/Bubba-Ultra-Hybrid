# 10 — Swarm Audit Round 2 A of 3: Code Re-audit After Fix Pass 1 (2026-12-21)

Status: read-only code re-audit of the fix pass 1 build (llama.cpp b13435, CUDA, llama-swap v284). No code, config or data was changed. No GPU, no model load, no service start. The only file written is this one.
Related: [[README]], [[09-swarm-audit-a-code]], [[Decision - Paths and Setup]], [[Server and Ports]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Trainer Website]].

Plain words used here:
- **Guard:** `scripts/service_guard.py`, the shared Host, Origin, Content-Type and body-size check.
- **Root:** the main folder from `config/paths.json` key `root`.
- **Tool service:** memory (8084), J-Space (8087), graph (8088).
- **CSRF:** a web page on another site makes the browser send a request to a local service.

Severity: same scale as round 1.
- **FAIL:** fix before publishing.
- **WARN:** real risk or gap. Fix before publishing if time allows.
- **NOTE:** small issue, stale text or observation.

Files read for this re-audit: `GamePlan/09-swarm-audit-a-code.md`; `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md`; `scripts/service_guard.py`, `bubba_paths.py`, `start_bubba.py`, `stop_bubba.py`, `phase3_slot_config.py`, `memory_service.py`, `jspace_service.py`, `graph_service.py`, `website_service.py`, `router.py`, `phase3_common.py`, `phase5_common.py`, `phase8_clean_stop.py`, `phase9_part3_backup.py`, `phase9_preflight.py`; `config/paths.json`, `memory.json`, `jspace.json`, `graph.json`, `website.json`, `drafter.json`, `ornith.json`, `llama-swap.yaml`; `website/app.js`; `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`; `GamePlan/README.md`; `backups/README.md`; `logs/phase9-fixpass1-backup-check.txt`.

Checks run: read-only file reads, `code_search`, `grep` and `ls`. Nothing was started or executed. No database was opened. No API was called.

---

## Part 1 — Round 1 items: recheck

| Round 1 item | State | Proof in code |
| --- | --- | --- |
| FAIL 1 CSRF hole on memory, J-Space, graph | **CLOSED** | `scripts/memory_service.py:1103, 1144-1150`; `jspace_service.py:391, 437-443`; `graph_service.py:910, 958-964` check Host on GET and POST, Origin on POST (website 8089 only), JSON Content-Type, body cap. Website re-exports and uses the same guard (`website_service.py:54, 930, 1048-1054`). `Origin: null`, IPv6 `::1` and wrong-port Host are rejected by `service_guard.py:19-58`. Unsupported methods fall to the 501 default handler. |
| FAIL 2 Memory loopback and inside-root check; generator check | **CLOSED** | `memory_service.py:245` refuses host other than `127.0.0.1`; `:249-264` checks database, data folder, model paths and log are inside root. Generator checks host and paths in `phase3_slot_config.py:132-165` (`load_memory`). J-Space, graph and website also check. |
| FAIL 3 Generator writes live config before validation | **CLOSED** | `phase3_slot_config.py:567-592`: writes `*.tmp-<pid>.yaml`, runs `llama-swap -config <tmp> -validate`, removes the temp on failure, backs up the old file to `backups/config-history` (name has timestamp + pid), then `os.replace`. Old file stays when validation fails. Small new faults are WARN 11. |
| FAIL 4 Hardcoded `the project root` and no fresh-install guide | **PARTLY CLOSED** | Runtime scripts and active configs now use `bubba_paths.py`; no source file or active config hardcodes `the project root` (only `config/paths.json`, the user's root). `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `start_bubba.py` and `stop_bubba.py` exist. Still open: old test/clean-stop scripts keep the project drive checks and `df /e /f` (NOTE 2), generator relative paths depend on the start folder (WARN 7), and config vs root folder split (WARN 10, NOTE 6). |
| WARN 5 Clean stop does not fail closed; kills by image name | **PARTLY CLOSED** | New `scripts/stop_bubba.py` uses saved PIDs, `/admin/shutdown`, waits for ports and returns 1 if a port stays open (`:60-108`). But it trusts the PID file, misses memory children on 8085/8086 and `phase3_common.kill_all()` (`:123-131`) still kills by image name. See WARN 1. |
| WARN 6 Memory stats/manager state without lock | **CLOSED** | `memory_service.py:518-529` `manager_state()` now takes `self.lock`; `stats()` calls it (`:1049`). Remaining `/health` read of `manager.procs` is NOTE 8. |
| WARN 7 Unbounded bodies and weak input checks | **PARTLY CLOSED** | 2,000,000-byte cap and JSON-object check now apply on all services via `service_guard.read_json_object` (`service_guard.py:69-90`). Still open: memory `k` and `candidate_k` have no clamp (`memory_service.py:716, 719`); `entities`/`triples` have no type check (`:605-606`). See WARN 2. |
| WARN 8 Memory cleanup kills any PID on 8085/8086 | **OPEN** | `memory_service.py:343-355` is unchanged: it finds any LISTENING PID on the embed/rerank port and calls `p.stop_pid(pid)` with no image check. See WARN 3. |
| WARN 9 No port-conflict check; child health accepts any listener | **PARTLY CLOSED** | `memory_service.py:_start_model` now rejects an exited child (`proc.poll() is not None`), but there is still no pre-bind or pre-`Popen` port-owner check in any service or in `start_bubba.py`. See WARN 4. |
| WARN 10 Website graph snapshot path cap and slow titles | **PARTLY CLOSED** | `_longest_path` now returns only the best path (`website_service.py:576-607`), but it still collects every path into a list with no cap and still calls the linear `_title()` scan (`:609-613`) inside every step. See WARN 5. |
| WARN 11 Test keywords, prompts, router rule 6 false availability | **OPEN** | `website_service.py:82-83` (graph prompt), `:87-93` (`AUTO_KEYWORDS` with `cedar-42`, `maple-77`, `nightingale`, `backup generator`, `oak room`, `pine room`, `library workshop`, `orchid`, `hidden store`, `cabinet`, `seed collection`), `router.py:353-355` (rule 6 sets memory address/available) and `:426` (`available: true`). See WARN 6. |
| WARN 12 Generator misses drafter/Ornith host, port and quoting | **PARTLY CLOSED** | `load_drafter` (`:82-108`) and `load_ornith` (`:109-133`) now check inside-root paths and file existence; Ornith host is checked. Still open: `drafter.json` `slot.host` is not checked (`:380`), slot and Ornith ports are not range/collision-checked, paths are not quoted, names are not escaped. See WARN 7. |
| WARN 13 Manual backup rotation, no oldest pick, no 400 GB cap | **OPEN** | `phase9_part3_backup.py:19` still hardcodes `SLOT = slot1`, `:55-56` `shutil.rmtree(SLOT)` with no oldest check, `:77-79` only prints the 400 GB limit. `phase9_memory_backup.py` and `phase9_jspace_fix_backup.py` are the same. No shared `backup.py`. See WARN 8. |
| WARN 14 llama-swap has no file log | **PARTLY CLOSED** | `start_bubba.py` redirects stdout/stderr to `logs/bubba-llama-swap.stdout.log` (`:139-146`). `llama-swap.yaml` still has no file log, and the manual start command in `Server and Ports` still has no redirect. See WARN 9. |
| NOTE 15 WAL read with `mode=ro` | **OPEN** | `website_service.py:544` still opens `file:...?mode=ro`. |
| NOTE 16 Clean stop opens DB read-write; `df`/`du`; English `LISTENING` | **OPEN** | `phase8_clean_stop.py` is unchanged: `sqlite3.connect` at `:92`/`:114`, `df` at `:123`, `du` at `:153`, `startswith('E:')` at `:78`. |
| NOTE 17 Chat error leaves bubble; no client timeout | **OPEN** | `website/app.js` still does `state.history.pop()` after the bubble was added (`:738`, `:759`); no `AbortController` in the file. |
| NOTE 18 Request logs appended without a lock | **CLOSED** | `memory_service.py` uses `manager._log_lock` in `_send`; `jspace_service.py:166, 189-193` and `graph_service.py:307-312` use `_log_lock`. |
| NOTE 19 Memory search reads all chunks; no retention | **OPEN** | `memory_service.py` search still loads every chunk and embedding row; no prune of `raw`, `facts`, `chunks`, `episodes`, `searches`. |
| NOTE 20 Unload-all leaves memory pair on GPU | **OPEN** | `website_service.py:859-900` (`unload_models`) proxies llama-swap only; it never calls memory `/admin/unload`. |
| NOTE 21 Stale plan README state | **OPEN** | `GamePlan/README.md:7` and `:69` still say "Awaiting audit 4"; the file table omits audits 2–4. `backups/README.md` also does not record the fix pass 1 slot2 copy (the record is in `logs/phase9-fixpass1-backup-check.txt` only). |

No fix is claimed only in a log: every fix pass 1 claim above is present in the code.

---

## Part 2 — New and remaining findings

### Must fix before publishing (FAIL)

None. The four round 1 FAIL items are closed or (for item 4) closed for the runtime stack with smaller follow-up WARN and NOTE items below.

### WARN

#### 1. WARN — Stop script trusts the PID file and can kill an unrelated process; misses memory child ports

- **What and where:** `scripts/stop_bubba.py:84-90` reads `logs/bubba-pids.json` and calls `taskkill /F /PID` on any saved PID that answers `pid_alive`. `pid_alive` (`:44-50`) checks only `str(pid) in out` on `tasklist` text, so it can match a substring (for example a memory size or another number). It does not check the image name, the command line or the process start time. `scripts/start_bubba.py:113-118` skips a service that is already healthy but does not record its PID, so an old PID file entry can stay in place. `stop_bubba.py:53-57` kills the Python services without `/T`, so if memory is force-killed its embed/rerank children on 8085/8086 can remain alive. `PORTS` (`:22`) and the final check (`:91`) cover only 8080, 8084, 8087, 8088, 8089, not 8085/8086. `phase3_common.py:123-131` (`kill_all`) still kills all `llama-server.exe` and `llama-swap.exe` by image name for the old scripts.
- **Why it matters:** after a crash or a reboot, a PID number can be reused by another program. The next `Stop-Bubba.cmd` then force-kills that program. A leftover memory child keeps VRAM and the 8085/8086 ports while the stop script reports success. This also disagrees with [[Decision - Paths and Setup]], which says the stop script stops "llama-swap and any llama-server".
- **Smallest fix:** store the image name and process start time (or a random token in the command line) in the PID file; on stop, verify image is `python.exe`/`llama-swap.exe` and start time matches before `taskkill`. Parse the PID column of `tasklist` instead of a substring. Kill memory with `/T` or call its `/admin/shutdown` and wait for 8085/8086 to close; include 8085/8086 in the port list. Have `start_bubba.py` record the PIDs of services it skips.

#### 2. WARN — Memory search still accepts unbounded `k` / `candidate_k` and non-list `entities` / `triples`

- **What and where:** `scripts/memory_service.py:716` and `:719` do `int(req.get("k") ...)` and `int(req.get("candidate_k") ...)` with no range clamp and no upper bound. `:605-606` build `triples` and `extra_entities` from any value; a string `entities` yields one entity per character.
- **Why it matters:** a single request with `k=1000000` or `candidate_k=1000000` slices the whole table and returns a huge response; negative values silently return an empty or odd result. Bad types create junk entity rows in the database.
- **Smallest fix:** clamp `k` and `candidate_k` to 1–50 (raise `ValueError` on non-int). Require `list` for `entities` and `triples` and require each triple to be a list/tuple of 3 strings.

#### 3. WARN — Memory startup still kills any process listening on 8085 or 8086

- **What and where:** `scripts/memory_service.py:343-355` (`_cleanup_stale_children`) scans `netstat -ano` and calls `p.stop_pid(pid)` on every LISTENING PID on the embed/rerank ports. It does not check the image name or that the PID belongs to this install.
- **Why it matters:** if another program (or another BubbaAI copy) uses 8085 or 8086, starting the memory service force-kills it.
- **Smallest fix:** read the image with `tasklist /FI "PID eq <pid>"` and only stop it when it is `llama-server.exe` with the expected model path, or only stop PIDs this service started (recorded in a small state file under `logs/`).

#### 4. WARN — No port-conflict check before bind; launcher and child health accept any 200

- **What and where:** `website_service.py:1127`, `jspace_service.py:492`, `graph_service.py:1034`, `memory_service.py:1210` call `ThreadingHTTPServer((host, port), ...)` directly, with no pre-check and no plain error. `start_bubba.py:32-39` (`healthy`) treats any HTTP 200 on a stack port as our service and skips starting it (`:43, :113`). `memory_service.py:_start_model` starts the child and polls `/health`; if a foreign server already answers 200 on 8085/8086, it is accepted while our child is still starting. On Windows `HTTPServer.allow_reuse_address` can let a second bind succeed.
- **Why it matters:** a wrong or stale service is reported as healthy, or the real one is never started. Memory can send embed/rerank calls to the wrong server.
- **Smallest fix:** before bind, try `socket.create_connection((host, port))`; if it connects, print one clear message and exit 1. Use `allow_reuse_address = False` (or `SO_EXCLUSIVEADDRUSE` on Windows). In `healthy`, check a service-specific field (for example `service` name in `/health`) instead of any 200. In `_start_model`, require the port to be closed before `Popen` and check the `/health` body is our child's model.

#### 5. WARN — Website graph snapshot still builds every path with no cap and scans titles linearly

- **What and where:** `scripts/website_service.py:576-607` (`_longest_path`) collects every 1-hop and 2-hop path from every note into `paths` (one dict per path with nested steps and titles), then sorts them. `_title()` (`:609-613`) scans the full `notes` list on every call inside the loops. `/api/graph` runs on each page refresh (`website/app.js:748`).
- **Why it matters:** the page was tested with 3 notes. `config/graph.json` allows 2,000 notes and 8,000 links. A dense graph makes `/api/graph` build a huge list on each 30-second refresh, using CPU and memory beside the model stack.
- **Smallest fix:** build `titles = {n["id"]: n["title"] for n in notes}` once; stop after a fixed work budget (for example the best candidate found so far, or cap at `max_paths` 40 like the graph service) instead of storing all paths. Consider returning only the best path by walking from the highest-degree notes.

#### 6. WARN — Production website still has test keywords and prompts; router rule 6 reports a false availability

- **What and where:** `scripts/website_service.py:87-93` `AUTO_KEYWORDS` still lists test words (`cedar-42`, `maple-77`, `nightingale`, `backup generator`, `oak room`, `pine room`, `library workshop`, `orchid`, `hidden store`, `cabinet`, `seed collection`, `launch code`, `lab key`). `:82-83` graph prompt still says "best_path ... final note's location fact". `scripts/router.py:353-355` sets `address` and `available` from `MEMORY_SERVICE` for rule 6 (hard reasoning), and `:426` hardcodes `available: true` in the reason text.
- **Why it matters:** normal user messages trigger test tools by accident. Rule 6 can say memory is available when the memory config is bad, and points at memory when no memory tool is involved.
- **Smallest fix:** replace test keywords with general words (memory, save, remember, workspace, note, link). Make the graph prompt generic (no "best_path" or "location fact"). Remove the rule 6 memory override; build the reason from `MEMORY_SERVICE["available"]` or drop the memory text.

#### 7. WARN — Generator misses slot host and slot/Ornith ports; relative commands depend on the start folder

- **What and where:** `scripts/phase3_slot_config.py:82-108` (`load_drafter`) never checks `data["slot"]["host"]`, `slot["port"]` range or collision with 8080-8089; `render` (`:380`) copies `slot.host` into the proxy URL unchecked. `load_ornith` (`:109-133`) does not check `ornith["port"]` range or collision with the service ports (memory/jspace/graph/website ports are only reserved after `load_ornith` runs, so an Ornith port of 8084 would pass). `server_cmd` (`:360-369`) and `yaml_path` write paths unquoted and `slot_name`/`ent["name"]` into double-quoted YAML without escaping. `yaml_path` now writes paths relative to root; llama-swap resolves them against its working folder, so a manual start from another folder breaks (the launcher sets `cwd=ROOT`, so `Start-Bubba` works).
- **Why it matters:** a bad `drafter.json`/`ornith.json` host or port passes the generator and `-validate`; a model file in a folder with spaces breaks the generated command; `llama-swap.exe -config config\llama-swap.yaml` run from another folder cannot find the model or binary.
- **Smallest fix:** check `slot.host == "127.0.0.1"` and that slot/Ornith ports are integers 1-65535 and not in `{8080..8089}` plus each other; quote paths in the generated command (or use YAML quoted list args); escape `"` in names; document that llama-swap must run from the root, or use absolute paths from `paths.json` at generate time, or set the config's working folder if llama-swap supports it.

#### 8. WARN — Backup rotation is still manual and hardcoded; the 400 GB cap is not enforced in code

- **What and where:** `scripts/phase9_part3_backup.py:19` (`SLOT = BACKUPS / "slot1"`), `:55-56` (`shutil.rmtree(SLOT)`) delete one fixed slot with no check that it is the oldest. `:77-79` only prints "limit 400 GB". `phase9_memory_backup.py` and `phase9_jspace_fix_backup.py` have the same pattern. `backups/README.md` states the one-main-plus-five-slots rule and the 400 GB cap; `logs/phase9-fixpass1-backup-check.txt` is the only record of the fix pass slot2 copy.
- **Why it matters:** a wrong slot value deletes the newest copy. The cap rule exists only in text. A new edit run with the wrong script can overwrite a newer slot.
- **Smallest fix:** one `scripts/backup.py` that finds the oldest slot by date, refuses to delete a non-empty newer slot, checks total `backups/` size with `shutil.disk_usage`/folder walk against 400 GB before and after, and records the copy in `backups/README.md`. Use it before every edit.

#### 9. WARN — llama-swap still has no file log; only the new launcher redirects it

- **What and where:** `config/llama-swap.yaml:23-26` and the generator (`phase3_slot_config.py:435-438`) have no file log path. `start_bubba.py` redirects stdout/stderr to `logs/bubba-llama-swap.stdout.log`. The manual start command in `Server and Ports` (`:41`) has no redirect.
- **Why it matters:** the plan says "log every load and unload on the project drive". A user who follows the manual command keeps no server log after the window closes.
- **Smallest fix:** if llama-swap v284 supports a log file setting, add it to the generated config; otherwise change the documented start command to `Start-Bubba.cmd` or add `> logs\bubba-llama-swap.stdout.log 2>&1`.

#### 10. WARN — Folders browse and save do not restrict UNC paths or other drives

- **What and where:** `scripts/website_service.py:355-378` (`browse_path`) accepts any absolute path, including `\\server\share` UNC paths and any drive (it lists drives A-Z). `scripts/bubba_paths.py:132-145` allows `root` to be any existing writable folder, including `C:\...` or a UNC share; only the other keys are forced inside that root. `GET /api/paths` calls `check_dir()` on all 12 folders (`bubba_paths.py:96-108`), which writes and deletes a temp file in each folder on every read. If the user saves `root` to a different folder while other keys were stored as absolute paths under the old root, those keys now sit outside the root and the services refuse to start.
- **Why it matters:** the Folders tab accepts a network share as a folder, and a slow or dead UNC path can block the request thread with no timeout. A GET route also writes files. Folders are meant to stay inside a chosen local root from `config/paths.json`.
- **Smallest fix:** keep browse read-only and reject UNC paths, add a short timeout or existence check before `iterdir`, and reject UNC for root. Make `check_dir` writability test optional on GET (do not write on a read). When saving `root`, validate that all absolute folder values are still inside the new root, or convert them to relative names.

#### 11. WARN — Generator first-run validation failure crashes; temp file can leak; `--no-validate` skips the guard

- **What and where:** `scripts/phase3_slot_config.py:597-618`: if validation fails and the output file does not exist yet (first run), the script skips the replace but then builds `summary` with `"bytes": out.stat().st_size` (`:617`), which raises `FileNotFoundError` instead of a clean exit 1. If the process is killed between `tmp_out.write_text` (`:566`) and `unlink`/`replace`, the `*.tmp-<pid>.yaml` file stays in `config/`. `--no-validate` (`:537, :569`) writes the live config with no validation; `START.md` says a bad config never lands on disk.
- **Why it matters:** a first run with a bad config gives a traceback and no summary. Leftover temp files confuse the config folder. The test-only flag can be used by mistake.
- **Smallest fix:** compute `bytes` from `tmp_out` or the existing `out` only when it exists; wrap temp creation/validation/replace in `try/finally` that removes `tmp_out` if it still exists; remove `--no-validate` or make it require `--out` to a temp path.

#### 12. WARN — Ports are hardcoded in the guard and launchers, not read from the config files

- **What and where:** `scripts/service_guard.py:17` hardcodes `WEBSITE_PORT = 8089`; the tool services allow only Origin on 8089 (`memory_service.py:1144`, `jspace_service.py:437`, `graph_service.py:958`). `start_bubba.py:27-31` and `stop_bubba.py:22` hardcode 8084/8087/8088/8089; `website_service.py` `UPSTREAM_PORTS` hardcodes 8080/8084/8087/8088. The generator allows a website port other than 8089 (any port not in the reserved set).
- **Why it matters:** if a user changes the website or tool port in `config/*.json` (which the generator accepts), the website chat Origin is rejected by the tool services and the launcher waits on the wrong ports. The config and code disagree.
- **Smallest fix:** either make the generator require the fixed port map (website 8089, memory 8084, J-Space 8087, graph 8088), or read the ports from the config files in the guard, launchers and website upstreams.

### NOTE

#### 13. NOTE — Website graph read still uses `mode=ro` on a WAL database

- **What and where:** `scripts/website_service.py:544` opens `graph.db` with `mode=ro`; the graph service sets WAL (`graph_service.py:251`). No change in fix pass 1.
- **Why it matters:** low. SQLite may need to create or touch the `-shm` side file in the graph folder.
- **Smallest fix:** open read-write with `PRAGMA query_only=ON`, or use `immutable=1` only when the graph service is stopped.

#### 14. NOTE — Old clean-stop script still opens DB read-write and uses shell tools and English text

- **What and where:** `scripts/phase8_clean_stop.py:92, 114` still open the databases read-write, `:123` runs `df -h /e /f`, `:153` runs `du`, `:78` checks `startswith('E:')`, and the port check matches the English word `LISTENING`. The new `stop_bubba.py` is separate and does not have these faults.
- **Why it matters:** the old script fails quietly on a normal Windows PC without Git Bash tools and still has hardcoded E: checks. It is an old phase script, not the new stop path.
- **Smallest fix:** retire the old script or mark it test-only; use `mode=ro`, `shutil.disk_usage()` and Python file counts, and drop the the project drive check.

#### 15. NOTE — Chat failure still removes history but leaves the user bubble; no client timeout

- **What and where:** `website/app.js:738` adds the user bubble, `:759` pops the user turn from `state.history` on error; no `AbortController` exists in the file.
- **Why it matters:** history and screen disagree after a failed request; a long server call leaves the page waiting with no cancel.
- **Smallest fix:** keep the user turn in history, or remove the bubble too. Add an `AbortController` timeout near the server chat limit.

#### 16. NOTE — Memory `/health` reads `manager.procs` without the lock

- **What and where:** `scripts/memory_service.py:1119` does `list(manager.procs.keys())` outside `self.lock`; other threads resize `procs` in `_start_model`/`_stop_model`.
- **Why it matters:** low. A concurrent load or unload can raise `RuntimeError: dictionary changed size during iteration` and return a 500 from `/health`. `stats()`/`manager_state()` are now locked.
- **Smallest fix:** take a copy of the keys under `self.lock`, or use `manager_state()`.

#### 17. NOTE — Memory delete leaves orphan rows; update does not refresh summaries

- **What and where:** `scripts/memory_service.py:delete_fact` removes the fact, chunks, graph nodes and edges, but leaves its `raw` row, `episodes` row, `searches` references, summary rows and `entities` rows. `update_fact` updates the fact, chunks and graph labels but not the session summary text.
- **Why it matters:** low. Search over chunks ignores the deleted fact, but counts, summaries and entity mentions keep stale data.
- **Smallest fix:** document that delete is partial, or also delete the orphan summary links and decrement entity mentions; rebuild the session summary text on update/delete.

#### 18. NOTE — Website folder save refreshes only in-memory root/graph path; the note mentions only the main folder

- **What and where:** `scripts/website_service.py:337-353` (`save_folder`) updates `self.root`, `self.dirs`, `self.graph_db`, but not `self.static_dir`, `self.data_dir` or log paths; the note says "Restart the services to use a new main folder".
- **Why it matters:** low. Changing the website folder or any tool folder also needs a restart, and the note does not say so; the running website keeps serving the old static folder.
- **Smallest fix:** update the note to "Restart the services to use new folders", and update static/data paths too or reject a save that changes them while running.

#### 19. NOTE — Launcher hardcodes the main 4B model file name

- **What and where:** `scripts/start_bubba.py:83` checks `ornith.get("model")` and the literal `"Qwen3.5-4B-Q4_K_M.gguf"`, not the main model path that `phase3_slot_config.py` uses (`MODEL_4B`).
- **Why it matters:** low. If the main 4B model path changes in the generator or config, the launcher check is wrong. Also `PID_FILE.write_text` (`:151`) runs only at the end, so a failed start leaves earlier PIDs unrecorded (related to WARN 1).
- **Smallest fix:** read the main model path from one source (for example `bubba_paths.MODELS / "Qwen3.5-4B-Q4_K_M.gguf"` or a shared constant), and write the PID file after each service starts.

#### 20. NOTE — Stale text and doc/code mismatches after fix pass 1

- **What and where:** `GamePlan/README.md:7, 69` still say "Awaiting audit 4"; the file table omits 06, 07, 08 and 09 files. `config/website.json:2` still carries old drive wording (the line claims a rule that `save_paths` no longer enforces for `root`). `phase3_common.py:2` and `phase5_common.py:2` docstrings still carry the old drive wording. `backups/README.md` does not list the fix pass slot2 backup (only `logs/phase9-fixpass1-backup-check.txt` does). `backups/config-history/` will grow with one copy per generator run and is not counted in the slot rotation.
- **Why it matters:** low. Readers see stale state and a backup record only in a log file.
- **Smallest fix:** update `GamePlan/README.md` loop state and file table; update the docstrings and website config text; record the fix pass backup in `backups/README.md`; add a small rotation or count for `backups/config-history` in the new backup script.

---

## What I could not check

- I did not start any service, load any model, run any test script, call any API, or open `memory.db`/`graph.db`. All statements come from reading files and line numbers.
- I did not run the generator or `llama-swap -validate`. The relative-path working-folder issue (WARN 7) is from reading the code and has not been tried with llama-swap from another folder.
- I did not test a real browser, a UNC path, a symlink/junction, or `Origin: null` against a running service; the guard and browse findings are from the code paths.
- I did not test the launcher or stop script on Windows; the PID-file and child-process findings are from the code paths.
- I did not click the new Folders tab in a browser or check its small-screen layout (same open item as the fix pass note).
- I did not re-read every old phase test script; the hardcoded the project drive checks found by search are noted, not audited in detail.

## Summary

- **FAIL: 0** — all round 1 FAIL items are closed except item 4 (portable root/start guide), which is closed for the runtime stack with smaller follow-up WARN/NOTE items. No fix pass 1 claim is false.
- **WARN: 12** — stop script trusts PID file and misses memory child ports; memory search `k`/`candidate_k` unbounded and `entities`/`triples` types unchecked; memory startup still kills any process on 8085/8086; no port-conflict check and any 200 health accepted; website graph snapshot still unbounded and slow; test keywords, graph prompt and router rule 6 still wrong; generator misses slot host/ports, quoting and relative-path cwd; backup rotation still hardcoded with no 400 GB check; llama-swap log only via launcher; Folders browse/save allow UNC, other drives and C: root; generator first-run validation failure crash and stale temp; hardcoded ports vs config ports.
- **NOTE: 8 open** (items 13–20) plus round 1 notes 15–17 and 19–21 still open; round 1 note 18 (request log lock) is closed.

Top items for fix pass 2: WARN 1 (stop script safety), WARN 6 (test keywords and router rule 6), WARN 8 (backup rotation and 400 GB cap), WARN 2 and WARN 3 (memory input and cleanup), and WARN 10 (path policy on C:/UNC).

Verdict: **CLEAN — 0 FAIL, 12 WARN, 8 NOTE (open WARN items remain; fix them before publishing if time allows).**
