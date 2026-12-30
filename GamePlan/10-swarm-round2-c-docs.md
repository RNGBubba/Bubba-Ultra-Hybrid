# 10 — Swarm audit round 2, part C of 3: Docs, vault and start guide re-audit after fix pass 1

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit. No GPU, no model load, no service start or stop, no edit except this file.
Rule used: `VaultTeaching.md` (hard rule for every doc).
Sources read: `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `scripts/start_bubba.py`, `scripts/stop_bubba.py`, `scripts/bubba_paths.py`, `scripts/phase2_vault_check.py`, `config/paths.json`, `config/*.json`, `config/llama-swap.yaml`, `vault/` (41 notes), `GamePlan/` (all docs), `website/` (4 files), git state. All findings come from reading files.

## Verdict

NOT CLEAN. FAIL 8, WARN 7, NOTE 6. The fix pass 1 launcher, paths file and new note are real progress. `START.md` exists and its service order, ports and file names match the code. The vault link and folder rules still hold. But the start guide misses required machine prerequisites, its "root on any drive" sentence conflicts with the launcher code, and every round 1 publishing FAIL item is still open. The name and drive-rule checks still fail too.

| Severity | Count |
| --- | --- |
| FAIL | 8 |
| WARN | 7 |
| NOTE | 6 |

## Round 1 FAIL items: re-check

| Round 1 item | Status | What must change |
| --- | --- | --- |
| F1 Root `README.md` | **OPEN** | `README.md` does not exist. Root has only `START.md` and `VaultTeaching.md`. |
| F2 Install and requirements note | **PARTLY CLOSED** | `START.md` exits (55 lines) with Python 3.11, tools and model list. Still missing: GPU/driver/hardware requirements, sizes and hashes, 2 model files, 6-step check, "not included" list. See F2 below. |
| F3 LICENSE, NOTICE, model licences, changes statement, revenue cap | **OPEN** | No `LICENSE`, `NOTICE` or model licence file anywhere at root. Still no revenue-cap text or publish targets. See F5 below. |
| F4 Ten stale "Part 3 open" lines + Benchmarks header | **OPEN** | None of the 12 lines changed. New edits added no fix. See F4 below. |
| F5 `GamePlan/README.md` loop state | **OPEN** | Lines 6–7 and 19 unchanged; still 69 lines. See F6 below. |
| F6 Git repo and `.gitignore` | **OPEN** | Still old repo `d93933b` (2026-12-15), 411 tracked old files, no `.gitignore` on disk; the new `START.md` is a tracked old file, modified. See F7 below. |

## FAIL items

### F1. Root public README `README.md` still does not exist (round 1 F1, OPEN)
- **Where:** Root listing: `START.md`, `VaultTeaching.md` only. `START.md` is 55 lines but it is a setup guide, not the 6-section project README named by `GamePlan/00-END-GOAL.md:127` F3.
- **Why it matters:** END GOAL F3 and the task name the root README as the public entry page. A fresh reader has no page that says what BubbaAI is, its licence and revenue cap, and links the vault notes.
- **Exact edit:** Create `README.md`, 50–70 lines, 6 sections (what it is, what you need, install, run, check, stop), one idea per line, a link to `START.md` and to the vault notes, one plain sentence on the licence and one on the revenue cap. Then count lines and record it in the Phase 9 log.

### F2. `START.md` misses the machine requirements a fresh Windows PC needs; the install note is still incomplete (round 1 F2, PARTLY CLOSED)
- **Where:** `START.md:5-13` ("What to install") lists Python 3.11+, tools and a browser only. It does not state: an **NVIDIA GPU** (RTX 3060 12 GB or close), an **NVIDIA CUDA driver** (the bundled `llama-server.exe` is the Windows CUDA 13.5 build; without a driver it cannot start), **Windows 10/11** (the `.cmd` files and `taskkill`/`tasklist` are Windows-only), **RAM** (32 GB, limit 19.2 GB) and **disk** (8 model files = 12.71 GB, plus logs/data). `START.md:14-27` lists 6 model bullets, not the 8 files in `models\`, and gives no sizes or hashes. No 6-step fresh-start check (END GOAL F3 steps 1–6) is written. No "what is not included" list (BaseResearch, backups, logs, the old `the old archive file`).
- **Why it matters:** A reader on a clean Windows machine without the NVIDIA driver follows `START.md` and `llama-swap` or `llama-server` fails at load. A reader cannot check they downloaded the right files.
- **Exact edit:** In `START.md` §1 add: "Windows 10 or 11, an NVIDIA GPU with the NVIDIA driver installed, 32 GB RAM (19.2 GB limit), about 15 GB free disk". In §2 add sizes (total 12.71 GB) and the hash source (`logs/phase1-sha256-actual.txt`, `logs/phase2-extra-models-sha256.txt`), and move them into a public note in `vault\`. Add a short "Check it works" list with the 6 END GOAL F3 steps (start, `/health` on 8080, load `bubba-4b`, one chat, one memory recall, clean stop). Add a "Not included" line (models, `BaseResearch\`, `backups\`, `logs\`, `tmp\`, old archive).

### F3. `START.md` says the root may be on any drive, but the launcher and generator require root = this project folder
- **Where:** `START.md:29` says "The `root` may be on any drive." `scripts/start_bubba.py:20-24,71,86,116` builds `ROOT / "config" / "llama-swap.yaml"`, runs `ROOT / script` for `scripts/memory_service.py`, `jspace_service.py`, `graph_service.py`, `website_service.py`, and reads tool files under `DIRS["tools"]`. `scripts/phase3_slot_config.py:52` puts `llama-swap.exe` under `bp.TOOLS`. `scripts/bubba_paths.py:132-140` lets the website Folders tab save **any** existing writable folder as `root` (inside-root check is skipped for the `root` key). If a reader picks, for example `D:\BubbaData` as root, `save_paths` accepts it, then `Start-Bubba.cmd` cannot find `scripts\start_bubba.py` under that root and the generator cannot find `llama-swap.exe` or `config\*.json` there.
- **Why it matters:** This is the exact contradiction the audit asks for: a guide claim that the code does not support. A reader following `START.md` §3 and the new Folders tab can break the launcher.
- **Exact edit (pick one):** (a) Text fix: change `START.md:29` to "The `root` is this project folder (the one that holds `START.md`, `scripts\` and `config\`). You may move the whole folder to another drive; the other folders stay inside it." Also add to `START.md:31` and the Folders tab note: "the main folder must contain the project (`scripts\`, `config\`, `tools\`, `website\`)." or (b) Code fix in `scripts/start_bubba.py` and `phase3_slot_config.py`: use `INSTALL_ROOT` (the folder that holds `scripts\`) for `scripts\`, `config\`, and `tools\`, and `ROOT` only for the data folders. Document whichever fix lands.

### F4. Stale "Phase 9 Part 3 open" status is still in 12 places after Part 3 finished (round 1 F4, OPEN)
- **Where (all still present today, Phase 9 Log section 12 records Part 3 done 2026-12-20 18:50):**
  - `vault\Start Here.md:3`, `:24`, `:46` ("Parts 1, 2A and 2B of 3 complete ... Part 3 remains").
  - `vault\Index.md:23`, `:101`.
  - `vault\00 Start here\Fresh Project - Stack.md:4`, `:23` ("Part 3 open"; "Part 3 remains").
  - `vault\10 Model\Drafter Slot.md:213` ("Part 3 open").
  - `vault\20 Server and engine\Engine.md:147` ("Part 3 open").
  - `vault\20 Server and engine\Server and Ports.md:256` ("Part 3 open"), while `:264` records the Part 3 results.
  - `vault\30 Memory\Memory Overview.md:97` ("Still open: Part 3 ...").
  - `vault\40 J-Space\J-Space.md:251`, `:254`, `:255` ("What Phase 9 still needs ... Part 3"; "Still open for J-Space: full 261k prompt with J-Space live; near-capacity workspace counts").
  - `vault\50 Graph\Graph and Graph RAG.md:166-168` ("Gap list: what Phase 9 still needs (after Part 2B) ... Part 3"; "Still not tested ... graph tool chats in Modes B/C/D").
  - `vault\70 Tests and benchmarks\Benchmarks.md:3`: the status header names only "Parts 1, 2A and 2B ... and the Part 2B J-Space fix retest" and lists four Phase 9 sections; the Part 3 tables are at `:908-1032` (sections 24–27).
  - Already fixed by pass 1 (no action): `Phase 9 - Log.md:3` and section 14, `Phase 9 - Tests and Benchmarks.md:9`, and `Main Brain - Bubba 4B.md:3,138`.
- **Why it matters:** `VaultTeaching.md` requires a check for outdated or contradictory information every pass. Two vault notes now disagree on the same Phase 9 state.
- **Exact edit:** One pass in those 12 places: change to "Parts 1, 2A, 2B and 3 complete (2026-12-20); Phase 9 complete", add Phase 9 (sections 24–27) to the `Benchmarks.md:3` header, and mark the J-Space/Graph Part 3 and "still open" lines done with a pointer to `Phase 9 - Log` section 12.

### F5. No LICENSE, NOTICE, model licence text, changes statement or revenue cap (round 1 F3, OPEN)
- **Where:** Root has no `LICENSE`, `NOTICE` or `MODEL-LICENCES.md`. Only licence mentions: `vault\10 Model\Sidecars\Ornith - Bubba 9B.md:19` (Ornith MIT, "keep the notice when renaming") and `vault\20 Server and engine\Server and Ports.md:12` (llama-swap MIT). `Main Brain - Bubba 4B.md` and `Embedding and Reranker.md` still have no licence word, though the upstreams are Apache 2.0 (`GamePlan\01-gameplan.md:149,159,160`). No revenue-cap sentence and no publish targets (GitHub `RNGBubba/Bubba1.7b`, Hugging Face `MrBubbaJ`) in any doc.
- **Why it matters:** `GamePlan\00-END-GOAL.md:125` F2 needs NOTICE, licence text and a "changes were made" statement per renamed model. The task requires a plain revenue-cap statement.
- **Exact edit:** Add root `LICENSE`, `NOTICE` and `MODEL-LICENCES.md` (per model: upstream name, licence text or copy, original notice, "renamed; no change to weights"). Add one plain sentence on the licence choice and the revenue cap to `README.md` (F1) and `START.md`. Add a licence row to `Main Brain - Bubba 4B.md` and `Embedding and Reranker.md`.

### F6. `GamePlan\README.md` still does not show the current loop state (round 1 F5, OPEN; END GOAL E5 fails)
- **Where:** `GamePlan\README.md:6-7` still says "Loop state: draft 4 done (2026-12-17). Awaiting audit 4. Next loop steps: audit 4 -> research 4 ...". `GamePlan\08-audit-4.md` exists with verdict CLEAN. Line 19 still says `[[benchmarks]]` "Not written yet (no GPU run yet)". The file table (`:13-20`) still misses `06-audit-2.md`, `07-audit-3.md` and `08-audit-4.md`. Line count is still 69 (passes 50–70).
- **Why it matters:** END GOAL E5 requires 50–70 lines **and** the current loop state. The vault notes (`Start Here.md:52`, `Index.md:5`) point at this stale line.
- **Exact edit:** Update lines 6–7 to the current state (audit 4 CLEAN; next is Phase 10 publishing close-out), line 19 to "rows exist in the vault note [[Benchmarks]]", and add rows for 06, 07, 08. Keep 69 lines or fewer (70 max).

### F7. Git repo is still the old project; no `.gitignore` on disk (round 1 F6, OPEN)
- **Where:** `git -C the project root log -1` = `d93933b 2026-12-15` "Adopt optim.overlap_master_read after the F: SSD overlap pass". `git ls-files` = 411 old files. `git status` shows old vault files deleted and `BaseResearch/`, `GamePlan/`, `config/`, `scripts/`, `models/`, `backups/`, `logs/`, `tools/`, `vault/` untracked. `.gitignore` is not on disk (`git status` shows it as `D`). The new root `START.md` is the old tracked file (status `M`), not a new untracked file.
- **Why it matters:** A Phase 10 push would carry old project history and old vault notes, and a plain `git add -A` would add 12.7 GB of models, logs, backups, tmp and `BaseResearch/` (which contains the personal name, F8).
- **Exact edit:** Rebuild the repo for Phase 10: new `.git` (or orphan branch) plus a fresh `.gitignore` (`models/`, `tools/`, `backups/`, `logs/`, `tmp/`, `BaseResearch/`, `memory/*.db`, `graph/*.db`, `jspace/`, `website/data/`, `vault/.obsidian/`, `*.rar`, `config/phase*-snapshots/`). Commit only source, configs, docs, static website files and vault notes. Do this after F1–F5.

### F8. The personal name and the private drive rule are still in public files (round 1 W1/W2; requirement 3 fails)
- **Where:**
  - The personal name still appears in `GamePlan\03-audit-1.md:108`, `GamePlan\06-audit-2.md:141`, `GamePlan\07-audit-3.md:55`, `GamePlan\08-audit-4.md:73`, and in this audit's own round 1 file `GamePlan\09-swarm-audit-c-docs.md:61-62`. It is also in the old vault-check script pattern, in 20+ `BaseResearch\` files, and in old backup copies. `vault\` has 0 hits and `website\`, `config\`, `START.md` have 0 hits.
  - The vault check reports "0 forbidden names" because it scans only vault notes and `backups\README.md` (`scripts\phase2_vault_check.py:50`: `notes + [os.path.join(ROOT, "backups", "README.md")]`). It never scans `GamePlan\`, `scripts\` or `BaseResearch\`, so its PASS does not prove requirement 3.
  - The private drive rule was still in public docs: `vault\90 Reference\Rules and licences\Vault Rules - HARD.md:46`, `vault\Index.md:108`, plus owner rules in `Vault Rules - HARD.md:47-52` (private folders, old archive, backup slot rules). Also in `GamePlan\README.md:38,47,56`, `GamePlan\00-END-GOAL.md:48,64,79,80,97` (A7, B6, D7) and `GamePlan\01-gameplan.md`. No private-only copy was created by pass 1.
  - `config\website.json:2` comment still carried the old drive wording (the UI text was removed; the config comment was not).
- **Why it matters:** The task says the name must appear nowhere in the public set and the private drive rule must be in one private place only. A public reader searching the repo still finds both. The "0 forbidden names" line in `Phase 9 - Log.md:789` and the new note is over-claimed because of the checker's narrow scope.
- **Exact edit:** (1) Reword the 4 audit lines and the round 1 audit file to "the owner's personal name does not appear". (2) In `scripts\phase2_vault_check.py` remove the literal name pattern (read a forbidden-name list from an ignored untracked file, or drop the check) and extend the scan to `GamePlan\*.md` and `scripts\*.py` if kept. (3) Exclude `BaseResearch\` and `backups\` from the public repo (F7); do not ship the old backup copies. (4) Move the "Owner rules for this build" list from `vault\90 Reference\Rules and licences\Vault Rules - HARD.md:44-52` to one private, unpublished note (`private/machine-rules.md`, excluded from the public tree), and replace the drive-rule line in `Vault Rules - HARD.md:46` and `Index.md:108` with neutral text: "All folders come from `config\paths.json`; the default layout keeps everything inside the project folder." Remove the same rule lines from `GamePlan\README.md` and `GamePlan\00-END-GOAL.md` (A7/B6/D7) or restate them as "all app folders come from `config\paths.json`". (5) Remove the old drive wording from `config\website.json:2` and any snapshot copy.

## WARN items

### W1. `START.md` model list is 6 bullets, not the 8 files in `models\` (round 1 W4, still open)
- **Where:** `START.md:18-25` lists: 4B, MTP head, 0.8B or 2B slot, Ornith 9B, Embed 0.6B, Rerank 0.6B. `models\` holds 8 files; missing are `mmproj-Qwen3.5-4B-Q8_0.gguf` (0.37 GB, needed only for image input) and the other slot model. No sizes, no total (12.71 GB), no hash pointer.
- **Why it matters:** A reader who wants the 2B slot switch or image input has no file name; nobody can verify a download.
- **Exact edit:** Add two bullets ("Optional: `mmproj-Qwen3.5-4B-Q8_0.gguf` for image questions; `Qwen3.5-2B-Q4_K_M.gguf` to try the 2B slot model") and add sizes/total plus the hash log pointer.

### W2. New `Decision - Paths and Setup` note has no `[[Words List]]` link; the round 1 unlinked notes are still unlinked
- **Where:** `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md` has tech words (paths file, Host guard, Origin, POST, API, atomic) and no `[[Words List]]` link (script check: 0 matches). Still without the link: `Decision - New Build Only.md`, `Phase 0 - Log.md`, `Phase 3 - Log.md`, `Phase 4 - Log.md`, `Phase 9 - Tests and Benchmarks.md`, `Vault Rules - HARD.md` (which defines its own words in a table).
- **Why it matters:** END GOAL E1 / `VaultTeaching.md`: every technical word is explained in the note or in a linked glossary.
- **Exact edit:** Add "Plain words: [[Words List]]" to the new note and to the five notes that lack it.

### W3. New note over-states what `Stop-Bubba.cmd` stops
- **Where:** `Decision - Paths and Setup.md` ("Stop-Bubba.cmd ... /admin/shutdown on the four Python services, then stops llama-swap and any llama-server"). `scripts\stop_bubba.py:82-94` stops only PIDs saved in `logs\bubba-pids.json` by `start_bubba.py`; if the PID file is missing it does not stop llama-swap (it prints `[FAIL] these stack ports are still open`).
- **Why it matters:** The note is the reference doc; it should match the code.
- **Exact edit:** Change to "then stops the saved llama-swap PID with its child tree; it stops nothing by image name and returns 1 if a stack port stays open."

### W4. `Start Here` still omits the tests folder (round 1 W6, open)
- **Where:** `vault\Start Here.md:30`: "Project parts: numbered folders from `00 Start here\` to `60 Website\`." Folder `70 Tests and benchmarks\` exists and is in `Index.md`.
- **Why it matters:** A beginner following the reading order would not expect `70 Tests and benchmarks\`.
- **Exact edit:** Change "60 Website" to "70 Tests and benchmarks" and add "Tests and benchmarks: `70 Tests and benchmarks\` ([[Benchmarks]])".

### W5. `Vault Rules - HARD.md` still carries private machine rules in the public vault (round 1 W2, open)
- **Where:** `vault\90 Reference\Rules and licences\Vault Rules - HARD.md:44-52` lists private folders to avoid (redacted here, see the private list), `the old archive file`, backup slot rules and "Do not edit `BaseResearch\` or `GamePlan\`".
- **Why it matters:** These are owner-machine facts in a public teaching note. They also repeat the private drive rule (F8).
- **Exact edit:** Covered by F8 item (4): keep only the quoted rule and the plain-words table in the public note; keep the owner list in one private note.

### W6. `GamePlan\README.md` file table still misses audit 2, 3 and 4 (round 1 W3, open)
- **Where:** `GamePlan\README.md:13-20` lists 00, 01, 02, 03-audit-1, 04-research-1, benchmarks; `06-audit-2.md`, `07-audit-3.md`, `08-audit-4.md` are absent. Also missing: `09-swarm-audit-*` and `10-swarm-round2-c-docs.md` (these are later swarm files; add or state they are audit records).
- **Why it matters:** A reader of the folder README cannot find the later audits.
- **Exact edit:** Add one table row per file; keep total lines at 70 or below.

### W7. `START.md` Folders-tab sentence leaves out the save rules
- **Where:** `START.md:31` says "type or browse a path, check that it exists and is writable, then save." `scripts\bubba_paths.py:148-164` also requires the folder to already exist, to be a folder, to be writable, and to be inside the main folder (except the main folder itself). Nothing in `START.md` says a folder must exist before save.
- **Why it matters:** A reader can be refused with "folder does not exist" and not know why.
- **Exact edit:** Add: "The folder must already exist and sit inside the main folder. A new folder is not created for you."

## NOTE items

### N1. Vault structure, links and index are clean
- **Where:** Script over all 41 `vault/**/*.md`: root of `vault\` holds only `Start Here.md` and `Index.md`; all other notes sit in numbered folders `00`–`90`; 0 unresolved WikiLinks (the only unmatched patterns are example text in backticks: `Vault Rules - HARD.md` "WikiLinks"/"Note name", `Words List.md` "Note name", `Phase 1 - Log.md:45` "..."); 0 orphan notes (every note has an incoming link); all 41 notes appear in `Index.md`. The new note is in `vault\80 Work on the project\Decisions\` and is linked from `Index.md:104`, `Phase 9 - Log.md:789,793`, `Trainer Website.md:161`, `J-Space.md:261`, `Graph and Graph RAG.md:179` and `Memory Overview.md:104`. No markdown relative links exist in vault or GamePlan.
- **Fix:** None.

### N2. Paths, ports, names and numbers match between code and the new/edited notes
- **Where:** `config\paths.json` has `root` plus the 11 keys `models`, `tools`, `data`, `memory`, `jspace`, `graph`, `logs`, `backups`, `vault`, `website`, `temp`; `scripts\bubba_paths.py` `DIR_KEYS` and `DEFAULTS` match exactly; `START.md:29` lists the same 11 keys. Errors are absent: grep for `the project root` / `the project root` in `scripts\` and `config\*.json` plus `config\llama-swap.yaml` finds only `config\paths.json:3`. Live `config\llama-swap.yaml` is 5,565 bytes with 0 the project drive occurrences, matching `Decision - Paths and Setup`. Backup file `backups\config-history\llama-swap-20261220-194442.yaml` exists. Ports match the code: memory 8084 with children 8085/8086, J-Space 8087, graph 8088, website 8089, llama-swap 8080; start order in `START.md:37-42` matches `SERVICES` and the llama-swap block in `scripts\start_bubba.py:26-31,100-113`. Tool paths `tools\llama.cpp\b13435\llama-server.exe` and `tools\llama-swap\v284\llama-swap.exe` exist (`START.md:9-11`, `start_bubba.py:63-64`, `bubba_paths`/generator `LLAMA_SWAP`). No third-party Python package is imported by the launcher, generator or 4 services (only standard library), so `START.md:8` "No extra Python packages are needed" is true. `Stop-Bubba.cmd` ports list matches the map. Website files: 4 files, no external URLs, no old drive-rule text.
- **Fix:** None.

### N3. `config\website.json:2` comment inconsistency
- **Where:** The comment still carried the old drive wording. The Decision note claims the public website text was cleaned ("removed and replaced with plain local-file wording"); that is true for `website\`, not for the config comment.
- **Fix:** Covered by F8 (5).

### N4. `phase2_vault_check.py` forbidden-name pass is narrow
- **Where:** `scripts\phase2_vault_check.py:50` scans vault notes and `backups\README.md` only; it does not scan `GamePlan\`, `scripts\` or `BaseResearch\`. So the "0 forbidden names" result in `Phase 9 - Log.md:789` and the new note holds only for that scope.
- **Fix:** Covered by F8 (2); until then write the scope in the log line.

### N5. `Stop-Bubba.cmd` always pauses and hides a stop failure in its exit code
- **Where:** `Stop-Bubba.cmd:11-13` runs `python -B scripts\stop_bubba.py`, then `pause`, then `exit /b 0`; it ignores `errorlevel`. `scripts\stop_bubba.py` returns 1 when a stack port stays open and prints `[FAIL]`.
- **Why it matters:** A caller or script cannot tell a failed stop from a good one; the message is still shown on screen.
- **Fix:** Optional: add `if errorlevel 1 exit /b 1` before `pause` (or capture the code and exit with it).

### N6. Launcher logs use mode `w` and overwrite earlier logs
- **Where:** `scripts\start_bubba.py:91,116` opens `logs\bubba-<name>.stdout.log` with `"w"`. `START.md:45` names the pattern correctly, but the previous run's log is lost each time.
- **Why it matters:** A failed second start erases the first log; small for a normal user, worth knowing for support.
- **Fix:** Optional: use `"a"` (append) or a dated name; state it in `START.md:45`.

## Checked and consistent (no finding)

- **`START.md` vs `Start-Bubba.cmd` / `Stop-Bubba.cmd`:** `Start-Bubba.cmd` changes to its own folder (`cd /d "%~dp0"`), checks `where python` and calls `scripts\start_bubba.py`. `start_bubba.py` reads `config/paths.json` through `bubba_paths`, skips a service already answering `/health`, writes PIDs to `logs\bubba-pids.json`, checks tool files and the model files named in `drafter.json`, `ornith.json` and `memory.json` before start, and exits 1 with a missing list. `START.md:16` "The launcher tells you if a file is missing" is now true for those files. (It does not check the unused slot model or `mmproj`, which the stack does not load.)
- **`START.md` §5 vs generator:** command `python -B scripts/phase3_slot_config.py` exists; the script renders a temp YAML, runs `llama-swap.exe -validate`, writes a backup under `backups/config-history`, and replaces `config/llama-swap.yaml` only on exit 0 (lines 503-505, 544-553). The 6 config files named in `START.md:49-50` are all read by the generator.
- **Generator validation output:** `config is valid: 7 model(s), 0 peer(s)`; 7 entries, 4 groups; ports 8081–8083 per `Server and Ports.md`; paths follow the root in `config\paths.json`.
- **Model file names:** `config\drafter.json` (`Qwen3.5-0.8B-Q4_K_M.gguf`, `Qwen3.5-2B-Q4_K_M.gguf`, `mtp-Qwen3.5-4B-Q4_0.gguf`), `config\ornith.json` (`Ornith-1.5-9B-Q4_K_M.gguf`), `config\memory.json` (`Qwen3-Embedding-0.6B-Q8_0.gguf`, `qwen3-reranker-0.6b-q8_0.gguf`) match `models\` (8 files including `Qwen3.5-4B-Q4_K_M.gguf` and `mmproj-Qwen3.5-4B-Q8_0.gguf`).
- **New note folder rule:** the new decision note sits in `Decisions\` under `80 Work on the project\` and is linked from the Index and a parent log; no root clutter.

## Phase 10 / next fix pass checklist

1. [ ] Write `README.md` (F1): 6 sections, 50–70 lines, licence + revenue cap, link to `START.md` and vault notes.
2. [ ] Finish `START.md` (F2, W1, W7): GPU + NVIDIA driver + Windows + RAM + disk, 8 model files with sizes/hashes, 6-step check, not-included list, folder save rule.
3. [ ] Fix the root claim (F3): either state root = project folder in `START.md` and the Folders tab, or make launcher/generator use `INSTALL_ROOT` for `scripts\`, `config\`, `tools\`.
4. [ ] Fix the 12 stale "Part 3 open" lines and the `Benchmarks.md:3` header (F4).
5. [ ] Add `LICENSE`, `NOTICE`, `MODEL-LICENCES.md`, licence and revenue-cap lines, licence rows in the two model/memory notes (F5).
6. [ ] Update `GamePlan\README.md` lines 6–7, 19 and the file table; keep 50–70 lines (F6, W6).
7. [ ] Rebuild the git repo with a fresh `.gitignore`; exclude models, tools binaries, backups, logs, tmp, BaseResearch, data DBs, snapshots (F7).
8. [ ] Remove the personal name from the audits and `phase2_vault_check.py`; widen or describe the check scope (F8, N4).
9. [ ] Move the owner rules out of `Vault Rules - HARD.md` to one private note; remove the private drive rule from the public vault, GamePlan and `website.json` comments (F8, W5, N3).
10. [ ] Add `[[Words List]]` to the new note and five old notes (W2); fix `Start Here.md:30` (W4); fix the `Stop-Bubba` wording (W3); optional N5/N6.

Verdict: NOT CLEAN — FAIL 8, WARN 7, NOTE 6.
