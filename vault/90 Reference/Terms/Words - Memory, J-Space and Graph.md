# Words - Memory, J-Space and Graph

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer.
Folder: `90 Reference\Terms\`. Part of the hub [[Words List]].

This page is the entry point for memory, J-Space and graph words (vault batch 3, 2026-12-30). It defines memory, J-Space and graph words added or sharpened in vault batches 2 and 3. The main
table in [[Words List]] still holds every older term.

| Word | Plain meaning |
| --- | --- |
| Memory store | The SQLite database `<data folder>\memory\memory.db` that holds every memory table: facts, chunks, the unified graph, metadata and the schema version. See [[Memory Store Schema]]. |
| Schema version | The number in the `meta` table that says which table layout the database uses. The service creates or upgrades its tables at start. |
| WAL (write-ahead log) | The SQLite journal mode the memory store uses so one reader and one writer do not block each other. |
| Busy timeout | The wait a database call allows when another call holds the write lock. It stops a quick clash from becoming an error. |
| FTS5 | SQLite's built-in full-text search index. It finds rows by word match, not by meaning. |
| Lexical search | Search by word overlap through FTS5. It needs no model and no GPU. |
| Vector search | Search by number-list closeness (cosine similarity) through the embedder. It finds meaning, not exact words. |
| Hybrid search | A search that runs lexical and vector search and merges the ranked lists into one candidate list. |
| Candidate | One memory chunk or graph note that a search step found and passed on to the next step. |
| Relevance floor | The lowest score a candidate needs to stay in the list. A weak candidate is dropped, not padded. |
| Rerank score | The number the reranker gives one query and one chunk pair. Higher means more relevant. |
| Fact scope | The namespace a memory fact belongs to, for example a project scope `project:<id>` or a chat scope. Searches stay inside the chosen scopes. |
| Fact key | The short canonical name that identifies a fact inside its scope. An update to the same key replaces the old value and keeps a version record. |
| Version chain | The old and new rows of one fact linked across time, so an update is visible and an old value can be traced. |
| Soft delete | Marking a fact deleted while keeping its row and removing it from search results. |
| Pinned fact | A fact marked to stay near the top of recall for its scope. |
| Importance | The stored weight of a fact that helps order recall when several facts could match. |
| Memory admin route | A route used by the website or an operator, not by the model: `GET /health`, `GET /stats`, `GET /tools`, `POST /tools/<tool>`, `POST /admin/unload`, `POST /admin/shutdown`. |
| Ephemeral unload | Unloading the memory model pair right after a request so it uses no GPU memory while idle. |
| Working memory | The J-Space layer where the model writes numbered steps and reads them back in a later step or a later run. |
| Step (J-Space) | One numbered text entry in a workspace, written by `jspace_write_step`. Steps can be read, edited or removed. |
| Workspace record | The JSON file of one J-Space workspace: id, task, created and updated times, steps, tags and flags. |
| Retention limit | The configured number of days or workspaces after which old J-Space records are pruned. |
| Pruning | Deleting J-Space records past the retention limit. It removes whole workspace files and reports what it removed. |
| Dry-run prune | A prune that lists what would be deleted and deletes nothing. |
| Pinned workspace | A workspace marked so pruning never deletes it. |
| Graph note | One node in the graph service on 8088: id, unique title, text and optional tags. |
| Graph link | One typed edge between two graph notes, unique per source, target and relation word. |
| Graph service admin route | A non-tool route on 8088: `GET /health`, `GET /tools`, `GET /stats`, `POST /admin/shutdown`. |

## Links

- [[Words List]]
- [[Words - Models and Engine]]
- [[Words - Website, Chat and Coding]]
- [[Words - Training, Benchmarks, Safety and Release]]
- [[Memory Service API and Tools]]
- [[Memory Store Schema]]
- [[J-Space Tools and Workspace Format]]
- [[J-Space Retention and Pruning]]
- [[Index]]
