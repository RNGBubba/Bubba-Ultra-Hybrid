# Pass 136: N7, N8 and N11 fixes

Date: 2026-12-28. No model was loaded, no GPU work, no training. Branch `main`, not pushed. All scratch copies and clones were on the same drive.

**Verdict: READY.** The three open gaps from pass 135 are closed: N7 (blocker, owner first name in git history), N8 (major, clean-clone launcher check) and N11 (major, fine-tune bench with no services). Gap count after this pass: 0 open blockers, 0 open majors, 0 open minors from these three gaps. Owner tasks outside these gaps are listed in section 9.

## 1. HEAD before and after

| Point | Commit |
| --- | --- |
| HEAD before pass 136 | `7e3107057be7ca7ef9a223e57cd033eba5046fbc` |
| HEAD after history rewrite | `cb72ba07a481bec88b211055c50b6060c9ab00c4` |
| HEAD after N7, N8 and N11 fixes (before this report commit) | `20598076a90cf44aa0766d519f8ae9ca7e31895d` |
| Final HEAD with this report and vault updates | the last commit on `main`, reported in the final reply and by `git log -1` |

The proof runs for N8 and N11 used a real `git clone --no-hardlinks the project root <local clone folder>` at commit `20598076a90cf44aa0766d519f8ae9ca7e31895d` (2,834 tracked files, 54 real Git LFS DLLs, 0 pointer files, no official Fine-tuner benchmark data).

## 2. Backup result

Command run before any change: `python -B scripts/backup.py --label "pre-136"`.

- Result: **PASS**.
- Backup size: 536 files / 24,519,455 bytes.
- Backups total after: 248,394,765 bytes.
- Slot: `backups/slot1/2026-12-28`.
- Trees match: True (vault, scripts, config, website).
- Source: the `backup.py` output from the start of this pass.

## 3. N7 (blocker): owner first name in git history

### Cause

Pass 135 found the owner's first name in commit `542b0de` in `GamePlan/110d-guard-security-review.md`. A full reachable-blob scan and the git textconv check found more old blobs:

- `GamePlan/110d-guard-security-review.md` old blob `589fd634c7d041092e91a262ad57331f24f294fe` in commits `542b0de` and `b5fcbab`.
- `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json` old blob `bf3ab9ff7d901a9eccc5f557d2a8970c71d5c81f`.
- `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` old blob `1668a6a73e7254fdca282998e27ef82522c281cc`.
- `tools/llama.cpp/b13435/llama-connect.exe` old blob `4c148b2bef4436471ecbb5831d38a91f66485121` (8-byte word inside the embedded licence notice).
- `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd` old blob `9634386cf2960f06cab823774d982f01b85cdb9d` (8-byte lowercase word inside a text fragment), plus the matching Pillow `RECORD` old blob `3e0d2af0d720fa44124370ee5d3125d6dce862fc`.
- `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` old blob `6ea9f2163de838ec7f37ff6757ed13672b583b98`: raw bytes had no literal word, but git's textconv (`astextplain`) extracted the cuBLAS credit line with the word, so `git log --all -p -S` hit it.

### Fix

1. Built replacement blobs without writing the word into any script or output:
   - Text files: case-preserving replacement with `MrBubba` / `mrbubba`.
   - `llama-connect.exe`: one title-case 8-byte word replaced by `MrBubba ` (same 11,804,160-byte size).
   - `_imagingft.cp312-win_amd64.pyd`: one lowercase 8-byte word replaced by `mrbubba ` (same 2,250,752-byte size). Pillow `RECORD` line updated to `sha256=2T9TgWWZUmuvTsQdf4dHSg96Axdd_EXYg_YVsuPIzW8`.
   - CUDA EULA PDF: parsed the object streams and ToUnicode CMaps, found page 138 content stream object 139, replaced the glyph tokens for the first-name word with glyph IDs for `MrBubba`, recompressed with the same compressed stream length 2,639 bytes (2 trailing spaces added to the decompressed content stream), so the PDF size stays 228,819 bytes. Textconv now reads "written by MrBubba" and has 0 owner-name hits. New PDF SHA-256: `00f89cfc7f5c9732fadaaca18a4e8be80c43c4d009ae83806a061103ee12b547`.
