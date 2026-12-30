# Words List

This is the plain-word list for the BubbaAI build. It lives in `90 Reference\Terms\`. Every technical word used in a vault note has a plain meaning here or in one of the four domain glossaries below. If a word is missing, add it to the right domain glossary and link it from the note that uses it. See [[Vault Rules - HARD]] for the first-use term rule.

Sources: `<project folder>\GamePlan\01-gameplan.md` §1, `<project folder>\VaultTeaching.md` and the Phase 0 notes. Numbers marked "estimate" are worked out from reports, not measured on this PC.

## Domain glossaries (vault batch 2)

This hub keeps the full older term table below. Terms added or sharpened in batch 2 live in the four domain pages:

| Domain page | Covers |
| --- | --- |
| [[Words - Models and Engine]] | Training Python, data folder, port block, launchers, fine-tune targets, export plan, auto-merge, snapshots, rollback, quant types, contrastive loss. |
| [[Words - Website, Chat and Coding]] | Route families, HTTP method, JSON body, same-origin guard, report stream, run folder, run card, saved dataset, coding and mission routes. |
| [[Words - Memory, J-Space and Graph]] | Memory store, schema version, WAL, FTS5, lexical and vector search, hybrid search, rerank score, fact key, version chain, pruning and graph routes. |
| [[Words - Training, Benchmarks, Safety and Release]] | Data guard, fail closed, official benchmark data, per-part test, public benchmark, published score, model-only run, public-style suite, code scorer, judge layer, diagnostic suite, release pack, release gate, public set. |

Older terms stay here so nothing is lost. Where a domain page sharpens an older word, the domain page wins for new notes.


| Word | Plain meaning |
| --- | --- |
| 127.0.0.1 | The local address that means "this PC only". Servers listen here; other computers cannot connect. |
| Acceptance rate (draft acceptance) | The share of draft tokens the main model accepts in one check. Measured 62.9% (83 of 132) for MTP at 256k on Bubba 4B (Phase 2); Phase 3: `draft-mtp` 39.66% at 4k and 48.39% at 32k, `draft-simple` 35.6–46.3%. |
| Agent work (agentic workflow) | The model takes several steps and calls tools to finish a task, instead of giving one answer. |
| Mode budget with add-ons (Phase 7) | With graph + J-Space live and one memory search: A 7717 MiB / 13.68 GB; B 10879 MiB / 17.68 GB (1.52 GB RAM left, 371 MiB under 11250); C 11527 MiB / 14.34 GB (761 MiB card free, pair ephemeral); D 10349 MiB / 13.42 GB. Graph delta 0 MiB VRAM, +0.01–0.03 GB RAM; J-Space 0 MiB, +0.01–0.02 GB. |
| Mode budget with add-ons (Phase 9 Part 3) | One pass on the final build with the website live too (no game running, idle GPU 730 MiB from desktop apps): A 7965 MiB / 13.93 GB; B **11356 MiB (106 over the 11250 mark, 932 card free) / 17.89 GB, FAIL on GPU only**; C 11814 MiB (474 card free) / 14.52 GB; D 10622 MiB / 13.59 GB. Website delta 0 MiB, +0.01–0.04 GB RAM. |
| API | Application Programming Interface: a way for one program to ask another program for something, like a menu of requests. Here: the local server's web addresses. |
| Architecture | The main parts of the system and how they connect. |
| Backup | A saved copy made before a change, so the old state can be restored. |
| Baseline (VRAM baseline) | The VRAM that other programs use when no project model is loaded. Here about 497 MiB on 2026-12-17. |
| Baseline reset | The documented vault-check option `--reset-baseline "short reason"` that starts a new baseline (the totals the next vault check compares against) after an intended shrink. That run skips the 10% drop check only, still enforces the drift floors, prints `BASELINE RESET:`, records `baseline_reset` in `logs\phase2-vault-check.json`, and appends one JSON line to `logs\phase2-vault-baseline-resets.jsonl`. From fix pass 11, a failed log append fails the run and keeps the old baseline, and an unreadable previous-run JSON fails the run instead of skipping the drop check. See [[Decision - Paths and Setup]]. |
| Drift floor | The lowest count the vault check accepts: 20 vault notes, 120 public files and 500 log references. A count below its floor fails the check. The floors only catch a collapsed or empty tree; the 10% drop limit against the previous recorded run is the real guard. See [[Decision - Paths and Setup]] section "Why the vault floors are low". |
| Claim file | A small lock file under `tmp/_test_port_claims` that holds one test-port block. It stores the real owner process ID, a label and a random token. Other runs cannot take that block while the owner lives, and the file is removed at exit only by the owner that still holds the same token. See [[Server and Ports]]. |
| Stale-claim reclaim | Removing a claim file whose owner process is gone. It is done one at a time under a lock, and only when the file still holds the exact old text that was read, so two reclaimers cannot delete a fresh claim. See [[Server and Ports]]. |
| Seq counter (tie-breaker) | A number saved in each J-Space workspace record that only goes up, so two workspaces created in the same second keep real creation order. The counter is the tie-breaker when two records share a timestamp, and it is kept in `.seq_counter` so a restart cannot reuse a value. See [[J-Space]]. |
| Linger | Keep the connection open for a short bounded time after a rejected reply, and read and throw away body bytes the client is still sending, so the client can read the reply instead of getting an aborted connection. See [[Server and Ports]]. |
| Control character | A character below 0x20 other than tab and newline, or 0x7f..0x9f. In a note it is a broken escape (for example a path with a real carriage return or form feed); the vault check fails on any of them (fix pass 13). |
| Trailer | The optional header lines that may follow the final zero-size chunk in a `Transfer-Encoding: chunked` body. A trailer cut off by end-of-file or longer than 64 lines gets HTTP 400. See [[Server and Ports]]. |
| Benchmark | A fixed test that gives a number to compare. Here: speed tests on this PC. |
| Build (build number) | One compiled version of llama.cpp, named by a number. Here build 13435, commit 0c93da0d7, built 2026-12-17 with Clang 22.1.8. |
| Client-side tools | Tools that the calling program runs. The caller sends the tool list in its request, runs the tool, and sends the result back to the model. |
| Cold load | The time from starting a model server (model not loaded yet) until the first request is answered. A warm start reuses a loaded model. Phase 3 through llama-swap: 4B 4.29–4.32 s (5.26 s with the MTP head), slot 2.26–2.27 s, 4B-256k 4.28–4.30 s, slot-256k 2.29–2.34 s. Phase 4 through llama-swap: `bubba-4b` 5.29 s, `bubba-slot` 2.32 s, `bubba-9b` (Ornith 32k) 5.79 s, `bubba-4b-coding` 4.31 s, `bubba-9b-long` (Ornith 262144 ctx) 5.74 s. |
| Commit | A fixed version of source code, named by a short code. Here 0c93da0d7. |
| Config generator | The script that writes a config file from a small settings file. Here `scripts/phase3_slot_config.py` writes `config/llama-swap.yaml` from `config/drafter.json` and `config/ornith.json`, validates `config/memory.json`, `config/jspace.json`, `config/graph.json` and `config/website.json`, and checks the result with llama-swap `-validate` (Phase 8: valid, 7 models, 0 peers; graph and website add 0 models). Do not edit the generated file by hand. |
| Context, k | All the text a model can see at one time. 4k = 4,000 tokens; 256k = 256,000 tokens. |
| CPU | The main processor of the computer (here: Intel i5-6600K). It can also run small models, slower than the GPU. |
| CUDA | NVIDIA's software layer that lets programs use the GPU. |
| Data flow | The path data takes through the system, step by step. |
| Dependency | A part that another part needs in order to work (a program, file or service). |
| Download script | `download-bubba.cmd` (Windows) or `download-bubba.sh` (Linux/macOS): gets the 8 model files into one folder with a free-space check, resume of partial files, SHA-256 check and a final table. |
| Dry run (`--dry-run`) | A check run that uses no network and changes no files: shows free space, checks existing files by SHA-256, and lists what would be downloaded (`PENDING`). |
| Free disk space | Bytes not used yet on the drive that holds the target folder. The download script stops before downloading if it is less than the bytes still needed. |
| Partial file (`.part`) | A file that stopped before the end. The downloader writes `<name>.part` and resumes it with `curl -C -` (an HTTP Range request), so bytes already on disk are kept. |
| Resume | Continue a partial download from the bytes already on disk instead of starting from zero. |
| Development pass | One work session where we change, test or plan something. |
| DLL | Dynamic Link Library: a file with code that a Windows program loads and uses at run time (for example `ggml-cuda.dll`). |
| Drafter | A small model that guesses tokens ahead to raise speed. The main model checks the guesses in one pass. Here the slot model also routes requests. Phase 3: the slot model as drafter (`draft-simple`) was about half speed; the separate MTP head (`draft-mtp`) was the winner. |
| Draft-simple | Drafting mode that uses the slot model itself as the draft model (`--spec-type draft-simple`). Phase 3: tokenizer matched and drafts were accepted, but it was 46.9–53.7% slower than plain; not used. |
| Embedding model | A model that turns text into number lists so similar text can be found. |
| Engine | The program that runs a model on the GPU. Here llama.cpp (`llama-server.exe`). |
| Estimate | A number worked out from reports, not measured on this PC. |
| Exit code | A number a program returns when it ends. 0 usually means success; other numbers mean a failure. |
| Fabricate | To make something up. Never invent code, numbers or test results. |
| Flash Attention (FA) | A faster attention method inside llama.cpp. Here `-fa on` is used with q8_0 KV cache; llama.cpp says flash attention is required for a quantized V cache. |
| GGUF | A one-file model format used by llama.cpp. |
| Git LFS | Git Large File Storage: a Git add-on that keeps big files outside the normal Git store. Here the 54 DLLs under `tools\` (33 in `tools\llama.cpp\b13435\` and 21 in `tools\freedive\vendor\`; rule `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`) are kept in Git LFS; all 150 tool files are tracked in the repo. Install it with `git lfs install` before cloning, or the clone gets small pointer files instead of the DLLs. A ZIP download also gives pointer files; use `git clone` to get the real DLLs. |
| GPU | Graphics processing unit: the graphics card (here: RTX 3060 12 GB). |
| Graph RAG | Search that follows the links in a knowledge graph to gather context for the model. Phase 7 graph service: lexical seed search (word overlap) + link walk up to N hops (default 2, max 3), returning reached notes, paths, `best_path` and a context block; no embeddings and no reranker. |
| Graph service | The local tool service for linked notes and Graph RAG. Phase 7: `127.0.0.1:8088`, `scripts\graph_service.py`, config `config\graph.json`, SQLite `<project folder>\graph\graph.db`; no model weights (0 MiB VRAM, +0.01–0.03 GB RAM). Tools (8 since fix pass 1): `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`, `graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link`. |
| Graph note | One node in the graph service: id, unique title, text and optional tags; stored in the `notes` table. |
| Graph link (edge) | A typed edge between two graph notes with a relation word, for example `Orchid Room -[keeps]-> Hidden store`; stored in `links`, unique per source, target and relation; a reverse walk shows `B <-[rel]- A`. |
| `graph_search` / `graph_get` | Graph RAG search tool (query, hops, k) returning reached notes, paths, `best_path` and context; and a look-up tool for one note's linked neighbourhood (called `graph_get` to avoid a duplicate name with memory's `graph_lookup`). |
| `graph_add_note` / `graph_add_link` | Tools that create a note (title, text, tags) and a typed link (source, target, relation) in the graph service. |
| `best_path` | The longest readable path returned by `graph_search` from its best seed, for example `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` (two hops). |
| Two-hop test | The Phase 7 plan test: add 3 linked notes, ask a question that needs two links, and check the answer shows the linked path. Result 3/3 PASS with real `bubba-4b`; 1 `graph_search` call per run. |
| Group (llama-swap group) | A llama-swap setting that ties model entries together. `main-4k` = [bubba-4b, bubba-slot] (Mode A); `main-256k` = [bubba-4b-256k, bubba-slot-256k] (Mode D); `coding-short` = [bubba-4b-coding, bubba-9b] (Mode B); `ornith-long` = [bubba-9b-long] (Mode C). `swap: false` lets members load together; `exclusive: true` unloads the other group when one group loads. A model ID can sit in one group only. |
| HDD, SSD | HDD = hard disk drive (slower, larger). SSD = solid-state drive (faster, smaller). The owner's copy used a 2 TB HDD and a 256 GB SSD; paths now come from `config/paths.json`. |
| Health check | A small test request that shows a server is up and ready. |
| J-Space | The project's workspace service on `127.0.0.1:8087` (`scripts\jspace_service.py`, config `config\jspace.json`, data `<project folder>\jspace\`). The model writes numbered steps and scratch reasoning there with tools (`jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list`) and can read them back in later steps. Phase 6: no model weights, no GPU, +0.01–0.03 GB RAM; 12/12 multi-step runs passed. |
| Attach way | How the tools reach the model. The chosen way is **client-side tools** over `/v1/chat/completions`: the caller sends the tool schemas, the model replies with tool calls, the caller runs them and sends the results back. Memory (Phase 5), J-Space (Phase 6) and graph (Phase 7) use this way; MCP stdio was not used. The Phase 7 two-hop plan test made 1 `graph_search` call per run over this path. |
| Workspace (J-Space) | One saved J-Space task: a JSON file under `<project folder>\jspace\` with id, task, created/updated times and numbered steps. |
| Atomic write | Saving a file by writing a temporary file in the same folder and then renaming it over the old file (`os.replace`), so a crash cannot leave a half-written file. J-Space uses this for every workspace save. |
| Cache reuse (`cache_n`) | The number of prompt tokens llama-server reused from the prompt cache on a request. 0 when prompt cache is off. Phase 6 J-Space matrix with cache on: `cache_n` about 1848–1870 in the write session and 674–731 in read-back, reused after round 1. |
| Knowledge base | The place where project knowledge is kept for later readers. |
| Knowledge graph | A set of notes (nodes) joined by edges (links). |
| KV cache, fp16, q8_0 | KV cache = the memory a model keeps for the text it has read; it grows with context. fp16 = normal 16-bit storage. q8_0 = 8-bit storage (about half the size, slightly less exact). |
| llama.cpp, llama-server | llama.cpp = the program that runs GGUF model files on the GPU. llama-server = its local server. |
| llama-swap | A small local proxy that loads and unloads model servers on demand behind one web address. |
| Load line | The log line that shows a model file was loaded (for example the model name and the load result). |
| Load mode (A–E, historical plan wording) | Named sets of loaded models from the plan. A = Bubba 4B + drafter slot (default, 5.1 GB estimate at 4k; **measured Phase 3: 5199 MiB with 0.8B slot, 5919 MiB with 2B, whole GPU**; Phase 4 with MTP: 5780 MiB). B = Bubba 4B + Ornith at short context (10.36 GB estimate, tight; **measured Phase 4 at 32k for both: 10371 MiB whole GPU, 1917 MiB free, RAM 16.42 GB**; final config with Ornith MTP on: **10733 MiB whole GPU, 1555 MiB free, RAM 17.60 GB**). C = Ornith alone at long context (10.83 GB estimate, tight; **measured Phase 4 at 262144 ctx: 11339 MiB whole GPU, 949 MiB free**). D = Bubba 4B at 256k + slot model as router only (9.3 GB estimate; **measured Phase 3 plain: 10131 MiB with 0.8B slot, 10851 MiB with 2B**). E = Bubba 4B alone at 256k (7.9 GB estimate; measured Phase 2: 9388 MiB; Phase 3 via llama-swap 9368 MiB). Phase 3 also measured 4B at 128k + slot: 7316 MiB (0.8B) / 8038 MiB (2B). |
| Bubba Mode | The user-facing Mode picker on Chat and Coding (pass 131b): **A Quick** (Bubba 4B), **B Standard** (Bubba 9B), **C Deep** (Bubba 9B long context), **D Max** (the largest model that fits; Bubba 9B long context). Auto picks a mode and keeps it for the chat; fallback order is D, C, B, A; the default is B. |
| Main brain | The model that answers most requests. Here: Bubba 4B. |
| max_tokens (output token limit) | The most output tokens a request allows. `finish_reason=length` means the reply stopped at this limit before finishing. llama.cpp counts reasoning (thinking) tokens in this limit too: in Phase 4 Ornith spent 4096 and 8192 tokens thinking on the coding task and wrote no code until thinking was turned off. |
| MCP, stdio MCP | Model Context Protocol: a standard way to give a model tools as small server programs. Stdio MCP = a tool program the server starts and talks to through input/output pipes (experimental in llama.cpp). |
| Tool server (MCP server) | A small program that offers tools to the model over stdio pipes or an HTTP address. BubbaAI is the client: the user adds a tool server in Settings > MCP, and each tool call asks for the user's yes first unless the server is marked Auto-approve. |
| Memory | The add-on memory system: six linked tiers, a unified graph and Graph RAG, run as a local service with tools. |
| mmproj (projector) | Multimodal projector: a small extra GGUF file that turns an image into tokens the model can read. Here `mmproj-Qwen3.5-4B-Q8_0.gguf`, needed for image input. |
| Model | A trained file of numbers that reads text and writes a reply. |
| MTP (multi-token prediction) | A head trained with the model that guesses several tokens ahead. For the chosen ggml-org 4B file the head is a separate GGUF (`mtp-Qwen3.5-4B-Q4_0.gguf`), loaded as a draft model; the main file has no MTP tensors. Ornith (Bubba 9B) carries its own MTP layer inside the main GGUF (33 blocks, 15 `blk.32.*` tensors): `--spec-type draft-mtp --spec-draft-n-max 2` needs no extra file. |
| Note | One text file in the vault. |
| Phase | One step in the project work plan (`<project folder>\GamePlan\01-gameplan.md` §7). |
| Planned note (stub) | A short note (also called a stub) that holds a place for a full note written in the phase named in the stub. |
| Port | A number that names one network door on this PC (for example 8080). All project ports bind to `127.0.0.1`. |
| Pre-flight check | A set of checks run before normal use, to find known problems early. |
| Prefill | A request that gives the start of the assistant reply and asks the model to continue it. |
| Prompt cache | Saved prompt state reused between requests to save work. |
| Prompt processing (prefill speed) | The step where the server reads the prompt before it starts writing output. Measured in tok/s; it took most of the wall time at 128k and 256k. |
| Proxy | A program in front of other servers. Clients use one address; the proxy sends each request to the right server. |
| Quant (quantized model file) | A model file stored at lower precision to use less memory. Q4_K_M is about 4 bits per weight, medium quality. Q8_0 is 8 bits per weight, more exact. |
| RAM | Main computer memory (here 32 GB, with a 60% limit = 19.2 GB). |
| Recall test | A test: save facts, start a new session, ask a question, and check the model finds the right fact. |
| Repository (repo) | A place where files are kept, often with their version history. Here: the model download pages (Hugging Face) and, for publishing, the GitHub code repo and the Hugging Face model repo. |
| Required tool call | A request that tells the model it must call a tool (`tool_choice=required`). The model can still write prose instead and hit `max_tokens` (seen on 4B with thinking on and a prompt unrelated to the tool; a realistic weather prompt passed). |
| Reranker | A model that puts found text in order of relevance. |
| Router | A small model or rule that reads a request and picks the path or the tool. Here `scripts/router.py`: the slot model labels the request, then fixed server rules can override it. |
| Router decision | One JSON line logged for each routed request (tag, slot model, label, mode, group, targets, drafting, rule, reason) in `logs/router-decisions.jsonl`. |
| Server | A local program on `127.0.0.1` (this PC only) that offers models and tools. |
| Service | A local program that runs on this PC and answers requests. Here: memory on 8084, J-Space on 8087, graph on 8088 and the website on 8089 are local services. |
| Website (trainer website) | The local-only site on `127.0.0.1:8089` (`scripts\website_service.py`, config `config\website.json`, static files `<project folder>\website\`). It shows model and service state, the graph trail, and a tool-loop chat. Python standard library only; no model weights; 0 MiB VRAM and +0.02–0.03 GB RAM in Modes A–D (Phase 8). |
| Tool loop | The back-and-forth in website chat: the site sends the message and tool schemas to llama-swap; the model asks for a tool; the site runs it on the service and sends the result back; this repeats up to 8 rounds until the model answers. Phase 8 tested graph, memory, J-Space and plain chats. |
| Host guard | A check in the website service that rejects requests whose `Host` header is not `127.0.0.1` or `localhost` (HTTP 403), so only local browser requests are served. |
| SHA-256 (hash, checksum) | A fingerprint of a file. If one byte changes, the fingerprint changes. Used to prove a download is complete and unchanged. |
| Sidecar | An extra model that loads only when a task needs it. |
| Six linked tiers | The six storage layers of the new memory system. |
| Slot entry | The llama-swap model entry for the drafter slot, generated from `drafter.model` on port 8082 (`bubba-slot` for Mode A, `bubba-slot-256k` for Mode D). |
| Smoke test | A quick test that shows the main path works (for example the server starts and answers one request). It is not a full test or benchmark. |
| Stack | The set of parts that make up the system. |
| Stack overflow (tokenizer crash) | A crash when a program runs out of its small working memory. In llama.cpp issue #21919, a long prompt made the tokenizer recurse until the stack overflowed. |
| Swap-in | Unload one model from the GPU and load another in its place. |
| Swap time | The time to switch loaded sets. Phase 3 through llama-swap: swap back Mode D → Mode A 7.03 s (trigger requests); forward Mode A → D 6.61–6.68 s (unload all + two cold loads). Phase 4 through llama-swap: A → B 10.100 s, B → A 8.185 s, A → C 5.738 s, C → A 8.123 s. Plan budget 30 s. |
| System prompt injection | Putting memory or graph text into the system message (the instruction text sent to the model) instead of using a tool call. |
| Teaching resource | Writing that explains ideas so a reader with zero knowledge can follow. |
| Thinking mode, thinking block | Thinking mode = the model writes its reasoning steps before the answer. The thinking block is the part with those steps. |
| Token, tok/s | A token is a small piece of text (about 3/4 of a word). tok/s = tokens per second = output speed. |
| Tokenizer | The part that splits text into tokens. Two models with the same tokenizer split text the same way, which a drafter needs. A tokenizer match is proof from the server log (Phase 3: main 4B and 0.8B/2B draft logs all showed BPE, `n_vocab` 248320, `pre qwen35`, and draft tokens were accepted). |
| Tool call (function call) | The model asks the server to run a function (for example "search memory" or "write a J-Space step") and gets the result back. Phase 6 J-Space matrix: 5–7 write-session calls (open, writes, read) and 1 read-back call. Phase 7 graph plan test: 1 `graph_search` call per run. |
| Tool service | A local service the model can call through a tool call. Memory runs on 8084, J-Space on 8087, graph on 8088; all three use client-side tools, and the website on 8089 connects them to its chat box (priority memory > J-Space > graph). |
| Unified graph | The knowledge graph inside the memory system (`graph_nodes` / `graph_edges`), used for six-tier linking and `graph_lookup` on 8084. Different from the Phase 7 graph service on 8088 (`<project folder>\graph\graph.db`), which holds user-facing linked notes; see [[Graph and Graph RAG]]. |
| Vault | A folder of notes that link to each other. Here: `<project folder>\vault`. |
| Verbosity level (`-lv`) | How much detail the llama.cpp log prints. The default is 3; `-lv 4` adds the build line and the device lines. |
| VRAM | Memory on the graphics card (GPU). Here: 11.0 GB usable (estimate). |
| WikiLink | An Obsidian link written as `[[Note name]]`. It opens another note and joins the notes into a graph. |
| XML | A text format with tags like `<tag>...</tag>`. Here: tool calls printed as tagged text instead of the normal tool-call format. |
| Chunk | A small piece of saved text that gets an embedding and is searched. Here one chunk per fact. |
| Cosine similarity | A number from -1 to 1 that shows how close two number lists (vectors) point in the same direction; used to rank text by meaning. |
| Embedding | The list of numbers (here 1024) that an embedding model makes from text. |
| Ephemeral mode | A setting where the memory pair is loaded for one request and unloaded right after. Used beside Mode C (`bubba-9b-long`) so the pair is never kept resident there. |
| Memory pair | The two memory models together: Bubba Embed 0.6B and Bubba Rerank 0.6B. Measured Phase 5: +1950 MiB whole GPU and +2.06 GB RAM on GPU; +2.03 GB RAM after load on CPU (peak 10.57 GB). |
| Memory policy | The rule the memory service uses per request to pick GPU or CPU/RAM from live free VRAM and used RAM (config `memory.json`: GPU when free VRAM ≥ 2400 MiB and no tight mode; else CPU/RAM, both resident when RAM allows, one at a time when not; unload after request in ephemeral modes). |
| On-demand load | Start a model server only when a request needs it and stop it when done, instead of keeping it loaded. The memory service does this for its two child servers (ports 8085/8086). |
| Top-1 hit (recall) | A search result where the right fact is the first result (rank 1). Phase 5 recall: 18 of 18 runs top-1. |
| Triple (subject, relation, object) | Three words that make one graph edge, for example ("RTX 3060", "connected_to", "monitoring station"). |
| Unified graph | One graph of nodes and edges shared by all six memory tiers (`graph_nodes`, `graph_edges` in `memory.db`). |

| Line reference | A pointer in a note to a file and line, written as `file:line` or as a backticked shorthand `:line`. The vault check `report_line_refs` checks that the file and line exist and, when a code name is beside the ref, that the line holds that name. |
| Dotted symbol | A code name with a dot, such as `sg.run_guarded` (the `run_guarded` function of the `service_guard` module). The line-reference check looks for dotted names beside a ref too. |
| Unpaired reference | A `file:line` reference with no code name directly beside it. The vault check still checks that the file exists and the line or range is inside it. |
| Closed-port stub | A stand-in test function that always says no listener is open, so a live port or another test copy cannot change the test result; the real check is restored afterward. |
| Base model | The model file you start from before training. In the website fine-tuner it is a `.gguf` file from the `models` folder or any local `.gguf` path. |
| Fine-tuning | More training on top of a base model so it learns your own text. The result is a fine-tuned model. |
| Fine-tuned model | The model that comes out of fine-tuning. In the Benchmarks tab a fine-tuned run is marked as fine-tuned so it can be compared with the base run. |
| LoRA adapter | A small set of extra weights added by fine-tuning instead of changing the whole base model. |
| LoRA rank | The size setting of a LoRA adapter; a larger rank learns more detail and uses more memory. The default here is 16. |
| Learning rate | The size of each training update step. The website fine-tuner suggests a safe starting value (about 0.0002) for the chosen model. |
| Checkpoint | A saved copy of a training run at one step, so the run can stop and resume later. Dry-run checkpoints are small text files (`checkpoint_sNN_SSSSS.json`). |
| Step, target steps | One step is one training update. Target steps is how many updates a run plans to do. |
| Loss | The training error number shown during a run; it should fall as the run learns. |
| Dataset | The text file a fine-tuner trains on; here `.txt`, `.md`, `.jsonl` or `.json`. Pasted text is saved as a new `.txt` dataset and never overwrites an old one. |
| Fine-tune dry run | A fine-tune run that loads no model and does no GPU work but writes real run records, progress, events and text checkpoints so the pause, stop and resume flow can be checked. |
| Local trainer | The fine-tuner engine that runs a real training command (`local_trainer_command` in `config\finetune.json`, `scripts\bubba_trainer.py`) on the GPU. It is set up (QLoRA on the Qwen3.5-4B safetensors base, `--max-seq 2048`); the first real GPU step waits for the owner. |
| Base weights (HF base) | The original safetensors files of a model, for example `Qwen/Qwen3.5-4B` (two shards, 9.32 GB) in `training\base\Qwen3.5-4B`; the trainer starts from these, not from a `.gguf` file. |
| Double quantization | A QLoRA memory saver that also compresses the small scaling numbers of the 4-bit weights. |
| Loss chunk (sliced loss) | Computing the training error in slices of the sequence (default 256 tokens) instead of one full-size logits tensor, so a 2,048-token step fits a 12 GB card. |
| Adapter export | Turning the finished adapter into a model the site can run: merge into the bf16 base, convert to GGUF, quantize (for example Q4_K_M) and copy into `models\` (`scripts\export_finetune_model.py`). |
| RAM budget | The share of system memory a local trainer may use. The slider appears only when RAM use is needed (model does not fit free GPU memory or no GPU reading); default 60%, top 60%. |
| GPU wait state | The benchmark rule that a test needing the GPU waits until the GPU and llama-swap are free and ready. The tab says so plainly and does not run now. |
| Benchmark test (website) | One fixed task in the Benchmarks tab with 2 plain checks; its score is the percent of checks passed (0 to 100). The 8 tests live in `config\benchmark-tests.json`. |
| Benchmark dry run | A benchmark run that loads no model and writes hash-made sample check passes marked `dry_run: true`; each test score is the percent of sample checks passed, and these are not measurements. |
| Run record | The saved folder for one fine-tune or benchmark run: the record plus progress or events, and checkpoints or replies. Benchmark runs hold `run.json`, `run.md` and `responses.jsonl`; fine-tune runs hold `run.json`, `progress.json`, events and checkpoints. Kept and never overwritten. |
| Session (fine-tune run) | One stretch of a run from start or resume to pause, stop or completion. A resumed run adds a new session. |

## Related notes

- [[Start Here]]
- [[Index]]
- [[Vault Rules - HARD]]
- [[Fresh Project - Stack]]
| Statement-level check | A check that reads the actual summary line (for example the line that says which fix pass is current) and fails when that line is stale, even if the right words appear somewhere else in the note. |
| Sharing violation | A Windows file error (WinError 32) that happens when one process tries to delete or replace a file that another process still has open. |
| Retry | To try the same action again a short time later, a limited number of times, before reporting failure. |
| CRLF | Carriage return plus line feed: the two bytes (13 and 10) that Windows text files normally put at the end of each line. |
| LF | Line feed: the single byte (10) that Unix-style text files use at the end of each line. |
| Git blob | The stored content of one file version inside Git; Git tracks a blob's content hash, not its filename. |
| Dangling blob | A Git blob that no commit or branch points to any more; it is unreferenced stored content, not corruption. |
| Git LFS | Git Large File Storage: a Git extension that keeps large files outside the normal Git store and puts a small pointer text file in their place. |
| Smudge | The Git LFS step that replaces a pointer file with the full large file in the working tree when files are checked out. |
| PRAGMA | A command in SQLite (the local single-file database engine) that asks the database engine for information or runs a maintenance check. |
| SHA-256 | A one-way fingerprint hash: a fixed 64-character hexadecimal value computed from file bytes; equal hashes mean the bytes match. |
| Traceback | The printed Python error report that shows the chain of function calls where an exception was raised. |
| HTTP POST, HTTP 200 | POST is the HTTP request method that asks a server to do an action. HTTP 200 is the success reply code. |
| Content-Length | The HTTP header that gives the byte count of a request body. |
| C0-only count | A count of only the C0 control byte values 0 to 31; it leaves out byte values 127 to 159. A C0-only count that also ignores carriage return gives 10 in the report 40 control scan. |
| Hexadecimal (hex) | A number written in base 16, using digits 0-9 and letters A-F; for example 0x0c is the value 12. |
| Cut window | The short time window just after the power cut whose files are listed in report 40's cut-window table; a file is in the cut window when that table names it. |
| Uncited | Not named by any report or note as evidence; an uncited item is a leftover file that no document points to. |
| Probe | A small test script or case that makes one change on a scratch copy and checks the result. |
| Harness | A script that runs a set of probes or suite cases and writes a summary; the proof harness runs all proof cases on a scratch copy. |
| Crash path | The code branch that runs when a suite raises an unexpected exception, a non-zero SystemExit or BaseException instead of returning normally. |
| Backup rotation | The backup rule in scripts/backup.py that keeps the main backup and 5 rotating slots, reusing the oldest slot; old slot copies are deleted. |
| Safetensors | The Hugging Face file format for raw model weights (number tables plus a small header); what training programs read. |
| QLoRA | LoRA on a base model stored in 4 bits (NF4) to save graphics memory; the 4-bit base stays frozen and only the small LoRA adapter trains. |
| NF4 | 4-bit NormalFloat: the 4-bit number format used by bitsandbytes for QLoRA. |
| Gradient checkpointing | A memory-saving training mode that recomputes in-between values during the backward pass instead of keeping them all. |
| Merge (adapter merge) | Adding a trained LoRA adapter into the 16-bit base weights to make one ordinary model folder before GGUF conversion. |
| Quantize | To make a GGUF model file smaller by storing weights at lower precision, for example with llama-quantize.exe to Q4_K_M. |
| Own Trainer Design | The vault note (60 Website) that designs the website's own local fine-tuner: QLoRA on 12 GB, safetensors base, export to GGUF, checkpoints and the exact trainer command. |
| Auto (model choice) | The first option in the chat model picker (`auto`). The server picks one role for the chat (general, coding or long) from the message text and keeps that model for the rest of the chat. See [[Chat Model Choice Votes Panels]]. |
| Route reason | The plain sentence that says why Auto picked a model, for example "Auto chose the coding model: the message has a stack trace." It is saved with the reply and shown in a badge near the reply meta line. |
| Model pin (Auto pin) | The model Auto chose for a chat, saved in the chat file as a pin record so later Auto messages use the same model. Pick again clears it. |
| Chat history | The saved record of a chat under `website\data\chat\`: one file per chat, one JSON object per line, holding user messages, assistant replies with their `message_id`, and pin records. `website\data` is never served. |
| message_id | The short ID made for one reply (starts with `m-`) or one user message (starts with `u-`). The reply block uses it as the page id `msg-<message_id>` so votes and panels point at that reply. |
| Vote (Good/Bad) | One rating on one assistant reply, saved at once to `website\data\votes\votes.jsonl`. A Bad vote can add an optional reason chip and one optional text line. Votes are data for later training only; nothing trains by itself. |
| Active vote | The one Good or Bad vote that counts for a reply now. A newer vote or a clear marks the older row `replaced: true` and keeps it as an audit row. |
| Replaced row (audit row) | An old vote row kept in the vote file for history. It has `replaced: true`, `replaced_by` (the newer vote ID) and the newer row's `replaces` points back at it. |
| Reason chip | A small toggle button in the Bad vote box: `wrong`, `ignored an instruction`, `too long`, `wrong tool`, `unsafe or refused` or `other`. A chip is optional. |
| Memory panel | The folded box under a reply that lists the memory items the memory tools returned in that request: fact id, short text, score and why it was used, with Correct and Remove when the memory tools can do them. |
| J-Space panel | The folded box under a reply that shows the J-Space workspace ID and the steps written or read in that request. |
| Graph panel | The folded box under a reply that lists the graph notes (id, title, relation) and links (both titles and the relation word) the graph tools returned in that request. |
| Disclosure button | A real page button that opens and closes a panel. It carries `aria-expanded` (true or false for screen readers) and `aria-controls` (the panel id); Enter and Space press it. The three reply panel buttons start with `aria-expanded="false"`. |
| reply_details | The block in the `POST /api/chat` answer that holds the panel data: `memory` items and actions, `jspace` workspaces and steps, `graph` notes and links. It is empty when no tool ran. See [[Chat Model Choice Votes Panels]]. |
| Workspace (coding workspace) | The 02 Coding tab as a whole (pass 98): project picker, file tree, tabbed editor, search panels and the project memory button. It is a local-only helper inside the website on port 8089 and runs no model or code by itself. |
| Project (coding project) | One folder on disk chosen for coding, with one record in `website\data\coding\projects.json` and one state file in `website\data\coding\state\<id>.json`. Forgetting a project removes the record only; the folder and files stay. |
| File tree | The list of folders and files inside the project folder in the left sidebar, folders first. Ignored folders carry a badge; hidden files show only with the toggle. |
| Tab (editor tab) | One open file in the editor area with a close **x** and an unsaved dot. Different from the top-bar page tabs (a **Home** link plus five numbered tabs). |
| Editor | The area where the open file text is shown and changed. Built from the CodeMirror 6 bundle at `website\vendor\codemirror.bundle.js`; a plain text box with line numbers is the fallback if the bundle fails. |
| Unsaved marker | The small dot on an editor tab that appears after a change and clears after a save. Closing a tab with unsaved changes asks first. |
| Status bar (coding workspace) | The 22 px dark line at the bottom of the workspace: file path, line and column, size and file type word. |
| File-name search | A search over file names and folder paths in the project where letters match in order (for example `srcapp` finds `src/app.py`). At most 200 names are shown. |
| Content search | A search for text inside files: plain or regular expression, optional Match case, Include and Exclude file-pattern lists. One result per matching line, at most 2,000; binary, hidden and ignored files and files over 1 MB are skipped. |
| Find in file | A small bar in the editor toolbar that finds text in the open file only. |
| Ignored folder | One of `node_modules`, `.git`, `__pycache__`, `.venv`. It is listed in the tree with an **ignored** badge but the website does not walk inside it. |
| Hidden file | A file or folder whose name starts with a dot; listed only when **Show hidden files** is ticked. |
| Project memory | The short memory of one project, kept in `BUBBA.md` at the top of the project folder. Saving it also stores one memory row under session `project:<project id>`. |
| BUBBA.md | The project memory file itself. A short template is written into it when a folder first becomes a project and the file is missing. |
| Project state (coding state) | Per-project settings under `website\data\coding\state\<id>.json`: open tabs (up to 40), active tab, sidebar width (200 to 560), sidebar collapsed, show hidden files, memory fact ID and memory save time. |
| CodeMirror | The open-source text editor library used for the editor area (CodeMirror 6, 29 packages). Its bundle and licence texts are stored inside the project at `website\vendor\`. |
| Fallback editor | The plain text box with line numbers and Tab handling that the page uses when the CodeMirror bundle is missing or fails to load. |
| Coding chat | The chat column on the right of the 02 Coding tab (pass 99) where the model answers about the open project and can change its files through file tools. Saved per project in `website\data\coding\chat\<project id>.jsonl`. |
| Context chip | The small label above the coding chat input that names the open file and the selected line range; its **x** drops that context for the next message. **Details** shows the exact capped context that was sent. |
| File tool | One of the ten actions the coding model may call inside the project: `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files`, `write_file`, `edit_file`, `create_folder`, `rename_file`, `delete_file`. No command run. |
| Change log | The list of file changes the model made in one project, newest first, grouped by chat message: path, `+added -removed`, time, tool, state and Keep / Undo. Shown in the **Changes** view with a count badge for pending changes. A change not yet on disk shows `pending approval`; one on disk that can still be undone shows `applied · undoable`. |
| Snapshot | The saved whole before and after text of one model change, kept under `website\data\coding\changes\<project id>\` so Undo can restore it. No size cap (pass 99b); dropped when the change is kept. |
| Approval mode | The coding chat header select (pass 100a) for when a model file action may touch disk: `ask` = user approval needed every time (default), `ask_once` = user approval needed once per action type in that chat, `auto` = autonomous mode (auto approval). Saved with the chat; the project default is `defaultAcceptanceMode` in `config\coding.json`. A badge under the chat title says which mode is on. |
| Action kind (approval) | One of the five model file actions that approval counts by: write (change an existing file), create (new file), rename, delete, make folder. |
| Thinking tier | The coding chat header select (pass 100a): Low, Medium, High, Ultra or Bubba. Each tier sets tool rounds, maxTokens per round, chat history messages, and memory and graph search width from `thinkingTiers` in `config\coding.json`. The tier is shown in the reply meta line and is never dropped silently. |
| Self check | One short model call Ultra makes before the reply is shown, with no tools, to fix mistakes or missing parts (up to 512 output tokens). |
| Review pass | The model call Bubba makes before the reply is shown: it checks its work against the request and the project (up to 1024 output tokens). Bubba works only on our own stack endpoint; on any other endpoint it falls back to Ultra and the reply meta line says so in plain words. |
| Keep | Accept a model change: a pending change that has not touched disk is applied to disk first; its state becomes `kept` and its snapshots are deleted. A kept change cannot be undone. **Keep all** keeps every pending change of one chat message. |
| Undo | Put the before text back, reverse a rename, delete a created file or an empty created folder, or restore a deleted file: the change becomes `undone` and the undo adds its own entry so it is visible. On a change that never touched disk, Undo rejects it and changes no file. Refuses when the file changed on disk since the model wrote it or when the change was kept. **Undo all** undoes every pending change of one chat message, newest first. |
| Diff | A line-by-line comparison of before and after text, opened in the editor area when a change row is clicked. Added lines are green with a `+` sign; removed lines are red with a `-` sign; unchanged lines have no sign. |
| Paged read | Reading one file in line ranges with the model tool `read_file` (`offset`/`limit`, or `start_line`/`end_line`); each reply states the file line count and the returned range, such as `lines 1-400 of 1000`. |
| Read window | The default number of lines one paged read returns (400; `modelReadWindowLines` in `config\coding.json`). |
| file_info | Model tool that reports a file's byte size, line count, language guess and binary flag without reading the whole text. |
| search_in_file | Model tool that finds lines in one file and returns line numbers, the matching line and a few lines of context. |
| Free-space check | Before a write, the server checks free space on the target drive and refuses with a plain sentence when the write would not fit. |
| Streaming write | Writing through a temp file in the same folder and swapping it in, while the server streams a coding write request body to disk in chunks so it is not held in memory. |
| Coding limits file | `config\coding.json`: the one place for every byte-size, entry-count and timeout number of the Coding tab; `0` means no limit. |
| Long mission | One goal the model works through over many steps, owned by the server so it survives a page refresh and can be paused, stopped and resumed. |
| Mission plan | The list of steps a mission works through. Each step has a title, a kind (work or check) and a state; the last step is always the check step. |
| Mission step | One unit of work in a mission: either a work step (the model works through the coding chat loop and file tools) or the final check step. |
| Mission checkpoint | A file `<mission id>.checkpoint.json` written after a passing step check, and in ask mode when the mission waits at `waiting_user`, with the plan, progress, counters and last good state. A failed check never overwrites the last good state. Resume continues from it. |
| Mission worker | The server-side thread in `scripts\coding_mission.py` that runs one mission step by step. |
| Mission status | One of `queued`, `planning`, `running`, `paused`, `waiting_user`, `verifying`, `done`, `failed`, `cancelled`. |
| waiting_user | Mission status while pending changes wait in the Change log for Keep or Undo (`Waiting for you` on the page). The mission carries on after every change is kept or rejected. |
| Resume prompt | A short plain-text summary saved with the mission (goal, done steps, next step, last good state) that the worker sends with the next step. |
| Soft cap | Mission step limit where a note appears and up to 15 more steps are allowed; the mission stops at 45 steps with a budget line when the extra steps are used (30 + 15 by default, `missionSoftCapSteps` and `missionExtraSteps` in `config\coding.json`). |
| Hard cap | Mission step ceiling checked before the soft cap (60 steps by default, `missionHardCapSteps` in `config\coding.json`). |
| Claimed done | A log line (`claimed done: ...`) recorded when a model reply says the work is complete. It never marks the mission done. |
| Verified done | A log line (`verified done: ...`) recorded only when the final check step passes. Only this marks the mission `done`. |
| Mission queue | A mission for another project waits as `queued` until the shared GPU/service lock is free; one mission runs on the machine at a time. |
| Mission lock | The shared GPU/service lock (`BenchmarkService.acquire_service_lock` and `release_service_lock`) held by a running mission, benchmark run, fine-tune start or export; other GPU users see it as busy. |
| Theme (website) | A typed theme file (`theme.json`, schema v2) saved from Settings > Appearance that holds 80 named style roles in 11 groups, each with a complete light and dark set. Six built-in themes ship: **system**, **light**, **dark**, **sepia**, **midnight** and **contrast**. The top bar keeps the quick three-button System / Light / Dark picker; the full theme list and editor live in Settings > Appearance. |
| Theme selector | The three-button group `#theme-pick` in the top bar with System, Light and Dark. Each button has `data-theme-choice` and `aria-pressed`; the choice is saved under browser storage key `bubba-theme`. |
| `bubba-theme` | The browser storage key that holds the saved theme choice: `system`, `light` or `dark` (default `system`). |
| Theme boot script | `website\theme-boot.js`, a same-origin script in `<head>` before the stylesheet. It reads `bubba-theme`, resolves System with `prefers-color-scheme`, and reads the saved active theme mode from the server-rendered `<html data-theme-mode>` (or the head link) so a fresh browser shows the theme's saved light or dark set. It sets `data-theme` and `data-theme-choice` on `<html>` before first paint, so the page never flashes the wrong theme. It clears the old `bubba-theme-custom` key and never reads it. No inline script; strict CSP with same-origin images and fonts. |
| Theme variable set | The light and dark CSS values generated from the 80 style roles of the active theme: one `:root` light block and one `:root[data-theme="dark"]` dark block, plus optional per-page override blocks. A light page override applies only outside dark mode (`:root[data-page="X"]:not([data-theme="dark"])`), so it never touches dark. All page rules, chart bars and the CodeMirror theme read these variables; no hardcoded colour literal stays in the theme-driven rules. |
| `--ink-surface` / `--on-ink` | Two colour variables for dark surfaces (toolbar, footer, primary buttons, active tab, toasts, status bar, user bubble, logo) and the text on them, so dark mode has no leftover light patches. `--ink` stays the text and rule colour. |
| Accent colour (`--vermilion`) | The one accent colour used in both themes: `#b83b17` in Light (darkened so accent text passes 4.5:1 on paper) and `#e06a3f` in Dark; `--on-accent` is the readable text colour placed on it. |
| Contrast ratio (4.5:1) | The brightness difference between text and its background, measured from 1:1 to 21:1. 4.5:1 is the pass line for normal text in both themes; `scripts\website_theme_test.py` computes it for main text, muted text, buttons, diff lines, accent text, chart bars and CodeMirror syntax colours. |
| Dark editor theme (CodeMirror) | The warm dark CodeMirror theme inside `website\vendor\codemirror.bundle.js` plus CSS overrides in `styles.css`; the theme, syntax colours and bracket marks read the same site colour variables, so the editor matches the surrounding page. Light syntax colours were darkened in pass 102 so every one passes 4.5:1. |
| `aria-pressed` | A screen-reader attribute that tells whether a button is on or off; the theme buttons set it to `true` for the active choice. |
| `prefers-color-scheme` | The browser's report of the system light or dark setting; the theme boot script follows it when the choice is System. |
| CSP (Content Security Policy) | The browser rule list the site sends that says which sources the page may load; the site allows scripts only from its own origin (`script-src 'self'`) and has no inline script or handler. |
| Composer row | The small row next to the message box on 02 Chat and 02 Coding (pass 103a): Model, Reasoning, Project (02 Chat only) and Tools. |
| Slash command | A command typed with a leading `/` at the start of the message, saved as one markdown file under `website\data\commands\`. The eight built-ins are `/new`, `/model`, `/plan`, `/review`, `/clear`, `/compact`, `/rename` and `/help`. |
| Command menu | The small list directly above the message box that opens when `/` is typed at the start, filters as the user types, moves with Up and Down, runs or fills on Enter, completes on Tab, closes on Esc, and says `no commands match` when nothing matches. |
| Edit commands | The small form beside the composer (name, one-line hint, instructions, Save, Delete) that edits custom commands; a user-made command shows a `Custom` badge and built-in commands cannot be deleted. |
| Argument fill | When a prompt command is followed by typed text (for example `/plan my task`), the message box fills with the command instructions plus that text instead of sending it. |
| Auto tools (tools picker) | The Tools choice that attaches every service the message could need (pass 103a): memory and graph always, J-Space when the message asks about earlier steps or says "last time", and file tools in coding; the model chooses which to call. |
| All tools | The Tools choice that attaches memory, J-Space and graph together, plus file tools in coding. |
| Endpoint model | A model served by an chat-completions compatible endpoint added on 04 Models; it appears in both Model pickers grouped by endpoint name and is called at `<base URL>/chat/completions`. The stored value looks like `endpoint:<endpoint id>:<model id>`. |
| API key hint | The masked form of an endpoint API key shown back on the page (last four characters only, for example `...1234`). The full key stays in the local endpoints file and is never shown back or logged. |
| Project link (02 Chat) | The saved link between a 02 Chat conversation and a coding project: the chat gets the project folder, file tools, memory namespace `project:<id>`, `BUBBA.md`, change log and approval mode, and reopens linked. Project is `None` by default. |
| Reasoning tier | The Reasoning choice on 02 Chat and 02 Coding: Auto, Low, Medium, High, Ultra or Bubba, each with a one-line hint. Low to Ultra set rounds and output budgets; Bubba runs on our own stack and falls back to Ultra with a plain note on any other endpoint. |
| Default reasoning | The marked default choice in the Reasoning picker: Auto on 02 Chat (no extra thinking) and Medium on 02 Coding (balanced, 4 rounds). |
| History list | The left column in 02 Chat and the panel in 02 Coding that lists every saved chat newest first, grouped into Pinned, Today, Yesterday, Previous 7 days and Older. Each row shows the title, a small time and a "..." actions menu; the active chat is marked. |
| Chat grouping | The five time buckets used by the history list: Pinned, Today, Yesterday, Previous 7 days, Older. A pinned chat appears only in Pinned, never duplicated in its time bucket. |
| Pin / Unpin | A row action that puts a chat in the Pinned group at the top of the history list so it stays first; Unpin returns it to its time bucket. |
| Archive / Restore | A row action that hides a chat from the normal history list while keeping its messages, votes and memory rows. The Archived toggle shows hidden chats and Restore brings one back. |
| Show older | The button at the bottom of a history list that loads the next page of 50 chats. |
| Search all chats | The search box at the top of both history lists. Two or more letters run a plain case-insensitive keyword search across all saved messages in both chats and coding projects, including archived chats; each result marks the matched words and jumps to that message. |
| Jump to message | Opening a chat from a search result and scrolling to the matching message, which gets an outline highlight (`is-jump`). |
| Per-chat picks | The Model, Reasoning, Tool service and linked Project choices saved with one chat and restored when that chat is reopened. |
| New-chat default | The last picks saved for the next brand new chat (Auto, Default reasoning, Tool None, Project None at first), so a returning user is not reset every time. |
| Ctrl+K / Ctrl+N | Keyboard shortcuts: Ctrl+K (Cmd+K on a Mac) focuses the history search box for the open tab; Ctrl+N (Cmd+N) starts a new chat. |

## Pass 104: computer-use words

| Word | Plain meaning |
| --- | --- |
| Computer-use helper | A program that can look at the screen and use the mouse and keyboard for you. |
| FreeDive | The optional computer-use helper that the 02 Chat and 02 Coding tabs can turn on and off. It is a separate program with an MIT licence. |
| FreeDive toggle | The button that turns FreeDive on or off. It reads `FreeDive: OFF` in grey, `FreeDive: ON` highlighted, and it starts OFF every time the page opens. |
| Consent dialog | The question box that lists what FreeDive can do. The toggle turns on only after the user clicks the agree button (turn on FreeDive). |
| Control banner | The bar in the chat while FreeDive is on: "Computer is being controlled by FreeDive." It has no close button and carries the Stop now button. |
| Stop key | Esc pressed twice within one second. It stops FreeDive. In Whole screen mode, moving the mouse or typing also stops it. It may not reach FreeDive while a window running as administrator has focus. |
| Whole screen mode | FreeDive uses the real mouse and keyboard on any normal window. It can click, type, send or delete. |
| In app mode | FreeDive works only in one chosen app's windows and never opens other apps or links. |
| Dry run | FreeDive plans and shows the steps but does not click or type. This is the default mode. |
| Review pause | The wait before FreeDive sends or deletes; touching the mouse or keyboard cancels it. |
| Privacy shield | FreeDive's helper that boxes over numbers and balances before a screen image goes to the AI. It can fail, so it is not a guarantee. |
| Screen capture | A JPEG picture of the screen, or of one app's windows, that FreeDive sends to the AI as a frame. |
| Prompt injection | Text on a web page, email or document that tries to give the AI new orders. FreeDive reads the screen, so this text can reach the model. |
| Local speech model | The voice-to-text model on the PC. FreeDive downloads it once into the user folder and checks its SHA-256. |
| Windows Credential Manager | The Windows key store where FreeDive keeps a saved API key under entries named `FreeDive/...`. |
| Administrator window | A window that runs with administrator rights. FreeDive, which runs as a normal user, cannot drive it, and Esc twice may not reach FreeDive while it has focus. |
| Unsigned installer | An installer with no code-signing certificate. Download it only from the official release page. |
| Scheduled routine | A saved FreeDive request that runs by itself at a set time while the FreeDive window is open. |
| Scope rule (FreeDive) | The site rule for the FreeDive deny list: requests must not touch the places the user listed for this PC (empty by default). The bridge refuses requests that name them; FreeDive itself has no folder lock. |
| Do-not-touch default list | The built-in list that ships inside BubbaAI in `config/computer-scope-defaults.json` and cannot be removed or weakened by the owner or the AI. It holds path, shell command, window, hotkey and clipboard rules; the owner's own `config/computer-scope.json` entries only add to it. See [[Do-Not-Touch List]]. |
| Do-not-touch guard | The code in `scripts/do_not_touch.py` that checks every path, command and window before any action reaches Windows or the helper. If the default file is missing or invalid it fails closed and blocks. |
| Rule ID | The short code in a refusal message, for example `DEF-SYS32`, `SHP-POWER` or `WIN-REGEDIT`, naming the rule that stopped the action. |
| Resolved path | The real full path after expanding short 8.3 names, trailing dots and spaces, links, junctions and namespace prefixes. A refusal message shows it. |
| Approval mode (FreeDive) | Ask (every action waits for Keep), ask once per kind per chat, or auto. The site defaults to ask. |
| Bridge service (FreeDive) | The local service on a guarded loopback port that runs the helper and owns the off-by-default toggle, consent, deny list and approvals. |
| Fake helper | A test stand-in for FreeDive that has no screen and no real input. It proves the wrapper without touching the desktop. |
| Emergency stop | Esc pressed twice within one second, or the big Emergency stop button in the Computer Use panel. It stops every running computer action at once and tells the model the stop came from the user. |
| Do-not-touch list | The user's own list of window titles, folder names, full paths and drives where computer use must never click, type or read. It lives in `config/computer-scope.json`, ships empty, and is checked before every action. |
| Computer Use panel | The side panel in 02 Chat and 02 Coding opened by the Computer Use button: Emergency stop, on/off status, current window name, read-only switch, computer action count, Carry on and the per-chat action log. |
| Computer action log | The per-chat list of computer actions with time, action, what was clicked or typed, window, whether it was allowed and how it was approved; newest first, with Save log to a text file. |
| Read-only mode | A computer-use setting where BubbaAI may look and read the screen but never click or type. |
| Step limit (computer use) | The most computer actions in a row (`maxActionsInARow`) before BubbaAI must ask the user to carry on. The user allows more with Carry on. |
| Screenshot limit | The most screenshots kept per chat (`maxShotsPerChat`) and the least time between two shots (`minShotIntervalS`). Old shots are deleted and all shots go when the chat is deleted or the service stops. |

| Agent Hub | Tab 04 Agents of the local website (pass 105; tab 10 before pass 111). Holds eight preset agents, their files, model picks and reasoning tiers, an editor and a chat box for one agent at a time. See [[Agent Hub]]. |
| Agent | A saved helper in the Agent Hub: a prompt file plus a model pick and a reasoning tier. It is not a new model. |
| `agents.md` | The system text file of one agent, stored at `website\data\agents\<id>\agents.md`. It tells the agent its role, its job and how to answer. |
| Template text | The shipped starter text of an agent. An agent whose file still matches its template counts as "still on template text". |
| Template badge | The small "!" badge on the Agents tab and on each agent row while that agent is still on template text. It clears for an agent once its text is edited, and hides on the tab when every agent has been edited. |
| Reset to template | The button that puts one agent's `agents.md` text back to its template and its model pick and tier back to the defaults. |
| Sub-agent | An agent picked in the composer row of 02 Chat or 02 Coding (Agent pick list, None by default) and sent as `subagent` with the chat, coding chat or mission start. The agent's own model and reasoning tier apply. |
| Sub-agent fallback | When the Agent Hub has no agents or the picked agent id is not found, the server uses the current model plus the built-in template and says so in the reply meta line. |
| Token counter | The one service every caller reports token use to (pass 105, `scripts/token_counter.py`). If it uses tokens at all, it gets tracked. See [[Token Usage Counter]]. |
| Usage row | One line in `website\data\usage\usage.jsonl` with source, model, agent, prompt tokens, answer tokens, total tokens, time, whether the number was reported or estimated, and the estimate note. |
| Reported number | A token count taken from the model server's own `usage` block (`reported: true`). |
| Estimated row | A usage row with no model usage block (`reported: false`). It is marked `est.` in the tables and carries a short note; prompt characters divided by four is one estimate. |
| WORK group | The usage group for everyday work: Chat, Agents, Sub-agents, Coding, Tools, Missions, Browser. It never mixes with SEPARATE. |
| SEPARATE group | The usage group for tests and training: Benchmarks, Judge, Fine-Tuning. It never mixes with WORK. |
| Usage card | The card in Settings > Usage that shows RAM, disk free and backups beside the time window dropdown and the two group tables. |
| Time window | The Usage dropdown with 1 Day (default, on top), 7 Days, 14 Days, 30 Days and Total (bottom). It filters rows by time stamp. |
| Settings tab | Tab 05 Settings of the local website (pass 105 and 111; tab 11 before pass 111). It edits every config value, shows the Usage card, holds the local server presets, the Appearance and themes card, and the moved Folders, Fine-tuner and Benchmarks sections. |
| Config row | One setting in Settings: plain-word explanation, config key, file it lives in, current value, Save, Reset to default and an inline reason if the value is refused. |
| Collapsible section | One of the 13 Settings config groups (General, Models, Endpoints, Chat, Coding, Agents, Tools, Memory, Missions, Benchmarks, Fine-Tune, Backups, Advanced) or one of the moved page sections (Folders, Fine-tuner, Benchmarks, Services, Graph), closed by default and opened by a click. |
| Reset to default | The button on a config row that writes the shipped default value back for that one setting. |
| Export settings | The Settings button that writes every setting into one JSON file; API keys are not included. |
| Dry-run import | The Settings import preview: it lists what would change, what is the same and what would be refused with a reason, and writes nothing until Apply is pressed. |
| Local server preset | One-click server entries in Settings: Ollama 11434, LM Studio 1234, llama-server (try 9931 then 8080), vLLM 8000 and a custom entry. They reuse the endpoint store from 04 Models. |
| Loopback scan | The Settings Scan button: it checks the standard local ports on 127.0.0.1 and lists the model ids each answering server returns. No key is needed for a local server. |
| Reasoning level | A named amount of thinking a model can do, for example Low, Medium, High or Ultra. Pass 105b shows only the levels a model really has. See [[Model Reasoning Levels]]. |
| Model card (reasoning metadata) | The per-model record in `config/model-cards.json` (or llama-swap `/v1/models` metadata) that can name a model's levels, its true top level and whether extras are allowed. |
| Plain list (endpoint reasoning) | The fallback reasoning list (low, medium, high, ultra by default) shown when an chat-completions compatible endpoint does not say which levels its model has. It is marked as a plain list, not as fact. |
| True top level | The highest reasoning level a model really has (for example `ultra` for the shipped local models). On the Bubba tier the model runs at this level. |
| Bubba extras | Work added on top of the model's true top level on the Bubba tier: agent loop, self-check, review pass, sub-agents, widest memory and graph. Shown only when the source allows extras. |
| Token limit | The optional per chat, per agent or per mission stop line in tokens. Empty means off; with a number set, the turn pauses when usage reaches it. See [[Token Limits and Resume]]. |
| Limit pause card | The card that appears at the token limit with the numbers used and four choices: Continue, Switch to another model, Use Bubba to continue, Save current state until I resume. |
| Saved resume state | The record written by Save current state: goal, done, in progress, next step and to-do list, stored in `website\data\usage\resume_state.json`. A later `continue` resumes and names it. |
| Max concurrent agents | The most agents that may run at the same time for a source (local 2, endpoint 32, Bubba 1 by default) or for one agent (per-agent override). Extra agents wait in a queue. See [[Agent Concurrency and Resource Guard]]. |
| Resource guard | The check of GPU VRAM in use, GPU utilisation and system RAM before a new local or Bubba agent starts. At a threshold the agent is queued instead of started. |
| Agent run panel | The compact panel in 02 Chat and 02 Coding that lists running and queued agents with model, state, Stop and Stop all; hidden when nothing is running. |
| FreeDive orchestrator | FreeDive acting as a planner when its toggle is on and consent is given: it splits a goal into steps and delegates them to Agent Hub agents or FreeDive tools, with compact rows in chat. Unavailable when FreeDive is off. |
| Delegated row | One small chat row for an orchestrated step: which agent, which model, what it did and its status. |
| Skill | A saved instruction pack under `website/data/skills/` that loads into the prompt when a task matches its name, description or keywords. See [[Skills]]. |
| Skills badge | The small label beside a skill in the "/" menu that marks it as a skill, not a slash command. |
| Skill attach cap | The most skills one message may carry, set by `skills.max_attach` in `config/website.json` (default 3). Manual picks go first. |
| Skill source | How a skill attached to a message: `manual` (picked by hand) or `auto` (matched from the message text). Usage rows store it with the skill names. |
| Fetch mode | The browser level that needs nothing installed: a page is downloaded with the Python standard library and turned into clean title, text and links. |
| Debug port | A local control port on 127.0.0.1 that an installed Chromium-based browser opens so the browser service can send it page actions. |
| Headless | A browser running with no visible window; used for the built-in browser so pages open inside the site. |
| Browser session | The one browser view that belongs to one chat; it is closed with the chat, with Stop or when the site stops. |
| Browser panel | The side panel in 02 Chat and 02 Coding opened by the Browser button: page picture, address, last action and Stop. |
| Browser kind | The usage row marker `kind: browser` on browser tool calls under the Browser source. |
| Uploadable theme | A theme pack (zip or folder with `theme.json` and optional fonts and images) imported in Settings > Appearance. It appears in the Appearance theme list beside the six built-ins and can be exported again. See [[Themes]]. |
| Theme slot (style role) | A named typed value in a theme file, one of 80 style roles in 11 groups (for example `bg.canvas`, `radius.sm`, `radius.md`, `border.width`, `font.ui`, `text.main`). Each role has a plain-word label and a type: colour, size, number, font or choice. |
| Add Model | The button at the bottom of the Chat and Coding model pickers (pass 131a) that adds a GGUF file, a folder of GGUFs, a local model server, or a remote chat-completions compatible endpoint. |
| Front-door swap / model mapping | The mapping from an app model id to a source model id (`POST /api/model-sources/map`). A request that names the app model id is sent to the mapped model through the one llama-swap front door on port 8080. |
| Role preset | One of 14 agent roles (Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker, Researcher, Planner, Docs Writer, Data Analyst, Designer, Debugger) that fills a role template in `agents.md`. |
| Role template | The text for a role: Job, What to check, What not to do, How to report, When to hand back, plus general memory, J-Space, graph and extras guidance. |
| Legacy page link | An old hash such as `#folders`, `#finetune` or `#benchmarks` that now opens the matching section inside Settings. |

