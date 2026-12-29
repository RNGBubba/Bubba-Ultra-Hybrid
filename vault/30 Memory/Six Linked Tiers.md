# Six Linked Tiers

Status: **written in Phase 5 (2026-12-18); large-set and 9-fact counts added in Phase 9 Part 2A (2026-12-20)**. The six tiers are implemented in `scripts/memory_service.py` on SQLite (`<project folder>\memory\memory.db`) and tested by the recall test and the tool paths. Details: [[Phase 5 - Log]], [[Memory Overview]], [[Phase 9 - Log]].
Part: Memory. Folder: `30 Memory\`.

- **Licence:** the two memory models it uses (Bubba Embed 0.6B, Bubba Rerank 0.6B) are listed as Apache-2.0 on their model cards (read 2026-12-17); renamed, weights unchanged; the upstream licence text is not on disk — see `MODEL-LICENCES.md`.

## What the six tiers are

The plan names six linked tiers but does not name them. This build chose these six tables. Every row links to the others by ids, and a shared graph (`graph_nodes`, `graph_edges`) links all tiers together.

| # | Tier (table) | What it stores | Links to other tiers |
| --- | --- | --- | --- |
| 1 | **Raw** (`raw`) | The exact saved text, timestamp, session label, source label, SHA-256 of the text | Linked from episodes (`logs_save`), facts (`contains_fact`) and chunks (`contains_chunk`) in the graph |
| 2 | **Episodes** (`episodes`) | One row per save event and one per search event (`kind` save/search, note, raw id) | Save episodes link to raw and facts (`records_fact`, `records_fact`/`summarizes`); search episodes record the query, top fact ids, graph paths, latency and device in `searches` |
| 3 | **Facts** (`facts`) | Short atomic statements (`text`), session, tags, timestamp | Linked to raw, episode, chunks and entities; graph edges from triples also carry `fact_id` |
| 4 | **Chunks** (`chunks`) | Searchable text piece per fact with its 1024-number embedding (JSON text), token count, dim | Linked to raw, fact and entities (`has_chunk`, `mentions`) |
| 5 | **Entities** (`entities`) | Entity names (case-insensitive unique), kind, mention count | One node per entity (`entity:<lower name>`); edges to facts/chunks (`mentions`) and entity-to-entity edges from triples |
| 6 | **Summaries** (`summaries`) | Session roll-up written on every save (`Session <name>: N fact(s). …` with that session's facts up to that save), list of fact ids, episode id | Linked to every fact in the session (`summarizes`) and the episode (`summarises_episode`) |

All six tier names and descriptions are also stored in the `tier_info` table and returned by `GET /stats` under `six_tiers`.

## How the tiers link (unified graph)

- Tables `graph_nodes` (key, tier, ref id, label, kind) and `graph_edges` (src, dst, relation, timestamp, fact id) are the **unified graph** shared by all tiers.
- Node keys look like `raw:1`, `episode:2`, `fact:3`, `chunk:3`, `entity:cedar-42`, `summary:1`.
- Edge relations on a save: `logs_save` (episode→raw), `contains_fact` (raw→fact), `contains_chunk` (raw→chunk), `has_chunk` (fact→chunk), `records_fact` (episode→fact), `mentions` (fact→entity, chunk→entity), triple relations (entity→entity, e.g. `connected_to`), `summarizes` (summary→fact), `summarises_episode` (summary→episode).
- Entities come from three sources: explicit `entities` in the save request, quoted or capitalised phrases found by a small heuristic, and the subject/object of `triples` (for example `["RTX 3060", "connected_to", "monitoring station"]`).
- Summaries are a deterministic roll-up (no LLM call): session name, fact count and the first facts of the session. A new summary row is written on each save (8 saves across 4 sessions gave 8 summary rows).

## Graph RAG (how a search works)

`POST /tools/memory_search` runs three steps and returns the evidence with the result:

1. **Vector search:** embed the query with Bubba Embed 0.6B, compute cosine similarity against every chunk (brute force in Python), and keep the top `candidate_k` (default 12).
2. **Graph expansion:** start from the top candidate facts and their entity nodes, walk `graph_hops` (default 1) along graph edges, collect extra linked facts (marked `via_graph: true`) and up to 12 readable paths (for example `RTX 3060 — connected_to — monitoring station`). Returned in `graph_paths`.
3. **Rerank:** send the query and all candidate texts to Bubba Rerank 0.6B, sort by relevance score, return the top `k` (default 5) with rank, vector score, rerank score, entities and graph paths. A search episode and a `searches` row are written.

The response includes `embedding_model`, `rerank_model`, `policy` (device, keep_both, ephemeral, llama-swap running, GPU/RAM at decision time), `loaded_phases` (which child servers were loaded in each step), `after_request_unloaded` and `timings_ms` (`embed`, `db_and_graph`, `rerank`, `total`).

## Test counts (2026-12-18)

After the 6 saves of the recall test: `raw` 6, `episodes` 6, `facts` 6, `chunks` 6, `entities` 14, `summaries` 6, `graph_nodes` 44, `graph_edges` 81, `searches` 0. After the 18 recall searches: `episodes` 24 (6 save + 18 search episodes) and `searches` 18, the rest unchanged (`logs\phase5-recall.json` `stats` and `stats_after`).

After all Phase 5 tests (including the 4B and Ornith tool saves/searches): `raw` 8, `episodes` 47, `facts` 8, `chunks` 8, `entities` 14, `summaries` 8, `graph_nodes` 54, `graph_edges` 95, `searches` 39; database 434,176 bytes at `<project folder>\memory\memory.db` (`logs\phase5-clean-stop.txt`).

Graph lookup checks in the recall test:
- `graph_lookup("mrbubba", hops 2)`: 8 nodes, 16 edges, 7 paths, fact "mrbubba keeps the lab key in the blue drawer."
- `graph_lookup("RTX 3060", hops 2)`: 16 nodes, 10 paths, both RTX 3060 facts ("The spare GPU is an RTX 3060 stored in the server rack." and "The RTX 3060 card sends heat readings to the monitoring station.").

Recall result: 6 queries × 3 runs = **18/18 top-1 hits** and 18/18 in the top 3 (queries about the launch code, lab key, generator start, Nightingale port, spare GPU and the RTX 3060 link to the monitoring station). Full runs: `logs\phase5-recall.json`.

## Phase 9 Part 2A counts (2026-12-20, temp DB copies)

- **120-fact large set** (8 live facts + 112 distractor facts in 8 families × 14, saved on a temp copy): after the 112 saves `raw` 120, `episodes` 159, `facts` 120, `chunks` 120, `entities` 55, `summaries` 120, `graph_nodes` 655, `graph_edges` 7235, `searches` 39; DB 3,846,144 bytes. After the 18 searches: `episodes` 177, `searches` 57. Recall stayed 18/18 top-1 and top-3. Evidence `logs\phase9-mem-large-set.json`.
- **9-fact sequential CPU set** (8 live + 1 save "The test bench is on the second floor."): `raw` 9, `facts` 9, `chunks` 9, `entities` 14, `summaries` 9, `graph_nodes` 59, `graph_edges` 102; after the 18 searches + 1 extra search `episodes` 67, `searches` 58; DB 536,576 bytes at the end. Evidence `logs\phase9-mem-seq-cpu.json`.
- **Live DB** stayed unchanged through all six sections: 434,176 bytes, sha256 `6356f90e…` (8 facts; 47 episodes; 54 graph nodes; 95 graph edges; 39 searches). Temp dirs and temp configs were removed.
- **Brute-force cost at 120 facts:** DB read + cosine + graph expansion took 91.13–97.63 ms per search (5.50–6.58 ms at 8 facts), while GPU rerank took 90–299 ms and CPU rerank 3.8–4.9 s. Fine for hundreds of facts; not yet tested at thousands.

## Data location and size

- Folder: `<project folder>\memory\` (plan choice: data on the local drive). Database: `<project folder>\memory\memory.db` (SQLite, WAL mode).
- The database holds all six tiers plus graph, searches and tier descriptions. It started empty in the Phase 5 recall test; the test facts and the two tool-path facts (`maple-77`, `birch-31`) remain as test data (8 facts).
- The load test gate ran before this database and service were built (gate order per plan).

## Known limits

- Vector search is brute-force over JSON embeddings: fine for a handful of facts, slower for thousands. Measured in Phase 9 Part 2A: DB+graph 5.50–6.58 ms at 8 facts and 91.13–97.63 ms at 120 facts (about 16× for 15× the facts). No FTS (full-text search) index yet; not yet tested at thousands.
- Entity extraction is a small heuristic plus explicit lists; there is no LLM fact/entity/summary extraction.
- Facts are split from text by sentence punctuation when the caller does not send a `facts` list.
- No auth; the service binds to `127.0.0.1` only.

## Links

- [[Memory Overview]]
- [[Embedding and Reranker]]
- [[Graph and Graph RAG]]
- [[Phase 5 - Log]]
- [[Phase 5 - Memory Gate and Service]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Index]]