2. Rewrote history with `git filter-branch` over `--all` using an index filter (precomputed old-blob to new-blob map), a message filter and an author/committer environment filter. No commit message or author/committer line contained the word, so those stayed unchanged.
3. Kept branch name `main`; deleted `refs/original/refs/heads/main`; expired all reflogs; ran `git gc --prune=now`; `git fsck --unreachable --no-reflogs` reports 0 lines; only ref is `refs/heads/main`.
4. Added `scripts/history_name_check.py` (does not contain the literal word; builds it from character codes). It checks all stored objects raw bytes, commit/tag metadata and messages, all reachable paths, all ref names, and the direct pickaxe search with textconv, printing counts only.
5. Updated the current licence facts for the redacted copies: `scripts/notices_test.py`, `NOTICE`, `THIRD-PARTY-NOTICES.md`, `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`, `LICENSES/README.md`, and vault notes `Licences in Plain Words`, `Start Here` and `Benchmarks`. Root `README.md` stayed at 76 lines with six sections; `GamePlan/README.md` is 80 lines with six sections and lists this report.

Blob replacement map used by the rewrite:

| Path | Old blob | New blob |
| --- | --- | --- |
| `GamePlan/110d-guard-security-review.md` | `589fd634c7d041092e91a262ad57331f24f294fe` | `278dc4bfc32431a6657d495135aacd33a791ca42` |
| `cryptography-rust.cyclonedx.json` | `bf3ab9ff7d901a9eccc5f557d2a8970c71d5c81f` | `6660b0d9f7f464f078534cd4342357a1b3daa78f` |
| `pydantic-2.14.4.dist-info/METADATA` | `1668a6a73e7254fdca282998e27ef82522c281cc` | `1de4c0070073714a4c85d7481568a851ba905c42` |
| `llama-connect.exe` | `4c148b2bef4436471ecbb5831d38a91f66485121` | `c6273bbe4a9a91eff165ffbdc60709bfd9902bb5` |
| `PIL/_imagingft.cp312-win_amd64.pyd` | `9634386cf2960f06cab823774d982f01b85cdb9d` | `6a8cab0281c5048e310be8616504a7c0cdf5604f` |
| `NVIDIA-CUDA-13.5-EULA.pdf` | `6ea9f2163de838ec7f37ff6757ed13672b583b98` | `41462036be2c7c7bc13e1a72223371436e0b4351` |
| `pillow-13.0.0.dist-info/RECORD` | `3e0d2af0d720fa44124370ee5d3125d6dce862fc` | `301d9d1d8e4d8dfb07dd982445aa37cbc561590f` |

### Proof commands and real output

History rewrite result: `Rewrite 9d2f8d2be17c089bf263d4a903b8b8a3e087bb3c (1/264)` through commit 264, ending `Ref 'refs/heads/main' was rewritten`. Comparing old and new histories: 264 commits in both; **54 hashes changed**, **210 kept the same hash** (byte-identical commits); each changed commit differs only in the 7 paths above; author, committer, dates and messages match.

`python -B scripts/history_name_check.py` (run in the clean clone at code HEAD `20598076`):

```
=== Git history owner-name check 2026-12-28 09:50:37 ===
HEAD: 20598076a90cf44aa0766d519f8ae9ca7e31895d  commits: 267
objects: blob=5193 commit=267 other=0 tag=0 tree=1769  bytes=377160457
paths: 6962  refs: 3
owner-name hits: raw objects 0 (commits/tags 0, blobs/trees 0); paths 0; refs 0; pickaxe -S 0
  raw_object_bytes_clean: True
  commit_meta_and_messages_clean: True
  paths_clean: True
  refs_clean: True
  pickaxe_textconv_clean: True
RESULT: PASS (5/5)
```

