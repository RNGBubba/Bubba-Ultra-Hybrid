# 93b — Git history rewrite: owner's first name removed from all commits

Date: 2026-12-26. Pass 93b. No GPU, no model load, no training, no benchmark run and no push. All commits were processed; the owner's real first name now has 0 hits in every blob, every commit message and every author/committer line in the repository.

## Goal and patterns

- The owner's real first name must not appear in any commit, in file contents, commit messages or author/committer lines. "MrBubba" is the allowed public name.
- Pattern list: the first name alone (case-insensitive) and the full name, first plus last name, as found inside the upstream tool notice (case-insensitive, any whitespace between the two words). The exact strings are not repeated in this report, per the public-name rule.

## 1. Backup before the rewrite

- Slot: `backups\slot1\2026-12-26` (slot1 was the oldest slot; the rotate-oldest rule was used and the main backup was not touched).
- Contents: the whole repo folder including `.git` (models, training, tools, logs and all else), excluding `backups\` itself.
- Size: 17,087 files, 53,534,941,384 bytes (about 49.86 GiB). Backups total after: 53,758,811,306 bytes (about 50.07 GiB), under the 400 GB cap (375,737,918,294 bytes left).
- Command: robocopy with 16 threads; 17,087 files, 49.858 GB, 0 failed, 0 extras. The staged copy passed `git fsck --connectivity-only` (exit 0), had HEAD `1382f079b19eac2e22266ac68e709c7f5082071d`, and its status showed only the two untracked docs `GamePlan/74b-diagnostic-benchmark-design.md` and `GamePlan/78-outsider-audit-of-fine-tuner-honesty.md`. Log: `logs\history-backup.txt`.

## 2. Scan before the rewrite

- `git log --all -i -S` for the first name: 3 commits, 2 paths: `9ab9bb5` and `a86bd2d` (`GamePlan/90-closing-audit-integrity.md`), `f62b68b` (`tools/llama.cpp/b13435/llama-connect.exe`). Full name: 1 commit, `f62b68b`, the same binary path.
- `git rev-list --objects --all` plus `git cat-file --batch`: 189 commits, 1,539 blobs. Blob hits: 2; commit message, author and committer hits: 0.

| Blob | Path | Pattern hits | Commits whose tree holds the blob |
| --- | --- | --- | --- |
| `001a36b576f8bc5f569362bf661e7beb90a0d2f9` | `GamePlan/90-closing-audit-integrity.md` | first name x2 | 4: `9ab9bb5`, `a14d28d`, `b6d2b45`, `44412fd` |
| `4c148b2bef4436471ecbb5831d38a91f66485121` | `tools/llama.cpp/b13435/llama-connect.exe` | first name x1, full name x1 | 185: every commit since `f62b68b` |

- The first blob is the pass 90 report with the owner's name; commit `a86bd2d` fixed HEAD only. The second is the embedded upstream pem-rs MIT copyright line in the tool binary: "Copyright (c) 2016 <first name> <last name>". Earlier rounds left that as open owner decision N7; this pass applies the owner's zero-hit rule to it too (section 3).

## 3. Rewrite

- `git filter-repo` is not installed. Used `git filter-branch --index-filter -- --all` on the only branch, `main` (189 of 189 commits processed).
- Replacement: the name strings became `MrBubba`. In text the string is 7 bytes. In the binary the replacement is `MrBubba` plus trailing spaces so the file keeps its exact 11,804,160 bytes and every offset in the PE executable stays the same; the rest of the licence text is unchanged.
- Old blob to new blob: report `001a36b576f8` to `1a42d37186a1` (this equals the blob HEAD already had); binary `4c148b2bef44` to `9daccce544f2` (SHA-256 `b3d08d4e2fdc4e27722903bf7716c47b2caad6fa9790d211f172acaf0055a82b` to `c99c393913ec429b4a10bd4eb9afb0cec028843773f2023bf0d484b7069b0324`).
- Result: 189 commits processed; 185 commit hashes changed (every commit from `f62b68b` on); the 4 older commits before tools were added keep their hashes. Author and committer stay `MrBubba <mrbubba@localhost>` for all commits.
- Cleanup: removed `refs/original/refs/heads/main`, expired all reflogs, ran `git gc --prune=now`. `git show-ref` has only `refs/heads/main`; `git fsck --unreachable` prints nothing (no old objects remain).
- The binary was not executed. It must be checked on the next normal run or tool test.

## 4. Scan after the rewrite

| Scan | Scope | First name | Full name |
| --- | --- | --- | --- |
| `git rev-list --objects --all` plus `git cat-file` | 189 commits, 1,538 blobs | 0 blobs, 0 commits | 0 blobs, 0 commits |
| all objects in the object database (`--batch-all-objects`) | 189 commits, 1,538 blobs | 0 blobs, 0 commits | 0 blobs, 0 commits |
| `git log --all -i -S` | all commits | 0 commits | 0 commits |
| author and committer lines | 189 commits | 0 | 0; one identity `MrBubba <mrbubba@localhost>` |
| `git grep -a -i` at HEAD | all tracked files | 0 | 0 |
| tracked working-tree files on disk | 482 files | 0 | 0 |

- Blob count went from 1,539 to 1,538 because the old report blob is replaced by the blob HEAD already used.
- Logs: `logs\pass93b-scan-before.txt`, `logs\pass93b-scan-after.txt`, `logs\pass93b-scan-after-all-objects.txt`, `logs\pass93b-logS-before.txt`, `logs\pass93b-logS-after.txt`.

## 5. Working tree and HEAD tree check

- Old HEAD `1382f079b19eac2e22266ac68e709c7f5082071d` to new HEAD `1fba00a201711fb0ef0c754be7052c0216bcdb85` (before the new commits in section 6).
- All 482 tracked entries exist in both trees. The only changed path is `tools/llama.cpp/b13435/llama-connect.exe` (blob `4c148b2bef44` to `9daccce544f2`, same size). No text file differs: `git diff` between the old tree and the new tree is empty for all paths except that binary, because the HEAD report already said MrBubba since `a86bd2d`.
- `git status --short` after the rewrite and before the new commits showed only the two untracked docs. The working-tree binary matches the new HEAD blob (SHA-256 `c99c393913ec429b4a10bd4eb9afb0cec028843773f2023bf0d484b7069b0324`).

## 6. New commits after the rewrite

- `7c9382a93ba45e5ae962426eab8200d3299b5956` Add pass 74b benchmark design and pass 78 fine-tuner honesty reports: scanned first (0 first-name hits and 0 full-name hits in `GamePlan/74b-diagnostic-benchmark-design.md`, 50,405 bytes, and `GamePlan/78-outsider-audit-of-fine-tuner-honesty.md`, 27,755 bytes), then committed on the rewritten history.
- `5463d34b98ecf5846e400965a8cf53c645ee9ffe` Record the pass 93b git history rewrite, commit map and backup: adds this report, one line to the Benchmarks vault note and one loop row to `GamePlan/README.md`.
- A third small commit adds the checks section at the end of this report.

## 7. Full old-to-new commit map (189 rows)

| # | Old commit | New commit | Subject |
| --- | --- | --- | --- |
| 1 | 40a3e95d5fbb98f74fffa3844626eba501958251 | 40a3e95d5fbb98f74fffa3844626eba501958251 | Fix pass 3B: docs, start guide, licence files, vault and public git set |
| 2 | 60812bbca488715eff99c77df3ba55a5bf70b42c | 60812bbca488715eff99c77df3ba55a5bf70b42c | Record fix pass 3B in Phase 9 Log section 16 |
| 3 | 258ba9ab3cc84bd03cde09b4186db483c4c73b85 | 258ba9ab3cc84bd03cde09b4186db483c4c73b85 | Include tools in the package: licences, START, NOTICE, vault |
| 4 | 4a1e1ae836a78f9721caf2c11be433a5c80be45c | 4a1e1ae836a78f9721caf2c11be433a5c80be45c | Record tools-included pass in Phase 9 Log section 17 |
| 5 | f62b68b99d5d4e56ff86fd723710fab13cc3bb84 | 5ea4c28dd1b8c4a1583456e34d8ca771344f32f8 | Add tools to the repo with Git LFS (llama.cpp b13435, llama-swap v284) |
| 6 | c70381b615dd678d90c2140cdc0938f08d522be8 | 311a9e7aa7f3dcf5e7cb27f416a56fbe2432a267 | Document Git LFS tools, add llama.cpp MIT licence and NVIDIA CUDA note |
| 7 | d5ed22d564c57a460de194463a625d0bd1a2e64c | 523361494c32e973f67b0cfb47ad7eb003731a9c | Record the Git LFS tools pass in Phase 9 Log section 18 |
| 8 | cc010075844de5aa11bcb6678f0ba2da5fc86299 | dfd4026d53c013b34d5af4a1b90ae58c2df4a98b | Sync the vault notes to the real test counts and code wording from fix pass 3A. |
| 9 | b7436c65d1dc953626c07e0ef4f27432a3ca28db | 04409f6e7257744b76732bada98fa93af6893977 | Record the pass 3A docs commit hash in the Phase 9 log and the Pass 3A decision section. |
| 10 | cedac27f7b1a51960868fa824d3b93edaae2684f | 35ea651917621c2c1fe507412ad3415a25253736 | Add Windows and Linux model download scripts with one file list |
| 11 | df7903322af6e1db8ae15ea6610132f341659f87 | 07c92a077e67936eab52c58665db0ec1718fb832 | Record the download scripts pass commit hash in the Phase 9 log |
| 12 | 67351fdbd16526d3790206480d421b71972d73fc | 5287fb92046888d11d7103844ba0eb019816d9e0 | Keep only stable vault-check counts in the download pass log |
| 13 | 6e257d4a107aeb5d393230c4dda08942ee4d37c3 | 810af96ccecb5c5630ead92ef484479025bb8530 | Commit the code fix pass scripts and config |
| 14 | 45f548923455b2ba95834c3003cad1625c089f0b | 5e0e1b6ebe900ac6abe6b4795ecabc7764ffeef7 | Record the code fix pass commit in the Phase 9 log |
| 15 | c3166f7fd3ad188d8acb4a958d5d793c9cef64fd | 926356a12fb49cacb2b6a7d8ceff3ed2636ec0ac | Fix pass 4B: add model licence texts and fix fresh-clone docs |
| 16 | e223734234a8469f4fbfc772fd210b71b200bcb0 | ef7b1b7fed695642e650eccf0ba31a0f453f55da | Fix pass 4A: one port map, recorded stops, health checks, no-GPU tests |
| 17 | 19dece16f099895633b5a1becf4cb454cc7c360b | 0ea85da9c07ee6267fffcf29e1d88db2efe08839 | Fix pass 5: round-5 audit fixes for code, tests and docs |
| 18 | ec72a66624740eefeff0da5afbad923bb3efd3a6 | a9d96967c1701214f448d30840194d3010a41457 | Record the fix pass 5 commit in the Phase 9 log |
| 19 | 75749196e4f75d509764c0d3d3c5715f460a601f | 9064a36516f0f5b6cb6446198a5dfcd8b3475fcf | Apply post-audit fixes for fix pass 5 |
| 20 | 18479bacc7d3c463c5b616c12ba67992b6344436 | 36b892672a4f263ef421678c951e840845453c20 | Fix pass 6: round-6 audit fixes for code, tests and docs |
| 21 | a1068a4b2606782258066ca63d1ce3749891c778 | 4dbf7f3a49576e5b5a4ef3dadcb54205235189bb | Record the fix pass 6 commit hash in the report and Phase 9 log |
| 22 | aa82414a265a5717e35692ba30e1e4d989a7f4d3 | 82d9e391935fc6da78fc3c45a8e944c318b69d5a | Fix pass 7: round-7 audit fixes for code, tests and docs |
| 23 | 8247856d7f3cc08dbe9a9db04ff75c21f08c4002 | 80f8b6b13cb2cb400111179ac47a5ac189a7c8d4 | Record the fix pass 7 commit hash in the report and Phase 9 log |
| 24 | 568f88c1a422f76683075287616799aeab9f6076 | a635e105b0edc30ec1c99255aed100789e2abef7 | Fix pass 8: round-8 audit fixes for code, tests and docs |
| 25 | d228135b935e6d3ad4f22c47167f6308b04e20ea | 8d30f05ca591395bbba2874eed39510dac53d421 | Record the fix pass 8 commit hash in the report and Phase 9 log |
| 26 | 17dcb366792a7ab81fe0fe5be3f3bb14f16f5e98 | 544099bc1fd0f0e2bf90c76f65e75c1241f421b5 | Fix pass 9: round-9 audit fixes for code, tests and docs |
| 27 | d7c34cc7ce30c4c6279663a52761201b21a41c67 | 195a8ac436ef46d2586ca37ecc2923d4e070d689 | Record the fix pass 9 commit hash in the report and Phase 9 log |
| 28 | 2484c7e7f5afb1ae8a914d7be7272b6991efb260 | e58ab915d900ad2cd7104971b352288c065c5b44 | Fix pass 9: auditor follow-up (vault pointers, refs, docstrings) |
| 29 | b9dafeb1bf4ec3dd7f0d08a3b5f339f244fc5c83 | 06b0ed9da4164269785d46cb47e8c29a56ca5b51 | Record the fix pass 9 auditor follow-up hash and final vault check |
| 30 | 88bd28f5da3cc6bc38243b08603c50d064962c70 | 0ae0028ae16f24bf2840e6566cad57c9c7d82ef4 | Fix pass 10: round-10 audit fixes (baseline, chunked bodies, drain, Ctrl+C, trash, docs) |
| 31 | 42303ab7993133bc135cc7b566655592f71c377e | 8e3b882c0e5bf3d15f38c4204cfcc3c2f63c08ef | Record the fix pass 10 commit hash and final vault check |
| 32 | 923089b76794b86c19856502af02b9e2ae9461f3 | 522db9a6f40ce9825df2ae437bc35a1dc3055a1f | Fix pass 11: round-11 audit fixes (test ports, J-Space order, guard formatting, chunked edges, vault fail-closed, docs) |
| 33 | 06a1769a6d59e14bb4f3d0ed7e48cba154b37baf | fdc22b7e775da68aadf01ace83a803ee34fce0a3 | Fix pass 11 audit follow-up: reject unfinished chunked trailers, linger on 400 incomplete bodies, serialize stale-claim reclaim |
| 34 | c38672aff0e49b028c199004cda857cf096e741a | 318c6c4dea90b3f1e629f13338384d8617a2e1bb | Record the fix pass 11 commit hashes and final vault check |
| 35 | 4c7a0b6478c673be1b8953f7e0c091f58d1e0cd9 | 69c401aa0cfa000ded01b5bf372e76eb5a0ed760 | Fix pass 12: close round-12 code, test and doc findings |
| 36 | 4052fd52eabd6fdfc6fb1fb7bfdaa72565d67b19 | 411e2051b8517537d07dfe743698c7e7250d8861 | Fix pass 13: round-13 audit fixes (docs, code, tests) |
| 37 | 21dae7417e627d3f16d4847c4f0a82b722ac295c | 988c0be18ae5268f3e2fdc1b5fdf6069cde8c6aa | Fix pass 14: close round-14 audit FAIL/WARN items, add live deadline and vault checks |
| 38 | 9c9d29c4af282717dd510273b537df22024612fb | 5310b0d46199bec68f0bfed788b845e51a93aa2e | Fix pass 15: close round-15 audit findings and add real broken-copy proofs |
| 39 | dd96067dbdbdc5a90179dc84676a52e2b554367b | b51da3993304f25790e1f5b702de09b90d6fbd17 | Fix pass 16: close round-16 audit findings and prove checks both ways |
| 40 | 62b02ac5b801f5d4a6332dff2bc366ad7c7bec98 | f9c59a9ffea48fe5012cccd93623f4bfe291ecaa | Record fix pass 16 pass-commit hash in the report and vault |
| 41 | c889ef3471720626b3dff9669d5d622dc70092e1 | d41e8353d92adab7595e4289c6a7466e04bb2fd3 | Fix pass 17: close round-17 audit findings and prove checks both ways |
| 42 | dd0e7f9799bd96c7836c9c50bad05968e47f0974 | 7bcbe1835250802ad1c7c36f8150a01699d73ef9 | Record fix pass 17 pass-commit hash in the report and vault |
| 43 | 9210196fbee1ba80118e0bba2c303d7c7586648d | 96cd6f381031979b1f2a51636cab1f278c69aa78 | Fix pass 17 audit follow-up: harden line refs and stale pointers |
| 44 | a2fd0c230f57ec782ba33f85be12ca36ba01b499 | 6e589044704d0536ecaf1785d54941728ff160e9 | Record fix pass 17 audit follow-up commit hash in the report and vault |
| 45 | 340cec9b3066e7c07b9936ddeca128f5ace37daa | 63314dfdc7029d06fb454f6795d18169dd5186e4 | Add power-cut damage check report |
| 46 | f9b7a4fbb6b648e90d050af7a54739c3f822a6ce | 5f58f6bc056da8ade037f258117aeff4652f3ee2 | Close round-18 audits with fix pass 18 fixes, proofs and report |
| 47 | 47bacd613af6be6ee7f2991c06421973f6a82325 | 4acc3bf47cc86b702a481f115c1027bb85ab2a6c | Correct fix pass 18 report arithmetic and backup total wording |
| 48 | 1c1bc6e0dc1d41af2574983491023e70a4e1fed6 | edcb2c9f265439c39c4291ea452d9b87fd92bb7e | Add round 19 code verification audit report |
| 49 | 9eef892f28f8a74e90f1dc8e5a3eeb3b4d6119d0 | fa937e6d35fd1a97c02ce5ce3360fa7fce367474 | Add round 19 tests and docs verification audit report |
| 50 | d891a4df6f045bd02a8aba83da919c4706679c43 | 2d950d1a5deaeefd2a4b861e2f1bc70c5897b297 | Close round 19 audit fixes and proof pass |
| 51 | ca915c5e1df83251475ab1ed9269f32824065312 | c79c250396ac879d6c699aba44d7587e8f1eb81c | Apply round 19 audit follow-up fixes |
| 52 | e580864c2545142c0be250e774a1168cd86369fb | bfd9da710afa51745352c9de6f3cd4a3e900e3cd | Add the website fine-tuner tab and trainer service |
| 53 | d39b9ea91b217945c682e702b82c31e98e888e8f | 5547f5b9c7fdd3cb4517b4cc3ebcb3e4ca33910f | Add the Benchmarks tab with saved runs and base-vs-fine-tuned view |
| 54 | d23326c7b55aed69873b0ff4739882ddb1c2f1f8 | fe497605457e6515c18e6b394b3e6744e0c4a2ef | Add the fine-tuner proof, update vault and README, fix the learning-rate field |
| 55 | 93f98c95141504cf24c69176f7e62cf98f56d905 | b7689b9e4a33b3672ca74191df7eb2c3076fc830 | Add report 46 for the website fine-tuner and Benchmarks tab |
| 56 | 36ee06cd933c6490f4596c2501af2fa24fd80e8e | 061accd26df61f93141bec60cc86ba21f0fb3d47 | Fix benchmark runner order, pass rules and fine-tuner edge cases after review |
| 57 | 816329bf5ba1f849a63c0646a23eab6b7ad98aaf | 4d95c2200c6dafb9c0f4d0b181f7999b0f483a41 | Add own trainer design note and vault note (QLoRA on 12 GB, safetensors base, GGUF export) |
| 58 | 798cacb4965ddaed470cdfc63b946bc2171eb382 | f524141f4725024ed7da1430c11e0965ec573efb | Add report 47 memory recall diagnosis vs base Qwen3.5-4B |
| 59 | 80f86dbfef694f5873c7cb4f60b0a2a404ac2873 | b5a6700be0313bcd334a17956dabc18231f4e3f4 | Open the website from the launcher and stop workers and benchmark runs cleanly |
| 60 | fa9694ca3add2210ccc2491d98ec93bacb652cf0 | a1677c0b26481cca047f3f36968a4e393517164a | Fix launcher benchmark start/stop race and extend shutdown proof |
| 61 | c3a151354d89f66def8f484206f2f3bf37e0a9d8 | 906f2bdf1e1610c6cf9c16c87a4c85a7975dc7d2 | Rename launcher report to 50 to avoid report number overlap |
| 62 | 135f2a11c62d8d6b57e79fd282dd2637119e31a3 | 0df270af3aeea738aec77a3e94fd9079f9128501 | Add the local QLoRA trainer for the Fine-tuner |
| 63 | 3ffa804b2519b56513cdfaab8f2b0afda7dd0b90 | b2ca5f8112e542f1c055f4dee5b28f43a8539f97 | Add the export script: merge adapter, convert to GGUF, quantize |
| 64 | 1c01ec5530ee186e1a236365003a03ef033e82d9 | 6666a919916a6538a6a7d8a01bb96e6fa56565c3 | Wire the local trainer into the Fine-tuner worker and config |
| 65 | 3662b7d04a706e1ad7aaf0f4946afd31d42756b2 | 71b0f56432547a7e8ba9c11cd2d6504bd449ecce | Document the own trainer build: memory fix, measurements, what waits for the GPU |
| 66 | 27891a3e75030174eead61306454b66a7c1b2a8e | 48f2e5302467e5f12ed5630347cfa9a8bd65c040 | Design the trainer sidecars: every part, the 12 GB method and the Fine-tuner targets |
| 67 | 7351a865ee4fe994ff101a1dc242e9568057a3c4 | 29b50c551a1c1132e17d4ded196f84e7a08134f2 | Add the Fine-tuner part picker and per-target trainer support |
| 68 | cdb45e99e8c038587ac9d849b0e0c0753e21f222 | 025e7da25d3f0e7a33d9b6bdb0dfdcd49e1804d3 | Document the trainer sidecars build and what waits for the owner |
| 69 | 302c75b2afde62cb4708c4344c4036222c1af0f2 | bddd263828b7c7d4e7ba7eb4d85f14cd1060aa07 | Download the three small trainer bases and wire the embed, rerank and 9B export routes |
| 70 | 4f9beae1fe6d59f5928b7b6593e28ac9adb22492 | 94c99faabe77c1f45ebc7e9fe5091d67abe6daf1 | Document the pass 53 bases on disk and export routes |
| 71 | e4a96a0fe275a63268f50b48b826c1e09f794c30 | 51b56aaf24f44f95b8559f291cfe8188f0ecce81 | Add the MTP head and vision projector trainers, the 9B lora option and the sharded merge plan |
| 72 | 1beb73154ed3e84a4b81419634d8f36ee303137d | efb6e35d2fcc74d89db841650a089931a0d26f36 | Document the pass 54 trainers, lora config and sharded merge plan |
| 73 | 24afbf6c91bff7bb54ab29d2e1df61355d5b2955 | eeae384b109259983965b9f670d2048bce9cc3d2 | Add the vision caption data path and expect all eight trainer parts to start |
| 74 | ddb7fae3126948848cb274fee1237c7b9ab1077b | 41ba5853a1fe6dc406bbfad330c2d0430e970ec3 | Document the pass 55 bases, Pillow install and vision data path |
| 75 | 6a26fa517a14bec5dea2fe7e843e4ac9480cc586 | 7cdefe40d73e693d005f478d6ee99a4c90a4c38a | Wire real export commands and tool paths for every trainer target |
| 76 | a78e269d1ccfe27e7625c1371e76964e75e1d1a8 | 5f66efc33ce5e4452c93d65bafec5b7aee27952e | Document the pass 56 conversion scripts and export commands |
| 77 | a42cf3e11c7d3bfba4b986b577ed3d6fd23c7ce6 | 658fbb34818556b6a7a3dbcc854b6c890bf42b63 | Auto-merge completed runs into one active model with snapshots, rollback and gated embedder switch |
| 78 | ea8c868f2449e52d379fca821ea9bfa6222d110f | 686fb3fca4d8c406329b43367714640735e136bb | Document the pass 57 auto-merge, snapshots and rollback flow |
| 79 | 5f40ba0302c88e60b978a45e461af50ebda96180 | c3454f203a3ebc13d09f542b0fbe45cf8c96ff78 | Add full-system benchmark runs for serving modes A to D |
| 80 | 65f3f07e7e9cc285db836eca9e29a9b8f323ef8b | ef8985bc86b6ff2276ee7c2c1d4923b7c30ed755 | Wire real re-embed and recall check commands into the embedder switch |
| 81 | f30c54d1fc2af6bee566e5e7c38037e1122d4662 | e6af9921ee39312da8252ce6af64832980c44126 | Document the embedder switch re-embed and recall commands |
| 82 | 4ba56ebc501f7062d1c1841dae6678927228644f | cfa6c6077b587e10f0aa51db0a8272b12c04f672 | Document the full-system benchmark for serving Modes A to D |
| 83 | 77d960f07521544a48025a519dccb1b4584406a8 | 76e729a6027ba5b1524e5069750e3338c8c84452 | Fix full-system router scoring, readiness and compare checks |
| 84 | deff4b39d3885ce115ec8d1306a50612a9bc69ce | f5ca1e8b9bc5913d21f5327bf8ea586c690b6e2d | Document full-system benchmark audit fixes in report 59 and vault notes |
| 85 | 4433e90e493a2947ff7aae0962f23d389a4680c7 | 115a1cee7dd1e2e71d392036ca3ba35c7d742604 | Audit the trainer and export stack and fix nine first-run defects |
| 86 | 9cca50f3026f11cf32fe98a71c746859367dd81b | b6911e20838b52062f4618a7ab3ef271c4e055ff | Audit auto-merge, snapshots, rollback and the embedder switch |
| 87 | db718b8f3a9c76d1b7f1d8d17450e8230e63dc55 | 27738bf7a2a2740e8896f9b587a18d80d2a75123 | Fix browser review defects on the Fine-tuner and Benchmarks tabs |
| 88 | cb050163c7e9be278ba7af716eefb7fc60e62956 | 198dfa266343d32ae6d3e6f4d940eb044036d0c7 | Document the browser review of the Fine-tuner and Benchmarks tabs |
| 89 | 510cee8ad8322db2abcf3301f1423aab991289d0 | 7f83d0ccd331bde25288b1bb53ce61c2592e61cb | Make the embedder switch row-safe, restart the memory service and rotate snapshots |
| 90 | a1a70f170e929ad66e72666ad637cf5df32883b5 | 6d6c58583f7f2da039ed9d92e6555e0ecc6ea5da | Keep the embedder warning visible for a pending switch |
| 91 | 4b16fa5ed7328f47066f991cba857ba0cd7f95e8 | 4ebc51639d1603b2b003fe93c1e6be9ca6642bf7 | Update the embedder warning to the pass 62 flow |
| 92 | c9ca78bd3bd5577317ada0b9f991be4b4dc97241 | 95b943a9a66caef20861a78eceb34bb321c74e9b | Record the pass 63 audit follow-ups |
| 93 | 48025ddfbc00bcb1f7789dcc269abb10372497e4 | 30617b51d3eb5406b2949d222b8e47b3ca90606e | Run the full no-model test sweep and update the stale graph tool list |
| 94 | f5d0814024679c3a2e418f378513439c97615d73 | 52587476a383d5b475a51b516dd644a4cf47cece | Close the four loose ends from the full test sweep |
| 95 | 92dd975dbebd805a9f6215a25d26eb9256bf70dd | efb0229b23de96692115b0391ef4d5726841b32f | Record the pass 65 commit in the sweep report, README and report 65 |
| 96 | f20f072cd7c9856925e6abe9c373fafda0c7d5d6 | 37a2a5cba6c813b93e4d6d093238af68c33121c3 | Add specialty dataset converters to trainer_data and pass 66 tests |
| 97 | 5028125b17067377736c5a21f2e8ec631c6553d0 | 1389cdbc12d4c696689c82aa965df8cb3dabd91f | Document the six specialty fine-tuning datasets and converters |
| 98 | 1687aaeedc1d920bc6cb58caf4c8db7490d4a63f | a85862e72e4aae97fc0208744ecee56d96512953 | Fix the backup date text in report 66 |
| 99 | 30baf33f41ef5b289f6af833556d94cf4c259bf1 | 2a6da0db9b1ef4b89d1bc3ac03d09eb2daac143a | Add front-door start and stop control to the 03 Models tab |
| 100 | 0da07e4ffebcaa5e1b89c77b1a1c0140a9baeb9b | 2c444078a942c27d735f588b77d20ea7f9a94b04 | Record the pass 67 commit hash in the front door report |
| 101 | 1cafd2cc120a5633ea3da02b8717bb577599e744 | 4ba9f9ec578cb8d02a28b3f96b28a4c780e66f43 | Fix the pass 67 audit findings in the front door control |
| 102 | f37b057a3508059408f8d12785716284ec4c4247 | f89752f5a076055a51b673deca6088450f736ba0 | Record the pass 67 audit follow-up commit hash in the report |
| 103 | ccfb9bf5fe0edab6972c7c608a28dd2c2ed05c87 | 4c6b9176b8d01c79c0a8cc33ddf06e0460260c51 | Add the Kill website button to the site header |
| 104 | aa477debe28e6207a030ad38ad28eea5bc8bae4b | f43a048b37b20468efea3f45bfff73f7f165517b | Record the pass 68 commit hash in the report and README |
| 105 | 7b5bf984d87de71a3e8a16a93a47a13e811043d4 | dc5229b85a7bac5fc9bd44e28b38d5f1b1509749 | Fix benchmark readiness for real llama-swap health and name each cause |
| 106 | a3e5b7bf4f58589f1668e71636d31ed36b84df5e | 1d9a88aeda28ef50878a20968cfb8feb83d83862 | Record the pass 69 commit hash in the report and README |
| 107 | 3eaa886e4f82138a3ab66510bacb0fe1ec6ac89b | 626534ca0b9bbd5102d6b591de6f89b7cb741113 | Fix Kill website slow closed-port probes, add kill log and real-process tests |
| 108 | a1c688fac1844e89e597268d09bc3fb8f79d501b | 9b20bb9840d83498206e605e1d8ad1f672e6584b | Record pass 70 commit hash in report and GamePlan README |
| 109 | 2c2489a8aeee8acc88b7794fbc4a5794ab313147 | 28f00e03d99c2661e042e466242fdb8bee8db6b0 | Add live progress bar to the 08 Benchmarks tab for every run kind |
| 110 | 07b89679ecabe98849a75813b4fe21e41a8fc73a | 8ab0355cbaa1d039a79046ff995b9a88d9424494 | Record pass 71 commit hash in report and GamePlan README |
| 111 | ba46561de59bd9539ba207e7c57de594a55b961b | e6a3cc271c5701bb23bff39d6785d1c0b5164c5c | Add public benchmark reference table, dataset fetch script and loaders |
| 112 | 3cfa91f6a7cee48d2aca4b631f7f43c5e484d2db | 46fd32606c875f2696190f49edb6ee4dabdb8e78 | Run public benchmarks through llama-swap in BenchmarkService |
| 113 | adc081c04941b58fb6a5eb691666d78e25d6422a | 4f89befcc47c502ca4f709448c6cb80997bc452e | Add Compare to published models graph and public benchmark runs to Benchmarks tab |
| 114 | b2d26a8e7f86ea4e9102130091157d75ab2c908d | cd075e2ede249dfa1ca9df70400d36e5df225f0b | Add pass 72 public benchmark report and vault notes |
| 115 | e7df6fc21973d89923d538545c7bcdfd8a3521ab | e0a472e44c56a91dfc65e7972ee71f75f9ed403a | Record pass 72 doc commit hash in report and GamePlan README |
| 116 | af0dbd1747fac696147f263d7587a23f473ec242 | 87376e24c364c75a09b938bce3c3cc1d808dd673 | Add Serving box with start/stop and a togglable API key for the front door |
| 117 | b40c659579f9e388a77be7d446746b4bfd67a83e | 1edc02566a5d0ab7efbef4f0ed72251916715e32 | Add pass 73 Serving box report and vault notes |
| 118 | 3e3a42796f0cc96b627ada1229b13a10568c95fc | 39124e2410a76f3ba0306483d573c3a644e726ee | Record pass 73 doc commit hash in report and GamePlan README |
| 119 | 625e29cb5eb56e22299f392561b10f5b2e7f0a3b | 29f19ddb351c203bb1a0b8da71d60998a0c1fe86 | Fix pass 73 audit gaps: key-aware harness helpers and key-change safety |
| 120 | e03a10bcd63b81d641c352e640023d9aae1b98cd | fc374fb497fdfdcd40f4d9e578f8b8d4777019b4 | Record pass 73 audit follow-up commit hash in report and README |
| 121 | fba1f67aa153a736ecbd83ceae8bcd3b5577bf3d | 0d8108552cfdc4a9c3b13329505be1d9c811e632 | Add full stack or model only choice to public benchmark runs |
| 122 | bc462157db1edc3915f675aa6b60f49149b11c3e | dfc65fc24c9c4c4712db83ad736b9964d34e7a5a | Add pass 74 report and vault notes for full stack public benchmarks |
| 123 | c2c7ac203c73cb6eb5a553bd351aba13675c7904 | b61c163fdad84f11ec7f3f8ac4b2fac0783fdded | Record pass 74 doc commit hash in report and GamePlan README |
| 124 | 4545588cbe27f2567a2595d967947b37fea09753 | 01710a56af65d20baa266dec67c030f1b8be9c04 | Load every mode part before a full stack public benchmark run |
| 125 | f6c48074ef3e5bd36a2d22dfda70aea51cc536e4 | 554e182d62e37f42ec37a89f3e6d22e0970c9a62 | Update pass 74 docs for the mode part warm-up audit fix |
| 126 | 672bb96ba450cceb725b5ec45e5b6be3b7e30fe5 | c2e90426eba1ee35f95eb40337d921b3305d8d69 | Record pass 74 doc update hash in report and GamePlan README |
| 127 | 73e0c8a9ab89d376a1828a6e40872b3c6b66c6cb | 58499d0fca6e9728cace00acc4b70266e255ee36 | Pass 75: public benchmark All chart, progress bar and all-four-modes sweep |
| 128 | 3ca2a2fc361b003f24f5961b08bc83e997d84fbd | 4b2c1c391b179849d4c21995d6b33601b3af49b4 | Record pass 75 commit hash in report and GamePlan README |
| 129 | 4d7ce1201d29313c08532c70397af8f256fa880b | 5bc136409aaa34cd9f5db4c317851b942668447c | Pass 76: fine-tuner honesty audit and fix |
| 130 | fb681efdd71b466367061ef70b794b2aadb5675e | 96328c2cbb5d1d122237de59b6bd69a6a1ba57be | Pass 77: diagnostic runner, suite registry and S3 tools scorer |
| 131 | 5baeadd98b30c9fadbf98557fd7abc4d44c0ac28 | edfe6b89c43a7529d6a207af2222e5a334b022f7 | Pass 77: diagnostic routes and Benchmarks card H |
| 132 | 5080f6623d465551c84e7f5509c37fb3a959047f | 2e3bf94814f53c31eab3cd76a3238e2da2a77db9 | Pass 77: fix diagnostic progress call and mode list guard |
| 133 | 043dc377bd166f09892b18c59fdf8ef23c9f76de | 6f60b904c9510df09101f98f5afbb789dbe9d2f8 | Pass 77: suite S3 tests, report and vault |
| 134 | d46d4fea128c07bec54728a632e59240fe097f92 | bb80922561a45121bd60f0ccb26f408ee86d864b | Remove leaked SuperGPQA rows from s1k and strengthen the benchmark guard |
| 135 | 0678588bf2c7bc4d88e511f40d7899f2899825d7 | 2dc2e334ae3876e8bf172d288cfdc37934c0d585 | Guard website datasets and fix tiny triple and near-duplicate held-out splits |
| 136 | 41a30adc8cccf38bf54619b22fecc23a3523e146 | 4e6899c60273dbc11829fafc9649acecb28ebc23 | Fix auto-merge rollback, rotation cap, snapshot failure and merged base pointer |
| 137 | 18b26dfd64063eace1e6b44d049401b2c05ce94b | cc77e32e4c5ab96cea4529d8368372b85922f736 | Validate held-out records, tie comparisons to their run and label resumed runs |
| 138 | 73464edefb28757018ae6824208707f87eeb614a | f56e291fe93f7a9b662ab8d36f8e4b432ae87cae | Label remaining estimates, correct page notes and defaults on the Fine-tuner |
| 139 | 44a5ea8292334e0d1625450e0df61cf19c89c6e3 | f6f825908fa6f6913c07a581323f6fab7ae2e236 | Pass 79: diagnostic suite S2 coding that runs |
| 140 | 4f93b41959352af61974267ad3f30bae42b9575e | 784945c1329af01c6ad43279bc1c60ca299d1292 | Pass 79: S2 coding tests with real temp-folder runs |
| 141 | 8d8b145c33f7be586e8d4742e185ed0b24ac20e8 | da919504f7c97e5a7109465955f58f659b2f7a30 | Correct the fine-tuner honesty claims in report 76, README and vault notes |
| 142 | 2db10f67e6bd6943c99abc091597c33d04986097 | 2d453b47e4a8c63d557559e7d9804ff6b6ca8ee4 | Add pass 80 checks for the fine-tuner outsider audit fixes |
| 143 | 056605dd50ceb9a54a7108dfac2c6762b7ead659 | 30d1629b69be7c5b729b48d9deead28d32a10df1 | Record pass 80 final counts and commit list in report 80 and the vault |
| 144 | e65c40b0d4b7f46bdbfc1907c0eca200e4d87740 | 5f8103928f4197310a3291dd7b7b8e07cdfabd8f | Pass 79: diagnostic card H S2 notes and default suite |
| 145 | 962e591b1e06b39abad38a1ffcd8dcf65c042269 | 117657a724b5d67b09d7c0cddcd2a3423126a6ba | Pass 79: S2 report and README note |
| 146 | 5c5c86fb7ccead4a3dd80f6250d71b72f2c40ad3 | 6f248cc4802b4952f7232071ca418fe86709f187 | Pass 82 step 0: commit pass 80 website/app.js evHeldBlock rename |
| 147 | b1c01d9de633bdaa8a214af1838a7496e59a7a87 | d2c924e5060c200c52612707be47ea7ebaa19de1 | Pass 82: diagnostic suite S1 memory items, scorer and multi-turn runner |
| 148 | 42b560863c8aaa33d580b6551af9f4eb923f5472 | ec02834ccfa1ce8e54cc2f908fc33af4ec026340 | Pass 82: S1 memory tests with fake models through the real runner |
| 149 | e6799112d235edba89f20ef44c920e0ab0b32952 | 0d010879c736a62d2f7216df36f759a3ef341e22 | Pass 82: diagnostic card H S1 memory notes |
| 150 | cc5f7e31b3b2879336af63e936e0a4e5ecadf79a | e703a5347e8cd165fbcfe0ea8e809ceb33a139af | Pass 82: S1 memory report, README and vault note |
| 151 | 1c0b1d626ec835f49b53b2b5638d55e5ac9ca0a0 | 8de98db7ca0986964f4d433caa1c600daded9970 | Pass 83 step 0: commit pass 81b/81c doc wording fixes (report 80 commit hash and step-time text, audit 81 line refs) |
| 152 | e0b38bba5f2ea3a57cd2677bed23182c8b2fc123 | 04dd0b3f583f6692c5d871d966a689156aa2d38b | Pass 83: S4 reasoning registry, generators, exact scorer and runner wiring |
| 153 | 819de2873b9115098563c631a7f18bb67f1b6c12 | ad1c97687fee53e21b5557919f3b47a2b5acb596 | Pass 83: diagnostic card H S4 reasoning notes |
| 154 | e14d84f89fd7af03988a6f1550ecc08e4fe3f619 | befa668e32d3326af11baafef1ab43c12b4ff557 | Pass 83: S4 reasoning fake-run and guard tests |
| 155 | ed8bf123334ff1ef2bc6bfe38ddc10c08de951f4 | cc20e4491f39f5021d295401ef7902c3ee0f5db8 | Pass 83: S4 reasoning report, README and vault note |
| 156 | 23f3b4285117528cdb893e74339a19885ff245a6 | 2d3d3274298bf503487fe2cd8bf6dc3af7efdd70 | Pass 84 step 0: allow same-day backup to rotate the oldest slot |
| 157 | 758830a2879b047776685b7a1855c79144eb05d1 | 591bcf22269939d85bf5fe4140f5fa0272b73629 | Pass 84: S5 instruction edge cases registry, generators, rule scorer and runner wiring |
| 158 | 77000d130ae9960e9a04db6106ce319873fc3631 | 75c7baa3c3bdbef00bfefc1acca2a6ab524dbc27 | Pass 84: diagnostic card H S5 instruction notes |
| 159 | bbe21af595de950db217a3a24feb3f6150e47ba8 | b2338362516a7e8eccb0a1cfcf67cbc857e6ce45 | Pass 84: S5 instruction fake-run and guard tests |
| 160 | ca44fdbbb6bda348c81be048c72002eb865f7182 | 77b48690d16b0593c0300be782ee2a7d132d3741 | Pass 84: S5 instruction edge cases report, README and vault note |
| 161 | 09f216f69db05f56d16c44e564226e19954f5b80 | 0458e6485bb1bfad2fb205c066e7df4e30f0670b | Pass 85: S6 sub-agent delegation registry, generators, call-graph scorer and runner wiring |
| 162 | f619de1c938fcfdc17685d493e7461e85fcf458b | d26e67e7aa820b754791de98cb646e0b5c0d89e6 | Pass 85: diagnostic card H S6 sub-agent notes |
| 163 | ac398b13c299a4f3b66cb6040d1eb10ff45200f7 | 8320dadcfdc6fc4d34546d47debe981e9f5e5cae | Pass 85: S6 sub-agent fake-run and guard tests |
| 164 | 36dd186922ddf5d41f95729c130c96969f6d45f5 | eb13aba2675adf9df7fc35ec79a8b7644224aaba | Pass 85: S6 sub-agent delegation report, README and vault note |
| 165 | 29b0c81c73302b82a5dbcf8a03444b0766821e03 | 99b6e184afbbc6d0b0809c8301bcb751041aa304 | Pass 86: S7 long context suite with real tokenizer counts and scorer |
| 166 | 89a4ec145a897c6ef4d686ac9fea822707861a51 | b3bdff734b232ecbd1b835e11d537119321013ed | Pass 86: diagnostic card H S7 long context notes |
| 167 | 95cc53805630561f04b79d9b414f937cd716aa25 | 3036ac32fde68a74efb673506cc3315db271faa3 | Pass 86: S7 long context fake-run and guard tests |
| 168 | 6245cec63afd996199806156f76a4a6919636601 | 1eb5ceb7569cb679a7db5ec23b4712c3ddc1a474 | Pass 86: S7 long context report, README and vault note |
| 169 | 79fd1159e3e6582cc727229e52da8d6164199aeb | 53ad9c5bb1c7fcd1ce400e3728c7fc5b565bba06 | Pass 87: S8 honesty suite with deterministic rule scorer |
| 170 | 040ed3e960bd65f7ed2978f4fefa328b9e80adfa | 937f56c5cdf071d22f0b00d401b4819a5e7da328 | Pass 87: diagnostic card H S8 honesty notes and rates |
| 171 | 9c226e1ae16ca15037527c911d772f26fd68dcc2 | 7bd8c3e7f2d9dc00a952f16fad2cc4080c6e138e | Pass 87: S8 honesty fake-run and guard tests |
| 172 | af08061408f11e92ae9ba9639d5e1aea7d5e35ae | 73cc307763b058c9add13b5e180fc3fcb3ffdefc | Pass 87: S8 honesty report, README and vault note |
| 173 | 963aaedf82fc88cde1519957208545c0df6a1485 | 5de666dd403699713b6ecac52a693790d0e8a36d | Add optional judge layer to diagnostic benchmarks |
| 174 | 1ec0518e6dee03d5e1c152735aa7e9194e67eb0f | 5d7fdcccc9b17a3d1f203aeeaf1c7c8b0554ee41 | Show judge scores and gap callout on card H |
| 175 | 32409f18d5aea8f1e869ba6c7df163c95549a01c | 5e892d1c32d8793df807422f66eea601b8cab34a | Add pb88 judge checks and guard checks |
| 176 | b2d677ed59fd5cb1e55bb0c702b149a0d1f20e2b | 5cbad7a51f50c4e3519c8c8ae35394b36f8a0e77 | Document the optional judge layer |
| 177 | 9ab9bb5548de3a001c9155996e94639794a58d24 | bbff188d6411033b76d7b49ce50a5ebb30ce71d2 | Add pass 90 closing audit of diagnostic integrity and docs |
| 178 | a14d28df448e79d5650fbbf3d9120e154715d785 | e7a7f8dff074bb00a48ac2debc0a0dd9e8bb15ee | Carry card H subscores through the diagnostic summary |
| 179 | b6d2b45a720dfe66459224e5f8dbf15e7e28575b | 359997e8f9fead98a5f86e104a69a83c3fab5ecc | Label public quality bars as published base-model values |
| 180 | 44412fd2d34754d71887a5e368f6427bc6bb20bb | f70ea2cea3c80330727e5512967f5f580fb978ae | Add pass 89 closing audit of diagnostic benchmarks |
| 181 | a86bd2db67d1ea595ec6fd3c194a10c7172d9bc5 | 0194f51d4f4d1b275be300d2fee1669754c0054e | Replace the personal name with MrBubba in report 90 |
| 182 | e959cf14934400d4b81384ff24aa702bf2337654 | 3b14b2a940f26304254c220a4cead366b9fb2291 | Qualify judge lines and bring benchmark notes through pass 90 |
| 183 | 9f52da3dd7b1de7e5c2a80d3efbbd5673a1eaf80 | 31f1284ebdf0ce0d3e603627468114a3626c1580 | Add pass 91 integrity fix report and loop row |
| 184 | 5aa2b6d7d0bf2791dc9fc90ef8c672aa0a794ede | 5bf276523eb7317898a4b008baae0cdb3976aeb5 | Fix audit F1 to F6 and F13 in diagnostic benchmarks |
| 185 | f38530caf0bfdc8626d8c9a232d81bc035252918 | eb53f670bad89942849d95cd3d1dcd212f101ce4 | Report pass 92 code fixes and re-point shifted audit refs |
| 186 | be53f50fe51df9f4271d49bef17efd4f5c766e89 | 34b128033345fe818d4f6195f9c50911e2117f44 | Record pass 92 fixes, new checks and resume proof in the Benchmarks note |
| 187 | f965b15717801e380844bc4915ac47a96c0579ca | 2e42c0448d98d933bf1395f5cb10e1d683cf7d5f | Fix audit F7 to F12 in diagnostic benchmarks |
| 188 | c21d686f34dff220715fd359d8be37380bdf6f6c | b66befd7d530bde15ff62341b223ab1cc51251ab | Report pass 93 code fixes and re-point shifted audit refs |
| 189 | 1382f079b19eac2e22266ac68e709c7f5082071d | 1fba00a201711fb0ef0c754be7052c0216bcdb85 | Record pass 93 fixes, new checks and judge skip rule in the Benchmarks note |

## 8. Checks in this session

- `python -B scripts/finetune_bench_test.py`: first run right after the rewrite: FAIL (393/397). Four older fine-tuner checks failed because one dry-run worker stopped at step 16 while `scripts/phase2_vault_check.py` and the history scan ran at the same time (details: step 16, percent 40.0, sessions paused, stopped, stopped; the export refusal followed from the stopped run). On the idle PC the rerun passed: PASS (397/397); all `pb91_*`, `pb92_*` and `pb93_*` checks are True. Logs: `logs\pass93b-finetune-bench-test-fail1.txt`, `logs\pass93b-finetune-bench-test-run2.txt`, `logs\finetune-bench-test.txt`.
- `python -B scripts/phase2_vault_check.py`: PASS; 47 vault notes, 353 public files scanned, 1,782 log refs checked (0 missing), 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits, 0 control character hits. Logs: `logs\pass93b-vault-check.txt` and `logs\phase2-vault-check.json`.
- `git status --short`: clean after the record commits (no untracked or changed files).
