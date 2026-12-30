# Graph Data Model and Tools

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3.
Folder: `50 Graph\`.

The graph service stores linked notes for the model. A **note** is one node with an id, title, text and optional tags. A **link** is an edge from a source note to a target note with a short relation word. This note explains the tables, the eight tools, and the errors. For the search rules see [[Graph RAG Algorithm]]; for the big picture see [[Graph and Graph RAG]].

Service: `scripts/graph_service.py` on `127.0.0.1:8088`. Config: `config/graph.json`. Database: `graph/graph.db` under the graph folder from `config/paths.json`. Terms: [[Words - Memory, J-Space and Graph]].

## Database shape

The database is one **SQLite** file. SQLite is a small embedded database that stores all tables in one file. The service creates three tables:

```mermaid
erDiagram
    notes ||--o{ links : "src"
    notes ||--o{ links : "dst"
    notes {
        TEXT id PK
        TEXT title UK
        TEXT text
        TEXT tags
        TEXT created
        TEXT updated
    }
    links {
        INTEGER id PK
        TEXT src FK
        TEXT dst FK
        TEXT relation
        TEXT created
    }
    searches {
        INTEGER id PK
        TEXT ts
        TEXT kind
        TEXT query
        INTEGER hops
        TEXT seed_ids
        INTEGER path_count
        REAL elapsed_ms
    }
```

| Table | Key facts |
| --- | --- |
| `notes` | `id` is a lowercase slug made from the title (up to 48 characters plus a suffix if needed). `title` is unique and case-insensitive. `tags` is stored as JSON text. |
| `links` | `src` and `dst` point at `notes.id` and delete their links when a note is deleted. A unique rule on `(src, dst, relation)` stops duplicate edges. Indexes on `src` and `dst` make walks fast. |
| `searches` | One row per `graph_search` or `graph_get` call: time, kind, query, hops, seed ids, path count and elapsed milliseconds. |

## Limits from `config/graph.json`

| Setting | Default | Meaning |
| --- | ---: | --- |
| `max_notes` | 2000 | Highest number of notes. A new note over the cap gets HTTP 400. |
| `max_links` | 8000 | Highest number of links. |
| `max_title_chars` | 200 | Longest title. |
| `max_text_chars` | 8000 | Longest note text or query. |
| `default_hops` / `max_hops` | 2 / 3 | Default link walk depth and hard maximum. |
| `max_search_seeds` | 5 | Most seed notes for a search. Request `k` defaults to 3. |
| `max_paths` | 40 | Most paths returned in one answer. |

## The eight tools

Every tool is a POST endpoint under `/tools/<name>`. The schemas are served at `GET /tools`.

| Tool | Input | What it does | Errors |
| --- | --- | --- | --- |
| `graph_add_note` | `title`, `text`, `tags`? | Makes a note and returns its `id`. | 400 for an empty title or text, a duplicate title (case-insensitive) or the note cap. |
| `graph_add_link` | `source`, `target`, `relation` | Adds one directed link. Source and target may be ids or exact titles. | 400 for a self-link, a missing note or a duplicate edge. |
| `graph_search` | `query`, `hops`?, `k`? | Finds seeds by word score and walks links. Returns notes, paths, `best_path` and `context`. | 400 for an empty or too long query, bad hops or bad `k`. |
| `graph_get` | `entity`, `hops`? | Finds a note by id, exact title or partial title and returns its linked area. | 404 when no note matches. |
| `graph_update_note` | `id`, `title`?, `text`?, `tags`? | Changes the given fields and the `updated` time. | 404 for an unknown id; 400 for a duplicate title or an empty title. |
| `graph_update_link` | `id`, `relation`?, `source`?, `target`? | Changes the given fields of one link. | 404 for an unknown id; 400 for a self-link or a duplicate edge. |
| `graph_delete_note` | `id` | Deletes a note and every link that touches it. The reply reports `links_removed`. | 404 for an unknown id. |
| `graph_delete_link` | `id` | Deletes one link by its integer id. | 404 for an unknown id. |

**Aliases** let a caller use short paths: `/graph/add_note`, `/graph/add_link`, `/graph/link`, `/graph/search`, `/graph/get`, `/graph/lookup`, `/add_note`, `/add_link`, `/search`, `/lookup`, and the matching `/graph/update_*`, `/graph/delete_*` forms. **Admin routes** are `GET /health`, `GET /tools` (also `/v1/tools`), `GET /stats` (also `/graph/stats`), `GET /` (also `/docs`) and `POST /admin/shutdown`.

## Worked example: create, link, update, delete

The service expects JSON with the local `Host` header and, for POST, a same-origin `Origin` and `Content-Type: application/json`. The guard is shared; see [[Server and Ports]].

```json
POST /tools/graph_add_note
{"title": "Orchid Room", "text": "The Orchid Room keeps the seed collection.", "tags": ["room", "collection"]}
```

Reply: `{"ok": true, "note": {"id": "orchid-room", "title": "Orchid Room", ...}}`.

```json
POST /tools/graph_add_link
{"source": "Orchid Room", "target": "Hidden store", "relation": "keeps"}
```

If the same edge is sent again, the service replies with HTTP 400 because `(src, dst, relation)` must be unique. A link from a note to itself also gets HTTP 400.

```json
POST /tools/graph_update_note
{"id": "orchid-room", "text": "The Orchid Room keeps the seed collection behind glass."}

POST /tools/graph_delete_note
{"id": "orchid-room"}
```

The update returns the changed note. The delete returns `deleted: true` and `links_removed: 1` when one link pointed at the note.

## Proof and edges

`scripts/phase9_graph_tools_test.py` copies the live database to a temp folder, starts the service on a temp port, and checks all four update and delete tools plus the 404 cases. It hashes the live `graph/graph.db` before and after, so the test proves the live store was untouched. The result is in `logs/phase9-graph-tools-test.json`. The Phase 7 smoke test covers duplicate titles, self-links and the missing note 404 in `logs/phase7-smoke.json`. See [[Graph Tests and Explorer]].

## Links

- Hub: [[Graph and Graph RAG]]
- Siblings: [[Graph RAG Algorithm]], [[Graph Tests and Explorer]]
- Related: [[Phase 7 - Log]], [[J-Space]], [[Memory Store Schema]], [[Server and Ports]], [[Script Catalog - Website and Features]], [[Words - Memory, J-Space and Graph]], [[Index]]
