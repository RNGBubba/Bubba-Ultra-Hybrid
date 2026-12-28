#!/usr/bin/env python3
"""Pass 105b: the orchestrator. Pass 139: it works with or without FreeDive.

An orchestrator is the project manager that directs the other agents: it splits
a goal into steps, delegates each step to an Agent Hub agent or sub-agent, and
returns one small row (agent, model, what it did) per step.

With FreeDive on (and consent given), tool steps can also control the PC
(screen, mouse, keyboard, apps) through the bridge. With FreeDive off, the
orchestrator still runs for coding and agent work; tool steps are marked
"needs_freedive" with a plain line instead of running. Approval modes, token
rows, Stop now and the Esc-twice stop stay the same: the orchestrator shares the
bridge stop event and calls stop on the bridge so a running delegation stops
cleanly with the others.

The splitter and the agent/tool runners are injectable so tests can use a fake
helper without a model, a screen or any real input.
"""
import re
import threading

AGENT_KEYWORDS = (
    ("vulnerability_checker", ("vulnerab", "cve", "dependency")),
    ("security", ("security", "secret", "unsafe", "leak")),
    ("reviewer", ("review", "inspect", "audit")),
    ("qa", ("test", "check", "verify", "quality")),
    ("code", ("code", "write", "edit", "fix", "implement", "build", "patch")),
    ("critic", ("critic", "weak", "risk", "better option")),
    ("user_tester", ("user", "screen", "ux", "try")),
    ("brain", ("plan", "split", "goal", "step")),
)
AGENTS_ONLY_NOTE = ("FreeDive is off: Orchestrate works for coding and agent work. "
                    "Turn on FreeDive for full control of the PC (screen, mouse, keyboard, apps).")
FREEDIVE_ON_NOTE = ("FreeDive is on: Orchestrate delegates to agents and sub-agents and can also "
                    "control the PC (screen, mouse, keyboard, apps).")
NEEDS_FREEDIVE_TEXT = "FreeDive is off. This PC tool step needs FreeDive on."


def pick_agent(text):
    low = str(text or "").lower()
    for aid, words in AGENT_KEYWORDS:
        if any(w in low for w in words):
            return aid
    return "brain"


def normalize_steps(raw, goal):
    steps = []
    if isinstance(raw, list):
        for i, item in enumerate(raw, 1):
            if isinstance(item, dict):
                text = str(item.get("text") or item.get("step") or item.get("goal") or "").strip()
                if not text:
                    continue
                row = {"n": i, "text": text}
                if item.get("agent"):
                    row["agent"] = str(item["agent"]).strip().lower()
                if item.get("kind"):
                    row["kind"] = str(item["kind"]).strip().lower()
                if item.get("tool"):
                    row["tool"] = str(item["tool"]).strip()
                steps.append(row)
            elif isinstance(item, str) and item.strip():
                steps.append({"n": i, "text": item.strip()})
    return steps


def split_goal(goal, planner=None):
    """Split a goal into ordered steps. planner is a helper callable for tests."""
    text = str(goal or "").strip()
    if not text:
        raise ValueError("goal is required")
    if callable(planner):
        got = planner(text)
        out = normalize_steps(got, text)
        if out:
            return out
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    raw = []
    for ln in lines:
        ln = re.sub(r"^(?:[-*•]|\d+[.)])\s*", "", ln).strip()
        if not ln:
            continue
        parts = re.split(r"\s*;\s*|(?<=[.!?])\s+", ln)
        raw.extend(p.strip() for p in parts if p.strip())
    if not raw:
        raw = [text]
    out = []
    for i, step_text in enumerate(raw, 1):
        row = {"n": i, "text": step_text}
        low = step_text.lower()
        if low.startswith("tool:"):
            row["kind"] = "tool"
            row["tool"] = step_text.split(":", 1)[1].strip().split()[0] if len(step_text.split(":", 1)[1].strip()) else ""
        else:
            row["kind"] = "agent"
            row["agent"] = pick_agent(step_text)
        out.append(row)
    return out


