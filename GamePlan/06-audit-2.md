# 06 — Audit 2 of draft 2 (2026-12-17)

Status: audit 2. Independent read-only check of draft 2. No draft file was edited. No GPU, no model load, no download. The only file written is this one.
Related: [[00-END-GOAL]], [[01-gameplan]], [[02-names]], [[README]], [[03-audit-1]], [[04-research-1]], [[VaultTeaching]], [[SuggestedBase]].

Plain words used here:
- **Source:** the file a number comes from (`BaseResearch` report or `04-research-1.md`).
- **Gloss:** a short plain meaning for a technical word.
- **Stray edit:** a change outside the expected file set.

Files read: `VaultTeaching.md`; `GamePlan/README.md`, `00-END-GOAL.md`, `01-gameplan.md`, `02-names.md`, `03-audit-1.md`, `04-research-1.md`; `BaseResearch/SuggestedBase.md`; the reports the plan quotes (`Qwen_Qwen3.5-4B.md`, `Qwen_Qwen3.5-0.8B.md`, `Qwen_Qwen3.5-2B.md`, `ornith-ai_Ornith-1.5-9B.md`, `google_gemma-4-12B-it.md`, `google_gemma-4-E4B-it.md`, `Qwen_Qwen2.5-Coder-7B-Instruct.md`, `ibm-granite_granite-4.0-h-tiny.md`, `tiiuae_Falcon-H1R-7B.md`, `tencent_Hy-MT3-7B.md`).

Each item gets **PASS** or **FAIL**. A FAIL names the file and line of each problem.

---

## 1. Audit 1 FAIL items really fixed — PASS

Checked each of the 8 FAIL items from [[03-audit-1]] in draft 2.

| Audit 1 item | State | Evidence in draft 2 |
| --- | --- | --- |
| 1. Numbers | **Fixed** | `01-gameplan.md` 63–70: hardware sourced from report headers or marked "mrbubba machine fact". Line 72 says the old "brief" file does not exist and is no longer cited (only 03-audit-1 quotes it). Line 75: overhead is 0.5–0.8 GB. Line 149: 0.8B scores are marked thinking-mode only. Line 138: Falcon in GiB. Line 129: 4B 32k shows 61–75 and 68.1 measured. Line 128: roster has a File size column. |
| 2. Estimate labels | **Fixed** | `01-gameplan.md` 126–142: header says "est" for VRAM and "measured or est" for speed. Every speed cell carries a mark (4B 32k, Ornith 128k/256k, Coder 32k, 4.5B, 12B, 7B A1B MoE, Reasoner 7B, Translator 7B). |
| 4. Contradictions | **Fixed** | Default load is 4B + slot model in `01-gameplan.md` 51, 80, 232 (rule 1), 201 (Mode A); `README.md` 30–33; `00-END-GOAL.md` 46–47. Phase 6 asks for a VRAM delta (`01-gameplan.md` 345). README puts `benchmarks.md` start in Phase 3 (line 16). System name is out of open decisions (`01-gameplan.md` 407–415). A3 and D4 agree that drafting can be turned off and recorded (`00-END-GOAL.md` 46–47, 89). |
| 6. END GOAL proofs | **Fixed** | Every item A1–F3 has a Proof line: `00-END-GOAL.md` 43–123. E1 (103–104), E3 (107–108), E4 (109–111), E5 (112–113) have repeatable checks. A6 (53), C3 (77–78) and F3 (121–123) have fixed pass conditions. |
| 7. VaultTeaching hard rule | **Partly fixed — see item 7 below** | 01 glossary now glosses YaRN, mmproj, SMs, Graph RAG, LoRA/QLoRA, J-Space, six linked tiers (`01-gameplan.md` 14–48). `00-END-GOAL.md` has its own word table (9–33). `02-names.md` line 5 links the glossary. Gaps remain (item 7). |
| 8. Naming | **Fixed** | `02-names.md` 26, 35 say mrbubba chose "Bubba 4B Ultra Hybrid". `01-gameplan.md` 8 says it; 407–415 have no system-name decision. `README.md` 15 names the choice. "mrbubba" replaces "the owner" (only 03-audit-1 quotes the old text). "Bubba E4B" is gone from the plan; it appears only as "Replaces draft 1" in `02-names.md` 53. Role before count is settled (`02-names.md` 54–55). |
| 9. Missing pieces | **Fixed** | Backup rule: `01-gameplan.md` 327, `README.md` 45. Restore steps: `01-gameplan.md` 314–315, 340. Model download and build: `01-gameplan.md` 341. Clean stop and rollback: `01-gameplan.md` 195–197, 330. One-load rule wording: `01-gameplan.md` 354. README length 64 lines (rule 50–70). |
| 10. Phases | **Fixed** | `01-gameplan.md` 340–350: Phase 1 has hash baseline; Phase 2 defines the engine check; Phase 4 is the slot test; Phase 5 makes 32k required; Phase 6 records VRAM delta; Phase 10 lists only required configs; Phase 11 writes the project start guide. |

