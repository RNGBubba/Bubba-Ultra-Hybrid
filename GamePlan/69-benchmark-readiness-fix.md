# 69 — Benchmark readiness fix: real llama-swap health and plain causes

Date: 2026-12-25. Owner request: the owner opened the Benchmarks tab, chose the full-system run (Modes A, B, C and D, 142 checks) and the tab said "All four modes need the full stack and the GPU; not ready now: llama-swap is not running at http://127.0.0.1:8080." while llama-swap was live on the PC. He asked why. This fixes report 67 finding F1 and the wrong `/health` wording in the root README.

Scope: `scripts\service_guard.py`, `scripts\website_service.py`, `scripts\benchmark_service.py`, `scripts\finetune_bench_test.py`, root `README.md`, `START.md`, this report, `GamePlan\README.md`, and vault notes ([[Trainer Website]], [[Server and Ports]], [[Benchmarks]], [[Start Here]], [[Index]]). Not edited: `website\` files, `scripts\start_bubba.py`, `scripts\stop_bubba.py`, `scripts\finetune_service.py`, `config\`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`. No model was loaded, no training run and no GPU test were run, and no real stack was started by this pass. Pre-edit backup: `logs\pass69-pre-edit-backup.txt` PASS (slot2 rotated, date 2027-01-01, 245 files, 7,058,019 bytes; `backups\main` untouched).

## 1. The cause in the code

- `BenchmarkService.gpu_wait_state()` in `scripts\benchmark_service.py` did its own `GET {llama_swap}/health` and set `swap_online` only when the body was a JSON object with `status == "ok"`. Real llama-swap v284 answers plain text `OK` (the same fact pass 67 found for `FrontDoor`), so on the real PC `swap_online` was always False and every benchmark readiness check said "llama-swap is not running at http://127.0.0.1:8080" even when it was live.
- That parser was a third copy: `FrontDoor` already used `service_guard.swap_healthy` (port open, `/health` HTTP 200, `/running` JSON with a `running` list), and `website_service.swap_health_ok` already accepted plain `OK` or JSON `{"status":"ok"}`. `benchmark_service.py` used neither and never checked `/running` or the `/v1/models` list shape.
- The root `README.md` step 2 and `START.md` step 2 wrongly said `/health` returns `{"status":"ok"}`; the vault note [[Server and Ports]] already said body `OK`.

## 2. What changed

- **One shared probe:** `service_guard.swap_health_ok(body)` (plain `OK` or JSON `{"status":"ok"}`) and `service_guard.swap_probe(base, timeout)` (healthy `/health` plus `/running` JSON object with a `running` list) are now the one probe. `FrontDoor` keeps using `service_guard.swap_healthy(port)` (its `/health` HTTP 200 plus `/running` list check), `website_service.swap_health_ok` delegates to `sg.swap_health_ok`, and `benchmark_service.py` readiness uses `sg.swap_probe` (the same health parser and `/health` plus `/running` checks, for a base URL). The shared helpers are appended at the end of `scripts\service_guard.py` so older report line references stay valid.
- **Readiness uses it:** `benchmark_service.py` imports `service_guard` and `gpu_wait_state()` calls `sg.swap_probe(swap_base)`; then it reads `/v1/models` and requires HTTP 200, a JSON object with a `data` list of objects that each have an `id` (the live model list shape). It returns `swap_models`, `swap_models_ok` and `swap_models_empty` with the old fields.
- **True causes with plain next steps:** every reason now says what is wrong and what to do next. `full_stack_state()` and `full_system_options()` join reasons with `reason_text()` so the page line reads "… not ready now: <reason 1>; <reason 2>." without doubled full stops. A stopped front door no longer hides a busy GPU, a missing service or a training run; all true causes are listed. When the model list is empty, the per-mode "model X is not in llama-swap's model list" lines are skipped so one plain cause shows instead of noise. Another benchmark run and training/export busy reasons now have next steps; an export or embedder switch is detected from the export lock, live auto-export threads, an exporting run or a running auto-export.
- **Docs:** root `README.md` step 2 now says llama-swap v284 returns plain text `OK` (the site accepts plain `OK` or JSON `{"status":"ok"}`); `START.md` step 2 says the same. Root README stays 80 lines or fewer with 6 `##` sections (80 lines, 6 sections after the edit in `GamePlan\README.md`; root README 70 lines, 6 sections).

## 3. What the tab says now (exact)

The full-system line prefix stays `All four modes need the full stack and the GPU; not ready now: ` (or `Mode <L> full-system run needs …` / `Full-system run needs …`); the single-test line prefix stays `These tests need the GPU. They wait for the GPU and will not run now: `. The reasons are:

