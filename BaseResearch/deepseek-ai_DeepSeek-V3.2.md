# deepseek-ai/DeepSeek-V3.2 — DeepSeek-V3.2 (MoE: 671B per card, 685B in HF repo, reasoning + agentic)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown. Reference only: this model cannot run on the RTX 3060 12 GB / 32 GB RAM machine.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `deepseek-ai/DeepSeek-V3.2` (base: `deepseek-ai/DeepSeek-V3.2-Exp-Base`) |
| Author | DeepSeek-AI |
| Release date | 1 December 2025 |
| Licence (exact) | MIT (`license: mit`). Model card: "This repository and the model weights are licensed under the MIT License." |
| Rename allowed | Yes. MIT lets you modify and rebrand; keep the copyright and licence notice. |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | MIT notice only. Sibling `DeepSeek-V3.2-Speciale` is API-only at launch and has no tool calls. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 671B (model card PDF) / 685B in the HF safetensors (685.4B; the extra ~14B is the MTP module) | model card PDF; HF repo |
| Params active | 37B per token (MoE) | model card PDF; config.json |
| Layers | 61 (first 3 layers dense, `first_k_dense_replace: 3`) | config.json |
| MoE layout | 256 routed experts + 1 shared expert; 8 routed per token (`num_experts_per_tok: 8`); `moe_intermediate_size` 2048; `n_group` 8, `topk_group` 4; scoring sigmoid, `noaux_tc`; routed scaling 2.5 | config.json |
| Attention | MLA (multi-head latent attention): `kv_lora_rank` 512, `q_lora_rank` 1536, `qk_nope_head_dim` 128, `qk_rope_head_dim` 64, `v_head_dim` 128. **DeepSeek Sparse Attention (DSA)**: lightning indexer with `index_n_heads` 64, `index_head_dim` 128, `index_topk` 2048. 128 attention heads | config.json |
| MTP | Yes. `num_nextn_predict_layers: 1` | config.json |
| Context length | 163,840 tokens (config `max_position_embeddings`). The DeepSeek V3.2 model card PDF says 128K | config.json; model card PDF |
| Vocab size / tokenizer | 129,280; DeepSeek tokenizer (HF transformers AutoTokenizer) | config.json |
| Modalities | Text only | model card |
| Precision | Source weights FP8 (E4M3, block 128×128, `ue8m0` scales) | config.json |
| Training cutoff | May 2025 (per inferbase listing; not in the model card text) | inferbase.ai |

## 3. Benchmarks (with links)

Scores are from Table 2 of the DeepSeek-V3.2 technical report (arXiv 2512.02556; thinking mode, temperature 1.0, 128K context). The HF model card also shows them as an image (`assets/benchmark.png`).

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU-Pro (EM) | 85.0 | https://arxiv.org/html/2512.02556 |
| Reasoning | GPQA Diamond (Pass@1) | 82.4 | same |
| Reasoning | Humanity's Last Exam (Pass@1) | 25.1 (no tools) / 40.8 (with tools) | same |
| Math | AIME 2025 (Pass@1) | 93.1 | same |
| Math | HMMT Feb 2025 / Nov 2025 (Pass@1) | 92.5 / 90.2 | same |
| Math | IMOAnswerBench (Pass@1) | 78.3 | same |
| Coding | LiveCodeBench (Pass@1-CoT) | 83.3 | same |
| Coding | Codeforces rating | 2386 | same |
| Agentic coding | SWE-bench Verified (resolved) | 73.1 | same |
| Agentic coding | SWE-bench Multilingual (resolved) | 70.2 | same |
| Agentic coding | Terminal-Bench 2.0 (accuracy) | 46.4 | same |
| Web agent | BrowseComp (Pass@1) | 51.4 (67.6 with context management) | same |
| Web agent | BrowseComp-ZH (Pass@1) | 65.0 | same |
| Tool use | tau2-Bench (Pass@1) | 80.3 | same |
| Tool use | MCP-Universe (success rate) | 45.9 | same |
| Tool use | MCP-Mark (Pass@1) | 38.0 | same |
| Tool use | Tool-Decathlon (Pass@1) | 35.2 | same |
| Factuality | SimpleQA Verified | 27.5 | https://evals.report/models/deepseek-v3-2 |

