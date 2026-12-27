# Licences in Plain Words

Status: added 2026-12-27 (pass 115). Part: Reference. Folder: `90 Reference\`.
Plain words for other terms are in [[Words List]]. Related: [[Start Here]], [[Fine-tuner and Benchmarks]], [[Python Requirements]], [[Index]].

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
- Keep the upstream copyright holder names in tool binaries and vendor metadata. Pass 115 restored the upstream MIT notice in `tools/llama.cpp/b13435/llama-connect.exe` after the history rewrite had changed it; `llama-connect.exe --license` now prints the original notice again.
- Keep the Apache-2.0 licence text, copyright lines and any upstream notice text for the Qwen models and other Apache-2.0 parts.
- Keep the licence text for each bundled Python wheel and the FreeDive licence text in `LICENSES/`.
- If you modify a work under Apache-2.0, state that you changed it.
- Read the NVIDIA CUDA Toolkit EULA before you share the CUDA runtime DLLs.

## What you must not claim

- Do not claim that BubbaAI or MrBubba wrote llama.cpp, llama-swap, CodeMirror, FreeDive, CPython, the bundled Python packages or the Qwen/Ornith models.
- Do not remove or replace an upstream copyright line or author notice with your own name or a different name.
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

## Open checks for the owner

- Read the NVIDIA CUDA Toolkit EULA redistribution terms.
- Confirm the Qwen3-Embedding / Qwen3-Reranker attribution wording and the Ornith Qwen3.5 / Gemma 4 notices (see `MODEL-LICENCES.md`).
- Check the OpenSSL 3 notice for the two DLLs (`libcrypto-3.dll`, `libssl-3.dll`) in the embeddable Python runtime.
