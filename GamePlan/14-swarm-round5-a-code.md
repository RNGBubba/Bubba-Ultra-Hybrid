# 14 — Swarm Audit Round 5 A: Code Re-audit After Fix Pass 4

Date: 2026-12-21. Read-only code audit of HEAD `e223734` (with docs commit `c3166f7`). No code, config or data was edited. No GPU work, no model load, no stack start, no training. The only new project file written is this note. I ran the no-GPU suites (they rewrote their own evidence logs under `logs/`), checked ports before and after, and removed my own temp outputs.

**Verdict: CLEAN — 0 FAIL / 3 WARN / 4 NOTE (new findings).**

Plain words:
- **Guard:** `scripts/service_guard.py`, the shared port map and health helpers.
- **Root:** the main folder from `config/paths.json` key `root` (`"."` now resolves to `the project root`).
- **PID:** the number Windows gives one running process.

Files read for this audit: `GamePlan/12-swarm-round4-a-code.md`, `12-swarm-round4-b-tests.md`, `12-swarm-round4-c-docs.md` (summarised from the fix-pass report where large), `13-fix-pass4-a-code-tests.md`, `13-fix-pass4-b-docs.md`; `scripts/service_guard.py`, `bubba_paths.py`, `stop_bubba.py`, `start_bubba.py`, `memory_service.py`, `website_service.py`, `phase3_slot_config.py`, `phase3_common.py`, `phase2_common.py`, `phase5_common.py`, `phase7_common.py`, `phase8_common.py`, `phase8_clean_stop.py`, `router.py`, `backup.py`, the five `phase9_clean_stop_*` helpers, the six `phase9_*_test.py` suites, `phase8_logic_check.py`, `phase8_smoke.py`, `phase2_vault_check.py`, `test_download_scripts.py`, `website/app.js`, `website/index.html`, `config/paths.json`, `config/llama-swap.yaml`, `config/drafter.json`, `config/ornith.json`, `config/memory.json`, `config/jspace.json`, `config/graph.json`, `config/website.json`, `backups/README.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `.gitignore`, and `tools/llama-swap/v284/README.md`.

---

## Part 1 — Round-4 code WARN and NOTE recheck

| Round 4 item | State | Proof in live code (file:line) |
| --- | --- | --- |
| W1 Port map copied as literals in helper modules and generator | **CLOSED** (named files; residual helpers are new NOTE 2) | `phase3_slot_config.py:88-89` reserved sets from `sg.FIXED_PORTS`, `:221,247,284,327`; `phase5_common.py:23-25`; `phase7_common.py:24-27`; `phase8_common.py:21`; `router.py:53-54,59,73,104`; `memory_service.py` `_swap_running` uses `sg.PORTS["llama_swap"]`. Test `stack_modules_no_literal_ports` at `phase9_config_validate_test.py:219` passes 73/73. Remaining literals in `phase3_common.py:32-33` and `phase2_common.py:30` are outside the six checked files. |
| W2 `phase2_common.stop_all_llama` kills by image name | **CLOSED** | `phase2_common.py:113-123` delegates to `stop_bubba.stop_recorded_processes`; no `/IM` or `taskkill` in the file (grep). Stop test adds `phase2_common.py` at `phase9_stop_ownership_test.py:164-166,175-178`, 21/21 pass. |
| W3 Website status and unload accept any 200 | **PARTLY** | Status paths fixed: `website_service.py:114-126` (`health_payload_ok` checks status, service, port), `:488-527` (`get_llama_swap_state` also requires `/running` shape), `:529-570` (`get_service_state` uses `sg.SERVICE_NAMES` and `sg.SERVICE_PORTS`). Unload path NOT fixed to the stated standard: `:934-941` checks only `/health` with `swap_health_ok` (`:129-132`, status ok only) and does NOT require the `/running` shape before `POST /api/models/unload` (`:942`). `chat` also still accepts any 200 on `/health` (`:803-807`). See new WARN 3. |
| N1 Router availability is config-only | **OPEN** (fix report says left open) | `router.py:39-63` docstring says no live HTTP probe; `:147-149` built once at import. Matches docs. |
| N2 Generator input weaknesses | **PARTLY** | Ornith entry checks and quoted alias are in: `phase3_slot_config.py:92-98` `check_flags`, `:127,155`, `:167-187` entry key/name/ctx/mtp checks, `:432` `--alias {yaml_quote(alias)}`; config tests `rejects_ornith_entry_*`, `rejects_ornith_flag_newline`, `generated_alias_is_quoted` pass. Residual: memory model flags still only checked as non-empty strings, no newline/quote check (`phase3_slot_config.py:226-228`). See NOTE 4. |
| N3 `backup.py` date shape, stale stage, README | **PARTLY** | Stale stage prune at `backup.py:112-114`; README record append at `:218-224`. Date validation added at `:106-111`, but it calls `fail()` before `fail` is defined at `:125` (and before `log_file`/`lines` exist). A bad `--date` crashes with `UnboundLocalError`; reproduced: `python -B scripts/backup.py --date bad` exits 1 with a traceback and writes no fail log. See new WARN 1. |
| N4 `.gitignore` cache rules | **CLOSED** | `.gitignore:6-7` adds `__pycache__/` and `*.pyc`. |
| N5 Chat error history and no client timeout | **CLOSED** | `website/app.js:92-111` `fetchJson` with `AbortController` (line 96); chat timeout 305000 ms at `:764`; error keeps an assistant history entry at `:771-776`. |
| N6 "Unload all models" label leaves memory pair | **PARTLY** | JS label renamed to "Unload llama-swap models" at `website/app.js:402,809,832`; unload still calls llama-swap only (documented). Residual: initial HTML button text is still "Unload all models" at `website/index.html:219`, and the footnote at `:223` says "Unload all". See NOTE 3. |
| N7 Memory delete orphan rows / update summaries | **OPEN** (fix report says left open) | `memory_service.py:1187-1232` update changes facts, chunks, graph labels only; `:1234-1262` delete removes graph nodes/edges, chunks and fact only; `raw`, `episodes`, `summaries`, `entities` and `searches` rows stay. |
| N8 Memory search reads all chunks; no retention | **OPEN** (fix report says left open) | `memory_service.py:944` selects every chunk joined to facts/raw and scores in Python; no prune path exists. |
| N9 WAL read-only / old helpers read-write open and `du` | **PARTLY** | Website graph read no longer uses `mode=ro`: `website_service.py:610-611` opens `sqlite3.connect(...)` then `PRAGMA query_only=ON` (a read-write connection with writes blocked, not a true read-only mode). Five helpers do the same: `phase9_clean_stop_part2a.py:149-150`, `part2b.py:167-168`, `mem_end.py:160-161`, `jspace_fix.py:181-182`, `part3.py:164-165`. `du` is gone, but the replacement is wrong: `shutil.disk_usage(backups).used` reports the whole drive's used space as "backups size" (`part2a:165`, `part2b:240`, `mem_end:192`, `jspace_fix:331`, `part3:233`). The source-grep test `phase9_stop_ownership_test.py:242-246` only checks strings, not values. See new NOTE 1. |
| N10 Stale backup README and manual start command | **OPEN** (fix report says docs scope) | `backups/README.md:3` still says "on E:"; `:17` still repeats the old slot1 rotate paragraph. `backup.py:218-224` now appends new records after a good backup, but does not remove stale text. |
| N11 Long split facts; uncapped session/source/tags | **CLOSED** (new truncation fault in the same code, new WARN 2) | `memory_service.py:219-245` `MAX_FACT_CHARS=2000`, `MAX_FACTS=50`, `split_facts` cuts long parts at word boundaries; `:747-779` text/facts/fact item/session/source/tags caps (session/source 200, tags 50 x 200). Memory suite 60/60 includes caps and `split_facts_clips_long_part`, `save_long_text_split_ok`. |
| N12 Memory child ownership details | **PARTLY** | `stop_bubba.py:219-263` checks dict entries, model in command line, `sg.port_owner`, and prunes dead entries; `memory_service.py:447-496` uses `sg.port_owner`, image, model and recorded port, and prunes dead entries. Residual: both check image NAME only (`stop_bubba.py:253` `name != "llama-server.exe"`; `memory_service.py:481` `image.lower() != "llama-server.exe"`), not the exact `tools/.../llama-server.exe` path; `memory_service.py:488` also skips the model check when `model` is empty. Narrow PID-reuse risk remains. |
| N13 Corrupt PID file crashes stop | **CLOSED** | `stop_bubba.py:288,298,319` validate dict values for services, children path and llama-swap; test `corrupt_pid_file_values_refused` (`phase9_stop_ownership_test.py:180-193`) is in 21/21. |
| N14 Vault check skips unknown suffixes / line-wrapped names | **PARTLY** (fix report says partly) | Backslash normalisation fixed at `phase2_vault_check.py:144-146`; still `TEXT_EXT` only (`:65,82,102`) and line-by-line scan. |
| N15 `read_paths` outside-root / test name | **CLOSED** | `bubba_paths.py:34-69`, inside-root refusal at `:60-68`; test calls `bp.read_paths` and `bp.load_paths` at `phase9_paths_web_test.py:142-143`, 31/31 pass. |
| N16 Guard/config tests clean temp only at end | **CLOSED** | `atexit.register` at `phase9_service_guard_test.py:93` and `phase9_config_validate_test.py:46`. |
| N17 Commit attribution mismatch | **PARTLY** (historical) | New fix commit `e223734` includes the code and test changes (git stat lists 29 files). Old pass-hash record is still not rewritten. Also minor: the fix report says `config/llama-swap.yaml` was edited in 4A ("added the generator's quoted aliases"), but `git log -- config/llama-swap.yaml` shows the last change is `c3166f7`; the live file is valid and quoted (`config/llama-swap.yaml:68,89,105,121,137,153,171`). |
| N18 Old phase scripts keep folder/model literals | **OPEN** (fix report says left open) | `phase2_common.py:23-30` (`ROOT / "models"`, `MODELS`, `MODEL_4B`, `PORT = 8081`); `phase6_common.py:17`; old `phase*_clean_stop.py` scripts. Not in the runtime start/stop path. |

### Claimed docs-pass config changes (live check)

- `config/paths.json:3` root is `"."`; all folder keys are relative names.
- `config/llama-swap.yaml` uses relative `tools/...` and `models/...` paths (`:64,67` and the rest) with quoted aliases (`:68` etc.).
- `tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` returned `config is valid: 7 model(s), 0 peer(s)`, exit 0.
- Fresh-clone config JSON files (`drafter.json`, `ornith.json`, `memory.json`, `jspace.json`, `graph.json`, `website.json`) all hold relative paths; no drive letter found.
- The generator still writes absolute paths (`phase3_slot_config.py:378-382` `yaml_path`) and the config test requires that (`phase9_config_validate_test.py:100-112`). A rebuild changes the committed relative file to absolute paths for the reader's own root. Not a fault; listed under could-not-check because no live start was run.

---

## Part 2 — New findings

### WARN

#### New W1. WARN — `backup.py` bad `--date` crashes instead of failing cleanly

- **Where:** `scripts/backup.py:107` and `:111` call `fail(...)`; `def fail` is at `:125`, after those calls, and `log_file`/`lines` are defined at `:115-124`.
- **What it does:** any `--date` that is not `YYYY-MM-DD` or not a real date raises `UnboundLocalError: cannot access local variable 'fail'`. Reproduced: `python -B scripts/backup.py --label audit5 --date bad` printed a traceback and exited 1; no fail log was written.
- **Why it is wrong:** the claimed N3 fix added validation that cannot report; the user gets a stack trace instead of the clear message, and the fail record is lost.
- **Exact change:** move `log_file`, `lines` and `def fail` above the date checks (or make a small top-level fail helper), then run the two date checks; verify `--date bad` exits 1 with `RESULT: FAIL - ...` in the log and no traceback.

#### New W2. WARN — `split_facts` silently drops facts after 50

- **Where:** `scripts/memory_service.py:223-245` (`split_facts` stops at `len(out) < MAX_FACTS` at `:233` and returns `out[:MAX_FACTS]` at `:245`); called from `save` at `:750-752`.
- **What it does:** a text of up to 8000 chars with many short sentences (for example `"a. b. c. ..."`) splits into more than 50 parts; only the first 50 are stored as facts/chunks, the rest are dropped, and `save` returns `"ok": True` with no truncation flag. The `raw` row keeps the full text, but search cannot find the dropped facts.
- **Why it is wrong:** this is a cap that truncates real memory and hides it. Explicit `facts` lists over 50 are rejected (`:748-753`), but auto-split text is silently cut.
- **Exact change:** after `split_facts(text)`, if the split produced more parts than `MAX_FACTS`, raise `ValueError("text splits into more than 50 facts; send a shorter text or an explicit facts list")` (400 on HTTP), or keep all parts; never drop silently. Add a test with >50 short sentences that expects 400 and no side effect.

#### New W3. WARN — Website unload can report success without confirmation

- **Where:** `scripts/website_service.py:934-976`; route `:1148`; client `website/app.js:814-834`.
- **What it does:**
  - `unload_models` checks `/health` with `swap_health_ok` (status ok only) and does NOT require the llama-swap `/running` shape before `POST /api/models/unload` (`:936-942`). Any listener on 8080 that returns `{"status":"ok"}` receives the unload POST.
  - After the POST, `running` starts as `None` (`:945`); if `/running` never answers 200, `running` stays `None` and the output reports `"running": []` (`:973`) and `"ok": res["status"] == 200` (`:972`) — no check that the list is actually empty or that the server was llama-swap.
  - The POST route always returns HTTP 200 (`:1148`), even when `out["ok"]` is false.
  - `website/app.js:828` decides the toast from `res.running && res.running.length === 0` only; it never checks `res.ok`. So a failed llama-swap unload (HTTP 404/500) with no models running shows "Llama-swap models unloaded."
- **Why it is wrong:** this is the residual of round-4 W3 and an error path that claims success without confirmation.
- **Exact change:** before the POST, require `sg.swap_healthy(self.upstreams["llama_swap"])` or a `/running` JSON list shape; track `confirmed = False` and set it only when a `/running` reply is a list and empty; set `ok = (post_status == 200 and confirmed)` and `running` to `None` when unknown; return 502/503 (not 200) when `ok` is false; in `handleUnload` check `res.ok` and show an error toast when false, and send `res.running === null` as "not confirmed". Add a check for a 200 `/health` foreign reply with no `/running`.

### NOTE

#### New N1. NOTE — Clean-stop helpers report the whole drive used space as backups size

- **Where:** `scripts/phase9_clean_stop_part2a.py:165`, `phase9_clean_stop_part2b.py:240`, `phase9_clean_stop_mem_end.py:192`, `phase9_clean_stop_jspace_fix.py:331`, `phase9_clean_stop_part3.py:233`.
- **What it does:** `shutil.disk_usage(str(ROOT / "backups")).used // 1024` is the used space of the whole volume, then logged as `backups size: N KB`.
- **Why it is wrong:** the value is not the backups folder size; the old `du` was wrong for another reason (not native on Windows). The source-grep test does not check the number.
- **Exact change:** sum file sizes under `bp.BACKUPS` (same as `backup.py` `dir_bytes` or `phase8_clean_stop.py:176`), for example `sum(p.stat().st_size for p in (ROOT/"backups").rglob("*") if p.is_file()) // 1024`.

