# Model Lineup and Front-Door IDs

Status: written 2026-12-30 for vault batch 3. Level: Beginner and Builder. Path: P1 and P3.
Folder: `10 Model\`.

A **model ID** is the short name a client sends in a request, for example `bubba-4b`. The
**front door** is llama-swap on port 8080. It maps each model ID to one `llama-server`
program on its own port. A **group** is a set of model IDs that load and unload together.
A **served model name** (alias) is the name the server prints in its `/v1/models` list. The
**upstream file** is the GGUF file on disk, which keeps the model maker's file name. Plain
meanings are in [[Words - Models and Engine]].

## The 7 served models and 4 groups

`config/llama-swap.yaml` is generated from `config/drafter.json` and `config/ornith.json`
by `scripts/phase3_slot_config.py`. It holds 7 model entries and 4 groups:

| Model ID | Port | Upstream file | Group | What it is for |
| --- | ---: | --- | --- | --- |
| `bubba-4b` | 8081 | `models/Qwen3.5-4B-Q4_K_M.gguf` | `main-4k` | Main brain in Mode A, 32768 context, with the MTP draft head. |
| `bubba-4b-256k` | 8081 | `models/Qwen3.5-4B-Q4_K_M.gguf` | `main-256k` | Main brain at 262144 context for Mode D and Mode E, plain. |
| `bubba-4b-coding` | 8081 | `models/Qwen3.5-4B-Q4_K_M.gguf` | `coding-short` | Plain 4B at 32768 context for Mode B. |
| `bubba-slot` | 8082 | `models/Qwen3.5-0.8B-Q4_K_M.gguf` | `main-4k` | Drafter slot model for Mode A. |
| `bubba-slot-256k` | 8082 | `models/Qwen3.5-0.8B-Q4_K_M.gguf` | `main-256k` | Slot model as router only in Mode D. |
| `bubba-9b` | 8083 | `models/Ornith-1.5-9B-Q4_K_M.gguf` | `coding-short` | Coding sidecar in Mode B, 32768 context, MTP on. |
| `bubba-9b-long` | 8083 | `models/Ornith-1.5-9B-Q4_K_M.gguf` | `ornith-long` | Coding sidecar alone in Mode C, 262144 context, MTP off. |

All four groups use `swap: false` and `exclusive: true`. Members of one group load
together, and loading a member of another group unloads the first group. Each model ID sits
in one group only, because llama-swap allows one group per ID. That is why the same file
appears under two IDs on one port. Two IDs on one port never run at the same time.

The **display name** (the `name:` field in the config) is for people. The ID is what
matters in a request. The alias flag `--alias` sets the served model name to the same ID.
See [[Main Brain - Bubba 4B]], [[Drafter Slot]] and [[Ornith - Bubba 9B]].

## Mode IDs and app picks

Pass 140 added four pointable mode IDs: `bubba-a`, `bubba-b`, `bubba-c` and `bubba-d`. The
website builds them from `scripts/modes.py` in `scripts/front_door_config.py`. A request
that names a mode ID picks that mode's model and settings. Mode Off lets the hand-picked
model and reasoning stand. See [[Modes and Context Budgets]] and [[Bubba Modes and Stop]].

The website chat list in `config/website.json` has five IDs: `bubba-4b`, `bubba-4b-256k`,
`bubba-4b-coding`, `bubba-9b` and `bubba-9b-long`. The generator refuses a website config
that names an unknown model ID. The slot IDs and the mode IDs are added by the front-door
builder, not in the tracked chat list. See [[Add Model, Model Mapping and Swap]].

Two more models are **not** in llama-swap. The memory service owns `bubba-embed` (port
8085) and `bubba-rerank` (port 8086) and starts them when a tool call needs them. They are
the embedder and reranker in [[Embedding and Reranker]].

## Why names are display names

The GGUF files keep their upstream names so a hash check and a licence note point to the
right source. A user only sees a friendly display name and a short ID. When a file is
swapped or a model is added, the app ID stays the same and the mapping changes underneath.
That keeps notes, configs and saved chats stable.

## Example request table

| Client sends `model` | Front door picks | Port | Group loaded |
| --- | --- | ---: | --- |
| `bubba-4b` | `bubba-4b` and `bubba-slot` | 8081 and 8082 | `main-4k` |
| `bubba-4b-coding` | `bubba-4b-coding` and `bubba-9b` | 8081 and 8083 | `coding-short` |
| `bubba-9b-long` | `bubba-9b-long` alone | 8083 | `ornith-long` |
| `bubba-4b-256k` | `bubba-4b-256k` and `bubba-slot-256k` | 8081 and 8082 | `main-256k` |

## Flow

```
client (website or tool)
   |  model: "bubba-9b"
   v
llama-swap front door 127.0.0.1:8080
   |  look up ID in generated config
   |  unload other groups (exclusive)
   +--> llama-server 127.0.0.1:8083
          --alias bubba-9b
          models/Ornith-1.5-9B-Q4_K_M.gguf
```

## Limits and checks

- All servers bind to `127.0.0.1`. Other computers cannot connect.
- The service guard checks the loopback host, Origin and JSON body on every service. See
  [[Service Guard and Request Safety]].
- The generated config is checked by llama-swap before it replaces the live file. See
  [[Config Generator and Validation]].
- The local models folder holds the 8 shipped files plus an optional local test GGUF. The
  test file is not part of the download list. See [[GGUF, KV Cache and Quantization]].

## Links

- Hub: [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Engine]]
- Siblings: [[Modes and Context Budgets]], [[GGUF, KV Cache and Quantization]]
- Related: [[Ornith - Bubba 9B]], [[Server and Ports]], [[Engine]], [[Bubba Modes and Stop]], [[Models and Endpoints]], [[Front Door, Runtime Config and Endpoint Bridge]], [[Words - Models and Engine]]
- [[Index]]
