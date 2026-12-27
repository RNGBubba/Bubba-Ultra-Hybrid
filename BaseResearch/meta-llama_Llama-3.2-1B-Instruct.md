# Meta Llama 3.2 1B Instruct

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `meta-llama/Llama-3.2-1B-Instruct` (gated) |
| Author | Meta |
| Release date | 2024-09-25 (HF API created 2024-09-18) |
| Parameters | 1.24B stored, dense |
| Context | 128,000 native |
| Mode | Chat/instruct; text only; tool calling via chat template |

**Licence in plain words:**

- Llama 3.2 Community License: free commercial and research use while the product has no more than 700 million monthly active users; above that Meta must grant a separate licence.
- Redistribution of the model or derivatives is allowed with duties: include the agreement, display "Built with Llama" on the product UI or docs, keep the Notice file, derivative model names must begin with "Llama", and the Acceptable Use Policy applies. Private local use is not distribution.

## 2. Parameters, architecture, context

- 16 layers, hidden 2048, 32 Q / 8 KV heads, head dim 64, vocab 128,256, tied embeddings. Full attention; no sliding window, no MoE, no vision.
- Old 2024 model; included because it is cheap, fast and has a real measured 3060 run. Superseded by Qwen3.5-2B/4B and Gemma 4 E2B for capability.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. The 1B card table was not copied in this pass; it is a low-capability legacy model and should not be picked on benchmark scores.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 0.81 GB | unsloth; 4-bit table uses this |
| Q8_0 GGUF | 1.32 GB | unsloth; 8-bit table uses this |
| Q4_0 GGUF | 0.77 GB | unsloth |
| BF16 | about 2.47 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

16 full layers x 8 KV heads x 64 dim x 2 x 2 bytes = 32 KiB per token. No sliding window.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.27 | 0.13 |  |
| 32k | 1.07 | 0.54 |  |
| 128k | 4.29 | 2.15 |  |
| 256k | 8.59 | 4.29 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 1.88 | yes | 2.39 | yes |  |
| 32k | 2.68 | yes | 3.19 | yes |  |
| 128k | 5.90 | yes | 6.41 | yes |  |
| 256k | 10.20 | yes | 10.71 | yes | beyond native context (extrapolated) |

At 4-bit, even 256k fp16 KV (extrapolated beyond 128k native) is 10.2 GB and fits. At 8-bit, 256k is 10.7 GB (fits). 128k native is comfortable at both.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short / 4k | 188 | 6,070 | Measured: LocalScore / rigbench listing, RTX 3060 12 GB, Q4_K_M, llamafile; depth not stated |
| 8k / 32k / 128k / 256k | not measured | not measured | No source |

One measured 3060 entry reports 188 tok/s output and 6,070 tok/s prompt with Q4_K_M in llamafile. That is the fastest measured pair in this pass, typical for a 1.2B model. No depth-dependent rows were found.

**Not measured / owner's decision:** Speed at 8k, 32k, 128k and 256k; the depth of the 188/6,070 run; real tool-call quality. Measure at 8k and 32k if used as a drafter/router. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | Full fine-tune with optimizer no on 12 GB; 1.24B weights are 2.47 GB. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits easily; Unsloth supports Llama 3.2 1B. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 128,256 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: depth prune needs retraining. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Llama 3.1/3.2 chat template supports tools; test parser. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Old and small: low knowledge, reasoning and agentic capability versus 2026 2-4B models.
- Licence has a 700M MAU cap and a derivative naming rule (must start with "Llama"), which conflicts with a "Bubba" product name if weights are redistributed.
- No measurements beyond one short-context row.
- 128k native, 256k is extrapolation.

## 9. Verdict for BubbaAI

A fast, tiny utility model (188 tok/s, 6,070 prompt) but not a Bubba brain: old, weak, and the naming rule forces any redistributed derivative to start with "Llama". Keep only as an optional local drafter/classifier where the licence naming is acceptable.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct
- https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct/raw/main/config.json
- https://huggingface.co/unsloth/Llama-3.2-1B-Instruct-GGUF
- https://localscore.ai/accelerator/43
- https://rigbench.pages.dev/gpu/nvidia-rtx-3060
