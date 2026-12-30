#!/usr/bin/env python3
"""Pass 120 tests for real public benchmark run controls and the All batch.

No GPU, no model load and no real benchmark run: every check uses a fake
llama-swap HTTP server, tiny temp datasets and a temp runs folder. The code
scorer still runs on every suite.

Run: python -B scripts/public_bench_controls_test.py
"""
import csv
import hashlib
import json
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark_service as bm  # noqa: E402
import public_bench as pb  # noqa: E402
import public_all_sweep as pas  # noqa: E402
from public_suites_test import bfcl_reply  # noqa: E402

CHECKS = []


def ck(name, cond, detail=None):
    CHECKS.append((name, bool(cond)))
    if not cond:
        print("FAIL", name, detail)
    else:
        print("PASS", name)


def gpqa_letter(question):
    pos = int(hashlib.sha256(question.encode("utf-8")).hexdigest()[:8], 16) % 4
    return pb.LETTERS[pos]


class FakeSwap(BaseHTTPRequestHandler):
    hook = None
    timing = {"prompt_per_second": 120.0, "predicted_per_second": 50.0}
    unloads = []
    running = []

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path.startswith("/v1/models"):
            self._send(200, {"data": [{"id": "fake-model"}]})
        elif self.path.startswith("/running"):
            self._send(200, {"running": list(FakeSwap.running)})
        else:
            self._send(404, {"ok": False})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        if self.path.startswith("/api/models/unload"):
            FakeSwap.unloads.append(self.path)
            self._send(200, {"ok": True})
            return
        msgs = body.get("messages") or []
        prompt = "\n".join(str(m.get("content") or "") for m in msgs if isinstance(m, dict))
        hook = FakeSwap.hook or (lambda p: '{"answer": "A"}')
        content = hook(prompt)
        self._send(200, {
            "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "timings": {
                "prompt_per_second": FakeSwap.timing["prompt_per_second"],
                "predicted_per_second": FakeSwap.timing["predicted_per_second"],
                "prompt_n": 40, "predicted_n": 10, "cache_n": 0,
            },
            "usage": {"prompt_tokens": 40, "completion_tokens": 10},
        })


GPQA_Q = {
    "Which planet is known as the red planet?": ("Mars", True),
    "What is the chemical symbol for water?": ("H2O", False),
}
HMMT_P = [
    {"problem_idx": 1, "problem": "What is 2 plus 2?", "answer": "4", "problem_type": ["algebra"]},
    {"problem_idx": 2, "problem": "What is 3 plus 3?", "answer": "6", "problem_type": ["algebra"]},
    {"problem_idx": 3, "problem": "What is 5 plus 5?", "answer": "10", "problem_type": ["algebra"]},
]


def make_data(tmp):
    data = tmp / "data"
    gdir = data / "gpqa_diamond"
    gdir.mkdir(parents=True)
    with open(gdir / "gpqa_diamond.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Question", "Correct Answer", "Incorrect Answer 1", "Incorrect Answer 2",
                    "Incorrect Answer 3", "Subdomain"])
        for q, (ans, _ok) in GPQA_Q.items():
            w.writerow([q, ans, "Wrong one", "Wrong two", "Wrong three", "Physics"])
    (gdir / "manifest.json").write_text(json.dumps({
        "benchmark": "gpqa_diamond", "item_count": len(GPQA_Q), "revision": "controls-test",
        "licence": "CC BY 4.0", "files": {"gpqa_diamond.csv": {"bytes": 1}},
    }), encoding="utf-8")

    hdir = data / "hmmt_feb_2025"
    hdir.mkdir(parents=True)
    (hdir / "problems.json").write_text(json.dumps(HMMT_P), encoding="utf-8")
    (hdir / "train.parquet").write_bytes(b"")
    (hdir / "manifest.json").write_text(json.dumps({
        "benchmark": "hmmt_feb_2025", "item_count": len(HMMT_P), "revision": "controls-test",
        "licence": "CC BY-NC-SA 4.0", "files": {"problems.json": {"bytes": 1}, "train.parquet": {"bytes": 0}},
    }), encoding="utf-8")

    src_bf = ROOT / "benchmarks" / "data" / "bfcl_style"
    shutil.copytree(src_bf, data / "bfcl_style")
    return data


