# Graph Tests and Explorer

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `50 Graph\`.

This note shows how the graph service was tested and how to read the Graph page in the website. The **graph service** is the local HTTP service on `127.0.0.1:8088` that stores linked notes. The **explorer** is the read-only Graph page inside **05 Settings** of the website. Terms: [[Words - Memory, J-Space and Graph]], [[Words - Website, Chat and Coding]].

## Phase 7 plan test

The plan test used three notes and two links:

- `Orchid Room` keeps `Hidden store`.
- `Hidden store` is `located_in` `Cabinet 9`.
- Question: "Where is the collection that the Orchid Room keeps? Search the graph and show the linked path."

The expected two-hop path is `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`. A direct call with `hops=1` returned only the first two notes. A call with `hops=2` returned `Cabinet 9` and the full path. The real 4B model then answered all 3 runs with the path and the west wall fact. It made one `graph_search` call per run and took about 2 s per run. Evidence: `logs/phase7-plan.json`, `logs/phase7-smoke.json`, routed through `scripts/phase7_plan.py` and `scripts/phase7_smoke.py`.

The first plan attempt failed its answer check: all three replies gave the path but left out the leaf fact "on the west wall". The system prompt was made stricter, then the rerun passed. Attempt 1 is kept in `logs/phase7-plan-attempt1.json`. The first smoke run also failed one check because the middle note itself matched a query word, so the test notes were renamed and the smoke rerun passed. Both failures are kept as history.

## Phase 9 checks

| Check | Result | Evidence |
| --- | --- | --- |
| Plan test on a temp database, 3 notes and 2 links | All 3 runs passed, one `graph_search` per run, about 2 s | `logs/phase9-graph-pick-fix2.json` |
| Tool precedence, memory over J-Space over graph | All 20 cases passed | `logs/phase7-router.txt` and the Phase 9 log |
| Update and delete tools plus 404 cases on a temp copy | All checks passed, live database hash unchanged | `logs/phase9-graph-tools-test.json` |
| Model-driven pick among 12 attached tools | Graph chosen 3 of 3 runs, answer correct 3 of 3 | `logs/phase9-graph-pick-fix2.json` |
| Graph selection regression (best path, path cap) | All checks passed | `logs/phase7-graph-logic-check.json` |

The eight tools are tested in `scripts/phase9_graph_tools_test.py`; the model tasks use `scripts/phase9_graph.py` and the older checks in `scripts/phase7_graph_logic_check.py`.

## Using the explorer

Open the website on `127.0.0.1:8089` and go to **05 Settings > Graph**. The page is labeled "The two-hop path, drawn plainly." It shows:

1. A summary strip with the note count and link count.
2. A highlighted trail: the longest linked path found from the saved notes.
3. The list of all graph notes with title, text and tags.
4. A **Reload graph** button.

The page calls `GET /api/graph`. That route calls `read_graph()` in `scripts/website_service.py`, which opens the graph database in read-only mode with `PRAGMA query_only=ON`. It reads `notes` and `links`, then runs `_longest_path()` for a path of up to two hops. The reply holds `notes`, `links`, `note_count`, `link_count` and `two_hop_path`. The page never writes to the graph. It also never calls the graph service on 8088 directly; only the website server reads the database file.

```mermaid
flowchart LR
    A[Settings Graph page] -->|GET /api/graph| B[website_service read_graph]
    B -->|query_only read| C[graph/graph.db]
    B --> D[two_hop_path and notes]
    D --> A
```

## Ask a question and read the path

To try a two-hop question from Chat, make sure the graph tool is attached. Type a question that names one note and asks for a fact two links away, for example: "Where is the collection that the Orchid Room keeps? Show the linked path." The Graph panel under the reply shows the notes and links the tool returned. The full trail also appears on the Graph page.

## Limits and gaps

- The explorer is read-only. Adding, changing or deleting notes happens through the service tools, not the page.
- The explorer looks up to two hops and picks the longest trail in a budgeted walk. The service search allows up to three hops.
- The graph is a separate store from the memory service's own graph tables. Memory has its own linked tables for its six tiers; see [[Memory Overview]] and [[Six Linked Tiers]].
- The page refresh is separate from the tool call. Use **Reload graph** after a change made by another route.

For full test logs see [[Phase 7 - Log]] and [[Phase 9 - Log]]; for the wider scoreboard see [[Benchmarks]].

## Links

- Hub: [[Graph and Graph RAG]]
- Siblings: [[Graph Data Model and Tools]], [[Graph RAG Algorithm]]
- Related: [[Trainer Website]], [[Settings]], [[Memory Overview]], [[Phase 7 - Log]], [[Phase 9 - Log]], [[Benchmarks]], [[Script Catalog - Tests, QA and Proofs]], [[Words - Memory, J-Space and Graph]], [[Index]]
