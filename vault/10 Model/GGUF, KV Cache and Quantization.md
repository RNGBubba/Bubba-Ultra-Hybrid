# GGUF, KV Cache and Quantization

Status: written 2026-12-30 for vault batch 3. Level: Beginner and Builder. Path: P1 and P3.
Folder: `10 Model\`.

A **GGUF** file holds one model's weights and its settings in one file for llama.cpp. The
**main file** is the model itself. Some models need a second small file: an **MTP head**
(extra layers that guess tokens ahead) or a **projector** (a file that turns an image into
text the model can read). **Quantization** is the compression level of the weights.
`Q4_K_M` means about 4 bits per weight with a medium quality mix. **KV cache** is the
model's memory of the text it has read so far. `q8_0` KV stores that cache at 8 bits, about
half the size of the normal 16-bit cache. **Flash attention** (`-fa on`) is a faster way to
compute attention over long text. Plain meanings are in [[Words - Models and Engine]].

## The 8 shipped files

`START.md` section 4 lists the download list. The files are about 12.71 GB in total
(12,707,151,680 bytes). They are not in git. `download-bubba.cmd` and
`download-bubba.sh` fetch them into one folder and check size and SHA-256.

| File | Bytes | Source model | Role |
| --- | ---: | --- | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | Qwen3.5-4B | Main brain (Bubba 4B) |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | Qwen3.5-4B | MTP head for Bubba 4B |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | Qwen3.5-4B | Image projector for Bubba 4B |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | Qwen3.5-0.8B | Drafter slot, default |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | Qwen3.5-2B | Drafter slot, other choice |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | Ornith-1.5-9B | Coding sidecar (Bubba 9B) |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | Qwen3-Embedding-0.6B | Memory embed model |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | Qwen3-Reranker-0.6B | Memory rerank model |

The **licence** of each model is listed in `MODEL-LICENCES.md` and `LICENSES/`. Upstream
Qwen3.5-4B is listed as Apache-2.0 on its model card, and the weights are unchanged when
the name becomes Bubba 4B. Read `MODEL-LICENCES.md` before you share a file.

The local `models` folder can hold a **ninth** file, a small local test GGUF
`qwen2.5-0.5b-instruct-q4_k_m.gguf` (491,400,032 bytes). It is not in the download list and
not in the licence table. Keep it untracked. See [[Get the Models With One Script]].

## LFS pointer warning

The repo stores 54 DLL files through Git LFS (Large File Storage). A ZIP download from a
web page gives small pointer files in place of the real DLLs. A model file is never in git,
so a missing model is a plain missing file. For the tools, use `git lfs install` before
`git clone`, or run `git lfs pull`. See [[Clean Clone, Git LFS and History Hygiene]].

## How the files work together

- Bubba 4B loads the main 4B file. The MTP head is a separate file loaded with
  `--spec-type draft-mtp --spec-draft-model ...`. The vision projector is loaded with
  `--mmproj ...` when an image is sent.
- Bubba 9B (Ornith) has its MTP layer **inside** its own main file, so MTP uses no extra
  file. `--spec-type draft-mtp --spec-draft-n-max 2` is the flag set.
- The embedder and reranker are small Q8_0 files loaded with `--embedding` or `--rerank`.
- The drafter slot picks one of the 0.8B or 2B files from `drafter.model` in
  `config/drafter.json`.

## Example: one server flag line

`config/llama-swap.yaml` is generated. A `llama-server` command for Bubba 4B looks like:

```
"tools/llama.cpp/b13435/llama-server.exe"
--host 127.0.0.1 --port 8081
--model "models/Qwen3.5-4B-Q4_K_M.gguf" --alias "bubba-4b"
--ctx-size 32768 --n-gpu-layers 99 --jinja
-ctk q8_0 -ctv q8_0 -fa on
--spec-type draft-mtp --spec-draft-model "models/mtp-Qwen3.5-4B-Q4_0.gguf"
--spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0
```

`--ctx-size` sets the context window, `--n-gpu-layers 99` offloads every layer to the GPU,
`-ctk` and `-ctv` set the cache type, `-fa on` turns on flash attention. The full table is
in [[Model Lineup and Front-Door IDs]].

## Check a file by hand

```
Get-FileHash "<data folder>/models/Qwen3.5-4B-Q4_K_M.gguf" -Algorithm SHA256
```

The result must start with `217002fa8008`. The download script prints `SKIPPED` for a file
that already matches and `OK` after a fresh download. Run it again to check the whole set.

## Diagram

```
Qwen3.5-4B-Q4_K_M.gguf   main weights (32 blocks)
        |
        +-- mtp-Qwen3.5-4B-Q4_0.gguf    draft head (15 mtp tensors, block 33)
        +-- mmproj-Qwen3.5-4B-Q8_0.gguf image projector (when an image is sent)

Ornith-1.5-9B-Q4_K_M.gguf  main weights + MTP layer inside one file
```

## Links

- Hub: [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Engine]]
- Siblings: [[Model Lineup and Front-Door IDs]], [[Modes and Context Budgets]]
- Related: [[Get the Models With One Script]], [[Llama.cpp Pre-flight]], [[Engine]], [[Ornith - Bubba 9B]], [[Clean Clone, Git LFS and History Hygiene]], [[Words - Models and Engine]]
- [[Index]]
