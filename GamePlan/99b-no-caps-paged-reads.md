# 99b — No artificial size caps and paged model reads in the Coding workspace

Date: 2026-12-27. Pass 99b. Builds on pass 98 (`f0e639a`, `GamePlan\98-coding-workspace.md`) and pass 99 (`7ee1be0`, `GamePlan\99-coding-chat-and-change-log.md`). No training, no model load or unload, no real model call and no heavy CPU suite. The local stack was left running the whole pass: nothing was stopped, restarted or changed on the live services.

**Deferred:** the full `scripts/finetune_bench_test.py` run and the offline smoke test `scripts/phase8_smoke.py` (both were already deferred while the stack is up), and any real model call through the coding chat.

## 1. Backup first

- Standing rule: one main backup never deleted, 5 rotating slots, hard cap 400 GB. All backup files stay inside the project folders on the E: drive.
- Command: `python -B scripts/backup.py --label pass99b`; log `logs\pass99b-backup.txt`.
- Result: PASS. 288 files, 16,561,946 bytes copied to slot1 (date folder `2026-12-26`). Backups total after: 240,432,895 bytes (cap 429,496,729,600 bytes). Nothing was written outside the project folders.

## 2. Live stack note

- The live services on 8080, 8084, 8087, 8088 and 8089 were not called or changed by this pass. No model was loaded or unloaded.
- Every test ran on a temp data folder under `tmp\`, a temp site port picked outside 8080–8089 and (inside the tests) fake memory and fake model servers on other temp ports. Test projects were made under `website\data\coding\test-projects` and removed after each run; the empty `test-projects` folder was removed too.
- Browser QA used a temp copy of the website and a temp site port, with the sample project under `website\data\coding\test-projects`, removed after the run.

## 3. One place for every limit: `config\coding.json`

- New file `config\coding.json` holds every byte-size, entry-count and timeout number for the Coding tab, with a `_comment` that says where to change them and that `0` means no limit. `scripts\coding_workspace.py` loads it at start (`load_coding_config`, defaults in `CODING_DEFAULTS`). Missing or bad values fall back to the defaults.
- Shipped defaults: `maxReadBytes` 0, `maxWriteBytes` 0, `maxContentFileBytes` 0, `maxTreeEntries` 0, `maxSearchHits` 0, `maxFileSearchResults` 0, `maxSnapshotBytes` 0, `modelSearchMaxHits` 0, `modelListMaxEntries` 0; `maxSnippetChars` 2000 (one result line text); `modelReadWindowLines` 400 (default model read window); `modelSearchContextLines` 2; `maxBodyBytes` 2,147,483,648 (2 GiB) for the coding write routes; `writeRouteTimeoutS` 3600 (their handler timeout); `minFreeBytesReserve` 16,777,216 (16 MiB kept free on the target drive).
- The module keeps the old constant names (`READ_MAX_BYTES`, `WRITE_MAX_BYTES`, `CONTENT_FILE_MAX_BYTES`, `TREE_MAX_ENTRIES`, `SEARCH_MAX_HITS`, `FILE_SEARCH_MAX`, `CHANGE_SNAPSHOT_MAX_BYTES`, plus `MAX_BODY_BYTES`, `WRITE_ROUTE_TIMEOUT_S`, `MIN_FREE_BYTES_RESERVE`) as values read from that file. `GET /api/coding/projects` returns them in `limits` together with the config path.
- The three context caps for the model prompt from pass 99 (open file 12,000 characters, selection 4,000, `BUBBA.md` 4,000) stay as they were: they are prompt context sizes, not workspace file caps. Moved `config\website.json` note added.

## 4. No artificial size caps

- `read_file` returns the whole UTF-8 text file at any size. It also accepts optional `offset`/`limit` or `start_line`/`end_line`: with no range fields it sends the whole file (the old editor behaviour); with a range it sends that page and adds `startLine`, `endLine`, `returnedLines`, `totalLines` and a `lines a-b of n` message.
- `write_file` writes the whole file at any size. It streams text through a temp file in the same folder (`_atomic_write_text`) and swaps it in with `os.replace`.
- `tree` lists every entry (the depth guard of 40 stays as a structure guard); `search_content` returns every match (Python scan and the ripgrep parser no longer cut at 2,000); `search_files` returns every file-name match; the model `list_files` lists every entry and `search_files` tool every match; change snapshots store the whole before and after text (written in chunks, hash and size computed while writing); Undo reads the current file whole.
- Added `over_limit(size, limit)` so `0` means no limit everywhere, and a value set in the config still caps when someone wants a cap back.

## 5. Safety that is not a cap

- UTF-8 text only: `_decode_text` refuses a binary file (zero byte near the start) with "`<rel>` is a binary file (it holds a zero byte), not UTF-8 text, so it was not opened" and a non-UTF-8 file with "`<rel>` is not valid UTF-8 text, so it was not opened". The model tools return the same sentence.
- Path safety is unchanged: `_rel_parts`, `_resolve`, `os.path.realpath` inside the project root, no link or junction escape, and the tree and searches never walk a linked folder.
- Free-space check before every write (`_check_free_space`): `disk_free_bytes` on the target drive (a function seam the test replaces) and a refusal sentence when needed bytes plus the reserve do not fit: "not enough free space on the target drive to write `<rel>`: the write needs N bytes and only M bytes are free". Applies to the API write, memory save and the model `write_file` and `edit_file`.
- Streaming body for the coding write routes: new `read_json_object_to_file` in `scripts\service_guard.py` reads the body (Content-Length or chunked) in 64 KB chunks into a temp file under `website\data\coding\tmp\`, keeps the shared error shapes (413 over cap, 400 bad chunked body), parses JSON from the file and removes the temp file. `scripts\website_service.py` uses it for `/api/coding/write` and `/api/coding/memory` only (`CODING_BIG_BODY_ROUTES`), with `maxBodyBytes` and `writeRouteTimeoutS` from `config\coding.json`. Every other POST route keeps the shared 2,000,000-byte body cap and the website `request_timeout_s`.

## 6. Paged reads for the model

- `read_file` tool: takes `path` plus optional `offset`, `limit`, `start_line`, `end_line` (1-based lines). Without a range it returns the first `modelReadWindowLines` (400) lines. Every reply carries `lines`/`totalLines`, `start_line`, `end_line`, `returned_lines`, `has_more`, `next_offset` and a plain sentence: "`<rel>` has N lines. Returned lines a-b of N. Use offset=b+1 to read the next page." A page never gets a giant single read and never needs one.
- New `file_info` tool: path, byte size, line count (streamed count, no full read), language guess from the extension map and a `binary` flag.
- New `search_in_file` tool: path, `pattern` (plain text, or a regular expression with `regex: true`), optional `case_sensitive` and `context` (default 2). Returns hits with line number, column, the matching line and `before`/`after` context lines, plus a plain count sentence.
- `edit_file` stays exact-string replace with the same 0-match and 2+-match refusal sentences and now works on a file of any size; `write_file` and `edit_file` record whole snapshots for the Change log.
- The model now has eight file tools (`FILE_TOOL_NAMES` order matches `FILE_TOOLS`): `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files`, `write_file`, `edit_file`, `create_folder`. There is still no delete, no rename and no command run.

## 7. Page side

- Removed the page-side "showing the first 2000" cut. `website\app.js` keeps all content-search hits in `CW.contentHits`, shows the true total in the note line ("N matches in M files (plain Python scan).") and renders 2,000 results at a time (`CW_CONTENT_PAGE`, `cwAppendContentPage`); a scroll listener (`cwContentResultsScrolled`) appends the next 2,000 near the bottom. Group headers show the true count per file. No inline script, no inline handler, `textContent` only, CSP unchanged.
- `website\index.html` footnote now describes the no-cap rule, paged model reads and `config\coding.json`.

## 8. Tests

- `scripts\coding_workspace_test.py`: **118/118 PASS** (`logs\pass99b-coding-workspace-test.txt` and `.json`). Uses a temp data folder, temp site port and fake memory port. New checks cover: limits read from `config\coding.json` (0 = no limit); a 42.9 MB (40 MB+) text file read whole over the old route (value equals disk text, 650,000 lines); optional read page; a 42.9 MB write over HTTP accepted with size verified on disk, body streamed through `read_json_object_to_file` (called once, tmp folder empty) and written through a `.bubba-tmp-` file swapped by `os.replace`; a real 25,000-file tree listed in full (real files on disk, not a synthetic listing); content search with 5,000 matches returning 5,000 and `total` 5,000 with `truncated` false and empty message; file-name search and model `list_files` returning all 215; paged model reads by default window, offset+limit and start_line+end_line with the "lines a-b of n" sentence; `file_info`; `search_in_file` plain and regex with context lines; `edit_file` on a 1.5 MB file; snapshot storing the whole 1.5 MB before and after text; a second large write over 512,000 bytes; binary and non-UTF-8 refusals with plain sentences; free-space refusal for API write, memory save path and model tool with the file unchanged; and every old pass 98 check still passing.
- `scripts\coding_chat_test.py`: **63/63 PASS** (`logs\pass99b-coding-chat-test.txt` and `.json`). New checks: a 600,000-byte write through the chat tool loop stores the whole after snapshot (before empty, after size 600,000); snapshot cap constant is 0; `file_info`, `search_in_file` and paged `read_file` (offset 2, limit 1) run through the tool loop with "Returned lines 2-2 of 2"; eight file tools attached; and every old pass 99 check still passing (Keep, Undo, Undo all, votes, Auto, context caps, no-tools rule).
- Other light checks: `py_compile` exit 0; `node --check` on `website/app.js` and `website/vendor/codemirror.bundle.js` exit 0; `phase8_logic_check.py` PASS; `phase9_service_guard_test.py` PASS; `launcher_check.py` 26/27 with only the known false `live_website_data_untouched`; `phase2_vault_check.py` PASS after re-pointing the pass 98 report line references to the moved `scripts\coding_workspace.py` functions. Logs under `logs\pass99b-*`.

## 9. Browser QA

- Tool: the same headless Chromium build as passes 98/99 (`chromium_headless_shell-1255`), driven by a temp script under `tmp\` (not committed) against a temp site port, temp data and a temp copy of the website with one same-origin driver script. Temp data and test project were removed after the run.
- Sample project `qa-demo` under `website\data\coding\test-projects`: `big.py` (700 functions, opened in the editor from saved state) and `many.txt` (4,500 lines that match `needle`). The driver opened `big.py`, switched to Search / In files, ran a content search, scrolled the results list to the bottom several times and recorded the page title.
- Screenshots: `logs\qa\pass99b-1920x1080.png` and `logs\qa\pass99b-1366x768.png`. Both were opened and checked.
- What the screenshots show: at both 1920×1080 and 1366×768 the nine tabs and status pills fit on one line; the sidebar shows the Search pane with the term `needle`; the true count line reads "4500 matches in 3 files (plain Python scan)."; the results list is scrolled near the bottom showing hits 4482–4500 (so the list rendered past the first 2,000 after scrolling); the editor shows `big.py` open with syntax colouring, line numbers and the status bar visible (`big.py`, `Ln 1, Col 1`, `21.7 KB`, `Python`); the coding chat column and Change strip are unchanged and readable.
- Driver title result at both sizes: `QA-OK lines=4500 hits=4500 nodes=4503 note=4500 matches in 3 files (plain Python scan).` (`nodes` = 4,500 hit buttons plus 3 group headers).
- No fault was found in the screenshots for this pass. Not clicked in the browser (code and API tested only): the model tools, Keep/Undo, write streaming and free-space refusal; the browser run was a visual check of the large file editor, search scroll paging and true count.

## 10. Docs updated

- `vault\60 Website\Coding Workspace.md`: no-cap rule, where the limits live (`config\coding.json` and what `0` means), raised body limit and timeout on the coding write routes, free-space check, streaming write, paged reads, `file_info` and `search_in_file`, and the updated test counts and log names.
- `vault\20 Server and engine\Server and Ports.md`: new pass 99b section for the raised 2 GiB body limit and 3600 s timeout on the two coding write routes only, streaming body reader, no-cap constants and new model tools.
- `vault\90 Reference\Terms\Words List.md`: updated File tool and Snapshot rows and added paged read, read window, `file_info`, `search_in_file`, free-space check, streaming write and coding limits file.
- `config\website.json` `_comment`: pass 99b note.
- `GamePlan\README.md`: pass 99b row merged with the pass 98/99 row so the file stays 80 lines with six `##` sections.