Same table, comparison with GPT-5 (high): V3.2 is close on MMLU-Pro (85.0 vs 87.5), GPQA Diamond (82.4 vs 85.7), AIME 2025 (93.1 vs 94.6), LiveCodeBench (83.3 vs 84.5) and SWE-bench Verified (73.1 vs 74.9); it is higher on Terminal-Bench 2.0 (46.4 vs 35.2), SWE-bench Multilingual (70.2 vs 55.3) and HMMT Feb 2025 (92.5 vs 88.3); it is lower on HLE no-tools (25.1 vs 26.3).

The launch news adds: V3.2 is "your daily driver at GPT-5 level performance"; V3.2-Speciale "surpasses GPT-5" with gold-medal results in IMO 2025, CMO 2025, ICPC World Finals and IOI 2025; V3.2 is the first DeepSeek model to integrate thinking directly into tool use (thinking and non-thinking modes); agent training used 1,800+ environments and 85k+ complex instructions.

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| FP8 source weights | about 689-690 GB | llmrun.dev; ai-opensource.com |
| BF16 | about 1.37 TB | llmrun.dev |
| Q8_0 GGUF | 689.2 GB | llmrun.dev quant table |
| Q6_K GGUF | 569.3 GB | same |
| Q5_K_M GGUF | 492.2 GB | same |
| Q4_K_M GGUF (unsloth/DeepSeek-V3.2-GGUF) | 405.4 GB | same; everylocalai.com |
| Smallest listed GGUF build | 161.28 GB | atomic.chat |

## 5. KV cache and VRAM

Formula (MLA, bf16 = 2 bytes per value):
`KV bytes per token per layer = (kv_lora_rank + qk_rope_head_dim) × bytes = (512 + 64) × 2 = 1152 bytes`
61 layers → 70,272 bytes/token = 68.6 KiB/token (bf16). In FP8 KV: 34.3 KiB/token.

DSA indexer extra (ESTIMATE): the indexer caches a key per token per layer of `index_head_dim` 128 in FP8 (1 byte): 128 × 61 = 7,808 bytes/token = 7.6 KiB/token.

| Context | MLA KV bf16 | MLA KV FP8 (half) | Indexer extra (estimate) |
| --- | --- | --- | --- |
| 4k | 0.29 GB | 0.14 GB | 0.03 GB |
| 32k | 2.30 GB | 1.15 GB | 0.26 GB |
| 128k | 9.21 GB | 4.61 GB | 1.02 GB |
| 256k | 18.42 GB | 9.21 GB | 2.05 GB |

VRAM: impossible on this machine. Q4_K_M weights alone are 405.4 GB; the smallest GGUF build is 161 GB. The machine has 12 GB VRAM + 32 GB RAM = 44 GB total. At 4k with Q4 weights the model would need about 405.4 + 0.29 + overhead ≈ 406 GB.

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Not runnable. It cannot be loaded, so there is no tok/s number for this machine.

For context only, on a hypothetical GPU big enough to hold the 405.4 GB Q4 file: active 37B at Q4 ≈ 37 × 4.9 bits / 8 ≈ 22.7 GB read per token → 234-288 GB/s ÷ 22.7 GB = 10-13 tok/s (estimate). That is a bandwidth-only estimate; no such single card is assumed here.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Not feasible here | 671B (685B in HF) needs hundreds of GB of GPU memory |
| Experts | Very hard | 256 routed experts |
| Layers (add/drop) | Very hard | 61 layers, MLA + DSA + MoE |
| Attention (MLA, DSA indexer) | Very hard | Custom kernels; DSA is new (2025) |
| KV cache layout | Hard | Compressed latent cache (576 values/token/layer) plus indexer cache |
| Tokenizer | Hard | 129K vocab |
| Embeddings | Hard | Very large matrices |
| Context extension | Very hard | 163,840 trained positions with YaRN factor 40 |
| Architecture changes | Very hard | Needs DeepSeek's own kernels (vLLM/SGLang) |
| Full retraining | No | Server-scale job |

