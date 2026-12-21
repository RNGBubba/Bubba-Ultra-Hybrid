# Model licences

Checked 2026-12-21. This file covers the models used by BubbaAI and the like-sized model used for comparison.

## Base model (Bubba 4B = Qwen3.5-4B): licence file missing on disk

The licence file that came with the base model is missing.
The `models\` folder on disk holds only the 8 `.gguf` files; it has no `LICENSE`, `NOTICE` or model card file.
Therefore this file does not quote the licence text and does not guess it.
The upstream model card (https://huggingface.co/Qwen/Qwen3.5-4B, read 2026-12-17) lists the licence as Apache-2.0 and links https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/LICENSE.
Before publishing, the owner must download that upstream licence text, add it here (with any copyright or notice text), read it, and confirm the duties.

## Renamed, weights unchanged, changes made

- Bubba 4B is a display name for Qwen3.5-4B. The file is `Qwen3.5-4B-Q4_K_M.gguf`, unmodified.
- The other Bubba names are display names for the upstream models listed in `NOTICE`.
- Changes made: display names, prompts, config files and the local services of this project.
- No changes were made to the weights, architecture, tokenizer or GGUF files.

## Licence by model (from the model cards read 2026-12-17; full texts not on disk)

| Bubba name | Upstream model | Licence listed on the card | Card link | Licence text on disk? |
| --- | --- | --- | --- | --- |
| Bubba 4B | Qwen3.5-4B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-4B | No |
| Bubba 0.8B | Qwen3.5-0.8B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-0.8B | No |
| Bubba 2B | Qwen3.5-2B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-2B | No |
| Bubba 9B | Ornith-1.5-9B | MIT | https://huggingface.co/ornith-ai/Ornith-1.5-9B | No |
| Bubba Embed 0.6B | Qwen3-Embedding-0.6B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3-Embedding-0.6B | No |
| Bubba Rerank 0.6B | Qwen3-Reranker-0.6B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3-Reranker-0.6B | No |
| Gemma 3 4B (comparison only, not shipped) | google/gemma-3-4b-it | Gemma Terms of Use (not Apache 2.0) | https://ai.google.dev/gemma/terms | No |

## Revenue cap

No revenue cap has been set for this project: no amount or wording exists in the project today.
The owner must decide the revenue-cap terms before publishing.
The MIT licence for our own scripts, website and docs (`LICENSE`) sets no revenue cap of its own.
The upstream model licences must be read when the missing base-model licence file is added.

## What to do before publishing

1. Add the upstream licence texts and copyright or notice lines from the model pages.
2. Update `NOTICE` and this file with the exact texts.
3. Ask the owner for the revenue-cap decision.