The same script in `the project root` at commit `cb72ba07` (before the three fix commits) reported 264 commits, 5,184 blobs, 1,760 trees, 375,957,417 bytes scanned, 6,944 paths, 1 ref, 0 hits and `RESULT: PASS (5/5)`.

Direct pickaxe and cleanup checks in `the project root` (the word passed to `-S` is built from character codes; no literal is stored):

```
pickaxe_p_rc 0 stdout_bytes 0
pickaxe_commits 0
fsck_unreachable_rc 0 lines 0
refs: refs/heads/main 20598076a90cf44aa0766d519f8ae9ca7e31895d
```

`llama-connect.exe --license` runs and prints its notice:

```
license_rc 0 bytes 261186 owner_hits 0 has_MrBubba True
```

`python -B scripts/banned_names_scan_test.py` in the clean clone:

```
self-test (case, identifier, path probes): PASS
PASS: no banned names in tracked text, file/folder names, and no owner-name hash hit outside the licence allowlist

checks: 1/1  elapsed 10.9s
```

## 4. N8 (major): `launcher_check` in a clean clone

### Cause

A clean clone has no official benchmark files under `benchmarks/data/` (only the six public-style sample files ship). The Fine-tuner leak guard correctly refuses `POST /api/finetune/datasets` and names the fetch command, so `POST /api/finetune/runs` returns no worker and three checks fail (`worker_started_before_stop`, `stop_stops_finetune_worker_cleanly`, `website_shutdown_log_names_finetune_stop`).

### Fix

In `scripts/launcher_check.py` only:

- Added `GUARD_FIXTURE_RELS` and `make_guard_fixture(base)`, the same tiny synthetic temp fixture pattern already used by `scripts/finetune_bench_test.py` for clean copies.
- When official data is absent, the check writes the fixture under its own `TEST_DIR/bench_data` and sets `BUBBA_BENCHMARK_DATA_DIR` for the website child process. The environment is restored in `finally`.
- The shipped product guard is unchanged: no product code was edited, the guard is never turned off, and no fixture is stored in `benchmarks/data/` or anywhere shipped. The check count stays 35.

### Proof in the clean clone

Before the check, ports 8080, 8084, 8087, 8088, 8089, 8090 and 18080–18090 were all closed: `open_ports_before []`.

Command: `python -B scripts/launcher_check.py` (run in `<local clone folder>` at commit `20598076`).

```
RESULT: PASS (35/35)
launcher_rc=0
pass True passed 35 total 35 guard_fixture {'used': True, 'dir': '<local clone folder>\\tmp\\_launcher_check_5280\\bench_data'}
```

The full 35-line check list and PASS line are saved in `logs/136-evidence/launcher-clone.txt`.

Product refusal proof with `BUBBA_BENCHMARK_DATA_DIR` unset, in the same clone (no official data):

```
guard_status_ready False present [] missing 7
refusal_exception ValueError has_fetch_command True has_not_saved True
dataset_file_exists False
message_head The public benchmark leakage guard could not run, so the dataset was not accepted: benchmark leakage guard cannot start: no public benchmark files found under the clone's benchmarks folder
```

## 5. N11 (major): `finetune_bench_test` with no services running

### Cause

The pass 73 website service block (`sa73`) builds a `WebsiteService` and calls `chat()`. Chat auto-picks memory and graph tools, so `tool_schemas()` calls the configured memory, J-Space and graph services. On a clean clone with no services up, that raised `UpstreamDown` and stopped the suite at 247 of 251 checks; on a machine with the live stack it also probed fixed ports 8084, 8087 and 8088.

### Fix

In `scripts/finetune_bench_test.py` only:

