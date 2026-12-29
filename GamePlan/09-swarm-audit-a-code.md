# 09 — Swarm Audit A of 3: Code Audit (2026-12-21)

Status: read-only code audit of the final build (llama.cpp b13435, CUDA, llama-swap v284). No code, config or data was changed. No GPU, no model load, no service start. The only file written is this one.
Related: [[README]], [[01-gameplan]], [[08-audit-4]], [[Server and Ports]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Trainer Website]], [[Fresh Project - Stack]].

Plain words used here:
- **Loopback:** the local address `127.0.0.1`. Only this PC can connect.
- **CSRF:** a web page on another site makes the browser send a request to a local service.
- **WAL:** SQLite's write-ahead log mode. It adds `-wal` and `-shm` side files.
- **Generator:** `scripts/phase3_slot_config.py`, which writes `config/llama-swap.yaml`.
- **Slot:** the drafter model entry picked by `drafter.model`.

Severity:
- **FAIL:** fix before publishing.
- **WARN:** real risk or gap. Fix before publishing if time allows.
- **NOTE:** small issue, stale text or observation.

Files read: `GamePlan/README.md`, `01-gameplan.md`, `08-audit-4.md`; vault notes `Fresh Project - Stack`, `Server and Ports`, `Memory Overview`, `J-Space`, `Graph and Graph RAG`, `Trainer Website`; `backups/README.md`; `scripts/website_service.py`, `jspace_service.py`, `graph_service.py`, `memory_service.py`, `phase3_slot_config.py`, `router.py`, `phase8_clean_stop.py`, `phase3_common.py`, `phase5_common.py`, `phase8_common.py`, `phase9_part3_backup.py`, `phase9_memory_backup.py`, `phase9_jspace_fix_backup.py`; `config/llama-swap.yaml`, `drafter.json`, `ornith.json`, `memory.json`, `jspace.json`, `graph.json`, `website.json`, `router-fixed-prompts.json`; `website/app.js`, `index.html`, `styles.css`; folder list of `the project root`; file sizes of the four website files (`wc -c`).

Checks run: read-only file reads, `code_search`, and one `wc -c` on the website files. Website sizes match the docs: 15,431 + 31,557 + 38,118 + 505 = 85,611 bytes. Nothing was started or executed.

---

## Ranked findings

### Must fix before publishing (FAIL)

#### 1. FAIL — Memory, J-Space and graph services accept cross-site requests and any Content-Type

- **What and where:** `scripts/memory_service.py` Handler starts at line 953. It has no Host check, no Origin check and no Content-Type check. `scripts/jspace_service.py` Handler `_body`/`do_POST` lines 382-392 and 424. `scripts/graph_service.py` Handler `_body`/`do_POST` lines 719-728 and 762. All three parse the body as JSON no matter what header says. None binds a guard at startup. Compare the website service, which has `host_allowed`, `origin_allowed` and the JSON Content-Type guard (`website_service.py:833-990`).
- **Why it matters:** any web page open in the user's browser can send a `no-cors` POST with `Content-Type: text/plain` and a JSON body to `http://127.0.0.1:8084`, `:8087` or `:8088`. That can save or change memory, add graph notes, fill J-Space, unload the memory models or shut the services down. The services are loopback only, but the browser is on the same PC. This is a local CSRF hole.
- **Smallest fix:** add the same Host guard and Origin guard used by the website service to all three handlers. Require `Content-Type: application/json` on POST (415 otherwise). Reject wrong Host (403) before any action.

#### 2. FAIL — Memory service does not enforce the 127.0.0.1 and inside-root rules; the generator does not check its config

- **What and where:** `scripts/memory_service.py:205-206` takes `database` and `data_dir` from config and creates them without an E: drive check. `scripts/memory_service.py:1073-1075` takes `host` from config and binds it without a `127.0.0.1` check. `scripts/phase3_slot_config.py:101-137` (`load_memory`) checks fields, file existence and ports, but does not check `service.host == 127.0.0.1` or that `data_dir`, `database` and log paths are on E:. J-Space (`phase3_slot_config.py:167`), graph (`:212`) and website (`:258`) do check E:. The other services also refuse a non-loopback host at startup.
- **Why it matters:** the hard rules are "all services bind to 127.0.0.1 only" and "all paths stay inside the root from `config/paths.json`". A small config edit (or `--host`) can expose memory on the LAN or point `memory.db` outside the root, and both the service and the generator will accept it. Current `config/memory.json` is correct, so this is an unguarded rule, not a current misconfiguration.
- **Smallest fix:** in `MemoryManager.__init__` raise `SystemExit` if host is not `127.0.0.1` or if `data_dir`/`database`/log drive is not the project drive. Add the same checks to `load_memory()` in the generator.

