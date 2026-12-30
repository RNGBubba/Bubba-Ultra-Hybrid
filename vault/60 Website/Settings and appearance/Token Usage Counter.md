# Token Usage Counter

Status: **built in pass 105** (2026-12-27). The token counter is the one place every part of the local stack reports token use to (`scripts/token_counter.py`, `scripts/website_service.py`, `scripts/memory_service.py`). Its rule is simple: if it uses tokens at all, it gets tracked. The numbers show in **Settings > Usage** on tab **11 Settings**.

Part: Website. Folder: `60 Website\Settings and appearance\`.

## What one row records

A row is one line in `website\data\usage\usage.jsonl`. Each row holds:

| Field | Meaning |
| --- | --- |
| `source` | Who used the tokens (see the two groups below). |
| `model` | Model id that answered, or the embedder or reranker name. |
| `agent` | Agent, role or service name that made the call. |
| `prompt_tokens` | Tokens read from the prompt. |
| `completion_tokens` | Tokens written in the answer. |
| `total_tokens` | Prompt plus answer tokens. |
| `elapsed_s` | Time for the call in seconds. |
| `reported` | `true` when the model server reported usage; `false` when the number is an estimate. |
| `note` | For an estimate: how it was worked out (for example `estimated: prompt characters divided by four`). |
| `ts` | Local time stamp with time zone. |

A model reply with a `usage` block is stored as reported (`reported: true`). When a call has no usage block (tool calls, a benchmark dry run, a judge call or a dry-run fine-tune), the row is marked estimated (`reported: false`) and carries the short note. Prompt characters divided by four is one estimate; the answer uses the same rule. No estimate is ever shown as a measured number: estimated rows are marked `est.` in the tables.

## Two groups that never mix

- **WORK:** Chat, Agents, Sub-agents, Coding, Tools, Missions.
- **SEPARATE:** Benchmarks, Judge, Fine-Tuning.

The counter refuses a source placed in the wrong group, so the two groups cannot mix. WORK answers "what did my everyday use cost"; SEPARATE keeps test, judge and training numbers apart so a benchmark run or a dry run never makes chat look bigger. Memory, embedding and reranker calls report under `Tools` with agent `memory service`; tool calls in chat report under `Tools`; a mission step reports under `Missions`; a mission sub-agent is named in `agent`. Route-level rows for benchmark runs, the judge pass and fine-tune starts report under their SEPARATE source.

## Where the numbers show

On tab **11 Settings**, the **Usage** card sits beside the storage facts: RAM used and limit, disk free, and backup size and file count. A **Time window** dropdown has five choices in this order:

1. **1 Day** (default, on top)
2. **7 Days**
3. **14 Days**
4. **30 Days**
5. **Total** (bottom)

Each window filters rows by their time stamp. Under the dropdown there is one table per group (WORK and SEPARATE), never merged. Each source row shows source, tokens, rows (with estimated count), a small share bar, and under it a breakdown by model and by agent. A footnote says estimated rows are marked `est.` and that prompt characters divided by four is one estimate.

## Token limits read the same numbers (pass 105b)

The optional token limit catch uses the same reported usage numbers shown here. A limit can be set per chat, per agent or per mission under `website\data\usage\limits.json`; empty means off. When a limit is reached the turn pauses with four choices and the used, prompt and completion numbers. Saved resume state lives beside the limits in `website\data\usage\resume_state.json`. Full rule and routes: [[Token Limits and Resume]].

## Storage and keys

Rows are written to `website\data\usage\usage.jsonl`; `website\data\` is never served. Endpoint API keys are never written to the usage file, the website log or the request log. The memory service reports embed and rerank calls with the same counter module.

## API

- `GET /api/usage` or `GET /api/usage?window=1d|7d|14d|30d|total` returns the window label, both groups with sources, models, agents, shares, estimated counts, plus `storage` (disk, backups, RAM) and the window list. A bad window is refused with a plain error.

## Checks

`scripts/website_usage_test.py` passed **28/28** checks (logs `logs\pass105-website-usage-test.txt` and `.json`): rows written for chat, coding chat, a tool call, an agent, a real mission run and a benchmark dry run; an estimated row marked with the characters-divided-by-four note; Judge and Fine-Tuning rows in SEPARATE; wrong group refused; groups never mix; each dropdown window returns the right rows by time stamp and the default is 1 Day; storage sits beside the tables; model and agent breakdown under each source; memory embed and rerank report to Tools through the same counter; an endpoint key never appears in the usage file, website log or request log. QA screenshots in `logs\qa\`: `pass105-usage-1d-1920x1080-light.png`, `pass105-usage-total-1920x1080-light.png`, and the same names for 1366x768 and dark, all viewed.

## Links

- [[Trainer Website]]
- [[Agent Hub]]
- [[Benchmarks]]
- [[Token Limits and Resume]]
- [[Words List]]
- [[Index]]

## Pass 139: total tokens per model with delete

- `TokenCounter.model_totals()` totals every saved row across both groups and all dates, one row per model (empty model shown as `(none)`), sorted by total tokens then name, with prompt, completion, rows, estimated rows and sources. `GET /api/usage` returns it as `model_totals` (it reads the same `usage.jsonl`; no numbers are invented).
- Settings > Usage shows **Total tokens per model** (`#usage-model-totals`) above the time window: one `.usage-model-row` per model with name, share bar, number and a small ✕ button (`.usage-model-del`). The button asks one short confirm ("Delete all token records for ...? Every other model stays.") and posts `{model}` to `POST /api/usage/model/delete`.
- `TokenCounter.delete_model(model)` rewrites `usage.jsonl` keeping every other line byte-for-byte (including other models, other groups and unreadable lines) and returns `{ok, model, deleted_rows, kept_rows, note}`. Deleting a missing model changes nothing.
- On the live records (2026-12-28): Bubba Rerank 0.6B 4,155; bubba-4b 197; Bubba Embed 0.6B 189; (none) 65 tokens. Tested in `scripts/pass139_test.py` (44/44) with a temp usage file, plus the browser check in `settings-usage-after.png`.
