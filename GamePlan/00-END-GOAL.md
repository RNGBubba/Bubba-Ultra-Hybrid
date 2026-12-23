# 00 — END GOAL (draft 4)

Status: **draft 4** (2026-12-17). This file changes after each audit and research pass.
It says what "finished" looks like for the whole rebuild. Every item is a result a reader can check.
The path to it is in [[01-gameplan]]. Names are in [[02-names]]. Writing rules: [[VaultTeaching]] is a HARD rule for every doc.
Draft 4 records mrbubba's decision: the build is new. Old section C (old project restored) is removed; the other section letters stay as in draft 3.

## Words used in this file

Plain meanings. More words are in [[01-gameplan]] §1 "Words used in this plan".

| Word | Plain meaning |
| --- | --- |
| Server | A local program on `127.0.0.1` (this PC only) that offers the models and tools. |
| Health check | A small test request that shows a server is up and ready (for example the `/health` address). |
| VRAM / RAM | VRAM = memory on the graphics card (GPU). RAM = main computer memory. |
| Delta | The change in an amount between two readings (for example, VRAM delta = VRAM after minus VRAM before). |
| CUDA | NVIDIA's software layer that lets programs use the GPU. |
| tok/s | Tokens per second = output speed. A token is a small piece of text (about 3/4 of a word). |
| Context, k | All the text a model can see at one time. 4k = 4,000 tokens; 256k = 256,000 tokens. |
| KV cache, fp16, q8_0 | The memory a model keeps for the text it has read. fp16 = 16-bit storage (normal precision). `q8_0` = 8-bit storage for that cache (about half the size of fp16, slightly less exact). |
| Drafter | A small model that guesses tokens ahead. The main model checks the guesses in one pass. |
| Router | A small model or rule that reads a request and picks the path or the tool. |
| Tool call (function call) | The model asks the server to run a function (for example "search memory") and gets the result back. |
| MCP (stdio MCP) | Model Context Protocol: a standard way to give a model tools as small server programs. Stdio MCP = a small tool program the server starts and talks to through its input/output pipes (experimental in llama.cpp). |
| GGUF, llama.cpp, llama-server | GGUF = one-file model format. llama.cpp = the program that runs GGUF files on the GPU. llama-server = its local server. |
| Quant | A model file stored at lower precision to use less memory. Q4_K_M is about 4 bits per weight, medium quality. Q8_0 is 8 bits per weight, more exact. |
| Tokenizer | The part that splits text into tokens. Two models with the same tokenizer split text the same way. |
| XML | A text format with tags like `<tag>...</tag>`. Here: tool calls printed as tagged text instead of the normal tool-call format. |
| Prefill | A request that gives the start of the assistant reply and asks the model to continue it. |
| Stack overflow | A crash when a program runs out of its small working memory (the stack), for example when a long prompt makes the tokenizer call itself too many times. |
| Thinking mode | The model writes its reasoning steps (a "thinking block") before the answer. Some bugs touch this block. |
| Prompt cache | Saved prompt state reused between requests to save work. |
| MTP | Multi-token prediction: a built-in head inside a model that guesses several tokens ahead. |
| MoE | Mixture of experts: many expert blocks exist, only a few run per token. |
| Embedding model / reranker | An embedding model turns text into number lists so similar text can be found. A reranker re-orders the found text by relevance. |
| Memory | The add-on memory system: six linked tiers, a unified graph and Graph RAG, run as a local service with tools. |
| J-Space | The add-on workspace service where the model writes steps and scratch reasoning and can reuse them. |
| Graph, Graph RAG | A knowledge graph is a set of notes (nodes) linked by edges. Graph RAG = search that follows those links to gather context for the model. |
| Ornith | The upstream model name for Bubba 9B (Ornith-1.5-9B). |
| Old archive | One file that holds the old project packed together. It is not used (the build is new). |
| WikiLinks | Obsidian links written as `[[Note name]]` that connect notes into a knowledge graph. |

## How to read a check

Each item has a "Proof" line. A box is ticked only when the proof file exists and a reader can repeat the check.
No proof, no tick. Estimates do not count as proof.
Rules for the build: the build is new and the old archive is not used; all folders come from `config\paths.json` and the default layout keeps everything inside the project folder.

## A. The system works end to end

- [ ] **A1. One server on this PC.** A local server listens on `127.0.0.1` and serves the models and the tool services.
  - Proof: start command in the project start guide, health check reply, log line that shows the address, clean stop.
- [ ] **A2. Main brain loaded.** Bubba 4B runs with CUDA on the RTX 3060. Chat, thinking mode, one tool call and one image question each succeed.
  - Proof: transcript lines + server log with the model name and build date.
- [ ] **A3. Drafter slot model loaded and routing.** The drafter slot model (Bubba 0.8B by default) loads next to Bubba 4B and routes requests by the rule set. It drafts tokens ahead when the Phase 3 test shows a gain; if it does not, drafting is turned off, that is recorded, and the slot model stays as router only.
  - Proof: the config file with `drafter.model`; router picks checked on a fixed prompt list; measured speed with drafting off and on, or the recorded reason drafting is off.
