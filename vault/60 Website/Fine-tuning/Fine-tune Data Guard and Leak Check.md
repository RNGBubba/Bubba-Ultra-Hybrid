# Fine-tune Data Guard and Leak Check

Status: written 2026-12-29 for vault batch 2. Level: User and Builder. Path: P2 and P3.
Folder: `60 Website\Fine-tuning\`.

A **leak** in this project means a training row that copies a public benchmark question or answer.
Training on such rows would make a later benchmark score unfair. The **leak check** compares every
dataset row with the official benchmark data before a run starts. The **data guard** refuses a bad
dataset instead of letting it through. Both live in `scripts\trainer_data.py` and are called from
`scripts\finetune_service.py`.

## What is compared

The guard reads the official files for these public benchmarks when they are on disk:

| Folder under `benchmarks\data\` | Benchmark |
| --- | --- |
| `gpqa_diamond` | GPQA Diamond |
| `mmlu_pro` | MMLU-Pro |
| `mmlu_redux` | MMLU-Redux |
| `supergpqa` | SuperGPQA |
| `ifeval` | IFEval |
| `hmmt_feb_2025`, `hmmt_nov_2025` | HMMT February and November |

The official files do **not** ship with the repo. The 6 public-style sample and manifest files
under `benchmarks\data\` are not enough for the leak check. Fetch the official data once with:

```
python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt
```

With no `--only`, the script fetches all public benchmark data, including LiveCodeBench. The data
goes under `benchmarks\data\`.

## How the guard behaves

- **Fail closed:** if the official data is missing and the guard cannot run, the dataset is refused
  with a plain `ValueError` text. The Fine-tuner page says the leak guard is not ready and shows the
  fetch command. No dataset is saved and no run starts until the guard can run.
- **Every dataset is checked:** saved datasets, pasted text, a file picked by path, and a dataset
  loaded inside a run. The guard runs on the rows before the run record is made.
- **Two kinds of match:** prompt overlap and answer overlap. The scan ignores underscore
  differences and uses near-match and coverage checks, so a lightly edited copy still matches.
- **The result is recorded:** the dataset record stores the guard result (`prompts_total`,
  `answers_total`, `version`), and a refused request returns HTTP 400 with plain words.
- **Row caps:** a dataset file is capped at 50 MiB (`max_dataset_bytes`). Pasted JSONL or JSON that
  does not parse is rejected and leaves no file on disk.

The guard code is `build_benchmark_guard`, `scan_rows_for_benchmark_overlap`,
`benchmark_data_dir` and `benchmark_data_status` in `scripts\trainer_data.py`.

## Example: leaked vs clean row

```
Leaked row (refused):
{"text": "Question: Which planet is known as the Red Planet? A) Venus B) Mars C) Jupiter D) Mercury\nAnswer: B"}

Clean row (accepted):
{"text": "TASK: Fix the loop in total(items).\nCURRENT CODE: sum = n\nUPDATED CODE: sum += n"}
```

The first row matches a public benchmark prompt and answer, so the guard refuses the whole
dataset. The second row does not match any official benchmark row, so it passes.

## Guard flow

```
dataset (saved / pasted / file path)
        |
        v
finetune_service loads the rows
        |
        v
trainer_data.build_benchmark_guard()
        |
        +-- official files missing? --> fail closed, show fetch command, refuse
        |
        v
trainer_data.scan_rows_for_benchmark_overlap(rows, guard)
        |
        +-- hit found --> HTTP 400, dataset not saved, no run folder
        |
        v
clean: save dataset record with guard totals, allow the run
```

## Leakage scan history

The six specialty datasets under `training\data\` were built in pass 66 and scanned in pass 80.
The `s1k-reasoning` set was rebuilt from 961 rows to 958 rows after three rows matched a SuperGPQA
prompt or answer. A full scan with the stronger guard found 0 hits in all six sets. The dataset
catalogue is in [[Fine-tuning Datasets]].

## Links

- [[Fine-tuner UI Guide]]
- [[Fine-tune Job Lifecycle]]
- [[Trainer Engines and Training Data Pipeline]]
- [[Fine-tuning Datasets]]
- [[Public Benchmarks and Published Scores]]
- [[Public-Style Suites]]
- [[Index]]
