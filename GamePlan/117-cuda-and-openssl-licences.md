# Pass 117: CUDA and OpenSSL licences

**Superseded at pass 119 (2026-12-27):** `GamePlan/98-coding-workspace.md` now points at the live lines and `phase2_vault_check.py` PASSES; the FAIL statements in section 5 and section 6 are the dated pass 117 state.

Date: 2026-12-27. Start HEAD: `6aab71c72d5f43741d80ce0facfc85d3f858e887` (pass 115). Backup: `backups/slot1/2026-12-27/pass117` (backup rotated out in pass 127). No model load, GPU work, training run, stack start or push. Website page files untouched. Commit subject: `117: close CUDA and OpenSSL licence gaps`.

## 1. NVIDIA CUDA 13.5 DLLs: decision and quote

**Branch taken: keep the DLLs.** Redistribution is allowed plainly by the NVIDIA CUDA Toolkit EULA, Release 13.5 (dated Nov 02, 2026). Nothing moved out of the shipped tree. The installer-download and CPU-fallback branch is not needed for this item.

**URL:** https://docs.nvidia.com/cuda/archive/13.5.0/eula/index.html (PDF: https://docs.nvidia.com/cuda/archive/13.5.0/pdf/EULA.pdf)

**Deciding clause:** EULA Release 13.5, section 2.6, Attachment A:

> "The following CUDA Toolkit files may be distributed with applications developed by you, including certain variations of these files that have version number or architecture specific information embedded in the file name - as an example only, for release version 9.0 of the 64-bit Windows software, the file cudart64_90.dll is redistributable."

Attachment A lists CUDA Runtime for Windows as `cudart.dll, cudart_static.lib, cudadevrt.lib`, and CUDA BLAS Library for Windows as `cublas.dll, cublasLt.dll`. Section 2.2 says: "The portions of the SDK that are distributable under the Agreement are listed in Attachment A." Section 1.1.1 item 3 grants the right to "Distribute those portions of the SDK that are identified in this Agreement as distributable, as incorporated in object code format into a software application that meets the distribution requirements indicated in this Agreement." The version-named files `cudart64_13.dll`, `cublas64_13.dll` and `cublasLt64_13.dll` are therefore covered.

**Conditions recorded in `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`:**

- Section 1.1.2: the app must have material additional functionality (BubbaAI is the app; the DLLs are only ramps); the SDK portions must be accessed only by the app (loaded by `llama-server.exe` / `ggml-cuda.dll`); no developer tools are shipped; the distribution terms must be consistent with the EULA and protect user privacy, security and legal rights; notify NVIDIA of known non-compliance.
- Section 1.1.2(3) sample-source notice: "This software contains source code provided by NVIDIA Corporation." This applies only to modifications and derivative works of sample source code distributed. No NVIDIA sample source code ships, so it is not triggered.
- Section 1.2: do not remove copyright or proprietary notices; do not distribute the SDK as a standalone product; do not claim NVIDIA sponsorship or endorsement; do not reverse engineer.
- Notice line added to `THIRD-PARTY-NOTICES.md` and the note: "This software contains NVIDIA CUDA runtime libraries (cudart64_13.dll, cublas64_13.dll, cublasLt64_13.dll) provided by NVIDIA Corporation, distributed under the NVIDIA CUDA Toolkit EULA Release 13.5 as part of this application, not as a standalone product."

**Artifacts added:** `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` (228,819 bytes; SHA-256 `ad1266b8c01e37a6d3b33d8442e707b6cb198e0d5f330eb1f2743e14f8dce7f5`; official PDF saved byte-for-byte) and updated `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`. The PDF is the full licence text and lives beside the DLLs: the vault control scan reads every file under LICENSES/ as strict UTF-8 text, so a PDF cannot sit there, and the EULA's Attachment B carries a third-party contributor's first name that the public-file name scan forbids in scanned text files. No licence wording was changed.

**DLL hashes (unchanged, still shipped):**

