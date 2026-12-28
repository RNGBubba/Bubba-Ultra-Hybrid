#!/usr/bin/env python3
"""Pass 116 tests for the three public-style benchmark suites.

No GPU, no model load, no real benchmark run: the integration checks use a fake
llama-swap server and temp folders, and the code scorer runs small Python
snippets in its own time-limited subprocesses.

Run: python -B scripts/public_suites_test.py
"""
import base64
import json
import pickle
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import public_suites as ps  # noqa: E402
import public_bench as pb  # noqa: E402
import benchmark_service as bm  # noqa: E402
import fetch_public_benchmarks as fetch  # noqa: E402

CHECKS = []


def ck(name, cond, detail=None):
    CHECKS.append((name, bool(cond)))
    if not cond:
        print("FAIL", name, detail)
    else:
        print("PASS", name)


def make_official_lcb_line(index=1, date="2025-01-10"):
    priv = [{"input": "1 2", "output": "3", "testtype": "stdin"}]
    enc = base64.b64encode(zlib.compress(pickle.dumps(json.dumps(priv)))).decode("ascii")
    return {
        "question_id": f"q{index}", "question_title": "Add two numbers",
        "question_content": "Read two integers and print their sum.",
        "contest_date": date, "difficulty": "easy", "platform": "sample",
        "starter_code": "", "public_test_cases": json.dumps(
            [{"input": "2 3", "output": "5", "testtype": "stdin"}]),
        "private_test_cases": enc,
    }


def lcb_reply(prompt):
    if "even integers" in prompt:
        code = "def solve(nums):\n    return sum(x for x in nums if x % 2 == 0)"
    elif "palindrome" in prompt:
        code = ("def solve(s):\n    t = ''.join(c.lower() for c in s if c.isalnum())\n"
                "    return t == t[::-1]")
    elif "smallest `i`" in prompt:
        code = ("def solve(nums, target):\n    for i in range(len(nums)):\n"
                "        for j in range(i + 1, len(nums)):\n"
                "            if nums[i] + nums[j] == target:\n                return [i, j]\n"
                "    return []")
    elif "run of equal" in prompt:
        code = ("def solve(s):\n    out = []\n    for ch in s:\n"
                "        if out and out[-1][0] == ch:\n            out[-1][1] += 1\n"
                "        else:\n            out.append([ch, 1])\n    return out")
    elif "staircase" in prompt:
        code = ("def solve(n):\n    a, b = 1, 1\n    for _ in range(n):\n        a, b = b, a + b\n"
                "    return a")
    elif "Merge Intervals" in prompt or "non-overlapping intervals" in prompt:
        code = ("def solve(intervals):\n    out = []\n    for s, e in sorted(intervals):\n"
                "        if out and s <= out[-1][1]:\n            out[-1][1] = max(out[-1][1], e)\n"
                "        else:\n            out.append([s, e])\n    return out")
    elif "Maximum Subarray" in prompt or "largest sum" in prompt:
        code = ("def solve(nums):\n    best = cur = nums[0]\n    for x in nums[1:]:\n"
                "        cur = max(x, cur + x)\n        best = max(best, cur)\n    return best")
    elif "Word Frequency" in prompt or "word" in prompt.lower():
        code = ("import re\ndef solve(text):\n    out = {}\n"
                "    for w in re.findall(r'[A-Za-z0-9]+', text.lower()):\n"
                "        out[w] = out.get(w, 0) + 1\n    return out")
    else:
        code = "def solve(*a):\n    return None"
    return "```python\n" + code + "\n```"


