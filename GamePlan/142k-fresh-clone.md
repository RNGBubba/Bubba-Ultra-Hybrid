# Pass 142k-fresh-clone: fresh clone first start proof

Note: the temporary `AI` start names were removed before release; this report uses the final `Start-Bubba.cmd` and `Start-Bubba.sh` names.

Date: 2026-12-29. Repo: `the project root`, branch `main`, start HEAD `0ee0cdc`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142k proves that a stranger can take a fresh clone of the repo and start it. `git clone --no-hardlinks` into a new folder on the project drive gave a clean `git status` and no models, logs, data, `config/setup.json`, `private/`, `BaseResearch/`, `tmp/`, `jspace/`, `memory/*.db` or `graph/*.db`. Running `Start-Bubba.cmd --first-start` in the clone asked the plain questions, created every writable folder inside the chosen folder inside the clone, wrote the config files with no hand edit, and started all six services on the default ports. `Stop-Bubba.cmd` closed every port, the second start asked no questions and brought all six ports back to 200. In a real headless browser the site opened on the Home overview, the Chat tab opened as `01 Chat`, a theme switch loaded, all seven Settings pages opened, and there were 0 console, page or script errors. The clone was deleted and the real stack was started again; all six real ports answer 200, and the owner's real `config/setup.json` was not touched. No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142k-fresh-clone"` printed `RESULT: PASS`. Log: `logs/backup-20261229-050005.txt`; backup `backups/slot1/2026-12-29`; size 607 files / 30,832,848 bytes; backups total after = 254,712,173 bytes.

## Fresh clone proof (baseline and after the fix)

Clone command: `git clone --no-hardlinks the project root <local clone folder>`, on one local drive only. A clone with `git-lfs 3.8.0` on PATH fetched the 54 LFS DLLs (821.74 MiB) and checked out real files; `Start-Bubba.cmd` found every tool file present. Clone 1 (HEAD `0ee0cdc`) proved the first-start flow and exposed the requirements-install failure below. Clone 2 (HEAD with the pass 142k fix) reran the same first-start path and confirmed the fixed wording and the plain message. Evidence logs: `logs/142k-fresh-clone-first-start.txt`, `logs/142k-fresh-clone-second-start.txt`, `logs/142k-fresh-clone-stop.txt`.

### Every question a beginner sees (final wording after the fix)

1. Folder: `Where should BubbaAI keep its model and data folders? Enter = <local clone folder>\model: `
   - Answer in the test: `<local clone folder>\bubba-data` (the default `model` is also inside the clone and is gitignored).
   - No personal name or owner path appears. The default is the clone path and `model`.
2. Requirements check output, then: `Do you want to download and install the missing requirements now (the optional Python packages for the Fine-tuner and benchmarks), or leave them for you to install later? (y = install now, n = leave to me) [Y/n] `
   - Answer: `y`. On this PC (Python 3.15.2) the automatic install still cannot finish because CUDA torch 2.11.0+cu128 has wheels for Python 3.10 to 3.14 only. Before the fix this printed a raw `ERROR: Could not find a version ...` and `No matching distribution found`; after the fix it prints: `The automatic requirement install did not finish. These packages are optional: they are only for the Fine-tuner and public benchmarks, and BubbaAI chat and the local services work without them. They are pinned for Python 3.12 to 3.14 and need internet access. The full pip output is in the setup log under logs.` and `  This PC has Python 3.15.2. To install them later, use Python 3.12 to 3.14 and run: python -m pip install -r requirements.txt`.
   - Wording flag: the word "requirements" can make a beginner think the app cannot run without these optional packages. The fix now names them as optional and for the Fine-tuner and benchmarks.
3. Models: `Download the BubbaAI model files (about 12.71 GB) into <local clone folder>\bubba-data\models now using the download script? [Y/n] `
   - Answer: `n`. Then: `Model download skipped. Run download-bubba.cmd or download-bubba.sh later, then Start again.`
   - Wording flag: the default is yes, so Enter starts a 12.71 GB download; the original wording did not name the size beside the question. The fix adds `(about 12.71 GB)`.
4. Fine-tuner: `Will you use the Fine-tuner with real training? It needs Hugging Face base files and a datasets folder. Choose n if you only want to chat. [y/N] `
   - Answer: `n`. Wording flag: "Fine-tuner" and "Hugging Face base files" are jargon for a beginner; default no keeps a chat-only user safe, and the fix adds `Choose n if you only want to chat.`
5. Ports: `Port check OK: the BubbaAI port set is free.` (no question when free). On a busy port the wording is `Close that program, then press Enter to check the ports again. Type q to quit: ` (not shown because all default ports were free; covered by `first_start_test.py` 25/25).
6. Config write: `Setup will update these config files: paths.json, drafter.json, ornith.json, memory.json, jspace.json, graph.json, website.json, freedive.json, finetune.json` then `A copy of each existing config file is kept first in the chosen folder under backups.` then `Write these answers into the config files? [Y/n] `.
   - Answer: `y`. Wording flag: naming nine config files is technical; the preceding lines explain the backup and the step is automatic, so no manual edit is needed.
   - End lines: `Setup complete. Config saved in <local clone folder>/config/paths.json.` and `Starting BubbaAI now...`, then `[ok]` for memory 8084, jspace 8087, graph 8088, website 8089, freedive 8090 and llama-swap 8080.

