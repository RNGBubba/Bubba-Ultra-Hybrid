# Config Generator and Validation

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `20 Server and engine\`.

The **config generator** is `scripts/phase3_slot_config.py`. It builds the generated
`config/llama-swap.yaml` from the hand-written settings files `config/drafter.json` and
`config/ornith.json`. It also validates `config/memory.json`, `config/jspace.json`,
`config/graph.json` and `config/website.json`. A **snapshot** is a saved copy of a config
from an earlier phase, kept under `config/phase*-snapshots/`. The **runtime config** is the
gitignored file `config/llama-swap.runtime.yaml`, written when a model swap mapping or the
serving key needs it. Plain meanings are in [[Words - Models and Engine]].

## The 23 tracked config files

`git ls-files config` lists 23 tracked files. They are hand-written settings, one generated
YAML, and tests data:

| Group | Files |
| --- | --- |
| Models and engine | `drafter.json`, `ornith.json`, `llama-swap.yaml` (generated), `model-cards.json` |
| Services | `paths.json`, `memory.json`, `jspace.json`, `graph.json`, `website.json`, `freedive.json` |
| Website features | `coding.json`, `agents.json`, `browser.json`, `concurrency.json`, `mcp.json`, `skills-marketplace.json`, `website-prompts.json` |
| Training and benchmarks | `finetune.json`, `benchmark-tests.json`, `router-fixed-prompts.json` |
| Safety | `computer-scope-defaults.json`, `computer-scope-defaults-linux-macos.json`, `computer-scope.json` |

These files sit on disk but are **not tracked**: `config/setup.json` (first-start answers),
`config/serving-auth.json` (serving key switch and key), `config/llama-swap.runtime.yaml`
(runtime front-door config), `config/judge-auth.json` (created only when an optional judge key is saved) and the local
`config/phase*-snapshots/` folders. Never copy a key value into a note or a commit. See
[[Config Reference]].

## What the generator checks

- **Drafter:** `drafter.model` must name one entry in `drafter.json`, for example
  `bubba-0.8b`. The slot model path, port and flags come from that entry.
- **Ornith:** the model file, port, base flags, MTP flags, both entries and their MTP
  switches come from `ornith.json`. An optional `lora` path adds `--lora` to each Ornith
  entry.
- **Ports:** every service port must match the one port map in `scripts/service_guard.py`.
  A wrong port fails the run. The map is 8080 to 8090, shifted as one block if
  `BUBBA_PORT_BASE` is set.
- **Hosts:** every service host must be loopback (`127.0.0.1`).
- **Paths:** every path in a config must stay inside the root or the chosen data folder from
  `config/paths.json`. A value that climbs out with `..` is refused.
- **Tool lists:** the J-Space, graph and memory tool lists must be non-empty and hold the
  expected tool names.
- **Website:** `upstreams` must point to the exact loopback URLs on the mapped ports, and
  every ID in `chat_models` must exist in the generated config.
- **Graph limits:** `default_hops` must be at or below `max_hops`, and `max_hops` above 4 is
  refused.

## The run and its output

Run the generator after editing any of those files:

```
python -B scripts/phase3_slot_config.py
```

It writes a temporary output, runs `llama-swap.exe -validate` on it, and only replaces the
live `config/llama-swap.yaml` when validation passes. The final line is one JSON summary. A
shortened example:

```
{
  "drafter": "bubba-0.8b",
  "draft_mode": "draft-mtp",
  "ornith_mtp": {"bubba-9b": "on", "bubba-9b-long": "off"},
  "models": 7,
  "groups": 4,
  "validate_exit": 0,
  "validate_out": "config is valid: 7 model(s), 0 peer(s)",
  "live_config_written": true
}
```

Useful flags:

| Flag | Effect |
| --- | --- |
| `--out PATH` | Write a test copy somewhere else; the live file stays as it is. |
| `--draft-mode off\|draft-simple\|draft-mtp` | Try another drafting mode. |
| `--ornith-mtp on\|off` | Override both Ornith MTP switches in the test copy. |
| `--ornith-lora PATH` | Add a LoRA adapter path, or `off` to clear it. |
| `--memory-config PATH` etc. | Validate a different settings file. |

On failure the script exits 1 and `live_config_written` is false. It does not start any
service. Start and stop stay in `Start-BubbaAI.cmd`, `Start-Bubba.cmd` and `Stop-Bubba.cmd`;
there is no second start path. See [[Launchers and Start Stop Flow]].

## Snapshots and local runtime files

Each phase kept a snapshot before a config change: `phase3-snapshots`, `phase4-snapshots`,
`phase5-snapshots`, `phase7-snapshots` and `phase8-snapshots`. Read one to see what the
config looked like at that time. They are history, not live settings.

The runtime config `config/llama-swap.runtime.yaml` is built by `scripts/front_door_config.py`
when a mapping row or the serving key switch needs it. The generator writes the tracked base
config; the front-door builder writes the runtime copy. See
[[Front Door, Runtime Config and Endpoint Bridge]].

## Flow

```
config/paths.json ----------------+
config/drafter.json --------------+
config/ornith.json ---------------+--> scripts/phase3_slot_config.py
config/memory.json ---------------+        |  check ports, hosts, paths, tools, model IDs
config/jspace.json ---------------+        |
config/graph.json ----------------+        +--> temp llama-swap.yaml
config/website.json --------------+        |      llama-swap.exe -validate
                                           |      exit 0? replace config/llama-swap.yaml
                                           |      exit 1? keep old live file, exit 1
```

## Links

- Hub: [[Server and Ports]]
- Siblings: [[Router and Mode Selection]], [[Service Guard and Request Safety]], [[Backups and Restore]], [[Front Door, Runtime Config and Endpoint Bridge]]
- Related: [[Drafter Slot]], [[Ornith - Bubba 9B]], [[Paths and Portability]], [[Server and Ports]], [[Config Reference]], [[Environment Variables and Launch Flags]], [[Words - Models and Engine]]
- [[Index]]
