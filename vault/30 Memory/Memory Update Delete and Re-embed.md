# Memory Update Delete and Re-embed

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `30 Memory\`.

A saved fact is not frozen. You can change its text or remove it. When the embedder model itself
changes, every stored chunk must get new numbers; that job is called **re-embedding**.

## `memory_update`

`POST /tools/memory_update` takes `fact_id`, `text`, and optional `tags`.

- It refuses an empty text, a text over the fact length cap, a missing or unknown `fact_id`, and
  tags that fail the tag rules (a list of at most 50 strings, each at most 200 characters).
- It updates `facts.text`, and replaces `facts.tags` only when `tags` is sent.
- It asks the embedder for a new vector for the new text, then updates every chunk row of that
  fact with the new text, embedding, dimension and token count.
- It updates the graph node labels for the fact and its chunks so search previews show the new
  text.
- The reply carries `fact_id`, `chunk_ids`, the embedder name, the load-policy decision and timings
  in milliseconds.

If the request runs under a policy that does not keep both models resident, the service unloads
the pair after the request, as usual.

## `memory_delete`

`POST /tools/memory_delete` takes `fact_id`.

- It refuses a missing or unknown id.
- It removes the chunks of that fact, the graph nodes for the fact and its chunks, and every graph
  edge that starts or ends at those nodes.
- It removes the fact row itself. Raw text and episodes stay as the history of what was saved,
  unless a later cleanup removes them explicitly. The reply lists the removed counts.

## Re-embedding after an embedder switch

`scripts\reembed_memory.py` re-embeds every chunk in `memory.db` with the active embedder file.
It is wired in `config\finetune.json` as `embedder_reembed_command` with placeholders such as
`{python}`, `{db}`, `{backup}` and `{model}`. The steps are:

1. Check the database and the embedder file. Count the rows. With `--plan-only` it prints the plan
   and touches nothing, loads no model and makes no HTTP call.
2. Make a backup copy of the database first (the `--backup` path).
3. Start a private `llama-server` for the active embedder on a spare port.
4. Embed each chunk in batches (`--batch-size 8` in the shipped command). Every vector must have
   1024 numbers, because the schema stores 1024-number vectors.
5. Save the old and new vectors into the snapshot folder beside the backup.
6. Only after every row succeeds, update the rows in one database transaction. A failed row leaves
   the database unchanged.
7. Print the row count before and after and a final JSON line with `ok`, `rows` and `dim`.

`--check` prints a short JSON check and imports only the standard library.

## The switch from the Fine-tuner

The Fine-tuner export flow calls `scripts\auto_merge.py` helpers for the embedder:

- Stop only the memory service, then re-embed, then start the memory service again and wait until
  port 8084 answers `/health`.
- Run `scripts\recall_check.py` against the live service. It runs the 6 recall questions three
  times each (18 checks) and fails when top-1 or top-3 falls below the recorded baseline of 18.
- If any step fails, the switch rolls back and keeps rows saved during the switch.

**Do not save new memories while a re-embed runs.** Stop llama-swap and other GPU jobs first.
The full export story is in [[Fine-tune Export, Quantize and Publish]].

## Example: update a fact and verify search

```
POST /tools/memory_update
{"fact_id": 9, "text": "The launch code is cedar-99."}
-> {"ok": true, "updated": true, "fact_id": 9, "chunk_ids": [14],
    "embedding_model": "Bubba Embed 0.6B", "policy": {"device": "cpu"}, ...}

POST /tools/memory_search {"query": "launch code", "k": 3}
-> {"ok": true, "results": [{"fact_id": 9, "text": "The launch code is cedar-99.", ...}]}

POST /tools/memory_delete {"fact_id": 10}
-> {"ok": true, "deleted": true, "fact_id": 10, "chunks": 1, "graph_nodes": 2, "graph_edges": 3}
```

The reply values are examples. The key check is that search finds the new text after the update.

## Re-embed runner diagram

```
config\finetune.json: embedder_reembed_command
        |
        v
scripts\reembed_memory.py --db <memory.db> --backup <copy> --model <embed.gguf>
        |
        +--> --plan-only / --check : read only, no model, no HTTP
        |
        +--> real run:
               1. count chunks
               2. copy memory.db to backup path
               3. start private llama-server (spare port) with the embedder
               4. embed chunks in batches of 8, verify dim = 1024
               5. write old-vectors.jsonl and new-vectors.jsonl beside the backup
               6. UPDATE chunks in ONE transaction
               7. print rows and {"ok": true, "rows": N, "dim": 1024}
```

## Safety practice

- Tests use a temporary database copy and temporary config, never the live `memory.db`.
- Check the live file size and SHA-256 before and after a test run; they must match.
- Back up the database before any update that changes many rows. See [[Decision - Paths and Setup]].

## Links

- [[Memory Overview]]
- [[Memory Service API and Tools]]
- [[Memory Store Schema]]
- [[Memory Recall and Search Pipeline]]
- [[Memory Load Policy and Scheduling]]
- [[Embedding and Reranker]]
- [[Fine-tune Export, Quantize and Publish]]
- [[Index]]
