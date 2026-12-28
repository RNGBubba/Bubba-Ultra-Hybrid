#!/usr/bin/env python3
"""Pass 105b: max concurrent agents and the resource guard.

Settings live in config/concurrency.json and are editable in the Settings tab:
  defaults.local / defaults.endpoint / defaults.bubba   default slots per source
  perAgent.<agent id>                                    override per agent
  resources.vramPct / gpuUtilPct / systemRamPct          thresholds (percent)
  queueWhenBusy                                         queue instead of start

chat-completions compatible endpoints default high (32) because the work is not on this
PC. Local models and Bubba check GPU VRAM in use, GPU utilisation and system
RAM before each new concurrent agent. When a threshold is reached the new
agent is queued, not started, and the status says agents are waiting for
resources. A queued agent never holds the shared model-load lock, so it can
never deadlock a running agent.
"""
import json
import threading
import time
from pathlib import Path

DEFAULTS = {
    "defaults": {"local": 2, "endpoint": 32, "bubba": 1},
    "perAgent": {},
    "resources": {"vramPct": 90, "gpuUtilPct": 90, "systemRamPct": 80},
    "queueWhenBusy": True,
    "pollS": 0.05,
}


def _merge(base, raw):
    out = json.loads(json.dumps(base))
    if not isinstance(raw, dict):
        return out
    for k in ("defaults", "resources"):
        if isinstance(raw.get(k), dict):
            for kk, vv in raw[k].items():
                if isinstance(vv, int) and not isinstance(vv, bool):
                    out[k][kk] = vv
    if isinstance(raw.get("perAgent"), dict):
        out["perAgent"] = {str(k): int(v) for k, v in raw["perAgent"].items()
                           if isinstance(v, int) and not isinstance(v, bool) and v >= 1}
    if isinstance(raw.get("queueWhenBusy"), bool):
        out["queueWhenBusy"] = raw["queueWhenBusy"]
    if isinstance(raw.get("pollS"), (int, float)) and raw["pollS"] > 0:
        out["pollS"] = float(raw["pollS"])
    return out


