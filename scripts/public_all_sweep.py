#!/usr/bin/env python3
"""Pass 95: the "All benchmarks (one after another)" public benchmark sweep.

One press of Run public benchmark with All benchmarks picked runs every runnable
benchmark that has official data on disk, one after another, in the dropdown order
(GPQA Diamond, MMLU-Pro, MMLU-Redux 2.0, SuperGPQA, IFEval, HMMT February 2025,
HMMT November 2025). Each benchmark saves its own child run (own run id and folder)
so card E's chart and compare tables pick it up like any single run. The sweep keeps
its own run record and progress bar over the whole sweep. Between benchmarks and
between modes llama-swap unloads the last models and /running must be empty (GPU
clear) before the next loads. No score is combined across benchmarks: the sweep
score stays None and every benchmark keeps its own score.
"""
import hashlib
import json
import time

import public_bench as pb
import public_suites as ps
from benchmark_service import (BenchmarkBusy, BenchmarkCancelled, FULL_MODE_ORDER,
                               PUBLIC_JUDGE_OFF, PUBLIC_STOP_MESSAGE, PublicBenchPaused, PublicBenchStopped,
                               RunProgress, atomic_json, norm_variant, now_iso, public_problems_left,
                               public_stop_message, public_stop_unload_error, read_json)


def available_benches(service):
    """Every runnable public benchmark and public-style suite with data on disk, in fixed order."""
    status = pb.dataset_status(service.public_data_dir)
    out = []
    for b in pb.BENCHMARKS:
        if not b.get("runnable"):
            continue
        st = status.get(b["id"]) or {}
        if st.get("present"):
            out.append(b)
    for s in ps.suite_payload(service.root, service.public_data_dir):
        if s.get("runnable") and s.get("data_present"):
            out.append({"id": s["id"], "title": s["title"], "category": s.get("category") or "",
                        "runnable": True, "public_suite": True})
    return out


def batch_total_from_children(children):
    """Score an All-benchmarks batch from the completed per-suite results, labelled as a batch total."""
    kids = [c for c in (children or []) if isinstance(c, dict)]
    done = [c for c in kids if c.get("state") == "complete" and isinstance(c.get("score"), (int, float))]
    items_total = sum(int(c.get("items_total") or 0) for c in done)
    correct = sum(int(c.get("correct") or 0) for c in done)
    score = round(100.0 * correct / items_total, 2) if (done and items_total > 0) else None
    return {
        "label": "Batch total", "score": score, "correct": correct, "items_total": items_total,
        "suites_scored": len(done), "suites_total": len(kids), "partial": len(done) < len(kids),
        "note": ("Batch total = all correct items across the completed suite results divided by all their items. "
                 "This is a batch total, not one suite's score; each suite keeps its own score from its own run id."),
    }


def _not_ready(err):
    return {"ok": False, "stack_not_ready": True, "busy": False, "error": err, "reasons": [err],
            "dry_run_available": False, "note": "Nothing ran and no run record was made."}


def start_public_all(service, body):
    """Validate and start (or resume) a sweep of all runnable public benchmarks with data on disk."""
    size = str(body.get("size") or "quick").strip().lower()
    if size not in ("quick", "full"):
        raise ValueError("size must be quick or full")
    raw_cfg = body.get("configuration")
    if raw_cfg in (None, ""):
        configuration = "model_only"
    else:
        configuration = pb.normalize_configuration(raw_cfg)
        if not configuration:
            raise ValueError("configuration must be full_stack or model_only")
    full_stack = configuration == "full_stack"
    defs = None
    mode = ""
    active_letter = ""
    if full_stack:
        defs = service.mode_defs()
        if not defs.get("ok"):
            return _not_ready(defs.get("error") or "mode definitions are missing")
        raw_mode = body.get("mode")
        m_txt = str(raw_mode or "").strip()
        if m_txt.lower() in ("", "active"):
            active_letter = service._active_mode(defs)
            if not active_letter:
                raise ValueError("no serving mode is active right now and no mode was chosen; pick Mode A, B, C or D")
            mode = active_letter
        elif m_txt.lower() == "all":
            mode = "all"
        elif len(m_txt) == 1 and m_txt.upper() in FULL_MODE_ORDER:
            mode = m_txt.upper()
        else:
            raise ValueError(f"mode must be A, B, C or D for a full stack run, got {raw_mode!r}")
        if mode == "all":
            model = "all four modes"
            if service.chat_models:
                bad = [defs["modes"][l]["primary"] for l in FULL_MODE_ORDER
                       if defs["modes"][l]["primary"] not in service.chat_models]
                if bad:
                    return _not_ready(
                        f"model(s) {', '.join(bad)} for the all-four-modes run are not in the site chat model list "
                        f"({', '.join(service.chat_models)}). Next step: check website.json chat_models and "
                        "config/llama-swap.yaml, then restart the stack.")
        else:
            model = str(defs["modes"][mode]["primary"])
            if service.chat_models and model not in service.chat_models:
                return _not_ready(
                    f"model {model} for Mode {mode} is not in the site chat model list ({', '.join(service.chat_models)}). "
                    "Next step: check website.json chat_models and config/llama-swap.yaml, then restart the stack.")
    else:
        model = str(body.get("model") or "").strip()[:120]
        if not model:
            raise ValueError("pick a model id from the front door list")
    raw_label = body.get("label")
    label = raw_label.strip()[:160] if isinstance(raw_label, str) else ""
    variant = norm_variant(body.get("variant"))
    resume_id = body.get("resume_run_id")
    resume_id = str(resume_id).strip() if resume_id not in (None, "") else None
    if resume_id and not pb.PB_RUN_ID_RE.match(resume_id):
        raise ValueError("resume_run_id is not valid")
    benches = available_benches(service)
    if not benches:
        raise ValueError("No runnable public benchmark dataset is on disk yet. Run the fetch script: "
                         "python -B scripts/fetch_public_benchmarks.py")
    resume_rec = None
    if resume_id:
        rd = service.public_runs_dir / resume_id
        resume_rec = read_json(rd / "run.json")
        if (not isinstance(resume_rec, dict) or resume_rec.get("kind") != "public_bench"
                or resume_rec.get("benchmark") != "all"):
            raise FileNotFoundError(f"all-benchmarks sweep run not found: {resume_id}")
        if resume_rec.get("state") not in ("paused", "stopped", "failed"):
            raise ValueError("only a paused, stopped or failed all-benchmarks sweep can be resumed")
        saved_cfg = pb.run_configuration(resume_rec)
        same_what = (resume_rec.get("size") == size and saved_cfg == configuration
                     and (full_stack or str(resume_rec.get("model") or "") == model)
                     and (not full_stack or str(resume_rec.get("mode") or "") == mode))
        if not same_what:
            if configuration == "model_only" and saved_cfg == "model_only":
                raise ValueError("resume needs the same size and model as the saved all-benchmarks sweep")
            raise ValueError("resume needs the same size, configuration and mode as the saved all-benchmarks sweep")
    if full_stack:
        if not callable(service.stack_chat):
            return _not_ready("the full BubbaAI stack chat path is not connected, so a full stack run cannot start. "
                              "Next step: start the stack with Start-Bubba.cmd and open the site from it.")
        stack = service.full_stack_state(list(FULL_MODE_ORDER) if mode == "all" else [mode])
        if not stack.get("ready"):
            return {"ok": False, "stack_not_ready": True, "busy": bool(stack.get("busy")),
                    "error": stack.get("message"),
                    "reasons": stack.get("reasons") or [stack.get("message") or "the stack is not ready"],
                    "gpu": stack.get("gpu"), "services": stack.get("services"), "dry_run_available": False,
                    "note": "Nothing ran and no run record was made."}
    else:
        wait = service.gpu_wait_state()
        if not wait.get("ready"):
            return {"ok": False, "stack_not_ready": True, "busy": False, "error": wait.get("message"),
                    "reasons": wait.get("reasons") or [wait.get("message") or "GPU is not ready"],
                    "gpu": wait.get("gpu"), "dry_run_available": False,
                    "note": "Nothing ran and no run record was made."}
        listed = service.known_models()
        if model not in listed:
            err = (f"model {model!r} is not in the llama-swap model list"
                   + (f" ({', '.join(listed[:8])})" if listed else " (the list is empty)")
                   + ". Next step: pick a listed model id or start llama-swap on the 04 Models tab.")
            return {"ok": False, "stack_not_ready": True, "busy": False, "error": err, "reasons": [err],
                    "note": "Nothing ran and no run record was made."}
    service.public_runs_dir.mkdir(parents=True, exist_ok=True)
    if resume_rec:
        run_id = resume_id
        run_dir = service.public_runs_dir / run_id
        created = resume_rec.get("created") or now_iso()
    else:
        run_id = service._new_public_run_id()
        run_dir = service.public_runs_dir / run_id
        created = now_iso()
    try:
        service._register_run(run_id, False)
    except BenchmarkBusy as e:
        return {"ok": False, "busy": True,
                "error": f"Another run is already using the GPU: {e}. Wait for it to finish; "
                         "nothing ran and no run record was made.",
                "reasons": [str(e)], "dry_run_available": False,
                "note": "Nothing ran and no run record was made."}
    service._public_control_begin(run_id)
    t0 = time.perf_counter()
    try:
        return run_public_all(service, benches=benches, size=size, configuration=configuration,
                              full_stack=full_stack, defs=defs, mode=mode, active_letter=active_letter,
                              model=model, label=label, variant=variant, resume_rec=resume_rec,
                              run_id=run_id, run_dir=run_dir, created=created, t0=t0)
    except Exception:
        # Pass 142w: release the GPU lock and control entry when planning or setup fails.
        service._public_control_end(run_id)
        with service._active_cond:
            service._active.discard(run_id)
            service._active_gpu.discard(run_id)
            service._active_cond.notify_all()
        raise


