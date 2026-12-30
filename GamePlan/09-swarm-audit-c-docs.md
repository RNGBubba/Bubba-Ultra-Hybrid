# 09 — Swarm audit, part C of 3: Docs, vault and publishing readiness

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit. No GPU, no model load, no service start, no edit except this file.
Rule used: `VaultTeaching.md` (read first; treated as a hard rule).
Sources checked: `vault\` (40 notes in 10 numbered folders + 2 root notes), `README.md` (missing), `GamePlan\` (plan, END GOAL, 4 audits, README), `config\*.json`, `config\llama-swap.yaml`, `models\`, `website\`, `scripts\`, `tools\`, git state, file greps for names, paths and licences.
Out of scope: speed tests and code edits. All numbers and claims below come from reading files; no model or service was started.

## Verdict

NOT READY to publish. 6 FAIL, 6 WARN, 6 NOTE. The vault itself is clean on links and folder rules, and the technical names, ports and file sizes match the configs. The blocking gaps are publishing artifacts that do not exist yet: the root public README, a plain install/run guide, licence and NOTICE files, a revenue-cap statement, a fresh git repo, and stale "Phase 9 Part 3 open" status lines left in 10 places after Part 3 finished.

| Severity | Count |
| --- | --- |
| FAIL | 6 |
| WARN | 6 |
| NOTE | 6 |

## FAIL items

### F1. Root public README `README.md` does not exist
- **Where:** `` root has only `VaultTeaching.md` (`ls -la /e/Bubba`); the only README is `GamePlan\README.md` (69 lines).
- **Why it matters:** The task and `GamePlan/00-END-GOAL.md:127` (F3) name "the root project README, not this GamePlan folder README" as the public start guide. A fresh reader has no 50–70 line, six-section entry page, and the "one idea per line, detail in linked vault notes" rule cannot be checked.
- **Smallest fix:** Write `README.md` (6 sections: what it is, what you need, install, run, check, stop; plus licence/revenue-cap lines), 50–70 lines, one idea per line, linking vault notes. Check with `wc -l` and record it.

### F2. No plain install-and-run note for a normal person; no requirements anywhere
- **Where:** Search of `vault/` for install / git clone / pip / requirements / download steps returns 0 notes. No `requirements.txt` and no Python version in the repo. `scripts/phase1-download.sh` is a dev script tied to `/e/Bubba` and bash. `GamePlan/00-END-GOAL.md:127` F3 (6-step fresh-start proof) has no target.
- **Why it matters:** END GOAL F3 and the task require a plain note: (1) start server, (2) health OK, (3) load Bubba 4B, (4) one chat, (5) one memory recall, (6) clean stop. Today a reader cannot find the 8 files, their sizes/hashes, or what is not included.
- **Smallest fix:** Add one vault note (for example `00 Start here/Install and Run.md`) and link it from the root README: Python version needed (find it from the scripts), llama.cpp b13435 and llama-swap v284 download names + hashes (already in `vault/20 Server and engine/Server and Ports.md:15-17` and Phase 1 Log), the 8 model files with sizes (12.71 GB total, `vault/00 Start here/Fresh Project - Stack.md` "Models on E:" bullet), start/stop commands, and a "not included" list (models, BaseResearch, backups, logs, the old `the old archive file`).

### F3. No licence files, no NOTICE, no statement of changes, no revenue cap
- **Where:** No `LICENSE` or `NOTICE` file in the project root (`find . -maxdepth 2 -iname "*licen*" -o -iname "NOTICE*"` finds only `backups/README.md` and `GamePlan/README.md`). Vault mentions: `vault/10 Model/Sidecars/Ornith - Bubba 9B.md:19` (Ornith MIT, "keep the notice"), `vault/20 Server and engine/Server and Ports.md:12` (llama-swap MIT). `vault/10 Model/Main Brain - Bubba 4B.md`, `vault/30 Memory/Embedding and Reranker.md` and `vault/30 Memory/Six Linked Tiers.md` contain no licence word at all, although upstream licences are Apache 2.0 (`GamePlan/01-gameplan.md:149` Qwen3.5-4B; `:159` Qwen3-Embedding-0.6B; `:160` Qwen3-Reranker-0.6B). Search of vault + `00-END-GOAL.md` + `01-gameplan.md` for revenue / commercial found no revenue-cap text. No vault note or `00-END-GOAL.md` names the publish targets (GitHub `RNGBubba/Bubba1.7b`, Hugging Face `MrBubbaJ`).
- **Why it matters:** `GamePlan/00-END-GOAL.md:125` F2 needs NOTICE + licence text + "changes were made" per renamed model. Apache 2.0 needs the licence text and retained notices; MIT needs the copyright notice. The task also requires the licence and revenue cap stated plainly.
- **Smallest fix:** Add root `LICENSE`, `NOTICE` and `MODEL-LICENCES.md`: per model (Bubba 4B/0.8B/2B, Embed 0.6B, Rerank 0.6B = Apache 2.0; Bubba 9B = MIT) give upstream name, licence text or link + copy, original notice, and "renamed; changes: none to the weights". State the licence choice for our own files and the revenue cap in one plain sentence each in the root README and the install note. Add a licence row to the Main Brain and Embedding/Reranker notes.

### F4. Stale "Phase 9 Part 3 open" status after Part 3 finished (contradicts Phase 9 Log)
- **Where:** `vault/80 Work on the project/Logs/Phase 9 - Log.md:3` says "Parts 1, 2A, 2B and 3 complete; Phase 9 is complete", and `vault/80 Work on the project/Phases/Phase 9 - Tests and Benchmarks.md:9` agrees. But these files still say Part 3 is open/remaining:
  - `vault/Start Here.md:3`, `:24`, `:46` ("Parts 1, 2A and 2B of 3 complete ... Part 3 remains").
  - `vault/Index.md:23`, `:101` (same wording in the reading path and the work-status table).
  - `vault/00 Start here/Fresh Project - Stack.md:4`, `:23` ("Part 3 remains (Modes A–D budgets ...)").
  - `vault/10 Model/Drafter Slot.md:213` ("Part 3 open").
  - `vault/20 Server and engine/Engine.md:147` ("Part 3 open").
  - `vault/20 Server and engine/Server and Ports.md:256` ("Part 3 open"), while `:264` of the same note records the Part 3 results.
  - `vault/70 Tests and benchmarks/Benchmarks.md:3` (status header lists only Phase 2–8; the Part 3 table is at `:910`).
  - `vault/40 J-Space/J-Space.md:251-254` ("What Phase 9 still needs ... Part 3: Modes A–D budgets ..."; "Still open for J-Space: full 261k prompt with J-Space live; near-capacity workspace counts"). Phase 9 Log section 12 (`:691`, `:749`) records both as PASS 6/6.
  - `vault/50 Graph/Graph and Graph RAG.md:166-168` ("Gap list: what Phase 9 still needs ... Part 3"; "Still not tested: ... graph tool chats in Modes B/C/D"). `vault/60 Website/Trainer Website.md:149` records the Mode C graph tool chat PASS in Part 3.
- **Why it matters:** VaultTeaching requires checking for outdated or contradictory information every pass. A reader of Start Here, Index or Benchmarks sees a different Phase 9 state than the Phase 9 Log and Benchmarks section 24–27.
- **Smallest fix:** One edit pass: change the 10 status lines to "Parts 1, 2A, 2B and 3 complete (2026-12-20); Phase 9 complete", add Phase 9 to the Benchmarks line 3 header, and mark the J-Space/Graph Part 3 lines and the two "still open" lines as done with a pointer to Phase 9 Log section 12.

### F5. `GamePlan/README.md` does not show the current loop state (END GOAL E5 fails)
- **Where:** `GamePlan\README.md:6-7` says "Loop state: draft 4 done (2026-12-17). Awaiting audit 4. Next loop steps: audit 4 -> research 4 ... -> draft 5." The file `GamePlan/08-audit-4.md` exists with verdict CLEAN (also noted in `vault/Start Here.md:52`). `GamePlan/README.md:19` says `[[benchmarks]]` "Created in Phase 2 ... Not written yet (no GPU run yet)" — stale, `vault/70 Tests and benchmarks/Benchmarks.md` has rows through Phase 9.
- **Why it matters:** `GamePlan/00-END-GOAL.md:114` E5 requires 50–70 lines **and** the current loop state. Line count passes (69); loop state fails.
- **Smallest fix:** Update lines 6–7 (audit 4 CLEAN; next step is Phase 10 / doc close-out) and line 19 (link the vault `Benchmarks` note and say rows exist). Keep 50–70 lines.

### F6. The git repo is the old project; no `.gitignore` on disk
- **Where:** `git -C the project root log -1` = `d93933b Tue Dec 15 19:29:50 2026`, commit "Adopt optim.overlap_master_read after the F: SSD overlap pass" touching `trainer/...`. `git ls-files` = 411 tracked old files (`.gitignore`, `START.md`, `docs/...`). `git status` shows many old vault files as deleted and all new folders (`BaseResearch/`, `backups/`, `logs/`, `models/`, `scripts/`, `tools/`, `vault/`, `website/`, `GamePlan/`) untracked. `.gitignore` is not on disk (`cat`: NO_GITIGNORE).
- **Why it matters:** Phase 10 publishes to a public repo. As-is, a commit would carry old project history and old vault notes, and an `add -A` would include 12.7 GB of model files, logs, backups, tmp and BaseResearch (which contains the personal name, W1). The task says the repo "may be rebuilt".
- **Smallest fix:** Rebuild the repo for Phase 10: new `.git` (or orphan branch) with a fresh `.gitignore` (models/, tools/, backups/, logs/, tmp/, BaseResearch/, memory/*.db, graph/*.db, jspace/, website/data/, vault/.obsidian/, `*.rar`) and commit only source, configs, docs, website static files and vault notes. Do this after F1–F4.

## WARN items

### W1. Personal name in files that could be published
- **Where:** `vault/` has 0 hits. Hits were in four audit notes (`GamePlan/03-audit-1.md:108`, `GamePlan/06-audit-2.md:141`, `GamePlan/07-audit-3.md:55`, `GamePlan/08-audit-4.md:73`), in the vault-check script pattern, and in 20+ `BaseResearch/` files. Backup copies are out of the public set.
- **Why it matters:** The task asks whether any public file contains the name. A public reader searching the repo would find it.
- **Smallest fix:** Exclude `BaseResearch/` from the public repo (F6), replace the literal in `phase2_vault_check.py` with a config/env check or drop the line, and reword the four audit sentences to "the owner's personal name does not appear".

### W2. Internal machine rules and paths in the public vault
- **Where:** `vault/90 Reference/Rules and licences/Vault Rules - HARD.md:47-51` lists the private folders to avoid (redacted here, see the private list), `the old archive file`, backup slot rules and "Do not edit BaseResearch\ or GamePlan\". Many notes hard-code `...` paths, log file names and "mrbubba machine facts" (`vault/90 Reference/Terms/Words List.md`).
- **Why it matters:** The vault is described as public teaching documentation. Private machine rules and game-folder names are noise or personal detail for a public reader, and fixed `the project root` paths will not match a reader's install folder.
- **Smallest fix:** Before publish, split `Vault Rules - HARD.md` into the quoted `VaultTeaching.md` rule (public) and an "owner machine rules" section (kept local), and add one sentence at the top of Start Here: "Paths like `` are the author's machine; replace with your install folder."

### W3. `GamePlan/README.md` file table is incomplete
- **Where:** `GamePlan/README.md:13-20` lists 00, 01, 02, 03-audit-1, 04-research-1, benchmarks. It misses `06-audit-2.md`, `07-audit-3.md` and `08-audit-4.md`, although the loop log at `:67-69` links 06 and 07.
- **Why it matters:** A reader of the folder README cannot find audit 2, 3 and 4.
- **Smallest fix:** Add three rows to the table (one line each).

### W4. What a fresh reader needs is scattered, with no "not included" list
- **Where:** Model count and size appear only at `vault/00 Start here/Fresh Project - Stack.md` ("Models on E:" bullet: 8 files, 12.71 GB), plus the per-file sizes in `Benchmarks.md:99` and the Ornith note `:28` (5,780,090,816 bytes). Python version is stated nowhere (grep for "Python 3." in vault, GamePlan README and scripts: 0). "What is not included" appears nowhere.
- **Why it matters:** A fresh reader cannot tell what to download (which 8 files, 12.71 GB, hashes), what the machine needs (RTX 3060 12 GB, 32 GB RAM, CUDA driver, Windows, Python), or that models, BaseResearch, backups, logs and the old archive are not in the repo.
- **Smallest fix:** Include these in the F2 install note and summarize in the F1 root README.

### W5. Six vault notes do not link the glossary
- **Where:** `vault/80 Work on the project/Decisions/Decision - New Build Only.md`, `vault/80 Work on the project/Logs/Phase 0 - Log.md`, `Phase 3 - Log.md`, `Phase 4 - Log.md`, `vault/80 Work on the project/Phases/Phase 9 - Tests and Benchmarks.md`, `vault/90 Reference/Rules and licences/Vault Rules - HARD.md` contain no `[[Words List]]` link (script check over all 40 notes). `Vault Rules - HARD.md` defines its own words in a table, so it is acceptable.
- **Why it matters:** END GOAL E1 / VaultTeaching: every technical word is explained in the note or in a linked glossary.
- **Smallest fix:** Add a "Plain words: [[Words List]]" line to the five notes that lack it.

### W6. Start Here "Where things are" omits the tests folder
- **Where:** `vault/Start Here.md:30` says "Project parts: numbered folders from `00 Start here\` to `60 Website\`." The folder `70 Tests and benchmarks\` exists and is in `vault/Index.md`.
- **Why it matters:** A beginner following the reading order would not expect `70 Tests and benchmarks\`.
- **Smallest fix:** Change "60 Website" to "70 Tests and benchmarks" and add "Tests and benchmarks: `70 Tests and benchmarks\` ([[Benchmarks]])".

## NOTE items

### N1. WikiLink check: 0 real broken links, 0 orphan notes, Index covers all 40 notes
- **Where:** Script over all `vault/**/*.md`: every `[[target]]` resolves to a note basename; every note is linked from at least one note; every note name appears in `vault/Index.md`. The only unmatched patterns are example text inside backticks (`vault/90 Reference/Rules and licences/Vault Rules - HARD.md`, `vault/90 Reference/Terms/Words List.md`, `vault/80 Work on the project/Logs/Phase 1 - Log.md:45`). No markdown relative links `](...)` exist in vault or GamePlan (grep: 0), so no broken relative links.
- **Fix:** None. Optional: escape the Phase 1 Log:45 example as code.

### N2. Index lists no missing notes; vault folder rule holds
- **Where:** Root of `vault\` has only `Start Here.md` and `Index.md`. All other notes are inside numbered folders `00`–`90` (subfolders `Sidecars`, `Decisions`, `Logs`, `Phases` sit inside numbered folders and are shown in the Index tree).
- **Fix:** None.

### N3. Mode E is used consistently with the plan (no contradiction with "modes A to D")
- **Where:** `vault/10 Model/Drafter Slot.md` and `vault/90 Reference/Terms/Words List.md` define Mode E = 4B alone at 256k. `GamePlan/01-gameplan.md:210` and `:261` also name Mode E. Modes A–D and the 7-entry / 4-group config (`config/llama-swap.yaml:32-55`, model IDs and ports 8080–8089) match every note checked.
- **Fix:** None.

### N4. Words List holds measurement entries, not only words
- **Where:** `vault/90 Reference/Terms/Words List.md` rows "Mode budget with add-ons (Phase 7)" and "(Phase 9 Part 3)" carry measured numbers and a FAIL. The glossary still lists the words first, so this is a style point against the "plain meaning" purpose.
- **Fix:** Optional: move the two rows to `Benchmarks` and leave a one-line pointer in Words List.

### N5. Words List "Repository (repo)" definition will mislead in Phase 10
- **Where:** `vault/90 Reference/Terms/Words List.md`, row "Repository (repo)": "Here: the official download pages for the GGUF files." Phase 10 adds a GitHub repo and a Hugging Face repo.
- **Fix:** Update the meaning to cover both uses when the Phase 10 notes are written.

### N6. GamePlan README `[[benchmarks]]` points to a vault note, not a GamePlan file
- **Where:** `GamePlan/README.md:19` uses `[[benchmarks]]`; the note is `vault/70 Tests and benchmarks/Benchmarks.md`. Obsidian resolves case-insensitively by note name, so the link works, but the target is outside `GamePlan/`.
- **Fix:** Covered by F5; keep or rename to `[[Benchmarks]]`.

## Checked and consistent (no finding)

- **Model file names:** `config/drafter.json` (`Qwen3.5-0.8B-Q4_K_M.gguf`, `Qwen3.5-2B-Q4_K_M.gguf`, `mtp-Qwen3.5-4B-Q4_0.gguf`), `config/ornith.json` (`Ornith-1.5-9B-Q4_K_M.gguf`), `config/memory.json` (`Qwen3-Embedding-0.6B-Q8_0.gguf`, `qwen3-reranker-0.6b-q8_0.gguf`) match the 8 files in `models\` and the names in the vault notes.
- **Service count and ports:** llama-swap front 8080, 4B 8081, slot 8082, Ornith 8083, memory 8084 with children 8085/8086, J-Space 8087, graph 8088, website 8089; 7 llama-swap entries, 4 groups; 3 tool services + memory pair + website. Matches `Server and Ports.md`, `Trainer Website.md`, `J-Space.md`, `Graph and Graph RAG.md` and the generated `llama-swap.yaml` header.
- **Sizes:** models 8 files / 12.71 GB (sum of `ls -l` = 12.707 GB); website 4 files / 85,611 bytes = 31,557 + 15,431 + 38,118 + 505 (`ls -l website`); both match the notes.
- **Speeds only where they belong:** raw speed rows live in `Benchmarks.md`; model notes state measured numbers with a Phase and point to Benchmarks; no speed row in Start Here or Index.
- **Drive paths in public docs:** `vault/` has 0 `C:\` paths (grep); a drive letter appears only in one historical sentence about the private drive wording being removed (`Decision - New Build Only.md:14`, `Start Here`/Index rules). No emails or account handles in vault, config, website or GamePlan.
- **Website:** no external URLs except the SVG namespace in `website/favicon.svg:1`; all service URLs are loopback (`config/website.json:22-25`).
- **Tools:** `tools/llama.cpp/b13435/` and `tools/llama-swap/v284/` carry their own licence files (`LICENSE-LLVM-OpenMP`, `LICENSE.md`), so the missing NOTICE (F3) is about the root and the model licences.

## Fresh-reader prerequisites for Phase 10 (from the files)

- **Hardware (from `Fresh Project - Stack.md` / `GamePlan/README.md`):** Windows 10, RTX 3060 12 GB (11.0 GB usable, 11,250 MiB free at idle), 32 GB RAM (limit 19.2 GB), about 2 TB disk (the author uses E:).
- **Software:** llama.cpp build b13435 (CUDA build, release 2026-12-17), llama-swap v284 (Windows amd64, SHA-256 `8f9c9ce6...a5d4c`), Python (standard library only for the tool services and website; version must be stated in the new install note), an NVIDIA CUDA driver.
- **Model download:** 8 GGUF files, 12.71 GB total: Bubba 4B Q4_K_M 3.03 GB, Bubba 0.8B Q4_K_M 0.53 GB, Bubba 2B Q4_K_M 1.28 GB, Bubba 9B (Ornith) Q4_K_M 5.78 GB, Embed 0.6B Q8_0 0.64 GB, Rerank 0.6B Q8_0 0.64 GB, mmproj 0.37 GB, 4B MTP head 0.44 GB. Hashes exist in `logs/phase1-sha256-actual.txt` and `logs/phase2-extra-models-sha256.txt` (not yet in a public doc).
- **Not included in the repo:** model files, tools binaries (if excluded), logs, backups, BaseResearch, tmp, the old `the old archive file`. State this in the install note.
- **Config edit for a reader's own install:** every `...` path in `config/*.json` must be changed to the reader's folder and the config regenerated with `python -B scripts/phase3_slot_config.py`.

## Phase 10 publishing checklist (finish before publish)

1. [ ] Write `README.md` (F1): 6 sections, 50–70 lines, licence + revenue cap in plain words, links to vault notes.
2. [ ] Write the install/run note (F2, W4): requirements, Python version, 8-file download list with sizes and hashes, 6-step check, what is not included, how to change `the project root` paths.
3. [ ] Add `LICENSE`, `NOTICE`, `MODEL-LICENCES.md` and the licence/revenue-cap statement (F3); add licence rows to Main Brain and Embedding/Reranker notes.
4. [ ] Fix all stale "Part 3 open" lines and the J-Space/Graph open lists (F4); update the Benchmarks status header.
5. [ ] Update `GamePlan/README.md` loop state, `[[benchmarks]]` row and missing audit rows (F5, W3); keep 50–70 lines.
6. [ ] Rebuild the git repo with a fresh `.gitignore`, exclude `BaseResearch/`, `backups/`, `logs/`, `models/`, `tools/`, `tmp/`, data dirs (F6).
7. [ ] Remove the personal name from audits and `phase2_vault_check.py` (W1).
8. [ ] Split private machine rules out of `Vault Rules - HARD.md` and add the path note to Start Here (W2); fix the Start Here folder range (W6).
9. [ ] Add the `[[Words List]]` line to the five notes (W5); optional Words List tidy (N4, N5).
10. [ ] Tick END GOAL F1–F3 and run the F3 six-step fresh-start test; record the proof in the vault.