- [ ] **A4. Drafter slot is interchangeable.** One setting, `drafter.model`, in one config file picks Bubba 0.8B, Bubba 2B or another small model with a matching tokenizer. Changing it needs no other edit: the load script, server flags, router rule and tests read the slot from that one setting.
  - Proof: the same drafter test run with Bubba 0.8B and with Bubba 2B, showing both pass or which fails and why; config diff shows only `drafter.model` changed; VRAM recorded for each (Bubba 0.8B: Q4 file 0.533 GB, 1.4 GB at 4k estimate; Bubba 2B: Q4 file 1.28 GB, 2.2 GB at 4k estimate).
- [ ] **A5. Ornith swap-in.** One command or route unloads the drafter slot model (or the 4B) and loads Bubba 9B (Ornith-1.5-9B). It answers a hard coding task. A second command or route swaps back.
  - Proof: before/after VRAM readings, swap time, the coding task result, and the return to Bubba 4B.
- [ ] **A6. Card-full fallback.** When the card is full, the system frees memory in the order written in [[01-gameplan]] §4.5 and the request still gets an answer on Bubba 4B, or a clear "busy" reply.
  - Proof: a test that fills the card on purpose (for example by starting a second model load or reserving VRAM), a log that shows which fallback steps ran and in what order, and the final answer or the "busy" reply with its reason.
- [ ] **A7. Files stay in the project folders.** During all tests, no model file, data file, log or temp file leaves the folders set in `config\paths.json`.
  - Proof: settings list of paths + check of the folders the system writes to.

## B. The add-on systems work over the server (no extra weights)

- [ ] **B1. Memory.** The six linked tiers plus the unified graph and Graph RAG are running as a local service with tools. The memory models use Bubba Embed 0.6B (Qwen3-Embedding-0.6B) and Bubba Rerank 0.6B (Qwen3-Reranker-0.6B). Bubba 4B can save a fact and recall it in a new session.
  - Proof: end-to-end transcript (store -> new session -> ask -> model calls search tool -> right answer) + VRAM delta of the memory models recorded.
- [ ] **B2. J-Space.** J-Space runs as a tool service. Bubba 4B can open a workspace, write steps and reuse them in a task. The workspace is saved in the J-Space folder from `config/paths.json`.
  - Proof: a multi-step task transcript + the saved file path + the way tools were attached (client-side tool, stdio MCP or system prompt; see [[01-gameplan]] §5).
- [ ] **B3. Graph.** The knowledge graph runs as a local service with tools. A two-hop question is answered with the linked path shown.
  - Proof: add three linked notes, ask the two-hop question, show the answer and its path.
- [ ] **B4. No hidden weights.** Memory, J-Space and graph add no model weights beyond the small models listed in [[01-gameplan]] §3 (Bubba Embed 0.6B and Bubba Rerank 0.6B count as listed).
  - Proof: list of loaded models and their VRAM before and after starting each service.
- [ ] **B5. Embedding recall test passes before any tuning.** Before any tuning of the memory system, a fixed set of planted facts (for example 5 facts) is stored; a search returns the right fact in the top results and Bubba 4B answers correctly in a new session.
  - Proof: test log with the planted facts, the search rank or top results, the answers, the embedding and reranker model names, and the VRAM delta at 4k (total under 11.0 GB).
- [ ] **B6. Website.** The trainer website (new build) runs on `127.0.0.1` and shows the model state. Its files stay inside the folders from `config\paths.json`.
  - Proof: the page opens; an API call returns the model state; a file path list shows all files inside the project folders.

## D. Speed, memory and fit are measured, not guessed

- [ ] **D1. Main brain speed.** Real numbers are recorded for Bubba 4B at 4k, 32k, 128k and 256k context (k = 1,000 tokens).
  - Proof: `benchmarks.md` rows with speed, VRAM, quant, KV type, build, date.
- [ ] **D2. Speed floor met where the plan says.** Bubba 4B gives at least 50 tokens per second (tok/s) at 4k and 32k.
  - If a measured number is under 50 tok/s, the plan is changed or the shortfall is written down with the reason.
  - Proof: measured rows in `benchmarks.md`.
- [ ] **D3. 256k mode.** Bubba 4B runs at 256k context with `q8_0` KV cache and stays within 11.0 GB usable VRAM.
  - Proof: measured VRAM and speed row.
- [ ] **D4. Drafter gain.** Measured speed with drafting on (separate draft model and/or MTP head) is higher than with drafting off, at 4k and 32k. If it is not, drafting is turned off and that is recorded; the slot model stays as router only.
  - Proof: two measured rows per context (whole request time and tok/s), with the draft option named.
- [ ] **D5. Ornith numbers.** Real numbers are recorded for Bubba 9B at 4k, 32k, 128k, and 256k with `q8_0` KV (pass or fail), with and without its MTP option.
  - Proof: measured rows in `benchmarks.md`.
- [ ] **D6. 200–300 tok/s at 256k.** This is a stretch goal. No report estimates it on this card. It is recorded as met or not met with the real number.
  - Proof: the 256k row shows the measured number.