def fake_reply(prompt):
    if "Please reason step by step" in prompt:
        for pr in HMMT_P:
            if pr["problem"] in prompt:
                if pr["problem_idx"] == 3:
                    return "\\boxed{999}"
                return "\\boxed{" + pr["answer"] + "}"
        return "\\boxed{0}"
    if "User request:" in prompt or "tool" in prompt.lower():
        return bfcl_reply(prompt)
    if "Answer the following multiple-choice question." in prompt:
        for q in GPQA_Q:
            if q in prompt:
                right = gpqa_letter(q)
                if GPQA_Q[q][1]:
                    return '{"answer": "' + right + '"}'
                wrong_i = (pb.LETTERS.find(right) + 1) % 4
                return '{"answer": "' + pb.LETTERS[wrong_i] + '"}'
        return '{"answer": "A"}'
    return '{"answer": "A"}'


def make_service(tmp, swap_url, data, runs_name):
    svc = bm.BenchmarkService(
        ROOT, tmp / "svcdata", {"llama_swap": swap_url},
        chat_models=[], finetune_service=None,
        config_path=ROOT / "config" / "benchmark-tests.json",
        ram_limit_gb=19.2, public_data_dir=data,
        public_runs_dir=tmp / runs_name)
    svc.gpu_wait_state = lambda: {"ready": True, "reasons": [], "message": "ready (test stub)",
                                  "gpu": {"ok": True, "used_mib": 1000, "free_mib": 11000}}
    return svc


def body_single(resume_id=None, label="controls test"):
    b = {"benchmark": "gpqa_diamond", "size": "quick", "configuration": "model_only",
         "model": "fake-model", "label": label}
    if resume_id:
        b["resume_run_id"] = resume_id
    return b


def run_with_trigger(svc, body, trigger, trigger_at=1, block=None):
    """Run svc.start_public_run with a fake hook that triggers pause/stop or blocks at one call."""
    state = {"calls": 0, "hook_calls": 0}

    def hook(prompt):
        state["hook_calls"] += 1
        if block is not None and state["hook_calls"] in (block.get("at") or [1]):
            block["event"].set()
            block["release"].wait(15)
        if trigger and state["hook_calls"] == trigger_at:
            state["control"] = svc.public_control({"action": trigger})
        return fake_reply(prompt)

    FakeSwap.hook = hook
    out = svc.start_public_run(dict(body))
    out["_hook_calls"] = state["hook_calls"]
    out["_control"] = state.get("control")
    FakeSwap.hook = None
    return out


def read_run(runs_dir, run_id):
    return json.loads((runs_dir / run_id / "run.json").read_text(encoding="utf-8"))