#### New N2. NOTE — Remaining port literals and any-200 helper outside the checked files

- **Where:** `scripts/phase3_common.py:32-33` (`FRONT = ...:8080`, `DIRECT = ...:8081`), `scripts/phase2_common.py:30` (`PORT = 8081`), `scripts/phase3_common.py:170-173` (`health_ok` returns true on any HTTP 200). The literal test at `phase9_config_validate_test.py:216-219` checks only the six modules, so it cannot catch these.
- **Why it is wrong:** these are shared helpers used by Phase 3–8 test scripts (`phase7_common.py`, `phase8_common.py`, `phase3_common.Swap`, `timed_load`, `stop_everything`). If `service_guard.PORTS` changes, they go stale; `health_ok` still accepts a foreign 200 (the residual named in round-4 W1).
- **Exact change:** build `FRONT`, `DIRECT` and `PORT` from `sg.PORTS["llama_swap"]`, `sg.PORTS["model_4b"]`; make `health_ok` call `sg.swap_healthy`/`sg.service_healthy` or check `status=ok`; add `phase3_common.py` to `stack_modules` in `phase9_config_validate_test.py`.

#### New N3. NOTE — Initial HTML button still says "Unload all models"

- **Where:** `website/index.html:219` (button text) and `:223` (footnote "Unload all"); `website/app.js:402` changes it only after status render.
- **Why it is wrong:** round-4 N6 renamed the JS labels (`app.js:402,809,832`) because the button unloads llama-swap models only, not the memory pair; the first paint still shows the old label.
- **Exact change:** change the `index.html` button text to "Unload llama-swap models" and the footnote to "Unload llama-swap".

