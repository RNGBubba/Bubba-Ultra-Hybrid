# Words - Models and Engine

Status: written 2026-12-29 for vault batch 2. Level: User and Builder.
Folder: `90 Reference\Terms\`. Part of the hub [[Words List]].

This page is the entry point for model and engine words (vault batch 3, 2026-12-30). It defines model and engine words added or sharpened in vault batches 2 and 3. The main table in
[[Words List]] still holds every older term. Start here when a note about startup, model files or
training uses a word you do not know.

| Word | Plain meaning |
| --- | --- |
| Training Python | The separate Python copy that holds the deep learning packages (torch, transformers, peft, gguf, Pillow). The website never imports it. The worker launches it by `BUBBA_TRAINING_PYTHON` or a path in `config\finetune.json`. |
| App Python | The normal Python that runs the website, services and tests. It uses the standard library only. |
| Data folder | The folder chosen in first start for live data: `memory\`, `graph\`, `jspace\`, `website-data\`, `logs\`, `backups\` and settings. Saved in `config\paths.json`. See [[Paths and Portability]]. |
| Port block | A group of ports reserved together by one process. The base block is 8080 to 8090; tests use blocks from 18000. |
| Copy ports | A moved port block used for a second test copy in the same session, for example with `BUBBA_PORT_BASE`. The website and every service move together. |
| Launcher | The start and stop files a user clicks or runs: `Start Bubba.cmd`, `Stop Bubba.cmd` on Windows, and the shell versions elsewhere. See [[Launchers and Start Stop Flow]]. |
| Runtime folder | A folder first start creates under the project or the data folder when missing (`model\`, `temp\`, `logs\`, `backups\`, `python-packages\`). |
| Model package | A shipped model entry: a `.gguf` file plus any sidecar file it needs (MTP head, projector, LoRA adapter). |
| Fine-tune target | One trainable part of the stack. There are eight: `main_4b`, `embedder_06b`, `reranker_06b`, `drafter_08b`, `drafter_2b`, `sidecar_9b`, `mtp_4b` and `vision_4b`. |
| Trainer worker | The child process `scripts\finetune_worker.py` that runs one fine-tune job and writes its progress, events and checkpoints. |
| Sidecar trainer | A trainer for a small extra part rather than the main chat model: embedder, reranker, MTP head or vision projector. |
| Export plan | The `export_plan.json` file written into a run folder. It lists the files, steps, commands, tool checks, install steps and switch-back steps for turning an adapter into a model file. |
| Adapter GGUF | A LoRA adapter converted to the GGUF format (about 50 to 100 MB) that `llama-server --lora` loads without merging it into the base. |
| Merge | Adding a trained LoRA adapter into the 16-bit base weights to make one ordinary model folder. |
| Sharded merge | A merge that does one block group at a time so the 9B base stays under 32 GB of RAM. |
| Auto-merge | The default rule that a completed real run exports its adapter and swaps it into the active model for that part. It never runs for dry runs or failed runs. |
| Auto-merge snapshot | The saved copy of the old active model file and the config lines it replaced, under `backups\auto-merge\<target>\`. Five are kept per target. |
| Rollback (fine-tune) | Restoring an auto-merge snapshot and its config lines so the old model is active again. |
| Base download | The files fetched by `scripts\fetch_trainer_bases.py` into `training\base\<name>\`: safetensors weights plus a manifest with sizes and SHA-256 values. |
| Training folder | The local-only `training\` folder: base weights, datasets, checkpoints and copied llama.cpp converters. It is not in git. |
| Quant type | The compression level of a GGUF file: Q4_K_M (about 4 bits, medium quality) for chat models, Q8_0 (8 bits, more exact) for embedder, reranker and projector, Q4_0 for the MTP head. |
| Load mode (MTP head) | Loading the small MTP head as a draft model beside the main 4B model. It needs `--spec-type draft-mtp` and `--model-draft`. |
| Projector rows | The image, prompt and answer lines used to train the vision projector. Each image is opened and checked before training. |
| Contrastive loss | A training loss that pulls a query's number list close to its positive text and away from its hard negatives. |
| Hard negative | A text that looks similar to the right answer but is wrong. It makes the embedder and reranker sharper. |
| Logits | The raw scores a model gives every next token before it picks one. A full-size logits tensor is what the sliced loss avoids. |
| Context limit | The largest context window (input plus output tokens) a model may use, saved per model in `website/data/model-sources/context-limits.json`. Key forms are `front:<app id>`, `local:<model id>` and `endpoint:<base url>/v1|<model id>`; lowest allowed value 256, highest 10,000,000. See [[Context Limits and GGUF Scan]]. |
| Model source | Any place a model comes from: a shipped front-door model, a local GGUF file or folder, a local model server, or a remote endpoint. Sources are recorded in `website/data/model-sources/registry.json` and mapped in `model-map.json`. See [[Add Model, Model Mapping and Swap]]. |
| Serving key | The optional password that protects the llama-swap front door on 8080. It looks like `sk-` plus 32 hex characters, lives only in the untracked file `config/serving-auth.json`, and clients send it as `Authorization: Bearer <key>`. See [[Serving Front Door and API Key]]. |
| First start | The one-time setup wizard in `scripts/first_start.py` that runs before the stack starts. It asks for a data folder and offers to install the pinned Python packages, then writes the answers to `config/setup.json` (`first_start_done: true`). Later starts ask nothing. See [[First Start Walkthrough]]. |
| Served model name | The model id that the front door on 8080 answers to in `/v1/models` and accepts in a chat request. It can be a shipped app id (for example `bubba-4b`), a mapped id or an alias. See [[Models and Endpoints]]. |
| Slot alias | A second name for a llama-swap model entry, added with `--alias <app id>` and the YAML `aliases:` list by `scripts/front_door_config.py`, so the front door accepts both the source model id and the app id. `includeAliasesInList` makes aliases show in `/v1/models` too. See [[Add Model, Model Mapping and Swap]]. |

## Links

- [[Words List]]
- [[Words - Website, Chat and Coding]]
- [[Words - Memory, J-Space and Graph]]
- [[Words - Training, Benchmarks, Safety and Release]]
- [[Paths and Portability]]
- [[Trainer Engines and Training Data Pipeline]]
- [[Index]]
