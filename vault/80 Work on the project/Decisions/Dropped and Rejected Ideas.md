# Dropped and Rejected Ideas

Status: written 2026-12-30 for vault batch 3. Level: Beginner and Builder. Path: P1 and P4.
Folder: `80 Work on the project\Decisions\`.

This note keeps ideas that were tried and dropped, or that were rejected before build. A **dropped idea** is one that was tested and did not win. A **rejected idea** is one that was considered and kept out on purpose. Keeping both is part of the [[Vault Rules - HARD|vault rules]]: history is not erased. Plain words for terms like MTP, drafter, tool and memory are in [[Words - Models and Engine]], [[Words - Memory, J-Space and Graph]] and [[Words - Website, Chat and Coding]].

## Ideas dropped or rejected

| Idea | What was tried | Result | Why it stays out | Note |
| --- | --- | --- | --- | --- |
| Restore the old project archive | Drafts 1 to 3 had an old restore phase. | Dropped 2026-12-18 | Mr Bubba chose a new build. No old files or notes are used. | [[Decision - New Build Only]] |
| Slot model as drafter (`draft-simple`) | Phase 3 used the 0.8B or 2B slot model itself to guess tokens ahead. | Tested, dropped | It ran about half speed, from 46.9 to 53.7 percent slower than plain, even though drafts were accepted. | [[Drafter Slot]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]] |
| Split MTP by request type | Keep MTP for long output and add a plain 4B ID for long reads. | Not built | It needs another 4B model ID and a router rule change. The open 32k MTP decision covers the simpler choices. | [[Open Decision - 32k MTP Trade-off and Plan Fixes]] |
| Keep the memory model pair on the GPU in Modes B and C | Phase 5 and Phase 9 measured the embed and rerank pair beside the larger models. | Not kept | The pair does not fit the GPU budget beside those modes. The service unloads it and reloads on demand. | [[Memory Load Policy and Scheduling]] |
| One tool name for memory graph lookup and the graph service | Early design attached both tool lists to one model call. | Fixed in Phase 7 | Two tools named `graph_lookup` would clash. The memory service keeps `graph_lookup`; the graph service uses `graph_get` and also offers the alias `/graph/lookup`. | [[Graph and Graph RAG]] |
| External chart libraries or web fonts on the site | The website was built as a local-only page. | Rejected | The site runs with no external services or CDNs. Charts and styles are local, and the page works offline. | [[Decision - Local-Only Website and Safety]], [[Trainer Website]] |
| MTP on Ornith 9B at 262144 context | Phase 4 measured Ornith MTP at 4k, 32k and 128k; Phase 9 loaded the 256k MTP server. | Stays off | The draft KV buffer at 256k would be about 1024 MiB and would not fit the 12 GB card. No full 256k MTP row was finished, so `bubba-9b-long` stays plain. | [[Ornith - Bubba 9B]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]] |

## How to read this table

- "Tested, dropped" means a real measurement exists. Keep the old number as history and link the note that holds the row.
- "Not built" or "Rejected" means no measurement exists. Do not write a score or a speed claim for these rows.
- An idea here does not close an open decision. The 32k MTP choice is still open in [[Open Decision - 32k MTP Trade-off and Plan Fixes]].

## Example: idea to result to reason

A new idea row can be filled like this:

| Idea | What was tried | Result | Why it stays out | Note |
| --- | --- | --- | --- | --- |
| Use the 2B slot model as drafter | Phase 3 draft-simple runs at 4k and 32k | Tested, dropped | Slower whole request than plain, so the separate MTP head won | [[Drafter Slot]] |

## Links

- Glossary: [[Words - Models and Engine]]

- Hub: [[Decision Register]]
- Siblings: [[Decision - New Build Only]], [[Decision - Paths and Setup]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]], [[Decision - Local-Only Website and Safety]], [[Decision - Modes, Routing and Tool Precedence]]
- Related: [[Vault Rules - HARD]], [[Models and Endpoints]], [[Benchmarks]], [[Phase 3 - Log]], [[Phase 4 - Log]], [[Phase 7 - Log]], [[Index]]