def read_rows(runs_dir, run_id):
    p = runs_dir / run_id / "responses.jsonl"
    if not p.is_file():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def main():
    data_root = make_data(Path(tempfile.mkdtemp(prefix="pb120_data_")))
    tmp = Path(tempfile.mkdtemp(prefix="pb120_test_"))
    server = None
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeSwap)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        swap_url = f"http://127.0.0.1:{server.server_address[1]}"

        # Sanity: fixed order includes the official benchmarks first, then the public-style suite.
        svc_order = make_service(tmp, swap_url, data_root, "runs-order")
        order_ids = [b["id"] for b in pas.available_benches(svc_order)]
        ck("pb120_all_available_order_benchmarks_then_suites",
           order_ids == ["gpqa_diamond", "hmmt_feb_2025", "bfcl_style"], {"order": order_ids})

        # 1. Stop at the next safe point: keeps scored answers, marks stopped, names problems left.
        FakeSwap.unloads = []
        tmp1 = tmp / "t1"
        svc = make_service(tmp1, swap_url, data_root, "runs")
        o = run_with_trigger(svc, body_single(label="stop test"), "stop")
        run = read_run(tmp1 / "runs", o["run"]["run_id"])
        rows = read_rows(tmp1 / "runs", run["run_id"])
        prog = o.get("progress") or {}
        left = run["items_total"] - run["items_done"]
        ck("pb120_stop_at_safe_point_keeps_results_and_left_count",
           o.get("ok") is False and o.get("stopped") is True and o.get("paused") is False
           and run["state"] == "stopped" and run["items_done"] == 1 and run["items_total"] == 2
           and run["correct"] == 1 and run["partial_score"] == 50.0 and run["remaining"] == 1
           and left == 1 and len(rows) == 1
           and "1 of 2 problems were left" in str(run.get("error") or "")
           and "Stopped by choice" in str(run.get("error") or "")
           and (o.get("_hook_calls") or 0) == 1 and len(FakeSwap.unloads) >= 1
           and prog.get("state") == "stopped" and prog.get("checks_done") == 1
           and prog.get("checks_total") == 2 and "problems were left" in str(prog.get("finish_text") or "")
           and "State: stopped" in (tmp1 / "runs" / run["run_id"] / "run.md").read_text(encoding="utf-8"),
           {"state": run.get("state"), "done": run.get("items_done"), "left": run.get("remaining"),
            "err": run.get("error"), "prog": prog.get("finish_text")})

        # 1b. Resume the stopped single run: same run card/settings, one continuous score.
        FakeSwap.hook = None
        o2 = svc.start_public_run(body_single(resume_id=run["run_id"], label="stop test"))
        r2 = o2.get("run") or {}
        rows2 = read_rows(tmp1 / "runs", run["run_id"])
        ck("pb120_resume_stopped_single_same_run_one_score",
           o2.get("ok") is True and r2.get("state") == "complete"
           and r2.get("run_id") == run["run_id"] and r2.get("resumed_from") == 1
           and r2.get("items_done") == 2 and len(rows2) == 2
           and len(set(r["item_id"] for r in rows2)) == 2
           and r2.get("score") == round(100.0 * sum(1 for r in rows2 if r.get("correct")) / 2, 2)
           and sorted(p.name for p in (tmp1 / "runs").iterdir() if p.is_dir()) == [run["run_id"]],
           {"r2": r2.get("state"), "score": r2.get("score"), "rows": len(rows2)})

        # 2. Pause after the current problem, shows Paused with progress, Resume continues one run.
        tmp2 = tmp / "t2"
        svc2 = make_service(tmp2, swap_url, data_root, "runs")
        op = run_with_trigger(svc2, body_single(label="pause test"), "pause")
        rp = read_run(tmp2 / "runs", op["run"]["run_id"])
        pp = op.get("progress") or {}
        rows_p = read_rows(tmp2 / "runs", rp["run_id"])
        op2 = svc2.start_public_run(body_single(resume_id=rp["run_id"], label="pause test"))
        rp2 = op2.get("run") or {}
        rows_p2 = read_rows(tmp2 / "runs", rp["run_id"])
        ck("pb120_pause_then_resume_one_continuous_run",
           op.get("ok") is False and op.get("paused") is True and op.get("stopped") is False
           and rp.get("state") == "paused" and rp.get("error") is None
           and rp.get("items_done") == 1 and rp.get("items_total") == 2 and rp.get("remaining") == 1
           and len(rows_p) == 1 and (op.get("_hook_calls") or 0) == 1
           and pp.get("state") == "paused" and pp.get("active") is False
           and pp.get("checks_done") == 1 and pp.get("checks_total") == 2
           and pp.get("finish_text") == ("Paused: 1 of 2 items done. Press Resume to continue from the "
                                        "next unsaved item; saved answers are kept.")
           and op2.get("ok") is True and rp2.get("state") == "complete"
           and rp2.get("run_id") == rp["run_id"] and rp2.get("resumed_from") == 1
           and rp2.get("items_done") == 2 and rp2.get("label") == "pause test"
           and len(rows_p2) == 2 and len(set(r["item_id"] for r in rows_p2)) == 2
           and rows_p2[0]["item_id"] == rows_p[0]["item_id"]
           and rp2.get("score") == round(100.0 * sum(1 for r in rows_p2 if r.get("correct")) / 2, 2)
           and sorted(p.name for p in (tmp2 / "runs").iterdir() if p.is_dir()) == [rp["run_id"]],
           {"pause": (rp.get("state"), rp.get("items_done")), "finish": pp.get("finish_text"),
            "resume": (rp2.get("state"), rp2.get("score")), "rows": len(rows_p2)})

        # 3. Restart keeps Paused on disk and Resume works from the new service instance.
        tmp3 = tmp / "t3"
        svc3 = make_service(tmp3, swap_url, data_root, "runs")
        orp = run_with_trigger(svc3, body_single(label="restart pause"), "pause")
        rr = read_run(tmp3 / "runs", orp["run"]["run_id"])
        disk_prog = json.loads((tmp3 / "runs" / rr["run_id"] / "progress.json").read_text(encoding="utf-8"))
        svc3b = make_service(tmp3, swap_url, data_root, "runs")
        svc3b._mark_stale_running()
        rr_after = read_run(tmp3 / "runs", rr["run_id"])
        pr_after = svc3b.progress_state(run_id=rr["run_id"]).get("progress") or {}
        state_after = svc3b.public_bench_state()
        listed = next((x for x in state_after.get("runs") or [] if x.get("run_id") == rr["run_id"]), {})
        pz = svc3b.public_control({"action": "pause"})
        orp2 = svc3b.start_public_run(body_single(resume_id=rr["run_id"], label="restart pause"))
        rr2 = orp2.get("run") or {}
        rows_r2 = read_rows(tmp3 / "runs", rr["run_id"])
        ck("pb120_restart_keeps_paused_and_resume_works",
           disk_prog.get("state") == "paused" and disk_prog.get("checks_done") == 1
           and disk_prog.get("checks_total") == 2
           and rr_after.get("state") == "paused" and rr_after.get("items_done") == 1
           and pr_after.get("state") == "paused" and pr_after.get("active") is False
           and pr_after.get("checks_done") == 1 and pr_after.get("checks_total") == 2
           and str(pr_after.get("finish_text") or "").startswith("Paused: 1 of 2 items done.")
           and listed.get("state") == "paused"
           and pz.get("ok") is False and "already paused" in str(pz.get("error") or "")
           and orp2.get("ok") is True and rr2.get("state") == "complete"
           and rr2.get("run_id") == rr["run_id"] and rr2.get("resumed_from") == 1
           and rr2.get("items_done") == 2 and len(rows_r2) == 2
           and len(set(r["item_id"] for r in rows_r2)) == 2
           and rr2.get("score") == round(100.0 * sum(1 for r in rows_r2 if r.get("correct")) / 2, 2),
           {"disk": (disk_prog.get("state"), disk_prog.get("checks_done")),
            "after": (rr_after.get("state"), pr_after.get("state"), pr_after.get("finish_text")),
            "resume": (rr2.get("state"), rr2.get("score"))})

        # 4. One suite at a time: a second Start (single or All) is refused plainly while one runs.
        tmp4 = tmp / "t4"
        svc4 = make_service(tmp4, swap_url, data_root, "runs")
        block = {"event": threading.Event(), "release": threading.Event(), "at": [1]}
        result4 = {}

        def run_first():
            result4["first"] = run_with_trigger(svc4, body_single(label="busy test"), None, block=block)

        t4 = threading.Thread(target=run_first, daemon=True)
        t4.start()
        got_block = block["event"].wait(10)
        second_single = svc4.start_public_run(body_single(label="second"))
        second_all = svc4.start_public_run({"benchmark": "all", "size": "quick", "configuration": "model_only",
                                            "model": "fake-model", "label": "second all"})
        dirs_while = sorted(p.name for p in (tmp4 / "runs").iterdir() if p.is_dir()) if (tmp4 / "runs").is_dir() else []
        block["release"].set()
        t4.join(20)
        first4 = result4.get("first") or {}
        ck("pb120_second_start_refused_single_and_all_while_running",
           got_block and first4.get("ok") is True and (first4.get("run") or {}).get("state") == "complete"
           and second_single.get("ok") is False and second_single.get("busy") is True
           and second_all.get("ok") is False and second_all.get("busy") is True
           and all("Another benchmark run is already using the GPU" in str(x.get("error") or "")
                   and "nothing ran and no run record was made" in str(x.get("error") or "")
                   for x in (second_single, second_all))
           and len(dirs_while) == 1,
           {"got_block": got_block, "first": first4.get("ok"),
            "single": second_single.get("error"), "all": second_all.get("error"), "dirs": dirs_while})

        # 5. All benchmarks: fixed batch order, per-suite results kept, batch total labelled as a batch total.
        FakeSwap.unloads = []
        tmp5 = tmp / "t5"
        svc5 = make_service(tmp5, swap_url, data_root, "runs")
        oa = run_with_trigger(svc5, {"benchmark": "all", "size": "quick", "configuration": "model_only",
                                     "model": "fake-model", "label": "batch test"}, None)
        ra = read_run(tmp5 / "runs", oa["run"]["run_id"])
        kids = ra.get("children") or []
        bt = ra.get("batch_total") or {}
        exp_score = round(100.0 * sum(int(k.get("correct") or 0) for k in kids)
                          / max(1, sum(int(k.get("items_total") or 0) for k in kids)), 2)
        child_ids = [k.get("run_id") for k in kids]
        md_all = (tmp5 / "runs" / ra["run_id"] / "run.md").read_text(encoding="utf-8")
        prog_a = oa.get("progress") or {}
        ck("pb120_all_batch_order_children_and_batch_total",
           oa.get("ok") is True and ra.get("state") == "complete" and ra.get("benchmark") == "all"
           and [k.get("benchmark") for k in kids] == ["gpqa_diamond", "hmmt_feb_2025", "bfcl_style"]
           and len(set(child_ids)) == 3 and all(child_ids) and ra["run_id"] not in child_ids
           and all(k.get("state") == "complete" and isinstance(k.get("score"), (int, float)) for k in kids)
           and all((tmp5 / "runs" / k["run_id"] / "run.json").is_file()
                   and (tmp5 / "runs" / k["run_id"] / "responses.jsonl").is_file()
                   and read_run(tmp5 / "runs", k["run_id"]).get("sweep_run_id") == ra["run_id"] for k in kids)
           and ra.get("score") is None and ra.get("items_done") == 11 and ra.get("items_total") == 11
           and bt.get("label") == "Batch total" and bt.get("score") == exp_score
           and bt.get("score") is not None and bt.get("partial") is False
           and bt.get("suites_scored") == 3 and bt.get("suites_total") == 3
           and bt.get("correct") == sum(int(k.get("correct") or 0) for k in kids)
           and bt.get("items_total") == 11
           and "[Batch total]" not in md_all and "Batch total:" in md_all
           and "no single score is combined" in md_all and "Judge: off (W/O Judge only)" in md_all
           and prog_a.get("state") == "complete"
           and str(prog_a.get("finish_text") or "").startswith("Done: 3 of 3 benchmarks,")
           and "Batch total:" in str(prog_a.get("finish_text") or ""),
           {"kids": [(k.get("benchmark"), k.get("state"), k.get("score"), k.get("correct"), k.get("items_total")) for k in kids],
            "bt": bt, "exp": exp_score, "finish": prog_a.get("finish_text")})

        # 5b. Pause the whole All batch, then Resume: same batch run and child ids, batch total from all suites.
        opb = run_with_trigger(svc5, {"benchmark": "all", "size": "quick", "configuration": "model_only",
                                      "model": "fake-model", "label": "batch pause"}, "pause")
        rpb = read_run(tmp5 / "runs", opb["run"]["run_id"])
        kids_p = rpb.get("children") or []
        ppb = opb.get("progress") or {}
        first_child_id = (kids_p[0] or {}).get("run_id") if kids_p else None
        opb2 = svc5.start_public_run({"benchmark": "all", "size": "quick", "configuration": "model_only",
                                      "model": "fake-model", "label": "batch pause", "resume_run_id": rpb["run_id"]})
        rpb2 = opb2.get("run") or {}
        kids_p2 = rpb2.get("children") or []
        btp2 = rpb2.get("batch_total") or {}
        exp_p2 = round(100.0 * sum(int(k.get("correct") or 0) for k in kids_p2)
                       / max(1, sum(int(k.get("items_total") or 0) for k in kids_p2)), 2)
        ck("pb120_all_pause_resume_same_batch_and_batch_total",
           opb.get("ok") is False and opb.get("paused") is True
           and rpb.get("state") == "paused" and rpb.get("error") is None
           and rpb.get("items_done") == 1 and rpb.get("remaining") == 10
           and [k.get("state") for k in kids_p] == ["paused", "waiting", "waiting"]
           and ppb.get("state") == "paused" and ppb.get("checks_done") == 1 and ppb.get("checks_total") == 11
           and (opb.get("_hook_calls") or 0) == 1
           and opb2.get("ok") is True and rpb2.get("state") == "complete"
           and rpb2.get("run_id") == rpb["run_id"] and rpb2.get("resumed_from") == 1
           and [k.get("benchmark") for k in kids_p2] == ["gpqa_diamond", "hmmt_feb_2025", "bfcl_style"]
           and (kids_p2[0] or {}).get("run_id") == first_child_id
           and all(k.get("state") == "complete" for k in kids_p2)
           and btp2.get("label") == "Batch total" and btp2.get("score") == exp_p2
           and btp2.get("partial") is False and btp2.get("suites_scored") == 3
           and rpb2.get("items_done") == 11,
           {"paused": (rpb.get("state"), rpb.get("items_done")),
            "resume": (rpb2.get("state"), btp2), "exp": exp_p2})

        # 5c. Stop the whole All batch: remaining problems count, then Resume finishes the same batch.
        FakeSwap.unloads = []
        osb = run_with_trigger(svc5, {"benchmark": "all", "size": "quick", "configuration": "model_only",
                                      "model": "fake-model", "label": "batch stop"}, "stop")
        rsb = read_run(tmp5 / "runs", osb["run"]["run_id"])
        kids_s = rsb.get("children") or []
        psb = osb.get("progress") or {}
        osb2 = svc5.start_public_run({"benchmark": "all", "size": "quick", "configuration": "model_only",
                                      "model": "fake-model", "label": "batch stop", "resume_run_id": rsb["run_id"]})
        rsb2 = osb2.get("run") or {}
        bts2 = rsb2.get("batch_total") or {}
        ck("pb120_all_stop_counts_left_and_resume_finishes_same_batch",
           osb.get("ok") is False and osb.get("stopped") is True
           and rsb.get("state") == "stopped" and rsb.get("items_done") == 1 and rsb.get("remaining") == 10
           and "10 of 11 problems were left" in str(rsb.get("error") or "")
           and [k.get("state") for k in kids_s] == ["stopped", "waiting", "waiting"]
           and len(FakeSwap.unloads) >= 1
           and psb.get("state") == "stopped" and "problems were left" in str(psb.get("finish_text") or "")
           and osb2.get("ok") is True and rsb2.get("state") == "complete"
           and rsb2.get("run_id") == rsb["run_id"] and rsb2.get("resumed_from") == 1
           and all(k.get("state") == "complete" for k in (rsb2.get("children") or []))
           and bts2.get("label") == "Batch total" and isinstance(bts2.get("score"), (int, float))
           and bts2.get("partial") is False,
           {"stopped": (rsb.get("state"), rsb.get("remaining"), rsb.get("error")),
            "resume": (rsb2.get("state"), bts2)})

        # 6. Judge stays off in public runs; diagnostic labels W/O Judge, With Judge and gap stay wired.
        js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        idx = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        jerr = ""
        try:
            svc5.judge_diagnostic_run({"run_id": ra["run_id"], "judge": {
                "enabled": True, "method": "local_model", "model": "fake-judge"}})
        except Exception as e:
            jerr = f"{type(e).__name__}: {e}"
        judge_parent = ra.get("judge") or {}
        judge_single = read_run(tmp3 / "runs", rr["run_id"]).get("judge") or {}
        ck("pb120_judge_off_public_runs_and_diagnostic_labels_keep",
           judge_parent.get("enabled") is False and judge_parent.get("label") == "W/O Judge"
           and judge_parent.get("status") == "off"
           and judge_single.get("enabled") is False and judge_single.get("label") == "W/O Judge"
           and "code scorer" in str(judge_parent.get("note") or "")
           and "run_id is not a valid diagnostic run id" in jerr
           and "W/O Judge: " in js and "With Judge: " in js and "gap" in js
           and "dg-judge-gap" in js
           and "Batch total" in js and "W/O Judge only" in js
           and "problems were left" in idx and "Batch total" in idx
           and "still shows Paused with its progress" in idx,
           {"judge": judge_parent, "err": jerr})

    finally:
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(data_root, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    total = len(CHECKS)
    print(f"RESULT: {'PASS' if passed == total else 'FAIL'} ({passed}/{total})")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
