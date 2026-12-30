# Hugging Face upload result — 2026-12-30

Account verified with `hf auth whoami` and `huggingface_hub.whoami()`: **MrBubbaJ**.
All three model repos were created public (`private=false`, not gated). Uploaded with
`huggingface_hub` 2.7.0 (`upload_file` with Xet resume). No model load, no inference,
no GPU job.

The upload list (`GamePlan/HF-UPLOAD-2026-12-30.md`) gave one model repo and did not
define a per-repo split. Chosen split by model family:

- `MrBubbaJ/Bubba-4B`: Bubba 4B main model, MTP head and image projector (3 GGUF).
- `MrBubbaJ/Bubba-9B`: Bubba 9B coding sidecar (1 GGUF).
- `MrBubbaJ/Bubba-3B-A1.5B-MoE`: the four small files (Bubba 0.8B, Bubba 2B,
  Bubba Embed 0.6B, Bubba Rerank 0.6B). The repo name does not match one of the
  8 shipped files; it holds those four files.

The model card (`GamePlan/HF-MODEL-CARD.md`) got one small edit: it now names the
three public repos and states which files each holds (family overview / links). The
licence and notice files were uploaded exactly as at HEAD. Uploaded `README.md` size
is 6,271 bytes in each repo.

## Repo 1 — https://huggingface.co/MrBubbaJ/Bubba-4B

Private: false. Repo commit: `f84556981fdfcf89d44270394872ab17c498576f`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | lfs sha256 `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14` |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | lfs sha256 `ed8be990c89a87df4bfa09201707802fb0a59308ce10cda664a820ee352e71df` |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | lfs sha256 `5a5ba634d46f9888599963bfc52194eadf099e1efdbee46d71957d911cf62654` |
| `README.md` | 6,271 | git blob sha1 `ce67d359105e61eca9343e1611b7fd0bcf2a15f4` |
| `LICENSE` | 1,064 | git blob sha1 `a8cd3cf00a991292da74642b9be830cc0da27721` |
| `NOTICE` | 10,637 | git blob sha1 `cdd2be1f151dc38c5f7dea8532224e1c57c8acfb` |
| `MODEL-LICENCES.md` | 7,345 | git blob sha1 `dda1cdc946d940ec0755600ffe1a880c8bf9ed0b` |
| `licences/Ornith-1.5-9B-MIT.txt` | 1,073 | git blob sha1 `de7c6aef52bdb9971a992c20a61d0fb7a17ed6a5` |
| `licences/Qwen3-Embedding-0.6B-APACHE-2.0.txt` | 11,343 | git blob sha1 `6634c8cc3133b3848ec74b9f275acaaa1ea618ab` |
| `licences/Qwen3-Reranker-0.6B-APACHE-2.0.txt` | 11,343 | git blob sha1 `6634c8cc3133b3848ec74b9f275acaaa1ea618ab` |
| `licences/Qwen3.5-0.8B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/Qwen3.5-2B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/Qwen3.5-4B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/README.md` | 5,037 | git blob sha1 `3471f1fb4b6a79d5f65ff361b93fb53c9003aeb3` |

## Repo 2 — https://huggingface.co/MrBubbaJ/Bubba-9B

Private: false. Repo commit: `cdb906eb2a9d333afd998c251868b8990efe55c7`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | lfs sha256 `70c112196e0b7023803c9762752e46d29e612a92c83f995bc3ba1ceb07e8fab6` |
| `README.md` | 6,271 | git blob sha1 `ce67d359105e61eca9343e1611b7fd0bcf2a15f4` |
| `LICENSE` | 1,064 | git blob sha1 `a8cd3cf00a991292da74642b9be830cc0da27721` |
| `NOTICE` | 10,637 | git blob sha1 `cdd2be1f151dc38c5f7dea8532224e1c57c8acfb` |
| `MODEL-LICENCES.md` | 7,345 | git blob sha1 `dda1cdc946d940ec0755600ffe1a880c8bf9ed0b` |
| `licences/Ornith-1.5-9B-MIT.txt` | 1,073 | git blob sha1 `de7c6aef52bdb9971a992c20a61d0fb7a17ed6a5` |
| `licences/Qwen3-Embedding-0.6B-APACHE-2.0.txt` | 11,343 | git blob sha1 `6634c8cc3133b3848ec74b9f275acaaa1ea618ab` |
| `licences/Qwen3-Reranker-0.6B-APACHE-2.0.txt` | 11,343 | git blob sha1 `6634c8cc3133b3848ec74b9f275acaaa1ea618ab` |
| `licences/Qwen3.5-0.8B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/Qwen3.5-2B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/Qwen3.5-4B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/README.md` | 5,037 | git blob sha1 `3471f1fb4b6a79d5f65ff361b93fb53c9003aeb3` |