## 8. What it already has

- MoE: Yes (256 routed + 1 shared, 8 active, 37B active).
- Hybrid attention: No sliding-window hybrid. Uses MLA compressed KV plus DSA sparse attention (each token attends to `index_topk` 2048 selected positions).
- MTP: Yes (1 next-token prediction layer).
- Reasoning mode: Yes (thinking mode; thinking with tools).
- Tool calling: Yes; the new chat template includes thinking-in-tool-use.
- Vision / audio: No. Text only.
- Long context: 163,840 (config) / 128K (card PDF).
- Chat template: **No Jinja chat template.** The repo provides Python encoding scripts in the `encoding` folder (`encoding_dsv32.py`, `encode_messages`, `parse_message_from_completion_text`). A `developer` role exists for search-agent scenarios only.

## 9. What cannot be added / limits

- 671B parameters (685B in the HF safetensors, including the MTP module): does not fit the machine by an order of magnitude.
- No Jinja chat template; Mistral/vLLM parsers will not work out of the box; you must use the Python encoding scripts or vLLM/SGLang.
- Text only; no vision or audio.
- The model card warns the output parsing helper handles only well-formed strings and is not production-safe.
- Licence: MIT notice only.
- Support: GGUF builds exist (unsloth/DeepSeek-V3.2-GGUF); llama.cpp support for the `deepseek_v32` architecture was not verified in this session; vLLM/SGLang are the documented runtimes. Even a 1.58-bit build is far above 44 GB.

## 10. Fine-tune support on RTX 3060 12 GB

- Not feasible. 671B total (685B in HF, including MTP) / 37B active; QLoRA would still need hundreds of GB. No Unsloth fine-tune guide for DeepSeek-V3.2 was found; Unsloth publishes GGUF quants only for running.

## 11. Fit with BubbaAI

- Memory / coding / agentic / reasoning / tools: DeepSeek-V3.2 is the strongest of the batch on paper (GPT-5-level claim, thinking in tool use, DSA for long context). But it is a server/API model.
- Sub-agents: not local.
- Sidecar fit: none on this machine. Its ideas are useful design references for BubbaAI: compressed KV (MLA), sparse attention (DSA) and thinking-with-tools training.
- Speed vs 50+ tok/s goal: not applicable locally. Consider it through DeepSeek's API if a hosted brain is ever acceptable.

## 12. Sources

- Model card: https://huggingface.co/deepseek-ai/DeepSeek-V3.2
- Config: https://huggingface.co/deepseek-ai/DeepSeek-V3.2/raw/main/config.json
- Launch news (1 Dec 2025): https://www.deepseek.com/en/news/deepseek-v3-2/
- Model card PDF (release date 1 Dec 2025, 671B/37B, 128K): https://fe-static.deepseek.com/chat/transparency/deepseek-v3.2-model-card-0414-EN.pdf
- Technical report (benchmark scores, Table 2): https://arxiv.org/html/2512.02556
- Benchmark score listing (SimpleQA Verified 27.5): https://evals.report/models/deepseek-v3-2
- GGUF and weight sizes: https://llmrun.dev/model/deepseek-ai-deepseek-v3-2 ; https://everylocalai.com/model/deepseek-v3-2 ; https://atomic.chat/models/deepseek-v3-2
- Params (third-party; 685B HF safetensors count) and context: https://selfhost.directory/models/deepseek-ai/deepseek-v3.2 ; https://openmodeldrops.com/models/deepseek-ai/DeepSeek-V3.2
- Training cutoff (third party): https://inferbase.ai/models/deepseek-v3-2
