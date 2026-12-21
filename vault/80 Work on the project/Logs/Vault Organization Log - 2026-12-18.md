# Vault Organization Log - 2026-12-18

Date: 2026-12-18. Pass: vault organization (folder tree). Status: done.

This pass changed only `E:\Bubba\vault\`. It follows [[Vault Rules - HARD]]. No model was loaded, no GPU was used and nothing was downloaded.

## Why

The owner (mrbubba) asked: "please make sure it is very organized and not just shoved all in the main vault directory. Use folders and sub-folders if needed". Before this pass, the 5 notes sat flat in the vault root.

## What changed

- Root now holds only [[Start Here]] and [[Index]].
- Added numbered folders by project part. Every folder holds at least one note or one planned stub.
- Moved notes (plain rename; note names did not change, so WikiLinks still work across folders):
  - `Fresh Project - Stack.md` -> `00 Start here\`
  - `Vault Rules - HARD.md` -> `90 Reference\`
  - `Phase 0 - Log.md` -> `80 Work on the project\Logs\`
  - `Start Here.md` and `Index.md` stay at the root.
- Added `90 Reference\Words List.md`: the shared plain-word list. The word tables from [[Start Here]] and [[Fresh Project - Stack]] moved there, and both notes now link to it.
- Updated [[Index]]: folder tree outline with links, reading path for a total beginner, work status and rules.
- Added planned notes (short stubs) where the plan expects them: model parts, server and engine, memory, J-Space, graph, website, tests, the Phase 1 note, and the owner decision note.
- Aligned vault notes with plan draft 4 (2026-12-17): the old restore phase is removed, phases are renumbered 0–10 (Phase 1 = build engine, download models, start server; Phase 2 = load Bubba 4B; Phase 3 = drafter slot and router; Phase 4 = Ornith; Phase 5 = memory; Phase 6 = J-Space; Phase 7 = graph; Phase 8 = website; Phase 9 = tests; Phase 10 = publishing), and all folders come from `config/paths.json`. [[Phase 0 - Log]] keeps its original text, with an update note at the top.
- After an independent review, added missing words to [[Words List]] (API, client-side tools, exit code, HDD, SSD, load line, prefill, prompt cache, repo, required tool call, system prompt injection, thinking mode, tokenizer, XML), fixed the stale Phase 1 wording in [[Vault Rules - HARD]], fixed the Benchmark citation, and added the alias `llama-cpp-preflight` to [[Llama.cpp Pre-flight]].

## Tests and results

| Test | Result |
| --- | --- |
| Notes at the vault root | 2: `Start Here.md` and `Index.md` |
| Folder tree | 10 top folders and 4 sub-folders below the root; every folder holds a note or a planned stub |
| Note files | 22 Markdown notes |
| WikiLinks resolve | 185 WikiLinks checked across 22 notes; all 185 resolve; 0 missing |
| HARD rule note exists | `90 Reference\Vault Rules - HARD.md` lists the full rule from `E:\Bubba\VaultTeaching.md` |
| Banned owner name | 0 matches (text search on 2026-12-18) |
| GamePlan README line count | 69 lines (50–70 pass); checked 2026-12-18; not edited by this pass |
| Files outside vault changed by this pass | No writes outside `E:\Bubba\vault\`. `E:\bubba.rar`, `E:\Bubba\BaseResearch\`, `E:\Bubba\VaultTeaching.md` and `E:\Bubba\backups\` were not changed. During this time the `E:\Bubba\GamePlan\` files changed to draft 4 (mtimes 18:16–18:22 local); that was not done by this pass. |

Note: the job text asked to confirm `E:\Bubba\vault\Vault Rules - HARD.md`. That note moved to `90 Reference\Vault Rules - HARD.md` in this pass as the folder plan asks. Its note name is still `Vault Rules - HARD`. It still lists the HARD rule: the quoted rule contains "permanent knowledge base and must be updated after EVERY development pass" and the "Core principle" paragraph.

## Open items

- Plan draft 4 awaits audit 4 (`E:\Bubba\GamePlan\README.md`). This vault does not edit the plan.

## Links

- [[Index]]
- [[Start Here]]
- [[Phase 0 - Log]]
- [[Vault Rules - HARD]]
- [[Fresh Project - Stack]]
- [[Words List]]