#### New N4. NOTE — Memory model flags are not checked for newlines/quotes

- **Where:** `scripts/phase3_slot_config.py:226-228`.
- **What it does:** checks only that `mode_flag`, `common_flags`, `gpu_flags`, `cpu_flags` items are non-empty strings; `check_flags` (`:92-98`, newline and double-quote refusal) is used for drafter (`:127`) and Ornith (`:155`) but not for memory.
- **Why it is wrong:** round-4 N2 asked for the flag check in the generator; the memory config is the one remaining input not checked. Risk is low because these flags are split with `shlex.split` for argv, not written to YAML, but the check is incomplete.
- **Exact change:** build `flags = [m["mode_flag"]] + ...` and call `check_flags(flags, f"memory model {key!r}")`; also check `alias` is a non-empty string without newlines.

---

## Part 3 — Regression checks in the named areas

- **Ports from `service_guard.PORTS` / `FIXED_PORTS`:** runtime paths (`start_bubba.py:35-65`, `stop_bubba.py:34-38`, four services, generator, router, website upstreams) use the map. No wrong port found. Remaining literals are only in `phase3_common.py:32-33`, `phase2_common.py:30` and old phase scripts; see new NOTE 2.
- **PID-only stop paths:** `stop_bubba.py:265-336` checks recorded PID, exact image path and script/config (or memory child name/model/port owner); corrupt PID file is refused; test 21/21 includes a foreign listener that stays alive. Residual: memory children check image name only (`stop_bubba.py:253`, `memory_service.py:481`); no wrong-port or cross-process kill found.
- **Relative `config/llama-swap.yaml` and root `"."`:** `bubba_paths.py:34-69` resolves `"."` to the install folder, refuses UNC and outside-root values; all service configs use relative paths; `-validate` passes. Live start not run; see could-not-check.
- **Memory caps:** `memory_service.py:747-779` caps text 8000, facts 50, fact item 2000, triples 100 x 1000, entities 100 x 200, session/source 200, tags 50 x 200; split facts clip at 2000. The only truncation fault is silent drop over 50 auto-split facts (new WARN 2).
- **`read_paths` inside-root refusal:** `bubba_paths.py:60-68`; tests call both `read_paths` and `load_paths` (`phase9_paths_web_test.py:142-143`); 31/31 pass. No path that breaks on another drive found.
- **Website status and unload checks:** status fixed (`website_service.py:114-126,488-570`); unload and chat not fully fixed; new WARN 3.