- Added `pick_dryrun_tool_port(used)` which picks a free port in 18080–18090 and returns 0 if the range is busy (then the server falls back to an ephemeral port).
- `start_fake_server(handler, port=0)` now accepts a port and binds `127.0.0.1` on that port.
- In the `sa73` block, started dedicated `MemoryHandler`, `JspaceHandler` and `GraphHandler` fake tool servers on those dry-run ports, wired their URLs into `_svc73.upstreams` and `_svc73.benchmarks.upstreams` for `memory`, `jspace` and `graph`, and added all three servers to `extra_servers` for cleanup in `finally`.
- Added `res["sa73_tool_stubs"]` to the JSON evidence. No live stack is used and no fixed live port is probed.

### Proof 1: nothing running when the run starts

Before the run, ports 8080, 8084, 8087, 8088, 8089, 8090 and 18080–18090 were all closed.

Command: `python -B scripts/finetune_bench_test.py` (run in `<local clone folder>` at commit `20598076`).

```
RESULT: PASS (405/405)
RC=0
started 2026-12-28 09:51:13 finished 2026-12-28 09:55:33 pass True bool 405 / 405 skipped 18
sa73_tool_stubs {'memory': 'http://127.0.0.1:18080', 'jspace': 'http://127.0.0.1:18081', 'graph': 'http://127.0.0.1:18082'}
false []
guard_fixture {'guard': True, 'training': True}
```

All 12 `sa73_*` checks are True. The 18 skipped checks are local-only training checks with the reason "local-only training/base weights are absent in this copy". After the run, ports 8080, 8084, 8087, 8088, 8089, 8090 and 18080–18090 were closed again. The full output is saved in `logs/136-evidence/finetune-clone-nothing.txt`.

### Proof 2: a stub service already on a temporary port

Started a standalone stub HTTP service on `127.0.0.1:18080` (no live stack; all other checked ports closed: `open_before [18080]`). Then ran the same command in `<local clone folder>`.

```
RESULT: PASS (405/405)
RC=0
started 2026-12-28 09:57:19 finished 2026-12-28 10:01:34 pass True bool 405 / 405 skipped 18
sa73_tool_stubs {'memory': 'http://127.0.0.1:18081', 'jspace': 'http://127.0.0.1:18082', 'graph': 'http://127.0.0.1:18083'}
false []
guard_fixture {'guard': True, 'training': True}
```

The suite skipped the occupied port 18080 and used 18081–18083. After stopping the standalone stub, `open_ports_after_stub_stop []`. The full output is saved in `logs/136-evidence/finetune-clone-stub.txt`.

Pass 135 measured the broken state as 247 of 251 checks (the sa73 exception stopped later checks from running). The fixed run completes the whole suite: 405 boolean checks passed and 18 local-only checks skipped.

## 6. History rewrite table

Old hash to new hash for every rewritten commit (54 changed commits). The other 210 commits kept the same hash byte for byte. Commit subjects are unchanged.

