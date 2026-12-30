# Benchmark Data, Runs and Gates

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P2 and P4.
Folder: `60 Website\Benchmarks\`.

A **gate** is a check that runs before a test starts and can refuse the start. A **run folder** is the saved folder for one benchmark run. A **run id** is the short name of that folder. A **per-part test** is one short test of one model skill, with 2 checks. The GPU is the graphics card that runs the model. `config/benchmark-tests.json` holds the 8 per-part tests. `scripts/benchmark_service.py` runs the tests, applies the gates and writes each run folder. Every run gets a new id and a new folder, so an old record is never overwritten.

## Test data: `config/benchmark-tests.json`

The file format is `bubba-benchmark-tests-v1`. It lists 8 tests, each with 2 checks. A score is the percent of checks that pass, from 0 to 100. Every test sets `requires_gpu: true`, because a real run asks llama-swap to load a model on the GPU.

| Test id | Group | Check rule keys used |
| --- | --- | --- |
| `long_read_4k` | Reading | `must_include_all`, `must_include_any`, `max_tokens` |
| `long_read_32k` | Reading | `must_include_all`, `must_include_any`, `answer_regex`, `max_tokens` |
| `code_fix` | Coding | `must_include_all`, `must_include_any` |
| `tool_json` | Tools | `must_be_json_object`, `must_include_all`, `must_include_any` |
| `memory_recall` | Memory | `exact_text`, `must_include_all` |
| `instruction_format` | Instructions | `exact_lines`, `no_digits`, `exact_text` |
| `math_steps` | Reasoning | `must_include_all`, `must_include_any` |
| `plain_chat` | Chat | `must_include_any`, `exact_text` |

The saved runs subfolder is `runs_subdir`, set to `benchmarks/runs` inside the website data folder.

## Run folder shape

The runs live under `website/data/benchmarks/runs/<run_id>/` (or the data folder chosen in first start). Run id prefixes tell the kind:

- `bm-` for a per-part run, checked against `RUN_ID_RE`.
- `pb-` for a public benchmark run.
- `dg-` for a diagnostic suite run.

| File | Holds |
| --- | --- |
| `run.json` | The saved record: format `bubba-benchmark-run-v1`, kind, model, mode, test ids, checks, score, `dry_run`, `engine`, state, times and note. |
| `run.md` | The same result as a plain Markdown table for a person to read. |
| `responses.jsonl` | One model reply per line. Real runs only; dry runs write sample lines marked `dry_run: true`. |
| `progress.json` | The live progress state while the run is active. |

Diagnostic runs also save their generated items, jobs and gold answers in the run folder. A dry run record carries `engine: "dry_run"` and a note that no model was loaded. A real run record carries `engine: "gpu"`. The record state ends as `complete`, `stopped` or `failed` (and `paused` during a paused run).

## Gates and refusals

Before a real run writes a folder, the service checks these gates:

1. **Stack ready.** llama-swap must answer and the chosen model or serving mode must be usable. A stack that is down returns `stack_not_ready: true` with a plain reason.
2. **No active benchmark.** Another benchmark run already using the GPU returns `busy: true` and names the active run.
3. **No fine-tune busy.** A running fine-tune worker also blocks a benchmark run with `busy: true`.
4. **GPU clear.** If another app holds the GPU, the reply carries `waiting_for_gpu: true` and returns HTTP 409. No run folder is made.

A dry run skips the GPU gates and creates a record marked `dry_run: true` so the page can show the flow. The API list has no delete route for benchmark runs. A saved run folder stays on disk until the owner removes it by hand.

## Worked example: inspect one saved run

```
website/data/benchmarks/runs/bm-20261230-101500-aa11bb/
  run.json         {"format": "bubba-benchmark-run-v1", "kind": "per_part",
                    "model": "bubba-4b", "dry_run": true, "engine": "dry_run",
                    "state": "complete", "score": 100, ...}
  run.md           Markdown table with each test, check and score
  responses.jsonl  sample lines only (dry run)
```

Open `run.json` to check the label first: `dry_run`, model and mode. Open `run.md` to read the table. Compare this run with another one through `GET /api/benchmarks/compare?base=<id>&fine=<id>`. A partial run makes the compare partial. See [[Benchmark Run Controls and Resume]] for pause, resume and stop.

## Flow

```
POST /api/benchmarks/run (or /public/run, /diagnostic/run)
        |
        v
gate: stack ready? no active run? no fine-tune? GPU clear?
        |
        +--> refused: busy / waiting_for_gpu (HTTP 409), no folder
        |
        v
make new run id (bm-, pb- or dg-) -> run folder
        |
        v
run tests -> write progress.json -> append responses.jsonl / items
        |
        v
write run.json + run.md (state: complete, stopped or failed)
```

## Links

- Hub: [[Benchmarks Guide]]
- Siblings: [[Benchmark Run Controls and Resume]], [[Benchmark Judge and Honesty Rules]], [[Public Benchmarks and Published Scores]], [[Public-Style Suites]], [[Diagnostic Benchmark Suites]]
- Related: [[Benchmarks]], [[Fine-tuner and Benchmarks]], [[Benchmark Run Controls and Resume]], [[API and Route Reference]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]