---

## Part 4 — No-GPU suites run (counts from fresh logs)

All run with `python -B` from `the project root`. Ports 8080–8089 and 18084/18087/18088/18089 were closed before (`[]`) and after (`[]`). No model or GPU work. The suites rewrote their own logs under `logs/`.

| Suite | Log | Started–finished (log) | Checks | Exit |
| --- | --- | --- | --- | --- |
| `scripts/phase9_service_guard_test.py` | `logs/phase9-service-guard-test.json` | 23:45:40–23:45:46 | **39/39 PASS** | 0 |
| `scripts/phase9_graph_tools_test.py` | `logs/phase9-graph-tools-test.json` | 23:45:46–23:45:48 | **16/16 PASS** | 0 |
| `scripts/phase9_memory_tools_test.py` | `logs/phase9-memory-tools-test.json` | 23:45:48–23:45:51 | **60/60 PASS** | 0 |
| `scripts/phase9_config_validate_test.py` | `logs/phase9-config-validate-test.json` | 23:45:51 | **73/73 PASS** | 0 |
| `scripts/phase9_paths_web_test.py` | `logs/phase9-paths-web-test.json` | 23:45:51–23:45:53 | **31/31 PASS** | 0 |
| `scripts/phase9_stop_ownership_test.py` | `logs/phase9-stop-ownership-test.json` | 23:45:53–23:46:15 | **21/21 PASS** | 0 |
| `scripts/phase8_logic_check.py` | `logs/phase8-logic-check.json` | 23:46:15 | **20/20 PASS** | 0 |
| `scripts/phase8_smoke.py` | `logs/phase8-smoke.json` | 23:46:16–23:46:35 | **34/34 PASS** | 0 |
| `scripts/phase2_vault_check.py` | `logs/phase2-vault-check.json` | 23:46:35–23:46:36 | **7/7 PASS**, 42 vault notes, 199 public files, 1,450 log refs, 0 unresolved links, 0 missing logs, 0 forbidden-name hits, 0 drive-restriction hits | 0 |
| `scripts/test_download_scripts.py` | `logs/phase9-download-test.txt` | 23:46:36 | **PASS**, 55 asserts pass, 0 fail | 0 |