## 2. Number accuracy — PASS

Every number in draft 2 was compared with its source. All match. Checked:

- Hardware and limits (`01-gameplan.md` 61–70; `README.md` 52–55): 32 GB, 19.2 GB, 28 SMs, CUDA 13.5, 11.0 GB usable. Sources: `SuggestedBase.md` header; `ibm-granite_granite-4.0-h-tiny.md` header; `ornith-ai_Ornith-1.5-9B.md` §5; `google_gemma-4-12B-it.md` §5.
- Model rows (`01-gameplan.md` 128–142): params, context, licences, Q4 sizes, VRAM totals and speeds for 4B, 0.8B, 2B, 9B (Ornith), Coder 7B, 4.5B (Gemma 4 E4B), 12B, 7B A1B MoE (granite), Reasoner 7B (Falcon-H1R), Translator 7B (Hy-MT3), Embed 0.6B, Rerank 0.6B, Embed 4B. All match the reports and `04-research-1.md` §1.
- Roster notes (`01-gameplan.md` 146–158): benchmark scores, 4B speed table (81.3–84.1, 81.3, 68.1, 47.7, 38.9, 32.7), 0.8B and 2B scores and modes, Ornith scores and file sizes, 12B notes, granite and Falcon scores. All match.
- Research numbers (`01-gameplan.md` 169–170, 178–184, 352–356; `00-END-GOAL.md` 97–99): MTP 69.0 → 93.0 (+35%, 68% acceptance); Ornith MTP 41.2 → 61.6 (+49.5%, 0.624); llama-swap 4.0 s cold / 2.0 s warm / 6.1 s / 190–344 MiB / v272; PR and issue numbers; 2026-07-24 merge date; 16 May 2026 PR #22673. All match `04-research-1.md` §2, §3, §5, §6 and `ornith-ai_Ornith-1.5-9B.md` §6.
- Phase 2 download sum: 2.74 + 0.533 + 1.28 + 5.78 + 0.64 + 0.64 = 11.613 ≈ 11.6 GB (`01-gameplan.md` 341). Correct.
- `02-names.md` param counts (lines 50–59) match the reports.
- `00-END-GOAL.md` A4 numbers (0.533, 1.4, 1.28, 2.2) match the reports.

No mismatches found. Small wording issues are in Minor notes.

## 3. Sums — PASS

| Sum | Re-added | Result |
| --- | --- | --- |
| Usable VRAM 11.0 GB | value, not a sum | OK (`ornith-ai_Ornith-1.5-9B.md` §5; `google_gemma-4-12B-it.md` §5) |
| 4B at 4k 3.7 | 2.74 + 0.13 + 0.05 + 0.80 = 3.72 | OK |
| 4B at 256k `q8_0` 7.9 | 2.74 + 4.29 + 0.05 + 0.80 = 7.88 | OK |
| 0.8B at 4k 1.4 | 0.53 + 0.05 + 0.02 + 0.80 = 1.40 | OK |
| 2B at 4k 2.2 | 1.28 + 0.05 + 0.02 + 0.80 = 2.15 | OK (rounded) |
| 0.8B at 256k fp16 KV 4.6 | 0.53 + 3.22 + 0.02 + 0.80 = 4.57 | OK |
| Ornith 4k 6.66 | 5.78 + 0.13 + 0.05 + 0.70 = 6.66 | OK |
| Ornith Q4 5.78 | file 5.78 GB (5.38 GiB) | OK |
| Embed 0.6B + Rerank 0.6B ~1.3 | 0.64 + 0.64 = 1.28 | OK |
| Plan: 5.1, 5.9, 6.4, 7.2, 8.2, 10.36, 10.83, 18.73 | 3.7+1.4; 3.7+2.2; 5.1+1.3; 3.7+2.2+1.3; 5.1+3.1; 3.7+6.66; 5.78+4.30+0.05+0.70; 7.9+10.83 | OK |
| Plan: 9.3, 7.9, 10.6, 12.4, 12.5, 12.2, 10.1, 10.9, 3.1 | 7.9+1.4; 7.9; 9.3+1.3; 9.3+3.1; 7.9+4.6; 7.9+2.2 (Mode D with 2B); 2.5+0.64 | OK |

