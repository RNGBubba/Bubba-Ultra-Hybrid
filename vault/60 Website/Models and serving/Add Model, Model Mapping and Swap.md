# Add Model, Model Mapping and Swap

Part: Website. Folder: `60 Website\Models and serving\`. Written for vault batch 1 (2026-12-29) from `scripts\model_sources.py`, `scripts\front_door_config.py`, `scripts\website_service.py` and `website\app.js` (pass 131a, 2026-12-28, and pass 138). No model was loaded for this note.

The site can use models beyond the shipped five: a GGUF file on this PC, a folder of GGUFs, a local model server, or a remote endpoint. **Add Model...** creates the source, and **Swap** maps an app model id like `bubba-4b` to that source so Chat, Coding and Modes use it without changing the tracked config. This note explains the source records, the mapping, the runtime config and the swap buttons. Read [[Models and Endpoints]] for the hub, [[Remote Endpoints and Local Model Servers]] for endpoint details, and [[Serving Front Door and API Key]] for the runtime file.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Model source | One place a model comes from: `shipped` (a bundled entry), `local` (a GGUF under `models\` or a chosen folder) or `endpoint` (a server at a base address). |
| Local model id | The id made for a local GGUF: `user-<slug>-<short hash>`. |
| Registry | `website\data\model-sources\registry.json`, the list of local models and their files. |
| Model map | `website\data\model-sources\model-map.json`, the table that points an app model id at a source. |
| App model id | A model id the website uses, such as `bubba-9b-long`. Five are in `config\website.json`. |
| Runtime config | `config\llama-swap.runtime.yaml`, the untracked copy of the tracked `config\llama-swap.yaml` plus mapping entries and the serving key. llama-swap reads this copy. |
| Alias | A second name for a llama-swap entry, added with `--alias <app id>` and the YAML `aliases:` list. |
| Endpoint bridge | A small local forwarder on `127.0.0.1` that adds the endpoint key and forwards chat requests to the remote base address. |
| Fit estimate | Weights + KV cache + 1 GB overhead, used to warn before a swap. See [[Context Limits and GGUF Scan]]. |

## Add Model

At the bottom of every searchable model picker (see [[Model Picker and Search]]) sits the **Add Model...** row. It opens a popup inside the page: the page never navigates away. **More settings** switches to Settings > Models in place.

| Source | Steps |
| --- | --- |
| GGUF file or folder | Pick one `.gguf` file or a folder to scan. The reader reads each header (no weights, no model run) and lists what it finds, with context windows. You confirm the models to add. |
| Local server | Choose a preset: Ollama (`http://127.0.0.1:11434/v1`), LM Studio (`http://127.0.0.1:1234/v1`), llama.cpp (`http://127.0.0.1:8080/v1`, with a **Use 8093 instead** button when 8080 is our front door), vLLM (`http://127.0.0.1:8000/v1`), or a custom base address. The site probes `/v1/models` and shows the model ids the server reports. |
| Remote endpoint | Type a base address with or without `/v1`; the site normalises it to end in `/v1`, asks the server for its model ids, and lets you add an optional key. |

