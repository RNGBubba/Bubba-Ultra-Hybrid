# Models and Endpoints

Part: Website. Folder: `60 Website\`.

Pass 131a (2026-12-28) lets BubbaAI run on any model the owner has: our shipped models, a GGUF file on this PC, a folder of GGUFs, a local model server, or a remote OpenAI-compatible endpoint. It also lets the owner swap any front-door model id for one of those.

## Add Model (both pickers)

At the bottom of the Model picker in Chat and Coding there is an **Add Model...** row. It opens a pop-up inside the page and never sends the user away; the **More settings** link opens Settings > Models with the page switched in place.

| Source | What it does |
| --- | --- |
| File on this PC (a GGUF) | Reads the GGUF header (stdlib only: magic, version, metadata keys, architecture, context length, block/layer count, head count, file type/quant, parameter count from shapes, split naming) and adds one llama-swap entry. |
| Folder of GGUFs | Scans the folder recursively, takes the first shard of a split model only, pairs an `mmproj` vision projector with its model (by file name first, then architecture `clip`/`mtmd`), skips `mmproj` as a chat model, de-dupes by resolved path, and shows a preview list with size, context and fit pill before anything is added. |
| LM Studio (port 1234) | Endpoint preset with base address `http://127.0.0.1:1234/v1`. |
| Ollama (port 11434) | Endpoint preset with base address `http://127.0.0.1:11434/v1`. |
| llama-server (try 9931 then 8080) | Endpoint preset that probes port 9931 first and then 8080. |
| vLLM (port 8000) | Endpoint preset with base address `http://127.0.0.1:8000/v1`. |
| Remote OpenAI-compatible endpoint | Any base address, with or without `/v1`; the site normalises it to end in `/v1`. |

Fields: source, base address, model id, optional key, context size, tools yes/no and a **Test connection** button. On save the pop-up closes, the picker refreshes, the new model is selected, and a fit pill shows **Fits**, **May be slow**, **Will not fit** or **Memory unknown**. Fit is a warning only and never blocks the add: file size plus the q8_0 K/V cache for the chosen context plus about 1 GB overhead is compared with free GPU memory where it can be read; otherwise the pill is Memory unknown. Default context is the smaller of the trained context and 8192.

## Local GGUF models and llama-swap

Local models run through llama-swap, the same way the shipped ones do. Each user model gets its own YAML fragment in `config\user-models\user-<slug>-<short-hash>.yaml` (one file per model, ids are never reused). The entry uses `llama-server --host 127.0.0.1 --port ${PORT}` with the quoted model path, `--alias`, `--ctx-size`, `--n-gpu-layers 99`, `-fa on`, `-ctk q8_0`, `-ctv q8_0`, `--jinja` unless tools are set to no, and `--mmproj` when a vision projector is paired. Example shape:

```yaml
"user-tiny-local-1a2b3c4d":
  cmd: '"<project folder>\tools\llama.cpp\b13435\llama-server.exe" --host 127.0.0.1 --port ${PORT} --model "<path>" --alias "user-tiny-local-1a2b3c4d" --ctx-size 8192 --n-gpu-layers 99 -fa on -ctk q8_0 -ctv q8_0 --jinja'
  proxy: http://127.0.0.1:${PORT}
```

llama-swap runs with `-config-dir config\user-models -watch-config` (added in `scripts/start_bubba.py`, `scripts/phase3_common.py` and the site's front-door argv). Adding a model reloads llama-swap, and a reload stops a running model. The site asks `/running` first: if a model is loaded, the pop-up says so in plain words and offers **Unload it first and add** or **Keep the current model and add later**. A running model is never dropped silently.

## Endpoints and keys

Endpoints are their own records in `website\data\endpoints\endpoints.json` (name, normalised base address, model list, status, tools flag). An optional API key is never stored in that file, never shown back in full and never logged: it lives in `website\data\endpoints\endpoint-keys.json`, which is written owner-only (mode 0600 on POSIX, read-only for other users on Windows). The site shows only a short hint such as `...9988`. **Test connection** calls `/v1/models` with a short timeout and saves **reachable**, **key rejected** or **unreachable**.

## Settings > Models (front-door swap)

Settings > Models has a mapping table `app model id -> shipped | local llama-swap id | endpoint + model id`, plus the lists of saved local models and endpoints with Remove buttons. One resolver (`model_sources.resolve` called through `WebsiteService._resolve_model_choice`) is used by every Chat and Coding path and re-reads the mapping on every request, so a change applies on the next message with no restart. Missing or unreachable targets give a plain error; the raw text is in a closed **Details** foldout.

## Tools and errors

Tool support is read from the llama-swap/llama-server capability flag for our own and local models. For an endpoint the site runs a one-time dummy-tool probe plus a manual yes/no. When a model cannot call tools, a short banner shows where tools would be used, and a 400 answer about tools retries once with tools off.

Four plain-word errors each say the cause and the next step, with the raw text in Details: stack down, model missing, model failed to load, port in use.

## Routes and files

`GET /api/model-sources`, `POST /api/model-sources/scan`, `POST /api/model-sources/local`, `POST /api/model-sources/local/remove`, `POST /api/model-sources/map`, `POST /api/model-sources/map/clear`, `POST /api/endpoints/test` (plus the existing `/api/endpoints` save/list/delete). Files: `website\data\model-sources\registry.json`, `website\data\model-sources\model-map.json`, `website\data\endpoints\endpoint-keys.json`, `config\user-models\*.yaml`. Proof: `scripts\model_sources_test.py` (fake OpenAI-compatible server + fake llama-swap, no model load).

## Modes, mid-reply switch and Stop (pass 131b)

Both pickers now have a Mode row above the Model row: Auto plus Modes A Quick, B Standard, C Deep and D Max, with a one-line description and the model each uses. The server picks the mode from the message by rule (no model call), keeps it sticky per chat, never overrides a hand pick, and falls back D then C then B then A with a short plain line when a mode model is missing. While a Chat reply streams, picking another model asks once to stop the old reply and carry on with the new model from the same prompt and partial text; Chat has a Stop button and Escape that end the server-side turn. Details and routes: [[Bubba Modes and Stop]].

## Related notes

- [[Bubba Modes and Stop]]
- [[Settings]]
- [[Server and Ports]]
- [[Coding Workspace]]
- [[Trainer Website]]