## 4. One truth on load state — PASS

- At 4k: Bubba 4B + slot model (Bubba 0.8B default) = 5.1 GB. Stated in `README.md` 32–33, `01-gameplan.md` 51, 80, 202, 232, `00-END-GOAL.md` 46–47.
- At 256k: Bubba 4B (`q8_0` KV) + 0.8B router only at short context = 9.3 GB; drafting only through the MTP head or plain. Stated in `README.md` 33, `01-gameplan.md` 56, 96, 204, 242, 275–276, `00-END-GOAL.md` D9 and D4.
- No sentence says the 4B is "alone" at 4k. "Alone" appears only for Ornith (Mode C) and for Mode E (4B alone at 256k, when the card is tight), which match the plan (`01-gameplan.md` 54, 88–90, 203–205, 236, 242).
- Router rule 1 matches the default (`01-gameplan.md` 232). Drafting on/off is written the same way in `README.md` 31, `00-END-GOAL.md` 46–47, 89, and `01-gameplan.md` 202, 232.

## 5. mrbubba decisions applied — PASS

- System name "Bubba 4B Ultra Hybrid" is recorded as mrbubba's choice: `02-names.md` 26, 35; `01-gameplan.md` 8; `README.md` 15; `00-END-GOAL.md` 117. It is not in the open decisions (`01-gameplan.md` 407–415, 7 items; settled note at 417).
- "mrbubba" is used in all draft files. "the owner" appears only inside [[03-audit-1]] quotes of draft 1.
- Drafter slot: one setting `drafter.model`, one config file, no other hardcoded drafter name (`01-gameplan.md` 258–284). Acceptance test runs the same test with 0.8B then 2B, only that setting changed (lines 280–284; also `00-END-GOAL.md` 48–49 and Phase 4 at `01-gameplan.md` 343).
- Default slot model is Bubba 0.8B (`01-gameplan.md` 262, `README.md` 30, `00-END-GOAL.md` 46).

## 6. Research facts folded in — PASS

