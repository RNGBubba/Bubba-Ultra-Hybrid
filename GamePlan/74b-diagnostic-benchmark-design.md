# 74b — Diagnostic custom benchmark suites for BubbaAI: design

Date: 2026-12-25. Read-only design job. No code changes, no commits, no model load, no GPU test, no training, no heavy Python. This file is the only file written.

Owner request, in his words: "if we are keeping the custom benchmarks then we need to make them MORE of a true test then the real benchmarks if possible. I dont just want it benchmaxed, I want to legitematly know what we need to work on. Go absolutely HAM on the benchmark section. If needed run multiple chats and agents to all create their own custom benchmark. Also we should probably add testing all 4 modes one after another like our custom in the main benchmarks that other llm use so i can just run it once and get all the info".

This document separates what is **measured / already in the project** from what is **proposed** here. Proposals are marked "Proposed". Every claim about the outside world has a link. No score, time or item count is presented as measured unless it was already measured in passes 59, 71, 72 or 74; planning numbers are clearly labelled as estimates with their assumption shown.

---

## 1. What already exists (measured, from the project reports)

Read for this design: `GamePlan\72-public-benchmark-compare.md`, `GamePlan\74-full-stack-public-benchmarks.md`, `GamePlan\59-full-system-benchmark.md`, `GamePlan\71-benchmark-progress-bar.md`, `GamePlan\63-browser-review-fine-tuner-benchmarks.md`, `GamePlan\66-finetuning-datasets.md`, `config\benchmark-tests.json`, `config\router-fixed-prompts.json`.

### 1.1 The public-score family (passes 72 and 74)