## Pass 142u: current terms (2026-12-29)

The words below were missing from the list. Each one is defined in plain words and points to the note that uses it.

| Word | Plain meaning |
| --- | --- |
| Trashcan (Skills delete) | The small trashcan button beside a skill box or MCP server box (pass 142r). The first click turns it red and asks for a second click to confirm; the second click deletes that skill or server. Clicking elsewhere, pressing Escape or moving to another box resets it. See [[Skills]]. |
| SkillsLLM | A public skill search service (skillsllm.com) whose free search API the Skills Marketplace can query for extra skill cards (pass 141g). The website backend makes the call; the API needs no key, the results are cached for 60 seconds, and rate limits get one short retry. See [[Skills]]. |
| Wallpaper | A background picture behind the page, chosen in Settings > Appearance from the theme editor (theme schema v2). See [[Themes]]. |
| Context limit | The largest context window (input plus output tokens) a model may use, saved per model in `website/data/model-sources/context-limits.json`. Key forms are `front:<app id>`, `local:<model id>` and `endpoint:<base url>/v1|<model id>`; lowest allowed value 256, highest 10,000,000. See [[Context Limits and GGUF Scan]]. |
| Model source | Any place a model comes from: a shipped front-door model, a local GGUF file or folder, a local model server, or a remote endpoint. Sources are recorded in `website/data/model-sources/registry.json` and mapped in `model-map.json`. See [[Add Model, Model Mapping and Swap]]. |
| NDJSON | Newline-delimited JSON: one small JSON object per line. `POST /api/chat/stream` answers with `Content-Type: application/x-ndjson`: `{"type":"delta","text":...}` lines while the reply grows, then one `{"type":"done","result":...}` line, or an `{"type":"error",...}` line. See [[Chat Loop and Streaming]]. |
| Serving key | The optional password that protects the llama-swap front door on 8080. It looks like `sk-` plus 32 hex characters, lives only in the untracked file `config/serving-auth.json`, and clients send it as `Authorization: Bearer <key>`. See [[Serving Front Door and API Key]]. |
| First start | The one-time setup wizard in `scripts/first_start.py` that runs before the stack starts. It asks for a data folder and offers to install the pinned Python packages, then writes the answers to `config/setup.json` (`first_start_done: true`). Later starts ask nothing. See [[Decision - Paths and Setup]]. |
| Diagnostic | A plain check or report that helps find why something is not working, such as a service `GET /health` answer on 8080, 8084, 8087, 8088, 8089 or 8090, or a test output line that names the failing part and the next step. See [[Server and Ports]]. |
| Public-style suite | A benchmark suite built in the style of a public benchmark, stored under `benchmarks/data/` and run by `scripts/public_suites.py`. Three public-style suites ship with 6 sample and manifest files; they are not the official data. See [[Public-Style Suites]]. |
| Auto-merge | After a completed fine-tune run, the trainer merges the new adapter into a ready model and can swap one active model per part in one step (pass 57, on by default), keeping snapshots and Rollback under `backups/auto-merge`. |
| PEFT | Parameter-Efficient Fine-Tuning: the Python library (`peft` 0.22.0 in the trainer Python) that adds small trainable adapter matrices (LoRA) to a frozen base model. See [[Own Trainer Design]]. |
| Served model name | The model id that the front door on 8080 answers to in `/v1/models` and accepts in a chat request. It can be a shipped app id (for example `bubba-4b`), a mapped id or an alias. See [[Models and Endpoints]]. |
| Slot alias | A second name for a llama-swap model entry, added with `--alias <app id>` and the YAML `aliases:` list by `scripts/front_door_config.py`, so the front door accepts both the source model id and the app id. `includeAliasesInList` makes aliases show in `/v1/models` too. See [[Add Model, Model Mapping and Swap]]. |
| Reply branch | A saved copy of a chat taken before an edit or resend: a JSONL file under `website/data/chat/branches/` for Chat, or `website/data/coding/chat/branches/<project id>/` for Coding, named `<chat id>.<stamp>.<hex>`. Restore puts that copy back. See [[Edit Resend, Branches and Reply Versions]]. |
| Leak check | The Fine-tuner guard that compares every dataset row with public benchmark prompts and answers before a run. The official benchmark files do not ship; fetch them with `scripts\fetch_public_benchmarks.py`. The guard fails closed until they exist. See [[Fine-tune Data Guard and Leak Check]]. |
| Threat model | A short list of what could go wrong and which guard stops it. Here the guards are listed in [[Server and Ports]] and [[Serving Front Door and API Key]]: loopback bind only, Host and Origin checks, JSON required on POST, the `data/` folder blocked, and the serving key kept out of the tracked config. |
| CSRF | Cross-Site Request Forgery: a trick where another website makes your browser send a request to this local site. The website refuses POSTs unless the Origin is its own page on 8089 and the Content-Type is `application/json`; see [[Server and Ports]]. |
| Message queue | A numbered list of messages waiting while a reply runs is shown under the composer in Chat and Coding (pass 142g). Remove deletes one item; the first queued message sends by itself when the reply finishes; the list is kept in browser storage under `bubba-msg-queue-chat-v1` and `bubba-msg-queue-coding-v1`. See [[Message Queue]]. |
| Pinned folder | A coding project folder pinned to the top of the history list so it stays first. The pin is saved in the project record and the page shows a "Pinned folder:" notice. See [[Coding Projects and File Tree]]. |
| Attachment (file attachment) | A file added to a chat message: text and code files up to 256 KB each, images up to 1 MB each, at most 10 files and 1.5 MB per message (pass 142h). Stored under `website/data/attachments/<attachment id>/` and placed in the prompt with clear begin and end markers. Images are saved but the model cannot read them yet. See [[Chat Attachments and Images]]. |
