# 04 — Research pass 1: gaps that block the game plan

Date: 2026-12-17. Scope: desktop research only (web pages read on this date). No GPU, no model load, no downloads. Target PC: RTX 3060 12 GB (11.0 GB usable, estimate), 32 GB RAM, Windows 10, models on F: SSD. Read-only except this file. Related: [[01-gameplan]], [[00-END-GOAL]], [[SuggestedBase]].

Rules: every fact has a link. Values marked **estimate** are estimates. "Not found" means no published source was found.

## 1. Embedding and reranker models for memory / graph

llama.cpp runs embedding models with `--embedding` (endpoint `/v1/embeddings`) and rerankers with `--rerank` (endpoint `/reranking`). The README names `bge-reranker-v2-m3` as an example reranker. Source: [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

| Model | Role | Licence | GGUF size | Score (self-reported unless noted) | Runs in llama.cpp? |
| --- | --- | --- | --- | --- | --- |
| Qwen3-Embedding-0.6B | Embedder | Apache 2.0 | ~0.64 GB Q8_0 | MTEB multilingual 64.33 | Yes: official GGUF, 32k context, up to 1024 dims ([HF](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF), [scores](https://github.com/QwenLM/Qwen3-Embedding), [size](https://intelligibberish.com/articles/best-local-embedding-and-reranker-models-by-vram)) |
| Qwen3-Embedding-4B | Embedder | Apache 2.0 | ~2.5 GB Q4_K_M | MTEB multilingual 69.45 | Yes; score from Qwen GitHub table; size from [VRAM guide](https://intelligibberish.com/articles/best-local-embedding-and-reranker-models-by-vram) |
| Qwen3-Reranker-0.6B | Reranker | Apache 2.0 | 639 MB Q8_0 | MTEB-R 65.80 | Yes: ggml-org GGUF, used with `--rerank` ([HF](https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF), [example](https://github.com/ggml-org/llama.cpp/issues/16407), [scores](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B)) |
| bge-reranker-v2-m3 | Reranker | Apache 2.0 | 636 MB Q8_0 / 438 MB Q4_K_M | MTEB-R 57.03 | Yes, named in llama.cpp README ([HF](https://huggingface.co/smarttasks/bge-reranker-v2-m3-GGUF), [scores](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B)) |
| bge-m3 (dense) | Embedder | MIT | ~1.2 GB FP16 | retrieval mean 90.2 (multilingual) | Yes (GGUF exists); score from [ranking](https://gpuwerk.com/blog/best-open-embedding-models) |

Excluded: jina-embeddings-v3 (CC BY-NC 4.0, non-commercial, [card](https://huggingface.co/jinaai/jina-embeddings-v3)); EmbeddingGemma-300m (Gemma terms, not Apache, [card](https://huggingface.co/google/embeddinggemma-300m)). Scores are vendor card/GitHub numbers; a small third-party English test put Qwen3-Reranker-0.6B ahead of bge-reranker-v2-m3 ([tokenflow](https://tokenflow.dev/notes/chinese-retrieval-benchmark)). EMBEDDING SPEED in tok/s: **not found** for these sources. Measure in Phase 6.

**Top 2 picks (each is an embedder + reranker pair):**
1. **Budget: Qwen3-Embedding-0.6B + Qwen3-Reranker-0.6B.** About **1.3 GB** total (0.64 + 0.64). Both Apache 2.0, both fit beside Bubba 4B + 0.8B at 4k.
2. **Upgrade: Qwen3-Embedding-4B (Q4_K_M) + Qwen3-Reranker-0.6B.** About **3.1 GB** total (2.5 + 0.64). Better retrieval score. Check fit at 256k mode; else run it on CPU/RAM or only at short context.

Alternative: bge-m3 + bge-reranker-v2-m3 has MIT + Apache 2.0 licences, about 1.8 GB. Pick 1 first; test pick 2 later.

## 2. Speculative decoding (drafter) with llama.cpp

Source for flags: [docs/speculative.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md) and [server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md). The old flags `--draft-max` / `--draft-min` are removed; the new names are `--spec-draft-n-max` (default 3) and `--spec-draft-n-min`.

**Does llama.cpp support a separate draft model for Qwen3.5-4B?** Yes, with the classic draft path:
- `--spec-type draft-simple` plus `--spec-draft-model DRAFT.gguf` (alias `-md`). Draft offload: `--spec-draft-ngl auto|all|N` (default auto). See [speculative.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md) and the [flag guide](https://refusalrate.com/speculative-decoding-llama-cpp).

**Do Qwen3.5-0.8B or 2B work as draft?** Only if the tokenizer matches. llama.cpp checks this at startup: same vocab type, same special tokens, vocab size within a small limit, same token text. A mismatch stops speculation ([common/speculative.cpp](https://github.com/ggml-org/llama.cpp/blob/455d8e4be/common/speculative.cpp); [agate](https://ainevo.online/guides/llama-cpp-speculative-decoding-draft-model)). Qwen3.5-0.8B is from the same Qwen3.5 family, and llama.cpp's own PR text uses "Qwen3.5 0.8B" as a draft example ([PR #22787](https://github.com/ggml-org/llama.cpp/pull/22787)). Verify on first run in the server log. Published tok/s for 4B + 0.8B draft: **not found**.

**How Qwen3.5 MTP works in llama.cpp.** Qwen3.5 dense models (0.8B–27B) carry a built-in MTP head. With it, no separate draft model is needed: the GGUF contains the head ([PR #20700](https://github.com/ggml-org/llama.cpp/pull/20700), [MTP PR #20533](https://github.com/ggml-org/llama.cpp/pull/20533)). The server option is `--spec-type draft-mtp`; it "uses MTP heads from the main model" ([speculative.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md)). General MTP support merged on 16 May 2026 ([PR #22673](https://github.com/ggml-org/llama.cpp/pull/22673)); Unsloth's card says MTP gives about 1.5–2x faster generation and lists MTP GGUF files ([Unsloth](https://huggingface.co/unsloth/Qwen3.5-9B-MTP-GGUF)). PR #22673 reports about 75% acceptance with 3 draft tokens and more than 2x speed-up on Qwen3.6. A third-party RTX 4060 Laptop 8 GB test of Qwen3.5-4B with MTP: 69.0 -> 93.0 tok/s (+35%), acceptance about 68% ([insidentally](https://www.insidentally.com/articles/000051)). Ornith-1.5-9B also ships MTP; a Radeon 780M test on llama.cpp b10354 got about +38% ([note.com](https://note.com/sakuya_mikagami/n/n6e9b5bc629dc?hl=en)).

**Can drafting work at 256k?** With the separate draft model, no, within 11.0 GB. The draft context is synced with the main context ([PR #22787](https://github.com/ggml-org/llama.cpp/pull/22787)) and has its own context option `-cd` / `--ctx-size-draft`. So the 0.8B must read the same 256k prompt. Estimates: 4B at 256k is 7.9 GB and both at 256k is 12.5 GB ([[01-gameplan]] §2). That does not fit. The built-in MTP head is the only draft option at 256k, because it adds only a small head and KV inside the 4B GGUF (its KV size was not measured yet; test in Phase 3).

## 3. Swapping models on demand

| Tool | Licence | How it decides which model to load | Cold load (published) | Stable the cloud API vendor endpoint? |
| --- | --- | --- | --- | --- |
| llama-swap (Go proxy, YAML config) | MIT ([repo](https://github.com/mostlygeek/llama-swap)) | Reads the `model` field; stops the conflicting server, starts the right one, waits for health check; groups / matrix rules say which models may share VRAM; `ttl` unloads idle models ([features](https://llama-swap.ai/features), [TTL docs](https://llama-swap.ai/docs/guides/model-runtime/ttl-and-unloading)) | RTX 4070 12 GB (WSL2), llama-swap v272, c2048: Qwen3 8B Q4_K_M 5.0 GB = **4.0 s** cold, 2.0 s warm; 14B 9 GB = 6.1 s; VRAM returned to ~190–344 MiB before the next load ([test](https://mypcrig.com/blog/llama-swap-multi-model-vram-guide-2026)) | Yes, one address for all clients; supports any HTTP backend |
| llama-server router mode | MIT ([repo](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE)) | Reads the `model` field; auto-loads from `--models-dir` or `--models-preset`; LRU unload at `--models-max` (default 4) or `--models-memory-margin`; `--sleep-idle-seconds` ([README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [blog](https://huggingface.co/blog/ggml-org/model-management-in-llamacpp)) | No measured time published for 4–6 GB on this card; docs say "loading time depends on model size" | Yes, built into llama-server; each model runs as its own process |
| LM Studio | Proprietary, free for personal and internal business use; no redistribution ([terms](https://lmstudio.ai/terms)) | GUI model picker; one model loaded at a time by the app | Not found | Yes (chat-completions compatible server) but weak for headless service use ([comparison](https://mypcrig.com/blog/llama-swap-multi-model-vram-guide-2026)) |
| vLLM (+ sleep mode) | Apache 2.0 ([repo](https://github.com/vllm-project/vllm)) | Server loads one model at start; sleep/wake endpoints free and restore GPU memory; Linux-focused ([sleep docs](https://docs.vllm.ai/en/stable/features/sleep_mode), [runtimes](https://www.developersdigest.tech/local-models/runtimes)) | Sleep 3–6 s / wake 4–7 s on a GB300 node for a very large model ([blog](https://vllm.ai/blog/2026-12-07-sleep-whole-gpu)); not a 3060 number | Yes, but heavy for Windows 10 + 12 GB |

**Recommendation: llama-swap** (first), **llama-server router mode** (second). llama-swap fits the plan best because it can pin a group ("4B + 0.8B stay") while swapping Ornith in, gives per-model launch flags, and checks health before forwarding. Router mode is close: one fewer component, but it limits loaded models by count or memory margin, not by named groups. Both keep one stable chat-completions compatible address for clients. The plan's 30 s swap budget is well above the measured ~4 s for a 5 GB model on SSD. A hand-written swap manager is not needed.

## 4. Attaching memory, J-Space and graph services to llama-server

Supported ways, from [server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [function-calling.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md) and [MCP PR #26062](https://github.com/ggml-org/llama.cpp/pull/26062):

1. **chat-completions compatible chat + client-side tools (`/v1/chat/completions`).** The caller sends `tools` in the request. The model replies with a `tool_call`; the caller runs the tool (HTTP call to the memory/J-Space/graph service on 127.0.0.1) and sends the result back. Needs the model's tool template (`--jinja`, on by default in current builds per [vdf.ai](https://vdf.ai/blog/llama-cpp-server-guide)). Native tool formats are listed for Qwen 2.5 and others; an unknown template falls back to a "Generic" handler that may use more tokens ([function-calling.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)).
2. **MCP servers inside llama-server.** Since PR #26062 (merged 2026-07-24), `llama-server --mcp-servers-config mcp.json` (or `--mcp-servers-json`) starts MCP servers as child processes. **Stdio transport only**; each tool appears as `<server>_<tool>` in `GET /tools` and in Llama Chat, and "the model calls them like any other tool". Experimental; the child process runs with the server's own privileges. Remote HTTP MCP is not supported directly ([README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [vdf.ai](https://vdf.ai/blog/llama-cpp-server-guide)).
3. **Built-in server tools (`--tools all`).** Experimental file/tool access for Llama Chat. The `/tools` REST endpoint is internal and "do NOT use" for downstream apps ([README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)).
4. **System prompt injection.** Always available: put memory/graph context in the system message. No tool call needed.

**What Qwen3.5-4B's tool calling (BFCL-V4 50.3) is likely to handle: an estimate.** The score is mid-range: the model should manage a few simple, well-described tools with one or two arguments (for example `memory_search(query)` and `graph_lookup(entity)`). Long chains, many tools, or nested arguments are risky. Known Qwen3.5-in-llama.cpp tool bugs (see §6) add risk when thinking mode is on and prompt caching is used. Test in Phase 3 and 6; keep the tool list short, and try tool turns with thinking off if errors appear.

**Recommendation:** for memory/J-Space/graph, way 1 is the safest plan (services expose plain HTTP tool endpoints; a small tool loop in the server/website calls them). Add way 2 (stdio MCP) if the services can be wrapped as stdio MCP servers; then llama-server runs the loop. Use way 4 for read-only context.

## 5. Qwen3.5-4B real-world speed at long context

Published RTX 3060 12 GB runs exist up to 128k. They are llama-bench runs, Q4_K_M, flash attention on, marked "not verified — experimental" ([LocalMaxxing 4K](https://www.localmaxxing.com/en/runs/cmrxqmx8r00teo4014gawkyl4/qwen3-5-4b-q4-k-m-rtx-3060-84-1-tps), [128K](https://www.localmaxxing.com/en/runs/cmrxqmyyv00two4014ybsxknr/qwen3-5-4b-q4-k-m-rtx-3060-32-7-tps)):

| Context (Q4_K_M, RTX 3060 12 GB) | tok/s (output) |
| --- | --- |
| 4K | 81.3–84.1 |
| 8K | 81.3 |
| 32K | 68.1 |
| 64K | 47.7 |
| 96K | 38.9 |
| 128K (run used `-ctk q4_0 -ctv q4_0`) | 32.7 |
| 256K | **not found** |

So the plan's "no estimate" at 128k can be replaced by **32.7 tok/s, third-party experimental** (not a server number; KV was q4_0, not `q8_0`). At **256k there is no published speed on a 12 GB card**; Phase 3 must measure it. Note the 128k figure is below the 50 tok/s floor, as the plan already expects for long context.

## 6. Known problems with Qwen3.5-4B and Ornith-1.5-9B in llama.cpp

All from llama.cpp GitHub issues/PRs. Fix status in the build we pick is not verified here; check in Phase 2–3.

- **Tool call inside `<think>` with prompt cache** — Qwen3.5-4B and 9B sometimes emit `<tool_call>` inside the thinking block when the prompt cache is on; `--no-cache-prompt` avoids it ([#20614](https://github.com/ggml-org/llama.cpp/issues/20614)).
- **Tool calls printed as XML when thinking is on** — Qwen3.5-9B emits XML and stops; works with `enable_thinking:false` ([#20837](https://github.com/ggml-org/llama.cpp/issues/20837)).
- **Prefill + thinking error** — 400 "Assistant response prefill is incompatible with enable_thinking" with OpenCode ([#20861](https://github.com/ggml-org/llama.cpp/issues/20861)).
- **Thinking mode control** — some builds ignored `enable_thinking:false` ([#20182](https://github.com/ggml-org/llama.cpp/issues/20182)); 2B thought by default in b8227–b8460 ([#20833](https://github.com/ggml-org/llama.cpp/issues/20833)).
- **Long-text tokenizer crash** — stack overflow when tokenizing long text for any Qwen3.5 model on some builds ([#21919](https://github.com/ggml-org/llama.cpp/issues/21919), April 2026). This is serious for the 256k mode; test long prompts first.
- **GGUF with fine-tune or no MTP block fails to load** — missing `blk.<N>.attn_norm.weight`; fixed by [PR #25024](https://github.com/ggml-org/llama.cpp/pull/25024) (closes [#24737](https://github.com/ggml-org/llama.cpp/issues/24737)).
- **`tool_choice=required` fails with prompt-cache reuse** — Qwen3.5-9B ([#32348](https://github.com/ggml-org/llama.cpp/issues/32348), Nov 2026).
- **Ornith-1.5-9B:** no llama.cpp bug issue found in this search. The vendor card uses `llama-server -hf hf.co/ornith-ai/Ornith-1.5-9B-GGUF --port 8000 -c 262144` ([card](https://huggingface.co/ornith-ai/Ornith-1.5-9B)).

## What this changes in the game plan

1. **Gap closed: embedding/reranker.** Add to §2/§3: Qwen3-Embedding-0.6B (0.64 GB) + Qwen3-Reranker-0.6B (0.64 GB) = **~1.3 GB estimate** at 4k; both Apache 2.0. At 256k mode, 9.3 + 1.3 = 10.6 GB → run them on CPU/RAM or at short context. Open decision 5 is answered (test in Phase 6).
2. **Drafter flags corrected (§4.1).** Use `--spec-type draft-simple --spec-draft-model <0.8B GGUF>` (old `--draft-max` is removed). Add the built-in option `--spec-type draft-mtp` with no extra weights. This may make the 0.8B redundant as a drafter (it stays as router). Open decision 1 gets an extra option.
3. **256k drafting rule confirmed.** Separate drafting cannot work at 256k (both models need the same context: estimate 12.5 GB). Add: MTP inside 4B is the only 256k draft option; measure its extra VRAM.
4. **Swap manager replaced (§4.2).** Use **llama-swap** (MIT) with groups, or llama-server router mode (MIT). Replace the hand-written stop/start steps. Measured cold start to first token: ~4.0 s for a 5 GB model (RTX 4070, WSL2); keep the 30 s budget.
5. **Tool attach documented (§5).** Add the three ways: client-side tools over `/v1/chat/completions`, stdio MCP via `--mcp-servers-config` (experimental), system prompt injection. Treat Qwen3.5-4B tool use as "few simple tools", not long chains (estimate).
6. **Numbers to add in §3 and §9.** 128k speed: **32.7 tok/s** (third-party, RTX 3060, llama-bench, q4_0 KV, experimental). 256k speed: still **no estimate** — measure.
7. **New risks in §9.** Qwen3.5 thinking/tool-call bugs and the long-text tokenizer crash (#21919). Add a Phase 3 test: long prompt at 256k, tool call with thinking on/off, prompt cache on/off.

## Top 2 picks and what I could not find

**Top 2 picks:** (1) Memory models: **Qwen3-Embedding-0.6B + Qwen3-Reranker-0.6B** (~1.3 GB, Apache 2.0). (2) Model swapper: **llama-swap** with groups (MIT), with llama-server router mode as backup.

**Could not find:** embedding/reranker speed in tok/s on this hardware; 256k speed for Qwen3.5-4B on any 12 GB card; published speedup for a Qwen3.5-4B + Qwen3.5-0.8B separate-draft pair; cold load time of llama.cpp router mode for a 4–6 GB model; any Ornith-1.5-9B llama.cpp bug report; fix status of the Qwen3.5 issues in the exact build we will use.
