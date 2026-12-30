# Memory Store Schema

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `30 Memory\`.

**SQLite** is a small database engine that keeps a whole database in one file. The memory service
uses one SQLite file, `<project folder>\memory\memory.db`, in **WAL mode** (write-ahead log: new
writes go to a side file first so a crash does not corrupt the database). A **schema** is the list
of tables and columns. This note shows the tables and how the six tiers link together.

## The six tiers

| Tier | Table | Columns | Plain meaning |
| ---: | --- | --- | --- |
| 1 | `raw` | `id`, `ts`, `session`, `source`, `text`, `sha256` | The exact text that was saved. |
| 2 | `episodes` | `id`, `ts`, `session`, `kind`, `raw_id`, `note` | One save or search event linked to a raw record. |
| 3 | `facts` | `id`, `ts`, `session`, `raw_id`, `episode_id`, `text`, `tags` | One short plain fact, stored as JSON tags and linked to raw and episode. |
| 4 | `chunks` | `id`, `ts`, `raw_id`, `fact_id`, `text`, `token_count`, `embedding`, `dim` | Text pieces with their number list (embedding) from the embedder. |
| 5 | `entities` | `id`, `name`, `kind`, `mentions` | Names found in facts, with a mention count. |
| 6 | `summaries` | `id`, `ts`, `session`, `text`, `fact_ids`, `episode_id` | A per-session rollup linked to the facts it covers. |

Two support tables hold the graph and the search history:

| Table | Columns | Plain meaning |
| --- | --- | --- |
| `graph_nodes` | `key` (primary key), `tier`, `ref_id`, `label`, `kind` | One node for a fact, chunk or entity. Keys look like `fact:9`, `chunk:14`, `entity:name`. |
| `graph_edges` | `id`, `src`, `dst`, `relation`, `ts`, `fact_id` | One directed link between two graph nodes. |
| `searches` | `id`, `ts`, `session`, `query`, `top_ids`, `graph_paths`, `latency_ms`, `mode` | One search event with the chosen ids, graph paths, time and mode. |
| `tier_info` | `tier`, `description` | The one-line description shown for each tier. |

`GET /stats` reports the row count of each table plus the loaded child servers and load history.
The database is never served by the website and holds no model weights. See
[[Six Linked Tiers]] for the teaching story and [[Memory Service API and Tools]] for the routes.

## How the tiers link

```
raw (1) ---< episodes (2)
 |              |
 |              v
 +----< facts (3) ---< chunks (4) ---> embedding (JSON list of 1024 numbers)
 |          |
 |          +----< summaries (6) ---> fact_ids
 |
 +----< entities (5)

graph_nodes: fact:<id> · chunk:<id> · entity:<name> · summary ...
graph_edges: src ---relation---> dst, with fact_id when a fact caused the link
searches:    one row per memory_search or graph_lookup call
```

## Example read-only inspection

The database is the live store, so inspect a copy or use the service API. A read-only look with the
SQLite command line is:

```
sqlite3 -readonly memory\memory.db ".tables"
sqlite3 -readonly memory\memory.db "SELECT COUNT(*) FROM facts;"
sqlite3 -readonly memory\memory.db "SELECT id, text FROM facts ORDER BY id DESC LIMIT 3;"
```

Example output for the second command: `8`. The counts depend on what was saved on your copy.

## What `memory_get` returns

`memory_get` reads one `facts` row and adds its source raw text, its entities, and its graph links.
The reply looks like this example:

```
{
  "ok": true,
  "fact": {"id": 9, "text": "The launch code is cedar-42.",
           "tags": [], "session": "demo", "created": "..."},
  "source": {"raw_id": 12, "source": "manual", "text": "..."},
  "entities": [{"name": "cedar-42", "kind": "entity"}],
  "links": [{"from": "fact:9", "relation": "about", "to": "entity:cedar-42"}]
}
```

The exact field values come from your database. The shape is what the website panels use.

## Backup and unchanged-database checks

- Tests use a temporary copy of `memory.db` and a temporary config, so the live file stays
  unchanged. The test records the live file size and SHA-256 (a fingerprint hash of the bytes)
  before and after, and requires the same value.
- Before a re-embed or an embedder switch, back up `memory.db` first. See
  [[Memory Update Delete and Re-embed]] and [[Decision - Paths and Setup]].
- Writes are serialized by a lock in the service, so two requests cannot change the same row at
  once.

## Links

- [[Memory Overview]]
- [[Six Linked Tiers]]
- [[Memory Service API and Tools]]
- [[Memory Recall and Search Pipeline]]
- [[Memory Update Delete and Re-embed]]
- [[Embedding and Reranker]]
- [[Paths and Portability]]
- [[Index]]