#### 3. FAIL — The generator overwrites the live llama-swap config before it validates it

- **What and where:** `scripts/phase3_slot_config.py:504` writes `out.write_text(text, ...)` to the default live path `config/llama-swap.yaml`. Validation runs after that at line 556 (`validate(out)`), and the script exits 1 on failure. The bad file is left in place.
- **Why it matters:** one bad config value (for example a missing file or a bad port) replaces the last working `llama-swap.yaml` with an invalid file. The next server start then fails. The plan says to back up and roll back on failure; the generator does neither.
- **Smallest fix:** write the rendered YAML to a temp file, validate the temp file, and replace the live file only when validation passes. Keep a dated copy of the old file before replacing it.

#### 4. FAIL — A fresh install on another path or PC breaks; there is no start guide or launcher

- **What and where:** `ROOT` is hardcoded to `the project root` in `scripts/phase3_slot_config.py:43`, `phase3_common.py:13`, `router.py:26`, `jspace_service.py:43`, `graph_service.py:43`, `website_service.py:47` and every phase test/backup script. The tool and model paths (`tools/llama.cpp/b13435/...`, `tools/llama-swap/v284/...`, `models/...`) are also fixed under that root. `the project root` has no root project README, start script or installer (the root holds only `VaultTeaching.md` plus folders). Phase 10 of the plan lists the project start guide as a publish item, but it does not exist yet.
- **Why it matters:** a normal person who installs to `F:\Bubba` or `D:\Bubba` must edit source code before anything starts. The plan allows F: when needed. There is also no single documented start command for the full stack; the vault notes list separate `python` commands per service.
- **Smallest fix:** read the root from one place (for example an environment variable `BUBBA_ROOT` with default `the project root`, or a `config/root.json`), use it in all services and scripts, and add one root README and start script that checks Python, binaries, model files and ports.

---

### WARN

#### 5. WARN — Clean stop does not fail closed and does not stop Python services

- **What and where:** `scripts/phase8_clean_stop.py:31-43` sends `/admin/shutdown` to website, graph, J-Space and memory, then calls `p.c.kill_all()`. `kill_all()` in `scripts/phase3_common.py:119-124` kills only `llama-swap.exe` and `llama-server.exe` by image name. It never stops the Python services. Lines 48-53 only count `tasklist python.exe` lines in the log; the script still exits 0. `kill_all()` also kills every `llama-server.exe` on the machine, not only this project's children.
- **Why it matters:** if a service is hung or its shutdown reply is lost, it stays running after "clean stop". The log does not fail. On a PC that runs another llama.cpp server, the clean stop kills that too.
- **Smallest fix:** after the shutdown probes, wait for the four ports to close. If a port is still listening, stop the owning PID from `netstat -ano` only when its image is the expected Python/llama process. Exit nonzero if any check fails. Kill only child PIDs owned by this stack.

#### 6. WARN — Memory stats and manager state read shared dicts without the lock

- **What and where:** `scripts/memory_service.py:467-476` (`manager_state`) iterates `self.procs.items()` and `scripts/memory_service.py:924-951` (`stats`) calls `_table_counts()` and `manager_state()` with no `self.lock`. `self.procs` is changed under the lock in `_start_model`/`_stop_model`/`unload_all` (`:342`, `:356`). The website calls memory `/stats` from `/api/status` every few seconds (`website_service.py:368-378`).
- **Why it matters:** a concurrent save/search/unload or the monitor thread can resize `self.procs` while `/stats` iterates it. That raises `RuntimeError: dictionary changed size during iteration` and returns a 500. It can also read a half-updated state.
- **Smallest fix:** wrap `stats()` and `manager_state()` in `with self.lock:` or take a copy of `self.procs` under the lock.

#### 7. WARN — Unbounded POST bodies and weak input checks in the tool services

