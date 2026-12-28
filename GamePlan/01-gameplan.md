# 01 — GamePlan: Bubba 4B Ultra Hybrid (draft 4)

Date: 2026-12-17. Status: **draft 4** (revision after [[03-audit-1]], [[04-research-1]], [[06-audit-2]] and [[07-audit-3]]; mrbubba's draft 4 decision: the build is new). Related: [[00-END-GOAL]], [[02-names]], [[VaultTeaching]], [[SuggestedBase]], [[benchmarks]].
This is the working plan. The end target is in [[00-END-GOAL]]. Every number is labelled **measured** (a cited third-party RTX 3060 12 GB run), **estimate**, or **mrbubba machine fact** (given by mrbubba for this PC on 2026-12-17). Estimates come from the reports in `E:\Bubba\BaseResearch\` or from `04-research-1.md`. Where a source has no number, this plan says **no estimate**.

## 1. What we are building

**System name: Bubba 4B Ultra Hybrid** (mrbubba's choice, 2026-12-17; see [[02-names]]).

**mrbubba's rule, quoted (2026-12-17):** "keep 4b and a small drafter loaded, and swap ornith in when you need heavy coding. same for your memory, j-space and graph systems, they work over the model through the server, so they cost no extra weights."

**mrbubba's decision (draft 4), quoted:** "dont worry about anything in the old one, We are making a completely new". So the build is new. `E:\bubba.rar` is the old archive: it is left packed and not used. No old part, file or data is restored.

**Wanted:** coding, agentic workflow and tool usage as the main skills. Memory, J-Space and graph systems on top. A 256k context option. The most tokens per second that fits the RTX 3060 12 GB. Sidecars allowed.

### Words used in this plan

| Word | Plain meaning |
| --- | --- |
| Model | A trained file of numbers that reads text and writes a reply. |
| Token, tok/s | A token is a small piece of text (about 3/4 of a word). tok/s = tokens per second = output speed. |
| Context, k | All the text a model can see at one time, measured in tokens. 4k = 4,000 tokens; 256k = 256,000 tokens. |
| Main brain | The model that answers most requests. Here: Bubba 4B. |
| Drafter, speculative decoding | A small model that guesses the next tokens ahead. The main model checks the guesses in one pass. This is "speculative decoding": it can raise speed without changing the answer. |
| Router | A small model (or a rule) that reads a request and picks the path or the tool. |
| Sidecar | An extra model that is loaded only when a task needs it. |
| Swap-in | Unload one model from the GPU and load another in its place. |
| Proxy | A program that sits in front of other servers. Clients use one address; the proxy sends each request to the right server. |
| llama-swap | A small local proxy that loads and unloads model servers on demand behind one web address. |
| Dense / MoE | Dense = every parameter runs for every token. MoE (mixture of experts) = many expert blocks exist, only a few run per token. |
| VRAM / RAM | VRAM = memory on the graphics card (GPU). RAM = main computer memory. |
| SMs | Streaming multiprocessors: the GPU's work units (its cores). |
| KV cache | The memory a model keeps for the text it has read so far. It grows with context. |
| fp16, q8_0 | fp16 = 16-bit storage (normal precision). q8_0 = 8-bit storage (about half the size, slightly less exact). |
| Quant / quantization (Q4_K_M, Q8_0) | Storing the model numbers at lower precision to use less memory. "Quant" is the short word for a quantized model file. Q4_K_M is about 4 bits per weight, medium quality ("K-quant medium"). Q8_0 is 8 bits per weight, more exact. |
| Tokenizer | The part that splits text into tokens. Two models with the same tokenizer make the same tokens, which a drafter needs. |
| Acceptance (rate) | The share of draft tokens the main model accepts in one check. A higher rate gives more speed gain. |
| GGUF, llama.cpp | GGUF = one-file model format. llama.cpp = the program that runs it on this GPU. llama-server is its local server. |
| MTP | Multi-token prediction: a built-in head inside a model that guesses several tokens ahead. It needs no second model. |
| Server | A local program on `127.0.0.1` (this PC only) that offers the models and tools. |
| Endpoint | One address (a URL path) on the local server that offers one function, for example `/v1/embeddings` for embeddings. |
| Health check | A small test request that shows a server is up and ready (for example the `/health` address). |
| chat-completions compatible | Speaks the same API format as the cloud API vendor's server (for example `/v1/chat/completions`), so existing clients and tools can use it. |
| Tool call (function call) | The model asks the server to run a function (for example "search memory") and gets the result back. |
| MCP | Model Context Protocol: a standard way to give a model tools as small server programs. |
| YAML | A plain-text config file format. It uses indentation and lines like `key: value`. |
| TTL (time to live) | A timer. llama-swap unloads a model after it sits idle for the TTL time. |
| LRU (least recently used) | A rule that unloads the model that has been idle the longest. |
| Hot path | The steps that run on every normal request (here: routing and answering). Extra delay there is felt on every request. |
| nvidia-smi | NVIDIA's command-line tool. It shows which programs use the GPU and how much VRAM each one uses. |
| SHA-256 | A one-way fingerprint of a file. If one byte changes, the fingerprint changes. Used to prove a file is unchanged. |
| Delta | The change in an amount between two readings (for example, VRAM delta = VRAM after minus VRAM before). |
| XML | A text format with tags like `<tag>...</tag>`. Here: tool calls printed as tagged text instead of the normal tool-call format. |
| Prefill | A request that gives the start of the assistant reply and asks the model to continue it. |
| Stack overflow | A crash when a program runs out of its small working memory (the stack), for example when a long prompt makes the tokenizer call itself too many times. |
| CUDA | NVIDIA's software layer that lets programs use the GPU. |
| GDN (Gated DeltaNet) | A linear-attention layer type. It keeps a small fixed memory instead of a growing cache. |
| PLE (per-layer embeddings) | Extra lookup tables that add parameters but little work per token. |
| YaRN | A config setting that stretches the context window past the trained length. Quality past the trained length is not validated. |
| mmproj (projector) | A small extra file that turns images (or audio) into tokens the model can read. |
| Embedding model, reranker | An embedding model turns text into number lists so similar text can be found. A reranker re-orders the found text by relevance. |
| J-Space | The project's workspace service. The model writes steps and scratch reasoning there and can reuse them in later steps. |
| Six linked tiers | The six storage layers of the memory system. The new build implements them in Phase 5. |
| Old archive | `E:\bubba.rar`: one file that holds the old project packed together. It is left packed and not used (the build is new). |
| Graph RAG | Search that follows the links in the knowledge graph to gather context for the model. |
| LoRA / QLoRA | Light training that updates a small set of extra weights instead of the whole model. QLoRA is the 4-bit low-memory form. Not part of this plan's phases. |
| Benchmark names | LiveCodeBench = coding test. SWE-bench Verified / Pro = real-world repo coding tasks. Terminal-Bench = terminal tasks. GPQA = hard science questions. MMLU-Pro = general knowledge. TAU2-Bench = tool and agent tasks. BFCL = tool-calling test. AIME24 = math contest. HLE = hard general questions. AA-LCR and LongBench v2 = long-context reading tests. MTEB = embedding quality test. |

### The shape

- **Always loaded at 4k (default):** Bubba 4B (main brain, 3.7 GB estimate) + the drafter slot model (Bubba 0.8B first: 1.4 GB estimate) = **5.1 GB estimate**. The memory pair (Bubba Embed 0.6B + Bubba Rerank 0.6B, about 1.3 GB estimate) brings it to **6.4 GB estimate** when the memory service runs. (Simple sums from `Qwen_Qwen3.5-4B.md` §5, `Qwen_Qwen3.5-0.8B.md` §5, `04-research-1.md` §1.)
- **Drafter slot (one setting):** `drafter.model` in one config file picks Bubba 0.8B (Q4 file 0.533 GB, 1.4 GB at 4k estimate) or Bubba 2B (Q4 file 1.28 GB, 2.2 GB at 4k estimate) or another small model with the same tokenizer. Changing the setting needs no other edit. See §4.6.
- **Swaps in:** Bubba 9B (Ornith-1.5-9B) for heavy coding. It loads either beside Bubba 4B at short context (10.36 GB estimate, tight) or alone for long context (128k 10.83 GB tight estimate; 256k with `q8_0` KV 10.83 GB tight estimate, untested). Swapping is run by **llama-swap** with groups (§4.2).
- **Over the server, no model weights:** memory, J-Space, graph, the swap manager (llama-swap) and the website use RAM and disk, not VRAM weights.
- **256k option:** Bubba 4B at 256k with `q8_0` KV (7.9 GB estimate) + the slot model (Bubba 0.8B) at short context as router only (1.4 GB estimate) = **9.3 GB estimate**. Separate drafting does not fit at 256k (4B 7.9 + 0.8B at 256k 4.6 = 12.5 GB estimate), because a separate drafter must read the same context as the main model. At 256k, drafting uses Qwen3.5's built-in MTP head (`--spec-type draft-mtp`) if the build supports it, or runs plain. The memory pair runs on CPU/RAM at 256k (9.3 + 1.3 = 10.6 GB estimate is tight on GPU).
- **Services (new build):** the server (llama-swap + llama-server) and engine (llama.cpp with CUDA), memory (six linked tiers, unified graph, Graph RAG), J-Space, graph knowledge, trainer website and vault are built new in this plan (see §7, Phases 0–8). The old archive `E:\bubba.rar` is left packed and not used.

## 2. Hardware and VRAM budget

| Item | Value | Source |
| --- | --- | --- |
| OS | Windows 10 | `ibm-granite_granite-4.0-h-tiny.md` header; mrbubba machine fact |
| CPU | Intel i5-6600K (4 cores) | `SuggestedBase.md` header; `ibm-granite_granite-4.0-h-tiny.md` header |
| RAM | 32 GB; limit 60% = 19.2 GB | report headers; 60% limit = mrbubba rule; 32 × 0.60 = 19.2 |
| GPU | RTX 3060 12 GB, 28 SMs, CUDA 13.5 | `SuggestedBase.md` header (12 GB, 28 SMs); `ibm-granite_granite-4.0-h-tiny.md` header (CUDA 13.5) |
| Usable VRAM | 11.0 GB (estimate) | `ornith-ai_Ornith-1.5-9B.md` §5; `google_gemma-4-12B-it.md` §5 |
| E: | 2 TB HDD (main disk) | mrbubba machine fact |
| F: | 256 GB SSD (only if needed) | mrbubba machine fact |
| Storage | folder layout from `config/paths.json` | shared paths file |

Draft 1 cited a "brief" file for these facts. No such file is in the repo. Draft 2 marks the rest as **mrbubba machine facts (2026-12-17)**: Windows 10, E: 2 TB HDD, F: 256 GB SSD, 60% RAM cap, 3 Ultra + 3 High chats, 1-hour session cap. Hardware facts also appear in the report headers above. Draft 4 adds a **shared layout rule**: all app folders come from `config/paths.json`, and the default layout keeps everything inside the project folder.

All VRAM totals below are **estimates** from the model reports: weights + KV cache + state + runtime overhead. No model has been loaded on this PC yet.
**Method note:** each model total already contains its own runtime overhead. The overhead is **0.5–0.8 GB per report**: about 0.5 GB (`google_gemma-4-E4B-it.md` §5), 0.7 GB (`ornith-ai_Ornith-1.5-9B.md` §5), 0.8 GB (most reports; 0.8 GiB in `tiiuae_Falcon-H1R-7B.md` §5). Paired rows add two model totals, so they count two overheads. That over-states VRAM (conservative); real use may be lower.
**Units:** reports mix GB (10^9 bytes) and GiB (2^30 bytes). Tables keep the report's unit and write GiB where the report did (Falcon rows).

### What stays loaded at 4k (short context)

| Setup | Loaded | Sum (GB, estimate) | Fits 11.0 GB? | Source |
| --- | --- | --- | --- | --- |
| Fast chat and agent (default) | Bubba 4B 3.7 + drafter slot: Bubba 0.8B 1.4 | **5.1** | Yes | `Qwen_Qwen3.5-4B.md` §5 + `Qwen_Qwen3.5-0.8B.md` §5; simple sum |
| Default + memory pair | Bubba 4B 3.7 + Bubba 0.8B 1.4 + Bubba Embed 0.6B + Bubba Rerank 0.6B 1.3 | **6.4** | Yes | reports + `04-research-1.md` §1; simple sum; confirm in Phase 5 load test |
| Same, with Bubba 2B in the drafter slot | Bubba 4B 3.7 + Bubba 2B 2.2 | **5.9** | Yes | `Qwen_Qwen3.5-2B.md` §5; simple sum |
| 2B slot + memory pair | 3.7 + 2.2 + 1.3 | **7.2** | Yes | `Qwen_Qwen3.5-2B.md` §5 + `04-research-1.md` §1; simple sum |
| Default + memory upgrade pair | 5.1 + memory upgrade pair 3.1 (Bubba Embed 4B 2.5 + Bubba Rerank 0.6B 0.64) | **8.2** | Yes | `04-research-1.md` §1; simple sum; test later |
| Heavy coding, short context | Bubba 4B 3.7 + Bubba 9B (Ornith) 6.66 | **10.36** | Tight | `ornith-ai_Ornith-1.5-9B.md` §5 + `Qwen_Qwen3.5-4B.md` §5; simple sum |
| Ornith alone | Bubba 9B 6.66 | **6.66** | Yes | `ornith-ai_Ornith-1.5-9B.md` §5 |
| Ornith alone at 128k | Bubba 9B 10.83 | **10.83** | Tight | `ornith-ai_Ornith-1.5-9B.md` §5 (a measured RTX 4070 12 GB run used 10.7 GB at 131k) |
| Ornith alone at 256k, `q8_0` KV | Bubba 9B 10.83 | **10.83** | Tight; untested estimate | `ornith-ai_Ornith-1.5-9B.md` §5 |

### What stays loaded at 256k

| Setup | Sum (GB, estimate) | Fits 11.0 GB? | Source |
| --- | --- | --- | --- |
| Bubba 4B at 256k, `q8_0` KV (7.9) + drafter slot (Bubba 0.8B) at short context as router only (1.4) | **9.3** | Yes | `Qwen_Qwen3.5-4B.md` §5 + `Qwen_Qwen3.5-0.8B.md` §5; simple sum. Plan decision: slot stays loaded, router only. |
| Bubba 4B alone at 256k, `q8_0` KV | **7.9** | Yes | `Qwen_Qwen3.5-4B.md` §5 |
| Above default (9.3) + memory pair on GPU (1.3) | **10.6** | Tight | `04-research-1.md` §1; simple sum. Plan default at 256k: memory pair on CPU/RAM, not GPU. |
| Above default (9.3) + memory upgrade pair on GPU (3.1) | **12.4** | No | `04-research-1.md` §1; simple sum |
| Bubba 4B + slot model during drafting, both at 256k | **12.5** | No | `Qwen_Qwen3.5-4B.md` §5 + `Qwen_Qwen3.5-0.8B.md` §5; simple sum (7.9 + 4.6). A separate drafter reads the same context; cannot draft at 256k. |
| Bubba 4B at 256k, fp16 KV | **12.2** | Tight / no | `Qwen_Qwen3.5-4B.md` §5 |
| Bubba 4B + Ornith at 256k | **18.73** | No | 7.9 + 10.83; simple sum |

### Services and memory models (services: RAM and disk; memory models: small extra models)

- Memory service, J-Space service, graph service, llama-swap, website, vault: 0 GB extra VRAM weights. They cost RAM (stay under 19.2 GB total with Windows and the server) and disk (E:).
- **Memory models (chosen in `04-research-1.md` §1):**
  - **Bubba Embed 0.6B** = Qwen3-Embedding-0.6B (Apache 2.0, Q8_0 file about 0.64 GB; 32k context, up to 1024 dims; MTEB multilingual 64.33 self-reported).
  - **Bubba Rerank 0.6B** = Qwen3-Reranker-0.6B (Apache 2.0, Q8_0 file 639 MB; MTEB-R 65.80 self-reported).
  - Pair: **about 1.3 GB total (estimate; sum of file sizes, runtime overhead not measured)**. They run in llama.cpp with `--embedding` (endpoint `/v1/embeddings`) and `--rerank` (endpoint `/reranking`) ([llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)).
  - At 4k the pair fits beside 4B + slot model: 5.1 + 1.3 = **6.4 GB estimate**. At 256k the plan default is to run the pair on CPU/RAM (no VRAM) or only at short context: 9.3 + 1.3 = 10.6 GB estimate is tight on GPU.
  - Upgrade pair: **Bubba Embed 4B** = Qwen3-Embedding-4B (Apache 2.0, Q4_K_M file about 2.5 GB; MTEB multilingual 69.45 self-reported) + Bubba Rerank 0.6B = **about 3.1 GB total (estimate)**. Test later; at 256k it does not fit on GPU with Mode D (12.4 GB estimate).
  - Embedding and reranker speed in tok/s: **not found** in research. Measure in Phase 5.
  - **Gate:** the memory phase (Phase 5) is blocked until a real load test confirms this budget on this PC.
- Sources for the memory models: `04-research-1.md` §1 ([Qwen3-Embedding-0.6B GGUF](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF), [Qwen3-Reranker-0.6B GGUF](https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF), [Qwen3-Embedding scores](https://github.com/QwenLM/Qwen3-Embedding)). Alternative pair if the first choice fails: bge-m3 + bge-reranker-v2-m3, about 1.8 GB, MIT + Apache 2.0.

### Budget notes

- Vision projector memory is not measured. Estimates: Bubba 4B adds 0.5–1.5 GB (`Qwen_Qwen3.5-4B.md` §5); Bubba 0.8B adds 0.3–1.0 GB (`Qwen_Qwen3.5-0.8B.md` §5); the Ornith projector file is 0.92 GB (`ornith-ai_Ornith-1.5-9B.md` §4); Bubba 4.5B projector 0.99 GB BF16 / 0.56 GB Q8_0 (`google_gemma-4-E4B-it.md` §4); Bubba 12B projector 0.18 GB (`google_gemma-4-12B-it.md` §4). A vision request at 4k with Bubba 4B may need up to about 5.2 GB total (estimate).
- The 256k budget figures for Bubba 4B are for text only (`Qwen_Qwen3.5-4B.md` §5). A vision request adds the projector (0.5–1.5 GB, estimate, not measured). Test this in Phase 2.
- The tight rows need a real test (Phases 2–4). The fallback rules in §4.5 cover a failed load.
- At 128k with both 4B + 0.8B: 4B is about 7.9 GB estimate (2.74 weights + 4.29 KV + 0.05 state + 0.80 overhead; sum of report parts, the report does not state a 128k total; `Qwen_Qwen3.5-4B.md` §5) + 0.8B 3.0 GB = ~10.9 GB estimate, tight. Test in Phase 3.

## 3. The model roster

All VRAM at 4k values are **estimates** (no model loaded on this PC yet). File sizes come from each report's §4 (or `04-research-1.md` §1 for memory models). Speed cells say **measured (third-party)** or **est** (estimate).

| Bubba name | Upstream model | Params | Licence | Context | File size (GB) | VRAM at 4k (GB unless GiB stated, est) | Speed (tok/s, output; measured third-party or est) | Role: when it is used | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Bubba 4B** | Qwen3.5-4B | 4.66B dense | Apache 2.0 | 262,144 native; YaRN config to 1,010,000 (quality not validated) | 2.74 Q4_K_M | 3.7 est | 4k: 77–95 **measured**; 32k: 61–75 est, 68.1 **measured** (third-party) inside (report text; its summary line says 60–75); 128k: 32.7 **third-party measured**, experimental (llama-bench, q4_0 KV); 256k: **no estimate** | Main brain. Default for chat, planning, tools, vision, 256k reading. | `Qwen_Qwen3.5-4B.md`; `04-research-1.md` §5 |
| **Bubba 0.8B** | Qwen3.5-0.8B | 0.87B dense | Apache 2.0 | 262,144 native | 0.533 Q4_K_M | 1.4 est | 4k: 200–350 est; 32k: 150–260 est; 128k and 256k: **no estimate** | Drafter slot (first choice) and router. Non-thinking mode. | `Qwen_Qwen3.5-0.8B.md` |
| **Bubba 2B** | Qwen3.5-2B | 2.27B dense | Apache 2.0 | 262,144 native | 1.28 Q4_K_M | 2.2 est | 4k: 120–200 est; 32k: 100–170 est; 128k and 256k: **no estimate** | Drafter slot alternative and router; fallback main brain. | `Qwen_Qwen3.5-2B.md` |
| **Bubba 9B** | Ornith-1.5-9B | 9.65B dense | MIT | 262,144 native; YaRN ×4 to ~1M | 5.78 Q4_K_M (5.38 GiB) | 6.66 est | 4k: ~40–50 est (scaled real runs 45–53); 32k: **no estimate**; 128k: 23.2–28.6 est (Q8 KV 29.5–36.3 est); 256k with Q8 KV: 23.2–28.6 est | Coding swap-in sidecar; hard agentic coding, tools, reasoning. | `ornith-ai_Ornith-1.5-9B.md` |
| **Bubba Coder 7B** | Qwen2.5-Coder-7B-Instruct | 7.62B dense | Apache 2.0 | 32,768 native (YaRN 131,072 flagged as a conflict) | 4.68 Q4_K_M | 5.7 est (32k 7.4 est) | 4k: 65–72 **measured** (69.3); 32k: 36–46 est; 128k with q8 KV: 25–35 est (context disputed; test first) | Optional light code helper at 32k. | `Qwen_Qwen2.5-Coder-7B-Instruct.md` |
| **Bubba 4.5B** | Gemma 4 E4B | 8B total PLE / 4.5B effective, dense | Apache 2.0 | 128K | 4.98 Q4_K_M | 5.6 est (128k 7.7 est) | 4k: 50–80 central est (46–57 full file / 70–100 active path est); 128k: 33–40 / 45–65 est | Optional sidecar: audio (Bubba 4B has no audio) and vision helper. | `google_gemma-4-E4B-it.md` |
| **Bubba 12B** | Gemma 4 12B Unified | 11.95B dense | Apache 2.0 | 256K | 7.12 Q4_K_M | 8.32 est (128k 10.40 est; 256k tight 10.40 est or 10.24 est with Q8 KV) | 4k: 31–38 est (43–84 est with MTP); 32k: 30–37 est; 128k: 27–34 est; 256k: 24–30 est | Optional high-quality multimodal + 256k sidecar. Needs almost the whole card. | `google_gemma-4-12B-it.md` |
| **Bubba 7B A1B MoE** | granite-4.0-h-tiny | 7B total / 1B active, MoE | Apache 2.0 | 128K trained (no 256k) | 4.23 Q4_K_M | ~5.0 est (128k ~6.0 est) | 4k: ~150–280 est (raw 257–316); 32k: ~120–220 est; 128k: ~80–130 est | Optional long-context memory worker up to 128k. | `ibm-granite_granite-4.0-h-tiny.md` |
| **Bubba Reasoner 7B** | Falcon-H1R-7B | 7.59B dense | Falcon-LLM Licence | 256K (about 128k fits on the card) | 4.598 Q4_K_M (4.28 GiB) | 5.38 GiB est at 4k; 32k 6.59 GiB est; 128k 10.71 GiB est; 256k 16.21 GiB est (no fit) | 4k: 49–60 est; 32k: 39–47 est; 128k: 22–27 est | Optional reasoning helper. Weak agentic/tool scores. | `tiiuae_Falcon-H1R-7B.md` |
| **Bubba Translator 7B** | tencent/Hy-MT3-7B | 7.50B dense | Apache 2.0 | 8,192 recommended | 5.15 Q4_K_M | 6.5 est | 4k: ~41–51 est; 8k: ~38–46 est | Optional translator tool only. | `tencent_Hy-MT3-7B.md` |
| **Bubba Embed 0.6B** | Qwen3-Embedding-0.6B | 0.6B dense | Apache 2.0 | 32k; up to 1024 dims | 0.64 Q8_0 | no estimate alone; pair ~1.3 GB est (overhead not measured) | no estimate (speed not found; measure in Phase 5) | Memory embedder. | `04-research-1.md` §1 |
| **Bubba Rerank 0.6B** | Qwen3-Reranker-0.6B | 0.6B dense | Apache 2.0 | not found | 0.64 Q8_0 (639 MB) | included in the pair ~1.3 GB est | no estimate (speed not found; measure in Phase 5) | Memory reranker. | `04-research-1.md` §1 |
| **Bubba Embed 4B** (upgrade) | Qwen3-Embedding-4B | 4B dense | Apache 2.0 | not found | 2.5 Q4_K_M | upgrade pair ~3.1 GB est (2.5 + 0.64; overhead not measured) | no estimate (speed not found; measure in Phase 5) | Optional upgrade embedder; keeps Bubba Rerank 0.6B. | `04-research-1.md` §1 |

### Roster notes

- **Bubba 4B scores:** LiveCodeBench v6 55.8, TAU2-Bench 79.9, BFCL-V4 50.3, GPQA 76.2, MMLU-Pro 79.1, AA-LCR 57.0, LongBench v2 50.0 (official card, thinking mode, `Qwen_Qwen3.5-4B.md` §3). Features: thinking (default) and non-thinking, tool calling, vision + video, MTP block, hybrid attention (GDN linear layers + full attention), 201 languages. Apache 2.0 rename allowed with notice and change statement. Needs a recent llama.cpp build (PR #19468; MTP PR #20533; general MTP PR #22673).
- **Bubba 4B long-context speed (third-party, experimental):** RTX 3060 12 GB llama-bench runs with Q4_K_M and flash attention on, marked "not verified — experimental": 4K 81.3–84.1, 8K 81.3, 32K 68.1, 64K 47.7, 96K 38.9, 128K **32.7** (run used `-ctk q4_0 -ctv q4_0`), 256K **not found** (`04-research-1.md` §5; [LocalMaxxing 128K run](https://www.localmaxxing.com/en/runs/cmrxqmyyv00two4014ybsxknr/qwen3-5-4b-q4-k-m-rtx-3060-32-7-tps)). The 128k figure is a llama-bench number with q4_0 KV, not a server number with our `q8_0` KV. It is below the 50 tok/s floor. No 256k speed exists on any 12 GB card; measure it.
- **Bubba 0.8B scores are low:** MMLU-Pro 29.7 non-thinking (42.3 thinking). BFCL-V4 25.3, TAU2-Bench 11.6 and LongBench v2 26.1 are **thinking-mode only**; non-thinking is "not listed" (`Qwen_Qwen3.5-0.8B.md` §3). Use it only as a utility model (draft, route, classify, rewrite). Keep it in non-thinking mode; the card warns it can loop in thinking mode.
- **Bubba 2B scores:** TAU2-Bench 48.8, BFCL-V4 43.6 (thinking mode only; non-thinking not listed), MMLU-Pro 55.3 non-thinking / 66.5 thinking (`Qwen_Qwen3.5-2B.md` §3). Fit 7.0/10; bf16 LoRA 5 GB fits. Not strong enough to be the main memory brain.
- **Bubba 9B (Ornith) scores are vendor self-reported (no independent replication found):** SWE-bench Verified 70.6, Terminal-Bench 2.1 46.2–47.0, SWE-bench Pro 47.5, ClawEval 66.5, MCP-Atlas 54.2, Toolathlon-Verified 41.2, GPQA Diamond 86.4, HLE 30.5 with tools (`ornith-ai_Ornith-1.5-9B.md` §3). Context 262,144 native. Licence MIT (keep the notice). llama.cpp: official GGUF; `--spec-type draft-mtp` (not auto-enabled); vision `--mmproj` 0.92 GB and `--image-min-tokens 1024`. QLoRA estimate 8–10 GB fits (estimate; **Unsloth support for Ornith-1.5-9B not confirmed**, `ornith-ai_Ornith-1.5-9B.md` §9, §10); bf16 LoRA does not fit. No Ornith llama.cpp bug issue found in research (`04-research-1.md` §6).
- **Bubba Coder 7B:** no tool-calling or agentic scores published; 32k native (the YaRN 128k claim conflicts between sources). Ornith is the stronger coding/agentic sidecar; Coder 7B is the faster, lighter option at 32k.
- **Bubba 4.5B (upstream label Gemma 4 E4B):** 128K native; vision + audio; central 50–80 tok/s at 4k (estimate); 256k not supported; mmproj 0.99 GB BF16 / 0.56 GB Q8_0 (`google_gemma-4-E4B-it.md` §4). Name uses the effective count; see [[02-names]].
- **Bubba 12B:** 256k fits only tight (estimate); 4k speed misses 50 tok/s without MTP; report opened and numbers checked (`google_gemma-4-12B-it.md`): Q4_K_M 7.12 GB; 8.32 GB at 4k; 31–38 tok/s estimate at 4k; 43–84 estimate with MTP; 24–30 estimate at 256k; mmproj 0.18 GB; MTP draft head 0.47 GB.
- **Bubba 7B A1B MoE (granite):** HumanEval 83, BFCL v3 57.65, 128K trained only (`ibm-granite_granite-4.0-h-tiny.md` §3). MoE with Mamba hybrid layers. QLoRA 5 GB fits.
- **Bubba Reasoner 7B:** LiveCodeBench 68.6, AIME24 88.1; TAU2-Bench Telecom 25.4, Terminal-Bench Hard 4.9 (`tiiuae_Falcon-H1R-7B.md` §3). Licence: Falcon-LLM (keeps notices, passes on the acceptable-use terms, no trademark grant). Name changed from draft 1 "Bubba 7B Reasoner" to follow rule 3 (role before count).
- **Bubba Translator 7B:** translation only; coding/reasoning scores not published; 8,192-token working context. Name changed from draft 1 "Bubba 7B Translator".
- **Memory models:** Bubba Embed 0.6B + Bubba Rerank 0.6B, Apache 2.0, about 1.3 GB total at Q8 (estimate); upgrade Bubba Embed 4B + Bubba Rerank 0.6B, about 3.1 GB (estimate); llama.cpp `--embedding` and `--rerank`; speed not found; recall test and load test in Phase 5 (`04-research-1.md` §1).
- **Backup main brain (not in the loaded roster, not picked):** Nemotron-3-Nano-4B (upstream model name; no Bubba name) fits 256k (7.7–8.2 GB) and is estimated 32–40 tok/s at 256k, but its licence needs a notice file and it is not picked (`SuggestedBase.md` §3).
- **Not comparable:** LiveCodeBench and SWE-bench are different tests. Do not claim one model beats another from these scores.

## 4. How swap-in works

### 4.1 Program and options

- Use **llama.cpp's `llama-server`**, one process per model, behind **llama-swap** (§4.2). The Ornith vendor card shows: `llama-server -hf hf.co/ornith-ai/Ornith-1.5-9B-GGUF --port 8000 -c 262144` (`ornith-ai_Ornith-1.5-9B.md` §9). This was not run on this PC yet.
- Build: needs a recent llama.cpp for Qwen3.5 (PR #19468), MTP (PR #20533), and general MTP support merged 16 May 2026 (PR #22673). Record the exact build version in Phase 1.
- Context size: set with `-c` (for example `-c 262144` for 256k).
- KV cache type: `q8_0` for Bubba 4B at 256k and for Ornith at 256k. The Ornith report notes the KV type flags (`-ctk`, `-ctv`); confirm them in the chosen build (Phase 2).
- **Drafter option 1: separate draft model.** llama.cpp flags: `--spec-type draft-simple --spec-draft-model <file>` (alias `-md`). The old `--draft-max` / `--draft-min` flags are removed; use `--spec-draft-n-max` (default 3) and `--spec-draft-n-min`. Draft offload: `--spec-draft-ngl auto|all|N` (default auto). Draft context: `-cd` / `--ctx-size-draft`; llama.cpp syncs the draft context with the main context (PR #22787). **Needs a matching tokenizer**: llama.cpp checks vocab type, special tokens, vocab size and token text at startup; a mismatch stops speculation ([speculative.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md), `04-research-1.md` §2). Qwen3.5-0.8B and 2B share the Qwen3.5 tokenizer; verify on first run in the server log. Published tok/s for a 4B + 0.8B draft pair: **not found**. Measure real tok/s in Phase 3.
- **Drafter option 2: built-in MTP head.** `--spec-type draft-mtp` uses the MTP head inside the main model (Qwen3.5 dense models 0.8B–27B carry one; no extra model). Third-party RTX 4060 Laptop 8 GB test of Qwen3.5-4B: 69.0 -> 93.0 tok/s (+35%), acceptance about 68% ([insidentally](https://www.insidentally.com/articles/000051), `04-research-1.md` §2). Not an RTX 3060 number. Ornith also has MTP (`--spec-type draft-mtp`, not auto-enabled): a third-party log used `--spec-type draft-mtp --spec-draft-n-max 2` for 41.2 -> 61.6 tok/s at 80k (+49.5%, acceptance 0.624; hardware not confirmed) (`ornith-ai_Ornith-1.5-9B.md` §6).
- **256k drafting rule:** separate draft-simple cannot work at 256k (the draft model needs the same context: 4B 7.9 + 0.8B 4.6 = 12.5 GB estimate, does not fit). At 256k use `--spec-type draft-mtp` if the build supports it, else run plain. MTP extra VRAM for 4B is not measured; test in Phase 2.
- Vision: `--mmproj` (Qwen3.5 vision needs its projector; Ornith: `--mmproj` + `--image-min-tokens 1024`).
- Tool template: `--jinja` (on by default in current builds; an unknown template falls back to a Generic handler that may use more tokens) (`04-research-1.md` §4).
- Ports (draft; freeze in Phase 1): 8080 = llama-swap front (one chat-completions compatible address for all clients); internal model ports: 8081 = Bubba 4B, 8082 = drafter slot, 8083 = Ornith, 8084 = tool services (memory, J-Space, graph, tool router). Bind all to `127.0.0.1`.

### 4.2 Swap tool, load and unload

**Swap tool: llama-swap (MIT)** with **groups** ([repo](https://github.com/mostlygeek/llama-swap), [features](https://llama-swap.ai/features), `04-research-1.md` §3). It is a small Go proxy with a YAML config. It reads the `model` field from the request; stops the conflicting server, starts the right one and waits for its health check; groups say which models may share the card; `ttl` unloads idle models; clients get one stable chat-completions compatible address; each model has its own launch flags.

**Backup: llama-server router mode (MIT).** One fewer part. It reads the `model` field and auto-loads from `--models-dir` or `--models-preset`; LRU unload at `--models-max` (default 4) or `--models-memory-margin`; `--sleep-idle-seconds` ([server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)). It limits loaded models by count or memory margin, not by named groups. Use it only if llama-swap fails.

A hand-written swap manager is not needed (draft 1 planned one; replaced by llama-swap).

**Outside measurement (not this PC):** RTX 4070 12 GB (WSL2), llama-swap v272, c2048: Qwen3 8B Q4_K_M 5.0 GB = **4.0 s cold** to first token, 2.0 s warm; 14B 9 GB = 6.1 s; VRAM returned to ~190–344 MiB before the next load ([test](https://mypcrig.com/blog/llama-swap-multi-model-vram-guide-2026), `04-research-1.md` §3). Keep the 30 s swap budget. Measure cold load from disk on this PC in Phases 3–4.

**Draft groups:**
- `main-4k` = Bubba 4B + drafter slot (Mode A).
- `coding-short` = Bubba 4B + Ornith (Mode B; only if the Phase 4 load test fits).
- `ornith-long` = Ornith alone (Mode C).
- `main-256k` = Bubba 4B at 256k + slot model at short context as router (Mode D).
- `main-only` = Bubba 4B alone at 256k (Mode E).

A request for a model outside the active group makes llama-swap stop the active group and start the new one. llama-swap does the five swap steps itself: (1) read the `model` field and group; (2) stop the conflicting server; (3) wait until VRAM frees; (4) start the new server with its `-c`, KV type and flags from config; (5) wait for health check, then forward the request. Log every load and unload on E:.

**Clean stop:** stop llama-swap and its child llama-server processes; wait; check `nvidia-smi` shows VRAM back at the idle baseline (record the baseline in Phase 1); write the stop in the log.

**Rollback:** back up every file before editing it (dated copy on E:, see §6). If a server hangs or a phase fails: stop its process, check VRAM, restore the last backed-up config file, restart from the last good state, write the reason in the vault, and update the README loop state.

| Mode | Loaded | VRAM (estimate) | When |
| --- | --- | --- | --- |
| A. Fast chat / agent (default) | Bubba 4B + drafter slot (Bubba 0.8B) | 5.1 GB at 4k (6.4 GB with the memory pair) | Default. Slot model routes; it drafts tokens if Phase 3 shows a gain (else router only, recorded). Router rules 1–3. |
| B. Heavy coding, short context | Bubba 4B + Bubba 9B (Ornith) | 10.36 GB at 4k (tight) | Coding swap-in. The drafter slot model is unloaded. Ornith's own MTP head can draft for it. Rule 4. |
| C. Ornith long context | Bubba 9B alone | 10.83 GB at 128k (tight); 10.83 GB at 256k with `q8_0` KV (tight, estimate, untested) | Very long coding sessions. Rule 5. |
| D. Bubba 4B at 256k | Bubba 4B at 256k (`q8_0` KV) + slot model (Bubba 0.8B) at short context as router only | 9.3 GB (memory pair on CPU/RAM) | Long reading on the main brain. Drafting via MTP head if supported, else plain. Rule 11. |
| E. Bubba 4B alone at 256k | Bubba 4B | 7.9 GB | When the card is tight. |

Notes:
- **Default at 4k is Mode A: Bubba 4B + the slot model.** This matches §1, the 4k budget table and router rule 1. The slot model drafts tokens when the Phase 3 test measures a gain at 4k and 32k. If there is no gain, drafting is turned off and the slot model stays as router only; that result is recorded in `benchmarks.md` and the vault.
- **Why the drafter cannot draft in Mode D:** a separate draft model reads the same context as the main model (`-cd` sync). Both at 256k = 12.5 GB estimate (7.9 + 4.6) and does not fit. So at 256k the slot model only routes and classifies short inputs. MTP inside 4B is the only 256k draft option. If the slot holds Bubba 2B, Mode D is 7.9 + 2.2 = 10.1 GB estimate (tight), still router only.
- **Both models at 128k:** 4B 7.9 GB estimate + 0.8B 3.0 GB = ~10.9 GB estimate, tight. Test in Phase 3.
- **Ornith at 128k** fits tight (estimate); a measured RTX 4070 12 GB run used 10.7 GB at 131k (`ornith-ai_Ornith-1.5-9B.md` §5).

### 4.3 Latency budget (draft)

The reports have no measured load times for this PC. These are **plan choices**, not research numbers. Replace them after the first measurements in Phases 3–4.

| Item | Draft budget | Note |
| --- | --- | --- |
| Swap time (llama-swap stop + load one model from disk, until first token) | 30 s or less | Outside measurement: 4.0 s cold, 2.0 s warm for a 5.0 GB model on an RTX 4070 (llama-swap v272). Measure on this PC in Phases 3–4. |
| Cold load from disk | Measure for 0.8B, 2B, 4B, Ornith | Required test in Phase 3 (slot) and Phase 4 (Ornith). |
| Router decision | 100 ms or less added per request | One small non-thinking model call. To measure. |
| Drafting gain | Keep drafting on only if measured faster at 4k and 32k | Test draft off, `draft-simple` (slot model), `draft-mtp` at 4k and 32k. At 256k test plain vs `draft-mtp`. Record real tok/s and request time. |
| Swap on the hot path | Swap only on routing; show a "loading" state to the caller | llama-swap logs every load and unload. |
| RAM | Total stays under 19.2 GB (60% of 32 GB) | Check during every test. |

### 4.4 Router rule set (draft v2)

The router is the **drafter slot model** (Bubba 0.8B by default, or the model set in `drafter.model`) in non-thinking mode plus fixed server rules. When the router and a server rule disagree, the server rule wins (for example, a context that does not fit). The slot model is read from the one `drafter.model` setting (§4.6).

| # | Request | Route | Reason |
| --- | --- | --- | --- |
| 1 | Default: chat, Q&A, summarising, planning, tool use, image/video input, reading up to 32k | Bubba 4B + drafter slot (Mode A) | Default brain; has tools and vision; fastest at 4k. Slot model routes, and drafts tokens if Phase 3 shows a gain; else router only (recorded). |
| 2 | Long output (code, article, long answer) at 4k–32k, with context that fits both | Same loaded set (Mode A); drafting on if Phase 3 shows a gain, else rule 1 applies | Draft-and-check can raise speed. Validate in Phase 3. If the gain is negative, drafting is turned off and recorded. |
| 3 | Any request that needs memory, J-Space, graph or translation | Bubba 4B calls the tool through the server | Tools cost no extra weights. Few simple tools (estimate from BFCL-V4 50.3); see §5. |
| 4 | Heavy coding: multi-file repo change, terminal agent loop, SWE-style task, or code that failed one retry on 4B | Swap in Bubba 9B (Ornith) with 4B (Mode B) | Best coding/agentic scores in the roster. |
| 5 | Heavy coding with context over 32k | Ornith alone (Mode C) | 4B + Ornith does not fit at long context. Ornith fits to 128k; 256k only with `q8_0` KV alone. |
| 6 | Hard reasoning or math when time is not critical | Optional Bubba Reasoner 7B or Ornith | GPQA 86.4 for Ornith; AIME24 88.1 for Reasoner 7B. Default stays 4B. |
| 7 | Audio input | Bubba 4.5B sidecar | Bubba 4B has vision but no audio. |
| 8 | Translation request | Bubba Translator 7B tool | Translation only; up to 8,192 tokens; loaded one model at a time by llama-swap. |
| 9 | Long stored-document reading (over 32k) where speed matters and 128k is enough | Optional Bubba 7B A1B MoE (granite) memory worker | Fastest model that stays 50+ tok/s to 128k (estimate); no 256k. |
| 10 | Light code repair at 32k or less when Ornith is too heavy | Optional Bubba Coder 7B | 65–72 tok/s measured at 4k. |
| 11 | Long reading over 32k up to 256k on the main brain | Bubba 4B at 256k with `q8_0` KV + slot model at short context as router only (Mode D) | Separate drafting does not fit at 256k; MTP head drafts if the build supports it, else plain. Memory pair runs on CPU/RAM. If the card is tight, Mode E (4B alone, 7.9 GB). |

- Log every route decision (request tag, chosen mode, reason) on E:.
- The thresholds above are draft. Tune them with a fixed test list in Phase 3.

### 4.5 Fallback when the card is full (in order)

1. Unload the swap-in model (Ornith, 4.5B, 12B, etc.) and answer on Bubba 4B.
2. Unload the drafter slot model next. Keep Bubba 4B.
3. At 256k, if the memory pair is on GPU (not the default), move it to CPU/RAM first. Then shrink the context size (lower `-c`). At 256k keep `q8_0` KV. If it still does not fit, answer at a shorter context and tell the user.
4. Do not load the vision projector (`mmproj`) when the request has no image.
5. Do not offload main weights to RAM. All RAM-offload rows in `SuggestedBase.md` §4 are under the 50 tok/s floor: 1.5–27 tok/s for the large-model rows (Seed-OSS-36B 1.5–2.2), all under 50; the gpt-oss-20b row is 20–45.
6. If Bubba 4B cannot load: stop all servers, unload everything, load Bubba 4B first and the slot model second.
7. If nothing frees memory: return a clear "busy" reply with the reason, and log it in the vault.
8. Keep temp files and swap data inside the folders from `config/paths.json`.

### 4.6 Drafter slot: one setting, interchangeable models

**What the slot is:** the small model that sits beside Bubba 4B. It routes requests and it drafts tokens ahead when drafting is on.

**Default start: Bubba 0.8B** (mrbubba's decision, 2026-12-17). The slot must stay interchangeable: **Bubba 2B** or another small model with the Qwen3.5 tokenizer can take its place.

**One setting:** `drafter.model` in one config file (created in Phase 3; draft path `E:\Bubba\config\drafter.json`). Changing that one value needs no other edit. The config file also holds the model table for the slot: slot key -> Bubba name, GGUF path, port and launch flags (for example `"bubba-0.8b"` and `"bubba-2b"`). The load script, the llama-swap config, the server flags (`--spec-draft-model`, `-md`), the health check and the router rule all read the slot from this one setting. No other file hardcodes a drafter name or path. Tests read `drafter.model` too. The small load script (written in Phase 3) reads `drafter.json` and builds the llama-swap YAML entry for the slot (model path, port, `--spec-draft-model` flag) from it; llama-swap starts the slot model from that generated entry.

**Costs next to each other:**

| Slot model | Q4_K_M file | VRAM at 4k (est) | 32k (est) | 128k (est) | 256k fp16 KV (est) | Speed at 4k (est) |
| --- | --- | --- | --- | --- | --- | --- |
| **Bubba 0.8B** (default) | 0.533 GB | 1.4 GB | 1.8 GB | 3.0 GB | 4.6 GB | 200–350 tok/s |
| **Bubba 2B** | 1.28 GB | 2.2 GB | 2.5 GB | 3.7 GB | 5.3 GB | 120–200 tok/s |

Sources: `Qwen_Qwen3.5-0.8B.md` §4, §5, §6; `Qwen_Qwen3.5-2B.md` §4, §5, §6. All VRAM and speed values are estimates.

- With Bubba 4B at 4k: 5.1 GB (0.8B slot) or 5.9 GB (2B slot) estimate (plus 1.3 GB if the memory pair is on GPU).
- At 256k the slot is router only at short context: 9.3 GB (0.8B slot) or 10.1 GB (2B slot) estimate. A separate draft model does not draft at 256k either way.
- Tokenizer: llama.cpp stops speculation when the draft tokenizer does not match the main model. Test the tokenizer match in the server log on the first run with each slot model.
- Mode: keep the slot model in non-thinking mode (the cards warn small Qwen3.5 models can loop in thinking mode).

**Acceptance test (Phase 3):** run the **same drafter test** twice, changing only `drafter.model`:
1. `drafter.model = bubba-0.8b`
2. `drafter.model = bubba-2b`

For each run record: loaded VRAM, cold load time from disk, router picks on the 10 fixed prompts, and real tok/s with draft off, `draft-simple` and `draft-mtp` at 4k and 32k. Pass = the test completes, VRAM stays within 11.0 GB, the router rule set works, and the drafting result is recorded (gain or loss). **Both pass, or record which fails and why.** The config diff between the two runs must show only `drafter.model` changed.

## 5. How memory, J-Space and graph attach to the server

The idea: they are **services plus tools**, not extra weights. The model calls a tool (function call). The server runs the tool and sends the result back to the model. Their cost is RAM and disk, not VRAM. Sources: [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [function-calling.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md), [MCP PR #26062](https://github.com/ggml-org/llama.cpp/pull/26062), `04-research-1.md` §4.

### Three ways to attach (supported by llama.cpp)

1. **Client-side tools over `/v1/chat/completions` (base plan; safest).** The caller sends `tools` in the request. The model replies with a `tool_call`; the caller runs the tool (an HTTP call to the memory / J-Space / graph service on `127.0.0.1`) and sends the result back. Needs the model's tool template (`--jinja`, on by default in current builds; an unknown template falls back to a "Generic" handler that may use more tokens). Plan: the services expose plain HTTP tool endpoints; a small tool loop in the server or website calls them.
2. **Stdio MCP servers inside llama-server (experimental).** Since PR #26062 (merged 2026-07-24), `llama-server --mcp-servers-config mcp.json` (or `--mcp-servers-json`) starts MCP servers as child processes. **Stdio transport only**; each tool appears as `<server>_<tool>` in `GET /tools` and in Llama Chat; the model calls them like any other tool. Experimental; the child process runs with the server's own privileges; remote HTTP MCP is not supported directly. Add this only if the services can be wrapped as stdio MCP servers.
3. **System prompt injection (always available).** Put memory or graph context in the system message. No tool call needed. Use for read-only context.

Notes: the built-in `--tools all` is experimental, and the `/tools` REST endpoint is internal and marked "do NOT use" for downstream apps.

### Tool design (estimate from the model scores)

Qwen3.5-4B BFCL-V4 is 50.3, which is mid-range (`Qwen_Qwen3.5-4B.md` §3). Estimate: the model can handle a few simple, well-described tools with one or two arguments (for example `memory_search(query)`, `graph_lookup(entity)`, `jspace_open(task)`). Long chains, many tools and nested arguments are risky. Keep the tool list short; test simple tool turns first. If a tool call fails with thinking mode and prompt cache on, see the known bugs in §8 (use `--no-cache-prompt` or thinking off).

### Services and data

| Part | What it is (from mrbubba's project) | Runs as | Needs | Data on (draft choice) |
| --- | --- | --- | --- | --- |
| Memory | Six linked tiers, unified graph, Graph RAG | Local service on `127.0.0.1` + tools the model can call | A datastore; Bubba Embed 0.6B + Bubba Rerank 0.6B (about 1.3 GB estimate; llama.cpp `--embedding` and `--rerank`); RAM inside 19.2 GB; a worker for summaries; tool definitions | `E:\Bubba\memory\` |
| J-Space | Workspace for steps and scratch reasoning | Tool service | Bubba 4B thinking mode (on by default); a tool loop; saved session files | `E:\Bubba\jspace\` |
| Graph | Knowledge graph (nodes and links) + Graph RAG | Local service + tools | A graph store; tool definitions | `E:\Bubba\graph\` |
| Server | Hosts models and tool endpoints | Local server on `127.0.0.1` behind llama-swap | GPU; llama-swap; log folder | `E:\Bubba\logs\` |
| Website | Trainer website (new build) | Local web app | Server API; fixed port | E: |
| Vault | Obsidian knowledge base | Folder | Updated every pass | `E:\Bubba\vault` |

- **Folder layout (draft 4):** all app folders (models, tools, vault, memory, J-Space, graph, logs, website data, backups) come from `config/paths.json`; the default layout keeps everything inside the project folder. Check free space on the chosen drive before downloads in Phase 1.
- **Old archive:** `E:\bubba.rar` is the old archive. It is left packed and not used. Do not extract it or copy it. Do not touch `E:\Bubba\BaseResearch\`.
- All services bind to `127.0.0.1` only.
- **Memory phase gate:** Phase 5 is blocked until a real load test confirms the VRAM budget for Bubba Embed 0.6B + Bubba Rerank 0.6B beside Bubba 4B + the slot model.

## 6. Docs rule

`E:\Bubba\VaultTeaching.md` is a **HARD rule** for every doc. In plain words:

- The Obsidian vault at `E:\Bubba\vault` is the permanent knowledge base. Phase 0 puts a new start-note stub and an index note there. The vault starts new with the new build; the old archive is not used (no old vault merge). After that, the vault is updated after **every** pass, not only at milestones.
- Write as a teacher. Assume the next reader has zero knowledge. Explain ideas, data flow, dependencies and code paths.
- Record what changed, why, what was tested with the real result, what failed and why, other options, open issues and next steps.
- Use `[[WikiLinks]]` so notes form a linked knowledge graph.
- Accuracy: never invent code, test results or numbers. Source code is the authority on what exists. Real test results decide what works.
- Keep old knowledge. Keep failed experiments. Fix or flag outdated and contradictory notes.
- Before a session, read the relevant notes. After it, update them.
- **Back up before every edit (hard rule):** before you edit a plan file, a config file or a vault note, save a dated copy in `E:\Bubba\backups\` (for example `filename.2026-12-17.bak`). If an edit or a phase fails, restore the backup and record why.
- **Clean stop and rollback:** stop llama-swap and its child servers, check `nvidia-smi` VRAM is back at the idle baseline, and log it. If a phase fails, stop servers, restore the backup, write the reason in the vault, and update the README loop line.
- This folder: README stays 50–80 lines with six `##` sections and shows the loop state. The owner's standing rule is "about 70 lines"; 50–80 is the accepted band around that target (final in fix passes 13 and 14), not a loosened rule. Every new number is measured (date, build, config) or marked estimate with its source file. Missing numbers say "no estimate". Numbers from mrbubba say "mrbubba machine fact".
- **Draft 4 rules (mrbubba):** the build is new. The old archive `E:\bubba.rar` is left packed and not used. All app folders come from `config/paths.json`.

## 7. Work plan in phases (smallest first)

Work setup: 3 Ultra chats (big work, visuals, coding) and 3 High chats (research, audits). Each chat has a one hour session cap. Aim for one phase per session. At the end of each session, write the vault note and update the README loop state so the next session can start cleanly. Back up files before editing; roll back on failure (§6).

| Phase | Goal | Done looks like | Test that proves it |
| --- | --- | --- | --- |
| 0 | Workspace and vault start | This folder exists; `E:\Bubba\backups\` exists; `E:\Bubba\vault` exists with a new start-note stub and an index note | Files and folder exist and open; README is 50–80 lines with six `##` sections (`wc -l`) |
| 1 | Build engine, download models, start server | Free-space check on the chosen drive before downloads; llama.cpp built or installed with CUDA (exact build version and date recorded); required GGUFs downloaded into the models folder from `config/paths.json` from official GGUF repos (Bubba 4B, 0.8B, 2B, 9B, Bubba Embed 0.6B, Bubba Rerank 0.6B; about 11.6 GB estimate, simple sum 2.74 + 0.533 + 1.28 + 5.78 + 0.64 + 0.64; optional sidecars only after mrbubba picks them); llama-swap installed; server starts on `127.0.0.1` with CUDA; health check answers | Disk check before and after; start, health check reply, log line with address and build version, clean stop with VRAM back at baseline; engine check = run the `llama-server` start command and record the output (exit code, version, load line) as pass or fail (a fail is allowed with a written reason) |
| 2 | Load Bubba 4B | 4B answers chat, thinking, one tool call (thinking on and off, prompt cache on and off) and one image question; llama.cpp bug pre-flight run (§8); 256k with `q8_0` KV loads; 128k and 256k speeds measured; MTP option tested at 256k | Measure tok/s and VRAM at 4k, 32k, 128k, 256k; create `benchmarks.md` with the first rows; compare with the 50 tok/s floor; long prompt at 256k (tokenizer crash #21919); bug pre-flight table with build version, issue links and pass/fail in vault note `llama-cpp-preflight` |
| 3 | Drafter slot and router | One config file with `drafter.model`; load script reads it and generates the llama-swap slot entry; llama-swap groups; slot model loads beside 4B; `draft-simple` works; `draft-mtp` tested; router rule set works; speed with draft off, `draft-simple`, `draft-mtp` at 4k and 32k; slot acceptance test with 0.8B and 2B; swap load time from disk measured | Same drafter test with `drafter.model = bubba-0.8b` then `bubba-2b`, only that setting changed; both pass or the failing one is recorded with the reason; VRAM sums; 10 fixed prompts routed as expected; cold load times from disk; config diff shows only `drafter.model` |
| 4 | Ornith swap | llama-swap swaps from Mode A to Mode B (4B + Ornith at 4k) or Mode C (Ornith alone at 128k) and back; Ornith MTP on/off; one hard coding task result | Swap time and cold load from disk measured; Ornith tok/s at 4k, 32k, 128k (all required); 256k with `q8_0` KV pass or fail; MTP on/off numbers; bug check with build version (no Ornith bug found in research); coding task result |
| 5 | Memory | Memory service runs with tools; six tiers plus unified graph and Graph RAG; Bubba Embed 0.6B + Bubba Rerank 0.6B load via llama.cpp `--embedding` and `--rerank`; real load test confirms the budget; recall test passes before any tuning | Load test first: record VRAM delta of the memory pair at 4k, stay under 11.0 GB (if not, move the pair to CPU/RAM or stop and revise); at 256k confirm the pair runs on CPU/RAM; recall test (planted facts -> new session -> search tool -> right answer) before any tuning; record embedding speed (not found in research); data file on E:. **Phase blocked until the load test confirms the budget** |
| 6 | J-Space | J-Space runs as a tool service; workspaces saved on E:; tools attached by the chosen way (§5) | A multi-step task uses J-Space with a few simple tools; the saved workspace is read back; 4B answers from it; record the attach way and tool-call count; test with thinking on and prompt cache on/off |
| 7 | Graph | Graph service and Graph RAG run in the new build; data on E: | Add 3 linked notes; ask a two-hop question; answer shows the path; data on E:; record the attach way and tool-call count |
| 8 | Website | Trainer website (new build) runs on `127.0.0.1` and shows model status | Open the page; an API call returns model state; all files stay inside the project folders |
| 9 | Tests and benchmarks | `benchmarks.md` holds every measured number for the required configs: Bubba 4B (4k, 32k, 128k, 256k `q8_0`); drafter slot (0.8B and 2B; draft off, `draft-simple`, `draft-mtp` at 4k, 32k); Ornith (4k, 32k, 128k, 256k `q8_0`; MTP on/off); memory pair VRAM delta at 4k (and 0.6B pair on CPU/RAM at 256k). Optional sidecars only if a phase loaded them (none by default) | Rerun the test script; rows carry date, build, quant, KV type, context, tok/s, VRAM, RAM; a real 256k speed test is run (4B at 256k with `q8_0` KV, plain and `draft-mtp`); bug pre-flight re-checked on the final build |
| 10 | Publishing | Renamed artifacts with licence notices and change statement; project start guide written (root project README: start server, load models, run one check; different from this GamePlan folder README); docs ready | Licence checklist (notice, change statement, no upstream brand as name); fresh-start test with the 6 fixed steps in [[00-END-GOAL]] F3 using only the project start guide, all pass; [[00-END-GOAL]] boxes ticked with proof |

## 8. Tests and verification

- Every claim is tested on the GPU with CUDA. Estimates stay labelled until a phase measures them.
- **Load rule:** during a measurement run, load one model set at a time: the set being measured (one model alone, or a paired set for a paired-row test). Normal running holds the planned sets: Mode A (Bubba 4B + slot model), Mode D (Bubba 4B at 256k + slot model router), Mode B or C for coding. Do not measure two unrelated models at once.
- **Speed floor:** 50 tok/s minimum at 4k and 32k. **200–300 tok/s at 256k is a stretch goal:** no report estimates 200–300 tok/s at 256k on this card. Report estimates at 256k are 32–40 (Nemotron-3-Nano-4B), 24–30 (Gemma 4 12B) and 23.2–28.6 (Ornith with Q8 KV) (`SuggestedBase.md` unnumbered opening paragraph "Reality check on the speed goal", and §2). Only small models reach 200+ at 4k (Bubba 0.8B: 200–350 estimate). At 128k, a third-party RTX 3060 llama-bench run measured 32.7 tok/s (Q4_K_M, flash attention on, `-ctk q4_0 -ctv q4_0`, marked experimental; `04-research-1.md` §5). That is below 50 tok/s. **No 256k speed figure exists on a 12 GB card.** The 50 tok/s floor question stays open for long context (§10), and Phase 9 runs a real 256k test.
- **Published 128k reference (third-party, experimental, llama-bench, Q4_K_M, RTX 3060 12 GB):** 4K 81.3–84.1; 8K 81.3; 32K 68.1; 64K 47.7; 96K 38.9; 128K 32.7; 256K not found (`04-research-1.md` §5). Use as a cross-check only, not as our number.
- **llama.cpp pre-flight check for Qwen3.5 bugs** (run in Phase 1–2, re-checked in Phase 9; record build version and date, issue link, pass/fail, workaround in vault note `llama-cpp-preflight`; sources in `04-research-1.md` §6):

| Issue | What can go wrong | Check | Phase |
| --- | --- | --- | --- |
| [#20614](https://github.com/ggml-org/llama.cpp/issues/20614) | Tool call lands inside `<think>` when prompt cache is on; `--no-cache-prompt` avoids it | Tool call with prompt cache on and off | 2 |
| [#20837](https://github.com/ggml-org/llama.cpp/issues/20837) | Tool calls printed as XML when thinking is on (9B); works with `enable_thinking:false` | Tool call with thinking on and off | 2 |
| [#20861](https://github.com/ggml-org/llama.cpp/issues/20861) | 400 error: "Assistant response prefill is incompatible with enable_thinking" | Prefill request with thinking on | 2 |
| [#20182](https://github.com/ggml-org/llama.cpp/issues/20182) | Some builds ignored `enable_thinking:false` | Toggle thinking and read the reply | 2 |
| [#20833](https://github.com/ggml-org/llama.cpp/issues/20833) | 2B thought by default in builds b8227–b8460 | Toggle thinking on the 2B slot model | 3 |
| [#21919](https://github.com/ggml-org/llama.cpp/issues/21919) | Tokenizer stack overflow on long text (any Qwen3.5 model, April 2026); serious for 256k | Long prompt at 256k first, then 128k | 2 |
| [#24737](https://github.com/ggml-org/llama.cpp/issues/24737) / [PR #25024](https://github.com/ggml-org/llama.cpp/pull/25024) | GGUF with fine-tune or no MTP block fails to load (missing `blk.<N>.attn_norm.weight`) | Load each chosen GGUF and read the log | 1, 2 |
| [#32348](https://github.com/ggml-org/llama.cpp/issues/32348) | `tool_choice=required` fails with prompt-cache reuse (Qwen3.5-9B, Nov 2026) | Use a required tool call with cache reuse | 2, 4 |
| Ornith | No Ornith-1.5-9B llama.cpp bug issue found in the research search | Load chosen Ornith GGUF; record build version | 4 |

- Method: fixed prompt set (short chat, code task, tool call, long read); contexts 4k, 32k, 128k, 256k; record tok/s, VRAM, RAM, quant, KV type, llama.cpp build, date. At least 3 runs per point, all kept.
- Write results to `GamePlan/benchmarks.md` and the vault. Every number in a doc points to a row there.
- Limits during tests: RAM at or under 19.2 GB; all writes stay inside the folders from `config/paths.json`; one model set per measurement run.
- Score caution: LiveCodeBench (Bubba 4B) and SWE-bench (Bubba 9B) are different tests. No direct "beats" claims from different tests.
- A 1-hour chat session may end mid-phase. Save state: update the vault and the README loop line before stopping.

## 9. Risks and gaps

| Gap or risk | Source of the gap | Effect | Test that closes it | Phase |
| --- | --- | --- | --- | --- |
| Bubba 4B speed at 128k and 256k | 128k: third-party experimental 32.7 tok/s (q4_0 KV, llama-bench); 256k: no estimate on any 12 GB card (`04-research-1.md` §5) | Cannot promise the 50 tok/s floor at long context; 128k outside figure is below 50 | Measure at 128k and 256k with `q8_0` KV; real 256k test | 2, 9 |
| 200–300 tok/s at 256k | No report estimates it on this card (`SuggestedBase.md` opening paragraph "Reality check on the speed goal") | Stretch goal may be missed | Measure the real number; record met or not met | 2, 9 |
| 256k needs `q8_0` KV; fp16 KV is 12.2 GB | `Qwen_Qwen3.5-4B.md` §5 | Wrong KV type makes 256k fail to load | Load 256k with `q8_0` KV; record VRAM | 2 |
| Memory models: speed not found; overhead not measured; at 256k 9.3 + 1.3 = 10.6 GB tight on GPU | `04-research-1.md` §1 | Memory budget may not hold on GPU; Phase 5 blocked until a real load test | Load test at 4k (record VRAM delta, stay under 11.0 GB); run pair on CPU/RAM at 256k; recall test before tuning | 5 |
| Drafter slot interchange: tokenizer mismatch stops speculation; 2B costs more VRAM (2.2 vs 1.4 GB at 4k) | `04-research-1.md` §2; `Qwen_Qwen3.5-2B.md` §5 | Slot switch may fail or not fit | Acceptance test with `drafter.model` = 0.8B and 2B; check server log for tokenizer match | 3 |
| Drafting gain not published for 4B + 0.8B; MTP +35% is a third-party RTX 4060 Laptop test | `04-research-1.md` §2 | Gain may not repeat on the RTX 3060 | Measure real tok/s with draft off, `draft-simple`, `draft-mtp` at 4k, 32k, 128k, 256k | 2, 3, 9 |
| Swap cold load not measured on this PC; outside figure 4.0 s for a 5 GB model on an RTX 4070 | `04-research-1.md` §3 | Swap may exceed the 30 s budget | Measure cold load and swap time for slot models and Ornith | 3, 4 |
| Qwen3.5 llama.cpp bugs: #20614, #20837, #20861, #20182, #20833, #21919, #24737/PR #25024, #32348 | `04-research-1.md` §6 | Tool calls, thinking mode or long prompts may fail; #21919 can crash on long text | Pre-flight table with build version and pass/fail; workarounds (`--no-cache-prompt`, thinking off, newer build) | 1, 2, 3, 4, 9 |
| Tool calling is mid-range (BFCL-V4 50.3); MCP attach is experimental | `04-research-1.md` §4; `Qwen_Qwen3.5-4B.md` §3 | Long tool chains or many tools may fail; MCP child runs with server privileges | Few simple tools; test one tool turn first; record attach way and tool-call count | 2, 5, 6, 7 |
| QLoRA for Qwen3.5 not recommended; bf16 LoRA 10 GB tight; untested on Windows 10 + CUDA 13.5 | `Qwen_Qwen3.5-4B.md` §9, §10 | Training path uncertain (training is not in this plan's phases) | Test LoRA only if training starts; 0.8B bf16 LoRA (3 GB) is the easy first test | later |
| Ornith QLoRA 8–10 GB estimate; Unsloth support for Ornith-1.5-9B not confirmed | `ornith-ai_Ornith-1.5-9B.md` §9, §10 | Training Ornith on this card is unproven | Test only if training starts | later |
| Current llama.cpp build with Qwen3.5 (PR #19468), MTP (PR #20533, PR #22673) untested here | `Qwen_Qwen3.5-4B.md` §9; `04-research-1.md` §2 | Server may not load or run correctly | Install newest build; load 4B; log the build number | 1, 2 |
| Ornith 256k with `q8_0` KV = 10.83 GB, tight, estimate, not tested | `ornith-ai_Ornith-1.5-9B.md` §5 | May fail to load on 11.0 GB usable | Try it alone; record pass or fail | 4, 9 |
| Bubba 4B + Ornith at 4k = 10.36 GB, tight | `ornith-ai_Ornith-1.5-9B.md` §5 + `Qwen_Qwen3.5-4B.md` §5 | Swap-in may not fit beside 4B | Load and measure; if it fails, use Ornith alone | 4 |
| Ornith MTP gain (+49.5% at 80k) comes from unconfirmed hardware | `ornith-ai_Ornith-1.5-9B.md` §6 | The gain may not repeat on the RTX 3060 | MTP on/off test at 4k, 32k, 128k | 4 |
| Vision projector memory not measured (4B 0.5–1.5 GB est; 0.8B 0.3–1.0 GB est; Ornith file 0.92 GB; 4.5B 0.56–0.99 GB; 12B 0.18 GB) | `Qwen_Qwen3.5-4B.md` §5; `Qwen_Qwen3.5-0.8B.md` §5; Ornith §4; `google_gemma-4-E4B-it.md` §4; `google_gemma-4-12B-it.md` §4 | Vision request may not fit with a swap-in loaded | Image test at 4k; record VRAM | 2, 4 |
| Ornith speed sits on the 50 tok/s line (~40–50 est; 45–53 scaled real runs) | `ornith-ai_Ornith-1.5-9B.md` §6 | Ornith may miss the floor at 4k without MTP | Measure at 4k; test MTP | 4 |
| Ornith scores are vendor self-reported; no independent replication | `ornith-ai_Ornith-1.5-9B.md` §3 | Scores may not hold | Run own coding task test | 4 |
| Ornith licence lineage (built on Qwen3.5 and Gemma 4 per vendor) | `ornith-ai_Ornith-1.5-9B.md` §1 | Check before publishing | Licence check list | 10 |
| 1-hour cap per chat | mrbubba machine fact | Long phases can be cut | One phase per session; save state in vault + README | all |
| 4-core i5 CPU; all prompt-read speeds are estimates | `Qwen_Qwen3.5-4B.md` §6 | Prompt reading may be slower than reported | Measure prompt speed at 4k, 32k | 2 |
| Scores from different tests (LiveCodeBench vs SWE-bench) | reports | Wrong model comparisons | Only compare on own tests | all |
| `Qwen_Qwen3.5-2B` and 0.8B YaRN 1M not claimed | `Qwen_Qwen3.5-2B.md` §2, §9 | 1M context only on 4B and 9B, quality not validated | Do not use above 262,144 | all |

## 10. Open decisions for mrbubba

1. **Is the 50 tok/s floor hard at long context?** Draft 4 keeps 50 tok/s as the floor at 4k–32k. Ornith sits at ~40–50 tok/s at 4k (45–53 scaled real runs), and the third-party 4B figure at 128k is 32.7 tok/s (q4_0 KV, experimental). If the floor is hard everywhere, Ornith stays a swap-in sidecar and long-context 4B use is accepted as below the floor. If it is soft for long context, Ornith can also be a second brain. This question stays open.
2. **Ornith alone at 128k.** Do we allow dropping Bubba 4B during long coding sessions? Draft 4 says yes (Mode C).
3. **Sidecars to keep.** Which optional sidecars do we actually load: Bubba 4.5B (audio), Bubba 12B, Bubba Coder 7B, Bubba 7B A1B MoE, Bubba Reasoner 7B, Bubba Translator 7B? Draft 4 lists them as optional and loads none by default.
4. **Memory model upgrade.** Default pair is Bubba Embed 0.6B + Bubba Rerank 0.6B (about 1.3 GB estimate). Test the upgrade pair (Bubba Embed 4B + Bubba Rerank 0.6B, about 3.1 GB estimate) after the 0.6B pair passes the recall test in Phase 5; decide whether to keep it.
5. **Training later.** Not in this plan. When training starts, the easy first step is bf16 LoRA on Bubba 0.8B (3 GB min), then Bubba 2B (5 GB), then Bubba 4B (10 GB, tight).
6. **Confirm helper names before publishing.** Draft 4 uses Bubba 4.5B (Gemma 4 E4B; effective count), Bubba Reasoner 7B and Bubba Translator 7B to follow the naming rule. See [[02-names]].

Settled by mrbubba on 2026-12-17: system name **Bubba 4B Ultra Hybrid**; drafter starts with **Bubba 0.8B** in an interchangeable slot. Drafter choice is no longer an open decision: the slot uses one setting, `drafter.model`, and the Phase 3 acceptance test runs 0.8B and 2B.

Settled by mrbubba in draft 4: the build is new. The old archive `E:\bubba.rar` is left packed and not used; no old part is restored (the old "Restore and review old parts" phase and the old END GOAL section C are removed). All app folders come from `config/paths.json` (the old disk-split question is closed).

## 11. Sources (files read for this draft)

- `E:\Bubba\VaultTeaching.md`
- `E:\Bubba\BaseResearch\SuggestedBase.md`
- `E:\Bubba\BaseResearch\Qwen_Qwen3.5-4B.md`
- `E:\Bubba\BaseResearch\Qwen_Qwen3.5-0.8B.md`
- `E:\Bubba\BaseResearch\Qwen_Qwen3.5-2B.md`
- `E:\Bubba\BaseResearch\ornith-ai_Ornith-1.5-9B.md`
- `E:\Bubba\BaseResearch\google_gemma-4-E4B-it.md`
- `E:\Bubba\BaseResearch\google_gemma-4-12B-it.md` (opened for draft 2; numbers checked)
- `E:\Bubba\BaseResearch\ibm-granite_granite-4.0-h-tiny.md`
- `E:\Bubba\BaseResearch\Qwen_Qwen2.5-Coder-7B-Instruct.md`
- `E:\Bubba\BaseResearch\tiiuae_Falcon-H1R-7B.md`
- `E:\Bubba\BaseResearch\tencent_Hy-MT3-7B.md`
- `E:\Bubba\GamePlan\03-audit-1.md`
- `E:\Bubba\GamePlan\04-research-1.md` (web source links are inside it: llama.cpp docs/PRs/issues, HF model cards, llama-swap, third-party tests)
- `E:\Bubba\GamePlan\06-audit-2.md` (independent audit of draft 2)
- `E:\Bubba\GamePlan\07-audit-3.md` (independent audit of draft 3)

Sources for machine facts:
- Report headers: `SuggestedBase.md` (RTX 3060 12 GB, 28 SMs, i5-6600K, 32 GB RAM); `ibm-granite_granite-4.0-h-tiny.md` (Windows 10, i5-6600K, 32 GB RAM, CUDA 13.5).
- **mrbubba machine facts (2026-12-17):** Windows 10; E: 2 TB HDD; F: 256 GB SSD; RAM cap 60% = 19.2 GB; 3 Ultra + 3 High chats; 1-hour session cap; `E:\bubba.rar` path. All app folders come from `config/paths.json`; `E:\bubba.rar` is the old archive, left packed and not used.

Note: draft 1 cited a "brief" file that is not in the repository. Draft 2 removed those citations. The five paired VRAM sums in draft 1 (5.1, 5.9, 10.36, 9.3, 12.5) are simple sums of the report rows cited in §2; the new sums (6.4, 7.2, 8.2, 10.1, 10.6, 12.4, 18.73, 10.9) are the same kind of simple sum and are marked estimate. Gemma 4 12B numbers now come from the report itself (`google_gemma-4-12B-it.md`), not from `SuggestedBase.md`.
