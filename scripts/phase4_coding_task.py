#!/usr/bin/env python3
"""Phase 4 hard coding task on Ornith (Bubba 9B).

Direct llama-server on 127.0.0.1:8083, Ornith-1.5-9B-Q4_K_M, q8_0 KV, -fa on,
32k context, thinking on (default), temperature 0, seed 42. The model writes a
dependency-aware task scheduler module. A hidden test file checks the API.
One fix turn is allowed if the first attempt fails the tests. All attempts kept.
Evidence: logs/phase4-coding-task.txt / .json, logs/bench-responses/phase4-coding-task-*.json,
logs/phase4-coding-task/attempt*/task_scheduler.py and test_task_scheduler.py,
logs/phase4-server-coding-task.log.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase4-coding-task.txt"
OUT_JSON = c.LOGS / "phase4-coding-task.json"
DIR = c.LOGS / "phase4-coding-task"
RESP_DIR = c.LOGS / "bench-responses"
ORNITH = c.MODELS / "Ornith-1.5-9B-Q4_K_M.gguf"
BASE = "http://127.0.0.1:8083"
MAX_TOKENS = 8192  # llama.cpp counts reasoning + answer in max_tokens; 4096 was too small (first run kept as *-cap4096)
log = c.Tee(OUT_TXT)

SYSTEM = "You are an expert Python programmer. Write correct, complete, self-contained Python 3 code. Use only the standard library."
TASK = """Write a Python module that implements a deterministic dependency-aware task scheduler.

Required API:
- class CycleError(Exception): raised when the task graph contains a cycle.
- def schedule(tasks: dict[str, list[str]]) -> list[str]:
    tasks maps a task name to its list of dependency names (dependencies must run first).
    Return a list of all task names in a valid execution order (every dependency before its dependents).
    When several tasks have no unmet dependencies, pick the alphabetically smallest name first (deterministic).
    If a task lists a dependency that is not a key in tasks, raise ValueError whose message includes the missing dependency name.
    If the graph contains a cycle (including a self-dependency), raise CycleError whose message includes at least one task name that is part of a cycle.
    An empty dict returns [].
- def critical_path(tasks: dict[str, list[str]], durations: dict[str, float]) -> float:
    Return the minimum total time needed to finish all tasks when any number of tasks may run in parallel.
    Each task's duration must be a positive number; missing or non-positive durations raise ValueError.
    Raise ValueError for unknown dependencies; raise CycleError for cycles (use the same rules as schedule).

