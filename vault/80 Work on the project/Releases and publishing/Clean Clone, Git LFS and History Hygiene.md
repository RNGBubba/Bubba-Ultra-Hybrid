# Clean Clone, Git LFS and History Hygiene

Status: written 2026-12-29 for vault batch 2. Level: Maintainer. Path: P4.
Folder: `80 Work on the project\Releases and publishing\`.

A **clean clone** is a fresh copy made with `git clone` into an empty folder. **Git LFS** (Large
File Storage) is a Git add-on that keeps big files outside the normal Git store and swaps them in
on your disk after clone. Here 54 DLL files travel through Git LFS. **History hygiene** means the
Git history holds no private name, no machine name and no personal path. The public repo is
`https://github.com/RNGBubba/Bubba-Ultra-Hybrid` (pushed 2026-12-30).

## The pointer problem

A GitHub-style ZIP download does not run Git LFS. It gives small text **pointer files** in place
of the DLLs. The program then cannot start. The fix is:

```
git lfs install
git clone https://github.com/RNGBubba/Bubba-Ultra-Hybrid bubba
cd bubba
git lfs ls-files | wc -l
```

The last command must print `54` (33 DLLs under `tools\llama.cpp\b13435\` and 21 under
`tools\freedive\vendor\`). Check the biggest file:
`tools\llama.cpp\b13435\cublasLt64_13.dll` must be 499,102,832 bytes. The rule in `.gitattributes`
is `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`.

If you cannot use Git LFS, download the llama.cpp b13435 and llama-swap v284 release archives from
the links in `START.md` section 3 and check their sizes and SHA-256 values. The 33 llama.cpp DLLs
are required to start. The 21 FreeDive vendor DLLs are needed only while the optional FreeDive
switch is on.

## Clean-clone checks

A clean clone test copies the tracked tree only, then runs the no-GPU start on copy ports
(`BUBBA_PORT_BASE`, for example 18080). The checks are:

- `git status --short` is empty before the run.
- The clone has no `logs\`, `backups\`, `private\`, `BaseResearch\`, `website\data\`, `models\` or
  `training\` folder.
- First start works with no file edit: it writes `config\paths.json` and creates the folders, and
  the config generator runs once before the first start.
- The generator prints `config is valid: 7 model(s), 0 peer(s)`.
- The stack starts on the copy ports and answers health checks. No model is loaded and no GPU work
  runs. A missing model file only blocks the modes that need it.
- `python -B scripts\phase2_vault_check.py` prints `RESULT: PASS`.
- `python -B scripts\banned_names_scan_test.py`, `python -B scripts\notices_test.py` and
  `python -B scripts\no_hardcoded_pc_test.py` pass.
- Stop closes every copy port and prints the real copy ports.

Pass 142k proved the fresh clone first start. Passes 126, 128 and 130 ran clean-copy dry runs.
The reports are `GamePlan\142k-fresh-clone.md`, `GamePlan\142v-startup-fixes.md` and the
`GamePlan\142*-release-*` / gate reports.

## History hygiene tools

| Script | What it checks |
| --- | --- |
| `scripts\history_name_check.py` | Every object in the git object store: all commits, tags, trees and blobs, every path in every reachable tree, every ref name, and a pickaxe search with text conversion. Counts only are printed. Exit code 0 only when every count is zero. |
| `scripts\banned_names_scan_test.py` | Every tracked text file, every tracked file name and folder name. It checks banned product names, the PC machine name and the private owner first name (by word hash, never written in plain text). Three licence notice lines are allowlisted by exact line hash. |
| `scripts\no_hardcoded_pc_test.py` | The public tree holds no drive-block rule and no owner-private folder name. Shipped configs use `{python}` and relative paths. A fresh install on a fake root blocks nothing outside the private list. |
| `scripts\notices_test.py` | Every notice entry has its licence file on disk. |

The private first name is built from character codes inside those scripts, so the public files
never carry it. The machine name is built from short pieces at run time. Never add the private name
to a note, a report or a commit message. A past history rewrite (pass 93b, pass 136) removed old
private names and machine names from history. Do not rewrite published history after release.

## Example clone verification sequence

```
git lfs install
git clone https://github.com/RNGBubba/Bubba-Ultra-Hybrid bubba-check
cd bubba-check
git status --short                       # empty
git lfs ls-files | wc -l                 # 54
python -B scripts\phase2_vault_check.py  # RESULT: PASS
python -B scripts\banned_names_scan_test.py
python -B scripts\no_hardcoded_pc_test.py
python -B scripts\notices_test.py
BUBBA_PORT_BASE=38080 python -B scripts\start_bubba.py --no-browser
python -B scripts\stop_bubba.py
```

On Windows `cmd.exe` set the variable with `set BUBBA_PORT_BASE=38080` first. On copy ports the
website moves to 38089 and llama-swap to 38080. Stop closes all 11 ports.

## Checklist

| Item | Must be true |
| --- | --- |
| Git LFS installed before clone | 54 real DLLs, 0 pointer files |
| Largest DLL size | 499,102,832 bytes |
| Vault check | PASS |
| Banned names scan | PASS, 0 hits |
| History name check | Exit 0, every count zero |
| No hard-coded PC paths | PASS |
| Notices test | PASS |
| Clean clone start and stop | Exit 0, all copy ports closed |
| Models download dry run | PASS on both scripts |

## Links

- [[Release Process and Gate]]
- [[Release Notes, HF Upload and Public Set]]
- [[First Start Walkthrough]]
- [[Launchers and Start Stop Flow]]
- [[Paths and Portability]]
- [[Licences in Plain Words]]
- [[Script Catalog - Tests, QA and Proofs]]
- [[Index]]