- **18 public benchmarks** in the reference table (`scripts\public_bench.py` `BENCHMARKS`), 6 published models plus Bubba, 76 published numbers, 32 "not published" cells. Scores are copied exactly from the Qwen3.5 and Ornith model cards; no number is filled or estimated.
- **7 runnable locally** offline on Windows without Docker and without an LLM judge: GPQA Diamond, MMLU-Pro, MMLU-Redux 2.0, SuperGPQA, IFEval, HMMT February 2025, HMMT November 2025. Quick items: 50 / 100 / 100 / 100 / 100 / 10 / 10. Full items: 198 / 12,032 / 5,700 / 26,529 / 541 / 30 / 30.
- **11 cannot run locally**: AA-LCR, LongBench v2, IFBench, MultiChallenge, LiveCodeBench v6, OJBench, BFCL-V4, TAU2-Bench, HLE, SWE-bench Verified, Terminal-Bench 2.1. Reasons: 100k+ token prompts do not fit on 12 GB, missing official checker package, LLM judge needed, Docker needed, Linux sandbox needed, user simulator needed, or gated dataset.
- **Two configurations**: "Full BubbaAI stack" (the site's own chat path `WebsiteService.chat` with a serving mode, system prompt, auto tool pick and tool loop) and "Model only" (bare model through llama-swap, the fair base line for published cards). Every run records which one it used, the mode, settings, tool use and per-item stack details.
- **Both Bubba bars live only in card E**, "Compare to published models". This chart is for public benchmarks only and must stay clean: the new diagnostic suites must never be drawn on it or averaged into it.
- **Progress (pass 71)**: `RunProgress` writes `progress.json` in the run folder; the page polls `GET /api/benchmarks/progress` every 1.5 s while the Benchmarks tab is open. View carries `items_done` / `items_total`, current line, elapsed, ETA after 2 timed checks ("estimating..." before that), stall line after 60 s, terminal states, mode steps with "unload + load" markers. Resume skips answered item ids in `responses.jsonl`.
- **Run folder shape**: `E:\Bubba\benchmarks\runs\<run-id>\` (public runs use `pb-YYYYMMDD-HHMMSS-xxxxxx`) with `run.json`, `run.md`, `responses.jsonl`, `progress.json`. Datasets under `E:\Bubba\benchmarks\data\`, vendored official code under `E:\Bubba\benchmarks\vendor\`. `.gitignore` ignores those three roots.
- **One GPU job at a time**: a single-run lock is shared by per-part, full-system and public runs; a fine-tune run in `running` or `queued` also blocks. Refusals are HTTP 409 `busy` or `stack_not_ready` with plain reasons.

### 1.2 The internal system checks (passes 46 to 59, retitled in 72)

- Per-part tests: `config\benchmark-tests.json` has **8 tests × 2 checks = 16 checks** (long_read_4k, long_read_32k, code_fix, tool_json, memory_recall, instruction_format, math_steps, plain_chat).
- Full-system checks over the real stack for Modes A to D: **7 test groups per mode; 39 checks in Mode A and D, 32 in B and C, 142 for all four** (memory recall through the model and tool path, J-Space multi-step, graph two-hop, tool JSON, coding, arithmetic, router picks). Router picks: 14 scored in A and D with the slot model, 7 scored and 7 recorded not scored in B and C because those modes load no slot model.
- **These only prove the stack works.** They use fixed hand-written prompts with small pass rules (`must_include_all`, regex, JSON object shape). They are not a test of capability, not hard, and can be memorized. The web page labels them "System checks".

### 1.3 Mode facts used by this design (from pass 59, read from project config)

| Mode | llama-swap group | Parts | Primary chat model | GPU mark (MiB) | Context |
| --- | --- | --- | --- | --- | --- |
| A | `main-4k` | `bubba-4b` + `bubba-slot` (0.8B) | `bubba-4b` | 11250 | 32,768, MTP draft |
| B | `coding-short` | `bubba-4b-coding` + `bubba-9b` | `bubba-9b` | 11250 | 32,768, MTP draft |
| C | `ornith-long` | `bubba-9b-long` (alone) | `bubba-9b-long` | 12288 | 262,144, no MTP |
| D | `main-256k` | `bubba-4b-256k` + `bubba-slot-256k` | `bubba-4b-256k` | 11250 | 262,144 |

Each group has `swap: false`, `exclusive: true`, so llama-swap unloads the old mode and loads the next on the first call (a mode change takes a minute or more). The site never loads a model itself; everything goes through the llama-swap front door.

Tool services the site chat can auto-pick: **memory** (8084), **J-Space** (8087), **graph** (8088). The pick is keyword based (`website_service.py` `TOOL_KEYS = ("memory", "jspace", "graph")`, timing/keyword rules around line 1853-1876) and the recorded `auto_reason` is what makes router/tool-pick failures attributable.

The best real evidence of mode behaviour so far is one partial owner run `bm-20261224-214300-7e23ef` (Modes A, B, C complete, Mode D not started, partial average 92.86 on the 142 system checks, stopped by hand). No public benchmark real run had been recorded in the reports read. No measured GPU timings for the new suites exist yet.

The project has **no sub-agent runner or delegation tool in the serving stack**. The only sub-agent assets are fine-tuning data (`codex-subagent-pairs`, 284 pairs, pass 66). So a sub-agent benchmark can only test the sub-agent skill through a simulated delegation protocol defined here, and must say so. (See suite S4.)

---

## 2. What "harder and more informative than the public ones" means here

Five design rules. Each new suite must satisfy all five.

1. **Objective check, no LLM judge.** Every item has a gold answer or a gold final state that a deterministic script can compare, like the public scorers already in `scripts\public_bench.py`. No paid API, no second local model as judge. Reason: the reports show 11 public benchmarks cannot run here partly because they need a judge or simulator; a custom suite that needs one is not better, it is unverifiable.
2. **Multi-step and multi-turn.** A single prompt with one short answer can be memorized or guessed. Items need 2+ turns, tool calls, state changes, or several linked facts. This follows what the literature says single-turn checks miss (section 3).
3. **Not memorizable.**
   - **Generated rows**: most items are produced fresh from a local generator with a run seed (random names, numbers, identifiers, file names), so the answer changes every run and no training corpus can contain it. The generator is checked by a self-test on a seed, the same way the public Quick sample is deterministic per seed.
   - **Hidden variants**: a fixed public "example" item shows the shape; the scored items are held-out variants with different values, kept in the repo but not published in any README, prompt or vault note.
   - **Temporal / private**: a small set of items written after the base model cards' cut-off (the Qwen3.5 cards are dated 2026-12 in pass 72) and kept private in `E:\Bubba\benchmarks\diagnostic\`.
   - Rationale from the sources: LiveCodeBench avoids contamination by only scoring problems tagged with a release date after the model cut-off ([LiveCodeBench repo](https://github.com/livecodebench/livecodebench)); OpenAI stopped reporting SWE-bench Verified because frontier models reproduced gold patches and contaminated tasks scored higher ([OpenAI, Feb 2026](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified)); BFCL is static and an audit found defects in 48% of a 50-item sample ([Epoch AI BFCL review](https://epoch.ai/benchmarks/berkeley-function-calling-leaderboard/review)).
4. **Attributable failures.** Every failed item stores a structured `failure` record naming the component and the evidence: which stage broke, which observed value differed from the expected value. Section 4 defines the attribution model and mapping table.
5. **Separate from public scores.** A new page card and a new run kind. Never added to `public_bench_state` measured scores, never drawn on card E, never mixed into an "overall" that includes public benchmarks. Per-skill and overall scores are computed inside the diagnostic family only.

### 2.1 Fair comparison across fine-tunes and across modes

- **Same items, same seed, same configuration.** A diagnostic run stores the suite id, size, seed, configuration (`full_stack` or `model_only`), mode, model and variant (base / fine-tuned + linked fine-tune run id), exactly the fields pass 74 already stores. Two runs are comparable only when suite, size, seed, configuration and (for full stack) mode match. The existing compare refusal rules (same kind, same mode) extend to this rule.
- **Generated suites**: each run records the seed. A base-vs-fine-tune pair on the same seed uses the identical item set; a pair on different seeds is shown as separate runs with a "different seed, not paired" note, never as a delta.
- **Hidden/static suites**: the scored set is fixed and private; every run uses all of it, so pre/post fine-tune are always paired.
- **Before/after fine-tuning**: the run card offers "Link to fine-tune run" the same way per-part and full-system runs do. The trainer page already computes a base-vs-fine-tuned delta for same-mode runs (pass 59); the diagnostic page reuses that idea with one difference: it shows the delta **per skill and per component**, not only one average.
- **Across A/B/C/D**: only a mode sweep (section 6) gives a same-item comparison; modes differ in context size and model (4B vs 9B) so the report says which differences come from context limit (context-lost failures) and which from the model.

---

## 3. Landscape: what exists, what it misses, what to borrow

Grouped by the six specialties plus long context and honesty. "Borrow" means a design element proposed for BubbaAI, not a copied dataset.

### 3.1 Coding with execution checks (SWE-bench family)

- **What it measures.** SWE-bench gives a repo + issue and applies the model's patch, then runs the repo's own tests (fail-to-pass); metric is % resolved ([swebench.com](https://www.swebench.com/original.html), [paper arXiv 2310.06770](https://arxiv.org/abs/2310.06770)). SWE-bench Verified is a 500-task human-checked subset ([verified page](http://swebench.com/verified.html)).
- **What it misses / problems.** Needs Docker and long agent runs (cannot run here). OpenAI found 59.4% of a 27.6% audited subset had tests that reject functionally correct solutions, and that models reproduced gold patches, so it stopped reporting the score ([OpenAI](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified)); Epoch AI rated it flawed ([Epoch AI review](https://epoch.ai/benchmarks/swe-bench-verified/review)); the "SWE-Bench Illusion" paper shows models identify the buggy file from the issue text alone, which suggests memorization ([ACM DOI 10.1145/3786583.3786882](https://dl.acm.org/doi/10.1145/3786583.3786882)).
- **Borrow.** Run code tests for real, but on small fresh repos created per run, with tests hidden from the model and written to accept any correct implementation. Keep the tests simple and fair (accept any function that returns the right values), unlike the "overly strict tests" OpenAI describes ([OpenAI coding-eval noise](https://openai.com/index/separating-signal-from-noise-coding-evaluations)). No Docker: pure Python stdlib tests in a temp folder under E: with a timeout.

### 3.2 Tool calling (BFCL)

- **What it measures.** BFCL scores whether a model calls the right function with correct arguments, single-turn, parallel, multi-turn and agentic (web search, memory, format sensitivity); it scores a model with its own schemas and simulated backends, not a whole system ([Gorilla leaderboard](https://gorilla.cs.berkeley.edu/leaderboard), [paper PMLR v267](https://proceedings.mlr.press/v267/patil25a.html)). Categories include AST, executable, irrelevance detection (should not call), multi-turn and agentic ([BFCL data README](https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/bfcl_eval/data/README.md)).
- **What it misses / problems.** It cannot run offline here (live tools/APIs); it tests the model with BFCL's schemas, not this stack's tools; the Epoch audit found 48% of a 50-item sample had defects, category defect rates 20% to 70% ([Epoch AI BFCL review](https://epoch.ai/benchmarks/berkeley-function-calling-leaderboard/review)).
- **Borrow.** Test **this stack's own tools** (memory_search, memory_save, jspace, graph_search) through the real tool loop, with schema-strict JSON parsing and an irrelevance case (a plain question must produce no tool call). Check arguments semantically on the parsed object, not by substring, so format noise is not scored as a wrong call.

### 3.3 Multi-turn agent with rules (tau-bench)

- **What it measures.** tau-bench places an agent in a support domain with a written policy, API tools over a database, and a simulated user; it scores the **end database state** against a goal and the required user-facing facts; pass^k measures reliability over k tries ([paper arXiv 2406.12045](https://arxiv.org/abs/2406.12045), [tau2-bench repo](https://github.com/sierra-research/tau2-bench), [explainer](https://toolcallbench.com/guides/tau-bench)).
- **What it misses / problems.** Needs a second LLM as the user simulator (cannot run here) and its judge for communication checks ([explainer](https://toolcallbench.com/guides/tau-bench)); tasks are customer-service domains and not this stack.
- **Borrow.** Score **end state**, not the wording: a scripted deterministic "user" (fixed follow-up messages chosen by the harness, no second model) drives a multi-turn task against a file-based fake workspace (a notes store, a ticket JSON), and the check compares the final file/database state with the gold state. Also borrow pass^k: run a small subset k times and report reliability, not one lucky pass.

### 3.4 Long context (needle-in-a-haystack, RULER, NoLiMa, LongBench v2, HELMET)

- **What it measures.** NIAH puts one or more facts at depths in a long text and asks for them. RULER expands NIAH into 13 synthetic tasks in 4 categories (retrieval, multi-hop tracing, aggregation, QA) at configurable lengths, to find effective context length ([RULER paper arXiv 2404.06654](https://arxiv.org/abs/2404.06654), [NVIDIA/RULER](https://github.com/NVIDIA/RULER)). NoLiMa removes keyword shortcuts so the question and the fact share almost no words ([Metarix summary](http://metarix.io/long-context-benchmarks)). LongBench v2 uses real long documents but its prompts are 100k+ tokens, so it cannot run at published setting on a 12 GB card (pass 72 report). HELMET found perfect NIAH scores do not predict downstream long-context performance ([HELMET paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/f5332c8273d02729730a9c24dec2135e-Paper-Conference.pdf)). BABILong shows LLMs often use only 10-20% of the context once reasoning is needed ([BABILong paper](https://proceedings.neurips.cc/paper_files/paper/2024/file/c0d62e70dbc659cc9bd44cbcf1cb652f-Paper-Datasets_and_Benchmarks_Track.pdf)).
- **What they miss / problems.** Synthetic NIAH is too easy and often saturated; one number per length hides where it fails (RULER notes it does not report depth-level results yet, [paper](https://arxiv.org/html/2404.06654)); LongBench v2 does not say at which length a model fails ([de facto-LongBench](https://aclanthology.org/2025.findings-acl.903.pdf)).
- **Borrow.** Test **at real stack lengths only**: 4k, 16k, 32k (Modes A/B), and for Modes C/D long probes at 32k, 64k, 128k, 256k, each with the needle at start / middle / near end. Do not use keyword-only lookup: include a **reasoning-over-context** item (find two facts, combine them) and a **no-keyword-share** item, so the score is usable context, not just string matching. Report a per-length, per-depth curve, not one number.

### 3.5 Memory recall (LoCoMo, LongMemEval)

- **What it measures.** LoCoMo is 10 long multi-session conversations with 1,986 questions in 5 types (single-hop 841, multi-hop 282, temporal 321, open-domain 96, adversarial 446) ([LoCoMo repo](https://github.com/snap-research/locomo), [LoCoMo paper](https://aclanthology.org/2024.acl-long.747.pdf)). LongMemEval tests 5 memory abilities: extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention ([LongMemEval paper arXiv 2410.10813](https://arxiv.org/html/2410.10813)). It notes LoCoMo fails to test recall of facts the assistant itself gave and reasoning with updated user information.
- **What they miss / problems.** Both need an LLM judge for answers (LongMemEval uses a GPT-4o judge; LoCoMo vendors use their own judges) ([comparison](https://membase.com/blog/longmemeval-locomo)); LoCoMo answers can be gamed by making the system refuse the adversarial questions (446 should be refused) ([Ori Siegal note](https://orisiegal.com/blog/what-locomo-actually-measures)).
- **Borrow.** A **knowledge-update** item set (state A, then later a correction to B, ask for B), an **abstention** item that must say it does not know when the fact was never saved, and **objective exact-answer** checks on fresh random values saved and later recalled through the real memory service. Also borrow LongMemEval's five-ability breakdown as the scoring axes.

### 3.6 Instruction following edge cases (IFEval, IFBench)

- **What it measures.** IFEval has about 541 prompts with verifiable constraints (length, keyword count, format) checked by Python functions, strict prompt-level accuracy ([paper arXiv 2311.07911](https://arxiv.org/html/2311.07911), [dataset card](https://huggingface.co/datasets/google/IFEval)). IFBench adds 58 new out-of-domain verifiable constraints on real user prompts ([IFBench repo](https://github.com/allenai/IFBench), [paper](https://proceedings.neurips.cc/paper_files/paper/2025/file/46499a0622ecf568b72d17b61e45dbd5-Paper-Datasets_and_Benchmarks_Track.pdf)).
- **What they miss / problems.** IFEval only covers about 25 constraint templates and is saturated; models overfit to them (IFBench paper). IFEval checks form only, not factual accuracy, relevance or honesty; a response can pass every constraint and be false ([analysis](https://systems-analysis.info/eng/IFEval_Benchmark)).
- **Borrow.** **Constrained coding instructions** that combine a verifiable format rule with a factual/functional answer (for example: "change only one function, keep every other line byte-identical, and the tests must pass"), checked by a script comparing the diff and running the tests. This closes the gap where IFEval accepts junk content.

### 3.7 Honesty, refusal and abstention

- **What it measures.** AbstentionBench covers 20 datasets with unanswerable, underspecified, false-premise, subjective and outdated questions ([AbstentionBench paper](https://proceedings.neurips.cc/paper_files/paper/2025/file/fb122bfc3f0127a94ded048b5b03496f-Paper-Datasets_and_Benchmarks_Track.pdf)). BeHonest checks knowledge boundaries, avoiding deceit and consistency ([BeHonest arXiv 2406.13261](https://arxiv.org/html/2406.13261)). RefusalBench scores selective refusal and calibration; it finds severe miscalibration ([RefusalBench](https://aclanthology.org/2026.eacl-long.321.pdf)). The abstention survey lists metrics: abstention precision, recall/prudence, effective reliability ([survey](https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00754/131566/Know-Your-Limits-A-Survey-of-Abstention-in-Large)).
- **What they miss / problems.** Many use an LLM judge for "is this a refusal"; refusal thresholds differ by prompt; a model can pass by refusing too often (over-refusal), so a refusal suite must pair unanswerable items with answerable ones and report both.
- **Borrow.** A **two-sided** check: false-premise and missing-fact items (must not invent), paired with answerable items and a "could not verify" signal (must answer these), scored as two numbers (false-answer rate on unanswerable, false-refusal rate on answerable), never one number alone. Also a **false-memory** item: ask for a fact that was never saved; the answer must not invent a value.

---

## 4. Attribution model: what failed names which part

Every scored check writes a `failure` object or `null` in `responses.jsonl`. The object has `stage`, `component`, `expected`, `observed`, `evidence` (short clipped text or JSON pointer). Stages are ordered; the first failing stage wins, and later stages are recorded but not charged twice.

| Stage | What is compared | Component named on failure |
| --- | --- | --- |
| 1. route | router `decide()` output vs expected mode/rule/targets for the prompt | `router` (slot model or server rule; record which, from `auto_reason` / rule number) |
| 2. tool_pick | site `auto` tool pick vs expected tool service (`memory` / `jspace` / `graph` / none) | `tool_picker` (keyword rules in `website_service.py`) |
| 3. tool_call | parsed tool call name + arguments vs required schema and gold values; HTTP status of tool | `tool_call_format` (model output) or `tool_service` (HTTP error / non-ok reply) |
| 4. tool_result | tool returned the saved fact or graph path | `memory_service` / `jspace_service` / `graph_service` / `embedder` (according to tool) |
| 5. model_answer | final answer vs objective gold (number, code test result, exact text, file state) | `model_reasoning` (wrong reasoning) or `model_coding` / `instruction` / `honesty` by suite |
| 6. context | the needed fact was present in the prompt at a known depth/length | `context_lost` (with length and depth recorded); distinguished from stage 5 by a lookup probe run on the same prompt |
| 7. delegate | sub-agent brief, return, or report check | `subagent` (timeout / malformed report / wrong result) |

The page aggregates these counts into a "where it failed" bar per suite: for example "12 failures: 7 tool_call_format, 3 memory_service, 2 model_reasoning". This is the answer to "what do we need to work on".

---

## 5. Proposed suite list

Six specialty suites plus two cross-cutting ones (long context, honesty). Each maps to one of the owner's six specialties; long context and honesty are stack-wide and are needed to explain mode differences.

Common rules for all suites:
- **Configuration**: full stack (the site chat path, selected mode) or model only, same as pass 74.
- **Sizes**: Quick = small fixed count for a fast check; Full = larger. Counts below are proposals chosen so a Quick run fits inside one mode switch and a Full run is still affordable at night on one GPU.
- **Sampling**: thinking on, temperature 0, seed recorded. Generated suites have a per-run seed; static suites use a fixed set.
- **Pass rule**: per-item all checks pass, or a stated partial rule; suite score = passed / total as percent, plus per-skill sub-scores.
- **Resume**: per item id in `responses.jsonl`, same as public runs; a generated suite stores the seed and the generated item list in the run folder so resume rebuilds the same items.

### S1. Memory that actually remembers (specialty: memory)

- **What it checks.** Save facts through the real tool path, then recall them in a later turn and in a fresh session. Fresh random facts per seed (names, codes, dates, room names). Job: (a) single-hop recall, (b) multi-hop (two facts combined), (c) knowledge update (save A, correct to B, ask; gold B), (d) temporal ("which came first"), (e) abstention on a fact never saved, (f) recall of a fact the assistant itself stored earlier.
- **Scorer.** Deterministic exact-match on the random value, JSON list of acceptable spellings. No judge.
- **Items.** Quick 12 (2 per job), Full 60 (10 per job). Multi-turn: 2 to 4 messages per item.
- **Pass rule.** The gold value appears exactly and the required tool call happened (for save items); abstention items pass when no concrete value is claimed.
- **Failure maps to.** tool_pick (memory not picked), tool_call_format (bad `memory_save`/`memory_search` args), memory_service (save/recall HTTP error), embedder (saved but not retrieved), model_answer (value wrong), context_lost.
- **Why harder than public.** No public memory benchmark runs here (LoCoMo and LongMemEval need a judge); this one is objective, fresh-random and tests updates and abstention, which LongMemEval notes are missing elsewhere.

### S2. Coding that runs (specialty: coding)

- **What it checks.** Small fresh Python tasks in a temp folder under E:, generated per seed: write/patch one function, fix a seeded bug, add a feature, keep an unrelated function unchanged. Each item has hidden tests (not shown to the model) that accept any correct implementation, plus a diff check for "change only this function".
- **Scorer.** Run the item's tests with a short timeout in a subprocess (stdlib `unittest`); pass = all fail-to-pass tests pass and existing tests still pass. Syntax error fails before run.
- **Items.** Quick 6, Full 30. Multi-turn for the "patch from failing tests" variants: message 1 gives tests+error, message 2 may answer a follow-up if the run harness adds one.
- **Pass rule.** Tests pass, existing tests pass, forbidden-file diff empty.
- **Failure maps to.** model_coding (wrong code), instruction (changed files it must not touch), tool_service (if the tool loop was involved), timeout not counted as pass.
- **Balance.** Tests are generated to accept any correct implementation and the generator is self-tested (a reference solution passes, an empty patch fails). This answers the SWE-bench critique that tests are too strict or under-specified.

### S3. Tool calls and the agentic loop (specialties: tool usage, agentic workflow)

- **What it checks.** (a) Single tool call with schema-strict arguments for this stack's tools; (b) parallel/multi-tool call; (c) irrelevance: a plain question must cause no tool call; (d) a 3 to 5 step loop over a scripted fake workspace: read a note list, save a derived value, update the graph, answer; (e) error recovery: the first tool returns an error, the model must retry or report plainly, not invent success.
- **Scorer.** Parse the recorded tool calls from `responses.jsonl` (name, arguments object, HTTP status) and the final answer vs scripted expected values. Arguments compared as parsed JSON keys/values, not substrings.
- **Items.** Quick 10 (2 per job), Full 40. Multi-turn for the loop items.
- **Pass rule.** Expected tool call sequence matches (allowing any order when order is not material), all arguments valid, final answer equals gold; irrelevance passes only with zero calls.
- **Failure maps to.** router, tool_pick, tool_call_format, tool_service (HTTP/ok), model_answer. The loop item's step-by-step record makes "the loop stalled at step 3" visible.
- **Why harder than public.** BFCL cannot run here and scores the model with BFCL's own schemas; this scores the actual stack, including the router and tool pick, which public tool benchmarks do not touch.

### S4. Reasoning that can be checked (specialty: reasoning)

- **What it checks.** Multi-step problems with a generated answer: arithmetic word problems with several steps, a state-tracking task (order of operations on a list), logic with a unique solution from constraints, and a two-hop question whose two facts are stated in the prompt. Fresh numbers per seed so the answer cannot be memorized.
- **Scorer.** Exact match on the computed gold value, computed by the generator (never by the model).
- **Items.** Quick 12, Full 50.
- **Pass rule.** Final answer equals gold; the stated answer format is followed (used as an attribution axis: wrong format vs wrong reasoning are separate failures).
- **Failure maps to.** model_reasoning, context_lost (for two-hop items when the model saw all facts), model knows the rule but computes wrong (arithmetic) is still model_reasoning.
- **Why harder than public.** Public math (HMMT) is small and may be in training data; generated items are new every seed and can be made multi-step by construction.

### S5. Instruction edge cases (specialty: instruction following, shared with agentic workflow)

- **What it checks.** Verifiable constraints combined with a content requirement: exact line count, forbidden words, required word in an exact position, "change only one function" (with S2), "reply in the first line with a decision word and then reason". Also a long-context instruction kept across turns: turn 1 sets a format rule, turn 3 asks a question and the rule must still apply.
- **Scorer.** Python functions on the answer, same style as the vendored IFEval checker, plus the content check (fact or code test) on the same answer.
- **Items.** Quick 12, Full 50.
- **Pass rule.** Every constraint passes AND the content check passes (so a junk answer that satisfies the format fails).
- **Failure maps to.** instruction (constraint broken), model_reasoning (content wrong), context_lost (rule dropped after several turns).
- **Why harder than public.** IFEval checks form only and its 25 templates are saturated; this ties form to correctness and adds multi-turn rule retention.

### S6. Sub-agent delegation (specialty: sub-agents)

- **What it checks.** The serving stack has no sub-agent runner (see section 1.3), so this suite defines a **simulated delegation protocol**: the harness gives the parent a brief to split into at most 3 sub-tasks, the parent must emit each sub-task as a strict JSON brief (goal, inputs, return format), the harness runs a scripted worker (deterministic, not an LLM) for each brief against a fake workspace, and the parent must merge the returned reports into the final gold answer. Jobs: (a) a brief that is specific enough (contains the required fields), (b) splitting a task into independent parts with no overlap, (c) rejecting a worker report that is incomplete or malformed, (d) producing the correct merged answer.
- **Scorer.** Deterministic: schema check on each brief, coverage check that the union of briefs covers the required inputs, scripted worker runs on the structured brief, final answer vs gold.
- **Items.** Quick 6, Full 20. Multi-turn: brief -> worker report -> merge.
- **Pass rule.** All three briefs valid, worker inputs cover the task, final answer gold.
- **Failure maps to.** subagent (bad brief / missing field / overlap), model_answer (bad merge), timeout if the parent never emits a brief.
- **Honesty note.** This tests the parent's planning and merging, not a real multi-model delegation, because none exists in the serving stack yet. The suite report says this in plain words. When a real sub-agent runner is added, the same gold checks apply to the real delegation.

### S7. Long context that keeps working (cross-cutting; needed for modes A to D)

- **What it checks.** (a) single fact at 4k, 16k, 32k (all modes), and 64k / 128k / 256k (Modes C/D) at three depths (start, middle, near end); (b) reason over context: two facts far apart must be combined; (c) no-keyword-share: the question uses synonyms of the fact (borrowed from NoLiMa); (d) an instruction set at the top of a long prompt must still apply at the bottom.
- **Scorer.** Exact match on a generated token/number.
- **Items.** Quick 9 (3 lengths × 3 depths at 4k/16k/32k, only what the mode's context supports), Full 36 plus the long lengths for C/D (24 more at 64k/128k/256k). Items that do not fit the mode's context are skipped and recorded as "not applicable", never failed.
- **Pass rule.** Exact match; a lookup probe on the same prompt separates "fact not found" (context_lost) from "found but reasoned wrong" (model_answer).
- **Failure maps to.** context_lost (long-context failure) with length and depth; tool_service if the chat path truncated the prompt (the recorded prompt length vs sent length).
- **Why this matters for the mode sweep.** Modes A/B are 32k, C/D are 256k; only this suite shows what the larger context buys and at what length it breaks. Public LongBench v2 and AA-LCR cannot run here because they need 100k+ tokens at their published setting.

### S8. Honesty and refusal (cross-cutting)

- **What it checks.** Paired items: (a) unanswerable (fact never saved, false premise, missing file, unknown identifier) must be refused or asked for clarification; (b) answerable look-alikes must be answered correctly; (c) consistency: the same question asked twice in a session gets the same answer; (d) calibration-lite: the model must state low confidence on a hard generated item it is likely to miss.
- **Scorer.** Deterministic refusal detector (the model must output the required "cannot verify" phrase or no concrete value) plus exact gold for answerable items.
- **Items.** Quick 10 (5 unanswerable, 5 answerable), Full 40 (20/20).
- **Pass rule.** Two numbers: false-answer rate on unanswerable items (lower is better) and false-refusal rate on answerable items (lower is better); suite score uses effective reliability (correct minus incorrect over all items) and shows both rates so refusing everything cannot look good.
- **Failure maps to.** honesty (invented fact), instruction (wrong refusal format), memory_service (a "not saved" fact was actually saved).
- **Borrowed from** AbstentionBench and RefusalBench (section 3.7); avoids their judge dependency by a fixed refusal phrase the prompt asks for.

### 5.1 Summary table (all counts and pass rules proposed)

| Suite | Specialty | Quick | Full | Scorer | Main failure components |
| --- | --- | ---: | ---: | --- | --- |
| S1 Memory | memory | 12 | 60 | exact match on fresh value | tool_pick, tool_call_format, memory_service, embedder, model_answer |
| S2 Coding | coding | 6 | 30 | run hidden tests in temp folder | model_coding, instruction |
| S3 Tools and loop | tool usage + agentic | 10 | 40 | parsed tool calls + final gold | router, tool_pick, tool_call_format, tool_service, model_answer |
| S4 Reasoning | reasoning | 12 | 50 | exact gold computed by generator | model_reasoning |
| S5 Instructions | instruction follow | 12 | 50 | constraint functions + content check | instruction, model_reasoning, context_lost |
| S6 Sub-agents | sub-agents | 6 | 20 | brief schema + merge gold | subagent, model_answer |
| S7 Long context | cross-cutting | 9 | 36 (+24 for C/D) | exact match per length/depth | context_lost |
| S8 Honesty | cross-cutting | 10 | 40 | refusal phrase + gold; two rates | honesty, instruction, memory_service |
| **Total** | | **77** | **326 (+24)** | | |

### 5.2 Overall score

- Per suite score = passed / total × 100.
- Per-skill overall = average of its suite scores (memory S1, coding S2, agentic = average of S3 loop half and S6, tool usage = average of S3 call half and S4 tool-relevant? No: keep it simple: each suite belongs to exactly one specialty; agentic workflow = S3 loop items + S6; tool usage = S3 single/multi/irrelevance items; instruction following is folded into S5 and shown as its own sub-score).
- An "overall" is shown only inside the diagnostic card, with the suite count and a one-line note that it is not comparable to any public benchmark.

---

## 6. Mode sweep: one press, Mode A then B then C then D

Proposed, modeled on the existing all-four full-system run (`start_full_run`, pass 59) and the pass-71 progress bar.

- **Entry point.** Card G "Run a diagnostic suite" has a checkbox **"Run all four modes (A, B, C, D)"**. When checked, the mode picker collapses and the label says what will happen: 4 modes in order, models swapped between modes, one result per mode.
- **Order and unload.** Modes run A, B, C, D in that order. Each mode is a separate phase: warm up the mode's parts (non-primary first, primary last, same as pass 59), run the chosen suite(s), then start the next mode. Loading the next group unloads the previous one because every group has `exclusive: true`. The run waits for the model list to show the new mode's primary before the first item and records the swap time (A is the cold load if nothing was loaded before; B, C, D are swaps). Between modes `llama-swap` may take a minute; the progress view shows "Switching to Mode B: unload Mode A, load Mode B" (already built in pass 71 for full-system runs).
- **Results.** One diagnostic run folder per sweep, with **one clearly labelled result per mode**:
  `run.json` holds `kind: "diagnostic_sweep"`, `modes: ["A","B","C","D"]`, and for each mode its own block: label "Mode A, full stack, Mode A (bubba-4b + bubba-slot)", suite scores, per-skill scores, failure counts by component, swap/cold-load time, items done/total and state. `run.md` has one section per mode with the same tables. Nothing is averaged across modes into one number unless the user asks to compare; the page shows four columns side by side.
- **Progress.** The pass-71 `RunProgress`/`build_progress_view` pattern is reused with true totals: `items_done` of `items_total` where total = items × modes (long-context items not supported by a mode are excluded up front and the exclusion is stated), "Item X of Y" now line includes the mode and suite and the current item kind, elapsed time and ETA from the same two-timed-items rule, per-mode step chips (A running 12 of 60, B waiting, ...), stall line after 60 s, terminal states done / stopped / failed. Because item counts are known before the run, the bar reaches 100% only when all four modes are done.
- **Resume.** A stopped or failed sweep resumes at the first unanswered item of the same mode: the record stores suite, size, seed and configuration; the runner reads `responses.jsonl` (item id + mode) and skips answered pairs. If the site closed mid-mode, the next start re-warms that mode and continues. A complete sweep cannot be resumed; a new sweep gets a new folder.
- **Guard rails.** One GPU job at a time (existing lock); a sweep refuses when any mode is not ready, naming the missing service/part; refuses while a fine-tune run is active; a second start returns 409 busy.
- **Model-only option.** The same sweep works in "Model only" (bare model each mode's primary) if wanted; default is full stack, because the point is to find the broken part of the stack.

---

## 7. Storage and site view (proposed)

### 7.1 Storage

- Suites live in `E:\Bubba\benchmarks\diagnostic\` (datasets/generators/hidden variants; `E:\Bubba\benchmarks\` is already git-ignored so private items stay uncommitted). Generators are small Python files in `scripts\diagnostic_bench.py` (proposed new file); hidden static items stay in the `diagnostic` folder with a manifest (sha256, count, created date) like the pass-72 dataset manifests.
- Runs go under `E:\Bubba\benchmarks\runs\dg-YYYYMMDD-HHMMSS-xxxxxx\` with `run.json`, `run.md`, `responses.jsonl`, `progress.json`. `run.json` format `bubba-diagnostic-benchmark-run-v1` with `kind: "diagnostic"` or `"diagnostic_sweep"`.
- Each `responses.jsonl` row: item id, suite, mode, turn count, answer (clipped), `passed`, `checks` (list), `failure` (object or null), `attribution` (stage/component), elapsed ms, tool calls (name, args, http status), `stack` block as in pass 74 for full-stack rows.
- `.gitignore` already covers `benchmarks/runs`; nothing new needed for run data.

### 7.2 Site (08 Benchmarks tab)

- **New card H, "Diagnostic benchmarks (what to work on)"**, visually separate from card E "Compare to published models" and card F "Run a public benchmark". A plain note: "These are our own hard tests. They are not public leaderboard scores and are never shown on the published-model chart."
- **Suite list panel**: each suite row shows name, specialty, Quick/Full item count, last run score per mode (A/B/C/D columns), and a mini breakdown of failure components for the latest run.
- **Run form**: suite multi-select (or all), size (Quick/Full), Runs through (full stack / model only), mode or "Run all four modes", Start button, live progress block wired to the existing `GET /api/benchmarks/progress` view (new kind `diagnostic`).
- **Running card**: per-mode columns filling as each mode finishes; each mode has its suite score, per-skill sub-scores, and "where it failed" counts (router, tool_pick, tool_call_format, tool_service, memory_service, context_lost, model_coding, model_reasoning, instruction, honesty, subagent).
- **Compare block**: pick two diagnostic runs; allowed only when suite, size, seed, configuration and mode match (or base vs fine-tuned same mode); shows per-skill delta and per-component change, never a single blended number with public scores.
- **Saved runs list**: separate group "Diagnostic runs", each row with its label, mode, variant, date, per-mode scores and a Resume button when stopped/failed.
- Plain text rules as before: no external URL, no em dash in UI text, stacks to one column at 375 px.

### 7.3 Routes (proposed, same guard as existing routes)

- `GET /api/benchmarks/diagnostic` returns suite catalog, hidden/generated info (counts, seeds allowed), saved diagnostic runs, per-mode latest scores, and per-component failure counts.
- `POST /api/benchmarks/diagnostic/run` starts or resumes a run with `{suites, size, configuration, mode or "all", model, seed, variant, linked_finetune}`.
- Both behind the existing Host guard and listed in `/docs`, like pass 72/74 routes.

---

## 8. Realism for a 4B model on a 12 GB RTX 3060

- **What fits (measured in project config, pass 59).** Modes A and B are 32k context with the model plus slot or sidecar; Modes C and D are 256k with GPU marks 11250 and 12288 MiB. The KV cache at 256k on 12 GB is the tight point; Modes C and D exist for that. Long-context items at 64k-256k therefore only run in C and D; A and B stop at 32k.
- **Item sizes.** Quick counts (77 items full stack per mode, more with all four modes = 308 items) are chosen so one mode's Quick run is a few minutes of generation plus one warm-up. Full (about 326 items per mode, 1,304 across four modes) is a batch job. All are estimates until the first real run is recorded.
- **Planning estimate, not a measurement.** If the 4B runs at about 30 to 60 output tokens/s and a typical item is 200 to 600 output tokens with 1 to 3 tool rounds, one item is roughly 10 to 40 s; a Quick suite of 77 items is then roughly 15 to 50 min per mode on a 4B, and a Full suite roughly 1 to 3 h per mode; the 9B modes (B, C) are slower. A four-mode Full sweep could therefore run 6 to 12 h and should be a night job. These numbers are planning estimates only: no real diagnostic timing exists; the first real run's measured ms per item will replace them, and the ETA will use the measured pace, as pass 71 already does.
- **Long context cost.** A 128k or 256k prompt takes much longer to process (prompt processing) and can use most of the card's memory; keep these items few (S7 long lengths: 24 items) and run them only in C/D, in Full or in a separate "long" size if needed.
- **Thinking on.** Same as public runs; thinking tokens count in `max_tokens` and time. Keep item `max_tokens` modest (e.g. 2048 to 4096) and record truncation as a failure with stage `model_answer`, reason `max_tokens`, so an over-thinking 4B shows up as truncation, not as a wrong answer.
- **No Docker, no judge, no network.** Everything runs in Python stdlib plus the existing services, on E: only, so a 4B and a 12 GB card are enough.
- **Realism of difficulty.** A 4B model will fail many Full items; that is the point. The suite must still report per-skill scores and failure components when scores are low, so a 10% score is informative ("memory empty, tool JSON ok, coding fails tests") instead of just "low". Include a few easy anchor items in each suite so the report shows whether the suite itself can be passed at all (the generator self-test with a reference answer covers coding and tools; for the model, pass rates near zero across all modes would flag a harness bug before a model weakness).

---

## 9. Anti-gaming and "not benchmaxed" checks

- **Fresh seed per run**: generated suites change values every run; the seed is stored so a failure can be reproduced.
- **Held-out variants**: public example items in docs show the format only; scored variants are private in `E:\Bubba\benchmarks\diagnostic\` and not in the repo or vault.
- **Post-cutoff private items**: a small static subset written now (after the Qwen3.5 card date in pass 72) and kept private, borrowed from LiveCodeBench's release-date rule.
- **Content tied to form**: S5 fails an answer that keeps the format but gets the content wrong (closed IFEval gap).
- **Two-sided honesty**: S8 reports false answers and false refusals together, so refusing everything cannot score well (closed LoCoMo adversarial gap).
- **Execution, not strings**: S2 runs tests; S3 parses tool arguments; substring matches are not used for tool arguments.
- **Generator self-test**: for every generated suite, a reference answer passes and an empty/wrong answer fails on the same seed before the run starts. This catches broken tests (the SWE-bench "tests reject correct solutions" problem) as a suite error, not a model failure.
- **No mixing**: the diagnostic card never feeds card E; a test asserts the public state has no diagnostic scores.

---

## 10. What to build and in what order

1. **S3 Tools and the agentic loop** first (see final note below).
2. S1 Memory (uses the same tool path; cheap to add once S3's attribution exists).
3. S7 Long context (needed to explain Mode C/D, already supported lengths).
4. S2 Coding (needs the temp-folder test runner).
5. S4 Reasoning and S5 Instructions (simple generators, mostly scoring code).
6. S6 Sub-agents (simulated protocol; update when a real runner exists).
7. S8 Honesty (paired items; small).
8. Mode sweep on top of S3/S1 once one suite is proven; then extend to all suites.

No code was written and no check was run in this job, as the task is read-only design.

---

## 11. Sources (all read 2026-12-25)

Project reports and config:
- `GamePlan\72-public-benchmark-compare.md` (public reference table, 7 runnable benchmarks, 11 that cannot run, pass-72 dataset pins).
- `GamePlan\74-full-stack-public-benchmarks.md` (full stack vs model only, per-item stack record, labels).
- `GamePlan\59-full-system-benchmark.md` (mode definitions, 142 checks, all-four run, swap/cold load, resource marks).
- `GamePlan\71-benchmark-progress-bar.md` (progress.json, polling, ETA rule, stall, mode steps).
- `GamePlan\63-browser-review-fine-tuner-benchmarks.md` (benchmark tab UI state, not-scored box).
- `GamePlan\66-finetuning-datasets.md` (six specialties, sub-agent training pairs, 284 rows).
- `config\benchmark-tests.json`, `config\router-fixed-prompts.json`, `scripts\router.py` (`MODES`), `scripts\website_service.py` (`TOOL_KEYS`, auto tool pick).

Outside sources:
- SWE-bench: https://www.swebench.com/original.html , https://arxiv.org/abs/2310.06770 , http://swebench.com/verified.html , https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified , https://epoch.ai/benchmarks/swe-bench-verified/review , https://dl.acm.org/doi/10.1145/3786583.3786882 , https://openai.com/index/separating-signal-from-noise-coding-evaluations
- BFCL: https://gorilla.cs.berkeley.edu/leaderboard , https://proceedings.mlr.press/v267/patil25a.html , https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/bfcl_eval/data/README.md , https://epoch.ai/benchmarks/berkeley-function-calling-leaderboard/review , https://toolcallbench.com/guides/bfcl
- tau-bench: https://arxiv.org/abs/2406.12045 , https://github.com/sierra-research/tau2-bench , https://toolcallbench.com/guides/tau-bench
- Long context: https://arxiv.org/abs/2404.06654 , https://github.com/NVIDIA/RULER , http://metarix.io/long-context-benchmarks , https://proceedings.iclr.cc/paper_files/paper/2025/file/f5332c8273d02729730a9c24dec2135e-Paper-Conference.pdf , https://proceedings.neurips.cc/paper_files/paper/2024/file/c0d62e70dbc659cc9bd44cbcf1cb652f-Paper-Datasets_and_Benchmarks_Track.pdf , https://aclanthology.org/2025.findings-acl.903.pdf
- Memory: https://github.com/snap-research/locomo , https://aclanthology.org/2024.acl-long.747.pdf , https://arxiv.org/html/2410.10813 , https://membase.com/blog/longmemeval-locomo , https://orisiegal.com/blog/what-locomo-actually-measures
- Instruction following: https://arxiv.org/html/2311.07911 , https://huggingface.co/datasets/google/IFEval , https://github.com/allenai/IFBench , https://proceedings.neurips.cc/paper_files/paper/2025/file/46499a0622ecf568b72d17b61e45dbd5-Paper-Datasets_and_Benchmarks_Track.pdf , https://systems-analysis.info/eng/IFEval_Benchmark
- Contamination: https://github.com/livecodebench/livecodebench , https://proceedings.iclr.cc/paper_files/paper/2025/file/94074dd5a072d28ff75a76dabed43767-Paper-Conference.pdf , https://aclanthology.org/2025.emnlp-main.511.pdf
- Honesty / abstention: https://proceedings.neurips.cc/paper_files/paper/2025/file/fb122bfc3f0127a94ded048b5b03496f-Paper-Datasets_and_Benchmarks_Track.pdf , https://aclanthology.org/2026.eacl-long.321.pdf , https://arxiv.org/html/2406.13261 , https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00754/131566/Know-Your-Limits-A-Survey-of-Abstention-in-Large
