# Trainer Engines and Training Data Pipeline

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Fine-tuning\`.

**LoRA** (low-rank adaptation) is a training method that keeps the big base model frozen and
learns a small set of extra weights called an **adapter**. **QLoRA** is the same method with the
base model loaded in 4-bit form to save graphics memory. The adapter is small enough to save,
merge or convert later. A **base model** is the original unmodified weights. Here base weights are
safetensors files (Hugging Face's tensor file format), not `.gguf` files.

## The five trainer scripts

| Script | Target | Method | Dataset kind |
| --- | --- | --- | --- |
| `scripts\bubba_trainer.py` | Main 4B, drafter 0.8B and 2B, Ornith 9B sidecar | QLoRA by default (4-bit NF4 base, double quantization, bf16 compute), LoRA rank 16, `--method lora` loads bf16 instead | text, chat or classification rows |
| `scripts\bubba_embed_trainer.py` | Embedder 0.6B | LoRA rank 16, InfoNCE contrastive loss with hard negatives, output stays 1024 numbers | triples `query`, `positive`, `negatives` |
| `scripts\bubba_rerank_trainer.py` | Reranker 0.6B | LoRA rank 16, pointwise or listwise yes/no loss | triples `query`, `positive`, `negatives` |
| `scripts\bubba_mtp_trainer.py` | MTP head (15 `mtp.*` tensors) | Trains only the small head on top of the frozen 4B base | text rows |
| `scripts\bubba_vision_trainer.py` | Vision projector (6 merger tensors) | Trains only the projector on top of the frozen 4B base | image, prompt, answer rows |

All five share the same worker contract: write `progress.json` each step, read `control.json` for
pause or stop, save resumable `.pt` checkpoints, and write `adapter_final` at completion.
`--check` validates the base folder and the dataset without importing the deep learning library.
`scripts\trainer_common.py` holds the shared helpers for the sidecar trainers.

## Where the base weights come from

`scripts\fetch_trainer_bases.py` reads the base folder and source page from each target in
`config\finetune.json`. It asks the Hugging Face API for the current revision and file list, then
downloads and verifies every file into `training\base\<name>\` with a manifest. `--check-only`
verifies files already on disk and downloads nothing. Nothing downloads by itself. The main 4B
base is about 9.3 GB. See `START.md` section 7 for the full list.

## The data pipeline

`scripts\trainer_data.py` builds JSONL dataset files from local data. It reads live stores
read-only and never overwrites: a new file gets `-2`, `-3`, and so on. Its kinds include:

| Kind | Input | What it builds |
| --- | --- | --- |
| `memory` | `memory\memory.db` (read-only) | triple rows for the embedder and reranker |
| `router` | router fixed prompts and labels | classification rows for the drafter slot |
| `format-classification` | `{"text", "label"}` rows | text examples with `prompt` and `label` |
| `images` | image and caption rows | a clean copy with absolute paths for the vision trainer |
| `vision` | a folder of images plus `captions.txt` | image, prompt, answer rows |
| `tool-chat` | `query`, `tools`, `answers` rows | a `TOOLS:` block plus the tool call |
| `chat-messages` | `messages` rows | a plain chat transcript |
| `commit-edit` | old and new file rows | `TASK:`, `CURRENT CODE:`, `UPDATED CODE:` |
| `subagent-pair` | `brief`, `report` rows | delegated task plus report text |
| `reasoning-cot` | question, solution, thinking rows | question, reasoning, response, final answer |

The six specialty datasets built with these kinds are listed in [[Fine-tuning Datasets]].

## GPU memory lesson

The main trainer computes its language-model loss in sequence slices of `--loss-chunk` tokens
(default 256) instead of building one full-size logits tensor. A full logits tensor plus its
float32 softmax took about 5 GB on top of the 4.3 GB 4-bit model and pushed a 12 GB card to
11.98 GB at the first test. With the sliced loss, a 2,048-token step is expected to stay near 7 to
8.5 GB. That peak is a plan estimate, not a measured full run yet. `--max-seq 2048` is the default
cap in `config\finetune.json` for that reason.

## Example training command

From `config\finetune.json` (`local_trainer_command`), with placeholders filled by the worker:

```
{python} -B scripts\bubba_trainer.py --base {base} --site-model {model} --dataset {dataset} ^
  --context {context} --max-seq 2048 --rank {rank} --lr {lr} --batch {batch} --grad-accum {grad_accum} ^
  --steps {steps} --step {step} --checkpoint-every {checkpoint_every} --checkpoint-dir {checkpoint_dir} ^
  --resume {resume_checkpoint} --run-dir {run_dir} --ram-pct {ram_pct} --eval-data {eval_dataset}
```

The `^` is a line continuation in `cmd.exe`. In the config the command is one JSON list, so no
continuation is needed.

## Pipeline diagram

```
base safetensors (training\base\<name>)
        +                                    dataset rows (training\data\... or website dataset)
        |                                              |
        |                                              v
        |                                   scripts\trainer_data.py (convert, cap, guard)
        |                                              |
        v                                              v
   trainer script (QLoRA/LoRA)  <---- worker fills placeholders ----  config\finetune.json
        |
        +--> checkpoints (.pt) each N steps
        +--> progress.json, events.jsonl
        +--> adapter_final (adapter_config.json + adapter_model.safetensors)
        |
        v
   export: merge adapter into base -> convert to GGUF -> quantize -> place under models\
```

## Limits

- A full real training step has not completed on the owner's GPU yet. The 2-step test showed the
  memory problem that led to the sliced loss. The trainer, bases, packages and save hook are in
  place, and the dry-run path and planning are proved with light tests.
- The Ornith 9B base is too large for a normal bf16 merge on this PC (about 38.6 GB RAM needed).
  Use the LoRA adapter route or the sharded merge fallback. See
  [[Fine-tune Export, Quantize and Publish]].

## Links

- [[Own Trainer Design]]
- [[Trainer Sidecars Design]]
- [[Trainer Sidecars Build]]
- [[Fine-tuning Datasets]]
- [[Fine-tuner UI Guide]]
- [[Fine-tune Job Lifecycle]]
- [[Fine-tune Export, Quantize and Publish]]
- [[Index]]
