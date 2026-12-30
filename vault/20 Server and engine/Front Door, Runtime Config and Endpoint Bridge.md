# Front Door, Runtime Config and Endpoint Bridge

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `20 Server and engine\`.

The **front door** is llama-swap on port 8080. It gives every client one chat-completions
compatible address and starts the right `llama-server` on demand. The tracked
`config/llama-swap.yaml` is never edited at run time. When an app model ID is mapped to a
local GGUF or a remote endpoint, or when the serving key is on, the front-door builder writes
a gitignored **runtime config** `config/llama-swap.runtime.yaml` from the tracked file plus
those rows. `scripts/front_door_config.py`, `scripts/serving_auth.py` and
`scripts/endpoint_bridge.py` do this work. Plain meanings are in [[Words - Models and Engine]]
and [[Words - Website, Chat and Coding]].

## How the front door is built and started

`front_door_config.build_preview` reads the tracked config, the mapping rows and the mode
settings. `prepare_runtime_config_full` writes the runtime file when anything is added. It:

- adds a local model block for a mapped GGUF with `--alias <app id>`, so the app ID keeps
  working while the file changes;
- adds an endpoint block for a remote mapping; its `cmd` starts `scripts/endpoint_bridge.py`
  on `127.0.0.1:${PORT}`, and llama-swap proxies to it;
- adds the four Bubba Mode IDs `bubba-a` to `bubba-d` from `scripts/modes.py` (pass 140);
- adds `apiKeys: ["<key>"]` at the top while the serving key switch is on.

`launch_config_path_now` returns the runtime file when it is needed, and the tracked file
when no mapping and no key are active. The start script passes the chosen path to
`llama-swap.exe -config ...`. The `Serving Front Door and API Key` note covers the user
buttons. See [[Serving Front Door and API Key]] and [[Add Model, Model Mapping and Swap]].

## Health shapes differ

The two programs answer `/health` in two shapes, and the start checks expect both:

| Program | Endpoint | Healthy reply |
| --- | --- | --- |
| llama-swap on 8080 | `GET /health` | HTTP 200 with plain text body `OK` |
| llama-swap on 8080 | `GET /running` | HTTP 200 with JSON object holding a `running` list |
| llama-server on 8081 to 8083 | `GET /health` | HTTP 200 with JSON `{"status":"ok"}` |
| llama-server on 8081 to 8083 | `GET /v1/models` | JSON list that holds the expected `--alias` name |

`service_guard.swap_healthy` checks the plain `OK` reply and then the `/running` JSON shape.
If plain `OK` is parsed as JSON, the check fails. `service_guard.model_healthy` checks the
JSON `status` and the model alias. The website status calls the same routes through
`config/website.json` upstreams.

## The serving key wiring

`scripts/serving_auth.py` keeps two gitignored files next to the tracked config:

| File | Holds |
| --- | --- |
| `config/serving-auth.json` | `format`, `enabled`, `key`, `updated` |
| `config/llama-swap.runtime.yaml` | a copy of the tracked config with `apiKeys: ["<key>"]` added |

A fresh key is `sk-` plus 32 random hex characters from Python `secrets`. llama-swap
enforces the key on every request: a client sends it as `Authorization: Bearer <key>`,
`x-api-key: <key>` or HTTP Basic. A missing or damaged key file is repaired with a new key
and the switch is set **on**, so a broken file never opens the front door (fail closed).
The tracked config never holds a key. Never copy a key value into a note, a report or a
commit.

When the switch changes, the website says to turn the key off and on again or to press Stop
serving then Start serving. Restart llama-swap after that, because it reads the config at
start. See [[Serving Front Door and API Key]].

## The endpoint bridge

A mapped remote model starts the bridge instead of a local model server. The bridge is a
small Python program:

- It answers `GET /health` with 200 and forwards every other request to the saved endpoint
  base URL.
- It adds `Authorization: Bearer <key>` from the `BUBBA_ENDPOINT_KEY` environment variable
  when that variable is set.
- It reads the key from the environment only. It never writes the key to disk, never logs
  it and never echoes it in an error.
- Its body cap is 8 MiB. Connect timeout is 15 s and read timeout is 3600 s.

The runtime YAML names each endpoint key variable as `BUBBA_SWAP_EP_<hash>` and lets
llama-swap expand it from its own process environment. The launchers fill those variables
from the owner-only key store `website/data/endpoints/endpoint-keys.json`. The key never
lands in the YAML. See [[Remote Endpoints and Local Model Servers]].

## Example start-serving lines

This is an example of the shape printed by the start script, not a real log:

```
[start] website     port 8089  scripts\website_service.py
[ok]    website     healthy (bubba-website)
[start] llama-swap  port 8080  config\llama-swap.runtime.yaml
[ok]    llama-swap  healthy
[note]  serving key is on; clients send Authorization: Bearer <key>
```

## Flow

```
browser page on 8089
   |  fetch /api/... on 8089 (same origin)
   v
website_service.py 127.0.0.1:8089
   |  chat or model action to the front door
   v
llama-swap 127.0.0.1:8080  (config: tracked or runtime file)
   |-- shipped ID --> llama-server 127.0.0.1:8081 / 8082 / 8083
   |-- mapped GGUF --> llama-server with the user file, alias = app id
   '-- mapped endpoint --> endpoint_bridge 127.0.0.1:<port>
                               |
                               v
                         saved remote base URL + Bearer key from env
```

An external client can also call `http://127.0.0.1:8080/v1` directly. It must send the
serving key when the switch is on. The site's own calls do this for the user.

## Links

- Hub: [[Server and Ports]]
- Siblings: [[Router and Mode Selection]], [[Service Guard and Request Safety]], [[Backups and Restore]], [[Config Generator and Validation]]
- Related: [[Serving Front Door and API Key]], [[Add Model, Model Mapping and Swap]], [[Remote Endpoints and Local Model Servers]], [[Models and Endpoints]], [[Engine]], [[Server and Ports]], [[Words - Models and Engine]]
- [[Index]]
