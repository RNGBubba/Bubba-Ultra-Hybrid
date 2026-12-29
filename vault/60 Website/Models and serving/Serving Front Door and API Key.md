# Serving Front Door and API Key

Part: Website. Folder: `60 Website\Models and serving\`. Written for vault batch 1 (2026-12-29) from `scripts\serving_auth.py`, `scripts\front_door_config.py`, `scripts\website_service.py` and `website\app.js`. No model was loaded for this note.

The serving box on the **03 Models** tab starts, stops and protects the llama-swap front door on `127.0.0.1:8080`. With the API key off, any program on this PC can call the models through the front door. With the key on, every request must carry the key. This note explains the box, the key file, the runtime config and the exact header a client must send. Read [[Models Tab and Fleet Control]] for the fleet and [[Add Model, Model Mapping and Swap]] for the runtime config that holds mappings.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Front door | The one local address that serves models: `http://127.0.0.1:8080/v1`. It is llama-swap. |
| Serving key (API key) | An optional password for the front door, shaped `sk-` plus 32 hex characters. |
| Header | One `Name: value` line in an HTTP request. The key travels in a header, never in the URL. |
| Bearer token | The header form `Authorization: Bearer <key>`. |
| Runtime config | The untracked file `config\llama-swap.runtime.yaml` that llama-swap really reads. It is the tracked config plus the key and any model mappings. |
| Owned serving | A llama-swap process that the website started itself, so the website may stop or restart it. |
| Key mismatch | The state where the running front door expects a different key than the stored one. |

## The serving box

The box sits on the 03 Models tab and shows the base address `http://127.0.0.1:8080/v1`, a **Copy URL** button and the model id chips the front door answers to. Its controls use these routes:

| Route | What it does |
| --- | --- |
| `GET /api/llama-swap/status` | Shows whether the owned front door is stopped, starting, running or in `key_mismatch`. |
| `POST /api/llama-swap/start` | Starts the owned front door with the runtime config. |
| `POST /api/llama-swap/stop` | Stops the owned front door. |
| `POST /api/llama-swap/key` | Turns the key on or off: `{"enabled": true|false}`. |
| `POST /api/llama-swap/key/new` | Makes a fresh random key and turns the key on. |

The box also keeps a small preference record through `/api/serving/prefs` (GET reads it, POST saves `{"advanced_open": true|false}`): whether the Serving box's advanced fold is open. The API key itself never appears in that record and never appears in a settings export; the export note says: "No API key is included. Keys stay in the local endpoint store and are never exported."

## Where the key lives and how it is built

`scripts\serving_auth.py` (267 lines, 9,586 bytes) owns the rules:

- A key is generated with the Python `secrets` module as `sk-` plus 32 random hex characters (`secrets.token_hex(16)`), so the pattern is `^sk-[0-9a-f]{32}$`. No fixed key exists in the code.
- The key and the on/off switch live only in `config\serving-auth.json` (format `bubba-serving-auth-v1` with `enabled`, `key` and `updated`). Both that file and `config\llama-swap.runtime.yaml` are gitignored, so a clone or a ZIP download does not carry the key.
- llama-swap enforces a top-level `apiKeys:` list in its own config. `serving_auth.build_runtime_config` copies the tracked `config\llama-swap.yaml` text and appends `apiKeys:` with the single key. The tracked file is never edited; the runtime file is written beside it and passed to llama-swap.
- Refusals are plain. A saved key that is not in the `sk-` format is rejected, and a tracked config that already holds its own `apiKeys` list is refused rather than guessed at.

## Turning the key on, off or new

1. Turning the key on or getting a new key writes `config\serving-auth.json` and rewrites the runtime config.
2. If the website owns a running front door, the switch restarts it so the new runtime config takes effect at once. The restart uses the same guarded stop and start path as the serving buttons.
3. If the front door is stopped, the change is saved and applies on the next start.
4. If a llama-swap started some other way is running with a different key, the status becomes `key_mismatch`. The box shows a plain message: the owned front door cannot prove the key, so turn the key off or rotate it, or stop the other process.

## What a client sends

When the key is on, every request to the front door must carry one of:

- `Authorization: Bearer <key>`
- `x-api-key: <key>`
- HTTP Basic with the key as the password

A request with no key or the wrong key gets HTTP 401. The website itself reads the stored key from `config\serving-auth.json` and adds the header on its own calls to llama-swap, so chat and coding keep working while the key protects the port from other local programs.

```bash
# Check the front door is up (no key needed for health)
curl http://127.0.0.1:8080/health

# List models with the key on
curl -H "Authorization: Bearer <your key>" http://127.0.0.1:8080/v1/models

# One chat request with the key on
curl -H "Authorization: Bearer <your key>" -H "Content-Type: application/json" \
  -d '{"model":"bubba-4b","messages":[{"role":"user","content":"Say hi."}]}' \
  http://127.0.0.1:8080/v1/chat/completions
```

```mermaid
flowchart TD
    A[Serving box: Key ON or New key] --> B[Write config/serving-auth.json]
    B --> C[Build config/llama-swap.runtime.yaml<br/>tracked config + apiKeys]
    C --> D{Owned front door running?}
    D -->|yes| E[Restart owned llama-swap]
    D -->|no| F[Saved; applies on next start]
    E --> G[Client must send key header]
    F --> G
```

## Worked example

1. You open 03 Models. The serving box shows the front door stopped. You press **Start serving**; the owned llama-swap comes up and answers `/health` on 8080.
2. You press the API key switch to ON. The runtime config gains `apiKeys: ["sk-..."]`, and the owned front door restarts with it.
3. A curl without the header gets 401. With `Authorization: Bearer <key>` it gets the model list and a reply.
4. You press **New key**. A fresh `sk-` key is written; the old key stops working at once because the front door restarted with the new runtime config. Any script you wrote with the old key must be updated.
5. You turn the key OFF. The front door restarts without the `apiKeys` list and local programs can call it again with no header.

## Security notes, stated plainly

- The key protects the front door from other programs on this PC. It does not encrypt traffic and it is not a login for the website pages, which stay loopback-only with Host and Origin checks.
- The key is never printed in full on the page or in logs; the box shows a masked form and a Copy key button. Do not paste the key into chat or into a tracked file.
- The front door only binds `127.0.0.1`, so other computers cannot reach it even with the key. Serving to another machine would need a separate design that this build does not ship.
- If you lose the key, press **New key**. There is no recovery of an old key, because no copy is stored anywhere else.

## Links

- Parent hub: [[Trainer Website]]
- Hub: [[Models and Endpoints]]
- Siblings: [[Models Tab and Fleet Control]], [[Context Limits and GGUF Scan]], [[Add Model, Model Mapping and Swap]], [[Remote Endpoints and Local Model Servers]]
- Related: [[Server and Ports]], [[Engine]], [[Settings]], [[Decision - Paths and Setup]], [[Index]]
