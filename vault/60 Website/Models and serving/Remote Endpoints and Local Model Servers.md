# Remote Endpoints and Local Model Servers

Part: Website. Folder: `60 Website\Models and serving\`. Written for vault batch 1 (2026-12-29) from `scripts\website_service.py`, `scripts\website_settings.py`, `scripts\model_sources.py` and `website\app.js`. No model was loaded for this note.

An endpoint is any chat-completions server the site can reach: a local server on this PC, such as Ollama on port 11434, or a remote server on the network. This note explains the endpoint record, where keys are kept, how the presets and the loopback scan work, what "tools" means for an endpoint and what happens to your text when it leaves this PC. Read [[Add Model, Model Mapping and Swap]] for mapping an app id to an endpoint and [[Models and Endpoints]] for the hub.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Endpoint | One model server record: a name, a base address ending in `/v1`, a model id and optional settings. |
| Base address | The server's web root, for example `http://127.0.0.1:11434/v1`. The site adds `/chat/completions` or `/models` as needed. |
| Loopback | The `127.0.0.1` address, which means this PC only. A loopback server never sends data off the PC. |
| Preset | A ready-made local server entry: Ollama, LM Studio, llama.cpp or vLLM, with its usual port. |
| Loopback scan | A probe of the preset local ports to see which servers answer and which model ids they offer. |
| Tools flag | A per-endpoint setting that says whether that model can call our tools (memory, J-Space, graph, coding). |
| Endpoint key | An optional password for the endpoint, kept apart from the endpoint record. |
| Endpoint bridge | The small loopback forwarder `scripts\endpoint_bridge.py` (7,859 bytes). `front_door_config.py` writes its entry into the runtime config; llama-swap starts it; it reads the key from `BUBBA_SWAP_EP_<hash>`, adds the key header and forwards the chat call to the endpoint. |

## The endpoint record and its routes

Endpoint records live in `website\data\endpoints\endpoints.json` (the folder is created when the first endpoint is saved; the shipped data folder has no endpoint records at 2026-12-29). A record holds an id, a name, the base address normalised to end in `/v1`, the model id on that server, the tools flag and the capability facts the site learned from testing. Keys are never stored in that file.

| Route | What it does |
| --- | --- |
| `GET /api/endpoints` | Lists saved endpoints; the record never holds key text (its key field is always empty; the key lives only in the separate key file). |
| `POST /api/endpoints` | Saves or updates one endpoint record. |
| `POST /api/endpoints/delete` | Removes one endpoint record and its key. |
| `POST /api/endpoints/models` | Asks the server for its model ids (`/v1/models`). |
| `POST /api/endpoints/test` | Tests the connection and the key, and reports reachable, key rejected or unreachable. |

An endpoint model appears in the model pickers with the prefix `endpoint:`, so you can tell it apart from a shipped model or a local GGUF. The prefix is defined by `ENDPOINT_MODEL_PREFIX` in `scripts\website_service.py`.

## Where endpoint keys live

Keys live in a separate file, `website\data\endpoints\endpoint-keys.json`, with owner-only access (mode 600 on Linux and macOS; an owner-only Windows ACL set with `icacls`). They are:

- never returned in full by `GET /api/endpoints` (masked only),
- never included in a settings export (the export note says keys stay in the local endpoint store and are never exported),
- never written into logs or the runtime YAML.

When an app id is mapped to an endpoint, `scripts\front_door_config.py` writes a loopback endpoint bridge entry and passes the key to the bridge in an environment variable named `BUBBA_SWAP_EP_<hash>`. The runtime YAML only holds the variable name, so the key stays out of every file llama-swap reads. Direct endpoint calls from the website add `Authorization: Bearer <key>` only when a key is saved.

## Local server presets and the loopback scan

`scripts\website_settings.py` defines four presets:

| Preset | Base address | Note |
| --- | --- | --- |
| Ollama | `http://127.0.0.1:11434/v1` | The usual Ollama port. |
| LM Studio | `http://127.0.0.1:1234/v1` | The usual LM Studio server port. |
| llama.cpp | `http://127.0.0.1:8080/v1` | If 8080 is already our llama-swap front door, the page offers **Use 8093 instead** (`http://127.0.0.1:8093/v1`). |
| vLLM | `http://127.0.0.1:8000/v1` | The usual vLLM port. |

A custom base address is allowed for any other server. All presets point at `127.0.0.1`, so they stay on this PC. The loopback scan tries the preset ports, reads `/v1/models` from each server that answers, and lists the model ids so you can add one with one click. A server that is not running simply does not appear; the scan does not start other programs.

## Tools, reasoning and honest limits

Some chat-completions servers support tool calls and some do not. After the connection test, the endpoint carries a tools flag. When the flag says tools are off, the Models card shows: "This model cannot call tools. Tool use is turned off for replies with this model." The chat request then goes to that model without our tool list, so the model answers from text alone.

Reasoning hints differ by server. `config\coding.json` holds `plainEndpointLevels` and `reasoningHints` for how endpoint models present reasoning choices; an endpoint without reasoning support ignores that picker. Context windows for endpoints come from probing `/props` and `/models/<id>` or from a limit you save; see [[Context Limits and GGUF Scan]].

## Data leaving this PC

A local server on `127.0.0.1` keeps your prompt on this PC. A remote endpoint sends your prompt text and history over the network to that server. The site does not hide this: the endpoint card shows its base address so you can see where a swapped model sends your words. Do not add a remote endpoint with a key you do not trust; the key is sent as a Bearer header to that address.

## Worked example

1. You start Ollama on this PC. In Settings > Models you press the loopback scan. The Ollama preset on 11434 answers with three model ids.
2. You add `llama3` from the list. `POST /api/endpoints` saves a record with base address `http://127.0.0.1:11434/v1` and model id `llama3`; no key is needed.
3. You press **Test connection**. The route answers reachable. A second test with a wrong key on a keyed server answers key rejected in plain words.
4. In the Swap dialog you map the `bubba-4b` card to that endpoint. The runtime config gets an endpoint bridge entry; llama-swap starts the bridge with `BUBBA_SWAP_EP_<hash>` in its environment, and the card shows `swapped · endpoint` and the base address.
5. On the next chat message, llama-swap calls the bridge, the bridge adds the key header if one is saved and posts to `http://127.0.0.1:11434/v1/chat/completions`, and the reply comes back through the same path.

```mermaid
flowchart LR
    A[Chat or Coding request] --> B[llama-swap front door 8080]
    B --> C[Endpoint bridge on 127.0.0.1]
    C -->|Bearer key if saved| D[Endpoint base address /v1/chat/completions]
    D --> E[Reply text back to the page]
    F[Add endpoint: loopback scan or base address] --> G[website/data/endpoints/endpoints.json]
    G --> C
    H[Endpoint key file, owner only] --> C
```

## Checks and honest notes

`model_sources_test.py` passes 63/63 and covers endpoint records, masked keys, presets and mapping rows. No endpoint key is ever shipped in the repo or included in `config\` tracked files. If an endpoint server is down, the chat reply says the connection failed in plain words and no assistant record is saved.

## Links

- Parent hub: [[Trainer Website]]
- Hub: [[Models and Endpoints]]
- Siblings: [[Models Tab and Fleet Control]], [[Serving Front Door and API Key]], [[Context Limits and GGUF Scan]], [[Add Model, Model Mapping and Swap]]
- Related: [[Model Picker and Search]], [[Settings]], [[Server and Ports]], [[Chat Loop and Streaming]], [[Index]]