def run_public_all(service, benches, size, configuration, full_stack, defs, mode, active_letter,
                   model, label, variant, resume_rec, run_id, run_dir, created, t0):
    """Run every available benchmark in order, saving one child run per benchmark and one sweep run."""
    letters = list(FULL_MODE_ORDER)
    step_modes = letters if (full_stack and mode == "all") else ([mode] if full_stack else [""])
    all_modes = len(step_modes) > 1
    n_benches = len(benches)
    created_iso = now_iso()
    meta = dict(service.stack_meta or {})
    status = pb.dataset_status(service.public_data_dir)
    saved_children = {}
    if resume_rec:
        for ch in resume_rec.get("children") or []:
            if isinstance(ch, dict) and ch.get("benchmark"):
                saved_children[ch["benchmark"]] = dict(ch)
    plans = []
    total_checks = 0
    for bi, bench in enumerate(benches, 1):
        bid = bench["id"]
        items = pb.load_items(bid, service.public_data_dir)
        if not items:
            raise ValueError(f"the {bench['title']} dataset has no items")
        picked, sample_info = pb.sample_items(bid, items, size)
        n = len(picked)
        dstat = status.get(bid) or {}
        try:
            man_sha = hashlib.sha256((service.public_data_dir / bid / "manifest.json").read_bytes()).hexdigest()
        except Exception:
            man_sha = ""
        if ps.is_suite(bid):
            scorer_name = ps.suite_by_id(bid).get("scorer_name") or "public-style suite scorer"
        elif bid == "ifeval":
            scorer_name = "IFEval official strict prompt-level accuracy (google-research instruction_following_eval)"
        elif bid.startswith("hmmt_"):
            scorer_name = "HMMT boxed final answer match"
        else:
            scorer_name = "multiple-choice answer letter exact match"
        prev_child = saved_children.get(bid) or {}
        raw_child_id = str(prev_child.get("run_id") or "")
        prev_rec = None
        if resume_rec and raw_child_id and pb.PB_RUN_ID_RE.match(raw_child_id):
            prev_rec = read_json(service.public_runs_dir / raw_child_id / "run.json")
            if not isinstance(prev_rec, dict):
                prev_rec = None
        same_child = bool(prev_rec and prev_rec.get("benchmark") == bid and prev_rec.get("size") == size
                          and pb.run_configuration(prev_rec) == configuration
                          and (all_modes or not full_stack or str(prev_rec.get("mode") or "") == step_modes[0]))
        if not same_child:
            prev_rec = None
            raw_child_id = ""
        prev_steps = {}
        done_ids = {m: set() for m in step_modes}
        prior_done = {m: 0 for m in step_modes}
        prior_correct = {m: 0 for m in step_modes}
        prior_tools = {"items": 0, "items_attached": 0, "items_called": 0, "calls": 0}
        if prev_rec:
            if full_stack and all_modes:
                for sm in (prev_rec.get("sweep") or {}).get("modes") or []:
                    if isinstance(sm, dict) and sm.get("mode") in step_modes:
                        prev_steps[sm["mode"]] = dict(sm)
            rows_path = service.public_runs_dir / raw_child_id / "responses.jsonl"
            try:
                with open(rows_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        row = json.loads(line)
                        iid = row.get("item_id")
                        tag = str(row.get("mode") or "") if (full_stack and all_modes) else step_modes[0]
                        if tag in done_ids and iid and iid not in done_ids[tag]:
                            done_ids[tag].add(iid)
                            prior_done[tag] += 1
                            prior_correct[tag] += 1 if row.get("correct") else 0
                            st_row = row.get("stack") if isinstance(row.get("stack"), dict) else None
                            if st_row is not None:
                                prior_tools["items"] += 1
                                if st_row.get("tools_attached"):
                                    prior_tools["items_attached"] += 1
                                if st_row.get("tool_call_count"):
                                    prior_tools["items_called"] += 1
                                prior_tools["calls"] += int(st_row.get("tool_call_count") or 0)
            except FileNotFoundError:
                pass
        step_done = {}
        for sm in step_modes:
            if not prev_rec:
                step_done[sm] = False
            elif all_modes:
                ent = prev_steps.get(sm) or {}
                res = ent.get("result") if isinstance(ent.get("result"), dict) else {}
                step_done[sm] = (ent.get("state") == "complete" and isinstance(res.get("score"), (int, float))
                                 and int(res.get("items_done") or 0) >= n)
            else:
                mode_ok = (not full_stack) or str(prev_rec.get("mode") or "") == sm
                step_done[sm] = (prev_rec.get("state") == "complete" and mode_ok
                                 and isinstance(prev_rec.get("score"), (int, float))
                                 and int(prev_rec.get("items_done") or 0) >= n)
        total_checks += n * len(step_modes)
        plans.append({"bench": bench, "bid": bid, "index": bi, "items": items, "picked": picked,
                      "sample_info": sample_info, "n": n, "dstat": dstat, "man_sha": man_sha,
                      "scorer_name": scorer_name, "child_id": raw_child_id, "prev_rec": prev_rec,
                      "prev_steps": prev_steps, "done_ids": done_ids, "prior_done": prior_done,
                      "prior_correct": prior_correct, "prior_tools": prior_tools, "step_done": step_done})
    resumed_from = sum(sum(p["prior_done"].values()) for p in plans) if resume_rec else 0
    if full_stack and mode == "all":
        run_label = "Bubba 4B, full stack, all benchmarks, all four modes (A, B, C, D)"
    elif full_stack:
        run_label = f"Bubba 4B, full stack, all benchmarks, Mode {mode}"
    else:
        run_label = pb.run_label({"configuration": "model_only", "model": model}) + ", all benchmarks"
    bench_progress = []
    children = []
    for plan in plans:
        n = plan["n"]
        done_all = all(plan["step_done"].values())
        entries = {sm: {"state": "complete" if plan["step_done"][sm] else "waiting",
                        "items_done": plan["prior_done"][sm], "correct": plan["prior_correct"][sm]}
                   for sm in step_modes}
        score0 = None
        if done_all:
            if plan["prev_rec"] and isinstance(plan["prev_rec"].get("score"), (int, float)):
                score0 = float(plan["prev_rec"]["score"])
            else:
                score0 = round(100.0 * sum(plan["prior_correct"].values()) / max(1, n * len(step_modes)), 2)
        bp = {"id": plan["bid"], "title": plan["bench"]["title"], "index": plan["index"],
              "steps_total": len(step_modes), "items_per_step": n,
              "items_total": n * len(step_modes),
              "items_done": sum(plan["prior_done"].values()),
              "correct": sum(plan["prior_correct"].values()),
              "state": "complete" if done_all else "waiting",
              "score": score0, "run_id": plan["child_id"] or None, "error": None, "modes": entries}
        bench_progress.append(bp)
        ch = {"benchmark": plan["bid"], "benchmark_title": plan["bench"]["title"],
              "run_id": plan["child_id"] or None, "state": bp["state"], "score": score0,
              "correct": bp["correct"], "items_done": bp["items_done"], "items_total": bp["items_total"],
              "size": size, "configuration": configuration,
              "mode": (mode if full_stack else ""), "error": None,
              "run_file": (str(service.public_runs_dir / plan["child_id"] / "run.json")
                           if plan["child_id"] else "")}
        children.append(ch)
    prog_extra = {
        "all_sweep": True, "benchmarks": bench_progress,
        "benchmarks_done": sum(1 for b in bench_progress if b.get("state") == "complete"),
        "benchmarks_total": n_benches,
        "order": [b["id"] for b in benches], "order_titles": [b["title"] for b in benches],
        "current_benchmark": "", "current_benchmark_title": "",
        "current_benchmark_index": 0, "current_mode": "", "current_mode_name": "",
        "size": size, "size_label": pb.size_label(size),
        "configuration": configuration, "configuration_label": pb.CONFIG_LABELS[configuration],
        "mode": (mode if full_stack else ""),
        "mode_label": ("All four modes (A, B, C, D)" if (full_stack and mode == "all")
                       else (f"Mode {mode}: {defs['modes'][mode]['name']}" if full_stack else "Model only")),
        "mode_names": ({l: defs["modes"][l]["name"] for l in letters} if (full_stack and mode == "all") else {}),
        "sweep": False,
        "note": ("All benchmarks, one after another. Each benchmark saves its own run id; the sweep links them "
                 "and shows a batch total from the per-suite results, labelled as a batch total."),
    }
    prog = RunProgress(run_dir, run_id, "public_bench", total_checks, n_benches, modes=[],
                       mode=(mode if full_stack else ""), dry_run=False, model=model, label=label,
                       extra=prog_extra)
    prog.extra = prog_extra  # keep the live sweep counters and the progress file in step
    service._public_control_attach(run_id, prog)
    if resume_rec:
        prior_done_total = sum(sum(p["prior_done"].values()) for p in plans)
        prior_correct_total = sum(sum(p["prior_correct"].values()) for p in plans)
        prior_steps_done = sum(1 for p in plans for sm in step_modes if p["step_done"][sm])
        prog.seed_prior(prior_done_total, prior_correct_total, modes=None, tests_done=prior_steps_done)

    def _parent_record(state="running", error=None):
        kids_list = [dict(c) for c in children]
        bt = batch_total_from_children(kids_list)
        items_done_n = sum(int(c.get("items_done") or 0) for c in kids_list)
        prog_extra["batch_total"] = bt
        prog_extra["batch_total_score"] = bt["score"]
        prog_extra["batch_total_partial"] = bt["partial"]
        prog_extra["batch_total_label"] = bt["label"]
        prog_extra["batch_suites_done"] = bt["suites_scored"]
        prog_extra["batch_suites_total"] = bt["suites_total"]
        prog_extra["remaining"] = max(0, total_checks - items_done_n)
        return {
            "format": "bubba-public-benchmark-all-sweep-v1", "kind": "public_bench",
            "run_id": run_id, "created": created, "updated": now_iso(),
            "date": ((resume_rec or {}).get("date") or created_iso.replace("T", " ")),
            "benchmark": "all", "benchmark_title": "All benchmarks", "category": "",
            "size": size,
            "sample": {"size": size, "is_sample": size == "quick",
                       "seed": pb.QUICK_SEED if size == "quick" else None, "label": pb.size_label(size),
                       "note": ("Each benchmark uses its own fixed-seed Quick sample size; see each child run."
                                if size == "quick" else "")},
            "configuration": configuration, "configuration_label": pb.CONFIG_LABELS[configuration],
            "run_label": run_label, "mode": (mode if full_stack else ""),
            "mode_name": ("All four modes (A, B, C, D)" if (full_stack and mode == "all")
                          else (defs["modes"][mode]["name"] if full_stack else "")),
            "mode_model": model, "mode_parts": [], "mode_group": "", "active_mode": "",
            "model": model, "variant": variant, "quant": None,
            "quant_note": "llama-swap serves the configured model file for each model id; the runner does not load or inspect the file.",
            "thinking": True,
            "sampling": {"temperature": 0, "seed": 42, "pass_at": 1, "max_tokens": None,
                         "top_p": "model default",
                         "cache_prompt": bool(meta.get("cache_prompt")) if full_stack else False,
                         "chat_template_kwargs": {"enable_thinking": True}},
            "settings": {"configuration": configuration, "mode": (mode if full_stack else ""),
                         "order": [b["id"] for b in benches],
                         "between_benchmarks": "llama-swap /api/models/unload, then /running polled until empty (GPU clear)",
                         "between_modes": ("llama-swap /api/models/unload, then /running polled until empty (GPU clear)"
                                           if (full_stack and mode == "all") else ""),
                         "thinking": True, "temperature": 0, "seed": 42, "pass_at": 1, "history": "none"},
            "prompt_style": (("Each benchmark's own official prompt as the user message through the site chat path "
                              "(its system prompt, tools and memory recall apply)") if full_stack
                             else "Each benchmark's own official prompt, zero-shot, with the answer-format line from the model card"),
            "context": {"sent": None, "note": ("Each benchmark runs with the mode's context size set in "
                                                "config/llama-swap.yaml; each child run records the exact settings it used.")},
            "scorer": {"name": "each suite's own code scorer, one by one",
                       "version": pb.SCORER_VERSION, "official": False,
                       "note": ("Code scorer on every suite always. No judge pass is added to public runs (judge off, "
                                "W/O Judge only). The batch total is labelled as a batch total, not one suite's score.")},
            "judge": dict(PUBLIC_JUDGE_OFF),
            "project_commit": service._git_commit(),
            "dataset": {"revision": "", "manifest_sha256": "", "item_count": total_checks,
                        "source_url": "", "licence": "see each child run"},
            "label": label, "resumed_from": resumed_from,
            "state": state, "error": error,
            "items_done": items_done_n,
            "items_total": total_checks,
            "correct": sum(int(c.get("correct") or 0) for c in kids_list),
            "score": None, "partial_score": None,
            "batch_total": bt, "remaining": max(0, total_checks - items_done_n),
            "score_note": ("Each suite keeps its own score from its own run id. The batch total is labelled "
                           "separately as a batch total, not one suite's score."),
            "order": [b["id"] for b in benches], "order_titles": [b["title"] for b in benches],
            "children": kids_list,
            "all_sweep": True, "results": [],
            "note": ("All benchmarks, one after another in the order listed. Each benchmark saves its own run id; "
                     "this sweep lists them under children and each child run.json has sweep_run_id set to this sweep "
                     "run id. The batch total is a batch total from the per-suite results, not one suite's score."),
            "responses_file": "", "progress_file": str(run_dir / "progress.json"),
            "run_file": str(run_dir / "run.json"),
            "elapsed_s": (round(time.perf_counter() - t0, 3) if state != "running" else None),
            "timings": [],
        }

    record = _parent_record("running", None)
    state = "failed"

    try:
        service._save_public_run(run_dir, record)
        have_prev_step = bool(resume_rec)
        prev_mode_tag = "the saved run" if resume_rec else ""
        for pi, plan in enumerate(plans):
            service._check_cancel()
            service._public_control_point(run_id)
            bench = plan["bench"]
            bid = plan["bid"]
            title = bench["title"]
            n = plan["n"]
            bp = bench_progress[pi]
            ch = children[pi]
            if all(plan["step_done"].values()):
                prev_mode_tag = (step_modes[-1] if full_stack else "model only")
                have_prev_step = True
                continue
            if not plan["child_id"]:
                plan["child_id"] = service._new_public_run_id()
            child_id = plan["child_id"]
            child_dir = service.public_runs_dir / child_id
            prev_rec = plan["prev_rec"]
            child_created = (prev_rec or {}).get("created") or now_iso()
            bp["run_id"] = child_id
            ch["run_id"] = child_id
            ch["run_file"] = str(child_dir / "run.json")
            if full_stack:
                if all_modes:
                    one_mode = "all"
                    mode_name_c = "All four modes (A, B, C, D)"
                    mode_model_c = "all four modes"
                    model_c = "all four modes"
                    mode_parts_c = []
                    mode_group_c = ""
                    active_letter_c = ""
                    child_run_label = "Bubba 4B, full stack, all four modes (A, B, C, D)"
                    settings_c = {
                        "configuration": "full_stack", "mode": "all", "modes": letters,
                        "mode_names": {l: defs["modes"][l]["name"] for l in letters}, "mode_order": letters,
                        "models": {l: defs["modes"][l]["primary"] for l in letters},
                        "mode_parts": {l: list(defs["modes"][l]["members"]) for l in letters},
                        "mode_groups": {l: defs["modes"][l]["group"] for l in letters},
                        "between_modes": "llama-swap /api/models/unload, then /running polled until empty (GPU clear)",
                        "thinking": True, "temperature": 0, "seed": 42, "pass_at": 1,
                        "max_tokens": pb.max_tokens_for(bid), "top_p": "model default",
                        "tool_selection": "auto (the same keyword pick the chat box uses)",
                        "max_tool_rounds": meta.get("max_tool_rounds"), "cache_prompt": meta.get("cache_prompt"),
                        "history": "none", "session": f"public-bench-{run_id}-{bid}-<mode>",
                        "chat_path": meta.get("path") or "WebsiteService.chat",
                        "system_prompt_source": meta.get("prompts_file") or "config/website-prompts.json",
                    }
                    prompt_style_c = ("The official benchmark prompt as the user message through the site chat path (its system "
                                      "prompt, tools and memory recall apply) with the answer-format line recommended on the Qwen model card")
                    ctx_note_c = ("No context override is sent to llama-swap; each mode's group applies the context size set in "
                                  "config/llama-swap.yaml. The site chat path adds its system prompt and, when a tool service is "
                                  "auto-picked, that service's tool schemas and tool results to the messages.")
                else:
                    md = defs["modes"][mode]
                    one_mode = mode
                    mode_name_c = md["name"]
                    mode_model_c = str(md["primary"])
                    model_c = str(md["primary"])
                    mode_parts_c = list(md["members"])
                    mode_group_c = md["group"]
                    active_letter_c = active_letter
                    child_run_label = f"Bubba 4B, full stack, Mode {mode}"
                    settings_c = {
                        "configuration": "full_stack", "mode": mode, "mode_name": md["name"],
                        "model": model_c, "mode_parts": mode_parts_c, "mode_group": mode_group_c,
                        "thinking": True, "temperature": 0, "seed": 42, "pass_at": 1,
                        "max_tokens": pb.max_tokens_for(bid), "top_p": "model default",
                        "tool_selection": "auto (the same keyword pick the chat box uses)",
                        "max_tool_rounds": meta.get("max_tool_rounds"), "cache_prompt": meta.get("cache_prompt"),
                        "history": "none", "session": f"public-bench-{run_id}-{bid}",
                        "chat_path": meta.get("path") or "WebsiteService.chat",
                        "system_prompt_source": meta.get("prompts_file") or "config/website-prompts.json",
                    }
                    prompt_style_c = ("The official benchmark prompt as the user message through the site chat path (its system "
                                      "prompt, tools and memory recall apply) with the answer-format line recommended on the Qwen model card")
                    ctx_note_c = ("No context override is sent to llama-swap; the mode's group applies the context size set in "
                                  "config/llama-swap.yaml. The site chat path adds its system prompt and, when a tool service is "
                                  "auto-picked, that service's tool schemas and tool results to the messages.")
            else:
                one_mode = ""
                mode_name_c = ""
                mode_model_c = model
                model_c = model
                mode_parts_c = []
                mode_group_c = ""
                active_letter_c = ""
                child_run_label = pb.run_label({"configuration": "model_only", "model": model})
                settings_c = {
                    "configuration": "model_only", "model": model, "thinking": True, "temperature": 0,
                    "seed": 42, "pass_at": 1, "max_tokens": pb.max_tokens_for(bid), "top_p": "model default",
                    "cache_prompt": False, "history": "none", "tools": "none",
                    "system_prompt": "none (the official prompt only)",
                    "chat_path": "llama-swap /v1/chat/completions directly",
                }
                prompt_style_c = "zero-shot with the answer-format line recommended on the Qwen model card"
                ctx_note_c = "No context override is sent; llama-swap applies the context size configured for its model group."
            child_record = {
                "format": "bubba-public-benchmark-run-v2", "kind": "public_bench",
                "run_id": child_id, "created": child_created, "updated": now_iso(),
                "date": child_created.replace("T", " "),
                "benchmark": bid, "benchmark_title": title, "category": bench.get("category") or "",
                "size": size, "sample": dict(plan["sample_info"]),
                "configuration": configuration, "configuration_label": pb.CONFIG_LABELS[configuration],
                "run_label": child_run_label, "mode": one_mode, "mode_name": mode_name_c,
                "mode_model": mode_model_c, "mode_parts": mode_parts_c, "mode_group": mode_group_c,
                "active_mode": active_letter_c, "model": model_c, "variant": variant, "quant": None,
                "quant_note": "llama-swap serves the configured model file for this model id; the runner does not load or inspect the file.",
                "thinking": True,
                "sampling": {"temperature": 0, "seed": 42, "pass_at": 1, "max_tokens": pb.max_tokens_for(bid),
                             "top_p": "model default",
                             "cache_prompt": bool(full_stack and settings_c.get("cache_prompt")),
                             "chat_template_kwargs": {"enable_thinking": True}},
                "settings": settings_c, "prompt_style": prompt_style_c,
                "context": {"sent": None, "note": ctx_note_c},
                "scorer": {"name": plan["scorer_name"],
                           "version": ps.VERSION if ps.is_suite(bid) else pb.SCORER_VERSION,
                           "official": not ps.is_suite(bid),
                           "note": bench.get("scoring") or ""},
                "project_commit": service._git_commit(),
                "dataset": {"revision": plan["dstat"].get("revision") or "",
                            "manifest_sha256": plan["man_sha"], "item_count": len(plan["items"]),
                            "source_url": plan["dstat"].get("source_url") or "",
                            "licence": plan["dstat"].get("licence") or ""},
                "label": label, "resumed_from": (sum(plan["prior_done"].values()) if prev_rec else 0),
                "sweep_run_id": run_id, "sweep_index": pi + 1, "sweep_total": n_benches,
                "sweep_mode_index": (0 if all_modes else 1), "sweep_mode_total": len(step_modes),
                "state": "running", "error": None,
                "items_done": sum(int(plan["prior_done"][sm]) for sm in step_modes),
                "items_total": n * len(step_modes),
                "correct": sum(int(plan["prior_correct"][sm]) for sm in step_modes),
                "score": None, "partial_score": None,
                "score_note": ("Quick sample: not comparable with the leaderboard." if plan["sample_info"].get("is_sample") else ""),
                "tool_use": ({"items": 0, "items_attached": 0, "items_called": 0, "calls": 0} if full_stack else None),
                "responses_file": str(child_dir / "responses.jsonl"),
                "progress_file": str(child_dir / "progress.json"),
                "elapsed_s": None, "timings": [],
            }
            if ps.is_suite(bid):
                sdef = ps.suite_by_id(bid)
                child_record["public_suite"] = True
                child_record["spec_version"] = sdef.get("spec_version") or ""
                child_record["suite_limits"] = sdef.get("limits") or ""
                child_record["suite_help"] = sdef.get("help") or ""
                child_record["suite_sources"] = list(sdef.get("source_urls") or [])
                child_record["sample"]["note"] = sdef.get("data_note") or ""
            if full_stack and all_modes:
                child_record["sweep"] = {"order": letters, "modes": [], "results": [],
                                          "note": "Mode A, then B, then C, then D in one run. Between modes the last mode's models are "
                                                  "unloaded through llama-swap and /running is checked empty (GPU clear) before the next "
                                                  "mode loads. One result per mode is saved in this run; a failed mode is marked "
                                                  "failed with its plain reason and the sweep carries on."}
                child_record["results"] = []
            step_entries = {}
            step_modes_for_bench = step_modes
            if all_modes:
                for sm in letters:
                    ld = defs["modes"][sm]
                    prior_entry = plan["prev_steps"].get(sm) or {}
                    prior_res = prior_entry.get("result") if isinstance(prior_entry.get("result"), dict) else {}
                    ent = {"mode": sm, "mode_name": ld["name"], "mode_model": ld["primary"],
                           "mode_parts": list(ld["members"]), "mode_group": ld["group"],
                           "state": "waiting", "error": None, "stack_load": prior_entry.get("stack_load"),
                           "unload_before": prior_entry.get("unload_before"), "items_total": n,
                           "items_done": plan["prior_done"][sm], "correct": plan["prior_correct"][sm],
                           "score": None,
                           "partial_score": (round(100.0 * plan["prior_correct"][sm] / max(1, n), 2)
                                             if plan["prior_done"][sm] else None),
                           "result": None}
                    if (prior_res.get("state") == "complete" and isinstance(prior_res.get("score"), (int, float))
                            and int(prior_res.get("items_done") or 0) >= n):
                        ent["state"] = "complete"
                        ent["score"] = float(prior_res["score"])
                        ent["partial_score"] = float(prior_res["score"])
                        ent["result"] = dict(prior_res)
                    elif prior_res.get("state") == "failed":
                        ent["state"] = "failed"
                        ent["error"] = prior_res.get("error")
                        ent["result"] = dict(prior_res)
                    step_entries[sm] = ent
            else:
                sm0 = step_modes[0]
                ent = {"mode": sm0, "mode_name": (defs["modes"][mode]["name"] if full_stack else ""),
                       "mode_model": model, "mode_parts": [], "mode_group": "", "state": "waiting",
                       "error": None, "stack_load": None, "unload_before": None, "items_total": n,
                       "items_done": plan["prior_done"][sm0], "correct": plan["prior_correct"][sm0],
                       "score": None,
                       "partial_score": (round(100.0 * plan["prior_correct"][sm0] / max(1, n), 2)
                                         if plan["prior_done"][sm0] else None),
                       "result": None}
                if prev_rec and plan["step_done"][sm0]:
                    ent["state"] = "complete"
                    ent["score"] = float(prev_rec.get("score"))
                    ent["partial_score"] = float(prev_rec.get("score"))
                    ent["items_done"] = int(prev_rec.get("items_done") or ent["items_done"])
                    ent["correct"] = int(prev_rec.get("correct") or ent["correct"])
                    ent["stack_load"] = prev_rec.get("stack_load")
                    ent["unload_before"] = prev_rec.get("unload_before")
                step_entries[sm0] = ent
            if full_stack and isinstance(child_record.get("tool_use"), dict):
                child_record["tool_use"].update(plan["prior_tools"])

            def _sync_child(running_state=None):
                if all_modes:
                    child_record["sweep"]["modes"] = [step_entries[l] for l in letters]
                    results = [dict(step_entries[l]["result"]) for l in letters
                               if isinstance(step_entries[l].get("result"), dict)]
                    child_record["sweep"]["results"] = results
                    child_record["results"] = [dict(x) for x in results]
                    child_record["items_done"] = sum(int(step_entries[l].get("items_done") or 0) for l in letters)
                    child_record["correct"] = sum(int(step_entries[l].get("correct") or 0) for l in letters)
                    child_record["partial_score"] = (round(100.0 * child_record["correct"] / max(1, n * len(letters)), 2)
                                                     if child_record["items_done"] else None)
                else:
                    ent = step_entries[step_modes[0]]
                    child_record["items_done"] = int(ent.get("items_done") or 0)
                    child_record["correct"] = int(ent.get("correct") or 0)
                    child_record["partial_score"] = (round(100.0 * child_record["correct"] / max(1, n), 2)
                                                     if child_record["items_done"] else None)
                    child_record["error"] = ent.get("error")
                    child_record["stack_load"] = ent.get("stack_load") or child_record.get("stack_load")
                    child_record["unload_before"] = ent.get("unload_before")
                if running_state:
                    child_record["state"] = running_state
                if isinstance(child_record.get("tool_use"), dict):
                    child_record["tool_use"]["items"] = child_record["items_done"]

            def _set_child_mode_result(ent, st, err):
                ent["result"] = {
                    "mode": ent["mode"], "mode_name": ent.get("mode_name") or "",
                    "run_label": f"Bubba 4B, full stack, Mode {ent['mode']}",
                    "mode_label": f"Bubba 4B, full stack, Mode {ent['mode']}",
                    "benchmark": bid, "benchmark_title": title, "size": size,
                    "configuration": "full_stack", "configuration_label": pb.CONFIG_LABELS["full_stack"],
                    "state": st, "score": ent.get("score"), "correct": int(ent.get("correct") or 0),
                    "items_done": int(ent.get("items_done") or 0), "items_total": n, "error": err,
                }

            def _sync_parent(state_override=None):
                total_done = sum(int(step_entries[sm].get("items_done") or 0) for sm in step_modes)
                total_correct = sum(int(step_entries[sm].get("correct") or 0) for sm in step_modes)
                bp["items_done"] = total_done
                bp["correct"] = total_correct
                for sm in step_modes:
                    bp["modes"][sm]["items_done"] = int(step_entries[sm].get("items_done") or 0)
                    bp["modes"][sm]["correct"] = int(step_entries[sm].get("correct") or 0)
                    bp["modes"][sm]["state"] = step_entries[sm].get("state") or "waiting"
                if state_override is not None:
                    bp["state"] = state_override
                    if state_override == "running":
                        bp["error"] = None
                ch["items_done"] = total_done
                ch["correct"] = total_correct
                ch["run_id"] = child_id
                ch["state"] = bp["state"]
                ch["score"] = bp.get("score")
                ch["error"] = bp.get("error")
                prog_extra["benchmarks_done"] = sum(1 for x in bench_progress if x.get("state") == "complete")

            def _mark_current(sm, sm_idx, phase, check_no):
                prog_extra["current_benchmark"] = bid
                prog_extra["current_benchmark_title"] = title
                prog_extra["current_benchmark_index"] = pi + 1
                prog_extra["current_mode"] = (sm if full_stack else "")
                prog_extra["current_mode_name"] = (defs["modes"][sm]["name"] if full_stack else "")
                prog.set_current({"phase": phase, "all_bench_no": pi + 1, "all_bench_total": n_benches,
                                  "all_bench_title": title, "all_bench_id": bid,
                                  "sweep_index": sm_idx, "sweep_total": len(step_modes),
                                  "mode": (sm if full_stack else ""),
                                  "mode_name": (defs["modes"][sm]["name"] if full_stack else ""),
                                  "check_no": int(check_no or 0)})

            try:
                _sync_parent("running")
                for sm_idx, sm in enumerate(step_modes, 1):
                    service._check_cancel()
                    service._public_control_point(run_id)
                    ent = step_entries[sm]
                    if ent.get("state") == "complete":
                        have_prev_step = True
                        prev_mode_tag = (sm if full_stack else "model only")
                        continue
                    if have_prev_step:
                        nxt = (f"benchmark {title}, Mode {sm}" if full_stack else f"benchmark {title}")
                        unload = service._public_sweep_unload(prev_mode_tag or "the saved run", nxt,
                                                              wait_s=service.public_sweep_unload_wait_s)
                        ent["unload_before"] = unload
                        if not unload.get("confirmed_clear"):
                            err = (f"{title}" + (f" Mode {sm}" if full_stack else "")
                                   + " did not start: the models of the step before it"
                                   + f" ({prev_mode_tag or 'the saved run'}) were not confirmed unloaded before the next step "
                                   + f"(llama-swap unload status {unload.get('post_status')}; /running after wait: "
                                   + f"{unload.get('running_after')}). The sweep carried on.")
                            ent["state"] = "failed"
                            ent["error"] = err
                            ent["score"] = None
                            if all_modes:
                                _set_child_mode_result(ent, "failed", err)
                            _sync_child()
                            _sync_parent()
                            service._save_public_run(child_dir, child_record)
                            record = _parent_record("running", None)
                            service._save_public_run(run_dir, record)
                            prev_mode_tag = sm if full_stack else "model only"
                            have_prev_step = True
                            continue
                    _sync_parent("running")
                    prog.begin_test(pi + 1, n_benches, bid, f"{title} ({pb.size_label(size)}, {n} items)",
                                    check_total=n, mode=(sm if full_stack else ""),
                                    mode_name=(defs["modes"][sm]["name"] if full_stack else ""))
                    next_no = int(ent.get("items_done") or 0) + 1 if int(ent.get("items_done") or 0) < n else n
                    _mark_current(sm, sm_idx, ("loading" if full_stack else "running"), next_no)
                    if full_stack:
                        try:
                            ent["stack_load"] = service._warm_stack_mode(sm, defs["modes"][sm], child_record["timings"])
                        except (BenchmarkCancelled, PublicBenchPaused, PublicBenchStopped):
                            raise
                        except Exception as ex:
                            err = (f"all benchmarks: {title} Mode {sm} failed while loading its parts: "
                                   f"{type(ex).__name__}: {ex}. This benchmark failed and did not fall back to the "
                                   "bare model; the sweep carried on to the next benchmark.")
                            ent["state"] = "failed"
                            ent["error"] = err
                            ent["score"] = None
                            if all_modes:
                                _set_child_mode_result(ent, "failed", err)
                            _sync_child()
                            _sync_parent()
                            service._save_public_run(child_dir, child_record)
                            record = _parent_record("running", None)
                            service._save_public_run(run_dir, record)
                            prev_mode_tag = sm if full_stack else "model only"
                            have_prev_step = True
                            continue
                    ent["state"] = "running"
                    ent["error"] = None
                    _sync_child()
                    _sync_parent("running")
                    _mark_current(sm, sm_idx, "running", next_no)
                    service._save_public_run(child_dir, child_record)
                    step_model = str(defs["modes"][sm]["primary"]) if full_stack else model
                    fresh = [it for it in plan["picked"] if it["id"] not in plan["done_ids"][sm]]
                    step_err = None
                    with open(child_dir / "responses.jsonl", "a", encoding="utf-8") as resp_f:
                        for it in fresh:
                            service._check_cancel()
                            service._public_control_point(run_id)
                            messages = pb.build_messages(bid, it)
                            row_stack = None
                            try:
                                if full_stack:
                                    content, elapsed_ms, row_stack = service._public_stack_chat(
                                        step_model, messages, pb.max_tokens_for(bid), child_record["timings"], sm,
                                        f"public-bench-{run_id}-{bid}-{sm}")
                                else:
                                    content, elapsed_ms, _tm = service._public_chat(
                                        step_model, messages, pb.max_tokens_for(bid), child_record["timings"])
                            except (BenchmarkCancelled, PublicBenchPaused, PublicBenchStopped):
                                raise
                            except Exception as ex:
                                step_err = ((f"all benchmarks: {title} full stack chat failed for Mode {sm}: {ex} "
                                             "The benchmark stopped at this item and the sweep carried on to the next benchmark.")
                                            if full_stack else
                                            (f"all benchmarks: {title} model only chat failed: {ex} "
                                             "The benchmark stopped at this item and the sweep carried on to the next benchmark."))
                                break
                            ok, detail = pb.score_item(bid, it, content, service.root)
                            done_l = int(ent.get("items_done") or 0) + 1
                            correct_l = int(ent.get("correct") or 0) + (1 if ok else 0)
                            row = {"item_no": done_l, "item_id": it["id"], "mode": (sm if full_stack else ""),
                                   "correct": bool(ok), "elapsed_ms": elapsed_ms,
                                   "answer": str(content)[:4000], "configuration": configuration}
                            if all_modes:
                                row["mode_item_no"] = done_l
                            if row_stack is not None:
                                row["stack"] = row_stack
                            row.update(detail or {})
                            resp_f.write(json.dumps(row, ensure_ascii=False) + "\n")
                            resp_f.flush()
                            plan["done_ids"][sm].add(it["id"])
                            ent["items_done"] = done_l
                            ent["correct"] = correct_l
                            ent["partial_score"] = round(100.0 * correct_l / max(1, n), 2)
                            if full_stack and row_stack is not None and isinstance(child_record.get("tool_use"), dict):
                                tu = child_record["tool_use"]
                                if row_stack.get("tools_attached"):
                                    tu["items_attached"] += 1
                                if row_stack.get("tool_call_count"):
                                    tu["items_called"] += 1
                                tu["calls"] += int(row_stack.get("tool_call_count") or 0)
                            _sync_child()
                            _sync_parent()
                            prog_extra["current_benchmark"] = bid
                            prog_extra["current_benchmark_title"] = title
                            prog_extra["current_benchmark_index"] = pi + 1
                            prog_extra["current_mode"] = (sm if full_stack else "")
                            prog_extra["current_mode_name"] = (defs["modes"][sm]["name"] if full_stack else "")
                            prog.add_checks(1 if ok else 0, 1, elapsed_s=round(elapsed_ms / 1000.0, 3),
                                            test_no=pi + 1, test_count=n_benches, test_id=bid,
                                            test_title=f"{title} ({pb.size_label(size)}, {n} items)",
                                            check_no=done_l, check_total=n, mode=(sm if full_stack else ""))
                            child_record["updated"] = now_iso()
                            child_record["elapsed_s"] = round(time.perf_counter() - t0, 3)
                            service._save_public_run(child_dir, child_record)
                            record = _parent_record("running", None)
                            atomic_json(run_dir / "run.json", record)
                            if service._shutdown_event.is_set():
                                raise BenchmarkCancelled(service._cancel_reason())
                    if step_err:
                        ent["state"] = "failed"
                        ent["error"] = step_err
                        ent["score"] = None
                        if all_modes:
                            _set_child_mode_result(ent, "failed", step_err)
                    else:
                        ent["state"] = "complete"
                        ent["error"] = None
                        ent["score"] = round(100.0 * int(ent.get("correct") or 0) / max(1, n), 2)
                        ent["partial_score"] = ent["score"]
                        if all_modes:
                            _set_child_mode_result(ent, "complete", None)
                    _sync_child()
                    _sync_parent()
                    child_record["updated"] = now_iso()
                    child_record["elapsed_s"] = round(time.perf_counter() - t0, 3)
                    service._save_public_run(child_dir, child_record)
                    record = _parent_record("running", None)
                    service._save_public_run(run_dir, record)
                    prev_mode_tag = sm if full_stack else "model only"
                    have_prev_step = True
                if all_modes:
                    failed_modes = [l for l in letters if step_entries[l].get("state") != "complete"]
                    if not failed_modes:
                        child_record["state"] = "complete"
                        child_record["score"] = round(100.0 * int(child_record["correct"]) / max(1, n * len(letters)), 2)
                        child_record["error"] = None
                        bp["state"] = "complete"
                        bp["score"] = child_record["score"]
                        bp["error"] = None
                        prog.test_finished()
                    else:
                        child_record["state"] = "failed"
                        child_record["score"] = None
                        if any(step_entries[l].get("state") == "complete" for l in letters):
                            child_record["error"] = ("Mode(s) " + ", ".join(failed_modes)
                                                     + " failed; the other modes were saved. "
                                                     "Resume this run to finish only the failed mode(s).")
                        else:
                            child_record["error"] = ("No mode could load or finish: " + "; ".join(
                                f"Mode {step_entries[l]['mode']}: {step_entries[l].get('error')}" for l in failed_modes))
                        bp["state"] = "failed"
                        bp["score"] = None
                        bp["error"] = child_record["error"]
                else:
                    ent = step_entries[step_modes[0]]
                    if ent.get("state") == "complete":
                        child_record["state"] = "complete"
                        child_record["score"] = round(100.0 * int(child_record["correct"]) / max(1, n), 2)
                        child_record["error"] = None
                        ent["score"] = child_record["score"]
                        bp["state"] = "complete"
                        bp["score"] = child_record["score"]
                        bp["error"] = None
                        prog.test_finished()
                    else:
                        child_record["state"] = "failed"
                        child_record["score"] = None
                        child_record["error"] = ent.get("error") or "the benchmark did not finish"
                        bp["state"] = "failed"
                        bp["score"] = None
                        bp["error"] = child_record["error"]
                _sync_child()
                _sync_parent()
                service._save_public_run(child_dir, child_record)
                record = _parent_record("running", None)
                service._save_public_run(run_dir, record)
                prev_mode_tag = step_modes[-1] if full_stack else "model only"
                have_prev_step = True
            except PublicBenchPaused:
                for sm in step_modes:
                    ent2 = step_entries[sm]
                    if ent2.get("state") == "running":
                        ent2["state"] = "paused"
                        ent2["error"] = None
                child_record["state"] = "paused"
                child_record["error"] = None
                child_record["score"] = None
                bp["state"] = "paused"
                bp["score"] = None
                bp["error"] = None
                _sync_child()
                _sync_parent()
                service._save_public_run(child_dir, child_record)
                record = _parent_record("running", None)
                service._save_public_run(run_dir, record)
                raise
            except PublicBenchStopped as se:
                stop_msg = public_stop_message(child_record.get("items_done"), child_record.get("items_total"))
                for sm in step_modes:
                    ent2 = step_entries[sm]
                    if ent2.get("state") == "running":
                        ent2["state"] = "stopped"
                        ent2["error"] = stop_msg
                        ent2["score"] = None
                        if all_modes:
                            _set_child_mode_result(ent2, "stopped", stop_msg)
                child_record["state"] = "stopped"
                child_record["error"] = stop_msg
                child_record["score"] = None
                bp["state"] = "stopped"
                bp["score"] = None
                bp["error"] = stop_msg
                _sync_child()
                _sync_parent()
                service._save_public_run(child_dir, child_record)
                record = _parent_record("running", None)
                service._save_public_run(run_dir, record)
                raise
            except BenchmarkCancelled as ce:
                err = str(ce) or service._cancel_reason()
                for sm in step_modes:
                    ent2 = step_entries[sm]
                    if ent2.get("state") == "running":
                        ent2["state"] = "stopped"
                        ent2["error"] = err
                        ent2["score"] = None
                        if all_modes:
                            _set_child_mode_result(ent2, "stopped", err)
                child_record["state"] = "stopped"
                child_record["error"] = err
                child_record["score"] = None
                bp["state"] = "stopped"
                bp["score"] = None
                bp["error"] = err
                _sync_child()
                _sync_parent()
                service._save_public_run(child_dir, child_record)
                record = _parent_record("running", None)
                service._save_public_run(run_dir, record)
                raise

        failed_bps = [b for b in bench_progress if b.get("state") != "complete"]
        if not failed_bps:
            record["state"] = "complete"
            record["error"] = None
            record["score"] = None
            record["remaining"] = 0
            record["batch_total"] = batch_total_from_children(record.get("children"))
            prog_extra["batch_total"] = record["batch_total"]
            prog_extra["batch_total_score"] = record["batch_total"]["score"]
            prog_extra["batch_total_partial"] = record["batch_total"]["partial"]
            state = "complete"
        else:
            record["state"] = "failed"
            record["score"] = None
            done_any = any(b.get("state") == "complete" for b in bench_progress)
            if done_any:
                record["error"] = ("Benchmark(s) " + ", ".join(b["title"] for b in failed_bps)
                                   + " failed; the other benchmarks were saved. "
                                   "Resume this sweep to finish only the failed benchmark(s).")
            else:
                record["error"] = ("No benchmark could finish: " + "; ".join(
                    f"{b['title']}: {b.get('error') or 'did not finish'}" for b in failed_bps))
            state = "failed"
        record["elapsed_s"] = round(time.perf_counter() - t0, 3)
        record["updated"] = now_iso()
        service._save_public_run(run_dir, record)
    except PublicBenchPaused:
        record["state"] = "paused"
        record["error"] = None
        record["score"] = None
        record["remaining"] = public_problems_left(record.get("items_done"), record.get("items_total"))
        record["elapsed_s"] = round(time.perf_counter() - t0, 3)
        record["updated"] = now_iso()
        service._save_public_run(run_dir, record)
        state = "paused"
    except PublicBenchStopped as se:
        unload = service._public_stop_unload()
        record["stop_unload"] = unload
        record["score"] = None
        stop_msg = public_stop_message(record.get("items_done"), record.get("items_total"))
        record["remaining"] = public_problems_left(record.get("items_done"), record.get("items_total"))
        if unload.get("confirmed_clear"):
            record["state"] = "stopped"
            record["error"] = stop_msg
            state = "stopped"
        else:
            err = public_stop_unload_error(unload)
            record["state"] = "failed"
            record["error"] = err
            record["unload_unconfirmed"] = True
            state = "failed"
        record["elapsed_s"] = round(time.perf_counter() - t0, 3)
        record["updated"] = now_iso()
        service._save_public_run(run_dir, record)
    except BenchmarkCancelled as ce:
        err = str(ce) or service._cancel_reason()
        record["state"] = "stopped"
        record["error"] = err
        record["score"] = None
        record["elapsed_s"] = round(time.perf_counter() - t0, 3)
        record["updated"] = now_iso()
        service._save_public_run(run_dir, record)
        state = "stopped"
    except Exception as exc:
        record["state"] = "failed"
        record["error"] = f"{type(exc).__name__}: {exc}"
        record["score"] = None
        record["elapsed_s"] = round(time.perf_counter() - t0, 3)
        record["updated"] = now_iso()
        service._save_public_run(run_dir, record)
        state = "failed"
    finally:
        prog.finish(record["state"], record.get("error"))
        service._public_control_end(run_id)
        with service._active_cond:
            service._active.discard(run_id)
            service._active_gpu.discard(run_id)
            service._active_cond.notify_all()
    out = {"ok": state == "complete", "run": record, "run_file": str(run_dir / "run.json"),
           "markdown_file": str(run_dir / "run.md"), "kind": "public_bench", "all_sweep": True,
           "progress": service.progress_state(run_id=run_id).get("progress")}
    if state != "complete":
        out["stopped"] = state == "stopped"
        out["paused"] = state == "paused"
        out["upstream_error"] = state == "failed"
        if state == "paused":
            out["error"] = "All-benchmarks sweep paused and saved; press Resume to continue from the next unsaved item."
        elif state == "stopped":
            out["error"] = f"All-benchmarks sweep stopped and saved: {record.get('error')}"
        else:
            out["error"] = f"All-benchmarks sweep failed and was saved as failed: {record.get('error')}"
    return out



