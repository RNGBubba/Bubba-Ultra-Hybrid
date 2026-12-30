# Benchmark Run Controls and Resume

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P2 and P4.
Folder: `60 Website\Benchmarks\`.

A **benchmark run** is one saved test attempt with its own run id and folder. A **run id** is the short name of the run folder. The GPU is the graphics card that runs the model. llama-swap is the local model switcher on port 8080. **Pause** stops a run at a safe point and keeps the answers saved so far. **Resume** continues from the next unsaved item. **Stop** ends the run on purpose and keeps the partial results. `scripts/benchmark_service.py` owns the active run inside the website process.

## Controls and routes

The Benchmarks page polls progress and sends control requests to the local website on port 8089:

| Action | Route | What happens |
| --- | --- | --- |
| Start per-part run | `POST /api/benchmarks/run` | Starts one per-part test or a full-system run. |
| Start or resume a public run | `POST /api/benchmarks/public/run` | Starts a public benchmark run, or resumes the paused or stopped run. |
| Public run control | `POST /api/benchmarks/public/control` | Sends pause or stop (body `{"action": "pause"}` or `{"action": "stop"}`) to the public run going now. Resume goes through `/api/benchmarks/public/run`. |
| Start or resume a diagnostic run | `POST /api/benchmarks/diagnostic/run` | Starts or resumes one of the S1 to S8 suites. |
| Read progress | `GET /api/benchmarks/progress?run=<id>` | Returns the state, counters and plain progress text. |
| List saved runs | `GET /api/benchmarks/runs` | Lists run folders on disk. |
| Compare two runs | `GET /api/benchmarks/compare?base=<id>&fine=<id>` | Shows scores and the difference; marks partial runs. |

A per-part run id matches `RUN_ID_RE`, the pattern `bm-YYYYMMDD-HHMMSS-xxxxxx`. Public runs use the prefix `pb-` and diagnostic runs use `dg-`. The page number is the item count; a long run shows progress blocks and a batch total.

## Pause, resume and stop behavior

- Pause takes effect at a safe point between items. The run state becomes `paused`. Saved answers stay on disk. The message says: "Paused at a safe point. Saved answers are kept. Press Resume to continue from the next unsaved item."
- Resume starts from the next item that has no saved answer. The progress bar starts from the real saved counters, not from zero.
- Stop marks the run `stopped` and keeps the partial results. The message says: "Stopped by choice: saved answers are kept. Press Resume to continue from the next unsaved item."
- If the stop cannot confirm that the GPU is clear, the run is marked `failed`, not `stopped`. The message explains that the GPU may still hold the model and that saved answers are kept for a later resume.
- Compare reports `partial: true` when one or both runs stopped or failed. In that case it does not show an average difference as a fair result.

## Service restart and shutdown

`WebsiteService.shutdown()` calls `cancel_active()` on the benchmark service. An active run is cancelled and saved as stopped with the text "Stopped: the website closed before this benchmark run finished. Partial results kept." On the next website start, `_mark_stale_running()` marks any run left as running by the old process as stopped instead of leaving it running forever. A new benchmark start during shutdown is refused before a run folder is made.

## One GPU job at a time

The service checks three gates before it starts a real run:

1. The stack must be ready: llama-swap and the chosen model must answer, and the GPU must be clear.
2. No other benchmark run may be active. A busy reply has `busy: true` and names the active run.
3. No fine-tune worker may be running on the GPU. A fine-tune job is reported in the same busy reply.

If the GPU is busy with another app, the reply says so plainly, carries `waiting_for_gpu: true` and returns HTTP 409. No run folder is made. A dry run skips the GPU gates and loads no model. See [[Benchmark Data, Runs and Gates]] for run folder shapes.

## Worked example: pause and resume a public run

1. Open **05 Settings > Benchmarks** and start a public benchmark with `POST /api/benchmarks/public/run`.
2. Watch `GET /api/benchmarks/progress`. The completed item count grows.
3. Send pause with `POST /api/benchmarks/public/control` and `{"action": "pause"}`.
4. The run state shows `paused`, and the run folder keeps `run.json` and the saved answers.
5. Send resume with `POST /api/benchmarks/public/run` and the run id. Only unsaved items run now.
6. Open Compare with the old run and the new base run. If either run is not complete, the page marks the compare partial.

## State diagram

```
              start
                |
                v
   +-------+  pause   +--------+  resume  +---------+
   |running|<-------->| paused |--------->| running |
   +-------+          +--------+          +---------+
     |   |                                  |     |
 stop|   | all items done                   | error
     v   v                                  v     v
 +---------+   +----------+           +---------+ +--------+
 | stopped |   | complete |           | stopped | | failed |
 +---------+   +----------+           +---------+ +--------+
     |                                      (partial results kept)
  resume -> next unsaved item
```

## Links

- Hub: [[Benchmarks Guide]]
- Siblings: [[Public Benchmarks and Published Scores]], [[Public-Style Suites]], [[Diagnostic Benchmark Suites]], [[Benchmark Judge and Honesty Rules]], [[Benchmark Data, Runs and Gates]]
- Related: [[Benchmarks]], [[Fine-tuner and Benchmarks]], [[Settings]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]
