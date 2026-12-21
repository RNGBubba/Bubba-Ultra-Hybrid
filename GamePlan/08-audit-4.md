# 08 — Audit 4 of draft 4 (2026-12-17)

Status: audit 4. Independent read-only check of draft 4. No draft file was edited. No GPU, no model load, no download. The only file written is this one.
Related: [[00-END-GOAL]], [[01-gameplan]], [[02-names]], [[README]], [[03-audit-1]], [[04-research-1]], [[06-audit-2]], [[07-audit-3]], [[VaultTeaching]], [[SuggestedBase]].

Plain words used here:
- **Draft set:** the four files a reader uses: `README.md`, `00-END-GOAL.md`, `01-gameplan.md`, `02-names.md`.
- **Phase table:** the table in `01-gameplan.md` §7 (lines 357–369).
- **Proof line:** the line under an END GOAL item that says how a reader checks it.

Files read: `VaultTeaching.md`; `GamePlan/README.md`, `00-END-GOAL.md`, `01-gameplan.md`, `02-names.md`, `03-audit-1.md`, `04-research-1.md`, `06-audit-2.md`, `07-audit-3.md`; folder lists and `git status` in `E:\Bubba`; `E:\Bubba\backups\README.md`; `E:\Bubba\vault` list.

Each item gets **PASS** or **FAIL**. A FAIL names the file and line of each problem.

---

## 1. Old project fully gone — PASS

- **No restore phase:** the phase table (`01-gameplan.md` 359–369) runs 0 to 10. Phase 0 is workspace and vault start; Phase 1 is build engine, download models, start server. No phase restores or reviews old parts.
- **No extraction of the old archive:** `01-gameplan.md` 333 says: "It is left packed and not used. Do not extract it or copy it." The archive exists at `E:\Bubba.rar` (74,086,424,584 bytes, dated 2026-12-17 17:01) and is not extracted in `E:\Bubba`.
- **No OldProject and no old inventory:** grep of the draft set finds no "OldProject" or "inventory". No old file list is in the draft set.
- **No vault merge:** `01-gameplan.md` 341 says "The vault starts new with the new build; the old archive is not used (no old vault merge)."
- **No old server or engine restore text:** `01-gameplan.md` 76 says the server, engine, memory, J-Space, graph, website and vault "are built new in this plan". No draft line says to reuse old server, engine or data files.
- **History lines are not leftovers:** `README.md` 69, `00-END-GOAL.md` 6, `01-gameplan.md` 436 and `01-gameplan.md` 201 ("draft 1 planned one; replaced by llama-swap") record what changed. None assumes the old project is used.
- **On disk:** `E:\Bubba` holds `.freebuff`, `.git`, `BaseResearch`, `GamePlan`, `VaultTeaching.md`, `backups`, `tmp`, `vault`. `git status` shows 411 tracked old files as deleted from the working tree and all four new folders/files as untracked. The old project is gone from the folder.

One wording point goes to minor notes (line 323, "from mrbubba's project"). It names the source of the part descriptions; it does not say the old files are used.

## 2. Phase renumbering and cross-references — PASS

