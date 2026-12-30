# Public Data and Privacy

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P4.
Folder: `90 Reference\Rules and licences\`.

The **public set** is every file that can go to a public release: the tracked repo tree, the six public-style benchmark sample files, and the licence texts. The **private set** is every local file that must stay on the PC. **Local data** is what the app saves while you use it: chats, projects, usage, themes, keys. **Redaction** means hiding secret values before showing or sharing a config. This note lists what goes where and what can leave the PC. The guards are in [[Security Model and Threat Model]].

## What ships in the public repo

The tracked tree holds the code, scripts, config templates, website page files, vault notes and reports. At the 2026-12-29 audit it held 2,914 tracked files, about 1.04 GB. The biggest part is `tools\`: llama.cpp b13435 (58 files, 846,131,318 bytes), llama-swap v284 (92 files, 47,892,884 bytes) and the optional FreeDive vendor runtime. The 54 DLLs in `tools\` use Git LFS, so a ZIP download gives small pointer files. See [[Clean Clone, Git LFS and History Hygiene]].

Also public:

- `benchmarks\data\` holds 6 sample and manifest files for the three public-style suites, so the Quick samples run offline.
- `LICENSES\` and `LICENSES\models\` hold the licence texts. `LICENSE`, `NOTICE`, `MODEL-LICENCES.md` and `THIRD-PARTY-NOTICES.md` hold the notices. See [[Licences in Plain Words]].
- `config\` holds 23 tracked files (22 JSON files and the generated `llama-swap.yaml`). See [[Config Reference]].

## What stays local (never in git)

These paths are in `.gitignore` and in the list under "What is not included" in `START.md`:

| Local path | What it holds |
| --- | --- |
| `private\`, `BaseResearch\` | Owner-only notes and research. |
| `models\`, `model\` | The 8 GGUF model files plus optional local test files. |
| `data\`, `website\data\`, `memory\`, `graph\`, `jspace\`, `training\` | Live app data, databases, workspaces, trainer files. |
| `backups\`, `tmp\`, `temp\`, `python-packages\` and the logs folder | Backups, logs, scratch folders, installed packages. |
| `benchmarks\vendor\`, `benchmarks\runs\` | Benchmark packages and saved runs. |
| `config\setup.json`, `config\serving-auth.json`, `config\llama-swap.runtime.yaml`, `config\judge-auth.json` | First-start answers, the serving API key, the runtime swap config, the optional judge key. |
| `vault\.obsidian\`, `.obsidian` | Editor state. |

## What the app stores on your PC

The website saves its data under `website\data\` (from `config\paths.json` folder key `website`):

- `chat\`: chat files and per-chat defaults.
- `coding\`: projects, coding chats, change snapshots and missions.
- `commands\`, `agents\`, `skills\`, `skills-downloaded\`, `mcp\`, `marketplace\`: user commands, agents, skills and marketplace cache.
- `usage\`: `usage.jsonl` token records and `limits.json` saved limits.
- `themes\`, `settings\`, `safety\`, `freedive\`, `model-sources\`: themes, defaults, do-not-touch log, FreeDive state and model source records.
- `endpoints\` (created when a remote endpoint is added): endpoint records and `endpoint-keys.json`, which holds endpoint keys.
- `finetune\` and `benchmarks\`: run folders, datasets and saved replies.

The memory service keeps `memory\memory.db` (facts, chunks, graph tables, searches). The graph service keeps `graph\graph.db` (notes, links, searches). The website static server refuses any path under `website\data\`; see `scripts\website_service.py` and [[Decision - Local-Only Website and Safety]]. The data shapes are in [[Data Formats and Schemas]].

## What can leave the PC

Most of the stack stays on `127.0.0.1`: the website, model front door, memory, J-Space, graph and Browser service. These actions use the internet only when you choose them:

- The **Browser** fetch mode and the marketplace tabs load pages or catalog data from the internet.
- The **download scripts** fetch the 8 model files from Hugging Face.
- A **remote endpoint** receives the prompts you send to it. A local model server stays local.
- **FreeDive**, while its switch is on, sends screen images and requests to the service chosen in FreeDive. It is off by default.

## Secrets and redaction

- `config\serving-auth.json` holds the serving switch and key. The tracked `config\llama-swap.yaml` never holds a key. A runtime copy with `apiKeys` is written to `config\llama-swap.runtime.yaml` only while the switch is on. See [[Serving Front Door and API Key]].
- The website config view (`GET /api/config`) hides key values. Never paste a key into a note, a report or a commit.
- Endpoint keys stay in the local key store under `website\data\endpoints\`. The generated runtime config names an environment variable, not the key value. See [[Environment Variables and Launch Flags]] and [[Remote Endpoints and Local Model Servers]].

## Audit your own public clone

1. Run `git status --short` and `git ls-files` in the clone. Check that no path above appears in the tracked list.
2. Check that `.gitignore` still lists `private/`, `BaseResearch/`, `backups/`, the logs folder, `tmp/`, `models/`, `website/data/`, `config/setup.json`, `config/serving-auth.json*` and `config/llama-swap.runtime.yaml*`.
3. Run `python -B scripts/website_data_check.py` to read the website data folder without changing it. Run `python -B scripts/phase2_vault_check.py` for the vault and public-set checks.

```
Public release (git tracked)        Local only (gitignored)
  code, scripts, configs              models, data, databases
  vault, GamePlan, licences           chats, keys, logs, backups
  website static, 6 samples           training, private, BaseResearch
        |                                     |
        v                                     v
  GitHub / HF repo                    this PC only
```

## Links

- Glossary: [[Words - Training, Benchmarks, Safety and Release]]

- Hub: [[Vault Rules - HARD]]
- Siblings: [[Security Model and Threat Model]], [[Licences in Plain Words]]
- Related: [[Decision - Local-Only Website and Safety]], [[Clean Clone, Git LFS and History Hygiene]], [[Release Notes, HF Upload and Public Set]], [[Config Reference]], [[Data Formats and Schemas]], [[Settings]], [[Token Usage Counter]], [[Index]]