Write only the Python code in one code block. No explanations."""

TEST_CODE = r'''import random
import sys

sys.path.insert(0, ".")
import task_scheduler as ts

RESULTS = []


def check(name, fn):
    try:
        fn()
        RESULTS.append((name, True, ""))
    except Exception as e:  # noqa: BLE001
        RESULTS.append((name, False, f"{type(e).__name__}: {e}"))


def expect_raises(exc, fn, must_contain=None):
    try:
        fn()
    except exc as e:
        if must_contain is not None and must_contain not in str(e):
            raise AssertionError(f"message {str(e)!r} does not contain {must_contain!r}")
        return
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"wrong exception {type(e).__name__}: {e}")
    raise AssertionError(f"did not raise {exc.__name__}")


def t_empty_schedule():
    assert ts.schedule({}) == [], "empty dict must give []"


def t_independent_alphabetical():
    assert ts.schedule({"c": [], "a": [], "b": []}) == ["a", "b", "c"]


def t_chain():
    assert ts.schedule({"b": ["a"], "c": ["b"], "a": []}) == ["a", "b", "c"]


def t_diamond_tie_break():
    assert ts.schedule({"d": ["b", "c"], "b": ["a"], "c": ["a"], "a": []}) == ["a", "b", "c", "d"]
    assert ts.schedule({"x": [], "z": ["x"], "y": [], "w": ["z", "y"]}) == ["x", "y", "z", "w"]


def t_duplicate_dependency():
    assert ts.schedule({"b": ["a", "a"], "a": []}) == ["a", "b"]


def t_unknown_dependency():
    expect_raises(ValueError, lambda: ts.schedule({"a": ["ghost"]}), "ghost")
    expect_raises(ValueError, lambda: ts.critical_path({"a": ["ghost"]}, {"a": 1}), "ghost")


def t_self_cycle():
    expect_raises(ts.CycleError, lambda: ts.schedule({"a": ["a"]}), "a")
    expect_raises(ts.CycleError, lambda: ts.critical_path({"a": ["a"]}, {"a": 1}), "a")


def t_two_cycle():
    expect_raises(ts.CycleError, lambda: ts.schedule({"a": ["b"], "b": ["a"], "c": []}))
    expect_raises(ts.CycleError, lambda: ts.critical_path({"a": ["b"], "b": ["a"]}, {"a": 1, "b": 1}))


def t_cycle_with_tail():
    expect_raises(ts.CycleError, lambda: ts.schedule({"a": [], "b": ["a", "c"], "c": ["b"]}), "b")


def t_critical_path_diamond():
    assert abs(ts.critical_path({"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]},
                                {"a": 1, "b": 2, "c": 3, "d": 4}) - 8) < 1e-9


def t_critical_path_parallel():
    assert abs(ts.critical_path({"a": [], "b": [], "c": ["a", "b"]},
                                {"a": 5, "b": 2, "c": 1.5}) - 6.5) < 1e-9


def t_critical_path_empty():
    assert ts.critical_path({}, {}) == 0


def t_critical_path_bad_durations():
    expect_raises(ValueError, lambda: ts.critical_path({"a": []}, {}))
    expect_raises(ValueError, lambda: ts.critical_path({"a": []}, {"a": 0}))
    expect_raises(ValueError, lambda: ts.critical_path({"a": []}, {"a": -1}))


def t_critical_path_chain():
    n = 50
    tasks = {"t%03d" % i: ([] if i == 0 else ["t%03d" % (i - 1)]) for i in range(n)}
    durations = {"t%03d" % i: 1.0 for i in range(n)}
    assert abs(ts.critical_path(tasks, durations) - 50.0) < 1e-9


def t_large_random_dag():
    rnd = random.Random(7)
    n = 200
    names = ["n%03d" % i for i in range(n)]
    tasks = {}
    for i, name in enumerate(names):
        deps = sorted({names[j] for j in rnd.sample(range(i), min(i, 4))}) if i else []
        tasks[name] = deps
    order = ts.schedule(tasks)
    assert sorted(order) == sorted(names), "not a permutation of the task names"
    pos = {x: k for k, x in enumerate(order)}
    for name, deps in tasks.items():
        for d in deps:
            assert pos[d] < pos[name], f"{d} must come before {name}"


def t_types():
    assert isinstance(ts.schedule({"a": []}), list)
    v = ts.critical_path({"a": []}, {"a": 2})
    assert isinstance(v, (int, float)) and v == 2


for fn in [
    t_empty_schedule, t_independent_alphabetical, t_chain, t_diamond_tie_break,
    t_duplicate_dependency, t_unknown_dependency, t_self_cycle, t_two_cycle,
    t_cycle_with_tail, t_critical_path_diamond, t_critical_path_parallel,
    t_critical_path_empty, t_critical_path_bad_durations, t_critical_path_chain,
    t_large_random_dag, t_types,
]:
    check(fn.__name__, fn)

passed = sum(1 for _n, ok, _m in RESULTS if ok)
for name, ok, msg in RESULTS:
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  ->  " + msg))
print(f"SUMMARY passed={passed}/{len(RESULTS)}")
sys.exit(0 if passed == len(RESULTS) else 1)
'''


def extract_code(text):
    if not text:
        return ""
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.S)
    if m:
        return max(m, key=len).strip() + "\n"
    return text.strip() + "\n"


def start_server(ctx=32768):
    c.kill_all()
    time.sleep(1.0)
    gpu_before = c.gpu_mem()
    ram_before = c.ram_status()
    log_path = c.LOGS / "phase4-server-coding-task.log"
    logf = open(log_path, "w", encoding="utf-8", errors="replace")
    args = [str(c.SERVER_BIN), "--host", c.HOST, "--port", "8083", "--model", str(ORNITH),
            "--alias", "bubba-9b", "--ctx-size", str(ctx), "--n-gpu-layers", "99", "-lv", "4",
            "--jinja", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen(args, cwd=str(c.ROOT), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    while time.perf_counter() - t0 < 240:
        if p.poll() is not None:
            raise RuntimeError(f"Ornith server exited early code={p.returncode}; tail={c.tail(log_path, 12)}")
        st, _b, _e = c.http_request("GET", BASE + "/health", timeout=2)
        if st == 200:
            return p, logf, log_path, round(time.perf_counter() - t0, 3), gpu_before, ram_before
        time.sleep(0.3)
    raise RuntimeError(f"Ornith server health timeout; tail={c.tail(log_path, 12)}")


def run_tests(attempt_dir):
    test_path = attempt_dir / "test_task_scheduler.py"
    test_path.write_text(TEST_CODE, encoding="utf-8", newline="\n")
    proc = subprocess.run([sys.executable, "-B", str(test_path)], cwd=str(attempt_dir),
                          capture_output=True, text=True, timeout=120)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out


def attempt(chat_log, n, res):
    t0 = time.perf_counter()
    st, resp, _e = c.http_request("POST", BASE + "/v1/chat/completions", chat_log, timeout=900)
    elapsed = round(time.perf_counter() - t0, 3)
    c.write_json(RESP_DIR / f"phase4-coding-task-attempt{n}.json",
                 {"request": chat_log, "http_status": st, "elapsed_s": elapsed, "response": resp})
    rec = {"attempt": n, "http_status": st, "elapsed_s": elapsed,
           "max_tokens": chat_log.get("max_tokens"),
           "thinking": (chat_log.get("chat_template_kwargs") or {}).get("enable_thinking", "default")}
    if st != 200 or not isinstance(resp, dict):
        rec["error"] = str(resp)[:600]
        res["attempts"].append(rec)
        log.log(f"  attempt {n}: HTTP {st} error={rec['error']}")
        return None
    ch = (resp.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    code = extract_code(content)
    attempt_dir = DIR / f"attempt{n}"
    attempt_dir.mkdir(parents=True, exist_ok=True)
    (attempt_dir / "task_scheduler.py").write_text(code, encoding="utf-8", newline="\n")
    (attempt_dir / "response.txt").write_text(content, encoding="utf-8")
    rc, test_out = run_tests(attempt_dir)
    (attempt_dir / "test_output.txt").write_text(test_out, encoding="utf-8")
    rec.update({
        "finish_reason": ch.get("finish_reason"),
        "reasoning_chars": len(reasoning),
        "content_chars": len(content),
        "code_chars": len(code),
        "code_lines": code.count("\n"),
        "usage": resp.get("usage"),
        "timings": resp.get("timings"),
        "tests_exit_code": rc,
        "tests_passed": rc == 0,
        "test_summary": [ln for ln in test_out.splitlines() if ln.startswith(("PASS", "FAIL", "SUMMARY"))],
        "gpu_after": c.gpu_mem(),
        "ram_after": c.ram_status(),
    })
    res["attempts"].append(rec)
    log.log(f"  attempt {n}: HTTP 200 {elapsed}s finish={rec['finish_reason']} completion_tokens={(resp.get('usage') or {}).get('completion_tokens')} "
            f"reasoning_chars={rec['reasoning_chars']} code_lines={rec['code_lines']} predicted_tps={(rec['timings'] or {}).get('predicted_per_second')}")
    for ln in rec["test_summary"]:
        log.log("    " + ln)
    log.log(f"    gpu={(rec['gpu_after'] or {}).get('used_mib')} MiB ram={(rec['ram_after'] or {}).get('used_gb')} GB")
    return {"content": content, "reasoning": reasoning, "code": code, "test_out": test_out, "rc": rc}


def main():
    log.log(f"=== Phase 4 Ornith coding task started {c.now()} ===")
    DIR.mkdir(parents=True, exist_ok=True)
    res = {"started": c.now(), "build": "b13435 (0c93da0d7)", "model": "Ornith-1.5-9B-Q4_K_M.gguf",
           "kv": "q8_0", "ctx_size": 32768, "thinking": "default (on)", "temperature": 0, "seed": 42,
           "max_tokens": MAX_TOKENS, "task": TASK, "attempts": []}
    proc = None
    logf = None
    try:
        proc, logf, log_path, load_s, gpu_before, ram_before = start_server(32768)
        res["server"] = {"load_s": load_s, "gpu_before": gpu_before, "gpu_after": c.gpu_mem(),
                         "ram_after": c.ram_status(), "log": str(log_path)}
        log.log(f"Ornith loaded in {load_s}s; gpu={res['server']['gpu_after']}")
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": TASK}]
        chat_log = {"model": "bubba-9b", "messages": messages, "temperature": 0, "seed": 42,
                    "max_tokens": MAX_TOKENS, "cache_prompt": False}
        r1 = attempt(chat_log, 1, res)
        if r1 is not None and r1["rc"] != 0:
            log.log("  attempt 1 failed the hidden tests; sending one fix turn (thinking off)")
            if r1["code"].strip():
                messages2 = messages + [
                    {"role": "assistant", "content": r1["content"]},
                    {"role": "user", "content": "The hidden tests failed with this output:\n\n" + r1["test_out"][-3000:] +
                     "\n\nFix the module. Return the full corrected Python code in one code block only."},
                ]
            else:
                messages2 = messages + [
                    {"role": "user", "content": "Your previous attempt ran out of output tokens during reasoning and gave no code. "
                     "Output only the complete Python module in one code block now. Do not use thinking."},
                ]
            chat_log2 = {"model": "bubba-9b", "messages": messages2, "temperature": 0, "seed": 42,
                         "max_tokens": 4096, "cache_prompt": False,
                         "chat_template_kwargs": {"enable_thinking": False}}
            attempt(chat_log2, 2, res)
        res["passed"] = any(a.get("tests_passed") for a in res["attempts"])
        res["passed_on_attempt"] = next((a["attempt"] for a in res["attempts"] if a.get("tests_passed")), None)
        res["finished"] = c.now()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"CODING TASK ERROR: {res['error']}")
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=8)
            except Exception:
                pass
        if logf is not None:
            logf.close()
        c.kill_all()
        time.sleep(2.0)
        res["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(),
                              "llama_server_processes": c.llama_server_count()}
        c.write_json(OUT_JSON, res)
        log.log(f"result: passed={res.get('passed')} passed_on_attempt={res.get('passed_on_attempt')}")
        log.log(f"final state: {json.dumps(res['final_state'])}")
        log.log(f"=== Phase 4 Ornith coding task done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