def bfcl_reply(prompt):
    req = ""
    m = re.search(r"User request: (.*?)(?:\n|$)", prompt)
    if m:
        req = m.group(1).strip()
    if "Choices:" in prompt:
        letters = {
            "What is the weather in Paris right now?": "A",
            "Send an email to sam@example.com about tomorrow's meeting.": "B",
            "Add 17 and 25 for me.": "C",
            "Translate the word hello to Spanish.": "A",
        }
        return json.dumps({"answer": letters.get(req, "A")})
    if "Reply with a JSON list of tool calls" in prompt:
        calls = {
            "Add milk to my list.": [{"name": "add_item", "arguments": {"item": "milk"}}],
            "Also add eggs.": [{"name": "add_item", "arguments": {"item": "eggs"}}],
            "Remove milk.": [{"name": "remove_item", "arguments": {"item": "milk"}}],
            "Set my name to ada.": [{"name": "set_name", "arguments": {"name": "ada"}}],
            "Change it to grace.": [{"name": "set_name", "arguments": {"name": "grace"}}],
            "Add dune to my reading list.": [{"name": "add_item", "arguments": {"item": "dune"}}],
            "Add foundation too.": [{"name": "add_item", "arguments": {"item": "foundation"}}],
            "Remove dune.": [{"name": "remove_item", "arguments": {"item": "dune"}}],
            "Add bread to my errands.": [{"name": "add_item", "arguments": {"item": "bread"}}],
            "Thanks, that is all.": [],
            "Actually remove bread.": [{"name": "remove_item", "arguments": {"item": "bread"}}],
        }
        return json.dumps(calls.get(req, []))
    calls = {
        "What is the weather in Paris in celsius?": {"name": "get_weather", "arguments": {"city": "Paris", "unit": "celsius"}},
        "Add 17 and 25.": {"name": "add_numbers", "arguments": {"a": 17, "b": 25}},
        "Email sam@example.com with the subject Meeting and the body See you at three.": {
            "name": "send_email", "arguments": {"to": "sam@example.com", "subject": "Meeting", "body": "See you at three."}},
        "Search the web for python release notes and show 5 results.": {
            "name": "search_web", "arguments": {"query": "python release notes", "limit": 5}},
    }
    return json.dumps(calls.get(req, {"name": "none", "arguments": {}}))


def longctx_reply(prompt):
    if "Reply with only the code" in prompt:
        m = re.search(r"access code for (vault-[a-z0-9]+) is (\d+)", prompt)
        return "The code is " + (m.group(2) if m else "0")
    m = re.search(r"reference code for (vault-[a-z0-9]+)", prompt)
    code_m = re.search(r"window uses reference code (\d+)", prompt)
    if not m or not code_m:
        return '{"answer": "A"}'
    code = code_m.group(1)
    for letter, val in re.findall(r"([A-D])\. (\d+)", prompt):
        if val == code:
            return json.dumps({"answer": letter})
    return '{"answer": "A"}'


class FakeSwap(BaseHTTPRequestHandler):
    hook = None
    timing = {"prompt_per_second": 120.0, "predicted_per_second": 50.0}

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
            self._send(200, {"running": []})
        else:
            self._send(404, {"ok": False})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        if self.path.startswith("/api/models/unload"):
            self._send(200, {"ok": True})
            return
        msgs = body.get("messages") or []
        prompt = "\n".join(str(m.get("content") or "") for m in msgs if isinstance(m, dict))
        hook = FakeSwap.hook or (lambda p: "ok")
        content = hook(prompt)
        self._send(200, {
            "choices": [{"message": {"role": "assistant", "content": content},
                         "finish_reason": "stop"}],
            "timings": {
                "prompt_per_second": FakeSwap.timing["prompt_per_second"],
                "predicted_per_second": FakeSwap.timing["predicted_per_second"],
                "prompt_n": 123, "predicted_n": 45, "cache_n": 0,
            },
            "usage": {"prompt_tokens": 123, "completion_tokens": 45},
        })