## Repo 3 — https://huggingface.co/MrBubbaJ/Bubba-3B-A1.5B-MoE

Private: false. Repo commit: `58413f542cc3579848d36f26b3e9fceda098bb30`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | lfs sha256 `bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517` |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | lfs sha256 `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223` |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | lfs sha256 `06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439` |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | lfs sha256 `22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48` |
| `README.md` | 6,271 | git blob sha1 `ce67d359105e61eca9343e1611b7fd0bcf2a15f4` |
| `LICENSE` | 1,064 | git blob sha1 `a8cd3cf00a991292da74642b9be830cc0da27721` |
| `NOTICE` | 10,637 | git blob sha1 `cdd2be1f151dc38c5f7dea8532224e1c57c8acfb` |
| `MODEL-LICENCES.md` | 7,345 | git blob sha1 `dda1cdc946d940ec0755600ffe1a880c8bf9ed0b` |
| `licences/Ornith-1.5-9B-MIT.txt` | 1,073 | git blob sha1 `de7c6aef52bdb9971a992c20a61d0fb7a17ed6a5` |
| `licences/Qwen3-Embedding-0.6B-APACHE-2.0.txt` | 11,343 | git blob sha1 `6634c8cc3133b3848ec74b9f275acaaa1ea618ab` |
| `licences/Qwen3-Reranker-0.6B-APACHE-2.0.txt` | 11,343 | git blob sha1 `6634c8cc3133b3848ec74b9f275acaaa1ea618ab` |
| `licences/Qwen3.5-0.8B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/Qwen3.5-2B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/Qwen3.5-4B-APACHE-2.0.txt` | 11,544 | git blob sha1 `f938136e3adacfd92be087f6e113b5d6d97f678f` |
| `licences/README.md` | 5,037 | git blob sha1 `3471f1fb4b6a79d5f65ff361b93fb53c9003aeb3` |

## Verification and totals

- Hub API check (`models/{repo}?blobs=true`) passed for every file: hub size equals
  local size, GGUF lfs sha256 equals local SHA-256, text files match the local git blob
  sha1. All three repos report `private=false`, `gated=false`.
- 8 GGUF files in total: 12,707,151,680 bytes (matches the upload list).
- Per repo: 1 model card (6,271 bytes) + 10 licence/notice files (82,474 bytes) =
  88,745 bytes in 11 text files. Across three repos: 266,235 bytes in 33 text files.
- Total uploaded by this pass: 41 files, 12,707,417,915 bytes
  (12,707,151,680 + 3 x 88,745).
- Each repo also shows `.gitattributes` (1,581 bytes) added by the Hub itself for LFS;
  it was not part of the upload set.
- The stray 9th GGUF `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` (491,400,032 bytes)
  is on no repo. No `models/` folder, config, log, data or other gitignored file went up.

## Open items

- **Owner licence confirmations (still open):** embedding/reranker attribution wording
  and which Ornith upstream Qwen3.5 / Gemma 4 notices apply (`MODEL-LICENCES.md`).
  The uploaded licence/notice files state these as open; no licence claim was changed.
- **Revenue cap:** none set yet; the owner must decide terms before publishing.
- **`[OWNER ITEM]` left in the model card:** one line, the project clone URL
  `<repo-url>` ("Clone the BubbaAI repo with Git LFS ... `<repo-url>` is an
  **[OWNER ITEM]** placeholder until the owner publishes the project repo"). The card
  also carries the two owner licence confirmations and the revenue-cap owner item.
- **Next passes (not touched here):** download scripts and start scripts still point
  at the upstream sources; GitHub push not done; no showcase doc yet.
