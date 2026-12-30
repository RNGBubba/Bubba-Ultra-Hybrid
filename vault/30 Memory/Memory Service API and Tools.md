# Memory Service API and Tools

Status: written 2026-12-29 for vault batch 2. Level: Builder. Path: P3.
Folder: `30 Memory\`.

The **memory service** is a local HTTP program (`scripts\memory_service.py`) on
`127.0.0.1:8084`. It stores text in a SQLite database, embeds it with one small model, and ranks
results with a second small model. A **tool** here is a named function the language model can ask
the caller to run. The caller (the website or a test script) sends the tool descriptions to the
model, runs the named tool on the memory service, and sends the result back to the model.

## The six tools

`GET /tools` returns the function schemas for six tools:

| Tool | Route | Main input | What it does |
| --- | --- | --- | --- |
| `memory_save` | `POST /tools/memory_save` | `text`, optional `facts`, `session`, `source` | Saves text as a raw record, splits it into facts and chunks, embeds the chunks, links entities into the graph, and writes a session summary. |
| `memory_search` | `POST /tools/memory_search` | `query`, optional `k`, `session` | Turns the query into a vector, finds nearest chunks, expands one graph hop, and reranks the candidates. Returns fact rows with scores. |
| `memory_get` | `POST /tools/memory_get` | `fact_id` | Reads one fact with its source, entities and graph links. |
| `memory_update` | `POST /tools/memory_update` | `fact_id`, `text`, optional `tags` | Changes one fact's text, re-embeds it, and updates its chunk and graph labels. |
| `memory_delete` | `POST /tools/memory_delete` | `fact_id` | Deletes one fact, its chunks, and its graph nodes and edges. |
| `graph_lookup` | `POST /tools/graph_lookup` | `entity`, optional `hops` | Follows graph links from an entity name, two hops by default. |

The same functions also answer on short aliases: `/memory/save`, `/memory/search`, `/memory/get`,
`/graph/lookup`, `/save` and `/search`. `GET /` lists them.

## Limits and errors

- `memory_search` returns 5 results by default (`k` is clamped to the range 1 to 50). It uses
  `candidate_k` 12 and `graph_hops` 1 from `config\memory.json` unless the request overrides the
  count.
- `tags` is a list of up to 50 strings, each at most 200 characters. A wrong type or too many
  items returns HTTP 400 with an `error` text.
- Text that splits into too many facts is refused with HTTP 400. Facts are never dropped silently.
- A missing or unknown `fact_id` returns an error. A bad JSON body returns HTTP 400.
- `memory_save` stores `text` as the raw tier record. If `facts` is given, those strings become
  the fact rows; if not, the service splits the text on sentence punctuation and line breaks.

Admin routes: `GET /health`, `GET /stats`, `POST /admin/unload` (stops both child model servers)
and `POST /admin/shutdown` (stops the children and the service). The service starts and stops the
two child `llama-server` programs itself on ports 8085 (embedder) and 8086 (reranker). See
[[Embedding and Reranker]] and [[Memory Load Policy and Scheduling]].

## Worked example

A normal sequence of four calls. Every body is a JSON object:

```
POST /tools/memory_save
{"text": "The launch code is cedar-42. The spare key is in the blue tin.",
 "facts": ["The launch code is cedar-42.", "The spare key is in the blue tin."],
 "session": "demo", "source": "manual"}
-> {"ok": true, "fact_ids": [9, 10], ...}

POST /tools/memory_search
{"query": "launch code", "k": 3}
-> {"ok": true, "results": [{"fact_id": 9, "text": "The launch code is cedar-42.",
    "score": 0.91, ...}, ...]}

POST /tools/memory_update
{"fact_id": 9, "text": "The launch code is cedar-99."}
-> {"ok": true, "updated": true, "fact_id": 9, ...}

POST /tools/memory_delete
{"fact_id": 10}
-> {"ok": true, "deleted": true, "fact_id": 10, ...}
```

The exact score numbers above are placeholders to show the field names. The real response carries
timings in milliseconds and the memory load-policy decision.

## Tool endpoint map

```
website tool loop (port 8089)
      |
      |  GET /tools  -> six function schemas
      |  POST /tools/<name>  (or alias)
      v
memory service 127.0.0.1:8084  ---->  memory\memory.db (SQLite)
      |
      +--> 127.0.0.1:8085  embed child (llama-server, --embedding)
      +--> 127.0.0.1:8086  rerank child (llama-server, --rerank)
      |
      +--> GET /health, GET /stats, POST /admin/unload, POST /admin/shutdown
```

## Links

- [[Memory Overview]]
- [[Six Linked Tiers]]
- [[Memory Store Schema]]
- [[Memory Recall and Search Pipeline]]
- [[Memory Update Delete and Re-embed]]
- [[Memory Load Policy and Scheduling]]
- [[Embedding and Reranker]]
- [[J-Space Tools and Workspace Format]]
- [[Index]]