- **What and where:** `scripts/jspace_service.py:382-392` and `scripts/graph_service.py:719-728` read `Content-Length` bytes with no size cap. `scripts/memory_service.py:976-986` also has no size cap and does not check that the JSON body is an object (a list or string gives a 500, not 400). `scripts/memory_service.py:662-665` accepts any `k` and `candidate_k`, including negative or huge values. `scripts/memory_service.py:551-552` iterates `entities` and `triples` with no type check, so a string `entities` makes one entity per character.
- **Why it matters:** a local client or a cross-site request (finding 1) can send a huge body and exhaust RAM. Bad input can crash a request with 500 or return very large responses.
- **Smallest fix:** add the 2,000,000-byte body cap from `website_service.py:893-905` to all three services. In memory `_body`, require a dict. Clamp `k` and `candidate_k` to a small range (for example 1-50). Require list types for `entities` and `triples`.

#### 8. WARN — Memory cleanup kills any process on ports 8085 or 8086

- **What and where:** `scripts/memory_service.py:292-303` runs `netstat -ano`, finds any LISTENING PID on the embed/rerank ports and calls `p.stop_pid(pid)` (forced `taskkill /F /PID` at `phase5_common.py:40-45`). It does not check the image name or that the PID belongs to this service.
- **Why it matters:** if another program uses port 8085 or 8086, starting the memory service kills it without warning.
- **Smallest fix:** check the process image is `llama-server.exe` before killing. Only kill PIDs recorded by this service when it started them.

#### 9. WARN — No port-conflict check; child health check accepts any listener on 8085/8086

- **What and where:** all four services call `ThreadingHTTPServer((host, port), ...)` directly (`website_service.py:1048`, `jspace_service.py:487`, `graph_service.py:822`, `memory_service.py:1075`) with no pre-check and no clear "port in use" error. `scripts/memory_service.py:329-346` treats any HTTP 200 from `http://127.0.0.1:<port>/health` as its own child server and stores the Popen process as loaded.
- **Why it matters:** if another process already listens on the port, the startup error is a raw traceback, and on Windows the default `HTTPServer.allow_reuse_address` can allow a second bind instead of failing cleanly. For memory, if another llama-server answers `/health` on 8085 or 8086, the service thinks its model loaded and then sends embed/rerank requests to the wrong server.
- **Smallest fix:** check each port before bind and print one clear error and exit 1. In `_start_model`, require that `proc.poll() is None` and that `/health` answers while the child is alive, and reject the start if the port was already owned before `Popen`.

#### 10. WARN — Website graph snapshot has no path cap and does slow title lookups

- **What and where:** `scripts/website_service.py:472-511` (`_longest_path`) walks up to 2 hops from every note and appends every path with no cap. It calls `_title()` inside the loops, which scans the `notes` list linearly for every lookup (`website_service.py:513-518`). The page calls `/api/graph` every 30 seconds (`website/app.js:748`). `config/graph.json` allows up to 2,000 notes and 8,000 links.
- **Why it matters:** the service was tested with 3 notes. At the allowed limits, one `/api/graph` call can build a very large path list and use a lot of CPU and memory, on each 30-second refresh. That competes with the model stack on a 4-core CPU.
- **Smallest fix:** build a `{id: title}` map once. Cap the path list (like `max_paths` in the graph service) and stop walking when the cap is reached, or compute only the best path instead of all paths.

#### 11. WARN — Production website has test-specific keywords and prompts; router rule 6 reports a false availability

- **What and where:** `scripts/website_service.py:78-83` (`AUTO_KEYWORDS`) includes test fixture words: `cedar-42`, `maple-77`, `nightingale`, `backup generator`, `oak room`, `pine room`, `library workshop`, `orchid`, `hidden store`, `cabinet`, `seed collection`. `SYSTEM_PROMPTS` at `website_service.py:58-76` tells the model to copy `best_path` exactly and to include "the final note's location fact". In `scripts/router.py:344-349`, rule 6 overwrites `available` with the memory service value and sets `address` to the memory service even though rule 6 is "hard reasoning stays on 4B". Line 419-420 then hardcodes the text `available: true` in the reason string.
- **Why it matters:** general user messages trigger test tools by accident, and the router can report `available: true` when the memory config is invalid. Rule 6 points at a memory address when no memory tool is involved.
- **Smallest fix:** replace the keyword list with general words (memory, graph, workspace and so on). Make the graph system prompt generic. In rule 6, remove the memory `address`/`available` override and build the reason from `MEMORY_SERVICE["available"]` (or remove the memory text).