- [ ] **D7. RAM and disk limits respected.** RAM use stays within the 60% limit (19.2 GB of 32 GB) in tests. Model files and data stay inside the folders from `config\paths.json`.
  - Proof: RAM readings in the test log + file path list.
- [ ] **D8. 128k and 256k speed test.** Real measured output tok/s and VRAM are recorded for Bubba 4B at 128k and 256k with `q8_0` KV (text only), with and without the MTP draft option. The third-party RTX 3060 llama-bench figure at 128k (about 32.7 tok/s, q4_0 KV, experimental) is outside data, not our measurement. No 256k speed figure exists on a 12 GB card. The result is recorded against the open 50 tok/s floor question.
  - Proof: rows in `benchmarks.md` with date, build, quant, KV type, context, plain vs MTP, tok/s and VRAM.
- [ ] **D9. llama.cpp bug pre-flight.** The chosen llama.cpp build version and date are recorded. Each known Qwen3.5 problem is checked with that build and shown pass or fail with the workaround used: tool call inside the thinking block (#20614), XML tool calls with thinking on (#20837), thinking-mode prefill error (#20861), thinking toggle ignored (#20182), 2B thinking by default (#20833), long-text tokenizer stack overflow (#21919), GGUF load failure (#24737, fixed by PR #25024), `tool_choice=required` with prompt cache (#32348). A long prompt at 256k is tested (#21919). Ornith build check is recorded (no Ornith bug found in research).
  - Proof: a `llama-cpp-preflight` note in the vault with build version, issue links, pass/fail and workarounds, plus the server log line that shows the build.

## E. Documentation and rules

- [ ] **E1. Teaching docs.** Every doc explains its words for a reader with zero knowledge. Every technical word used in a doc has a plain meaning in that doc, or in the glossary in [[01-gameplan]] §1, which the doc links to.
  - Proof: a reader checklist note in the vault: pick 10 technical words from one doc and record where each is explained (same doc or linked glossary). All 10 found.
- [ ] **E2. Vault updated every pass.** The `vault` folder (from `config\paths.json`) is updated after every work pass, with what changed, why, what was tested and the real results. Failed experiments are kept.
  - Proof: dated log notes in the vault, one per pass.
- [ ] **E3. Links.** Every doc in `GamePlan/` has at least one `[[WikiLink]]` to another project doc. By the finish, every link target exists as a file or note. (In draft passes, `[[benchmarks]]` is a planned file that is created in Phase 2.)
  - Proof: a link check table in the vault (file -> links -> target exists or planned with its phase) with every target marked found or planned.
- [ ] **E4. Accuracy.** Every number is either measured (with date, build, config) or marked estimate with its source file. Numbers from mrbubba are marked "mrbubba machine fact". No invented code, numbers or results. Missing numbers say "no estimate".
  - Proof: a sample check of 20 numbers across the GamePlan docs, listed in the vault, each with its source or label.
- [ ] **E5. README size.** `GamePlan/README.md` stays 50–80 lines with six `##` sections and shows the current loop state. The owner's standing rule is "about 70 lines"; 50–80 is the accepted band around that target (final in fix passes 13 and 14), not a loosened rule.
  - Proof: the line count (for example `wc -l`) recorded in the vault, and the loop line names the current state.
- [ ] **E6. Workspace and vault start.** The backup folder from `config\paths.json` exists. The `vault` folder has a new start-note stub and an index note that links the notes.
  - Proof: the folder list of the backup and vault folders from `config\paths.json`, and the index note with its links.
- [ ] **E7. Backups.** Before a plan file, config file or vault note is edited, a dated backup copy exists in the backup folder from `config\paths.json`. A restore from a backup is tested once and recorded.
  - Proof: dated backup copies in the backup folder from `config\paths.json`, and the test log of the restore with the date and result.

## F. Publishing

- [ ] **F1. Names follow the rule.** The main model is "Bubba 4B". MoE models show total then active ("Bubba 7B A1B MoE"). The system name is **Bubba 4B Ultra Hybrid** (mrbubba's choice, 2026-12-17).
  - Proof: the name table in [[02-names]] matches the docs.
- [ ] **F2. Licence papers.** Each renamed model has the original notice, the licence text and a statement that changes were made. No upstream brand (Qwen, Gemma, Ornith, Granite, Falcon, etc.) is used as our name.
  - Proof: NOTICE and licence files in the release folder.
- [ ] **F3. A new reader can start it.** A reader with only the project start guide (the root project README, not this GamePlan folder README) can do all 6 steps: (1) start the server; (2) health check returns OK; (3) load Bubba 4B; (4) ask one chat question and get a reply; (5) run one memory recall check; (6) stop cleanly.
  - Proof: a fresh-start test log with all 6 steps and the reader's notes.

## Definition of finished

The rebuild is finished when all boxes in A, B, D, E and F are ticked, each with its proof. (Old section C was removed in draft 4: the build is new and the old archive is not used.)
Until then this file stays "draft". Open decisions for mrbubba that can change these items are listed in [[01-gameplan]] §10.
