# 07 — Audit 3 of draft 3 (2026-12-17)

Status: audit 3. Independent read-only check of draft 3. No draft file was edited. No GPU, no model load, no download. The only file written is this one.
Related: [[00-END-GOAL]], [[01-gameplan]], [[02-names]], [[README]], [[03-audit-1]], [[04-research-1]], [[06-audit-2]], [[VaultTeaching]], [[SuggestedBase]].

Plain words used here:
- **Source:** the file a number comes from (`BaseResearch` report or `04-research-1.md`).
- **Gloss:** a short plain meaning for a technical word.
- **Draft set:** the four files a reader uses: `README.md`, `00-END-GOAL.md`, `01-gameplan.md`, `02-names.md`.

Files read: `VaultTeaching.md`; `GamePlan/README.md`, `00-END-GOAL.md`, `01-gameplan.md`, `02-names.md`, `03-audit-1.md`, `04-research-1.md`, `06-audit-2.md`; `BaseResearch/SuggestedBase.md`.

Each item gets **PASS** or **FAIL**. A FAIL names the file and line of each problem.

---

## 1. Audit 2 item 7 (missing glosses and HARD rule wording) — PASS

Every word listed in `06-audit-2.md` item 7 now has a plain meaning at first use, in the right file.

**`00-END-GOAL.md` word table (lines 11–40)** now covers 7.1–7.6: GGUF (line 25, in the "GGUF, llama.cpp, llama-server" row), Quant (line 26), Health check (line 14), Tokenizer (line 27), XML (line 28), Prefill (line 29), Stack overflow (line 30), Delta (line 16), VRAM/RAM (line 15), MoE (line 34), KV cache / fp16 / q8_0 (line 20), MTP (line 33), Embedding model / reranker (line 35), Memory (36), J-Space (37), Graph / Graph RAG (38), Ornith (39), WikiLinks (40).

**`01-gameplan.md` §1 glossary (lines 16–62)** now covers 7.7–7.18: Proxy, llama-swap, YAML, TTL, LRU, Health check, nvidia-smi, Hot path, Tokenizer, Endpoint, Acceptance (rate), chat-completions compatible, SHA-256, Delta, XML, Prefill, Stack overflow, Quant / quantization, Drafter, Router, Server, MCP, Tool call, GGUF / llama.cpp, MTP, CUDA, GDN, PLE, YaRN, mmproj, SMs, LoRA / QLoRA, Benchmark names.

**`README.md`** now covers 7.19–7.20: line 6 is a one-line pointer to the glossary (`[[01-gameplan]]` §1 "Words used in this plan"); line 42 glosses WikiLinks and states the HARD rule; line 55 glosses HDD and SSD. J-Space and graph are not glossed inside the README, but line 6 links the glossary, which has both (J-Space row; Graph RAG row; `00-END-GOAL.md` line 38 has "Graph, Graph RAG"). This meets audit 2's "gloss or link".

**HARD rule wording:** `00-END-GOAL.md` line 5 ("Writing rules: [[VaultTeaching]] ... is a HARD rule for every doc"), `02-names.md` line 5 ("[[VaultTeaching]] ... is a HARD rule for every doc"), `01-gameplan.md` line 336, `README.md` line 42. All four say it.

No listed word is still missing a gloss.

## 2. The 3 required fixes and the minor notes from audit 2 — PASS

Required fixes:
1. **`00-END-GOAL.md` plain meanings (7.1–7.6):** done. See item 1.
2. **`01-gameplan.md` §1 glossary (7.7–7.18):** done. All 16 words listed are present. See item 1.
3. **`README.md` pointer and glosses, plus HARD rule in 00 and 02:** done. README line 6 (pointer), line 42 (WikiLinks + HARD rule), line 55 (HDD, SSD); `00-END-GOAL.md` line 5; `02-names.md` line 5.

