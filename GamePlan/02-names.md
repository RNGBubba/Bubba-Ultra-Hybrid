# 02 — Names (draft 4)

Date: 2026-12-17. Status: draft 4. Related: [[00-END-GOAL]], [[01-gameplan]], [[SuggestedBase]], [[VaultTeaching]].

[[VaultTeaching]] (`E:\Bubba\VaultTeaching.md`) is a HARD rule for every doc.
Plain meanings for the words used here are in [[01-gameplan]] §1 ("Words used in this plan").
Short forms: **sidecar** = an extra model loaded only when a task needs it. **PLE** = per-layer embeddings: extra lookup tables that add file size but little work per token. **MoE** = mixture of experts: many expert blocks exist, only a few run per token.

mrbubba asked what to put in the name. This file gives the naming rule, the 8 candidate system names with mrbubba's choice, and the helper names.

## The naming rule

1. **Dense models** (one set of weights used for every token) are named **"Bubba <count>"**.
   Example: the main model is **"Bubba 4B"** (Qwen3.5-4B, 4.66B parameters, rounded like the report does).
2. **MoE models** (a mixture of experts: many small expert blocks, only a few run per token) show total then active:
   **"Bubba <total> A<active> MoE"**. Example: "Bubba 7B A1B MoE".
3. Role words may come before or after the count when two models would otherwise share a name. Draft 4 uses **role before count** for consistency: "Bubba Coder 7B", "Bubba Reasoner 7B", "Bubba Translator 7B", "Bubba Embed 0.6B", "Bubba Rerank 0.6B".
4. Never use the upstream brand (Qwen, Gemma, Ornith, Granite, Falcon, etc.) as our name. Say the upstream model in the notes and licence files.

## Candidate names for the whole system (8)

The system is more than one model: main brain + drafter slot model + swap-in sidecars + memory + J-Space + graph, all over one server.
The name should say that this is a build, not a single model.

| # | Name | What it says | Why it fits | Follows the rule? |
| --- | --- | --- | --- | --- |
| 1 | **Bubba 4B Ultra Hybrid** | core model + build style | Keeps the exact dense-core name "Bubba 4B" and adds words that describe the build: "Ultra" = full feature set, "Hybrid" = loaded core plus swap-in models and tools. Short and clear. | **Best fit — chosen by mrbubba (2026-12-17)** |
| 2 | Bubba 4B Ultra Hybrid System | same, formal | Good for a title page or release name. Longer; "System" adds little. | Good fit |
| 3 | Bubba 4B Ultra Stack | core + "stack" | A "stack" is the set of parts that work together (models, server, memory, tools). Clear to developers. | Good fit |
| 4 | Bubba 4B Ultra Hub | core + "hub" | A "hub" is one server that hosts the models and tools. Says how it is used. | Good fit |
| 5 | Bubba 4B Ultra Mesh | core + "mesh" | A "mesh" is a net of linked parts. Points at memory, J-Space and graph being linked. | Good fit |
| 6 | Bubba Ultra Hybrid | family name, no size | Safe if the main brain changes from 4B to another model later. Loses the rule's size part. | Partial (no size) |
| 7 | BubbaAI 4B Ultra Hybrid | brand first | Uses the project brand "BubbaAI". Looks like a product line more than a model name. | Weak fit |
| 8 | Bubba 4B Ultra Engine | core + "engine" | Says there is a server and a swap system behind it. But "engine" is also the word for the software that runs the models (llama.cpp), so it can confuse. | Partial (name clash) |

**Chosen system name: "Bubba 4B Ultra Hybrid" (mrbubba's choice, 2026-12-17).**
It follows the rule best: it starts with the exact dense-core name "Bubba 4B" and then names the build. The main model by itself stays "Bubba 4B".

**Note only (not chosen):** "Bubba Ultra Hybrid" (candidate 6) drops the size part. Keep it only as a family name note if the main brain changes later.

## Helper and sidecar names

These follow the rule. Numbers come from the reports in `E:\Bubba\BaseResearch\` and from `04-research-1.md` §1.

| Bubba name | Upstream model | Type | Rule note |
| --- | --- | --- | --- |
| Bubba 4B | Qwen3.5-4B | dense 4.66B | Main brain. Rule example. |
| Bubba 0.8B | Qwen3.5-0.8B | dense 0.87B | Drafter slot (first choice) and router. |
| Bubba 2B | Qwen3.5-2B | dense 2.27B | Drafter slot alternative and router. |
| Bubba 9B | Ornith-1.5-9B | dense 9.65B | Coding swap-in sidecar. |
| Bubba Coder 7B | Qwen2.5-Coder-7B-Instruct | dense 7.62B | Role before count (rule 3). |
| Bubba 7B A1B MoE | granite-4.0-h-tiny | MoE 7B total / 1B active | Rule 2 example. |
| Bubba 12B | Gemma 4 12B Unified | dense 11.95B | Multimodal + 256k sidecar. |
| Bubba 4.5B | Gemma 4 E4B | 8B total (PLE) / 4.5B effective, dense | Count = effective work per token (4.5B). Replaces draft 1 "Bubba E4B". Upstream label E4B stays in notes. |
| Bubba Reasoner 7B | Falcon-H1R-7B | dense 7.59B | Role before count (rule 3). Replaces draft 1 "Bubba 7B Reasoner". |
| Bubba Translator 7B | tencent/Hy-MT3-7B | dense 7.50B | Role before count (rule 3). Replaces draft 1 "Bubba 7B Translator". |
| Bubba Embed 0.6B | Qwen3-Embedding-0.6B | dense 0.6B | Memory embedder. Role before count. Apache 2.0. |
| Bubba Rerank 0.6B | Qwen3-Reranker-0.6B | dense 0.6B | Memory reranker. Role before count. Apache 2.0. |
| Bubba Embed 4B | Qwen3-Embedding-4B | dense 4B | Optional upgrade embedder for memory. |

## Name notes

1. **Bubba 4.5B (upstream label Gemma 4 E4B).** The rule says dense models are "Bubba <count>". Gemma 4 E4B has 8B total parameters with per-layer embeddings (PLE) and 4.5B effective work per token. Draft 4 uses "Bubba 4.5B" (effective count) so the name follows rule 1. "Bubba 8B" would clash with LFM2.5-8B-A1B ("Bubba 8B A1.5B MoE") if that model is ever loaded. mrbubba can confirm the name before publishing.
2. **The 7B helpers.** Draft 4 settles the names as **Bubba Reasoner 7B** and **Bubba Translator 7B** (role before count, same as Bubba Coder 7B). The 7B MoE keeps **Bubba 7B A1B MoE** (rule 2).
3. **Older names.** Older notes may use older names. Do not delete old notes; add a note that says the new name.
4. **Upstream names.** Qwen, Gemma, Ornith, Granite, Falcon, Hy-MT3 and the other upstream names appear only in notes, sources and licence files. They are never our public name.

See [[01-gameplan]] §3 "The model roster" for the roles and numbers.