Personal wording: none of the questions names a person, an owner folder, a personal drive or a machine name. The only path shown is the clone's own path and the chosen folder inside it. No step needed a manual edit of a file: the wizard created all folders, wrote all configs, and saved `config/setup.json`. Before this pass `README.md:29` and `START.md:100` still implied a hand edit for a fresh clone; both now say no file edit is needed for a fresh clone.

After first start the clone's own config files show as modified and the chosen custom folder `bubba-data/` shows as untracked in `git status` (the default `model/` folder is gitignored). This is expected workspace data inside the clone and does not touch the owner repo.

## What changed (smallest fix)

1. `scripts/first_start.py:743`: clearer requirements question with the optional purpose kept inside the existing prompt text. `scripts/first_start.py:383` keeps pip's raw tail out of the normal console on failure (the log keeps the full output). `scripts/first_start.py:767`, `scripts/first_start.py:768` and `scripts/first_start.py:772` print the plain optional-packages note, the Python 3.12 to 3.14 requirement and the pip command. `scripts/first_start.py:808` adds the model size to the download question. `scripts/first_start.py:835` adds the chat-only hint to the Fine-tuner question. Main wizard entry stays `run_setup` (`scripts/first_start.py:756`); `run_if_needed` (`scripts/first_start.py:1065`) still skips all questions when setup is done; `install_requirements` (`scripts/first_start.py:377`) still runs pip with `--target <chosen>/python-packages`.
2. `README.md:28` now calls the packages optional and for the Fine-tuner and benchmarks; `README.md:29` says first start needs no file edit for a fresh clone. `START.md:100` says no file edit is needed for a fresh clone; `START.md:112` explains the optional packages, the Python 3.12 to 3.14 wheel and the plain message. README stays 77 lines.
3. Vault updated in the same pass: `vault/00 Start here/Fresh Project - Stack.md`, `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md`, `vault/00 Start here/Python Requirements.md` and `vault/10 Model/Get the Models With One Script.md` each have a Pass 142k section.
4. New live browser check `scripts/qa_142k_fresh_clone_browser.py` (11 checks) writes `logs/pass142k-fresh-clone-browser.json` and screenshots in `logs/qa/142k/`.

## Live browser checks (11/11 PASS)

Run against the clone site at `http://127.0.0.1:8089` in headless Brave (Chromium) at 1366x768; no model load and no GPU work. The screenshots `logs/qa/142k/01-chat.png` and `logs/qa/142k/02-settings.png` were viewed and show the dark theme, the top bar, the Chat tab and the Settings tab.

| Check | Result | What was observed |
| --- | --- | --- |
| `six_ports_answer_200` | PASS | 8080, 8084, 8087, 8088, 8089 and 8090 each answered `/health` with HTTP 200 (8080 plain `OK`). |
| `page_ready` | PASS | The page loaded with the top bar and tabs. |
| `site_opens_on_overview_home` | PASS | Site opens on the Home overview; the Chat tab is present and one click away. See the tab note below. |
| `default_theme_loaded` | PASS | Server-rendered active theme and theme stylesheet link are present. |
| `chat_tab_opens` | PASS | Clicking `01 Chat` selects the tab and shows the Chat panel. |
| `theme_switch_loads` | PASS | System, Light and Dark switch the resolved theme and the body colour changes (dark vs light differ). |
| `settings_tab_opens` | PASS | `05 Settings` selects and shows the Settings panel. |
| `built_in_themes_listed` | PASS | The Appearance theme list has at least 6 built-in themes. |
| `all_settings_pages_open` | PASS | `page-services`, `page-modes`, `page-models`, `page-graph`, `page-folders`, `page-finetune` and `page-benchmarks` all expand and have height. The check sets each section's `open` flag; it does not click each row. |
| `settings_cards_loaded` | PASS | Usage, Appearance and Summary cards load, and the settings sections render. |
| `no_console_or_page_errors` | PASS | 0 page errors, 0 script errors, 0 console errors. |

QA script docstring note: the docstring now says the site opens on the Home overview with `01 Chat` one click away and each Settings page section expands, matching what the checks actually do.

Tab note: the top bar has `Home`, `01 Chat`, `02 Coding`, `03 Models`, `04 Agents`, `05 Settings`. The request said "opens on 02 Chat". The app does not have a `02 Chat` tab: `02` is Coding and Chat is `01`, and the default page is the Home overview. This pass did not change the default tab; Chat opens with one click and shown above.

## What a new user still has to do by hand