- `cudart64_13.dll`: `16ab35d8150b6105b7e49da264d360db4ece090157ad48d226c1dc7254136008`
- `cublas64_13.dll`: `db5a1d5a0ed0ef126e005fc7449d3584353aaeb8739a18d716fe74be1254a3da`
- `cublasLt64_13.dll`: `ca478e1ea932f883ef4fc284f8f33d910079df4e77f9a2ec38d9b4387795f96f`

Also added a copy of llama.cpp's MIT `LICENSE` at `tools/llama.cpp/b13435/LICENSE` (same SHA-256 as `LICENSES/llama.cpp-b13435-LICENSE`, `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`). The b13435 folder now has 58 files (846,131,318 bytes); the two tool program folders have 150 files (894,023,950 bytes). `README.md`, `START.md`, `NOTICE` and `THIRD-PARTY-NOTICES.md` were updated to match.

## 2. OpenSSL 3 and other CPython embeddable runtime notices

The shipped `tools/freedive/vendor/python/python.exe` reports `OpenSSL 3.0.16 11 Feb 2025`. The DLLs in `tools/freedive/vendor/python/` are `libcrypto-3.dll` (SHA-256 `ccfffddcd3defb8d899026298af9af43bc186130f8483d77e97c93233d5f27d7`) and `libssl-3.dll` (SHA-256 `007142039f04d04e0ed607bda53ce095e5bc6a8a10d26ecedde94ea7d2d7eefe`).

OpenSSL 3.0 and later are Apache-2.0. Added:

- `LICENSES/OpenSSL-3.0.16-LICENSE.txt`: byte-for-byte Apache-2.0 text from OpenSSL tag `openssl-3.0.16` (10,175 bytes; SHA-256 `7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a`).
- `LICENSES/OpenSSL-3.0.16-NOTICE.md`: version, attribution line, DLL hashes, and what Apache-2.0 requires: give a copy of the licence (section 4(a)); no changed DLLs (4(b)); object code only, source-form notices stay upstream (4(c)); no `NOTICE` file exists in the `openssl-3.0.16` tag (4(d), checked; HTTP 404); no endorsement claim.
- Rows in `THIRD-PARTY-NOTICES.md`, `LICENSES/README.md`, `NOTICE`, `START.md` and the vault licence note.

Embedded CPython runtime audit (all checked 2026-12-27):

| Component | Version | Licence | Result |
| --- | --- | --- | --- |
| OpenSSL | 3.0.16 | Apache-2.0 | Missing notice fixed; licence and notice files added |
| SQLite | 3.49.1 | Public domain | Notice added (`LICENSES/SQLite-3.49.1-NOTICE.md`) |
| Expat | 2.7.1 | MIT | Full text added (`LICENSES/Expat-2.7.1-COPYING.txt`) |
| mpdecimal | 2.5.1 | BSD-2-Clause, Stefan Krah | Full text added (`LICENSES/mpdecimal-2.5.1-LICENSE.txt`) |
| XZ Utils liblzma | 5.2.5 | Public domain | Full COPYING text added (`LICENSES/liblzma-5.2.5-COPYING.txt`) |
| zlib | 1.3.1 | zlib licence | Full text added (`LICENSES/zlib-1.3.1-LICENSE.txt`) |
| libffi | 3.4.4 | MIT | Already in CPython `LICENSE.txt`; recorded in summary |
| bzip2 | 1.0.8 | bzip2 licence | Already in CPython `LICENSE.txt`; recorded in summary |
| Microsoft VC runtime | 14.42.34438.0 | Microsoft Visual Studio licence terms | Recorded in summary with Microsoft terms link; no Microsoft file in the embed zip |
| Tcl/Tk | not present | n/a | No Tcl/Tk files in the embed zip; only historical text in `LICENSE.txt` |

Summary file: `LICENSES/Python-3.12.10-Embedded-Third-Party-Notices.md`. `LICENSES/README.md` lists every new file and source.

## 3. Automatic notices test