def main():
    data_dir = ROOT / "benchmarks" / "data"
    tmp = Path(tempfile.mkdtemp(prefix="ps116_test_"))
    server = None
    try:
        # 1. Catalog, manifests, shipped samples.
        st = pb.dataset_status(data_dir)
        payload = ps.suite_payload(ROOT, data_dir)
        by_id = {s["id"]: s for s in payload}
        ck("ps116_suites_registered_and_shipped",
           len(payload) == 3 and all(s["public_suite"] and s["data_present"] for s in payload)
           and by_id["livecodebench_style"]["items"] == 8
           and by_id["bfcl_style"]["items"] == 12 and by_id["longctx_style"]["items"] == 16
           and all(s["data_present"] and st[s["id"]]["present"] for s in payload)
           and all(s["source_urls"] and all(u.startswith("https://") for u in s["source_urls"]) for s in payload)
           and all(s["spec_version"] and s["limits"] and s["help"] and s["estimate_quick"] and s["estimate_full"]
                   for s in payload)
           and all(s["source_url"] in s["help"] or s["source_urls"][0] in s["help"] for s in payload)
           and pb.benchmark_by_id("livecodebench_style")["title"] == "LiveCodeBench-style coding"
           and len(pb.BENCHMARKS) == 18,
           {s["id"]: (s["items"], s["data_present"]) for s in payload})

        lcb = ps.load_items("livecodebench_style", data_dir)
        bf = ps.load_items("bfcl_style", data_dir)
        lc = ps.load_items("longctx_style", data_dir)
        lq, lqi = pb.sample_items("livecodebench_style", lcb, "quick")
        bq, bqi = pb.sample_items("bfcl_style", bf, "quick")
        cq, cqi = pb.sample_items("longctx_style", lc, "quick")
        cf, cfi = pb.sample_items("longctx_style", lc, "full")
        ck("ps116_sample_load_quick_full_determinism",
           len(lcb) == 8 and len(bf) == 12 and len(lc) == 16
           and len(lq) == 4 and len(bq) == 6 and len(cq) == 8 and len(cf) == 16
           and lqi["is_sample"] is True and cqi["is_sample"] is True and cfi["is_sample"] is False
           and [x["id"] for x in cq] == [x["id"] for x in ps.sample_items("longctx_style", lc, "quick")[0]]
           and sorted({x["window_label"] for x in cq}) == ["128k", "256k", "32k", "8k"]
           and all(sum(1 for x in cq if x["window_label"] == w) == 2 for w in ["8k", "32k", "128k", "256k"])
           and all(x["contest_date"] and ps.LIVE_CODE_START <= x["contest_date"] <= ps.LIVE_CODE_CUTOFF
                   for x in lcb)
           and {x["category"] for x in bf} == {"multiple_choice", "single_turn", "multi_turn_chain"}
           and all(len(x.get("turns") or []) >= 2 for x in bf if x["category"] == "multi_turn_chain"),
           {"lcb": len(lcb), "bf": len(bf), "lc": len(lc), "quick_lc": len(cq)})

        # 2. LiveCodeBench-style scoring math: hidden tests, pass@1, official formula, date window.
        good = lcb_reply(ps.build_messages("livecodebench_style", lcb[0])[0]["content"])
        ok_g, dg = ps.score_item("livecodebench_style", lcb[0], good, ROOT)
        bad = "```python\ndef solve(nums):\n    return 0\n```"
        ok_b, db = ps.score_item("livecodebench_style", lcb[0], bad, ROOT)
        ok_n, dn = ps.score_item("livecodebench_style", lcb[0], "I cannot answer.", ROOT)
        ok_all = True
        for it in lcb:
            r = ps.score_item("livecodebench_style", it,
                              lcb_reply(ps.build_messages("livecodebench_style", it)[0]["content"]), ROOT)
            ok_all = ok_all and r[0]
        summ = ps.summarize_run("livecodebench_style", lcb, [
            {"item_id": it["id"], "correct": i % 2 == 0, "pass_at_1": 1.0 if i % 2 == 0 else 0.0,
             "tests_passed": 4, "tests_total": 4} for i, it in enumerate(lcb)])
        ck("ps116_livecodebench_scoring_math_and_pass_at_1",
           ok_g and dg["pass_at_1"] == 1.0 and dg["tests_passed"] == 4 and dg["tests_total"] == 4
           and not ok_b and db["pass_at_1"] == 0.0 and db["tests_passed"] == 1
           and not ok_n and dn["code_extracted"] is False
           and ok_all and ps.extract_python_code("```python\nprint(1)\n```") == "print(1)"
           and abs(ps.pass_at_k(1, 1, 1) - 1.0) < 1e-9 and ps.pass_at_k(1, 0, 1) == 0.0
           and abs(ps.pass_at_k(10, 2, 1) - 0.2) < 1e-9
           and abs(ps.pass_at_k(10, 2, 5) - (1.0 - 56.0 / 252.0)) < 1e-9
           and summ["pass_at_1"] == 0.5 and summ["pass_at_1_pct"] == 50.0 and summ["problems"] == 8
           and len(summ["pass_at_1_per_problem"]) == 8,
           {"good": dg, "bad": db, "none": dn, "summ": summ.get("pass_at_1")})

        # 3. BFCL-style scoring math: multiple choice, AST checker, multi-turn state/response, V4 weights.
        mc = next(x for x in bf if x["category"] == "multiple_choice")
        st_it = next(x for x in bf if x["id"] == "bfcl-style-st-001")
        st2 = next(x for x in bf if x["id"] == "bfcl-style-st-002")
        st4 = next(x for x in bf if x["id"] == "bfcl-style-st-004")
        mt = next(x for x in bf if x["id"] == "bfcl-style-mt-001")
        mt_empty = next(x for x in bf if x["id"] == "bfcl-style-mt-004")
        mc_ok = ps.score_item("bfcl_style", mc, '{"answer": "A"}', ROOT)[0]
        mc_bad = ps.score_item("bfcl_style", mc, '{"answer": "B"}', ROOT)[0]
        ast_ok = ps.score_item("bfcl_style", st_it,
                               '{"name":"get_weather","arguments":{"city":"Paris","unit":"celsius"}}', ROOT)[0]
        ast_missing = ps.score_item("bfcl_style", st_it,
                                    '{"name":"get_weather","arguments":{"city":"Paris","extra":1}}', ROOT)[0]
        ast_extra = ps.score_item("bfcl_style", st2, '{"name":"add_numbers","arguments":{"a":17}}', ROOT)[0]
        ast_str_for_int = ps.score_item("bfcl_style", st4,
                                        '{"name":"search_web","arguments":{"query":"python release notes","limit":"5"}}', ROOT)[0]
        ast_python = ps.score_item("bfcl_style", st2, "add_numbers(a=17, b=25)", ROOT)[0]
        ast_two = ps.score_item("bfcl_style", st2,
                                '[{"name":"add_numbers","arguments":{"a":17,"b":25}},'
                                '{"name":"add_numbers","arguments":{"a":1,"b":1}}]', ROOT)[0]
        mt_calls = [[{"name": "add_item", "arguments": {"item": "milk"}}],
                    [{"name": "add_item", "arguments": {"item": "eggs"}}],
                    [{"name": "remove_item", "arguments": {"item": "milk"}}]]
        mt_ok = ps.score_item("bfcl_style", mt, mt_calls, ROOT)[0]
        mt_wrong = ps.score_item("bfcl_style", mt,
                                 [[{"name": "add_item", "arguments": {"item": "milk"}}],
                                  [{"name": "add_item", "arguments": {"item": "bread"}}],
                                  [{"name": "remove_item", "arguments": {"item": "milk"}}]], ROOT)[0]
        mt_skip = ps.score_item("bfcl_style", mt_empty,
                                [[{"name": "add_item", "arguments": {"item": "bread"}}], [],
                                 [{"name": "remove_item", "arguments": {"item": "bread"}}]], ROOT)[0]
        mt_turn_miss = ps.score_item("bfcl_style", mt_empty,
                                     [[{"name": "add_item", "arguments": {"item": "bread"}}], [],
                                      [{"name": "add_item", "arguments": {"item": "bread"}}]], ROOT)[0]
        w_all = ps.bfcl_weighted_overall({"non_live": 100, "live": 50, "irrelevance": 0,
                                          "multi_turn": 25, "agentic": 10})
        w_cov = ps.bfcl_weighted_overall({"non_live": 100, "multi_turn": 0})
        bsum = ps.summarize_run("bfcl_style", bf, [
            {"item_id": it["id"], "correct": (it["category"] != "multi_turn_chain"),
             "category": it["category"]} for it in bf])
        ck("ps116_bfcl_scoring_math_and_multiturn",
           mc_ok and not mc_bad
           and ast_ok and not ast_missing and not ast_extra and not ast_str_for_int
           and ast_python and not ast_two
           and mt_ok and not mt_wrong and mt_skip and not mt_turn_miss
           and abs(w_all - (100 * .1 + 50 * .1 + 0 * .1 + 25 * .3 + 10 * .4)) < 1e-6
           and abs(w_cov - 25.0) < 1e-6
           and bsum["category_accuracy"].get("multiple_choice") == 100.0
           and bsum["category_accuracy"].get("multi_turn_chain") == 0.0
           and bsum["covered_overall"] == 25.0
           and bsum["official"] is False and "renormalised" in bsum["note"],
           {"mc": (mc_ok, mc_bad), "ast": (ast_ok, ast_missing, ast_extra, ast_str_for_int, ast_python, ast_two),
            "mt": (mt_ok, mt_wrong, mt_skip, mt_turn_miss), "w": (w_all, w_cov), "bsum": bsum})

        # 4. Long-context sizes: 4 windows, same task family, scale by tokens, deterministic, scoring.
        shape = {w: {"items": 0, "recall": 0, "accuracy": 0, "words": set(), "tokens": set()}
                 for _, w in ps.LONGCTX_WINDOWS}
        for it in lc:
            s = shape[it["window_label"]]
            s["items"] += 1
            s["recall" if it["kind"] == "recall" else "accuracy"] += 1
            s["words"].add(it["words"])
            s["tokens"].add(it["target_tokens_est"])
        same_task = all(s["items"] == 4 and s["recall"] == 2 and s["accuracy"] == 2 for s in shape.values())
        scales = all(0.7 <= (it["words"] / it["target_tokens_est"]) <= 0.8 for it in lc)
        det_a = ps.longctx_make_item(ps.longctx_spec(data_dir), 8192, "recall", 0)
        det_b = ps.longctx_make_item(ps.longctx_spec(data_dir), 8192, "recall", 0)
        r_it = next(x for x in lc if x["kind"] == "recall")
        a_it = next(x for x in lc if x["kind"] == "accuracy")
        rec_ok = ps.score_item("longctx_style", r_it, "code: " + r_it["answer"], ROOT)[0]
        rec_bad = ps.score_item("longctx_style", r_it, "code: 000000", ROOT)[0]
        acc_ok = ps.score_item("longctx_style", a_it, '{"answer": "' + "ABCD"[a_it["answer_index"]] + '"}', ROOT)[0]
        acc_bad = ps.score_item("longctx_style", a_it, '{"answer": "' + "ABCD"[(a_it["answer_index"] + 1) % 4] + '"}', ROOT)[0]
        rows_a = [{"item_id": x["id"], "correct": True, "metric": x["kind"],
                   "window": x["window_label"], "prompt_per_second": 100.0, "predicted_per_second": 50.0,
                   "prompt_tokens": 8000} for x in lc]
        rows_b = [dict(r, predicted_per_second=10.0, prompt_per_second=20.0) for r in rows_a]
        sum_a = ps.summarize_run("longctx_style", lc, rows_a)
        sum_b = ps.summarize_run("longctx_style", lc, rows_b)
        rows_wrong = [dict(r, correct=False) for r in rows_a]
        sum_w = ps.summarize_run("longctx_style", lc, rows_wrong)
        ck("ps116_longcontext_sizes_and_speed_separate",
           same_task and scales and det_a["answer"] == det_b["answer"] and det_a["prompt"] == det_b["prompt"]
           and sorted(shape) == ["128k", "256k", "32k", "8k"]
           and shape["8k"]["tokens"] == {8192} and shape["32k"]["tokens"] == {32768}
           and shape["128k"]["tokens"] == {131072} and shape["256k"]["tokens"] == {262144}
           and rec_ok and not rec_bad and acc_ok and not acc_bad
           and sort_win(sum_a) == ["128k", "256k", "32k", "8k"]
           and sum_a["windows"]["256k"]["output_tokens_per_second"] == 50.0
           and sum_b["windows"]["256k"]["output_tokens_per_second"] == 10.0
           and sum_a["overall_accuracy_pct"] == 100.0 and sum_b["overall_accuracy_pct"] == 100.0
           and sum_w["overall_accuracy_pct"] == 0.0
           and sum_a["speed_separate_from_accuracy"] is True,
           {"shape": {k: v["tokens"] for k, v in shape.items()},
            "speed_a": sum_a["windows"]["256k"]["output_tokens_per_second"],
            "speed_b": sum_b["windows"]["256k"]["output_tokens_per_second"]})

        # 5. Offline fallback and official downloader format (no network).
        off_dir = tmp / "data_offline"
        shutil.copytree(data_dir / "livecodebench_style", off_dir / "livecodebench_style")
        (off_dir / "livecodebench_style" / "official.jsonl").unlink(missing_ok=True)
        fallback = ps.load_livecodebench_style(off_dir)
        row_ok = make_official_lcb_line(1, "2025-01-10")
        row_old = make_official_lcb_line(2, "2022-01-01")
        conv = ps.official_livecodebench_to_item(row_ok, 1)
        expected_tests = [t for t in conv["tests"]]
        with open(off_dir / "livecodebench_style" / "official.jsonl", "w", encoding="utf-8") as f:
            for r in (conv, ps.official_livecodebench_to_item(row_old, 2)):
                f.write(json.dumps(r) + "\n")
        official_loaded = ps.load_livecodebench_style(off_dir)
        dec = ps.decode_official_private_tests(row_ok["private_test_cases"])
        ck("ps116_offline_fallback_and_official_loader",
           len(fallback) == 8 and all(x["id"].startswith("lcb-style-") for x in fallback)
           and len(official_loaded) == 1 and official_loaded[0]["id"] == "lcb-official-q1"
           and len(dec) == 1 and dec[0]["output"] == "3"
           and len(expected_tests) == 2 and all(t["kind"] == "stdin" for t in expected_tests)
           and "livecodebench_style" in fetch.BUILDERS
           and fetch.PIN["livecodebench_style"]["sha"] == ps.LIVE_CODE_PIN
           and ps.official_livecodebench_to_item(row_ok, 1)["function_name"] == ""
           and ps.score_item("livecodebench_style", official_loaded[0],
                             "```python\na, b = map(int, input().split())\nprint(a + b)\n```", ROOT)[0],
           {"fallback": len(fallback), "official": len(official_loaded), "tests": len(expected_tests)})

        # 6. Page and runner wiring (source checks; no browser).
        idx = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        card_f = idx[idx.find('id="pb-run"'):idx.find('id="dg-card"')]
        card_f = card_f[:card_f.find("</details>", card_f.find("Saved public benchmark runs"))]
        js_pub = js[js.find("/* ---------------- Public benchmarks"):js.find("function bmResourceLine")]
        ck("ps116_page_and_runner_wiring",
           "function pbSuites()" in js and "pbSuites().filter" in js
           and "Public-style suites (our own, not official leaderboards)" in js
           and "Time estimate before start:" in js and "b.public_suite" in js
           and "run.suite_summary" in js and "pb-run-suite" in js
           and "three public-style suites" in idx and "not official leaderboard runs" in idx
           and "https://" not in js_pub and "http://" not in js_pub and "\u2014" not in js_pub
           and "https://" not in card_f and "\u2014" not in card_f
           and "LiveCodeBench-style coding" in card_f,
           {"card_f": len(card_f), "js_pub": len(js_pub)})

        # 7. Runner integration with a fake llama-swap server: all three suites save real code-scored runs.
        FakeSwap.hook = None
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeSwap)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_address[1]
        swap_url = f"http://127.0.0.1:{port}"
        runs_dir = tmp / "runs"
        svc = bm.BenchmarkService(ROOT, tmp / "svcdata", {"llama_swap": swap_url},
                                  chat_models=[], finetune_service=None,
                                  config_path=ROOT / "config" / "benchmark-tests.json",
                                  ram_limit_gb=19.2, public_data_dir=data_dir,
                                  public_runs_dir=runs_dir)
        svc.gpu_wait_state = lambda: {"ready": True, "reasons": [], "message": "ready (test stub)",
                                      "gpu": {"ok": True, "used_mib": 1000, "free_mib": 11000}}
        FakeSwap.timing = {"prompt_per_second": 120.0, "predicted_per_second": 50.0}

        FakeSwap.hook = lcb_reply
        r_lcb = svc.start_public_run({"benchmark": "livecodebench_style", "size": "full",
                                      "model": "fake-model", "configuration": "model_only"})
        run_lcb = r_lcb.get("run") or {}
        FakeSwap.hook = bfcl_reply
        r_bf = svc.start_public_run({"benchmark": "bfcl_style", "size": "full",
                                     "model": "fake-model", "configuration": "model_only"})
        run_bf = r_bf.get("run") or {}
        FakeSwap.hook = longctx_reply
        r_lc = svc.start_public_run({"benchmark": "longctx_style", "size": "quick",
                                     "model": "fake-model", "configuration": "model_only"})
        run_lc = r_lc.get("run") or {}
        md_lcb = (runs_dir / run_lcb["run_id"] / "run.md").read_text(encoding="utf-8")
        md_bf = (runs_dir / run_bf["run_id"] / "run.md").read_text(encoding="utf-8")
        md_lc = (runs_dir / run_lc["run_id"] / "run.md").read_text(encoding="utf-8")
        state = svc.public_bench_state()
        suites_state = {s["id"]: s for s in state["reference"]["suites"]}
        lc_rows = [json.loads(x) for x in (runs_dir / run_lc["run_id"] / "responses.jsonl")
                   .read_text(encoding="utf-8").splitlines() if x.strip()]
        ck("ps116_runner_integration_scores_and_summaries",
           r_lcb.get("ok") is True and run_lcb.get("score") == 100.0
           and run_lcb.get("suite_summary", {}).get("pass_at_1") == 1.0
           and run_lcb.get("public_suite") is True and run_lcb.get("scorer", {}).get("official") is False
           and run_lcb.get("scorer", {}).get("version") == ps.VERSION
           and len(run_lcb.get("suite_summary", {}).get("pass_at_1_per_problem") or []) == 8
           and "pass@1 per problem" in md_lcb and ps.LIVE_CODE_URL in md_lcb
           and "Limits:" in md_lcb and "Official leaderboard score: no" in md_lcb
           and r_bf.get("ok") is True and run_bf.get("score") == 100.0
           and run_bf.get("suite_summary", {}).get("covered_overall") == 100.0
           and run_bf.get("suite_summary", {}).get("category_accuracy", {}).get("multi_turn_chain") == 100.0
           and "BFCL-style category scores" in md_bf and ps.BFCL_URL in md_bf
           and len([x for x in (runs_dir / run_bf["run_id"] / "responses.jsonl")
                    .read_text(encoding="utf-8").splitlines() if x.strip()]) == 12
           and r_lc.get("ok") is True and run_lc.get("score") == 100.0
           and run_lc.get("suite_summary", {}).get("overall_accuracy_pct") == 100.0
           and sorted(run_lc.get("suite_summary", {}).get("windows", {})) == ["128k", "256k", "32k", "8k"]
           and run_lc.get("suite_summary", {}).get("windows", {}).get("256k", {}).get("output_tokens_per_second") == 50.0
           and run_lc.get("speed", {}).get("available") is True
           and len(lc_rows) == 8 and all(r.get("prompt_tokens") == 123 for r in lc_rows)
           and all(r.get("predicted_per_second") == 50.0 for r in lc_rows)
           and "Long-context accuracy and speed per window" in md_lc and ps.RULER_URL in md_lc
           and (suites_state["livecodebench_style"].get("measured") or {}).get("score") == 100.0
           and (suites_state["bfcl_style"].get("measured_configs", {}).get("model_only") or {}).get("score") == 100.0
           and (suites_state["longctx_style"].get("measured") or {}).get("score") == 100.0
           and len(state["reference"]["benchmarks"]) == 18,
           {"lcb": (r_lcb.get("ok"), run_lcb.get("score")), "bf": (r_bf.get("ok"), run_bf.get("score")),
            "lc": (r_lc.get("ok"), run_lc.get("score"), run_lc.get("suite_summary", {}).get("windows", {}).get("256k"))})

        # 8. Refusals: full-stack all-modes for a suite is refused; missing data refused.
        err = ""
        try:
            svc.start_public_run({"benchmark": "bfcl_style", "size": "quick", "configuration": "full_stack",
                                  "mode": "all"})
        except Exception as e:
            err = str(e)
        ck("ps116_refusals_plain",
           "one mode at a time" in err and "public-style suite" in err.lower(),
           {"err": err})

        # Pass 134b: the banned-name scan is wired into this suite run, so a
        # tracker file with a banned name fails the run.
        scan = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "banned_names_scan_test.py")],
                              cwd=str(ROOT), capture_output=True, text=True, timeout=180)
        ck("banned_names_scan_passes",
           scan.returncode == 0 and "PASS: no banned names" in scan.stdout,
           {"returncode": scan.returncode, "tail": (scan.stdout or "")[-400:]})
    finally:
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    total = len(CHECKS)
    print(f"RESULT: {'PASS' if passed == total else 'FAIL'} ({passed}/{total})")
    return 0 if passed == total else 1


def sort_win(summary):
    return sorted((summary.get("windows") or {}).keys())


if __name__ == "__main__":
    sys.exit(main())
