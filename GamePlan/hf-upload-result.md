# Hugging Face upload result — 2026-12-30

Account verified with `hf auth whoami`: **MrBubbaJ**. All four model repos are public
(`private=false`, not gated). Uploaded with `huggingface_hub` (`upload_file` with Xet
resume). No model load, no inference, no GPU job.

## Final layout (repo name matches what is inside)

The 8 shipped GGUF files are split by role across four public repos of the Bubba Family:

- `MrBubbaJ/Bubba-4B`: Bubba 4B main model, MTP head and image projector (3 GGUF).
- `MrBubbaJ/Bubba-9B`: Bubba 9B coding sidecar (1 GGUF).
- `MrBubbaJ/Bubba-Drafters`: the drafter models, Bubba 0.8B and Bubba 2B (2 GGUF).
- `MrBubbaJ/Bubba-Memory`: the memory models, Bubba Embed 0.6B and Bubba Rerank 0.6B
  (2 GGUF).

All six are dense models used as downloaded, unmodified. No shipped model is MoE.

## Layout fix from the first upload

The first upload put the 0.8B, 2B, Embed and Rerank files in one repo under a wrong
name that claimed a MoE model that is not in the set. This pass:

1. Renamed the old repo to `MrBubbaJ/Bubba-Drafters` with the Hub API (`move_repo`).
2. Deleted the two memory GGUFs from `Bubba-Drafters`.
3. Created `MrBubbaJ/Bubba-Memory` and uploaded the two memory GGUFs there.
4. Uploaded the updated model card (`GamePlan/HF-MODEL-CARD.md` as `README.md`) and the
   four-repo `MODEL-LICENCES.md` plus the licence/notice set to all four repos.

The old repo name is gone from the account model list; Hugging Face keeps a 307
redirect from the old name to `MrBubbaJ/Bubba-Drafters`, so there is no duplicate repo
and no duplicate file copy. The stray 9th local GGUF
(`models/qwen2.5-0.5b-instruct-q4_k_m.gguf`, 491,400,032 bytes) is on no repo.

The model card now names only the four correct repos and the files each holds. No card
mentions a MoE model or the old repo. The licence and owner-item wording on the card is
otherwise unchanged.

## Repo 1 — https://huggingface.co/MrBubbaJ/Bubba-4B

Private: false. Repo commit: `b74e7cc0a0349d7de6dc6511a9be094a45a79799`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | lfs sha256 `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14` |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | lfs sha256 `ed8be990c89a87df4bfa09201707802fb0a59308ce10cda664a820ee352e71df` |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | lfs sha256 `5a5ba634d46f9888599963bfc52194eadf099e1efdbee46d71957d911cf62654` |

## Repo 2 — https://huggingface.co/MrBubbaJ/Bubba-9B

Private: false. Repo commit: `239b2ae565fb8575ffa03a4efc36eacf436a4ba6`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | lfs sha256 `70c112196e0b7023803c9762752e46d29e612a92c83f995bc3ba1ceb07e8fab6` |

## Repo 3 — https://huggingface.co/MrBubbaJ/Bubba-Drafters

Private: false. Repo commit: `879d7e6d8a70a98294a38ae13d6690d2c4bc8e53`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | lfs sha256 `bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517` |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | lfs sha256 `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223` |

## Repo 4 — https://huggingface.co/MrBubbaJ/Bubba-Memory

Private: false. Repo commit: `3924881b8a397e1fd508e0f91de4fe49e2972627`.

| File | Bytes | Oid |
| --- | ---: | --- |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | lfs sha256 `06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439` |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | lfs sha256 `22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48` |

## Same 11 text files in every repo

Each repo holds the model card as `README.md`, `LICENSE`, `NOTICE`, `MODEL-LICENCES.md`
and the 7 files under `licences/`. All four copies match the local tracked files byte
for byte.

| File | Bytes |
| --- | ---: |
| `README.md` (from `GamePlan/HF-MODEL-CARD.md`) | 6,303 |
| `LICENSE` | 1,064 |
| `NOTICE` | 10,842 |
| `MODEL-LICENCES.md` | 7,783 |
| `licences/Ornith-1.5-9B-MIT.txt` | 1,073 |
| `licences/Qwen3-Embedding-0.6B-APACHE-2.0.txt` | 11,343 |
| `licences/Qwen3-Reranker-0.6B-APACHE-2.0.txt` | 11,343 |
| `licences/Qwen3.5-0.8B-APACHE-2.0.txt` | 11,544 |
| `licences/Qwen3.5-2B-APACHE-2.0.txt` | 11,544 |
| `licences/Qwen3.5-4B-APACHE-2.0.txt` | 11,544 |
| `licences/README.md` | 5,243 |

## Verification and totals

- Hub API check (`models/{repo}` with file metadata) passed for all four repos:
  `private=false`; file list exact; every GGUF hub size equals local size and every GGUF
  lfs sha256 equals the local SHA-256; every text file equals the local file byte for byte.
- 8 GGUF files in total: **12,707,151,680 bytes** (matches the upload list).
- Per repo: 11 text files, **89,626 bytes**. Across four repos: 44 text files,
  **358,504 bytes**. Across the four repos: 52 files (8 GGUF + 44 text),
  **12,707,510,184 bytes**.
- Each repo also shows `.gitattributes` added by the Hub itself for LFS; it was not part
  of the upload set.
- Real HTTP fetch check: every final `resolve/main` URL answered HTTP 206 with the exact
  full size in `Content-Range` and one byte of body.
- Account model list shows `MrBubbaJ/Bubba-4B`, `MrBubbaJ/Bubba-9B`,
  `MrBubbaJ/Bubba-Drafters`, `MrBubbaJ/Bubba-Memory` (plus the older unrelated
  `MrBubbaJ/Bubba1.7b`). No old repo exists; its name answers 307 to `Bubba-Drafters`.

## Open items

- **Owner licence confirmations (still open):** embedding/reranker attribution wording
  and which Ornith upstream Qwen3.5 / Gemma 4 notices apply (`MODEL-LICENCES.md`).
  No licence claim was changed.
- **Revenue cap:** none set yet; the owner must decide terms before publishing.
- **Model card URL (done 2026-12-30):** the card carries the project clone URL
  `https://github.com/RNGBubba/Bubba-Ultra-Hybrid` in place of `<repo-url>`; README.md was
  re-uploaded to the four repos. The two licence confirmations and revenue cap stay open.
- **Old-name redirect:** Hugging Face keeps a redirect from the old repo name to
  `Bubba-Drafters`; it is not a separate repo. The owner can decide whether that is
  acceptable.
- **Next passes (not touched here):** GitHub publish done 2026-12-30 (public repo `RNGBubba/Bubba-Ultra-Hybrid`); no showcase doc yet.