#### 12. WARN — Generator does not check drafter and Ornith paths, ports or host

- **What and where:** `scripts/phase3_slot_config.py:60-82` (`load_drafter`) checks that the selected slot model file exists, but not its drive, port range, port collision or `slot.host`. `load_ornith` at lines 84-99 checks the model exists and entry fields, but not the drive or port collision. `server_cmd` writes paths unquoted into the YAML command.
- **Why it matters:** an drive-only violation in `drafter.json` or `ornith.json` passes both the generator and `llama-swap -validate`. A slot or Ornith port that collides with 8080-8089 also passes. A path with spaces or YAML-breaking characters breaks the command or config.
- **Smallest fix:** apply the same drive (the project drive), port-range and reserved-port checks used for J-Space/graph/website to `drafter.json` and `ornith.json`. Quote paths in generated commands and escape names in YAML strings.

#### 13. WARN — Backup rotation is manual, does not pick the oldest slot, and never enforces the 400 GB cap

- **What and where:** each backup script hardcodes one slot, for example `scripts/phase9_part3_backup.py:15` (`SLOT = slot1`) and line 50-53 deletes that whole slot with `shutil.rmtree(SLOT)` with no check that it is the oldest. The 400 GB limit is only printed as text at lines 71-73; no size check exists. `backups/README.md` states the one-main-plus-five-slots rule and "oldest is deleted". The README also records that no new backup slot was taken for the audit edit of `jspace_service.py`.
- **Why it matters:** a wrong slot value deletes the newest copy. The cap rule is not enforced anywhere in code. Skipping a backup before an edit breaks the project's own hard backup-before-edit rule.
- **Smallest fix:** write one `scripts/backup.py` that finds the oldest slot by date, checks that `main` exists, checks total size against 400 GB before and after, rotates only the oldest, and refuses to overwrite a non-empty newer slot. Run it before every edit.

#### 14. WARN — llama-swap logs only to stdout; no file log on E: for normal starts