- **Order and no gap:** `01-gameplan.md` 359–369 has exactly 11 rows: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10. Each row has a goal, "Done looks like" and "Test that proves it". Order is smallest first (workspace -> engine/server -> 4B -> drafter -> Ornith -> memory -> J-Space -> graph -> website -> tests -> publish).
- **Count:** `README.md` 69 says "Phases renumbered 0–10 (11 phases)". Correct. No "12 phases" or "Phases 0–11" text remains in the draft set.
- **Every phase reference checked against the table:**
  - `README.md` 19: `benchmarks.md` created in Phase 2. Phase 2 row (361) creates `benchmarks.md`. Correct.
  - `README.md` 32, `00-END-GOAL.md` 56, `01-gameplan.md` 220, 227, 251, 252, 262, 264, 283, 299, 434: drafter test in Phase 3. Phase 3 row (362) is drafter slot and router. Correct.
  - `00-END-GOAL.md` 110: `[[benchmarks]]` created in Phase 2. Correct.
  - `01-gameplan.md` 185, 193, 214, 332: build version, ports, VRAM baseline, free-space check in Phase 1. Phase 1 row (360) is engine, downloads, server. Correct.
  - `01-gameplan.md` 63, 102, 132–133, 159–161, 176, 335, 404, 430: memory and embedding speed in Phase 5. Phase 5 row (364) is memory. Correct.
  - `01-gameplan.md` 187, 190, 139, 141, 229: KV flags, MTP test, vision projector, 128k both models in Phase 2 or 3. Phase 2 (361) loads 4B and measures 128k/256k; Phase 3 (362) tests the slot. Correct.
  - `01-gameplan.md` 203, 207, 234, 238–239: swap and cold load in Phases 3–4; "coding-short" needs the Phase 4 load test. Phase 4 row (363) is Ornith swap. Correct.
  - `01-gameplan.md` 140: tight rows tested in Phases 2–4. Matches rows 361–363. Correct.
  - `01-gameplan.md` 341, 359: Phase 0 puts the vault stub and index note and the backups folder. Phase 0 row (359) says this. Correct.
  - `01-gameplan.md` 375, 377: 256k test and bug re-check in Phase 9; pre-flight in Phase 1–2. Phase 9 row (368) is tests and benchmarks. Correct.
  - `01-gameplan.md` §9 risks table phase column (404–426): 2, 3, 4, 5, 6, 7, 9, 10, "later", "all". All match the table: memory 5, J-Space 6, graph 7, licence check 10, training "later". Correct.
  - `02-names.md`: no phase references. Nothing to check.
- **Old phase numbers removed from the draft set:** the old memory phase number (6), the old benchmark phase number (10) and the old restore phase text no longer appear in the draft set.
- **One range note:** `01-gameplan.md` 76 says "(see §7, Phases 0–8)" for the services that are built new. Every service named there (vault 0, engine/server 1, memory 5, J-Space 6, graph 7, website 8) is inside 0–8, so the reference is correct. It goes to minor notes only because tests (9) and publishing (10) are also in the plan.

## 3. END GOAL sections, letters and proofs — PASS

