# Modes and Context Budgets

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `10 Model\`.

A **Bubba Mode** is a preset that picks the model set, reasoning level, tool rounds and
**context budget** for a request. **Context** is all the text a model can see at one time;
32k means 32,768 tokens and 256k means 262,144 tokens. A **token** is a small piece of text,
roughly part of a word. A **fallback** is the next mode the app tries when the chosen mode
model is missing or fails. Plain meanings are in [[Words - Models and Engine]].

## The four modes

`scripts/modes.py` defines the modes. `scripts/router.py` routes requests with its own
server rules; the two agree on the main sets.

| Mode | Name | Context limit | Main model set | Reasoning | Rounds | Wait hint |
| --- | --- | ---: | --- | --- | ---: | --- |
| A | Quick | 8192 (8k) | `bubba-4b` plus slot | low | 1 | 2 to 8 s |
| B | Standard | 32768 (32k) | `bubba-9b` and `bubba-4b` | low | 2 | 5 to 20 s |
| C | Deep | 262144 (256k) | `bubba-9b-long` | medium | 5 | 20 to 90 s |
| D | Max | 262144 (256k) | `bubba-9b-long`, `bubba-9b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-4b` | high | 6 | 1 to 5 min |

Mode B is the default in the mode picker. Mode D adds a self check, one retry and one
sub-agent. The llama-swap server contexts are 32768 for `bubba-4b`, `bubba-4b-coding` and
`bubba-9b`, and 262144 for `bubba-4b-256k` and `bubba-9b-long`. The slot model runs at
4096. A mode context limit is the most text that mode sends to its model.

## What it costs on this PC

These are Phase 3 and Phase 4 measurements from the benchmark notes, shown as history.
Values are whole-GPU MiB (they include about 0.5 GB of desktop programs) and RAM in GB.

| Loaded set | Whole GPU | RAM | Verdict |
| --- | ---: | ---: | --- |
| Mode A with 0.8B slot and MTP | 5810 MiB | 13.51 GB | Fits. |
| Mode B (`bubba-9b` plus `bubba-4b-coding`) | 10733 MiB | 17.60 GB | Tight, fits. |
| Mode C (`bubba-9b-long` alone) | 11339 MiB | 13.29 GB | Tight, fits; 949 MiB card free. |
| Mode D (4B 256k plus 0.8B slot router) | 10131 MiB | 12.34 GB | Fits. |

The card is a 12 GB RTX 3060. The RAM limit in the configs is 19.2 GB, which is 60% of
32 GB. The full tables are in [[Benchmarks]] and the speed notes.

## MTP on and off

**MTP** (multi-token prediction) is a small draft head that guesses tokens ahead so the main
model can check several at once. `config/ornith.json` sets MTP **on** for `bubba-9b` at 32k
and **off** for `bubba-9b-long` at 256k. At 262144 context the MTP draft cache needs about
1024 MiB more, and the pair would not fit on the 12 GB card. The 32k MTP trade-off for
Bubba 4B is still open. See [[Open Decision - 32k MTP Trade-off and Plan Fixes]] and
[[Drafter Slot]].

## Fallback order

`scripts/modes.py` sets `FALLBACK_ORDER` to D, C, B, A. If a mode model is missing or a
model call fails, the app tries the next lower mode whose model is available. A hand-picked
model sets mode Off; the mode rules are then not used and the reply says so.

## Auto pick

When the mode is Auto, `scripts/modes.py` scores the prompt with plain rules and no model
call. Code words add 30 points, reasoning words 25, technical words 25, long text 10, a
multi-step shape 3 and a question mark 2. A simple greeting subtracts 5. Below 15 is Mode A
Quick, 15 to 35 is Mode B Standard and above 35 is Mode C Deep. Mode D is picked by hand.
See [[Router and Mode Selection]] and [[Prompts, Auto Rules and Tool Precedence]].

## Example: three prompt-to-mode choices

| Prompt | Shape | Mode |
| --- | --- | --- |
| "What is the capital of France?" | Simple question, few tokens | A Quick, `bubba-4b` plus slot |
| "Refactor a 12-file Python repository ... update imports and tests" | Code words, moderate length, under 32k | B Standard, `bubba-4b-coding` plus `bubba-9b` |
| "Do a full multi-file repository refactor with this 40000-token log ..." | Code words, over 32k | C Deep, `bubba-9b-long` |
| "Read this 60000-token report and answer the question at the end." | Long read over 32k | D Max, `bubba-4b-256k` plus slot router |

## Flow

```
prompt + context size
      |
      v
scripts/modes.py (Auto score) or hand-picked mode
      |
      v
Mode A -> bubba-4b + bubba-slot (main-4k, 32k server / 8k mode)
Mode B -> bubba-4b-coding + bubba-9b (coding-short, 32k)
Mode C -> bubba-9b-long (ornith-long, 256k)
Mode D -> bubba-4b-256k + bubba-slot-256k (main-256k, 256k)
      |
      v
model missing or failed? try D -> C -> B -> A
```

## Links

- Hub: [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Engine]]
- Siblings: [[Model Lineup and Front-Door IDs]], [[GGUF, KV Cache and Quantization]]
- Related: [[Ornith - Bubba 9B]], [[Router and Mode Selection]], [[Bubba Modes and Stop]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]], [[Benchmarks]], [[Words - Models and Engine]]
- [[Index]]