## 11. Files

- Changed: `scripts\coding_workspace.py`, `scripts\service_guard.py`, `scripts\website_service.py`, `website\app.js`, `website\index.html`, `scripts\coding_workspace_test.py`, `scripts\coding_chat_test.py`, `config\website.json`, `GamePlan\98-coding-workspace.md` (line references re-pointed), `GamePlan\README.md`, `vault\60 Website\Coding Workspace.md`, `vault\20 Server and engine\Server and Ports.md`, `vault\90 Reference\Terms\Words List.md`.
- New: `config\coding.json`, `GamePlan\99b-no-caps-paged-reads.md`.
- Local commit only; nothing was pushed. The stack was left running.

## 12. What is still deferred and what the owner should try

1. With the stack stopped when convenient, run `python -B scripts\finetune_bench_test.py` and `python -B scripts\phase8_smoke.py` (both were deferred because the stack is up).
2. With the stack up, open `http://127.0.0.1:8089/#coding`, open a huge file (for example a multi-megabyte log or source file), search text inside files and scroll the results list: check the count line is the true total and more results load as you scroll.
3. Send one coding-chat message that asks the model to read a huge file in pages (the reply tool lines show `lines a-b of n`) and edit it; press Keep on one change and Undo on another; check Undo still works on a large file.
4. Try a write with too little free space on the target drive (or ask a model to write one) and check the plain refusal sentence; confirm a real binary file is refused with the plain binary sentence.
5. If smaller caps are ever wanted again, set the numbers in `config\coding.json` and restart the website service; `0` keeps the no-limit default.
