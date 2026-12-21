# 03 — Audit of draft 1 (2026-12-17)

Status: audit 1. Read-only pass. No draft file was edited. No GPU, no model load, no download.
Related: [[00-END-GOAL]], [[01-gameplan]], [[02-names]], [[README]], [[VaultTeaching]], [[SuggestedBase]].

This audit checks the four GamePlan files against the reports in `E:\Bubba\BaseResearch\`.
Each item gets **PASS** or **FAIL**. A FAIL lists the file and line of every problem.

Short words used here:
- **Report:** one research file in `E:\Bubba\BaseResearch\`.
- **Brief:** the owner's machine brief that the plan cites at `01-gameplan.md` lines 51–58, 66, 68, 77, 80, 81, 282, 283. **No file called "brief" exists in `E:\Bubba\`** (only `BaseResearch`, `GamePlan`, `VaultTeaching.md`). These claims cannot be checked from the repo.

---

## 1. Number accuracy — FAIL

Almost all model numbers match their reports: params, context, VRAM totals, tok/s and benchmark scores for 4B, 0.8B, 2B, Ornith, Coder 7B, E4B, 12B, Granite, Falcon-H1R and Hy-MT3. The problems are:

| # | Problem | File and line | Value in plan | Value in report | Report file |
| --- | --- | --- | --- | --- | --- |
| 1.1 | "sum in brief" / "brief" used as the only source for hardware and for five sums | `01-gameplan.md` 51–58, 66, 68, 77, 80, 81; `01-gameplan.md` 282–283 | "brief" | No brief file exists in `E:\Bubba\`. Not verifiable. | none |
| 1.2 | Runtime overhead stated as "0.7–0.8 GB per report" | `01-gameplan.md` 60 | 0.7–0.8 GB for every report | E4B uses ~0.5 GB; Falcon uses 0.8 GiB; other reports 0.5–0.8 GB | `google_gemma-4-E4B-it.md` §5; `tiiuae_Falcon-H1R-7B.md` §5 |
| 1.3 | 0.8B scores listed after "MMLU-Pro 29.7 non-thinking" but the next three are thinking-mode only | `01-gameplan.md` 113 | BFCL-V4 25.3, TAU2 11.6, LongBench v2 26.1 (no mode said) | These three are in the **thinking** column only; non-thinking is "not listed" | `Qwen_Qwen3.5-0.8B.md` §3 |
| 1.4 | Units mix GB and GiB with no note | `01-gameplan.md` 106 | "5.38 GiB (about 128k fits)" | 4k is 5.38 GiB; 128k total is 10.71 GiB (report §5). The plan does not give the 128k number. | `tiiuae_Falcon-H1R-7B.md` §5 |
| 1.5 | 4B 32k range | `01-gameplan.md` 98 | 61–75 (68.1 measured) | §6 gives 61–75 in the text and "Range: 60–75 tok/s" at the end. Minor conflict inside the report. | `Qwen_Qwen3.5-4B.md` §6 |

Note: Q4 file sizes (2.74, 0.533, 1.28, 5.78, 4.23 GB) are in the reports and match where used. The roster table has no Q4 size column (`01-gameplan.md` 96). The audit task asks for Q4 sizes; draft 2 should add them or say why they are omitted.

## 2. Estimates are labelled and unsourced numbers are flagged — FAIL

`01-gameplan.md` line 4 says every number is labelled **measured** or **estimate**. The roster table does not do this.

| # | Problem | File and line | Detail |
| --- | --- | --- | --- |
| 2.1 | Estimate rows without an "est" or "estimate" mark | `01-gameplan.md` 98, 101, 102, 103, 104, 105, 106, 107 | 4B 32k 61–75; Ornith 128k/256k values; Coder 32k 36–46; all E4B, 12B, Granite, Falcon and Hy-MT3 speeds. Source reports mark all of these as estimates. |
| 2.2 | VRAM column in the roster has no estimate note | `01-gameplan.md` 96–108 | The §2 note at line 60 covers the budget tables, not the roster. |
| 2.3 | "about 128k fits" is an estimate without a mark | `01-gameplan.md` 106 | Falcon 128k total is 10.71 GiB (report §5), an estimate. |
| 2.4 | "256k: 24–30" for 12B is an estimate without a mark | `01-gameplan.md` 104 | Only the MTP part has "est". |
| 2.5 | Numbers sourced only to "brief" | `01-gameplan.md` 51–58, 66, 68, 77, 80, 81 | Unsourced in the repo (see 1.1). |

## 3. VRAM sums — PASS (with one method note)

Re-added every sum. No total is wrong.

| Sum | Check | Result |
| --- | --- | --- |
| Usable 11.0 GB (estimate) | value, not a sum | from `ornith-ai_Ornith-1.5-9B.md` §5 (usable 11.0 GB) and `google_gemma-4-12B-it.md` §5 | OK |
| 4B 3.7 at 4k | 2.74 + 0.13 + 0.05 + 0.80 = 3.72 | OK (`Qwen_Qwen3.5-4B.md` §5) |
| 4B 7.9 at 256k `q8_0` | 2.74 + 4.29 + 0.05 + 0.80 = 7.88 | OK |
| 0.8B 1.4 at 4k | 0.53 + 0.05 + 0.02 + 0.80 = 1.40 | OK |
| 2B 2.2 at 4k | 1.28 + 0.05 + 0.02 + 0.80 = 2.15 | OK (rounded) |
| Ornith 6.66 at 4k | 5.78 + 0.13 + 0.05 + 0.70 = 6.66 | OK (`ornith-ai_Ornith-1.5-9B.md` §5) |
| Ornith 10.83 at 128k | 5.78 + 4.30 + 0.05 + 0.70 = 10.83 | OK |
| Ornith 10.83 at 256k `q8_0` KV | 5.78 + 4.30 + 0.05 + 0.70 = 10.83 | OK |
| Q4 5.78 (Ornith) | file size | OK |
| Plan sums: 5.1, 5.9, 10.36, 9.3, 12.2, 12.5, 18.73 | 3.7+1.4; 3.7+2.2; 3.7+6.66; 7.9+1.4; fp16 KV row; 7.9+4.6; 7.9+10.83 | OK |
| "Both models at 128k ~10.9" (`01-gameplan.md` 159) | 2.74 + 4.29 + 0.05 + 0.80 = 7.88 (4.29 GB = 4.00 GiB for 128k fp16 KV) + 3.0 = 10.88 | OK |

Method note (not a fail): each model total already contains its own runtime overhead (0.7–0.8 GB). The paired rows (5.1, 10.36, 9.3, 10.9) count two overheads. That is conservative (it over-states VRAM), so the fits are safe. State this in draft 2 so a reader is not surprised that real use is lower.

## 4. Contradictions inside the plan — FAIL

| # | Contradiction | File and line |
| --- | --- | --- |
| 4.1 | Default load is **4B + 0.8B** (5.1 GB) in "The shape", the budget table and Mode A, but router rule 1 says default is **"Bubba 4B alone (drafting off; the 0.8B is router only)"**. A model that is "alone" cannot route with the 0.8B. The VRAM also differs (3.7 vs 5.1 GB). | `01-gameplan.md` 41, 66, 151 vs 180 |
| 4.2 | The owner's quoted rule says "keep 4b and a small drafter loaded", and the README and END GOAL say the 0.8B "drafts tokens ahead". Rule 1 says drafting is off by default, and D4 says drafting can be turned off. | `01-gameplan.md` 10, 180; `README.md` 28; `00-END-GOAL.md` 18 vs `00-END-GOAL.md` 57 |
| 4.3 | "only one model set fits on the GPU at a time" is used to justify the swap manager, but Mode A loads two models and Mode B loads two models (4B + Ornith). | `01-gameplan.md` 140 vs 151, 152 |
| 4.4 | Phase 6 test says "VRAM unchanged", but the budget says a GPU embedding model adds VRAM and must be measured in Phase 6. | `01-gameplan.md` 247 vs 86, 211 |
| 4.5 | README says `benchmarks.md` "comes in Phase 10" and "Not written yet". Phase 3 already writes rows into it, and §8 says every number points to a row there. | `README.md` 16 vs `01-gameplan.md` 244, 260 |
| 4.6 | System name is an open decision "for the owner" in §10 #6, but the owner already picked "Bubba 4B Ultra Hybrid". | `01-gameplan.md` 295 vs user brief; `02-names.md` 32 |
| 4.7 | END GOAL A3 makes "drafts tokens ahead and routes" a finished result, but D4 allows drafting to be turned off. A3 also says the 0.8B "loads next to Bubba 4B". | `00-END-GOAL.md` 18 vs 57 |

Checked and **not** a contradiction: at 256k the plan keeps the 0.8B loaded as router in §1, Mode D and the 256k table, and no other section swaps it out at 256k. That part is consistent.

## 5. Known gaps stated truthfully — PASS (with one note)

- No 128k/256k speed estimate for Bubba 4B: stated in the roster (`01-gameplan.md` 98), §8 (258) and gap row 269. OK.
- No embedding or reranker report: stated in roster (108), §2 (86), §5 (211), §9 (272), §10 (294). OK.
- QLoRA unverified: gap row 273 says QLoRA is "not recommended" for Qwen3.5, LoRA is untested on Windows 10 + CUDA 13.5, and training is not in the phases. OK.
- 50 tok/s floor vs 200–300 at 256k not estimated: stated in §8 (258), gap row 270, `00-END-GOAL.md` 61. OK.
- Note: Ornith QLoRA is called "QLoRA estimate 8–10 GB fits" (`01-gameplan.md` 115) but the report says Unsloth support for Ornith-1.5-9B is **not confirmed** (`ornith-ai_Ornith-1.5-9B.md` §9, §10). Add that to the gap row.

## 6. END GOAL quality — FAIL

The file says "Each item has a 'Proof' line" (`00-END-GOAL.md` 9). Four items have no Proof line and some proofs are vague.

| # | Problem | File and line | Detail |
| --- | --- | --- | --- |
| 6.1 | No Proof line | `00-END-GOAL.md` 68 (E1), 71 (E3), 72 (E4), 73 (E5) | E1, E3, E4, E5 have no proof a reader can repeat. |
| 6.2 | Vague item "Every doc explains its words for a reader with zero knowledge" | `00-END-GOAL.md` 68 | No way to measure "explains its words". Needs a test, for example: every term from the plan glossary is glossed, or a reader test list. |
| 6.3 | Vague item "Docs connect with WikiLinks" | `00-END-GOAL.md` 71 | No target (every doc has at least one link? a link check?). |
| 6.4 | Loose proof "a test that fills the card on purpose, then succeeds through the fallback" | `00-END-GOAL.md` 22–23 (A5) | No pass condition for which fallback steps must appear, and no method to fill the card. |
| 6.5 | Loose proof "a start command and one check per part" | `00-END-GOAL.md` 45–46 (C3) | "One check" is not defined; the part list is in C1. |
| 6.6 | Subjective proof "fresh-start test with no steps missing" | `00-END-GOAL.md` 81–82 (F3) | No pass condition. Needs a fixed list of steps that must work. |

## 7. VaultTeaching hard rule present and applied — FAIL

The rule is present: `01-gameplan.md` §6 (224–233), `README.md` 35, `00-END-GOAL.md` 68–70. WikiLinks are used in all four files. The failure is in application:

| # | Problem | File and line | Detail |
| --- | --- | --- | --- |
| 7.1 | Jargon with no gloss in the file a reader reads first | `00-END-GOAL.md` 16, 18, 29, 40, 55, 57, 72, 79 | VRAM, CUDA, KV cache, q8_0, tok/s, MoE, Graph RAG, J-Space, LoRA, Ornith are not explained. The glossary is only in `01-gameplan.md` §1, and `00-END-GOAL.md` is read first (`README.md` 20). The file does not point to that glossary. |
| 7.2 | Terms with no gloss in the glossary itself | `01-gameplan.md` 37, 45, 54, 98, 134, 199, 211, 273 | "YaRN", "mmproj" (projector), "SMs" (GPU cores), "Graph RAG", "LoRA / QLoRA", "J-Space" and "six linked tiers" are used without a plain meaning. |
| 7.3 | 02-names has no glossary or link to the glossary | `02-names.md` 1–58 | It explains MoE and PLE inline (good) but uses "sidecar", "PLE" only in the table, and "Graph RAG" is not used there. Link to the `01-gameplan` glossary. |

## 8. Naming — FAIL

Good: "Bubba 4B" is used. "Bubba 7B A1B MoE" shows total then active. The system name is "Bubba 4B Ultra Hybrid" and ends in "Ultra Hybrid". No personal name appears in any GamePlan file.

| # | Problem | File and line | Detail |
| --- | --- | --- | --- |
| 8.1 | Owner's choice is not recorded as the owner's choice | `02-names.md` 32, 33 | Says "Choice for draft 1" and "If the owner prefers...". It does not say the owner picked "Bubba 4B Ultra Hybrid". |
| 8.2 | Chosen name is still listed as an open decision | `01-gameplan.md` 295 | "Open decisions for the owner ... 6. System name." The owner already picked. |
| 8.3 | "mrbubba" is not used; "the owner" is used instead | `01-gameplan.md` 10, 288; `02-names.md` 5, 33 | The required name is mrbubba. |
| 8.4 | "Bubba E4B" breaks rule 1 ("Bubba <count>") | `02-names.md` 9, 48; `01-gameplan.md` 103, 186, 297 | It is marked an open question in `02-names.md` 54 but is already used as a name in the roster and the router rule. |
| 8.5 | "Bubba 7B Reasoner" / "Bubba 7B Translator" put the count before the role word | `02-names.md` 13, 49, 50; `01-gameplan.md` 106–107, 120–121 | Rule 3 puts role before count ("Bubba Coder 7B"). The file notes this (54, 55) but the plan uses the non-conforming form. |
| 8.6 | README name row does not name the picked system name | `README.md` 15 | Row for [[02-names]] says "Name options", not the chosen name. |

## 9. Missing pieces — FAIL

Present: docs updated every pass, README about 70 lines (in the rules), files stay in the project folders, tests on GPU/CUDA, a restore step, loop log.

| # | Problem | File and line | Detail |
| --- | --- | --- | --- |
| 9.1 | **No backup-before-edit rule** | `01-gameplan.md` §6, §7; `README.md` 33–41 | The plan never says to back up a file or the vault before each edit. "backups" appears only as a storage location (`01-gameplan.md` 218). |
| 9.2 | Restore steps are too thin | `01-gameplan.md` 219, 242 | No check that `E:\bubba.rar` exists, no backup of the rar, no extract command or tool, no test that the extracted copy opens before moving parts. |
| 9.3 | No phase or step to **download the model files** and install the llama.cpp build | `01-gameplan.md` 239–252 | Phase 2 says server starts with CUDA and Phase 3 loads 4B, but no phase covers the GGUFs, the llama.cpp build, or a disk-space check on F: (256 GB). |
| 9.4 | No stop/shutdown and rollback steps | `01-gameplan.md` §4.2, §7 | The swap steps cover load. No explicit clean restore if a phase fails or the server hangs. |
| 9.5 | "One model load at a time" is ambiguous | `01-gameplan.md` 257, 261 | "One model load at a time during tests" reads as one model loaded at a time, but §8 (257) and §4.2 mode B hold two models loaded at once. Say clearly: test points load one model at a time when measuring its own speed, and paired loads are only for the paired-row test. |
| 9.6 | README length | `README.md` 1–54 | 54 lines, rule says "about 70" (`README.md` 39; `01-gameplan.md` 233). 54 is acceptable but the rule and the file are not aligned; state "about 50–70" or add the loop log detail. |
| 9.7 | No file for the "brief" that the plan cites | `01-gameplan.md` 51–58, 282–283 | Copy the brief's facts into the plan's source list or place the brief where a reader can open it. |

## 10. Phases — FAIL

12 phases (0–11). Every row has "Done looks like" and "Test that proves it" (`01-gameplan.md` 241–252). Order is smallest first (workspace -> restore -> server -> one model -> drafter -> swap -> memory -> J-Space -> graph -> website -> benchmarks -> publish). Problems:

| # | Problem | File and line | Detail |
| --- | --- | --- | --- |
| 10.1 | Phase 2 test "engine runs" cannot be tested as written | `01-gameplan.md` 243 | "Engine" is an old-project part of unknown state (§9 row 282). Give the exact command and expected output. |
| 10.2 | Phase 6 test "VRAM unchanged" is wrong if the embedding model uses the GPU | `01-gameplan.md` 247 vs 86 | Test must say: record the VRAM delta and stay under 11.0 GB. |
| 10.3 | Phase 1 test "`BaseResearch` is unchanged" has no baseline | `01-gameplan.md` 242 | Needs a file list or hash taken before the work. |
| 10.4 | Phase 3 writes `benchmarks.md` rows, but README says that file starts in Phase 10 | `01-gameplan.md` 244 vs `README.md` 16 | Fix the loop state and the file is created in Phase 3. |
| 10.5 | Phase 11 test "a new reader can start from README" refers to a project start README that no phase creates | `01-gameplan.md` 252; `00-END-GOAL.md` 81 | There are two READMEs (GamePlan folder index vs project start guide) and only one exists. Add the start guide to a phase. |
| 10.6 | Phase 5 test has "32k (if testable)" | `01-gameplan.md` 246 | 32k is untested but testable on the card (7.60 GB estimate). Do not make it optional. |
| 10.7 | Phase 10 scope is unclear ("every config in §2") | `01-gameplan.md` 251 | §2 includes optional sidecars (12B, E4B, Coder 7B, Falcon, Translator) that no phase loads and that open decision 7 says are not loaded by default. Say which rows are required. |

---

## Verdict

**NOT CLEAN — 8 FAIL items** (1, 2, 4, 6, 7, 8, 9, 10). PASS: 3 (VRAM sums), 5 (gaps).

## Required fixes for the next draft

1. **Default load state (4.1, 4.2):** pick one truth for the 0.8B at 4k. Either default is 4B + 0.8B with router and drafting state written once, and rule 1 matches it, or default is 4B alone. Fix `01-gameplan.md` 41, 66, 151, 180 and `README.md` 28; align `00-END-GOAL.md` 18 and 57.
2. **Owner's name and mrbubba (8.1–8.3, 4.6):** mark "Bubba 4B Ultra Hybrid" as the owner's chosen name in `02-names.md` 32 and `README.md` 15; remove it from `01-gameplan.md` 295 open decisions; replace "the owner" with "mrbubba" where a name is needed.
3. **Source the "brief" numbers (1.1, 2.5, 9.7):** stop citing a brief that is not in the repo. Recompute the hardware facts and the five sums from `BaseResearch` reports (or list the brief file path in §11). Fix the overhead range at `01-gameplan.md` 60 and the 0.8B score mode at 113.
4. **Label every estimate (2.1–2.4):** add "est" or "measured" to every speed and VRAM cell in the roster (lines 96–108), including 4B 32k, Ornith long context, Coder 32k, E4B, 12B, Granite, Falcon, Hy-MT3.
5. **END GOAL proofs (6.1–6.6):** add a Proof line to E1, E3, E4, E5. Replace "explains its words" and "connect with WikiLinks" with checks a reader can repeat. Tighten A5, C3 and F3 pass conditions.
6. **Glosses (7.1–7.3):** add a plain-meaning line for VRAM, CUDA, KV cache, q8_0, tok/s, MoE, Graph RAG, J-Space, LoRA/QLoRA, YaRN, mmproj and SMs; link `00-END-GOAL.md` and `02-names.md` to the glossary.
7. **Names that break the rule (8.4, 8.5):** settle the Bubba E4B name and the two 7B helper names before draft 2, or mark every use as "draft tag" in the plan, not only in `02-names.md`.
8. **Backup and restore rules (9.1, 9.2, 9.4):** add a hard rule to back up before any edit and before merging the old vault. Add restore steps: check `E:\bubba.rar` exists, keep a copy, extract, open, then move. Add a clean stop/rollback step.
9. **Model download and build phase (9.3):** add a phase (before load) for the llama.cpp build and GGUF downloads, with a disk-space check on F: 256 GB.
10. **One-load rule wording (9.5):** state clearly what "one model load at a time" applies to (measurement runs) and that paired loads are the planned running modes.
11. **Fix contradictory phase tests (10.1–10.7):** define the Phase 2 engine check; change Phase 6 to a VRAM-delta check; add a `BaseResearch` baseline to Phase 1; fix `benchmarks.md` start (Phase 3 vs README 16); add the project start README to a phase; make Phase 5 32k required; limit Phase 10 to the configs the phases actually test.
12. **Ornith QLoRA note (section 5 note):** add "Unsloth support for Ornith-1.5-9B not confirmed" to the gap row (`01-gameplan.md` 273 or 115).

## Minor notes

- VRAM paired sums count two runtime overheads (over-states use). Add one sentence at `01-gameplan.md` 60.
- Roster has no Q4 size column (`01-gameplan.md` 96). Add the Q4 file size, or a note that §4 of each report holds it.
- `01-gameplan.md` 116 notes the Coder 7B YaRN conflict; good.
- `02-names.md` 33 still mentions "Bubba Ultra Hybrid" as an alternative family name; keep it only if it is still wanted.
- `README.md` 54 lines vs the "about 70" rule (`README.md` 39). Align the wording.
- `01-gameplan.md` 233 uses "WikiLinks" as prose in the docs rule, fine.
- `01-gameplan.md` 106 mixes GiB and GB; state the unit in the table header.
- `00-END-GOAL.md` line 72 (E4) duplicates part of the plan's rules; fine, but add its proof.
- The Gemma 4 12B report was not opened for draft 1 (`01-gameplan.md` 316). Its numbers match the report where checked in this audit; open it in draft 2 and drop the caveat.