| Cause | Reason text (joined by `; `, line ends with `.`) |
| --- | --- |
| Front door stopped | `the front door (llama-swap) is not running at http://127.0.0.1:8080. Next step: open the 03 Models tab and press Start llama-swap, then come back here.` |
| Front door answers a bad health or `/running` shape | `the front door (llama-swap) is answering at <url> but its reply is not the llama-swap healthy reply (<error>). Next step: press Stop llama-swap then Start llama-swap on the 03 Models tab.` |
| Model list unreadable (not a `data` list of objects with `id`) | `the front door (llama-swap) is running at <url> but its model list is not readable at <url>/v1/models. Next step: press Stop llama-swap then Start llama-swap on the 03 Models tab.` |
| Model list empty | `the front door (llama-swap) is running but its model list is empty. Next step: check config/llama-swap.yaml and run python -B scripts/phase3_slot_config.py, then start the stack again with Start-Bubba.cmd.` |
| Memory, J-Space or graph service down | `<label> is not running at <url>. Next step: start the full stack with Start-Bubba.cmd, then come back here.` (labels: `memory service`, `J-Space service`, `graph service`) |
| GPU busy (use at or above 90%) | `the GPU is busy (<n>% use). Next step: wait for the current GPU job to finish, then try again.` |
| GPU low on free memory (under 256 MiB) | `the GPU has under 256 MiB free. Next step: close other GPU programs or unload a model, then try again.` |
| Training run using the GPU | `fine-tune run <id> is using the GPU (state <state>). Next step: wait for it to finish or stop it on the Fine-tuner tab, then try again.` |
| Export or embedder switch using the GPU | `a model export or embedder switch is using the GPU. Next step: wait for it to finish, then try again.` |
| Another benchmark run using the GPU | `benchmark run <id> is already using the GPU. Next step: wait for it to finish or stop it on the Benchmarks tab, then try again.` |
| No GPU reading | `no GPU reading (<error>). Next step: check the NVIDIA driver and nvidia-smi.` |
| A mode's model missing from a non-empty model list | `model <id> (Mode <L>) is not in llama-swap's model list. Next step: check config/llama-swap.yaml and run python -B scripts/phase3_slot_config.py, then restart the stack.` |

## 4. Tests added at the end of `scripts\finetune_bench_test.py` (Pass 69)

Ten checks `kw69_*`, all with temp Python fakes on free temp ports and a stubbed `ft.gpu_status`; no real stack port, model or GPU job is touched:

1. `kw69_plain_text_health_and_live_models_accepted`: fake swap answers `/health` with plain text `OK`, `/running` with `{"running":[]}` and `/v1/models` with the live model IDs from `config/llama-swap.yaml`; `gpu_wait_state()` and all four modes are ready.
2. `kw69_json_health_still_works`: the existing `FakeSwapHandler` JSON `{"status":"ok"}` answer is still accepted.
3. `kw69_stopped_front_door_exact_text`: a closed temp port gives the exact full-system, stack and single-test texts above.
4. `kw69_gpu_busy_own_text`: 96% GPU use gives its own reason and no "not running" text.
5. `kw69_training_busy_own_text`: a running fine-tune run gives its own reason, `busy` true, and the Fine-tuner next step.
6. `kw69_export_busy_own_text`: a held export lock gives its own reason and next step.
7. `kw69_service_down_own_text`: memory and graph on closed temp ports each get their own reason; J-Space (up on the fake) is not named.
8. `kw69_model_list_empty_own_text`: an empty `data` list gives exactly one plain reason.
9. `kw69_model_list_bad_shape_own_text`: `{"data":"not-a-list"}` gives the "model list is not readable" reason.
10. `kw69_readiness_fail_copy`: a temp proof script runs the new front-door readiness check; the down case passes and a ready fake makes it fail, writing a `.fail` copy in `logs\` whose `failure_summary` names `kw69_benchmark_readiness_front_door_text: FAILED` (scratch record `pass69-readiness-fail-proof.json`; the failed copy stays in `logs\`).

## 5. Checks and results

- Pre-edit backup: PASS (`logs\pass69-pre-edit-backup.txt`).
- `py_compile` on `scripts\service_guard.py`, `scripts\website_service.py`, `scripts\benchmark_service.py`, `scripts\finetune_bench_test.py`: pass. `node --check website\app.js`: pass.
- `scripts\finetune_bench_test.py` with the stack down: **PASS 225/225** (`logs\pass69-bench-test.txt`); all 10 `kw69_*` checks true. First run was 224/225: `bm_full_finetune_busy_refused` failed because the `full_stack_state` rewrite stopped adding the fine-tune busy reason when `gpu_wait_state` was stubbed ready; fixed by appending `ft_busy` again, then 225/225.
- `python -B scripts\phase9_service_guard_test.py`: **PASS 118/118**.
- `python -B scripts\phase2_vault_check.py`: **PASS** (root README 70 lines, GamePlan README 80 lines / 6 sections).

## 6. Commits and concurrent work

- Commit (1) as MrBubba (no push): code, README/START wording, this report, `GamePlan\README.md` and vault notes — commit `7b5bf98` (13 files); Commit (2) records the commit hash here and in the README pass 69 row. Only files from this pass were staged; other chat work was not touched.

## 7. What waits for the owner

- Press **Start llama-swap** on the **03 Models** tab before the full-system run. The old stack is down; the tab should now say ready only after llama-swap is live with its model list and memory, J-Space and graph are up (or name the true cause with the next step).
- A real press of Start llama-swap and the real full-system run on the RTX 3060; these were checked with fakes only. I did not open a browser to look at the tab.