New test: `scripts/notices_test.py`. It runs with `python -B scripts/notices_test.py` and writes `logs/pass117-notices-test.txt` and `.json` in the same style as the other suite scripts.

It checks:

1. `THIRD-PARTY-NOTICES.md` exists, has at least 40 table rows, every table entry has a licence path in the "Where to read the licence text" column that exists on disk (non-empty file or directory), and every backticked path under `LICENSES/`, `tools/` or `website/` exists.
2. NVIDIA EULA PDF exists with the recorded SHA-256 and size; the note quotes Attachment A and states the notice line; the three CUDA DLLs are still shipped (keep branch).
3. OpenSSL Apache-2.0 text matches its recorded SHA-256; notice covers section 4 duties; all embedded CPython component notices exist; `THIRD-PARTY-NOTICES.md` lists them.
4. Every folder under `tools/` that holds `.exe` or `.dll` files has a licence file directly, or (inside the vendored Python environment) a matching wheel dist-info licence; required files exist for `tools/llama.cpp/b13435` (`LICENSE` and `LICENSE-LLVM-OpenMP`), `tools/llama-swap/v284` (`LICENSE.md`), `tools/freedive/vendor/python` (`LICENSE.txt`) and `tools/freedive/vendor/venv` (`LICENSE.txt`); the llama.cpp MIT copy matches its recorded hash.

Result: **16/16 checks passed**.

## 4. Documentation and vault

- `THIRD-PARTY-NOTICES.md`: NVIDIA row updated (keep branch, quote, notice line, EULA PDF); CPython row updated; 8 rows added for OpenSSL and the embedded dependencies (SQLite, Expat, mpdecimal, liblzma, zlib, libffi/bzip2, VC runtime); "Other licences" updated.
- `LICENSES/README.md`, `NOTICE`, `START.md`, `README.md` updated; README stays 71 lines with 6 sections and keeps the revenue cap sentence.
- Vault note `vault/90 Reference/Licences in Plain Words.md` updated: NVIDIA and OpenSSL open checks moved to "Closed in pass 117", user duties and where to read updated, remaining owner items (model attribution and revenue cap) kept.
- `vault/Start Here.md` current-state bullet added; Phase 9 Log section 51 added (next section after pass 115 section 50).

## 5. Checks

- Whole existing suite plus new test: `do_not_touch_test.py` 327/327; `no_hardcoded_pc_test.py` 4/4; `freedive_test.py` 14/14; `computer_use_extras_test.py` 18/18; `coding_workspace_test.py` 128/128; `website_settings_v2_test.py` 35/35; `website_settings_test.py` 27/27; `notices_test.py` 16/16; all exit 0.
- `phase2_vault_check.py`: FAIL only on `report_line_refs` for `GamePlan/98-coding-workspace.md`, whose line numbers point into `scripts/coding_workspace.py` that another active chat changed at 15:21; all pass 117 files pass the other checks (see section 6).
- `node --check`: not run for this pass; no JavaScript file was changed by pass 117. Website page files were not touched (another chat has local edits in them).

## 6. Vault check result

Final run after the report and log were in place: FAIL only on `report_line_refs` for `GamePlan/98-coding-workspace.md` (18 refs to `scripts/coding_workspace.py` shifted by another chat's uncommitted pass 118 guard additions at lines 773 and 827). The other checks passed: vault notes 64, public files 480, log refs 1,818, unresolved wikilinks 0, missing log refs 0, forbidden personal name hits 0, drive-letter restriction hits 0, control character hits 0, report backup paths pass, README shape pass. No pass 117 file is in the failure. Re-run after the other chat commits or updates its report; do not change `GamePlan/98` alone because that would not match the committed `scripts/coding_workspace.py`.

## 7. Open items for the owner

- Confirm the Qwen3-Embedding / Qwen3-Reranker attribution wording and the Ornith Qwen3.5 / Gemma 4 notices (still in `MODEL-LICENCES.md`).
- Decide the revenue cap before publishing.
- Backup path: `backups/slot1/2026-12-27/pass117` (backup rotated out in pass 127).
