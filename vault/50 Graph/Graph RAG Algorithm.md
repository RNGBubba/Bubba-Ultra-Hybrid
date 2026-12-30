# Graph RAG Algorithm

Status: written 2026-12-30 for vault batch 3. Level: Beginner and Builder. Path: P1 and P3.
Folder: `50 Graph\`.

A **knowledge graph** is a set of notes joined by links. In this project a note is a node with a title, text and tags, and a link is an arrow from one note to another with a relation word such as `keeps`. **Graph RAG** means search that gathers context for the model by following those links. The graph service uses no model and no GPU. It scores words and walks links in plain Python. Terms: [[Words - Memory, J-Space and Graph]].

Source: `scripts/graph_service.py`, settings `config/graph.json`. See [[Graph and Graph RAG]] for the overview and [[Graph Data Model and Tools]] for the eight tools and tables.

## The four steps of one search

```mermaid
flowchart TD
    A[Query text] --> B[Tokenize and drop question words]
    B --> C[Score every note: title 3, tag 2, text 1]
    C --> D[Pick top k seed notes]
    D --> E[Walk links both ways up to hops]
    E --> F[Return notes, paths, best_path, context]
```

### 1. Tokenize

The service lowercases the text and keeps runs of letters and digits. It drops very short words and common question words. For example, the query "Where is the collection that the Orchid Room keeps?" gives useful tokens such as `collection`, `orchid`, `room` and `keeps`.

Matching is exact, with one extension: when both tokens have 4 or more letters, a shared prefix counts (`keep` matches `keeps`, `collection` matches `collections`). Shorter tokens must match exactly.

### 2. Score notes

Each query token can add points to a note:

| Where the token matches | Points |
| --- | ---: |
| Note title | 3 |
| Tags | 2 |
| Note text | 1 |

The same token can hit more than one field, so one token can add up to 6 points. Notes with 0 points are left out. Notes are ordered by highest score, then by more matched tokens, then by title in alphabetical order. The top `k` notes become **seeds**. `k` defaults to 3, with a minimum of 1 and a maximum of `max_search_seeds` (5).

If no note scores above 0, the search returns an empty result and a message. It never guesses.

### 3. Walk links

A **breadth-first** walk means the service checks all 1-hop links before any 2-hop link. From each seed it follows links in both directions:

- A forward step shows `A -[keeps]-> B`.
- A reverse step shows `B <-[keeps]- A` so the arrow direction stays clear.

Each step adds one hop. The walk stops at `hops` links, default 2 and hard maximum 3, and it never visits the same note twice in one path. It stops collecting paths when it reaches `max_paths` (40). This cap keeps a dense graph from returning thousands of paths.

### 4. Build the answer

The reply has:

| Field | Meaning |
| --- | --- |
| `seeds` | The seed notes with score and matched terms. |
| `notes` | Every reached note with `distance` (0 for a seed), `via_graph` and `seed_id`. |
| `paths` | Each path as node ids, titles, relations, edges and a readable `display` line. |
| `best_path` | One chosen path, or null. |
| `context` | Plain text for the model: one `[Title] text` line per reached note, then `Best path:` and the `Linked paths:` list. |

The best path is ordered by these keys: the best seed first (seed order by score), then the longest path (more hops), then the alphabetical display text. Worked example: if the first seed reaches a 1-hop note named "Alpha path" and a later seed reaches a 2-hop path, the first seed's path wins. If two paths start at the same seed, the longer one wins.

## Worked three-note example

Notes:

1. `Orchid Room`: "The Orchid Room keeps the seed collection." Tags: room, collection.
2. `Hidden store`: "The hidden store is behind a locked door." Tags: store.
3. `Cabinet 9`: "Cabinet 9 is on the west wall." Tags: cabinet.

Links: `Orchid Room -[keeps]-> Hidden store` and `Hidden store -[located_in]-> Cabinet 9`.

Question: "Where is the collection that the Orchid Room keeps?"

```text
Tokens: collection, orchid, room, keeps
Seed:   Orchid Room (title match for orchid and room, text/tags for collection and keeps)
Paths: 1 hop  Orchid Room -[keeps]-> Hidden store
       2 hops Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9
best_path = Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9
```

With `hops=1`, the answer reaches `Hidden store` only. With `hops=2` it reaches `Cabinet 9` and its text about the west wall. The search records one row in the `searches` table with query, hops, seeds, path count and elapsed milliseconds.

## Cost and limits

Graph search is lexical plus link walking. It adds no model weights, no VRAM and about 0.01 to 0.03 GB RAM. Phase 7 measured 0.02 to 0.05 s warm per direct search. Phase 9 measured the full two-hop plan test at about 2 s per model run, most of it model time. Terms used above are in [[Words - Memory, J-Space and Graph]]. For the plan test and the explorer see [[Graph Tests and Explorer]].

## Links

- Hub: [[Graph and Graph RAG]]
- Siblings: [[Graph Data Model and Tools]], [[Graph Tests and Explorer]]
- Related: [[Phase 7 - Graph and Graph RAG]], [[Phase 7 - Log]], [[Memory Recall and Search Pipeline]], [[J-Space]], [[Words - Memory, J-Space and Graph]], [[Index]]