class ConcurrencyManager:
    def __init__(self, config_path=None, config=None, probe=None, log=None):
        self.config_path = Path(config_path) if config_path else None
        raw = config
        if raw is None and self.config_path and self.config_path.is_file():
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            except Exception:
                raw = {}
        self.cfg = _merge(DEFAULTS, raw or {})
        self.probe = probe
        self.log = log or (lambda _m: None)
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._running = {}
        self._queued = {}  # insertion ordered dict
        self._results = {}
        self._stop = threading.Event()
        self._monitor = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor.start()

    # ---------- settings ----------
    def reload(self, raw=None):
        if raw is not None:
            self.cfg = _merge(DEFAULTS, raw)
            return self.cfg
        if self.config_path and self.config_path.is_file():
            try:
                self.cfg = _merge(DEFAULTS, json.loads(self.config_path.read_text(encoding="utf-8")))
            except Exception:
                pass
        return self.cfg

    def max_for(self, source, agent_id=None):
        source = "endpoint" if source == "endpoint" else ("bubba" if source == "bubba" else "local")
        per = self.cfg.get("perAgent") or {}
        if agent_id and str(agent_id) in per:
            return max(1, int(per[str(agent_id)]))
        defaults = self.cfg.get("defaults") or {}
        return max(1, int(defaults.get(source, DEFAULTS["defaults"][source])))

    def settings_public(self):
        return {
            "defaults": dict(self.cfg.get("defaults") or {}),
            "perAgent": dict(self.cfg.get("perAgent") or {}),
            "resources": dict(self.cfg.get("resources") or {}),
            "queueWhenBusy": bool(self.cfg.get("queueWhenBusy", True)),
            "thresholds": dict(self.cfg.get("resources") or {}),
        }

    # ---------- resource check ----------
    def resource_snapshot(self):
        snap = {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0, "available": False}
        if callable(self.probe):
            try:
                got = self.probe()
                if isinstance(got, dict):
                    snap.update({k: got.get(k) for k in ("gpu_vram_pct", "gpu_util_pct", "ram_pct") if got.get(k) is not None})
                    snap["available"] = True
            except Exception as e:
                self.log(f"concurrency probe error: {type(e).__name__}: {e}")
        return snap

    def resource_block(self, source):
        """Return a plain reason when a local/Bubba agent must wait, else None."""
        if source not in ("local", "bubba"):
            return None
        snap = self.resource_snapshot()
        res = self.cfg.get("resources") or {}
        checks = (("gpu_vram_pct", "vramPct", "GPU VRAM in use"),
                  ("gpu_util_pct", "gpuUtilPct", "GPU utilisation"),
                  ("ram_pct", "systemRamPct", "system RAM"))
        for skey, tkey, label in checks:
            val = snap.get(skey)
            limit = res.get(tkey)
            if isinstance(val, (int, float)) and isinstance(limit, (int, float)) and val >= limit:
                return f"{label} is {val}% (threshold {limit}%)"
        return None

    # ---------- queue and run ----------
    def _task_public(self, task, state):
        return {"task_id": task["task_id"], "agent": task.get("agent"),
                "agent_name": task.get("agent_name") or task.get("agent"),
                "source": task.get("source"), "model": task.get("model"),
                "state": state, "reason": task.get("reason") or "",
                "created": task.get("created")}

    def status(self):
        with self._lock:
            running = [self._task_public(t, "running") for t in self._running.values()]
            queued = [self._task_public(t, "queued") for t in self._queued.values()]
        res_blocks = {}
        for t in running + queued:
            if t["source"] in ("local", "bubba"):
                reason = t.get("reason") or self.resource_block(t["source"])
                if reason:
                    res_blocks[t["task_id"]] = reason
        for row in queued:
            if row["task_id"] in res_blocks:
                row["reason"] = res_blocks[row["task_id"]]
        waiting = bool(queued)
        return {"ok": True, "running": running, "queued": queued, "waiting": waiting,
                "waiting_text": "Agents are waiting for resources." if waiting else "",
                "settings": self.settings_public(), "resources": self.resource_snapshot()}

    def submit(self, task_id, *, source, agent, model, fn, agent_name=None, meta=None):
        task = {"task_id": str(task_id), "source": "endpoint" if source == "endpoint" else
                ("bubba" if source == "bubba" else "local"),
                "agent": agent, "agent_name": agent_name or agent, "model": model,
                "fn": fn, "meta": meta or {}, "created": time.time(), "reason": "",
                "event": threading.Event(), "result": None, "error": None, "cancel": False}
        with self._lock:
            self._results.pop(task["task_id"], None)
            if task["task_id"] in self._running or task["task_id"] in self._queued:
                task["task_id"] = task["task_id"] + f"-{int(time.time() * 1000) % 100000}"
            # Slots full or resource threshold reached: queue, never start now.
            if len(self._running) >= self.max_for(task["source"], task["agent"]):
                task["reason"] = "max concurrent agents reached"
                self._queued[task["task_id"]] = task
            else:
                reason = self.resource_block(task["source"])
                if reason and self.cfg.get("queueWhenBusy", True):
                    task["reason"] = reason
                    self._queued[task["task_id"]] = task
                else:
                    self._start_locked(task)
        if task["reason"]:
            self.log(f"agent queued task={task['task_id']} agent={task['agent']} reason={task['reason']}")
        return task

    def _start_locked(self, task):
        self._queued.pop(task["task_id"], None)
        task["reason"] = ""
        task["started"] = time.time()
        self._running[task["task_id"]] = task
        threading.Thread(target=self._run_task, args=(task,), daemon=True).start()

    def _run_task(self, task):
        result = None
        error = None
        try:
            result = task["fn"](task)
        except Exception as e:  # noqa: BLE001 - reported to the caller
            error = e
        finally:
            with self._lock:
                task["result"] = result
                task["error"] = error
                self._running.pop(task["task_id"], None)
                task["event"].set()
                self._cond.notify_all()
        self._pump()

    def _monitor_loop(self):
        while not self._stop.is_set():
            try:
                self._pump()
            except Exception as e:
                self.log(f"concurrency pump error: {type(e).__name__}: {e}")
            time.sleep(float(self.cfg.get("pollS") or 0.05))

    def _pump(self):
        """Start queued agents that now have a slot and enough resources."""
        started = []
        with self._lock:
            for tid in list(self._queued.keys()):
                task = self._queued.get(tid)
                if task is None:
                    continue
                if len(self._running) >= self.max_for(task["source"], task["agent"]):
                    continue
                reason = self.resource_block(task["source"])
                if reason and self.cfg.get("queueWhenBusy", True):
                    task["reason"] = reason
                    continue
                started.append(task)
                self._start_locked(task)
        for t in started:
            self.log(f"agent dequeued task={t['task_id']} agent={t['agent']}")

    def run_sync(self, task_id, *, source, agent, model, fn, agent_name=None, timeout=None):
        """Queue or start one agent call and wait for its result."""
        task = self.submit(task_id, source=source, agent=agent, model=model, fn=fn, agent_name=agent_name)
        if timeout is None:
            ok = task["event"].wait()
        else:
            ok = task["event"].wait(float(timeout))
        if not ok:
            return {"ok": False, "queued": True, "task_id": task["task_id"],
                    "error": "Agent is queued and waiting for resources."}
        if task["error"] is not None:
            raise task["error"]
        return task["result"]

    def stop(self, task_id=None, all_tasks=False):
        stopped = []
        with self._lock:
            if all_tasks:
                for tid, task in list(self._queued.items()):
                    task["cancel"] = True
                    self._queued.pop(tid, None)
                    task["error"] = RuntimeError("Agent stopped before it started.")
                    task["event"].set()
                    stopped.append(tid)
                for tid, task in self._running.items():
                    task["cancel"] = True
                    stopped.append(tid)
            elif task_id:
                task = self._queued.pop(str(task_id), None)
                if task is not None:
                    task["cancel"] = True
                    task["error"] = RuntimeError("Agent stopped before it started.")
                    task["event"].set()
                    stopped.append(str(task_id))
                elif str(task_id) in self._running:
                    self._running[str(task_id)]["cancel"] = True
                    stopped.append(str(task_id))
            self._cond.notify_all()
        return {"ok": True, "stopped": stopped, "status": self.status()}

    @staticmethod
    def is_cancelled(task):
        return bool(task.get("cancel"))

    def shutdown(self):
        self._stop.set()
        self.stop(all_tasks=True)
