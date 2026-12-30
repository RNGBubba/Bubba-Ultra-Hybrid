# Release Process and Gate

Status: written 2026-12-29 for vault batch 2. Level: Maintainer. Path: P4.
Folder: `80 Work on the project\Releases and publishing\`.

The **release gate** is the set of checks that must pass before the project goes out to other
people. A **blocker** is a problem that stops the release until it is fixed. The gate gives MrBubba
one clear "go or no go" answer. Nothing is pushed, uploaded or published without MrBubba's decide.

## Current state (2026-12-30)

- Phases 0 to 9 are complete. The release pack is written:
  `GamePlan\RELEASE-NOTES-2026-12-30.md`, `GamePlan\HF-UPLOAD-2026-12-30.md`,
  `GamePlan\HF-MODEL-CARD.md` and `GamePlan\RELEASE-DAY-CHECKLIST.md`.
- The fresh-clone first-start proof passed (pass 142k). Clean-copy dry runs ran in passes 126, 128
  and 130. Release gates and their fixes ran through pass 142u. The release gate audits are the
  `GamePlan\Audit-release-gate-*.md` files.
- Six release gates passed. Phase 10 publishing started on 2026-12-30: the public GitHub repo
  `RNGBubba/Bubba-Ultra-Hybrid` holds `main` with full history (published at `65c9de9`, then the
  model card URL fix `d286aeb`, then the docs sync commit), with 54 real Git LFS DLLs. The README
  and download scripts match the committed local files byte for byte.
- The repo is public at `https://github.com/RNGBubba/Bubba-Ultra-Hybrid`. The model card on the
  four Hugging Face repos carries that URL and no `<repo-url>` placeholder. The two licence
  confirmations and the revenue cap are still open for MrBubba.

## The gate sequence

The order in `GamePlan\RELEASE-DAY-CHECKLIST.md` is the shortest path from a clean local repo to a
public release:

| # | Step | What to run or check | Who decides |
| ---: | --- | --- | --- |
| 1 | Backup | `python -B scripts/backup.py --label "pre-release-2026-12-30"` prints `RESULT: PASS`. | MrBubba confirms the rotated slot is safe. |
| 2 | Licence and policy decisions | Read `MODEL-LICENCES.md`, `README.md` section 6 and `LICENSES\NVIDIA-CUDA-EULA-NOTE.md`. | Revenue cap, attribution wording, the stray 9th GGUF, whether historical GamePlan reports ship, the public card wording, and the Hugging Face repo name. |
| 3 | Final gate | `git status --short` empty; `python -B scripts/phase2_vault_check.py` prints `RESULT: PASS`; `python -B scripts/banned_names_scan_test.py` passes; `python -B scripts/notices_test.py` passes; `git lfs ls-files | wc -l` prints `54`. | MrBubba signs off that no secret or owner file is staged. |
| 4 | Hugging Face upload | Done 2026-12-30: the 8 GGUF files sit in four public repos named by what each holds (`MrBubbaJ/Bubba-4B`, `MrBubbaJ/Bubba-9B`, `MrBubbaJ/Bubba-Drafters`, `MrBubbaJ/Bubba-Memory`), each with the model card and licence files. File table: `GamePlan/hf-upload-result.md`. | MrBubba confirms the four repo names, visibility and the token rule (never paste a token into a repo file). |
| 5 | Update download links | Done 2026-12-30: `download-bubba.cmd` and `download-bubba.sh` point at the four public repos; `START.md`, `MODEL-LICENCES.md`, the release-pack docs and the vault notes name the same repos; both dry runs and `python -B scripts/test_download_scripts.py` pass, and the commit is made as MrBubba. | MrBubba approves the new URLs and wording. |
| 6 | Publish to GitHub | Done 2026-12-30: public repo `RNGBubba/Bubba-Ultra-Hybrid`, `main` pushed with history (published at `65c9de9`, card URL fix `d286aeb`, docs sync commit on top), 54 real LFS DLLs, README and download scripts verified byte for byte. | MrBubba confirmed the repo name, visibility and credentials. |
| 7 | Announcement post | Paste the short release text from `RELEASE-NOTES-2026-12-30.md`. | MrBubba chooses the channel and approves the wording. |

## Gate checklist status at this writing

| Gate item | Status |
| --- | --- |
| Backup before edits | Pass |
| Vault check (`scripts\phase2_vault_check.py`) | Pass at the current vault state (see the check log) |
| Banned names scan (`scripts\banned_names_scan_test.py`) | Pass |
| No hard-coded PC paths (`scripts\no_hardcoded_pc_test.py`) | Pass |
| Doc truth checks (`scripts\doc_truth_checks.py`) | Pass |
| Notices test (`scripts\notices_test.py`) | Pass |
| Launcher proof (`scripts\launcher_check.py`) | Pass |
| Fresh clone first start (pass 142k) | Pass |
| Test battery runner (`scripts\run_test_battery.py`) | Writes real counts for the docs |
| 54 LFS DLLs | Present in the local clone |
| Public release pushed | Done 2026-12-30: `https://github.com/RNGBubba/Bubba-Ultra-Hybrid` (published at `65c9de9`, card URL fix `d286aeb`, docs sync commit on top; public, `main`). |

## What the gate checks, in plain words

- **Vault check:** WikiLinks resolve, log references exist, no forbidden names, no drive-letter
  restrictions, no control characters, and the summary notes keep the right pass wording. See
  [[Script Catalog - Tests, QA and Proofs]] and [[Words List]].
- **Banned names scan:** tracked text, file names and folder names hold no banned product name, no
  machine name and no private owner first name. Three licence notice lines are allowlisted because
  a copyright notice must name its party.
- **Notices test:** every component in `THIRD-PARTY-NOTICES.md` has its licence text on disk and
  every shipped binary folder has a licence file.
- **Doc truth checks:** test counts in docs match the real counts, the Server and Ports table
  matches code, and report line references stay inside their files.
- **Clean clone:** a fresh clone with Git LFS has the 54 real DLLs; a clone without Git LFS is
  refused with a plain message. See [[Clean Clone, Git LFS and History Hygiene]].

## Gate flow

```
code and docs at HEAD
        |
        v
git status clean? --> no --> stop
        |
        v
light checks: vault, banned names, no hard-coded paths, doc truth, notices, launcher
        |
        v
test battery (scripts\run_test_battery.py) writes real counts
        |
        v
clean clone with Git LFS + first start on copy ports (no GPU)
        |
        v
public-set check: only public files, no secrets, no local data, licences present
        |
        v
release pack: notes, HF upload list, model card, checklist
        |
        v
MrBubba decides: publish to GitHub and Hugging Face
```

## Never push without MrBubba

A release is a one-way step. Do not push, upload, create a remote repository or publish a model
unless MrBubba asks. Do not put a token or a private path in a file. Keep local-only folders out:
`private\`, `BaseResearch\`, `backups\`, `logs\`, `tmp\`, `models\`, `training\`, `website\data\`
and the other folders in `START.md` "What is not included". See
[[Release Notes, HF Upload and Public Set]].

## Links

- [[Release Notes, HF Upload and Public Set]]
- [[Clean Clone, Git LFS and History Hygiene]]
- [[Vault Rules - HARD]]
- [[Decision - Paths and Setup]]
- [[Paths and Portability]]
- [[Script Catalog - Tests, QA and Proofs]]
- [[QoL and Release Log]]
- [[Version and Pass Map]]
- [[Index]]
