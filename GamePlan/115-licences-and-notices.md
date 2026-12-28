# Pass 115: keep third-party licences correct

Date: 2026-12-27. Start HEAD: `25ed7e97f28738b142658054ec7a670ca7f4b21c` (pass 114). Backup: `backups/slot1/2026-12-27/pass115` (backup rotated out in pass 127). No model load, GPU work, training run, stack start or push. Website page files untouched. Commit subject: `115: keep third-party licences correct`.

## 1. Why this pass

`tools/llama.cpp/b13435/llama-connect.exe` came from the upstream llama.cpp b13435 archive under the MIT Licence. Pass 93b rewrote 29 bytes inside the binary so `--license` printed `MrBubba` plus spaces instead of the upstream copyright holder's name. MIT requires the copyright notice and permission text to stay with the binary; changing the holder's name breaks that condition. This pass restores the upstream notice and audits every other shipped third-party component.

## 2. `llama-connect.exe` fix

- File: `tools/llama.cpp/b13435/llama-connect.exe` (11,804,160 bytes).
- Before: SHA-256 `c99c393913ec429b4a10bd4eb9afb0cec028843773f2023bf0d484b7069b0324`, 29 notice bytes at offset 8,732,699 held `MrBubba` + 11 spaces.
- After: the same 29 bytes hold the original upstream holder name (18 bytes) + 11 NUL bytes. SHA-256 `b3d08d4e2fdc4e27722903bf7716c47b2caad6fa9790d211f172acaf0055a82b` equals the pre-rewrite hash recorded in START.md, proving the restore is byte-for-byte correct. No re-download was needed.
- Proof: `llama-connect.exe --version` prints `llama-connect 0.0.1` (exit 0); `llama-connect.exe --license` exits 0 and prints the upstream MIT notice block (MIT License, upstream copyright line, permission text) among the embedded third-party notices. `MrBubba` byte count in the file is 0.
- The app never calls `llama-connect.exe`; the default server path is `llama-server.exe` (runs, version 1.2.0-dev build 13435).

## 3. Audit of shipped third-party components

| Component | Version / source | Licence | Notice location and state |
| --- | --- | --- | --- |
| llama.cpp b13435 tools (56 files: 22 exes, 33 DLLs, docs; `tools/llama.cpp/b13435/`) | b13435, 1.2.0-dev, commit 0c93da0d7, Windows CUDA 13.5 build | MIT, Copyright (c) 2023-2026 The ggml authors | `LICENSES/llama.cpp-b13435-LICENSE`; embedded notice restored in `llama-connect.exe --license`; other exes do not embed a holder string but the licence text ships beside them |
| LLVM/OpenMP runtime in the b13435 build (`libomp.dll` and LLVM parts) | same build | Apache-2.0 with LLVM Exceptions | `tools/llama.cpp/b13435/LICENSE-LLVM-OpenMP` and `LICENSES/llama.cpp-b13435-LICENSE-LLVM-OpenMP`; upstream notice ships |
| NVIDIA CUDA 13.5 runtime DLLs (`cublas64_13.dll`, `cublasLt64_13.dll`, `cudart64_13.dll`) | CUDA 13.5 runtime in the b13435 build | NVIDIA CUDA Toolkit EULA (not MIT) | No separate NVIDIA licence file in the archive. Note in `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`; owner must confirm redistribution terms before release |
| llama-swap v284 (`tools/llama-swap/v284/llama-swap.exe`) | v284, commit d243996 | MIT, Copyright (c) 2024 Benson Wong | `tools/llama-swap/v284/LICENSE.md` and `LICENSES/llama-swap-v284-LICENSE.md`; exe has no embedded holder string; licence text ships beside it. `--version` prints v284 |
| Website editor bundle `website/vendor/codemirror.bundle.js` | 29 packages (CodeMirror 6.0.2, `@codemirror/*` 6.x, `@lezer/*` 1.x, `@marijn/find-cluster-break`, `crelt`, `style-mod`, `w3c-keyname`) built with esbuild 0.28.2 | All MIT | `website/vendor/LICENSES.txt` has the full notice for every package |
| FreeDive v0.6.2 source (`tools/freedive/freedive/`, `tools/freedive/src/`, `tools/freedive/protocol/`) | v0.6.2, tag f9f348f | MIT, Copyright (c) 2026 FreeDive contributors; portions from Freefall, MIT, Copyright (c) 2026 Freefall contributors | `LICENSES/FreeDive-LICENSE.txt`; summary in `NOTICE`; no LICENSE file inside the vendored tree |
| Embeddable CPython runtime (`tools/freedive/vendor/python/`) | CPython 3.12.10 embeddable package | PSF-2.0 plus bundled component licences in `LICENSE.txt` | `tools/freedive/vendor/python/LICENSE.txt` and `LICENSES/Python-3.12.10-LICENSE.txt`. Open item: bundled OpenSSL 3 DLLs (`libcrypto-3.dll`, `libssl-3.dll`) are Apache-2.0 and have no separate OpenSSL notice in the embed zip |
| 35 pinned wheels (`tools/freedive/vendor/wheels/` and installed under `venv/Lib/site-packages/`) | Versions pinned in `requirements-freedive.txt` | MIT (16 packages: annotated-types, anyio, attrs, h11, httpx-sse, jsonschema, jsonschema-specifications, mcp, mss, pydantic, pydantic-core, pydantic-settings, PyJWT, referencing, rpds-py, typing-inspection); BSD-3-Clause (click, httpcore, httpx, idna, pycparser, python-dotenv, sse-starlette, starlette, uvicorn, websockets); Apache-2.0 (msgpack, python-multipart, python-socks); Apache-2.0 OR BSD-3-Clause (cryptography); MPL-2.0 (certifi); MIT-0 (cffi); MIT-CMU (pillow); PSF / PSF-2.0 (pywin32, typing-extensions) | Each wheel has its licence file(s) in its `dist-info` folder; pass 114's two altered author fields were restored to upstream values |
| Models: Qwen3.5-4B, Qwen3.5-0.8B, Qwen3.5-2B, Qwen3-Embedding-0.6B, Qwen3-Reranker-0.6B | Upstream Hugging Face repos named in `MODEL-LICENCES.md`; GGUF files downloaded by the user, not in git; base weights not in git | Apache-2.0, Copyright Alibaba Cloud | `LICENSES/models/*-APACHE-2.0.txt`; `NOTICE` and `MODEL-LICENCES.md`. Files are used as downloaded and not modified. Open owner check: embedding/reranker attribution wording |
| Model: Ornith-1.5-9B (Bubba 9B) | `ornith-ai` upstream; not in git; base weights not in git | MIT, Copyright (c) 2026 deepreinforce.ai | `LICENSES/models/Ornith-1.5-9B-MIT.txt`; `NOTICE` and `MODEL-LICENCES.md`. Open owner check: upstream Qwen3.5/Gemma 4 notice question |
| Gemma 3 4B | Comparison values only, not shipped | n/a | Not in the release |
| Fonts and icons | Website uses system fonts and project-made SVG (`website/favicon.svg`, inline icons) | n/a | No third-party font or icon set ships |
| `requirements.txt` packages | Installed by the user, not in repo | Own licences at install time | Not bundled |

