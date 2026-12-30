# Python Requirements

Status: added 2026-12-27 (pass 114). Part: Start here. Folder: `00 Start here\`.
Plain words for the terms here are in [[Words List]]. Related: [[Get the Models With One Script]], [[Fine-tuner and Benchmarks]], [[Start Here]], [[Index]].

## What needs packages

The small services (memory, J-Space, graph and website) use only the Python standard library. The local trainer, the export scripts and the public-benchmark tools need extra Python packages. Their versions are pinned in `requirements.txt` at the project root (Python 3.12 or newer; the pins are tested on 3.12: torch 2.11.0+cu128, transformers 5.27.1, peft 0.22.0, bitsandbytes 0.51.0, accelerate 1.16.0, safetensors 0.8.0, Pillow 13.0.0, pyarrow 26.0.1, nltk 3.10.4, langdetect 1.0.9, gguf 0.19.0).

The launcher and the site work without these packages (Python 3.12 or newer). Install them only when you want to train, export, or run public benchmarks. Real training and export also need the base weights under `training/base/` and the llama.cpp converters in `training/llama.cpp/`, which are not in git: see [[Fine-tuner and Benchmarks]], section "What real training and export need".

## Install with an NVIDIA GPU (CUDA)

From the project folder, in a Python 3.12 environment:

```
python -m pip install -r requirements.txt
```

`requirements.txt` adds the PyTorch CUDA 12.8 package index and pins the CUDA build `torch==2.11.0+cu128`.

## Install on a CPU-only PC

On a PC with no NVIDIA GPU, install the CPU build of torch first:

```
python -m pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
```

Then make a copy of `requirements.txt`, remove the `--extra-index-url` line and the `torch==2.11.0+cu128` line, and run:

```
python -m pip install -r requirements-cpu.txt
```

CPU training and export are much slower and may not fit the model memory; the normal BubbaAI stack still uses the included CUDA build of llama.cpp on an NVIDIA GPU.

## Pass 142k: first start on newer Python (2026-12-29)

The pinned CUDA torch 2.11.0+cu128 wheel supports Python 3.12 to 3.14. On Python 3.15 the automatic install from first start cannot finish, so the first-start check (pass 142v) leaves the install prompt off by default (no prompt and no pip run) and says plainly that these packages are optional for the Fine-tuner and public benchmarks, that chat and the local services work without them, and that they need Python 3.12 to 3.14 and the command `python -m pip install -r requirements.txt`. Report: `GamePlan/142v-startup-fixes.md`. The full pip output stays in the setup log. Report: `GamePlan\\142k-fresh-clone.md`. See [[Fresh Project - Stack]].

## Pass 142v leftovers: manual-only items ask nothing (2026-12-29)

First start asks the install question only when an automatic package is missing (and the pinned packages support Python 3.12 to 3.14). When only manual items are missing, such as the NVIDIA GPU or a bundled tool, first start lists them under `Left for you to install`, saves the answer as leave, asks no install question and runs no pip. Report: `GamePlan\142v-leftovers.md`. See [[Troubleshooting Basics]].

## Vault batch 3 links

- [[Daily Use Guide]]
- [[Troubleshooting Basics]]
- [[Index]]
