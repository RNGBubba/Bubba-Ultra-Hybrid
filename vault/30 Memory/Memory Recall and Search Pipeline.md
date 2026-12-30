# Memory Recall and Search Pipeline

Status: written 2026-12-29 for vault batch 2. Level: Builder. Path: P3.
Folder: `30 Memory\`.

**Recall** means finding the right saved fact again. A **pipeline** is a chain of steps where each
step feeds the next. Memory search is a short pipeline: turn the question into numbers, find close
chunks, add linked facts from the graph, then let the reranker choose the best order.

## The stages

1. **Query embedding.** The service sends the query text to the embedder on port 8085 and gets a
   list of 1024 numbers (a vector). An **embedding** is that list: texts with similar meaning get
   close lists.
2. **Vector candidates.** The service reads chunk embeddings from `memory.db` and compares each
   chunk with the query vector by **cosine similarity** (a score for how close two vectors point).
   It keeps the best `candidate_k` chunks (12 by default from `config\memory.json`). This is a
   brute-force scan, not an index.
3. **Graph expansion.** If `graph_hops` is greater than 0 (default 1), the service follows graph
   links from the candidate facts for that many hops and adds nearby facts. This is the "linked
   tiers" part: a search can reach a fact that does not share words with the query.
4. **Reranking.** The reranker on port 8086 reads the query and each candidate text and returns a
   relevance score. The service sorts by that score and keeps `top_k` results (5 by default).
5. **Record and return.** The service writes one `searches` row with the query, chosen ids, graph
   paths, latency and mode. It returns each fact with its id, text, score and why it was chosen.

The load policy decides where the two small models run for this request. See
[[Memory Load Policy and Scheduling]] and [[Embedding and Reranker]].

## Pipeline diagram

```
query text
   |
   v
embedder (8085)  --> query vector (1024 numbers)
   |
   v
memory.db chunks: brute-force cosine scan --> candidate_k chunks (12)
   |
   v
graph_expansion (graph_hops = 1) --> linked fact ids added
   |
   v
reranker (8086): score each candidate --> sort
   |
   v
top_k facts (5) + searches row saved
```

## Example: one query through each stage

Numbers here are illustrative, not a measured run:

```
POST /tools/memory_search {"query": "where is the spare key", "k": 5}

stage 1  embedder returns a 1024-number vector in 38 ms
stage 2  12 candidate chunks kept from 120 chunks (best cosine 0.84)
stage 3  1 graph hop adds fact 10 ("The spare key is in the blue tin.")
stage 4  reranker scores: fact 10 = 0.97, fact 7 = 0.41, fact 3 = 0.22, ...
stage 5  return top 5, latency_ms 210, searches row added
```

## What was measured (dated history)

- Phase 5 recall set: 6 queries, 3 runs each, 18 of 18 top-1 hits and 18 of 18 top-3 hits.
- Phase 9 Part 2A rerun on the final build: 18 of 18 top-1 with J-Space and graph live.
- 120-fact large set: 120 facts, 8 families of distractors, recall stayed 18 of 18 top-1 and top-3.
- 261k prompt with the memory pair loaded in Mode D passed on the final build.
- Brute-force cost at 120 facts: database read, cosine and graph expansion took about 91 to 98 ms
  per search, against 5.5 to 6.6 ms at 8 facts. GPU rerank took about 90 to 300 ms; CPU rerank took
  about 3.8 to 4.9 s.

These rows come from the Phase 5 and Phase 9 logs; they describe that test PC and that config.

## Limits and failure cases

- Vector search is brute-force over JSON embeddings. It is fine for hundreds of facts and is not
  yet tested at thousands. There is no full-text-search index.
- Entity extraction is a small heuristic plus explicit lists. There is no language-model
  fact/entity extraction step.
- If the embedder or reranker cannot start, the request fails with an error instead of returning
  unchecked data. The policy tries the other device first.
- A query with no close chunks can still return graph-linked facts if the candidates link onward,
  but an empty database returns no results.

## Links

- [[Memory Overview]]
- [[Memory Service API and Tools]]
- [[Memory Load Policy and Scheduling]]
- [[Memory Store Schema]]
- [[Six Linked Tiers]]
- [[Embedding and Reranker]]
- [[J-Space Tools and Workspace Format]]
- [[Index]]