- **Download the 8 model files (about 12.71 GB).** We answered no. `START.md:53` says `Windows (from cmd.exe, no extra installs): download-bubba.cmd (or download-bubba.cmd D:\some\folder)`; `START.md:113` explains the first-start offer and says decline tells you to run it later; `README.md:34` says model files are not included (`Not included: model files ...`). Run it, then `Start-Bubba.cmd` again: `START.md:113` and the skip message say to do that. The pending generator then updates `config/llama-swap.yaml` on that start with no hand edit; this path is covered by the unit check `pending_generator_updates_on_later_start` in `first_start_test.py` 25/25, not repeated live because no model was downloaded.
- **Pick a model.** `START.md:133` says `Load Bubba 4B: open http://127.0.0.1:8089, go to the **Chat** tab and choose model bubba-4b. Auto is fine; leave it or pick bubba-4b by hand.` `README.md:45` says `Ask for model bubba-4b (in the website Chat tab or through http://127.0.0.1:8080); it loads on demand.` No reply is possible until a model file is downloaded.
- **Optional Python packages for the Fine-tuner and public benchmarks.** On this PC (Python 3.15.2) they cannot be installed because the pinned CUDA torch wheel needs Python 3.12 to 3.14. The exact manual command in `START.md:112` and the vault note `Python Requirements` is `python -m pip install -r requirements.txt`, and the vault note says to use a Python 3.12 environment. Chat, Coding, Models, Agents and Settings work without these packages.
- **Git LFS on a machine that does not have it.** `README.md:30` says the 54 DLLs use Git LFS (`install it first: git lfs install`), and `README.md:31` says a ZIP download gives pointer files instead of real DLLs; the launcher refuses LFS pointer files with a plain message.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/first_start_test.py` | PASS 25/25 |
| `scripts/qa_142k_fresh_clone_browser.py` (live, clone site) | PASS 11/11, 0 console/page errors |
| `scripts/launcher_check.py` | PASS 35/35 |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (2,898 tracked files, 2,641 text files scanned, 2,898 path names, 3 allowlisted licence lines in 2 files) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 |
| `scripts/phase2_vault_check.py` | PASS; README 77 lines, `GamePlan/README.md` 80 lines, 0 line-ref misses, 0 unresolved wikilinks, 0 forbidden names |

## Review and Doc Auditor

- Review sub-agent: done before the Doc Auditor (scores: spec 7, design 8, correctness 7, quality 8). It confirmed the report contents, README 77 lines, `GamePlan/README.md` 80 lines, the code fix, 11/11 browser checks, 35/35 launcher, 4/4 no-hardcoded, 1/1 banned names and vault PASS. Three gaps were found and fixed: FreeDive 8090 was closed at review time (the stack was stopped and started again and all six real ports answered 200 again); the QA script docstring and the Settings page claim were stronger than the check (docstring and report wording now say each section expands, and the check sets each section's `open` flag); the pending-generator line was not tested live (report now says it is covered by the unit check `pending_generator_updates_on_later_start`). The completed report, README row and `142d` line-ref fix are in the local commit.
- Doc Auditor: `python -B scripts/phase2_vault_check.py` printed `RESULT: PASS` after the review fixes. It rechecked 67 vault notes, 615 public files, 1,879 log refs (0 missing, 1 local-only expected), 0 unresolved wikilinks, 0 forbidden names, 0 drive-letter restriction hits, 0 control characters, `doc_test_counts` 0 issues, `report_line_refs` 0 misses, `report_line_refs_past_end` 0 misses, `server_ports_table` PASS, README 77 lines and `GamePlan/README.md` 80 lines. Evidence: `logs/142k-vault.txt`.

## Limits and what was not tested

- No model was downloaded, loaded or run, and no GPU work ran. A real chat reply after a model download is not tested.
- No physical default-browser window was opened: the first and second starts used `BUBBA_NO_BROWSER=1` to avoid disturbing the desktop, and the site was checked in headless Brave (Chromium) at 1366x768. No phone width or second browser engine was tested.
- The first start was driven with piped answers through `cmd.exe /c Start-Bubba.cmd --first-start`, not by a physical Explorer double-click. A first run whose stdout is redirected to a file returns from `cmd` before the re-exec'd start prints its `[ok]` lines; the services still came up a few seconds later and all six ports answered 200.
- The requirements install was tested live only on Python 3.15.2, where the pinned CUDA torch wheel cannot install; the successful install path on Python 3.12 was not run live (the unit test mocks it 25/25).
- The clone was made on the project drive on this PC with Git LFS installed. No clone on another drive, no clone without Git LFS, and no Linux/macOS start was tested.
- Choosing a custom folder inside the clone leaves that folder untracked in the clone; the default `model` folder is ignored. No code change was made for custom folder names.
- `scripts/launcher_check.py` starts a temporary WebsiteService and calls its shutdown; that shutdown calls the FreeDive bridge `/admin/shutdown`, which stopped the real FreeDive service on 8090 while the real stack was up. This is existing test behavior and was not changed in this pass. The real stack was stopped and started cleanly again after all checks and all six real ports answered 200; the owner's `config/setup.json` was not changed.
- No push was done.

## Owner items

- Nothing is needed to use the build. The owner stack is running on all six ports again with the owner's `config/setup.json` unchanged.
- Release gate owner decisions from earlier audits stay open and were not changed by this pass.
