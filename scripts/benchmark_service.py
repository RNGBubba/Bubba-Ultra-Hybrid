#!/usr/bin/env python3
"""Benchmark runs for the BubbaAI local website (08 Benchmarks tab).

Reads the human-readable test catalog from config/benchmark-tests.json.
Saves every run as a folder on disk under the website data folder:
  benchmarks/runs/<run_id>/run.json   (indented record with every score)
  benchmarks/runs/<run_id>/run.md     (plain readable table of the same)
No run is ever overwritten: each start gets a new run id.

All catalog tests need the GPU: they load the chosen model through llama-swap
and ask the prompts. If the GPU or llama-swap is not ready, the service says
so plainly and returns waiting_for_gpu; it does not start a test.

A dry run writes the same record with clearly marked sample scores (made by a
hash, not by a model) so the tab, the files and the base-vs-fine-tuned
comparison can be proved without a model load or GPU work.
"""
import hashlib
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import finetune_service as ft  # noqa: E402

RUN_ID_RE = re.compile(r"^bm-[0-9]{8}-[0-9]{6}-[a-f0-9]{6}$")
VARIANTS = {"base": "Base model", "fine_tuned": "Fine-tuned model"}
DRY_NOTE = ("Dry run: sample scores from sample check passes made by a hash to check the flow. "
            "Each test score is the percent of sample checks passed. No model was loaded and no score is a real measurement.")
REAL_NOTE = "Scores from live replies through llama-swap on this PC. Each test score is the percent of checks that passed."


class BenchmarkCancelled(Exception):
    """Raised inside a run when the website is shutting down."""


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def norm_variant(value):
    s = str(value or "base").strip().lower().replace("-", "_")
    if s in ("base", "base_model"):
        return "base"
    if s in ("fine_tuned", "finetuned", "fine_tune", "fine"):
        return "fine_tuned"
    raise ValueError("variant must be base or fine_tuned")