class FreediveOrchestrator:
    def __init__(self, bridge, agent_runner=None, tool_runner=None, planner=None, log=None):
        self.bridge = bridge
        self.agent_runner = agent_runner
        self.tool_runner = tool_runner
        self.planner = planner
        self.log = log or (lambda _m: None)
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.last = None

    def available(self):
        state = getattr(self.bridge, "state", {}) or {}
        return bool(getattr(self.bridge, "enabled", False) and state.get("consent"))

    def state_public(self):
        on = self.available()
        return {"available": on, "freedive": on, "agents_only": True,
                "message": FREEDIVE_ON_NOTE if on else AGENTS_ONLY_NOTE}

    def stop(self):
        """Stop the running delegation cleanly with the others."""
        self._stop.set()
        try:
            return self.bridge.stop()
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def reset_stop(self):
        self._stop.clear()

    def orchestrate(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        freedive_on = self.available()
        goal = str(body.get("goal") or body.get("message") or "").strip()
        if not goal:
            raise ValueError("goal is required")
        planner = self.planner if callable(self.planner) else None
        steps = split_goal(goal, planner=planner)
        # Pass 133: config/freedive.json maxTurns caps how many steps one task may take.
        max_turns = 0
        try:
            max_turns = int((getattr(self.bridge, "config", {}) or {}).get("maxTurns", 0) or 0)
        except Exception:
            max_turns = 0
        if max_turns > 0 and len(steps) > max_turns:
            steps = steps[:max_turns]
        self.reset_stop()
        rows = []
        stopped = False
        for step in steps:
            if self._stop.is_set():
                stopped = True
                rows.append({"n": step["n"], "text": step["text"], "agent": step.get("agent", ""),
                             "model": "", "did": "stopped before it started", "status": "stopped"})
                continue
            kind = step.get("kind") or "agent"
            row = {"n": step["n"], "text": step["text"], "kind": kind,
                   "agent": step.get("agent") or ("tool" if kind == "tool" else "brain"),
                   "model": "", "did": "", "status": "done"}
            if kind == "tool" and not freedive_on:
                row["agent"] = "FreeDive tool"
                row["status"] = "needs_freedive"
                row["did"] = NEEDS_FREEDIVE_TEXT
                rows.append(row)
                continue
            try:
                if kind == "tool":
                    runner = self.tool_runner
                    if not callable(runner):
                        raise RuntimeError("no tool runner is connected")
                    res = runner(step)
                else:
                    runner = self.agent_runner
                    if not callable(runner):
                        raise RuntimeError("no agent runner is connected")
                    res = runner(step)
                if not isinstance(res, dict):
                    res = {"ok": True, "did": str(res)}
                row["model"] = str(res.get("model") or "")
                row["agent"] = str(res.get("agent") or row["agent"])
                row["did"] = str(res.get("did") or res.get("reply") or res.get("text") or "")[:400]
                if res.get("tokens"):
                    row["tokens"] = res.get("tokens")
                if res.get("status") == "stopped" or self._stop.is_set():
                    row["status"] = "stopped"
                    stopped = True
            except Exception as e:  # noqa: BLE001 - one step failure is a row
                row["status"] = "error"
                row["did"] = f"{type(e).__name__}: {e}"
            rows.append(row)
        out = {"ok": True, "goal": goal, "steps": rows, "delegation_rows": rows,
               "rows": rows, "stopped": stopped, "step_count": len(rows),
               "freedive": freedive_on, "mode": "freedive" if freedive_on else "agents_only",
               "note": FREEDIVE_ON_NOTE if freedive_on else AGENTS_ONLY_NOTE}
        self.last = out
        self.log(f"orchestrator goal steps={len(rows)} stopped={stopped} "
                 f"mode={'freedive' if freedive_on else 'agents_only'}")
        return out
