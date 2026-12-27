# Vault Rules - HARD

Source: `<project folder>\VaultTeaching.md`. That file is a HARD rule for every doc in this project. "HARD rule" means: not optional; follow it every time.
This note writes the rule out in full, then adds the owner's rules for this build.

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

## Project rules for this build

- All folders come from `config/paths.json`; the default layout keeps everything inside the project folder.
- Public files must not carry private machine rules or personal names; those belong in the private, unpublished set only.





## How notes link

Every note uses `[[WikiLinks]]` to at least one other note. See [[Index]] and [[Start Here]].