- **What and where:** `config/llama-swap.yaml:23-26` sets `logLevel` and `logToStdout` but no log file. The documented start command in `Server and Ports` runs `llama-swap.exe` in a console with no redirect.
- **Why it matters:** the plan says "log every load and unload on E:". Test scripts redirect logs, but a normal user who starts llama-swap from the documented command keeps no server log on disk if the window closes. That loses the load/unload history and crash evidence.
- **Smallest fix:** configure llama-swap file logging if the build supports it, or change the documented start command and add a launcher that redirects stdout/stderr to a dated file under `logs\`.

---

### NOTE

#### 15. NOTE — Website graph read uses `mode=ro` on a WAL database; it may create `-shm` in the graph folder

- **What and where:** `scripts/website_service.py:440` opens `file:...?mode=ro` on `graph.db`, which runs in WAL mode (`graph_service.py:251`). SQLite may need to create or touch the `-shm` file when opening a WAL database.
- **Why it matters:** the docs call this snapshot read-only. The open can write the `-shm` side file in the graph folder, and it can fail if the folder is not writable. It stays inside the graph folder, so this is low risk.
- **Smallest fix:** open read-write with `PRAGMA query_only=ON`, or use `immutable=1` only when the graph service is confirmed stopped.

#### 16. NOTE — Clean stop opens the databases read-write and relies on shell tools and English text

- **What and where:** `scripts/phase8_clean_stop.py:92` and `:114` open `graph.db` and `memory.db` with default `sqlite3.connect()` although the comments say "read only". Lines 123 and 153 call `df` and `du`, which are not on a normal Windows PATH. The port check (lines 55-63) matches the English word `LISTENING`.
- **Why it matters:** on a normal Windows PC without Git Bash tools, the disk check silently logs an error. The database open is read-write even when the check only runs `SELECT`. Localized Windows output can break the `netstat` regex.
- **Smallest fix:** open databases with `file:...?mode=ro`. Use `shutil.disk_usage()` for free space and count files in Python for backups. Parse `netstat -ano` by the `LISTENING` state only if present, or use a fixed port check through the services.

#### 17. NOTE — Chat failure removes history but leaves the user bubble; no client-side timeout

- **What and where:** `website/app.js:605-639` (`sendChat`). On error it removes the last history item (`state.history.pop()`, line 638), but the user message bubble added at line 617 stays on screen. The fetch has no `AbortController` or client timeout.
- **Why it matters:** the next message is sent with history that does not match the visible chat. A server-side long tool loop can leave the page waiting with no cancel button.
- **Smallest fix:** keep the user turn in history, or remove the bubble too. Add an `AbortController` with a timeout near the server's chat limit.

#### 18. NOTE — Request logs in memory, J-Space and graph are appended without a lock

- **What and where:** `memory_service.py:969-973`, `jspace_service.py:182-187`, `graph_service.py:307-312`. The website logs under `_log_lock` (`website_service.py:296-303`), but the other services do not.
- **Why it matters:** with several concurrent requests, JSONL lines can interleave and become invalid JSON. Evidence logs then fail to parse.
- **Smallest fix:** add one `threading.Lock` per store and wrap the file append.

#### 19. NOTE — Memory search reads all chunks into Python; no retention limits

- **What and where:** `scripts/memory_service.py:678-693` loads every chunk and embedding row, parses each JSON vector and computes cosine for all of them. The database has no cap or pruning for `raw`, `facts`, `chunks`, `episodes` or `searches`.
- **Why it matters:** search time and RAM grow with the total number of saved facts. Current test data is small (8 live facts), so this was not visible.
- **Smallest fix:** add a simple row cap or age prune for `searches`/`episodes`, and consider a limit on chunks or a cached vector matrix when the count grows.

#### 20. NOTE — The "Unload all models" button leaves the memory pair on the GPU for up to 120 s

- **What and where:** `website_service.py:755-808` proxies llama-swap's unload only. The memory service owns the embed/rerank children and unloads them on idle after `idle_unload_seconds` (`config/memory.json`, default 120) or when VRAM is tight (`memory_service.py:441-463`).
- **Why it matters:** the page can show 0 models loaded while about 2 GB of VRAM is still held by the memory pair. Docs note this, but the button label does not.
- **Smallest fix:** after a successful unload-all, also call memory `POST /admin/unload` when memory is online, or label the button "Unload chat models".

#### 21. NOTE — Stale plan README state and doc gaps

- **What and where:** `GamePlan/README.md:7` and line 69 still say "Awaiting audit 4" even though `08-audit-4.md` exists and its verdict is CLEAN. The README file table lists only files up to `04-research-1.md`; audits 2, 3 and 4 are absent. The backup README records that the post-audit edit of `jspace_service.py` had no new backup slot.
- **Why it matters:** the loop state and file index are stale, so a new reader sees the wrong next step. The missing backup slot contradicts the hard rule.
- **Smallest fix:** update the README loop state and file table. Take a backup slot before the next edit and record it.

---

## What I could not check

- I did not start any service, load any model, run any test script, or call any API. All findings come from reading files, line numbers and one file-size check.
- I did not open `memory.db` or `graph.db`, so live row counts and database health are not verified here.
- I did not test concurrency, malformed requests, port conflicts or a real browser against the services; those findings are from the code paths.
- I did not run `llama-swap -validate` or the config generator; the validation-order finding is from reading `phase3_slot_config.py`.
- I did not inspect `logs/` contents or the older phase scripts beyond the helper functions cited. The old phase test scripts contain many hardcoded test values; they are not part of the running stack, so I did not audit them in detail.
- Browser layout, visual look and accessibility were not reviewed here (this is a code audit only).

## Summary

- **FAIL: 4** — cross-site request hole on memory/J-Space/graph; memory service does not enforce loopback and E:-only rules (and generator does not check it); generator overwrites the live llama-swap config before validation; no portable root path or start guide for a fresh install.
- **WARN: 10** — clean stop can leave Python services and kills all llama processes by image name; memory stats race; unbounded bodies and weak input checks; memory cleanup kills by port; no port-conflict check and child health accepts any listener; website graph path search has no cap; test-specific website keywords and false router rule-6 availability; generator misses drafter/Ornith E: and port checks; manual backup rotation with no oldest check and no 400 GB cap; llama-swap has no file log on E:.
- **NOTE: 7** — WAL read-only snapshot side file; clean-stop read-write DB open and shell-tool dependence; chat error history mismatch and no client timeout; unlocked request logs; unbounded memory retrieval data; unload-all leaves memory pair on GPU up to 120 s; stale plan README state.

Top items to fix before publishing: findings 1, 2, 3 and 4. Finding 1 is the highest security risk. Finding 3 is the easiest way to break the server stack. Finding 4 blocks a normal person from installing on another path.