- **Sections coherent after C was removed:** sections are A (`00-END-GOAL.md` 50), B (67), D (82), E (104), F (121). The "Definition of finished" line (132) says "all boxes in A, B, D, E and F" and says old section C was removed. Line 6 says the letters stay as in draft 3. No gap in meaning.
- **Every item has a Proof line:** 32 items (A1–A7, B1–B6, D1–D9, E1–E7, F1–F3) and 32 "Proof:" lines (lines 52–128). No item without a proof.
- **New items exist and are checkable:**
  - **B6 Website** (79–80): page opens on `127.0.0.1`, API call returns model state, file path list shows all files inside the project folders. Checkable.
  - **E6 Workspace and vault start** (116–117): folder list of `E:\Bubba\backups\` and `E:\Bubba\vault`, plus the index note with its links. Checkable.
  - **E7 Backups** (118–119): dated backup files in `E:\Bubba\backups\` and a restore test log with date and result. Checkable.
- **No item refers to a removed phase:** END GOAL phase references are Phase 3 for the drafter test (56) and Phase 2 for `benchmarks` (110); both exist in the phase table. No END GOAL item refers to a restore phase or to old section C.

## 4. Rules updated — PASS

- **Old archive not used:** `README.md` 47, `00-END-GOAL.md` 41 and 48, `01-gameplan.md` 12, 64, 333, 351, 436. `01-gameplan.md` 333 adds "Do not extract it or copy it."
- **Folder layout from `config/paths.json`:** the draft files say all app folders come from the shared paths file and stay inside the project folder; the old drive-placement rules are not repeated in the public set.
- **VaultTeaching is a HARD rule in all four files:** `README.md` 42; `00-END-GOAL.md` 5; `01-gameplan.md` 339 (and the block 339–351); `02-names.md` 5.
- Note: `02-names.md` does not repeat the disk and archive rules. It is a naming file and it states the HARD rule; the rules are in the other three files. Not a FAIL.

## 5. Nothing regressed — PASS

- **Numbers match sources:** draft 4 changed phases and rules, not model numbers. Values checked: 4B 3.7 GB, 4B 256k `q8_0` 7.9 GB, 0.8B 1.4 GB, 2B 2.2 GB, 0.8B 256k fp16 4.6 GB, Ornith 6.66 GB, Ornith 128k/256k 10.83 GB, memory pair 1.3 GB, upgrade pair 3.1 GB, usable VRAM 11.0 GB, RAM limit 19.2 GB, 50 tok/s floor, 32.7 tok/s third-party 128k. Same as the values audit 3 checked; no source changed.
- **VRAM sums re-add:** 3.7 + 1.4 = 5.1; 5.1 + 1.3 = 6.4; 3.7 + 2.2 = 5.9; 3.7 + 2.2 + 1.3 = 7.2; 5.1 + 3.1 = 8.2; 3.7 + 6.66 = 10.36; 7.9 + 1.4 = 9.3; 9.3 + 1.3 = 10.6; 9.3 + 3.1 = 12.4; 7.9 + 4.6 = 12.5; 7.9 + 2.2 = 10.1; 7.9 + 10.83 = 18.73; 7.9 + 3.0 = 10.9; 2.74 + 0.13 + 0.05 + 0.80 = 3.72 (3.7); 2.74 + 4.29 + 0.05 + 0.80 = 7.88 (7.9); download sum 2.74 + 0.533 + 1.28 + 5.78 + 0.64 + 0.64 = 11.613 (11.6 GB, `01-gameplan.md` 360). All correct.
- **One load-state truth everywhere:** `README.md` 30–35, `01-gameplan.md` 69–76, 95–115, Mode table 218–224, `00-END-GOAL.md` 56–59: 4k = 4B + slot model (0.8B) 5.1 GB (6.4 with memory pair); 256k = 4B (7.9, `q8_0` KV) + slot model at short context router only = 9.3 GB; a separate drafter cannot draft at 256k (12.5 GB); MTP head or plain at 256k. One truth.
- **Drafter slot and acceptance test:** `01-gameplan.md` §4.6 (279–303): one setting `drafter.model`, one config file, no other hardcoded drafter name, acceptance test with `bubba-0.8b` then `bubba-2b` and only that setting changed. Also Phase 3 (362) and `00-END-GOAL.md` A4 (58–59). Present.
- **"Bubba 4B Ultra Hybrid" is mrbubba's choice:** `02-names.md` 27 and 36, `01-gameplan.md` 8, `README.md` 15, `00-END-GOAL.md` 123 (F1). Present.
- **No personal name:** none in the four draft files (the name was discussed only in the round 1 notes and source reports).
- **Glosses still present:** `00-END-GOAL.md` word table (lines 13–41); `01-gameplan.md` §1 word table (16–66); `02-names.md` 6–7 (pointer to §1 plus short forms); `README.md` 6 (pointer), 42, 55. Same words as audit 3 checked.
- **Date 2026-12-17:** `README.md` 7 and 69, `00-END-GOAL.md` 3, `01-gameplan.md` 3, `02-names.md` 3. All draft headers say draft 4.

## 6. Honesty — PASS

- **Untested things still marked:** "No model has been loaded on this PC yet" (`01-gameplan.md` 90); 256k Ornith "tight, estimate, untested" (73, 108); 4B + Ornith "tight" (106); MTP extra VRAM "not measured" (190); embedding speed "not found" (132, 159–161, 176); swap and cold load "outside measurement, not this PC" (203); "No 256k speed figure exists on a 12 GB card" (375, `00-END-GOAL.md` 99); drafter gain "not published" (188); Unsloth support for Ornith "not confirmed" (170); `benchmarks.md` "Not written yet (no GPU run yet)" (`README.md` 19).
- **Known gaps still marked:** `01-gameplan.md` §9 risks and gaps table (386–426) is intact with the same rows and phase columns; `00-END-GOAL.md` D6 keeps the 200–300 tok/s goal marked as a stretch goal with no estimate; §10 open decisions (427–436) still lists the open questions.
- **No invented proof:** `E:\Bubba\backups\` and `E:\Bubba\vault` now exist on disk (new files, 18:11–18:21), but no draft line claims a test result or ticked box; all END GOAL boxes are still empty.
- **Cite check:** `01-gameplan.md` 372 and 399 cite `SuggestedBase.md` by its opening paragraph name and §2, not §0. No `§0` remains in the draft set.

## 7. New minor errors from the renumbering — PASS

No renumbering error breaks a count, a cross-reference or a rule:
- Phase count "0–10 (11 phases)" (`README.md` 69) is correct; the table has 11 rows (`01-gameplan.md` 359–369).
- No stale "12 phases", "Phase 11", "Phase 12", old memory phase "Phase 6" or old benchmark phase "Phase 10" text remains in the draft set.
- `README.md` is 69 lines (rule: 50–70, `README.md` 50). Inside the rule. See minor note on headroom.
- Draft labels are draft 4 in all four files: `README.md` 7 and 14–16, `00-END-GOAL.md` 1 and 3, `01-gameplan.md` 1 and 3, `02-names.md` 1 and 3.
- Four old-phase references in `04-research-1.md` (lines 19, 38, 60, 78, 82, 95, 101) and `03-audit-1.md` still use old phase numbers. Those are history files, not part of the draft set, so they are not errors for this audit. See minor note.

---

## Verdict

**CLEAN — 0 FAIL items.** All 7 items PASS.

Draft 4 is consistent: the old project is fully dropped from the plan; phases run 0–10 with correct cross-references; the END GOAL sections and all 32 proofs are intact with the new B6, E6 and E7 items; the archive, disk and VaultTeaching rules are in place; and no number, load-state line or naming decision regressed.

Draft 4 is ready as the END GOAL.

## Required fixes

None.

## Minor notes (not FAIL items)

1. `01-gameplan.md` 76 says "(see §7, Phases 0–8)". Every service named there sits in phases 0–8, so it is correct; but a reader may think the plan ends at Phase 8. Draft 5 can say "Phases 0–10" if the sentence means the whole plan.
2. `README.md` is 69 lines, one line under the 70 limit (`README.md` 50). Adding the draft 4 log row (or more) in draft 5 needs a matching trim.
3. `README.md` "Files in this folder" table (lines 13–19) does not list `06-audit-2.md` or `07-audit-3.md`, and will not list `08-audit-4.md`. The loop log does cite them (67). Add them or say "audits are in the loop log".
4. `01-gameplan.md` 323 table heading says "What it is (from mrbubba's project)". It describes the parts from mrbubba's project notes; it does not say old files are used. Draft 5 wording such as "from mrbubba's brief" would avoid the old-project reading.
5. A newer owner rule is on disk that draft 4 does not mention: `E:\Bubba\backups\README.md` (owner decision, 2026-12-18) sets one `main\` backup that is never deleted plus five rotating slots (`slot1\`–`slot5\`), oldest deleted when full, and a 400 GB cap. `00-END-GOAL.md` E7 (118–119) and `01-gameplan.md` §6 (348) still say only "a dated copy in `E:\Bubba\backups\`". Draft 5 should align E7 and §6 with the slots rule.
6. `E:\Bubba\backups\README.md` points to `E:\Bubba\vault\Vault Rules - HARD.md`. `E:\Bubba\vault\Start Here.md` (14) and `Index.md` (11, 52) link `[[Vault Rules - HARD]]`, but no file with that name is in the top level of `E:\Bubba\vault`. Check that the note exists before the vault is cited as proof.
7. `E:\Bubba\tmp\rar-list-err.txt` and `rar-list-slt.txt` (0 bytes, 2026-12-17 18:11) are leftovers from an archive listing. The archive `E:\Bubba.rar` itself is unchanged (74,086,424,584 bytes, 2026-12-17 17:01) and not extracted. Clean up `tmp\` when convenient; not a draft edit.
8. `04-research-1.md` and `03-audit-1.md` keep old phase numbers (for example `04-research-1.md` 19, 95, 101 say "Phase 6"). They are history files; do not rewrite them. A reader should know the phase table in `01-gameplan.md` §7 is the current one.
9. `E:\Bubba\vault` and `E:\Bubba\backups` already hold new notes (18:20–18:21) before Phase 0 runs. Not a draft error, but the Phase 0 "start-note stub and index note" check (E6) is already partly met and should be checked against the new files when Phase 0 is recorded.
10. `07-audit-3.md` 71 says draft 3 was dated 2026-12-18, while the draft 4 files and `07-audit-3.md` line 1 say 2026-12-17. Draft 4 uses 2026-12-17 everywhere, as asked. The audit 3 line is history; leave it.