def http_json(method, url, body=None, timeout=30):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        try:
            raw = e.read()
        except Exception:
            raw = b""
        try:
            parsed = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception:
            parsed = raw.decode("utf-8", errors="replace")
        return {"status": e.code, "body": parsed, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": None}
    except Exception as e:
        return {"status": None, "body": None, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {e}"}
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return {"status": status, "body": parsed, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "error": None}


def evaluate_answer(answer, check):
    raw = str(answer or "").strip()
    text = raw.lower()
    if check.get("exact_text") is not None:
        if text != str(check["exact_text"]).strip().lower():
            return False
    if check.get("must_be_json_object"):
        try:
            parsed = json.loads(raw)
        except Exception:
            return False
        if not isinstance(parsed, dict):
            return False
    if check.get("exact_lines") is not None:
        nonempty = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if len(nonempty) != int(check["exact_lines"]):
            return False
    if check.get("no_digits") and any(ch.isdigit() for ch in raw):
        return False
    if check.get("answer_regex"):
        try:
            if not re.search(str(check["answer_regex"]), raw, flags=re.IGNORECASE):
                return False
        except re.error:
            return False
    for word in check.get("must_include_all") or []:
        if str(word).lower() not in text:
            return False
    any_words = check.get("must_include_any") or []
    if any_words and not any(str(w).lower() in text for w in any_words):
        return False
    return True


def test_rules(t):
    """Return the readable prompt and pass rule for every check in one test."""
    out = []
    for i, c in enumerate(t.get("checks") or [], 1):
        d = {"check": i, "prompt": c.get("prompt") or "", "max_tokens": c.get("max_tokens")}
        for key in ("exact_text", "must_be_json_object", "exact_lines", "no_digits",
                    "must_include_all", "must_include_any", "answer_regex"):
            if key in c:
                d[key] = c[key]
        out.append(d)
    return out


def dry_score(model, variant, test, checks_total):
    """Deterministic sample check passes for a dry run; not a measurement of any model.

    The score always equals the percent of checks marked passed (0 to 100), so
    the saved score and checks agree. A fine-tuned sample passes one more sample
    check than the base sample for the same model string, so the sample compare
    view shows a gain.
    """
    checks_total = max(1, int(checks_total))
    seed = hashlib.sha256(f"dry|{model}|{test['id']}".encode("utf-8")).hexdigest()
    base_passed = 1 if checks_total == 1 else 1 + (int(seed[:8], 16) % 2)  # 1 or 2 checks
    base_passed = min(checks_total, base_passed)
    passed = min(checks_total, base_passed + 1) if variant == "fine_tuned" else base_passed
    score = round(100.0 * passed / checks_total, 1)
    checks = [{"check": i + 1, "passed": i < passed} for i in range(checks_total)]
    return score, passed, checks


def render_markdown(record):
    lines = [
        f"# Benchmark run {record['run_id']}",
        "",
        f"- Model: `{record['model']}`",
        f"- Model kind: {record.get('variant_label', record.get('variant'))}",
        f"- Date: {record.get('date')}",
        f"- Engine: {'Dry run (sample scores; no model loaded)' if record.get('dry_run') else 'GPU through llama-swap'}",
        f"- Average score: {record.get('average_score')} / 100",
        f"- State: {record.get('state')}",
        "",
        "## Scores",
        "",
        "| Test | Group | Score (0-100) | Checks passed | Needs GPU |",
        "| --- | --- | --- | --- | --- |",
    ]
    for t in record.get("tests") or []:
        lines.append(f"| {t.get('title')} (`{t.get('id')}`) | {t.get('group', '')} | {t.get('score')} | "
                     f"{t.get('checks_passed')} / {t.get('checks_total')} | {'yes' if t.get('requires_gpu') else 'no'} |")
    lines += ["", "## Test rules", ""]
    for t in record.get("tests") or []:
        lines.append(f"### {t.get('title')} (`{t.get('id')}`)")
        if t.get("description"):
            lines.append(t["description"])
        rules = t.get("rules") or []
        if not rules:
            lines.append("- No rule snapshot saved for this run.")
        for r in rules:
            parts = []
            if r.get("exact_text") is not None:
                parts.append(f"exact answer: {r['exact_text']}")
            if r.get("must_be_json_object"):
                parts.append("one JSON object only")
            if r.get("exact_lines") is not None:
                parts.append(f"exactly {r['exact_lines']} non-empty lines")
            if r.get("no_digits"):
                parts.append("no digits")
            if r.get("answer_regex"):
                parts.append(f"matches pattern {r['answer_regex']}")
            if r.get("must_include_all"):
                parts.append("includes all: " + ", ".join(str(x) for x in r["must_include_all"]))
            if r.get("must_include_any"):
                parts.append("includes one of: " + ", ".join(str(x) for x in r["must_include_any"]))
            prompt = re.sub(r"\s+", " ", str(r.get("prompt") or "")).strip()
            lines.append(f"- Check {r.get('check')}: {prompt}")
            lines.append(f"  - Pass rule: {'; '.join(parts) if parts else 'non-empty reply'}")
        lines.append("")
    lines += ["## Notes", ""]
    if record.get("label"):
        lines.append(f"- Label: {record['label']}")
    if record.get("fine_tune_run_id"):
        lines.append(f"- Linked fine-tune run: `{record['fine_tune_run_id']}`")
    if record.get("state") == "stopped":
        lines.append(f"- Stopped: {record.get('error') or 'Stopped before the run finished; partial results kept.'}")
    elif record.get("error"):
        lines.append(f"- Error: {record['error']}")
    lines.append(f"- {record.get('note', '')}")
    lines.append("- Test prompts and pass rules are in this `run.md`, in `run.json` and in `config/benchmark-tests.json`.")
    lines.append("")
    return "\n".join(lines)


def test_public_def(t):
    return {
        "id": t["id"], "title": t.get("title") or t["id"], "group": t.get("group") or "General",
        "description": t.get("description") or "", "based_on": t.get("based_on") or "",
        "requires_gpu": bool(t.get("requires_gpu", True)),
        "gpu_reason": t.get("gpu_reason") or "Loads the chosen model on the GPU.",
        "checks_count": len(t.get("checks") or []),
    }


class BenchmarkService:
    def __init__(self, root, data_dir, upstreams, chat_models=None, finetune_service=None, config_path=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.upstreams = dict(upstreams or {})
        self.chat_models = list(chat_models or [])
        self.finetune = finetune_service
        self.config_path = Path(config_path) if config_path else (self.root / "config" / "benchmark-tests.json")
        cfg = read_json(self.config_path)
        if not isinstance(cfg, dict) or not isinstance(cfg.get("tests"), list) or not cfg["tests"]:
            raise SystemExit(f"benchmark test catalog is missing or has no tests: {self.config_path}")
        self.catalog = cfg
        self.tests = []
        seen = set()
        for t in cfg["tests"]:
            if not isinstance(t, dict) or not t.get("id") or not isinstance(t.get("checks"), list) or not t["checks"]:
                raise SystemExit(f"each benchmark test needs an id and a non-empty checks list: {self.config_path}")
            if t["id"] in seen:
                raise SystemExit(f"duplicate benchmark test id {t['id']!r}: {self.config_path}")
            seen.add(t["id"])
            self.tests.append(t)
        self.tests_by_id = {t["id"]: t for t in self.tests}
        self.runs_dir = self.data_dir / str(cfg.get("runs_subdir") or "benchmarks/runs")
        self._active_lock = threading.Lock()
        self._active_cond = threading.Condition(self._active_lock)
        self._active = {}
        self.closing = False
        self._mark_stale_running()

    # ---------- GPU / model state ----------

    def gpu_wait_state(self):
        gpu = ft.gpu_status()
        swap_base = self.upstreams.get("llama_swap") or "http://127.0.0.1:8080"
        h = http_json("GET", swap_base + "/health", timeout=0.8)
        swap_online = h["status"] == 200 and isinstance(h["body"], dict) and h["body"].get("status") == "ok"
        reasons = []
        if not swap_online:
            reasons.append(f"llama-swap is not running at {swap_base}")
        if not gpu.get("ok"):
            reasons.append("no GPU reading" + (f" ({gpu['error']})" if gpu.get("error") else ""))
        elif swap_online:
            util = gpu.get("util_pct")
            if util is not None and util >= 90:
                reasons.append(f"GPU is busy ({util}% use)")
            if gpu.get("free_mib") is not None and gpu["free_mib"] < 256:
                reasons.append("GPU has under 256 MiB free")
        ready = not reasons
        if ready:
            message = "GPU is ready through llama-swap. Real tests can run when you press Run on GPU."
        else:
            message = ("These tests need the GPU. They wait for the GPU and will not run now: "
                       + "; ".join(reasons) + ".")
        return {"ready": ready, "reasons": reasons, "message": message, "gpu": gpu,
                "llama_swap_online": swap_online, "llama_swap_url": swap_base}

    def known_models(self):
        models = list(self.chat_models)
        swap_base = self.upstreams.get("llama_swap") or ""
        if swap_base:
            r = http_json("GET", swap_base + "/v1/models", timeout=1.0)
            if r["status"] == 200 and isinstance(r["body"], dict):
                for m in r["body"].get("data") or []:
                    if isinstance(m, dict) and m.get("id") and str(m["id"]) not in models:
                        models.append(str(m["id"]))
        return models

    def options(self):
        wait = self.gpu_wait_state()
        fine_runs = []
        if self.finetune is not None:
            try:
                for r in self.finetune.list_runs().get("runs", []):
                    fine_runs.append({"run_id": r.get("run_id"), "name": r.get("name"),
                                      "state": r.get("state"), "engine": r.get("engine"),
                                      "model": (r.get("model") or {}).get("name")})
            except Exception:
                fine_runs = []
        return {
            "ok": True, "time": now_iso(),
            "catalog_format": self.catalog.get("format"),
            "catalog_path": str(self.config_path),
            "runs_dir": str(self.runs_dir),
            "tests": [test_public_def(t) for t in self.tests],
            "variants": [{"id": k, "label": v} for k, v in VARIANTS.items()],
            "models": self.known_models(),
            "fine_tune_runs": fine_runs,
            "gpu": wait,
            "gpu_ready": wait["ready"],
            "gpu_message": wait["message"],
            "all_tests_need_gpu": all(bool(t.get("requires_gpu", True)) for t in self.tests),
            "dry_run_note": DRY_NOTE,
            "note": "Old runs are kept forever: every run gets its own folder and files are never overwritten.",
        }

    # ---------- run storage ----------

    def _run_dir(self, run_id):
        if not isinstance(run_id, str) or not RUN_ID_RE.match(run_id):
            raise ValueError("benchmark run id is not valid")
        d = (self.runs_dir / run_id).resolve()
        try:
            d.relative_to(self.runs_dir.resolve())
        except Exception:
            raise ValueError("benchmark run id is not valid")
        return d

    def get_run(self, run_id):
        d = self._run_dir(run_id)
        rec = read_json(d / "run.json")
        if not isinstance(rec, dict):
            raise FileNotFoundError(f"benchmark run not found: {run_id}")
        return {"ok": True, "run": rec, "run_file": str(d / "run.json"), "markdown_file": str(d / "run.md")}

    def list_runs(self):
        runs = []
        if self.runs_dir.is_dir():
            for d in sorted(self.runs_dir.iterdir(), key=lambda x: x.name, reverse=True):
                if not d.is_dir() or not RUN_ID_RE.match(d.name):
                    continue
                rec = read_json(d / "run.json")
                if isinstance(rec, dict):
                    runs.append(rec)
        return {"ok": True, "runs_dir": str(self.runs_dir), "count": len(runs), "runs": runs,
                "note": "Every run is stored on disk in its own folder as run.json and run.md."}

    def _new_run_id(self):
        for _ in range(20):
            rid = "bm-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
            if not (self.runs_dir / rid).exists():
                return rid
        raise RuntimeError("could not make a unique benchmark run id")

    def _mark_stale_running(self):
        """Mark runs left as running by an earlier closed website as stopped."""
        fixed = []
        if not self.runs_dir.is_dir():
            return fixed
        for d in sorted(self.runs_dir.iterdir(), key=lambda x: x.name):
            if not d.is_dir() or not RUN_ID_RE.match(d.name):
                continue
            rec = read_json(d / "run.json")
            if isinstance(rec, dict) and rec.get("state") == "running":
                rec["state"] = "stopped"
                rec["error"] = "Stopped: the website closed before this benchmark run finished. Partial results kept."
                rec["updated"] = now_iso()
                try:
                    self._save_run(d, rec)
                    fixed.append(rec.get("run_id") or d.name)
                except Exception:
                    pass
        return fixed

    def cancel_active(self, reason="Stopped when the website closed; partial results kept."):
        """Ask every active benchmark run to stop at the next check and save its partial record."""
        with self._active_cond:
            self.closing = True
            for entry in self._active.values():
                entry["event"].set()
                if not entry.get("reason"):
                    entry["reason"] = reason
            ids = [entry.get("run_id") for entry in self._active.values()]
            self._active_cond.notify_all()
            return ids

    def wait_idle(self, timeout=5.0):
        """Wait until active benchmark runs have saved their last record."""
        end = time.perf_counter() + timeout
        with self._active_cond:
            while self._active:
                left = end - time.perf_counter()
                if left <= 0:
                    return False
                self._active_cond.wait(min(0.1, left))
            return True

    def _cancel_reason(self, run_id):
        with self._active_lock:
            entry = self._active.get(run_id) or {}
            return entry.get("reason") or "Stopped when the website closed; partial results kept."

    def _post_chat_with_cancel(self, payload, timeout, cancel_event):
        """Run one llama-swap request in a helper thread so a stop cancels promptly."""
        url = self.upstreams["llama_swap"] + "/v1/chat/completions"
        box = {}

        def work():
            try:
                box["res"] = http_json("POST", url, payload, timeout=timeout)
            except Exception as e:
                box["err"] = e

        t = threading.Thread(target=work, daemon=True)
        t.start()
        while t.is_alive():
            if cancel_event.is_set():
                raise BenchmarkCancelled(self._cancel_reason_for_event(cancel_event))
            t.join(0.05)
        if cancel_event.is_set():
            raise BenchmarkCancelled(self._cancel_reason_for_event(cancel_event))
        if "err" in box:
            raise box["err"]
        return box["res"]

    def _cancel_reason_for_event(self, cancel_event):
        with self._active_lock:
            for entry in self._active.values():
                if entry.get("event") is cancel_event and entry.get("reason"):
                    return entry["reason"]
        return "Stopped when the website closed; partial results kept."

    def _save_run(self, run_dir, record):
        run_dir.mkdir(parents=True, exist_ok=True)
        atomic_json(run_dir / "run.json", record)
        md = render_markdown(record)
        tmp = run_dir / f"run.md.tmp{os.getpid()}"
        tmp.write_text(md, encoding="utf-8")
        os.replace(tmp, run_dir / "run.md")
        return record

    def _update_totals(self, record):
        scores = [t["score"] for t in record.get("tests") or [] if isinstance(t.get("score"), (int, float))]
        record["average_score"] = round(sum(scores) / len(scores), 2) if scores else None
        record["tests_count"] = len(record.get("tests") or [])
        return record

    # ---------- scoring and start ----------

    def _selected_tests(self, body):
        raw = body.get("tests")
        if raw is None or (isinstance(raw, list) and not raw):
            return list(self.tests)
        if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
            raise ValueError("tests must be a list of test ids from the catalog")
        unknown = [x for x in raw if x not in self.tests_by_id]
        if unknown:
            raise ValueError("unknown benchmark test id(s): " + ", ".join(unknown))
        picked = set(raw)
        return [t for t in self.tests if t["id"] in picked]

    def start_run(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        if self.closing:
            raise ValueError("The website is shutting down; no benchmark run started.")
        try:
            dry_run = bool(body.get("dry_run")) if isinstance(body.get("dry_run"), bool) else \
                str(body.get("dry_run") or "false").strip().lower() in ("1", "true", "yes", "on")
        except Exception:
            dry_run = False
        variant = norm_variant(body.get("variant"))
        model = body.get("model")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model is required (a model id, for example bubba-4b, or a fine-tuned model id)")
        model = model.strip()[:160]
        label = body.get("label")
        label = label.strip()[:160] if isinstance(label, str) else ""
        fine_tune_run_id = body.get("fine_tune_run_id")
        if fine_tune_run_id is not None:
            fine_tune_run_id = str(fine_tune_run_id).strip() or None
        if fine_tune_run_id and self.finetune is not None:
            self.finetune.get_run(fine_tune_run_id)
        tests = self._selected_tests(body)
        gpu_tests = [test_public_def(t) for t in tests if t.get("requires_gpu", True)]

        if not dry_run:
            wait = self.gpu_wait_state()
            if not wait["ready"]:
                return {"ok": False, "waiting_for_gpu": True, "error": wait["message"],
                        "reasons": wait["reasons"], "tests": gpu_tests, "gpu": wait["gpu"],
                        "dry_run_available": True,
                        "note": "Nothing ran and no run record was made. Press Dry run to check the flow with sample scores."}
            known = self.known_models()
            if model not in known:
                raise ValueError(f"model {model!r} is not in llama-swap's model list: {', '.join(known)}. "
                                 "Add the base or fine-tuned model to config/llama-swap.yaml first.")
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        run_id = self._new_run_id()
        run_dir = self.runs_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=False)  # each run gets its own new folder
        created = now_iso()
        t0 = time.perf_counter()
        wait = self.gpu_wait_state()
        record = {
            "format": "bubba-benchmark-run-v1",
            "run_id": run_id, "created": created, "updated": created,
            "date": created.replace("T", " "),
            "model": model, "variant": variant, "variant_label": VARIANTS[variant],
            "dry_run": bool(dry_run), "engine": "dry_run" if dry_run else "gpu",
            "label": label, "fine_tune_run_id": fine_tune_run_id,
            "requires_gpu": True,
            "gpu": wait.get("gpu") if not dry_run else None,
            "tests": [], "scores": {}, "average_score": None,
            "state": "running" if not dry_run else "complete",
            "note": DRY_NOTE if dry_run else REAL_NOTE,
            "catalog": str(self.config_path),
        }
        cancel_event = threading.Event()
        with self._active_cond:
            self._active[run_id] = {"run_id": run_id, "event": cancel_event, "reason": None}
        try:
            if dry_run:
                for t in tests:
                    if cancel_event.is_set():
                        raise BenchmarkCancelled(self._cancel_reason(run_id))
                    checks_total = len(t["checks"])
                    score, passed, checks = dry_score(model, variant, t, checks_total)
                    item = test_public_def(t)
                    item.update({"score": score, "checks_passed": passed, "checks_total": checks_total,
                                 "checks": checks, "rules": test_rules(t), "dry_run": True})
                    record["tests"].append(item)
                    record["scores"][t["id"]] = score
                record["state"] = "complete"
                self._update_totals(record)
                record["elapsed_s"] = round(time.perf_counter() - t0, 3)
                record["updated"] = now_iso()
                self._save_run(run_dir, record)
            else:
                # Save the starting record in the new run folder before any request,
                # so a crash, stop or abort mid-run still leaves a readable partial run.
                self._save_run(run_dir, record)
                responses_path = run_dir / "responses.jsonl"
                try:
                    with open(responses_path, "a", encoding="utf-8") as resp_f:
                        for t in tests:
                            if cancel_event.is_set():
                                raise BenchmarkCancelled(self._cancel_reason(run_id))
                            item = test_public_def(t)
                            checks = []
                            passed = 0
                            for i, check in enumerate(t["checks"], 1):
                                if cancel_event.is_set():
                                    raise BenchmarkCancelled(self._cancel_reason(run_id))
                                payload = {
                                    "model": model,
                                    "messages": [
                                        {"role": "system", "content": "You are a careful assistant. Follow the user's instructions exactly."},
                                        {"role": "user", "content": check.get("prompt") or ""},
                                    ],
                                    "temperature": 0, "seed": 42,
                                    "max_tokens": int(check.get("max_tokens", 128)),
                                    "cache_prompt": False,
                                    "chat_template_kwargs": {"enable_thinking": False},
                                }
                                res = self._post_chat_with_cancel(payload, 300, cancel_event)
                                if cancel_event.is_set():
                                    raise BenchmarkCancelled(self._cancel_reason(run_id))
                                if res["status"] != 200 or not isinstance(res["body"], dict):
                                    raise RuntimeError(f"llama-swap returned HTTP {res['status']} for {t['id']} "
                                                       f"check {i}: {str(res.get('error') or res['body'])[:200]}")
                                choices = res["body"].get("choices") or [{}]
                                answer = ((choices[0].get("message") or {}).get("content") or "")
                                ok = evaluate_answer(answer, check)
                                passed += 1 if ok else 0
                                checks.append({"check": i, "passed": bool(ok), "elapsed_s": round(res["elapsed_ms"] / 1000, 2),
                                               "answer_preview": answer[:200]})
                                resp_f.write(json.dumps({"test_id": t["id"], "check": i, "prompt": check.get("prompt"),
                                                         "answer": answer, "passed": bool(ok),
                                                         "elapsed_s": round(res["elapsed_ms"] / 1000, 2)},
                                                        ensure_ascii=False) + "\n")
                                resp_f.flush()
                            total = len(t["checks"])
                            score = round(100.0 * passed / max(1, total), 1)
                            item.update({"score": score, "checks_passed": passed, "checks_total": total,
                                         "checks": checks, "rules": test_rules(t)})
                            record["tests"].append(item)
                            record["scores"][t["id"]] = score
                            self._update_totals(record)
                            record["updated"] = now_iso()
                            self._save_run(run_dir, record)
                    record["state"] = "complete"
                except BenchmarkCancelled:
                    raise
                except Exception as e:
                    record["state"] = "failed"
                    record["error"] = f"{type(e).__name__}: {e}"
                    record["tests"] = record["tests"] or []
                self._update_totals(record)
                record["elapsed_s"] = round(time.perf_counter() - t0, 3)
                record["updated"] = now_iso()
                self._save_run(run_dir, record)
        except BenchmarkCancelled as e:
            record["state"] = "stopped"
            record["error"] = str(e) or "Stopped when the website closed; partial results kept."
            self._update_totals(record)
            record["elapsed_s"] = round(time.perf_counter() - t0, 3)
            record["updated"] = now_iso()
            self._save_run(run_dir, record)
        finally:
            with self._active_cond:
                self._active.pop(run_id, None)
                self._active_cond.notify_all()
        out = {"ok": record["state"] == "complete", "run": record,
               "run_file": str(run_dir / "run.json"), "markdown_file": str(run_dir / "run.md")}
        if record["state"] != "complete":
            out["stopped"] = record["state"] == "stopped"
            out["upstream_error"] = record["state"] == "failed"
            if record["state"] == "stopped":
                out["error"] = f"Benchmark run stopped and saved: {record.get('error')}"
            else:
                out["error"] = f"Benchmark run failed and was saved as failed: {record.get('error')}"
        return out

    # ---------- comparison ----------

    def compare(self, base_id, fine_id):
        if not base_id or not fine_id:
            raise ValueError("both base and fine_tuned run ids are required")
        base = self.get_run(base_id)["run"]
        fine = self.get_run(fine_id)["run"]
        if base_id == fine_id:
            raise ValueError("pick two different runs to compare")
        rows = []
        order = [t["id"] for t in self.tests]
        for rec in (base, fine):
            for t in rec.get("tests") or []:
                if t.get("id") and t["id"] not in order:
                    order.append(t["id"])
        fine_by = {t["id"]: t for t in (fine.get("tests") or [])}
        base_by = {t["id"]: t for t in (base.get("tests") or [])}
        for tid in order:
            b = base_by.get(tid)
            f = fine_by.get(tid)
            if b is None and f is None:
                continue
            bs = b.get("score") if b else None
            fs = f.get("score") if f else None
            delta = round(fs - bs, 1) if isinstance(bs, (int, float)) and isinstance(fs, (int, float)) else None
            rows.append({
                "test_id": tid, "title": (f or b).get("title") or tid,
                "group": (f or b).get("group") or "",
                "base_score": bs, "fine_tuned_score": fs, "delta": delta,
            })
        avg_b = base.get("average_score")
        avg_f = fine.get("average_score")
        avg_delta = round(avg_f - avg_b, 2) if isinstance(avg_b, (int, float)) and isinstance(avg_f, (int, float)) else None

        def head(rec):
            return {"run_id": rec["run_id"], "model": rec.get("model"),
                    "variant": rec.get("variant"), "variant_label": rec.get("variant_label"),
                    "date": rec.get("date"), "dry_run": rec.get("dry_run"),
                    "engine": rec.get("engine"), "average_score": rec.get("average_score"),
                    "label": rec.get("label")}
        return {"ok": True, "base": head(base), "fine_tuned": head(fine), "rows": rows,
                "average_base": avg_b, "average_fine_tuned": avg_f, "average_delta": avg_delta,
                "any_dry_run": bool(base.get("dry_run") or fine.get("dry_run")),
                "note": ("At least one run is a dry run: sample scores only, no model was loaded."
                         if (base.get("dry_run") or fine.get("dry_run"))
                         else "Both runs are live GPU scores from llama-swap.")}