Minor notes:
- `SuggestedBase.md` §0 citation fixed: `01-gameplan.md` line 372 now says "`SuggestedBase.md` unnumbered opening paragraph \"Reality check on the speed goal\", and §2"; line 399 says "`SuggestedBase.md` opening paragraph \"Reality check on the speed goal\"" and line 385 cites §2. No `§0` citation remains in the draft set.
- RAM-offload wording fixed: `01-gameplan.md` line 269 says "1.5–27 tok/s for the large-model rows (Seed-OSS-36B 1.5–2.2), all under 50; the gpt-oss-20b row is 20–45." Checked against `SuggestedBase.md` §4: offload rows run 1.5–2.2 (Seed-OSS-36B), 2–6, 3–8, 3–6, 8–18, 10–22, 10–25, 18–27 (GLM-4.7-Flash), and gpt-oss-20b 20–45. Correct.
- Upgrade pair label fixed: `01-gameplan.md` §2 table now reads "Default + memory upgrade pair | 5.1 + memory upgrade pair 3.1 (Bubba Embed 4B 2.5 + Bubba Rerank 0.6B 0.64) | 8.2". 5.1 + 3.1 = 8.2; 2.5 + 0.64 = 3.14 ≈ 3.1.
- C3 "if it has a port": `00-END-GOAL.md` C3 now says "If it has a port, check it listens on its `127.0.0.1` port and returns a reply ... If it has no port, compare the output with the expected output written in the inventory. Record pass or fail with the reason."
- "Bubba 4B (Nemotron)" fixed: `01-gameplan.md` line 174 now reads "Nemotron-3-Nano-4B (upstream model name; no Bubba name)".
- 32k cell wording: `01-gameplan.md` roster row now reads "32k: 61–75 est, 68.1 measured (third-party) inside (report text; its summary line says 60–75)". Matches `Qwen_Qwen3.5-4B.md` §6 and `SuggestedBase.md` §1–2.
- "measured (third-party)" in the roster header: `01-gameplan.md` §3 header says "measured third-party or est" in the speed column and "Speed cells say **measured (third-party)** or **est**". Applied.
- The two date-order notes in audit 2 were observations only; no fix needed.

## 3. Nothing regressed — PASS

- **Numbers match sources:** spot-checked against `04-research-1.md`, `SuggestedBase.md` and the reports cited in the plan: 32.7 tok/s at 128k (q4_0 KV, llama-bench, experimental); 4k 81.3–84.1, 8k 81.3, 32k 68.1, 64k 47.7, 96k 38.9; MTP 69.0 -> 93.0 (+35%, ~68% acceptance, RTX 4060 Laptop 8 GB); Ornith MTP 41.2 -> 61.6 (+49.5%, 0.624, hardware not confirmed); llama-swap 4.0 s cold / 2.0 s warm / 6.1 s / 190–344 MiB / v272; memory pair 0.64 + 0.639 GB ≈ 1.3 GB; upgrade pair 2.5 + 0.64 ≈ 3.1 GB; PR #19468, #20533, #22673 (16 May 2026), #22787, #20700, #26062 (2026-07-24), #25024; issues #20614, #20837, #20861, #20182, #20833, #21919, #24737, #32348; hardware 32 GB, 19.2 GB cap, 28 SMs, CUDA 13.5, 11.0 GB usable. All match.
- **VRAM sums re-add:** 3.7+1.4=5.1; 5.1+1.3=6.4; 3.7+2.2=5.9; 3.7+2.2+1.3=7.2; 5.1+3.1=8.2; 3.7+6.66=10.36; 5.78+4.30+0.05+0.70=10.83; 7.9+1.4=9.3; 9.3+1.3=10.6; 9.3+3.1=12.4; 7.9+4.6=12.5; 7.9+2.2=10.1; 7.9+10.83=18.73; 7.9+3.0=10.9; 2.74+0.13+0.05+0.80=3.72 (3.7); 2.74+4.29+0.05+0.80=7.88 (7.9); 2.74+0.533+1.28+5.78+0.64+0.64=11.6 (Phase 2 download sum). All correct.
- **One load-state truth in every file:** at 4k the default is Bubba 4B + slot model (Bubba 0.8B) = 5.1 GB (6.4 GB with the memory pair) in `README.md` lines 30–33, `01-gameplan.md` line 51, §2 table, Mode A, router rule 1, `00-END-GOAL.md` A3–A4. At 256k the slot model stays as router only at short context: 9.3 GB; drafting only through the built-in MTP head or plain; separate drafting does not fit (12.5 GB) — same wording in `README.md`, `01-gameplan.md` §1, §2, Mode D, rule 11, `00-END-GOAL.md` D3/D4/D8.
- **Drafter `drafter.model` slot and acceptance test present:** `01-gameplan.md` §4.6 (one setting in one config file, config table, acceptance test run with `drafter.model = bubba-0.8b` then `bubba-2b`, only that setting changed); Phase 4 row; `00-END-GOAL.md` A4.
- **Name "Bubba 4B Ultra Hybrid" as mrbubba's choice:** `02-names.md` lines 27 and 36; `01-gameplan.md` line 8 and line 433; `README.md` line 16; `00-END-GOAL.md` F1.
- **No personal name:** checked all draft-set files. The name was discussed only in the round 1 notes and source reports; not in README, 00, 01 or 02.

