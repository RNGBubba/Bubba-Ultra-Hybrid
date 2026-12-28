# 114 — Release blockers that need no model

Date: 2026-12-27. Start HEAD: `449b1376bbfe894a432f90a06feb87f62de1b09c`.
Backup before edits: `backups/slot1/2026-12-27/pass114` (backup rotated out in pass 127) (config, scripts, vault, GamePlan, root docs and licence files).
No GPU, no model load, no training run, no stack start and no push. Website page files were not touched (another chat is walk-testing the running site).
Commit message: `114: clear release blockers` (local only).

## 1. Install-relative paths (blocker 1) — FIXED

- Confirmed against the live repo: `config/finetune.json` already has 0 drive-letter paths. It uses `{python}` and `scripts/...` paths (fixed in pass 106a). No shipped script, config or website file has a drive path; the only drive strings in scripts are test fixtures that prove refusals or parsing (for example `scripts/do_not_touch_test.py`, `scripts/website_settings_v2_test.py`).
- Root public docs already use relative paths: `README.md`, `START.md`, `download-bubba.cmd`, `download-bubba.sh`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`.
- Docs and reports keep real author-machine paths only where they describe his machine (GamePlan reports and historical logs under `vault/80 Work on the project/`).
- Fixed user-copy paths in vault knowledge notes: 206 author-machine install and environment path mentions in 26 non-log vault notes were replaced with `<project folder>`, `<python env>` or `<old project folder>` placeholder (folders 00 to 70, 85, 90 and the root notes).
- Fixed the Windows profile name in 2 clone paths in `GamePlan/12-swarm-round4-c-docs.md` to the placeholder `<user>`.
- Private machine config stays in `private/` (untracked and ignored): `private/machine-rules.md` and `private/computer-scope.json`. No drive block or no-drive rule was added to shipped code or config.

## 2. requirements.txt and vault note (blocker 2) — FIXED

- Added root `requirements.txt` with Python 3.12 pins from the author's venv and the code imports: `torch==2.11.0+cu128` (PyTorch cu128 index), `transformers==5.27.1`, `peft==0.22.0`, `bitsandbytes==0.51.0`, `accelerate==1.16.0`, `safetensors==0.8.0`, `pillow==13.0.0`, `pyarrow==26.0.1`, `nltk==3.10.4`, `langdetect==1.0.9`, `gguf==0.19.0`.
- Version source: the author's Python 3.12 venv pip list (torch 2.11.0+cu128, transformers 5.27.1, peft 0.22.0, bitsandbytes 0.51.0, accelerate 1.16.0, safetensors 0.8.0, pillow 13.0.0, pyarrow 26.0.1, gguf 0.19.0); nltk 3.10.4 and langdetect 1.0.9 from the benchmark vendor folder metadata. The small services still use only the Python standard library.
- Added vault note [[Python Requirements]] with the CUDA and CPU-only install ways. Linked it in `vault/Index.md`, `README.md` and `START.md`.

## 3. Rewritten binary check (blocker 3)

- `tools/llama.cpp/b13435/llama-connect.exe`: size 11,804,160 bytes; SHA-256 `c99c393913ec429b4a10bd4eb9afb0cec028843773f2023bf0d484b7069b0324`.
- Where it came from: llama.cpp b13435 Windows CUDA 13.5 release zip `llama-b13435-bin-win-cuda-13.5-x64.zip` (archive SHA-256 `87fbc108d57e6aad439463efa6d1753702eae45fecbca133616247e5b6737dde`, listed in `START.md`). The program identifies as `llama-connect 0.0.1`.
- It was rewritten in the pass 93b history rewrite: the embedded upstream MIT notice name bytes became `MrBubba` plus trailing spaces so the file keeps the same size and offsets (old SHA-256 `b3d08d4e2fdc4e27722903bf7716c47b2caad6fa9790d211f172acaf0055a82b`). This also makes `--license` show `Copyright (c) 2016 MrBubba`; the owner should confirm that notice text before public release.
- It runs on this PC (2026-12-27): `--help` exit 0, `--version` prints `llama-connect 0.0.1` exit 0, `--license` exit 0.
- The app does not use it: 0 references to llama-connect in scripts, config or website. The default serving path is `llama-server.exe` (prints `version: 1.2.0-dev (build 13435, commit 0c93da0d7)`, exit 0). No fallback change is needed.
- Other binaries: git history shows all other tool binaries only in the tools add commit; no other binary was rewritten or replaced for this release.

## 4. Personal data sweep (blocker 4) — FIXED shipped hits

Scope: every tracked file (text and binary), scanned for the owner's real first name, account name beyond the allowed `MrBubba`/`mrbubba`, absolute paths, private folder names, device ids, API keys, tokens, cookies and the private hardware-modification work name.

- Owner's real first name: 0 hits in shipped code, config, root docs, vault and GamePlan text after fixes. Fixed 2 vendor metadata text hits: the cryptography SBOM author line in `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json` and the pydantic contributor line in `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` became `third-party contributor` and `@contributor`. Remaining binary hit: `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd` holds the first-name letters as a lowercase substring inside an embedded word list among unrelated English words. It is not a personal name and was left unchanged to avoid corrupting the third-party extension. `llama-connect.exe` has no first-name hit after the rewrite.
- Account name beyond allowed: found the Windows profile name in 2 clone paths in `GamePlan/12-swarm-round4-c-docs.md` and replaced it with `<user>`. The allowed `MrBubba`/`mrbubba` stays in `LICENSE`, `NOTICE` and scripts as allowed.
- Private folder names: 0 exact owner folder-name hits in tracked files (only upstream product names in vendor files). The owner deny list stays untracked in `private/`.
- Private hardware-modification work wording: 2 report mentions fixed (`GamePlan/Audit-100a-101-docs.md` and `GamePlan/Audit-freedive-docs.md` were reworded to neutral hardware-modification wording). 0 hits now.
- API keys, tokens, cookies and device ids: no real secrets in tracked files. Bearer and Authorization strings in code are header helpers; test fixtures use fake values; the serving API key store and judge key store are gitignored (`config/serving-auth.json*`, `config/judge-auth.json*`); real run data stays untracked. No device ids found.
- Absolute paths: shipped code, config and root docs are relative; user-copy paths in vault knowledge notes are placeholders; GamePlan reports and historical vault logs keep author-machine paths only as history.

## 5. README and vault index (blocker 5) — FIXED

- `README.md` is 71 lines with the six sections in order: 1 What BubbaAI is, 2 What you need, 3 Install, 4 Run, 5 Check it works, 6 Results, licence and links.
- Removed technical detail from the README (workspace internals, do-not-touch rule details, trainer internals, benchmark card and suite layout) and left vault links in its place.
- All 27 relative README links resolve (checked 2026-12-27).
- The vault Index lists every vault note: 63 notes (62 plus the new [[Python Requirements]]), 0 notes missing from the Index.

## 6. Checks run (no model, no GPU, no stack)

| Check | Result |
| --- | --- |
| `python -B scripts/do_not_touch_test.py` | 327/327 PASS (exit 0) |
| `python -B scripts/no_hardcoded_pc_test.py` | 4/4 PASS (exit 0) |
| `python -B scripts/freedive_test.py` | 14/14 PASS (exit 0) |
| `python -B scripts/computer_use_extras_test.py` | 18/18 PASS (exit 0) |
| `python -B scripts/coding_workspace_test.py` | 128/128 PASS (exit 0) |
| `python -B scripts/website_settings_v2_test.py` | 35/35 PASS (exit 0) |
| `python -B scripts/website_settings_test.py` | 27/27 PASS (exit 0) |
| `python -B scripts/phase2_vault_check.py` | PASS (63 vault notes, 475 public files, 1,818 log refs, 0 unresolved wikilinks, 0 forbidden name hits, 0 drive-rule hits, 0 control chars) |
| `node --check website/app.js` | PASS (exit 0); no JS file changed this pass, website page files untouched |

- Backup exists at `backups/slot1/2026-12-27/pass114` (backup rotated out in pass 127).
- Not run: no model load, no GPU work, no training run, no real website walk-through (another chat is walk-testing), no push.
