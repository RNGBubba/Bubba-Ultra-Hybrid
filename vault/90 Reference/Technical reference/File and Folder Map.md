# File and Folder Map

Status: written 2026-12-30 for vault batch 3. Level: Beginner and Maintainer. Path: P1 and P4.
Folder: `90 Reference\Technical reference\`.

A **tracked file** is a file Git knows about and that ships in a public clone. A **gitignored** file or folder stays on the PC and does not ship. A **runtime folder** is created when the app first runs or when first start picks a data folder. Every folder path comes from `config\paths.json`; the default layout keeps everything inside the project folder. See [[Paths and Portability]] and [[Config Reference]].

## Top-level map

At the 2026-12-29 audit the tracked tree held 2,914 files, about 1.04 GB. Most of that size is `tools\`.

| Top-level item | What it holds | Tracked? |
| --- | --- | --- |
| `scripts\` | Python programs that start, serve, test and check the stack. See [[Script Catalog - Model, Server and Services]]. | Yes |
| `config\` | 23 tracked config files (22 JSON and generated `llama-swap.yaml`) plus local runtime files. | Mostly; runtime files ignored |
| `website\` | Page files (`index.html`, `app.js`, `styles.css`, `favicon.svg`, `market.js`, `theme-boot.js`, `theme-editor.js`), `vendor\` editor bundle, and local `data\`. | Page files and vendor yes; `data\` no |
| `vault\` | The teaching notes. Root holds only `Start Here.md` and `Index.md`. | Yes, except `.obsidian` |
| `GamePlan\` | Work reports, release notes and checklists. New `Audit-*` and draft files stay untracked. | Yes, with ignore rules |
| `tools\` | llama.cpp b13435 (58 files, 846,131,318 bytes), llama-swap v284 (92 files, 47,892,884 bytes) and FreeDive vendor runtime. 54 DLLs use Git LFS. | Yes, through Git LFS for DLLs |
| `LICENSES\` | Licence texts, including `LICENSES\models\`. | Yes |
| `benchmarks\` | 6 public-style sample and manifest files under `benchmarks\data\`; vendor packages and runs stay local. | Samples only |
| `research\` | One research file. | Yes |
| Root files | `README.md`, `START.md`, `LICENSE`, `NOTICE`, `MODEL-LICENCES.md`, `THIRD-PARTY-NOTICES.md`, `VaultTeaching.md`, `requirements.txt`, `.gitignore`, `.gitattributes`. | Yes |
| Launchers and download scripts | `Start-Bubba.cmd`/`.sh`, `Start-BubbaAI.cmd`/`.sh`, `Stop-Bubba.cmd`/`.sh`, `download-bubba.cmd`/`.sh`. | Yes |

## Local and runtime folders (not tracked)

| Folder | Created by | What lives there |
| --- | --- | --- |
| `models\` (or `model\` after a chosen setup folder) | You or the download script | The 8 GGUF files plus optional local test files. |
| `data\`, `memory\`, `graph\`, `jspace\` | First start or the services | Data folder, `memory.db`, `graph.db`, J-Space workspace files. |
| `website\data\` | The website | Chats, coding projects, usage, themes, settings, keys, runs. See [[Data Formats and Schemas]]. |
| `backups\`, `temp\`, `tmp\` and the logs folder | Services and scripts | Logs, backup slots, scratch files. See [[Backups and Restore]]. |
| `training\` | You or `fetch_trainer_bases.py` | Base weights, datasets, checkpoints, converted tools. Local only. |
| `python-packages\` | Setup or trainer install | Optional Python packages. |
| `benchmarks\vendor\`, `benchmarks\runs\` | Benchmark scripts | Vendor packages and saved runs. |
| `private\`, `BaseResearch\` | Owner | Private notes and research that do not ship. |

## Website data folders seen on disk

`website\data\` holds these folders at the 2026-12-30 check: `agents`, `benchmarks`, `chat`, `coding`, `commands`, `freedive`, `marketplace`, `mcp`, `model-sources`, `safety`, `settings`, `skills`, `skills-downloaded`, `themes` and `usage`. The folders `finetune`, `endpoints`, `votes`, `attachments` and `coding\chat`, `coding\changes` appear when the related feature is used. The static server never serves any file under `website\data\`.

## Vault folder rules

- `vault\` root holds only `Start Here.md` and `Index.md`.
- Notes live in numbered top-level folders by project part, with sub-folders when a folder grows past about 12 notes.
- Every note is listed in [[Index]] and linked from a hub. See [[Vault Rules - HARD]].

## Worked example: find where a feature lives

Question: where does the Agents tab keep its data?

```
Link from the page: 04 Agents tab (website\index.html, website\app.js)
        |
        v
Route: /api/agents* in scripts\website_service.py
        |
        v
Helper: scripts\agent_hub.py
        |
        +--> config\agents.json  (default reasoning, fallback model)
        +--> website\data\agents\  (agent records and prompt files)
```

Follow the same steps for any feature: page file, route in `scripts\website_service.py`, helper script in `scripts\`, config key in `config\`, data under `website\data\` or the service database.

## Links

- Glossary: [[Words - Models and Engine]]

- Hub: [[Index]]
- Related: [[Paths and Portability]], [[Config Reference]], [[Data Formats and Schemas]], [[Environment Variables and Launch Flags]], [[Fresh Project - Stack]], [[Clean Clone, Git LFS and History Hygiene]], [[Decision - Paths and Setup]], [[Vault Rules - HARD]], [[Script Catalog - Model, Server and Services]]