All six research items are in the plan with links and estimate labels:
- Memory models: pick, sizes, scores, licences, commands, backup pair (`01-gameplan.md` 107–115, 140–142; links to HF and llama.cpp README). Pair is marked estimate with "runtime overhead not measured" (110).
- `draft-simple` and `draft-mtp`: flags, removed old flags, tokenizer check, MTP third-party numbers, 256k rule (`01-gameplan.md` 169–171). Third-party hardware is named; not called an RTX 3060 number.
- llama-swap: tool, groups, backup router mode, outside measurement, 30 s budget (`01-gameplan.md` 178–193; links).
- Tool attach ways: client-side tools, stdio MCP (experimental), system prompt (`01-gameplan.md` 290–296; links to README, function-calling doc, PR #26062).
- 128k 32.7 tok/s: marked third-party measured, experimental, q4_0 KV (`01-gameplan.md` 129, 146, 356; `00-END-GOAL.md` 97).
- llama.cpp bug pre-flight: table with issue links, checks and phases (`01-gameplan.md` 358–370; `00-END-GOAL.md` 99–100). All eight issue numbers match `04-research-1.md` §6.

## 7. VaultTeaching hard rule stated and applied — FAIL

The rule is stated: `01-gameplan.md` 318–331 says `VaultTeaching.md` is a HARD rule; `README.md` 41 says it. WikiLinks are present in all six GamePlan docs. Audit 1's named gaps (YaRN, mmproj, SMs, Graph RAG, LoRA/QLoRA, J-Space, six linked tiers; 00-END-GOAL glossary; 02-names link) are fixed.

The rule is not fully applied. Jargon without a gloss remains. "Jargon" here means a technical word a new reader would not know, with no plain meaning in the file or in the `01-gameplan.md` §1 glossary that the file links to.

| # | File and line | Word(s) used with no gloss | Note |
| --- | --- | --- | --- |
| 7.1 | `00-END-GOAL.md` 23 | GGUF | Used inside the llama.cpp row; not itself defined in 00 or in the 01 glossary. |
| 7.2 | `00-END-GOAL.md` 83, 98 | quant | 01 glossary has "Quantization", not "quant". |
| 7.3 | `00-END-GOAL.md` 43, 121 | health check | Not defined in 00 or 01. |
| 7.4 | `00-END-GOAL.md` 48, 99 | tokenizer | Not defined in 00 or 01. |
| 7.5 | `00-END-GOAL.md` 99 | XML, prefill, stack overflow | Not defined in 00 or 01. |
| 7.6 | `00-END-GOAL.md` 60, 68 | delta ("VRAM delta") | VRAM is glossed; "delta" is not. |
| 7.7 | `01-gameplan.md` 26, 178 | proxy | The glossary row for llama-swap uses "proxy" to explain llama-swap. |
| 7.8 | `01-gameplan.md` 178, 264 | YAML, ttl, health check | Not in the glossary. |
| 7.9 | `01-gameplan.md` 180 | LRU | Not in the glossary. |
| 7.10 | `01-gameplan.md` 195, 330 | nvidia-smi | Not in the glossary. |
| 7.11 | `01-gameplan.md` 223 | hot path | Not in the glossary. |
| 7.12 | `01-gameplan.md` 262, 277, 386 | tokenizer | Not in the glossary. |
| 7.13 | `01-gameplan.md` 110, 174, 296, 309 | endpoint | Not in the glossary. |
| 7.14 | `01-gameplan.md` 170 | acceptance (rate) | Not in the glossary. |
| 7.15 | `01-gameplan.md` 174, 178 | chat-completions compatible | Not in the glossary. |
| 7.16 | `01-gameplan.md` 340 | SHA-256 | Not in the glossary. |
| 7.17 | `01-gameplan.md` 363, 364, 367 | XML, prefill, stack overflow | Not in the glossary. |
| 7.18 | `01-gameplan.md` 372 | quant | Glossary has "Quantization". |
| 7.19 | `README.md` 14, 36 | J-Space, graph | README has no word list and no line that points to the 01 §1 glossary. |
| 7.20 | `README.md` 54 | HDD, SSD | Not glossed in README. |

Minor part of the same item: `00-END-GOAL.md` 5 and `02-names.md` 3 link [[VaultTeaching]] but do not say it is a HARD rule. Only `01-gameplan.md` 318–319 and `README.md` 41 say "HARD rule".

## 8. Honesty — PASS

- No claim presents an untested thing as measured. `01-gameplan.md` 74 and 126 say no model has been loaded on this PC yet.
- Marked gaps: 256k speed (no estimate; `01-gameplan.md` 129, 146, 356, 380); tight budgets (Ornith at 128k and 256k, 4B + Ornith at 4k; bytes marked "tight" and "untested" at lines 54, 80–90, 203); llama.cpp bug status (build untested, pre-flight in Phase 2–3; lines 360–370, 391); drafter gain not published and third-party only (lines 146, 169–170, 387); swap and cold load times are outside measurement, measured in Phases 4–5 (lines 184, 220, 388).
- Research caveats carried over: third-party 128k figure is llama-bench with q4_0 KV, below the 50 tok/s floor (`01-gameplan.md` 129, 146; `00-END-GOAL.md` 97). Ornith scores are vendor self-reported (line 150). Unsloth not confirmed for Ornith (line 150). Ornith MTP hardware not confirmed (line 170, 397).
- Embedding speed says "not found" and is measured in Phase 6 (`01-gameplan.md` 113, 140–142).

## 9. END GOAL is checkable — PASS

- All 40 items (A1–A7, B1–B5, C1–C3, D1–D9, E1–E5, F1–F3) have a Proof line (`00-END-GOAL.md` 43–123).
- No vague "works well". Each proof names an artifact a reader can open: config file, log, transcript, measured row in `benchmarks.md`, vault table, licence files.
- Pass conditions are defined where they matter: A6 fallback log order and answer or "busy" reply (53); C3 table with part, command, check, reply and pass/fail (77–78); F3 fixed 6 steps (121–123); D2 under-50 rule (84–86); D6 met or not met with the real number (93–94).
- See Minor notes for one loose point in C3.

## 10. Stray edits — PASS (cannot fully verify)

- `E:\Bubba\` has no new files or folders besides the existing `BaseResearch`, `GamePlan`, `VaultTeaching.md` (and hidden `.freebuff`, `.git`).
- Dates: `VaultTeaching.md` 2026-12-15 12:26 (unchanged); `BaseResearch` folder 2026-12-17 13:56 (before draft 2); `GamePlan` files changed 17:40–17:54 on 2026-12-17. All six existing files (README, 00, 01, 02, 03-audit-1, 04-research-1) are in the expected set. No other file was changed.
- Caveat: git does not track `GamePlan/`, `BaseResearch/` or `VaultTeaching.md` (they are untracked), so there is no content history to compare. This check is from the file list and dates only.

## 11. Naming rule — PASS

- Dense models use "Bubba <count>" (`02-names.md` 11–12; roster `01-gameplan.md` 129–142).
- MoE shows total then active: "Bubba 7B A1B MoE" (`01-gameplan.md` 136, `02-names.md` 49, `00-END-GOAL.md` 117).
- No personal name appears in any draft file (00, 01, 02, README); the name was discussed only in the round 1 notes and source reports.
- Role before count is used for helpers (Coder 7B, Reasoner 7B, Translator 7B, Embed 0.6B, Rerank 0.6B). "Bubba 4.5B" uses the effective count and is flagged for mrbubba to confirm (`01-gameplan.md` 412, `02-names.md` 62).
- Minor: "Bubba 4B (Nemotron)" at `01-gameplan.md` 158 puts an upstream brand in a Bubba name. It is a note only and not in the roster.

---

## Verdict

**NOT CLEAN — 1 FAIL item: item 7 (VaultTeaching hard rule: jargon without a gloss remains).**

All others PASS: 1, 2, 3, 4, 5, 6, 8, 9, 10, 11.

## Required fixes for draft 3

1. **`00-END-GOAL.md`: add plain meanings for the words listed in 7.1–7.6** — GGUF (line 23), quant (83, 98), health check (43, 121), tokenizer (48, 99), XML, prefill and stack overflow (99), delta (60, 68). Put them in the word table at lines 9–33, or add them to the `01-gameplan.md` §1 glossary and keep the link at line 9.
2. **`01-gameplan.md` §1 glossary: add plain meanings for the words used in the plan and listed in 7.7–7.18** — proxy (26, 178), YAML (178, 264), ttl (178), LRU (180), health check (178, 193, 264), nvidia-smi (195, 330), hot path (223), tokenizer (262, 277, 386), endpoint (110, 174, 296, 309), acceptance (170), chat-completions compatible (174, 178), SHA-256 (340), XML (363), prefill (364), stack overflow (367), quant (372).
3. **`README.md`: add a one-line pointer to the glossary** (`[[01-gameplan]]` §1) and gloss or link J-Space (14, 36), HDD and SSD (54), and WikiLinks (41). Also say in `00-END-GOAL.md` 5 and `02-names.md` 3 that `[[VaultTeaching]]` is a HARD rule (already said in `01-gameplan.md` 318–319 and `README.md` 41).

## Minor notes

- `01-gameplan.md` 356 and 383 cite `SuggestedBase.md` §0. `SuggestedBase.md` has no §0. The speed note is in its unnumbered opening paragraph ("Reality check on the speed goal") and in §2. Fix the citation.
- `01-gameplan.md` 253 says RAM-offload rows in `SuggestedBase.md` §4 are "about 2–27 tok/s". The rows run 1.5–27 for the very large models (Seed-OSS-36B 1.5–2.2) and the gpt-oss-20b row is 20–45. Say "1.5–27 for the large-model rows, all under 50".
- `01-gameplan.md` 86 labels the row "Bubba Embed 4B 3.1 (2.5 + 0.64)". 3.1 GB is the upgrade pair (Embed 4B 2.5 + Rerank 0.6B 0.64), not Embed 4B alone. Reword to "memory upgrade pair 3.1".
- `00-END-GOAL.md` 77 (C3) says each restored part "listens on its 127.0.0.1 port". Some parts (for example the engine or the vault) may have no port. Add "if it has a port" or one check per part.
- `01-gameplan.md` 158: "Bubba 4B (Nemotron)" uses an upstream brand inside a Bubba name. It is a note only; consider naming it as upstream model plus "not picked".
- `01-gameplan.md` 129: the 32k cell says "61–75 est" and also "68.1 measured". Source `Qwen_Qwen3.5-4B.md` §6 gives the 61–75 formula band, 68.1 measured inside it, and a 60–75 summary line. The cell is accurate; "est, 68.1 measured inside" would read cleaner.
- `01-gameplan.md` 4 defines "measured" as a cited third-party RTX 3060 run. That is fine, but "measured" alone can be read as "measured on this PC". "measured (third-party)" in the roster header would be safer.
- `04-research-1.md` file time (17:40:29) is 43 s before `03-audit-1.md` (17:41:12). This is only a write-order fact and not a problem; noted because dates were checked.
- `E:\Bubba\backups\` does not exist yet. The plan creates it in Phase 0 (`01-gameplan.md` 339), so this is expected, not a stray edit.