## 4. Other altered notices found and fixed

- `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json` (author field at line 610): pass 114 had replaced the upstream author with `MrBubba`; restored from `HEAD~1` to the upstream author line.
- `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` (contribution line at line 877): pass 114 had replaced an upstream contributor line; restored from `HEAD~1`.
- No other altered copyright line, author field or licence header was found. After the fix, `MrBubba` appears in `tools/` only in files where it is not an upstream notice; `LICENSE` (Copyright 2026 MrBubba) and `NOTICE` line 3 are the project's own statement and are correct.
- The other personal-data hits fixed in pass 114 (two report hardware-modification wording lines, two clone paths) were not licence or author notices and stay as pass 114 fixed them.

## 5. New notices and docs

- New root `THIRD-PARTY-NOTICES.md`: one line per shipped component, its licence and where to read the text, then the full MIT texts (llama.cpp, llama-swap, FreeDive, Freefall, Ornith-1.5-9B, CodeMirror bundle, MIT-licensed wheels and mss) and pointers for the non-MIT licences.
- `README.md`: one-line link to `THIRD-PARTY-NOTICES.md` in the licence paragraph; the model licence statement, FreeDive attribution and plain revenue-cap sentence ("none is set yet; the owner must decide any cap before publishing") stay; 71 lines, 6 sections.
- New vault note `vault/90 Reference/Licences in Plain Words.md` (what a user may do, must keep, must not claim, where to read, open checks), linked in `vault/Index.md`; `vault/Start Here.md` current-state bullet added; this log section 50.

## 6. Checks

- Whole suite from pass 114, run after all edits: `do_not_touch_test.py` 327/327; `no_hardcoded_pc_test.py` 4/4; `freedive_test.py` 14/14; `computer_use_extras_test.py` 18/18; `coding_workspace_test.py` 128/128; `website_settings_v2_test.py` 35/35; `website_settings_test.py` 27/27; all exit 0.
- `phase2_vault_check.py`: PASS (64 notes, 479 public files, 1,818 log refs, 0 unresolved wikilinks, 0 forbidden names, 0 drive-letter hits, 0 control chars).
- `node --check website/app.js`: exit 0 (no website JS changed).
- `git diff --stat HEAD~1 -- tools`: only `llama-connect.exe` after restoring the two vendor metadata files.

## 7. Open items for the owner

- NVIDIA CUDA Toolkit EULA redistribution terms were not read by this pass; confirm before publishing the three CUDA DLLs.
- OpenSSL 3 DLLs inside the embeddable Python runtime have no separate OpenSSL notice in the embed zip; add one before publishing if needed.
- Existing model questions stay open in `MODEL-LICENCES.md`: embedding/reranker attribution wording and Ornith Qwen3.5/Gemma 4 notices.
- Revenue cap: still unset; the owner must decide before publishing.
- Backup path: `backups/slot1/2026-12-27/pass115` (backup rotated out in pass 127) contains the pre-fix copies including the altered `llama-connect.exe` and the two vendor metadata files.
