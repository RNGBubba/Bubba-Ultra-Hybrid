# Router and Mode Selection

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3.
Folder: `20 Server and engine\`.

The **router** decides which model set and mode handles a request. It lives in
`scripts/router.py`. It reads `config/drafter.json` for the slot model, asks the slot
`llama-server` on port 8082 for a short label with thinking off, then applies the fixed
server rules from plan section 4.4. A **server rule** is a hard rule in code. When the slot
model's label and a server rule disagree, the server rule wins. Every decision is appended as
one JSON line to `router-decisions.jsonl` in the logs folder. Plain meanings are in
[[Words - Models and Engine]].

## What the router does

1. Read the prompt, the **context tokens** (how many tokens the request needs) and the flags
   (`image`, `translation`, `audio`, `memory_tool`, `jspace_tool`, `graph_tool`).
2. Apply the hard server rules first. A context over 262144 tokens is refused as
   `over-limit`, because no model holds more.
3. Ask the slot model for a label when the request is inside the rules. Labels include
   `long_output`, `light_code`, `heavy_coding`, `hard_reasoning`, `long_reading`,
   `translation` and `vision`.
4. Return a decision record with mode, group, targets, rule number, reason, drafting choice
   and the tool service addresses.

The router does **not** run a tool, answer a chat or load a model. It returns a decision
record. `available` for a tool service is read from its config file; it is not a live HTTP
probe. See [[Server and Ports]] and [[Drafter Slot]].

## The rules in plain words

| Rule | Trigger | Result |
| --- | --- | --- |
| Server max | Context over 262144 tokens | `over-limit` busy reply |
| 7 | Audio flag | `audio-sidecar` (Bubba 4.5B sidecar; not installed) |
| 8 | Translation with context up to 8192 tokens | `translator` (Bubba Translator 7B; not installed) |
| 8 fallback | Translation over 8192 tokens, up to 32k | Mode A on the main brain |
| 5 | Heavy coding with context over 32768 tokens | Mode C, `bubba-9b-long` |
| 4 | Heavy coding with context up to 32768 tokens | Mode B, `bubba-4b-coding` and `bubba-9b` |
| 11 | Context over 32768 tokens, up to 262144 | Mode D, `bubba-4b-256k` plus `bubba-slot-256k` |
| 3 | Memory, J-Space or graph tool flag at short context | Mode A, `bubba-4b` plus slot, and the chosen tool service |
| 1 | Image or video flag, or default chat | Mode A |
| 2 | Long output at short context | Mode A with drafting on |
| 10 | Light code repair up to 32k | Mode A (optional Coder 7B not installed) |
| 6 | Hard reasoning | Mode A (optional Reasoner 7B not installed) |

**Tool precedence** is fixed: memory wins over J-Space, and J-Space wins over graph. If
several tool flags are set, rule 3 picks one service in that order. Memory is at
`http://127.0.0.1:8084`, J-Space at `http://127.0.0.1:8087` and graph at
`http://127.0.0.1:8088`. See [[Memory Overview]], [[J-Space]] and [[Graph and Graph RAG]].

## Fixed prompts

`config/router-fixed-prompts.json` holds 10 fixed test prompts and 4 extra checks. Each has
an expected mode, expected rule and expected targets. The fixed list is the same for both
slot models. Examples:

| Tag | Prompt shape | Expected |
| --- | --- | --- |
| r01 | "What is the capital of France?" | Mode A, rule 1 |
| r03 | "Save this fact to memory ..." with memory tool flag | Mode A, rule 3 |
| r07 | Refactor a 12-file Python repo, 8000 tokens | Mode B, rule 4 |
| r08 | Heavy multi-file refactor with a 40000-token dump | Mode C, rule 5 |
| r09 | Read a 60000-token report | Mode D, rule 11 |
| x03 | 300000-token summary | `over-limit` |

Run one check with:

```
python -B scripts/router.py --prompt-file config/router-fixed-prompts.json --tag r07
```

Add `--no-model` to skip the slot model call and apply only the server rules. The slot
model is called with `enable_thinking: false`.

## Auto mode in the website

`scripts/modes.py` gives the website a rules-first Auto pick with no model call. It scores
the prompt with plain keyword and shape signals: code, reasoning, technical, length,
multi-step and a question mark, minus a small value for simple greetings. Below 15 is Mode A
Quick, 15 to 35 is Mode B Standard and above 35 is Mode C Deep. Mode D Max is picked by
hand. See [[Modes and Context Budgets]] and [[Bubba Modes and Stop]].

## Example decision record

A shortened example of the JSON shape:

```
{
  "tag": "r07",
  "context_tokens": 8000,
  "mode": "B",
  "group": "coding-short",
  "targets": ["bubba-4b-coding", "bubba-9b"],
  "rule": "4",
  "reason": "rule 4: heavy coding with context 8000 <= 32768 -> Mode B"
}
```

## Flow

```
request + context size + flags
        |
        v
server rules first (over-limit, audio, translation, coding, long context)
        |
        v
slot model on 8082 (thinking off) --> short label
        |
        v
server rule wins over a disagreeing label
        |
        v
decision: mode, group, targets, rule, reason --> appended to router-decisions.jsonl
```

## Latency

Measured slot reply time in Phase 3 was 63.5 to 101.3 ms (mean 72.2 ms) for the 0.8B slot
and 87.0 to 121.5 ms (mean 96.4 ms) for the 2B slot. Phase 4 router time with the 0.8B slot
was 65.1 to 119.7 ms per prompt. A model swap between modes has a 30 s plan budget and all
Phase 4 swaps measured under it. History detail is in [[Benchmarks]] and [[Drafter Slot]].

## Links

- Hub: [[Server and Ports]]
- Siblings: [[Service Guard and Request Safety]], [[Backups and Restore]], [[Config Generator and Validation]], [[Front Door, Runtime Config and Endpoint Bridge]]
- Related: [[Drafter Slot]], [[Modes and Context Budgets]], [[Prompts, Auto Rules and Tool Precedence]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Bubba Modes and Stop]], [[Words - Models and Engine]]
- [[Index]]