Notes: the vault-check count is from before this note was written, so public files will rise by one after this file. `tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` exited 0 (`config is valid: 7 model(s), 0 peer(s)`). My shell temp outputs (in Git Bash `/tmp`) were removed. `tmp/` still holds `_audit5/` (created 23:41 by another process, not this audit; left untouched) and the pre-existing `phase9-image-red-square.png`. No suite temp folder remained.

---

## Part 5 — What I could not check without a GPU or the owner

- Real stack start with `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `start_bubba.py` and `stop_bubba.py main()`; in particular whether the committed relative `cmd` paths in `config/llama-swap.yaml` resolve from the folder llama-swap uses when it starts a model (start code sets `cwd=ROOT`, but no process was started).
- Real memory child start/stop on 8085/8086 with `llama-server.exe`, a real memory edit/search with the embed/rerank pair, real llama-swap unload and chat tool loops.
- GPU functional work: model load, Mode A–D budgets, VRAM/RAM limits, idle unload, crash/restart persistence.
- A successful `backup.py` run (it would write a backup); only the bad-date path was run.
- Owner/doc items: stale `backups/README.md:3,17` (N10), `Stop-Bubba.cmd` exit code, licence TODOs and revenue cap, and whether the generator should emit relative paths.
- Old phase benchmark scripts beyond targeted searches; the owner's other parallel audit folder `tmp/_audit5`.

---

## Summary

- Round 4 code status: W1, W2, N4, N5, N11, N13, N15, N16 CLOSED; W3, N2, N3, N9, N12, N14, N17 PARTLY; N1, N7, N8, N10, N18 OPEN.
- New findings: **FAIL 0, WARN 3 (new W1–W3), NOTE 4 (new N1–N4)**.
- Fresh suites: guard 39/39, graph 16/16, memory 60/60, config 73/73, paths 31/31, stop 21/21, logic 20/20, smoke 34/34, vault 7/7, download harness 55/55 asserts, all exit 0.

**Verdict: CLEAN — 0 FAIL / 3 WARN / 4 NOTE.**

Top five things the next fix pass must do:
1. `scripts/backup.py` — move `log_file`/`lines`/`fail` above the date checks so a bad `--date` exits 1 with a `RESULT: FAIL` log, not `UnboundLocalError`.
2. `scripts/website_service.py` and `website/app.js` — require llama-swap `/health` status ok plus `/running` list shape before unload, set `ok` only when `/running` is confirmed empty, return non-200 on failure, and make the UI check `res.ok` and treat unknown as not confirmed; apply the same expected-service check to `chat`.
3. `scripts/memory_service.py` — reject text that auto-splits into more than 50 facts (or keep all facts) instead of dropping the rest silently; add a >50-sentence test with no side effect.
4. Finish the partial notes: exact image-path check for memory children (`stop_bubba.py:250-257`, `memory_service.py:480-491`), `check_flags` for memory model flags (`phase3_slot_config.py:226-228`), and the initial button label in `website/index.html:219`.
5. Clean-stop helpers and shared helpers: compute backups size from the `backups/` folder instead of `shutil.disk_usage(...).used` (`part2a:165`, `part2b:240`, `mem_end:192`, `jspace_fix:331`, `part3:233`); take `FRONT`/`DIRECT`/`PORT` from `sg.PORTS` and replace `phase3_common.health_ok` with a real health check (`phase3_common.py:32-33,170-173`, `phase2_common.py:30`), and add `phase3_common.py` to the no-literal-ports test.