| # | Old commit | New commit | Subject | Changed paths |
| --- | --- | --- | --- | --- |
| 1 | `e1d6e90abb88e3ba08a144726410b30030a8b82e` | `ef06f0fbd883f74e979e8f606dac4e17550592aa` | Pass 104b: vendor FreeDive runtime and wheels, offline install, runtime-ready health and self-check | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 2 | `0f1f2956d0efd93474d4d99f0152171cf262e9c6` | `45b5bc464cab69006a1013a3e6578244d6a702e0` | Pass 105b: reasoning levels per model, token limits, concurrency guard and FreeDive orchestrator | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 3 | `bc2d3a413807651a53f989e54aed1dec7ba796a7` | `39f332b36578d3b4a4b7d5d17929dcc3c9ef0903` | Pass 106a: remove hard-coded PC drive rules and paths | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 4 | `ff81f36132e2ecbd37d28bca55428a67522cc6be` | `bd320a2d9a86c7f04dc3e9b92fd6b69843e019bd` | Pass 107: make website data check safe and add Skills instruction packs | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 5 | `1976b7ba2fe69622ea790701fab302611b4ddd62` | `b086c88cda8cf4513c0f6d48a1d2388f06022785` | Pass 108: add MCP tool server support | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 6 | `8f8aac8f4d21c3f072b0119c821bd03687857bc6` | `6468dc602d6711d97ab67250eb1a948feb1725a5` | Add a built-in browser with fetch mode and a debug-port browser driver (pass 109) | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 7 | `70d37f0ee34b4a9018fb3750baa50e218c058c5c` | `cef1850b35c3c84315fe3c0637b2a4bb638a9c51` | Pass 110: add Computer Use extras around embedded FreeDive | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 8 | `5eff4334b852687875c1857d04707e816aaaf846` | `b8cf8eb36e663712e0adebbec7e2137a95762bc2` | Pass 111: fold pages into Settings, add uploadable themes and agent roles | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 9 | `f6458156b9cabfca84e3282b507764fee11c60ac` | `b540287ae2afa62fdc8249fcad9663b131da82a2` | pass 110b: built-in do-not-touch defaults and guard | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 10 | `9123e807fbdeb6f450f1b78cde34cae63bcb0d2c` | `ec4b7e14c9729bba2ce6a0d9bcf6c6eb2b55535e` | pass 110c: Linux and macOS do-not-touch lists | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 11 | `8a19575968a4424fb4523bf0b8d079504003af77` | `f9f77711c48e79bb73963e3008631a792dd16fd6` | 110c: source links for the Linux and macOS do-not-touch rules | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 12 | `542b0def7afc3ee93b01d83f90b1a58f90238a50` | `f470ec6cb883a8ec81aedde056e74c3b25cd7f19` | 110d: guard security review | `GamePlan/110d-guard-security-review.md`, `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 13 | `b5fcbab269035d7ab25a48dceb465e462e847334` | `0e86244ded3185c79342bda8757caae349d838fc` | 110e: close critical guard bypasses | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 14 | `d23702e27e09d021a9b1583ddf7a59dbad0e1675` | `c402dc1fff23a15d61b856b07ecabbd82707a8da` | 110f: close remaining guard review items | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 15 | `a736ad08fb969888aa9647ab1a85ccf58a3956fd` | `f227ee907503ae9678b78790f309ad8eaaf4c7c9` | 110g: guard verification pass | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 16 | `afeb447ded2df3099cf05a23242ef3530d327bd6` | `7c790d13676949a1d02623a22805e94177eb09a3` | 110h: close guard holes from verification | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 17 | `ab89b855f34f1cea7e5b6807654c54c1f1b89a57` | `4ba96f042892e79c6f4d3a928d2887a32238c1d8` | 110i: clear guard false blocks | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 18 | `984eb4c8c7d65cb8dfc69c05205a44477c02d71f` | `c89f9db41537a611279f0f5bf2d9369ba7c1d4c4` | 110j: guard home verification | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 19 | `8f422e529377c677a834719b5666b7f416b98014` | `f32f0f3eebd3fb8b6551dcb34a693e257423aa2e` | 110l: close home verification holes | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 20 | `8d035a4bcb41c632b29a063132f2b641ab2707c8` | `65d2e5b6f7716f669393d8a9fee20ccdccfe9ade` | 112: coding sidebar tab layout | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 21 | `4a7663209594c7a7f13a4ce74fea8221cd1c9d31` | `fe7b32fa0c4430d6a34ee424119a79a4a842a974` | 110m: guard final check | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 22 | `ec00bce0e510bfb1ab39b1e0f1332ca12148c679` | `f78049894a4690b1b891862e67563e7a013bc77d` | 110k: clear personal deny-list entries from shipped files | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 23 | `449b1376bbfe894a432f90a06feb87f62de1b09c` | `3636ce06f1097d3cde5d216fe12a421d830ebae9` | history rewrite: remove private folder names from all commits | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA` |
| 24 | `25ed7e97f28738b142658054ec7a670ca7f4b21c` | `67074e49d44cdfda6a6c23bc9e47ecd0fdbb2302` | 114: clear release blockers | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD` |
| 25 | `6aab71c72d5f43741d80ce0facfc85d3f858e887` | `929ede8fcf91b549a9b40d453976c5268f31babf` | 115: keep third-party licences correct | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 26 | `4b343e610aa3b343aa46cde650d7911d81b37186` | `f4f9c1656c1e08b9c52564e34777f1c7206bf141` | 116: public benchmark coverage | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 27 | `e0efdca61c2c299e14aabb20df924e2b24d44164` | `6e95f60985bdebf747be371c615f170c998016b4` | 117: close CUDA and OpenSSL licence gaps | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 28 | `c1367f825c61953547a26c8a9162a1b6c3c11c35` | `192c8396401432a42bc3e124eeb908da7eb8ddd7` | 118: fix walkthrough issues | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 29 | `735bb041b5763611aeb04b841a8767ed720a29ed` | `a90c8093b48d58fc402827daebd299aaf853e85a` | research: base model matrix | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 30 | `8c2992258cba41093bb54976ac6e07c4374db119` | `7e0df5c8f4c0f6dde939980a22e4cdb31b4c8b1a` | 120: benchmark stop pause resume and all | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 31 | `8244d76d029e5eeda85359155a67e66cb7a726c6` | `5e05c50e43753310b1a3e3dea7870bd587fa3fc6` | 119: documents match the code | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 32 | `27ae08e6a0acda4dd065bd7d3827dcecca4efe48` | `4c54f09f4a4db0a7e1629a5591a1765efe96401e` | 122: website commands test | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 33 | `c487f9376a14f99c4cbd95981153cd037141c33b` | `7a983ab2d5874fefb2da0805cb511fc3311f4d95` | 123: command fixes | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 34 | `c3af55e4f40c4068b7d54a1c53ad3e9a58ff9582` | `a8340de1d350997b7767a0ee2561c041c27a6e75` | 124: second walkthrough | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 35 | `dd063782bd3a27b0d0d1a1d10779ada211b09c2a` | `20ab82ffba92f377173ad2c6cb07bcd221a80d3e` | 125: second walkthrough fixes | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 36 | `e308dc6a138e01985be10ee399b265d5b6f913b1` | `630c8c59457633d126b8ff840c5d16da69c4b0f3` | 121: repair finetune bench test | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 37 | `36b603dfa930b7a33ac2951e8dda6d54488d5d1e` | `de5c618c8935aca52652d33402ea10031be0bb27` | 121: record commit hash | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 38 | `9aaa3500d9f9b3be4149e04531df41e33e34d7b0` | `12aa1311e6fdf5d0691f4184723fac18cbc3c91b` | 126: clean copy release dry run | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 39 | `b4de07a9258fd80591cf6a6aac76b2c0c8df0f9b` | `355968e8ba6c0a4e54ba6e61664631e30a903159` | 127: fix release gaps from the clean-copy dry run | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 40 | `c041aa75e96490cfd49c85dc4b50d60a213b3efd` | `064f4792bf494c3ced762c345b58e7d7d9e91d1f` | 127: correct report backup-citation count | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 41 | `5009ead87e06e977528d0f23681c69ca07d2a82c` | `84d0172a4b09fdd7a73b8992022911721effe55b` | 128: clean copy release dry run 2 | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 42 | `519760b97dc43c4c6b01bb00549cdcf7af9be616` | `2fc83c1eb1418ee891d01c6c7a6e3ac138a79dd2` | 129: fix release gaps 2 | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 43 | `180d250d3276690862e06a1dac49b7e71be58aa0` | `1a817b306ed37b31c77b4877848aa738a3b282dc` | 130: clean copy release dry run 3 | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 44 | `9bfc0cfa87ca7e3c4d9983f2556e9317519c2e64` | `16067f7658f0417479dd4de5784764d4171dded8` | 131a: model sources for local GGUF, servers and endpoints | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 45 | `9794fa2d3213b1a0bf452616270abd0c9e45fc33` | `e5ead6497ae2637ee28cbb57bef6f86921ac734d` | 131b: Bubba Modes A-D, mid-reply switch and Chat Stop | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 46 | `0df4e4cb8397ee1fc3705f0e39dcc998e7a4f489` | `af0e2c8c8820c2e13b598512076ee42aa02f1221` | 132a: theme engine v2 with typed schema, packs, contrast and server CSS | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 47 | `4a8d87129abccc697033b7d4c174fa4d4cdcce97` | `68d0a3b510e1dd704619273baa6c587aac5abdaa` | 131c: fix model system audit blockers and majors | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 48 | `6ed2a4afa0ae7a1bf43da551fc7fde9454475a61` | `ee716a7b021fc5d700610cac4944b31157cd43ab` | 132b: Settings > Appearance theme editor on schema v2 | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 49 | `044878d50f21a9b691d52e6be9b4a3f12c697b98` | `02b2672e4cabe3ed623c93aefeebc0cb1c47e351` | 133: fix QA swarm blockers, majors and install traps | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 50 | `090355d4d20e33812fb69231f54e61bf06a29dea` | `feb446be13e1a364878aa403118af37ca118d7e6` | 132c: fix theme audit blocker, majors and minors | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/METADATA`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 51 | `ce9dd4ef627cacfbe5d173efbbfa510dacf6919f` | `c1b5219a1d05c6dbe0b48eed3fb48af00f1d4284` | Pass 134: fix all loop-2 release QA blockers, majors and clean minors | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 52 | `e48b14e6332cf2347340e4ecc4aebae489ac43c4` | `69e3976333f92d3bf46139d633aaeb67595bd0fd` | Pass 134b: fix the loop-2 recheck blocker and all 6 minors | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 53 | `c56fea2ece49d68fb4296fb270a84f41b7bf7cb7` | `164767b2106c1a74f5808e6264d30d6c7fced1dc` | Pass 134c: close the loop-2 recheck minors, suggestions and allowlist cleanup | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |
| 54 | `7e3107057be7ca7ef9a223e57cd033eba5046fbc` | `cb72ba07a481bec88b211055c50b6060c9ab00c4` | Pass 135 final clean-copy dry-run report; fix stale tools count and stop-all-services test wording | `tools/freedive/vendor/venv/Lib/site-packages/PIL/_imagingft.cp312-win_amd64.pyd`, `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/RECORD`, `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, `tools/llama.cpp/b13435/llama-connect.exe` |

## 7. Suite counts after the fixes

| Check | Result | Source / note |
| --- | --- | --- |
| `scripts/launcher_check.py` in clean clone | PASS 35 of 35 | `logs/136-evidence/launcher-clone.txt`; guard fixture used only in temp |
| `scripts/finetune_bench_test.py` in clean clone, nothing running | PASS 405 of 405, 18 skipped | `logs/136-evidence/finetune-clone-nothing.txt` |
| `scripts/finetune_bench_test.py` in clean clone, stub on temp port 18080 | PASS 405 of 405, 18 skipped | `logs/136-evidence/finetune-clone-stub.txt` |
| `scripts/history_name_check.py` | PASS 5 of 5 | main repo and clean clone |
| `scripts/banned_names_scan_test.py` | PASS 1 of 1 | clean clone and main repo |
| `scripts/notices_test.py` | PASS 16 of 16 | run after EULA SHA update |
| `scripts/public_suites_test.py` | PASS 10 of 10 | clean clone final check |
| `scripts/phase2_vault_check.py` | PASS 17 of 17 | final docs and vault check |
| Root `README.md` shape | 76 lines, six sections | unchanged |
| `GamePlan/README.md` shape | 80 lines, six sections | new pass 136 row lists this report |

## 8. Docs and vault check results

- `scripts/phase2_vault_check.py`: **PASS 17 of 17**; `report_line_refs`, `readme_shape`, `doc_test_counts` and `vault_current_pass_statements` pass. Details are in `logs/phase2-vault-check.json`.
- `scripts/notices_test.py`: **PASS 16 of 16** after updating `EULA_PDF_SHA` to `00f89cfc7f5c9732fadaaca18a4e8be80c43c4d009ae83806a061103ee12b547`; the PDF size stays 228,819 bytes.
- `scripts/banned_names_scan_test.py`: **PASS 1 of 1**; tracked text, file/folder names and owner-name hash are clean outside the licence allowlist.
- Updated docs for the redacted EXE notice and CUDA EULA PDF copy: `NOTICE`, `THIRD-PARTY-NOTICES.md`, `LICENSES/README.md`, `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`.
- Updated vault notes: `vault/Start Here.md` (pass 136 current state), `vault/90 Reference/Licences in Plain Words.md` (pass 136 exception and redacted copies), `vault/70 Tests and benchmarks/Benchmarks.md` (pass 136 history and clean-clone suites).
- Updated `GamePlan/README.md` with the pass 136 loop row listing `136-n7-n8-n11-fixes.md`.
- The untracked `GamePlan/Audit-*.md` files were left untouched and uncommitted.
- Historical reports `GamePlan/93b-history-rewrite.md`, `GamePlan/117-cuda-and-openssl-licences.md` and the vault Phase 9 log keep their old hashes as dated history; current notices and licence notes carry the new hashes.

## 9. Anything still open, with severity

No gap from N7, N8 or N11 is open: 0 blockers, 0 majors, 0 minors. The following are owner tasks or notes outside those three gaps:

| Item | Severity | What is needed |
| --- | --- | --- |
| Model files and a real GPU run | blocker for real use (owner action) | Download the 8 GGUF files, run `python -B scripts/phase3_slot_config.py`, ask one real chat question and confirm GPU load. Not done in this pass (no model load allowed). |
| Official benchmark data and real benchmark runs | major before publishing (owner action) | Run `python -B scripts/fetch_public_benchmarks.py` (or the `--only` command) for the leak guard and public suites, then run the real benchmarks on the GPU. |
| Revenue cap and Qwen / Ornith attribution questions | major before publishing (owner decision) | Decide the revenue cap and confirm the Qwen3-Embedding / Qwen3-Reranker and Ornith notices in `MODEL-LICENCES.md`. |
| Redacted EXE notice and CUDA EULA PDF copy | minor (owner review) | Pass 136 changed one upstream first-name word (the owner's first name) to `MrBubba` in `llama-connect.exe` and the CUDA EULA PDF text to obey the public-name rule. File sizes and all other words are unchanged. Confirm this is acceptable for publishing. |
| Training and export inputs | minor (owner action) | Add the local `training/` bases, llama.cpp converters and pinned packages for real training and export; the 18 skipped checks need them. |
| `GamePlan/README.md` line budget | minor (maintenance) | It is now 80 lines, the top of the 50–80 band. The next pass must trim or merge a row before adding one. |
| Push / publish | info | Nothing was pushed. The owner decides when to push `main` and publish. |

## 10. Cleanup and verdict

- The clean clone `<local clone folder>` and scratch folder `<local scratch folder>` were deleted after the results above were recorded. Proof text copies remain in ignored `logs/136-evidence/`.
- Ports 18080–18090 and all live stack ports were closed before and after every proof run; no live stack was started or stopped. One external temporary stub on port 18080 was started and stopped for Proof 2.
- **Verdict: READY.** N7, N8 and N11 are closed with real runs; no blocker, major or minor from these gaps remains.