## 4. VaultTeaching rule applied throughout — PASS

- **Teaching style:** each draft file opens with its role, links its siblings, and explains its words. `01-gameplan.md` §1 has a word table; `00-END-GOAL.md` has its own word table; `02-names.md` links the glossary and adds short forms; `README.md` points to the glossary.
- **Plain words:** no unglossed word from the audit 2 list remains (item 1).
- **[[WikiLinks]]:** used in all four draft files (`README.md` 5, 14–19, 23–26, 42, 62–64, 66; `00-END-GOAL.md` 5, 9, 40, 59, 69, 72, 111, 115, 125, 134; `01-gameplan.md` 3, 8, 336, 439–455; `02-names.md` 3, 5, 6, 68).
- **Known gaps marked as untested:** 256k speed "no estimate" and 256k real test required; Ornith 128k/256k "tight, estimate, untested"; MTP extra VRAM for 4B "not measured"; embedding speed "not found"; llama.cpp bug fix status "not verified" with pre-flight table; Ornith scores "vendor self-reported"; Unsloth not confirmed; swap and cold-load times marked "outside measurement".

## 5. END GOAL ready — PASS

`00-END-GOAL.md` has 32 checkbox items (A1–A7, B1–B5, C1–C3, D1–D9, E1–E5, F1–F3) and 32 "Proof:" lines. Each proof names an artifact a reader can open: start command / health reply / log, config file with `drafter.model`, config diff, measured rows in `benchmarks.md` with date/build/quant/KV/context/tok/s/VRAM, vault tables, licence files, the `llama-cpp-preflight` note, and the 6-step fresh-start test in F3. Pass conditions are defined where they matter (A6 fallback order and "busy" reply; B5 "before any tuning"; C3 "if it has a port" check; D2 under-50 rule; D6 met or not met with the real number). No vague "works well". A reader can repeat each check.

## 6. Draft date "2026-12-18" vs real date 2026-12-17 — minor note (not a FAIL)

The real date is 2026-12-17. "2026-12-18" appears in:
- `README.md` line 7 (loop state "draft 3 done (2026-12-18)") and line 66 (loop log row "draft 3 | 2026-12-18").
- Also in `00-END-GOAL.md` line 3 ("Status: draft 3 (2026-12-18)"), `01-gameplan.md` line 3 ("Date: 2026-12-18"), `02-names.md` line 3 ("Date: 2026-12-18").

This is a date label only. It does not change any fact, number or rule. Marked as a minor note, as asked. A simple fix at the next edit: change 2026-12-18 to 2026-12-17 in these five places.

## 7. Other minor notes

- `README.md` mentions J-Space and the graph (line 37) without a gloss in the file; line 6 points to the glossary. This passes as "gloss or link". If you want it cleaner, add one short line or link J-Space at first use.
- `01-gameplan.md` line 4 defines "measured" as "a cited third-party RTX 3060 12 GB run". One roster figure marked measured is not an RTX 3060 run in the source wording (the 4B 4k measured 77–95 comes from three RTX 3060 runs in the report and matches); the roster header and cells say "measured (third-party)", so the reader is not misled. Wording only.
- `00-END-GOAL.md` C3 uses "health or root GET" (line 84) without a local gloss; "GET" is a web request method. `README.md` line 42 defines WikiLinks but not "GET". Small; the `01-gameplan.md` §1 glossary does not have GET either.
- `02-names.md` line 7 says "PLE = per-layer embeddings ..."; `01-gameplan.md` glossary row PLE says the same. Consistent.

---

## Verdict

**CLEAN — 0 FAIL items.** Items 1–5 PASS. Item 6 is a minor date note, not a FAIL.

## Required fixes

None.

## Minor notes

1. Date label "2026-12-18" should be "2026-12-17" in `README.md` 7, 66; `00-END-GOAL.md` 3; `01-gameplan.md` 3; `02-names.md` 3.
2. `README.md` J-Space / graph words are covered by the glossary link (line 6) only; optional inline gloss.
3. `01-gameplan.md` line 4 "measured" wording could add "(third-party)" for clarity; cells already say it.
4. `00-END-GOAL.md` C3 line 84 uses "GET" without a gloss.
