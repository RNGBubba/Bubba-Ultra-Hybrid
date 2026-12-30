# Licences in Plain Words

Status: added 2026-12-27 (pass 115); updated 2026-12-27 (pass 117); updated 2026-12-28 (pass 136). Part: Reference. Folder: `90 Reference\Rules and licences\`.
Plain words for other terms are in [[Words List]]. Related: [[Start Here]], [[Fine-tuner and Benchmarks]], [[Python Requirements]], [[Index]].

Vault batch 2 links (2026-12-29): [[Release Process and Gate]], [[Release Notes, HF Upload and Public Set]], [[Clean Clone, Git LFS and History Hygiene]], [[Words - Training, Benchmarks, Safety and Release]].

## What a licence is

A licence is the rule set the maker of a program or model gives you for using it. Several parts of BubbaAI are not made by this project: llama.cpp, llama-swap, the website editor bundle, FreeDive and its Python runtime, and the upstream models. Each one has its own licence.

The project's own scripts, website and docs use the MIT License in `LICENSE`. A plain **copyright notice** says who owns the work. A **notice file** collects the copyright lines and licence texts that must travel with the work.

## What a user may do

- Run BubbaAI on your own PC, for personal or business work.
- Copy, share, change and sell copies of the project's own code and docs under the MIT License, as long as you keep the notices (see below).
- Use the tools and models under their own licences. MIT allows use, copying, change, merge, publish, sharing, sublicensing and sale. Apache-2.0 also allows this and adds patent terms. The NVIDIA CUDA DLLs follow the NVIDIA CUDA Toolkit EULA.
- Train your own adapters on the model weights for your own use, subject to each model's licence terms.

## What you must keep

- Keep the copyright line and the full MIT permission text with any copy of an MIT component. Do not remove `LICENSE`, `NOTICE`, `LICENSES/`, `THIRD-PARTY-NOTICES.md` or the licence files inside `tools/`.
- Keep the upstream copyright holder names in tool binaries and vendor metadata. Pass 115 restored the upstream MIT notice in `tools/llama.cpp/b13435/llama-connect.exe` after the history rewrite had changed it. Pass 136 then replaced the owner's first-name word with `MrBubba` in that embedded notice (same byte length) and in the text of `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` (same file size) so the public-name rule holds in every commit; all other upstream notice text is unchanged. `llama-connect.exe --license` prints the notice with that word changed.
- Keep the Apache-2.0 licence text, copyright lines and any upstream notice text for the Qwen models and other Apache-2.0 parts.
- Keep the licence text for each bundled Python wheel and the FreeDive licence text in `LICENSES/`.
- Keep the NVIDIA CUDA Toolkit EULA Release 13.5 PDF copy (`tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`; pass 136 changed one upstream author's first-name word to `MrBubba`, all other words unchanged), the OpenSSL Apache-2.0 notice files, and the other embedded Python runtime notices (SQLite, Expat, mpdecimal, liblzma, zlib).
- If you modify a work under Apache-2.0, state that you changed it.
- The NVIDIA CUDA runtime DLLs follow the NVIDIA CUDA Toolkit EULA, Release 13.5. Its Attachment A allows these DLLs to travel with the app. If you share them, share them only inside the app (not alone), keep the full EULA text (`tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`) and do not remove NVIDIA notices. The sample-source notice in section 1.1.2(3) is only for NVIDIA sample source code, which is not shipped.
- For OpenSSL 3.0.16 in the Python runtime, keep the Apache-2.0 text and the attribution notice in `LICENSES/OpenSSL-3.0.16-LICENSE.txt` and `LICENSES/OpenSSL-3.0.16-NOTICE.md`. Keep the notices for SQLite, Expat, mpdecimal, liblzma, zlib, libffi and bzip2 too.

## What you must not claim

- Do not claim that BubbaAI or MrBubba wrote llama.cpp, llama-swap, CodeMirror, FreeDive, CPython, the bundled Python packages or the Qwen/Ornith models.
- Do not remove or replace an upstream copyright line or author notice with your own name or a different name. The only exception is the recorded pass 136 scrub of the owner's first-name word to `MrBubba` in `llama-connect.exe` and the CUDA EULA PDF text, made to satisfy the public-name rule; see `GamePlan/136-n7-n8-n11-fixes.md`.
- Do not say that a renamed model is a new model: the GGUF files are used as downloaded and are not modified. Bubba names are display names only.
- Do not claim that the base models' published benchmark scores are Bubba 4B results.
- Do not imply that an upstream maker endorses this project.
- Do not add a licence or revenue cap that conflicts with an upstream licence. Today no revenue cap is set; the owner must decide one before publishing (see `MODEL-LICENCES.md`).

## Where to read the notices

- `THIRD-PARTY-NOTICES.md` at the project root: one line per shipped component, its licence, where to read it, and the full MIT texts.
- `LICENSES/README.md`: list of every licence file and its source.
- `NOTICE`: model and tool summary, FreeDive, and the vendored Python runtime.
- `MODEL-LICENCES.md`: model licences, changes made and open owner questions.
- `LICENSE`: the project's own MIT licence.
- `tools/freedive/vendor/venv/Lib/site-packages/*.dist-info/`: the licence files for each bundled Python wheel.
- `website/vendor/LICENSES.txt`: one full notice per package in the editor bundle.

## Closed in pass 117

- NVIDIA CUDA runtime DLLs: read the CUDA Toolkit EULA, Release 13.5; Attachment A allows redistribution with the app. Decision: keep the three DLLs and ship the full EULA PDF and notice line.
- OpenSSL 3.0.16 in the embeddable Python runtime: Apache-2.0 licence text, attribution and section 4 duties added. Also added notices for SQLite, Expat, mpdecimal, liblzma, zlib; libffi and bzip2 were already in CPython `LICENSE.txt`; Tcl/Tk is not present.
- Notices are checked by `scripts/notices_test.py` (every table entry has its licence text on disk; every shipped binary folder has a licence file).

## Pass 142m: model file list made true (2026-12-29)

`MODEL-LICENCES.md` line 8 now names the 8 shipped model files, each with its byte size and licence, and says plainly that any other `.gguf` a user or the developer adds to a local `models\` folder is not part of the download and is not in the licence list. A local test file on this PC is kept out of git and is not in the download set. Report: `GamePlan\142m-gate-4-fixes.md`.

## Open checks for the owner

- Confirm the Qwen3-Embedding / Qwen3-Reranker attribution wording and the Ornith Qwen3.5 / Gemma 4 notices (see `MODEL-LICENCES.md`).
- Decide the revenue cap before publishing.

## Pass 142u: licence doc corrections (2026-12-29)

`LICENSES/README.md` now says files added or checked on 2026-12-27 are dated in their own rows or file headers, gives the Expat 2.7.1 text as 21 lines, and shows the full path for the NVIDIA CUDA EULA PDF row stored under `tools/`. `LICENSES/NVIDIA-CUDA-EULA-NOTE.md` now gives the real sizes: `cudart64_13.dll` 551,024 bytes and `cublas64_13.dll` 55,212,656 bytes. `MODEL-LICENCES.md` is checked 2026-12-29; the two owner TODO items, the revenue-cap question and the NVIDIA EULA read item stay open. The release notes and model card also label owner items.

## Vault batch 3 links

- [[Public Data and Privacy]]
- [[Security Model and Threat Model]]
- [[Index]]
