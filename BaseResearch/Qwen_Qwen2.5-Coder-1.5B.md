# Qwen2.5-Coder-1.5B-Instruct

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen2.5-Coder-1.5B-Instruct` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2024-09-18 (HF API created) |
| Parameters | 1.54B stored, dense, tied embeddings |
| Context | 32,768 native; YaRN to 131,072 (vLLM only per card; GGUF conflict) |
| Mode | Code generation/repair; non-thinking instruct; not agentic-tool focused |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No warranty. Unlike the 3B Coder, this 1.5B is Apache-2.0.

## 2. Parameters, architecture, context

- Qwen2 architecture: 28 layers, hidden 1536, 12 Q / 2 KV heads, head dim 128, vocab 151,936, tied embeddings, full attention.
- Context 32,768 native; YaRN to 131,072 is vLLM-only per card; unofficial 128k GGUFs exist but llama.cpp support is a conflict to test.
- Old 2024 model; useful now only as a very fast small code helper or drafter.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. The 2024 card benchmark table was not copied in this pass.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 0.99 GB | unsloth; 4-bit table uses this |
| Q8_0 GGUF | 1.65 GB | unsloth; 8-bit table uses this |
| BF16 | 3.09 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

28 full layers x 2 KV heads x 128 dim x 2 x 2 bytes = 28 KiB per token. No sliding window.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.23 | 0.12 |  |
| 32k | 0.94 | 0.47 |  |
| 128k | 3.76 | 1.88 | beyond native context (extrapolated) |
| 256k | 7.52 | 3.76 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 2.02 | yes | 2.68 | yes |  |
| 32k | 2.73 | yes | 3.39 | yes |  |
| 128k | 5.55 | yes | 6.21 | yes | beyond native context (extrapolated) |
| 256k | 9.31 | yes | 9.97 | yes | beyond native context (extrapolated) |

Fits everything easily: at 4-bit 32k is 2.7 GB, 128k is 5.6 GB, 256k is 9.3 GB (all fit by memory, but anything past 32k is unverified YaRN). At 8-bit 256k is 9.9 GB (fits).

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short (quant and depth not stated) | 219.9 | not measured | Measured claim: GPU Battle benchmark page, RTX 3060 12 GB; no quant or context stated |
| 32k / 128k / 256k | not measured | not measured | No source; calculator estimates (~215 tok/s Q4 4k) are not measurements |

GPU Battle reports 219.9 tok/s measured on an RTX 3060 for Qwen2.5-Coder-1.5B, but the page read here does not give the quant, prompt or depth. That is a measured claim with incomplete detail. Calculator estimates around 215 tok/s at 4k are estimates, not measurements.

**Not measured / owner's decision:** Prompt speed, quant/context of the 219.9 claim, and all rows past short prompt. Measure Q4_K_M at 4k/8k/32k, with prompt tok/s, if it is used as a drafter or code helper. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | Full fine-tune may fit on 12 GB for 1.54B with small batch and optimizer tricks; QLoRA is safer. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits easily; Unsloth supports this model. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 151,936 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: depth prune needs retraining. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | No agentic tool training claimed; use plain code prompt. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Old 2024 1.5B; weak for 2026 agentic/coding tasks versus Granite 4.2 3B, LFM3 1.7B, Gemma 4 E2B.
- The only 3060 speed claim lacks quant and context detail; prompt speed is unmeasured.
- 32k native; YaRN/GGUF support conflict above 32k.
- Not tool/agent focused.

## 9. Verdict for BubbaAI

Apache 2.0 and very cheap (0.99 GB Q4), with a 219.9 tok/s measured claim on a 3060. It is best as a tiny code-completion helper or drafter, not a main brain. For commercial work, prefer newer Apache 2.0 3B models.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct
- https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct/raw/main/config.json
- https://huggingface.co/unsloth/Qwen2.5-Coder-1.5B-Instruct-GGUF
- https://gpubattle.com/guides/qwen2-5-coder-1-5b-gpu-benchmarks
- https://willitrunai.com/can-run/qwen-2.5-coder-1.5b-on-rtx-3060-12gb