The routes behind the popup are `POST /api/model-sources/scan`, `POST /api/model-sources/local` (add a local GGUF record), `POST /api/model-sources/local/remove`, `GET /api/model-sources` (list everything) and the endpoint routes in [[Remote Endpoints and Local Model Servers]]. A local GGUF record is written as a YAML fragment under `config\user-models\`, gets an id `user-<slug>-<short hash>`, and is listed in the registry with its file path, size, header facts and fit estimate. Local model records are kept in the user's data folder and are not part of the download list or licence list. Separately, a local test GGUF in `models\` (such as the 0.5B test model) stays untracked in git and is not shipped.

## Mapping and Swap

The mapping table points an app model id at one source. `POST /api/model-sources/map` saves one row; `POST /api/model-sources/map/clear` removes it (the app id goes back to its shipped entry). Three mapping kinds exist:

- **shipped** (no mapping): the app id uses its bundled llama-swap entry.
- **local**: the app id uses a local GGUF entry, with `--alias <app id>` so the front door accepts both the source id and the app id.
- **endpoint**: the app id uses an endpoint target (`endpoint:<base_url>/v1|<model_id>`). The runtime config starts a loopback endpoint bridge on a free port; the forwarder program is `scripts\endpoint_bridge.py` (7,859 bytes). The endpoint key is passed to the bridge in an environment variable named `BUBBA_SWAP_EP_<hash>`, never written into the YAML.

The **Swap** button on each 03 Models card opens the same mapping as a dialog. Pick a source, confirm, and the card shows the swapped tag and the line "Was: <old name>". The swap takes effect on the next message, not on a reply already running. A swap to a missing local model counts as not available: Modes drop to a lower mode and say so, and the card shows the warning. **Swap back** clears the row and returns the shipped entry.

## The runtime config builder

`scripts\front_door_config.py` (743 lines) builds the runtime copy without ever editing the tracked YAML:

1. Read the tracked `config\llama-swap.yaml` (7 entries, 4 groups, the shipped text).
2. For each mapping row, add or change an entry: a copied shipped block with a new key and `--alias <app id>` and any saved context window; a local block with the GGUF path and `--alias`; or an endpoint block pointing at a bridge process with its env var name.
3. Turn on `includeAliasesInList` so alias ids show in `/v1/models` beside the source ids.
4. If the serving key is on, append `apiKeys:` (see [[Serving Front Door and API Key]]).
5. Write the result to `config\llama-swap.runtime.yaml` (gitignored) and record whether the text changed. llama-swap is reloaded only when the generated text really changed, so an unchanged Save does not restart a running model.

```mermaid
flowchart LR
    A[Tracked config/llama-swap.yaml] --> D[front_door_config.py]
    B[model-map.json rows] --> D
    C[registry.json local models] --> D
    K[Serving key file] --> D
    D --> E[config/llama-swap.runtime.yaml]
    E --> F[llama-swap 8080]
    F --> G[App id or alias request]
    G --> H{Mapping kind}
    H -->|shipped| I[Shipped GGUF entry]
    H -->|local| J[Local GGUF with --alias app id]
    H -->|endpoint| L[Loopback bridge with key in env var]
```

## Worked example

1. You press **Add Model...** in the Chat picker, pick **File on this PC**, choose `models\qwen-test-Q4_K_M.gguf` and add it. The site scans the header and saves a `user-qwen-test-<hash>` record.
2. On 03 Models you press **Swap** on the `bubba-4b` card and pick the new local model. `POST /api/model-sources/map` saves `bubba-4b -> local:user-qwen-test-<hash>`.
3. `front_door_config.py` adds an entry with `--alias bubba-4b`, `includeAliasesInList` is on, and the runtime config is rewritten. The front door reloads. The card now shows `swapped · local GGUF` and "Was: Bubba 4B (Mode A)".
4. You send a chat message. It names `bubba-4b`; llama-swap answers with the local GGUF. You press **Swap back**; the runtime config returns to the shipped entry and the card loses the swapped tag.

## Checks and limits

`model_sources_test.py` passes 63/63. The front-door swap test passed 41/41 at the time it was written. Details are in `GamePlan\131a-model-sources.md` and the pass-138 records. If generating the runtime text fails, the service reports the error and leaves the old runtime file in place; a broken map row cannot silently produce an invalid config.

## Links

- Parent hub: [[Trainer Website]]
- Hub: [[Models and Endpoints]]
- Siblings: [[Models Tab and Fleet Control]], [[Serving Front Door and API Key]], [[Context Limits and GGUF Scan]], [[Remote Endpoints and Local Model Servers]]
- Related: [[Model Reasoning Levels]], [[Bubba Modes and Stop]], [[Model Picker and Search]], [[Engine]], [[Index]]
