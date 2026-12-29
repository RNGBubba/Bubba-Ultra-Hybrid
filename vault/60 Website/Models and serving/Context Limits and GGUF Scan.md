# Context Limits and GGUF Scan

Part: Website. Folder: `60 Website\Models and serving\`. Written for vault batch 1 (2026-12-29) from `scripts\model_limits.py`, `scripts\gguf_reader.py`, `scripts\website_service.py` and `website\app.js`. No model was loaded for this note.

A context limit is the largest window of tokens a model may use: the prompt you send plus the reply it writes. The website can scan a GGUF file's header (or ask a local server) to learn what window a model supports, check what fits on this PC, and save a limit per model. This note explains GGUF, the header scan, the fit estimate, the stored keys and the controls. Read [[Add Model, Model Mapping and Swap]] for where scanned models come from and [[Models Tab and Fleet Control]] for the cards that show the limit.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Context window | The number of tokens a model can read and write in one call. |
| Token | A chunk of text the model counts as one unit (about a short word piece). |
| Context limit | The window saved for one model in the website, at most 10,000,000 and at least 256 tokens. |
| GGUF | The single-file model format used by llama.cpp. It starts with a header and a list of named metadata values (key/value pairs), then the weights. |
| Header scan | Reading only the first part of a GGUF file (magic, version, metadata) to learn the model's architecture, layer count, head count, embedding size and declared context length. No weights are loaded and no model runs. |
| KV cache | The memory a model needs to remember the tokens of the current conversation (key and value tensors). It grows with the context window. |
| Fit estimate | A safety estimate: model weights + KV cache at the chosen window + 1 GB overhead must fit in GPU memory. |
| Shard | One piece of a split GGUF file, named like `model-00001-of-00003.gguf`. |
| mmproj | A separate vision projector file that pairs with a GGUF model. |
| Endpoint | A model server at a base address (`http://.../v1`) that answers chat requests. |

## The scan (`scripts\gguf_reader.py`)

`scripts\gguf_reader.py` (477 lines) reads only the header. It checks the `GGUF` magic, the version, tensor count and metadata, and reads the standard keys: architecture, block or layer count, head count, embedding length, attention head count, rope settings and the declared `context_length`. It does not read tensor data, does not load the file into memory and starts no `llama-server`; a scan uses no GPU.

- **Split shards:** when a file name ends `-00001-of-0000N.gguf`, the reader finds the other shards in the folder to read the full metadata and treats the set as one model.
- **Vision projector pairing:** a file named `mmproj-*.gguf` is recognised as a projector and paired with its base model when the names match.
- **Unknown values:** when a key is missing, the scan reports it as unknown rather than making up a number. A model with an unknown context length needs a limit you set by hand.

For an endpoint, the scan asks the server's `/v1/models`, `/props` and `/v1/models/<id>` answers. Many servers report a trained window there. If the probe gives nothing, the limit stays unknown unless a known spec is on record. The route `POST /api/context-limits/scan` runs the scan; `GET /api/context-limits` lists the saved limits.

## The fit estimate (`scripts\model_limits.py`)

`scripts\model_limits.py` (533 lines, 21,447 bytes) works out the largest window that should fit:

- **Weights:** the model file size, split across the loaded layers.
- **KV cache:** the memory for the key and value tensors at the chosen window, from the layer count, head count, embedding size and cache type.
- **Overhead:** a 1 GB allowance for the rest of the server process.

The estimate starts conservative: llama-server's own fitter is told to keep a 1024 MiB margin (`--fit-target 1024`) and may shrink the window to at least 4096 (`--fit-ctx 4096`) if memory is tight. The page shows the declared window, the estimated safe window and a plain reason when the limit is above the safe window. All of this is an estimate measured from file metadata, not a GPU run: no model is loaded to prove it.

## Stored limits and key forms

Limits live in `website\data\model-sources\context-limits.json`. Mode windows shared by several app ids live in `website\data\model-sources\mode-models.json` (Settings > Modes, saved through `POST /api/model-modes/save`). One key form per source kind:

| Kind | Key form | Example |
| --- | --- | --- |
| Shipped app model | `front:<app_id>` | `front:bubba-4b` |
| Local GGUF | `local:<model_id>` | `local:user-my-model-a1b2c3` |
| Endpoint model | `endpoint:<base_url>/v1|<model_id>` | `endpoint:http://127.0.0.1:11434/v1|llama3` |

The smallest accepted limit is 256 tokens; the largest is 10,000,000. A value outside that range is refused with a plain sentence. A value above the scanned safe window is saved with a warning that loading may fail or the model may cut the prompt. `POST /api/context-limits/save` writes one limit; a blank value removes the key and returns that model to the default.

## What a limit changes and what it does not

A saved limit sets the raw input-plus-output window for the model call: `apply_window` trims the sent messages and caps the reply tokens so the total stays inside the limit. It does not change the mode system, the memory service, J-Space, graph, or multi-pass rules; memory, graph and tool results must fit inside the same window. Changing a mode's window is a separate Settings > Modes change.

```mermaid
flowchart LR
    A[GGUF file or endpoint] --> B[Header scan]
    B --> C[Declared window and architecture]
    C --> D[Fit estimate:<br/>weights + KV cache + 1 GB]
    D --> E[Safe window shown on card]
    E --> F{User saves limit}
    F --> G[website/data/model-sources/context-limits.json]
    G --> H[apply_window on chat and coding calls]
```

## Worked example

1. You add a local GGUF, `qwen-test-Q4_K_M.gguf`, through [[Add Model, Model Mapping and Swap]]. The scan reads its header and reports an 8,192-token window, 28 layers and 4 KV heads, and names the file as one shard.
2. The fit estimate, with a 1 GB overhead and the 1024 MiB margin, says 8,192 fits on this 12 GB card. The card shows the context limit slot with the suggested value.
3. You save a limit of 4,096 for low memory use. `POST /api/context-limits/save` writes `local:user-qwen-test-<hash> = 4096`. The card shows `ctx 4096`.
4. On the next chat message with that model, `apply_window` trims the old history to keep the whole call inside 4,096 tokens.
5. You try a limit of 100. It is refused: below the smallest allowed value of 256. You try 20,000,000. It is refused: above the top allowed value of 10,000,000. A value of 500 would be accepted, because it is between the two bounds and inside the scanned window.

## Checks and honest notes

`pass138b_test.py` passes 51/51 and covers the GGUF header read, the endpoint probe, the limit store and the window trim; `pass139_test.py` passes 44/44 and covers the shared context controls between 03 Models and Settings > Models. The live cards on 03 Models show the saved limit, the scanned window and any warning. No model was loaded for a scan, so a fit estimate is not a speed or load test.

## Links

- Parent hub: [[Trainer Website]]
- Hub: [[Models and Endpoints]]
- Siblings: [[Models Tab and Fleet Control]], [[Serving Front Door and API Key]], [[Add Model, Model Mapping and Swap]], [[Remote Endpoints and Local Model Servers]]
- Related: [[Model Reasoning Levels]], [[Engine]], [[Settings]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]], [[Index]]
