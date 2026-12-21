Maintain a self-updating Obsidian vault at `/vault`. This vault is the project's permanent knowledge base and must be updated after EVERY development pass, not just completed milestones.

Document everything important, including:
- What was changed, added, removed, or attempted.
- Why it was done and the reasoning behind decisions.
- How implementations work, including relevant code, file paths, functions, dependencies, and configurations.
- What was tested and the actual results.
- What failed, why it failed, and what was learned.
- Alternative approaches that could work and their advantages or disadvantages.
- Current implementation status, outstanding issues, and future improvements.

Write documentation as a teaching resource. Assume the next developer or AI has zero knowledge of the project. Explain concepts, architecture, data flow, dependencies, and implementation details clearly enough to understand, maintain, and extend the entire project.

Use interconnected Obsidian `[[WikiLinks]]` to build a searchable knowledge graph. Maintain development logs, architecture documentation, implementation guides, experiment history, technical decisions, and current project state.

Before each development session, review relevant vault documentation. After every pass, update affected documents, record the work, preserve failed experiments, and check for outdated or contradictory information.

**Accuracy rules:** Never fabricate implementations, test results, or benchmarks. Source code is the authority on what exists; actual test results determine what works; the vault preserves the reasoning and knowledge behind them. Never erase valuable historical knowledge when updating documentation.

**Core principle:** Every development pass must leave behind both an improved project and a more complete technical understanding of how and why it works. Documentation is mandatory, not optional or deferred.