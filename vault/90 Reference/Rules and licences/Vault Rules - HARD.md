# Vault Rules - HARD

Source: `<project folder>\VaultTeaching.md`. That file is a HARD rule for every doc in this project.
"HARD rule" means: not optional; follow it every time. This note writes the rule out in full, then
adds the project rules and the vault expansion rules. Folder: `90 Reference\Rules and licences\`.

## The rule, quoted

> Maintain a self-updating Obsidian vault at `/vault`. This vault is the project's permanent knowledge base and must be updated after EVERY development pass, not just completed milestones.
>
> Document everything important, including:
> - What was changed, added, removed, or attempted.
> - Why it was done and the reasoning behind decisions.
> - How implementations work, including relevant code, file paths, functions, dependencies, and configurations.
> - What was tested and the actual results.
> - What failed, why it failed, and what was learned.
> - Alternative approaches that could work and their advantages or disadvantages.
> - Current implementation status, outstanding issues, and future improvements.
>
> Write documentation as a teaching resource. Assume the next developer or AI has zero knowledge of the project. Explain concepts, architecture, data flow, dependencies, and implementation details clearly enough to understand, maintain, and extend the entire project.
>
> Use interconnected Obsidian `[[WikiLinks]]` to build a searchable knowledge graph. Maintain development logs, architecture documentation, implementation guides, experiment history, technical decisions, and current project state.
>
> Before each development session, review relevant vault documentation. After every pass, update affected documents, record the work, preserve failed experiments, and check for outdated or contradictory information.
>
> **Accuracy rules:** Never fabricate implementations, test results, or benchmarks. Source code is the authority on what exists; actual test results determine what works; the vault preserves the reasoning and knowledge behind them. Never erase valuable historical knowledge when updating documentation.
>
> **Core principle:** Every development pass must leave behind both an improved project and a more complete technical understanding of how and why it works. Documentation is mandatory, not optional or deferred.

In the source, `/vault` means this vault at `<project folder>\vault`.

## Plain words for the rule

| Word | Plain meaning |
| --- | --- |
| Development pass | One work session where we change, test or plan something. |
| Knowledge base | The place where project knowledge is kept for later readers. |
| Teaching resource | Writing that explains ideas so a reader with zero knowledge can follow. |
| Data flow | The path data takes through the system, step by step. |
| Dependency | A part that another part needs in order to work (a program, file or service). |
| Architecture | The main parts of the system and how they connect. |
| WikiLink | An Obsidian link written as `[[Note name]]` that connects notes. |
| Fabricate | To make something up. Never invent code, numbers or test results. |
| HARD rule | A rule that is not optional and applies to every note, every time. |

## Project rules for this build

1. **Folders come from config:** all folders come from `config\paths.json`; the default layout keeps
   everything inside the project folder. New notes and scripts use placeholders such as
   `<project folder>` and `<data folder>`, never an owner drive letter. See
   [[Paths and Portability]].
2. **Public files stay clean:** public files carry no private machine rules, no machine name and
   no personal names. Those belong in the private, unpublished set only. The private owner first
   name must never appear in a note, a report, a code comment or a commit message. Only
   `Mr Bubba` or `MrBubba` appears as the person.
3. **No banned product names:** public notes never name banned products or companies from the
   public docs scan. Say "a chat-completions compatible endpoint" or "another editor" instead.
   Never write "like X" comparisons that name them. The list is enforced by
   `scripts\banned_names_scan_test.py`.
4. **No GPU-unlock work:** do not write steps, scripts or notes for unlocking, overclocking or
   bypassing GPU limits. Use the card within its limits.
5. **Code is the authority:** when a note and the code disagree, read the code, fix the note and
   report the fix. Never invent a route, flag, test result or benchmark number. Term lookup starts
   with the four domain glossaries ([[Words - Models and Engine]],
   [[Words - Website, Chat and Coding]], [[Words - Memory, J-Space and Graph]],
   [[Words - Training, Benchmarks, Safety and Release]]); [[Words List]] points to them.

## Vault expansion rules (batch 2)

These rules keep a large vault readable and linked. They apply to every new note and every split.

- **First-use term rule:** define every technical word the first time a note uses it, in plain
  words in the sentence or a short table. Then link the word to its entry in the matching domain
  glossary ([[Words - Models and Engine]], [[Words - Website, Chat and Coding]],
  [[Words - Memory, J-Space and Graph]] or [[Words - Training, Benchmarks, Safety and Release]]).
  Do not assume the reader knows a port, a file format or an acronym.
- **Plain style:** short sentences. Active voice. One idea per sentence. No em dashes. No "like X"
  comparisons. Show a worked example and a small flow diagram where a process has steps. Keep the
  existing note's front line (Status, Level, Path, Folder) and add a dated line when a batch
  rewrites it.
- **No drive letters in teaching text:** write `<project folder>`, `<data folder>` or a port
  number. A path example uses forward slashes inside code or a placeholder. Never write the
  owner's drive letters.
- **People and names:** only `Mr Bubba` or `MrBubba`. No real first name, no machine name, no
  banned product names. Licence notices that must name a copyright party are the only allowlisted
  exception.
- **One writer per chat:** a vault pass has one writer. Another chat does not edit the same files
  at the same time. Back up first with `python -B scripts\backup.py --label "<short label>"`.
- **Notes do not run the stack:** a doc pass does not start the app, load a model, train, run a
  benchmark or touch the GPU. It runs light checks only.
- **Bidirectional links:** every new note links to at least two existing notes, and every parent or
  hub links back to it. No orphan notes. A new note is also listed in [[Index]] and in at least
  one reading path. Use the exact note name as the WikiLink.
- **Hub and split rule:** when a note grows past one readable sitting, split it into domain notes
  in a named sub-folder. The old note stays as a hub. A hub keeps a working map and links to every
  child. A split must not lose content: missing terms move to the child and the hub table is kept,
  as with [[Words List]] and the four domain glossaries. Moved notes keep their old title unless
  the plan names a new title.
- **Moves use git:** move a note with `git mv` so its history follows it. Fix every WikiLink and
  Index entry that named the old path, and run the vault check.
- **Link anchors and references:** link by note name. Do not add line-number references that can
  go stale; use the symbol name and the file path. File paths inside notes must exist.
- **Truth lines stay exact:** summary notes such as [[Index]], [[Start Here]] and
  [[Decision - Paths and Setup]] carry lines the checks read. When you edit them, keep the checked
  lines and do not invent a newer pass count than the logs prove.
- **Split logs keep history:** move later pass sections into a dated log such as
  [[QoL and Release Log]]. Leave a pointer section in the old log. Keep every log line the checkers
  read, and do not delete evidence.
- **Audit trail:** each vault batch runs a Review sub-agent first, then a Doc Auditor. Fix real
  findings, record the four check results with real counts, and commit on `main` as MrBubba. Do not
  push. Do not touch code or README content unless a move broke a link.
- **When in doubt, write less and link more:** a short accurate note with good links beats a long
  note that repeats code or guesses. Update the note that owns the fact instead of copying it.

## How notes link

Every note uses `[[WikiLinks]]` to at least one other note. Start from [[Index]] and
[[Start Here]]. Term lookup starts with the four domain glossaries; [[Words List]] is only
the hub that points to them. Style and live counts are checked by `scripts\phase2_vault_check.py`,
`scripts\banned_names_scan_test.py`, `scripts\no_hardcoded_pc_test.py` and
`scripts\doc_truth_checks.py`. The vault style guide is [[Vault Maintenance and Style Guide]].
See also [[Vault Check and Doc Truth]], [[How a Pass Works]], [[Feature Change Walkthrough]],
[[Public Data and Privacy]] and [[Security Model and Threat Model]].

## Links

- [[Index]]
- [[Start Here]]
- [[Words List]]
- [[Decision - Paths and Setup]]
- [[Release Process and Gate]]
