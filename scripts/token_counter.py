#!/usr/bin/env python3
"""Pass 105: one token counter that every caller reports to.

Rows are stored as JSON lines under a usage folder (default
<website data>/usage/usage.jsonl). One row records:
  ts (ISO time), source, group, model, agent, prompt_tokens,
  completion_tokens, total_tokens, elapsed_s, reported (bool), note.

Two groups never mix:
  WORK     = Chat, Agents, Sub-agents, Coding, Tools, Missions
  SEPARATE = Benchmarks, Judge, Fine-Tuning

A row whose numbers came from the model response has reported=True.
When the model did not report usage, the counter estimates tokens
(prompt characters divided by four, answer characters divided by four)
and writes reported=False with a short note on how it was estimated.

No request headers, API keys or raw message text are written to the file.
"""
import json
import math
import os
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

WORK_GROUP = "WORK"
SEPARATE_GROUP = "SEPARATE"
GROUPS = {
    WORK_GROUP: ("Chat", "Agents", "Sub-agents", "Coding", "Tools", "Missions", "Browser"),
    SEPARATE_GROUP: ("Benchmarks", "Judge", "Fine-Tuning"),
}
SOURCE_GROUP = {s: g for g, sources in GROUPS.items() for s in sources}
WINDOWS = (
    ("1d", "1 Day", 1),
    ("7d", "7 Days", 7),
    ("14d", "14 Days", 14),
    ("30d", "30 Days", 30),
    ("total", "Total", None),
)
DEFAULT_WINDOW = "1d"
ESTIMATE_NOTE = "estimated: prompt characters divided by four and answer characters divided by four"


def default_usage_dir(root):
    return Path(root) / "website" / "data" / "usage"


def _iso(dt=None):
    return (dt or datetime.now()).astimezone().isoformat(timespec="seconds")


def _parse_ts(text):
    try:
        return datetime.fromisoformat(str(text))
    except Exception:
        return None


def estimate_chars(text):
    """Tokens estimated from text: characters divided by four, rounded up."""
    n = len(str(text or ""))
    if n <= 0:
        return 0
    return int(math.ceil(n / 4.0))


def extract_usage(usage):
    """Return (prompt, completion, total) from a model usage block or None."""
    if not isinstance(usage, dict):
        return None
    p = usage.get("prompt_tokens", usage.get("input_tokens"))
    c = usage.get("completion_tokens", usage.get("output_tokens"))
    t = usage.get("total_tokens")
    vals = [v for v in (p, c, t) if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not vals:
        return None
    p = int(p) if isinstance(p, (int, float)) and not isinstance(p, bool) else 0
    c = int(c) if isinstance(c, (int, float)) and not isinstance(c, bool) else 0
    t = int(t) if isinstance(t, (int, float)) and not isinstance(t, bool) else p + c
    if t <= 0:
        t = p + c
    if t <= 0:
        return None
    return p, c, t


class TokenCounter:
    def __init__(self, usage_dir=None, root=None):
        base = Path(usage_dir) if usage_dir else default_usage_dir(root or Path(__file__).resolve().parent.parent)
        self.usage_dir = base
        self.file = base / "usage.jsonl"
        self._lock = threading.Lock()

    def _append(self, row):
        self.usage_dir.mkdir(parents=True, exist_ok=True)
        line = json.dumps(row, ensure_ascii=False)
        with self._lock:
            with open(self.file, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    def record(self, source, model="", agent="", prompt_tokens=0, completion_tokens=0,
               total_tokens=None, elapsed_s=0.0, reported=True, note="", group=None,
               ts=None, write=True, skills=None, skill_source="", server="", kind=""):
        if source not in SOURCE_GROUP:
            raise ValueError(f"unknown token source: {source!r}")
        want_group = SOURCE_GROUP[source]
        if group is not None and group != want_group:
            raise ValueError(f"source {source!r} belongs to {want_group}, not {group}")
        p = max(0, int(prompt_tokens or 0))
        c = max(0, int(completion_tokens or 0))
        t = int(total_tokens) if isinstance(total_tokens, (int, float)) and not isinstance(total_tokens, bool) else p + c
        if t < p + c:
            t = p + c
        row = {
            "ts": ts or _iso(),
            "source": source,
            "group": want_group,
            "model": str(model or ""),
            "agent": str(agent or ""),
            "prompt_tokens": p,
            "completion_tokens": c,
            "total_tokens": t,
            "elapsed_s": round(float(elapsed_s or 0.0), 3),
            "reported": bool(reported),
            "note": str(note or "")[:200],
        }
        if skills:
            row["skills"] = [str(s) for s in (skills if isinstance(skills, (list, tuple)) else [skills])]
            row["skill_source"] = str(skill_source or "")
        if server:
            row["server"] = str(server)[:80]
        if kind:
            row["kind"] = str(kind)[:40]
        if write:
            self._append(row)
        return row

    def report_model(self, source, model="", agent="", usage=None, prompt_text="", answer_text="",
                     elapsed_s=0.0, write=True, skills=None, skill_source="", server="", kind=""):
        """Record one model call. Real usage is marked reported; otherwise estimated."""
        got = extract_usage(usage)
        if got is not None:
            p, c, t = got
            return self.record(source, model=model, agent=agent, prompt_tokens=p,
                               completion_tokens=c, total_tokens=t, elapsed_s=elapsed_s,
                               reported=True, note="reported by the model", write=write,
                               skills=skills, skill_source=skill_source, server=server, kind=kind)
        p = estimate_chars(prompt_text)
        c = estimate_chars(answer_text)
        return self.record(source, model=model, agent=agent, prompt_tokens=p,
                           completion_tokens=c, total_tokens=p + c, elapsed_s=elapsed_s,
                           reported=False, note=ESTIMATE_NOTE, write=write,
                           skills=skills, skill_source=skill_source, server=server, kind=kind)

    def report_estimated(self, source, model="", agent="", prompt_text="", answer_text="",
                         elapsed_s=0.0, note="", write=True, skills=None, skill_source="", server="", kind=""):
        p = estimate_chars(prompt_text)
        c = estimate_chars(answer_text)
        return self.record(source, model=model, agent=agent, prompt_tokens=p,
                           completion_tokens=c, total_tokens=p + c, elapsed_s=elapsed_s,
                           reported=False, note=note or ESTIMATE_NOTE, write=write,
                           skills=skills, skill_source=skill_source, server=server, kind=kind)

    def rows(self, since=None):
        """Read all saved rows (optionally only rows at or after an aware datetime)."""
        out = []
        if not self.file.is_file():
            return out
        try:
            text = self.file.read_text(encoding="utf-8")
        except Exception:
            return out
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if not isinstance(row, dict):
                continue
            src = row.get("source")
            if src not in SOURCE_GROUP:
                continue
            row["group"] = SOURCE_GROUP[src]
            if since is not None:
                ts = _parse_ts(row.get("ts"))
                if ts is None:
                    continue
                if ts.tzinfo is None and since.tzinfo is not None:
                    since_cmp = since.replace(tzinfo=None)
                else:
                    since_cmp = since
                if ts < since_cmp:
                    continue
            out.append(row)
        return out

    def model_totals(self):
        """All saved rows totalled per model, across both groups and all dates."""
        by_model = {}
        for row in self.rows():
            model = str(row.get("model") or "(none)")
            b = by_model.setdefault(model, {
                "model": model, "total_tokens": 0, "prompt_tokens": 0,
                "completion_tokens": 0, "rows": 0, "estimated_rows": 0, "sources": set()})
            t = int(row.get("total_tokens") or 0)
            b["total_tokens"] += t
            b["prompt_tokens"] += int(row.get("prompt_tokens") or 0)
            b["completion_tokens"] += int(row.get("completion_tokens") or 0)
            b["rows"] += 1
            if not row.get("reported", True):
                b["estimated_rows"] += 1
            if row.get("source"):
                b["sources"].add(str(row.get("source")))
        out = []
        for b in by_model.values():
            item = dict(b)
            item["sources"] = sorted(b["sources"])
            out.append(item)
        out.sort(key=lambda x: (-x["total_tokens"], x["model"]))
        return out

    def delete_model(self, model):
        """Delete every saved row for one model; other models stay byte-for-byte."""
        target = str(model if model is not None else "").strip() or "(none)"
        result = {"ok": True, "model": target, "deleted_rows": 0, "kept_rows": 0,
                  "note": "No saved records for this model."}
        with self._lock:
            if not self.file.is_file():
                return result
            try:
                lines = self.file.read_text(encoding="utf-8").splitlines()
            except Exception as e:
                raise ValueError("Could not read the usage records: " + str(e))
            kept = []
            deleted = 0
            for line in lines:
                s = line.strip()
                if not s:
                    kept.append(line)
                    continue
                try:
                    row = json.loads(s)
                except Exception:
                    kept.append(line)
                    continue
                if (isinstance(row, dict) and row.get("source") in SOURCE_GROUP
                        and str(row.get("model") or "(none)") == target):
                    deleted += 1
                    continue
                kept.append(line)
            if deleted:
                tmp = self.file.with_name(self.file.name + ".tmp")
                tmp.write_text(("\n".join(kept) + "\n") if kept else "", encoding="utf-8")
                os.replace(tmp, self.file)
            result["deleted_rows"] = deleted
            result["kept_rows"] = sum(1 for ln in kept if ln.strip())
            if deleted:
                result["note"] = f"Deleted {deleted} record(s) for {target}. Other models stay."
        return result

    @staticmethod
    def window_info(window):
        for key, label, days in WINDOWS:
            if key == window:
                return key, label, days
        return None, None, None

    def summary(self, window=DEFAULT_WINDOW, now=None):
        window = str(window or DEFAULT_WINDOW).strip().lower()
        key, label, days = self.window_info(window)
        if key is None:
            raise ValueError("window must be one of: " + ", ".join(w[0] for w in WINDOWS))
        now_dt = now or datetime.now().astimezone()
        since = None if days is None else now_dt - timedelta(days=days)
        rows = self.rows(since=since)
        out_groups = {}
        total_rows = 0
        estimated_rows = 0
        for gname, sources in GROUPS.items():
            by_source = {s: {"source": s, "group": gname, "total_tokens": 0, "prompt_tokens": 0,
                             "completion_tokens": 0, "rows": 0, "estimated_rows": 0,
                             "_models": {}, "_agents": {}, "_servers": {}, "_kinds": {}} for s in sources}
            for row in rows:
                if row["group"] != gname:
                    continue
                src = row["source"]
                if src not in by_source:
                    continue
                b = by_source[src]
                t = int(row.get("total_tokens") or 0)
                b["total_tokens"] += t
                b["prompt_tokens"] += int(row.get("prompt_tokens") or 0)
                b["completion_tokens"] += int(row.get("completion_tokens") or 0)
                b["rows"] += 1
                if not row.get("reported", True):
                    b["estimated_rows"] += 1
                model = str(row.get("model") or "(none)")
                m = b["_models"].setdefault(model, {"model": model, "total_tokens": 0, "rows": 0,
                                                    "estimated_rows": 0})
                m["total_tokens"] += t
                m["rows"] += 1
                if not row.get("reported", True):
                    m["estimated_rows"] += 1
                agent = str(row.get("agent") or "")
                if agent:
                    a = b["_agents"].setdefault(agent, {"agent": agent, "total_tokens": 0, "rows": 0})
                    a["total_tokens"] += t
                    a["rows"] += 1
                kind = str(row.get("kind") or "")
                if kind:
                    kd = b["_kinds"].setdefault(kind, {"kind": kind, "total_tokens": 0, "rows": 0})
                    kd["total_tokens"] += t
                    kd["rows"] += 1
                server = str(row.get("server") or "")
                if server:
                    sv = b["_servers"].setdefault(server, {"server": server, "total_tokens": 0, "rows": 0})
                    sv["total_tokens"] += t
                    sv["rows"] += 1
            src_list = []
            g_total = 0
            g_rows = 0
            g_est = 0
            for s in sources:
                b = by_source[s]
                models = sorted(b.pop("_models").values(), key=lambda x: (-x["total_tokens"], x["model"]))
                agents = sorted(b.pop("_agents").values(), key=lambda x: (-x["total_tokens"], x["agent"]))
                servers = sorted(b.pop("_servers").values(), key=lambda x: (-x["total_tokens"], x["server"]))
                kinds = sorted(b.pop("_kinds").values(), key=lambda x: (-x["total_tokens"], x["kind"]))
                b["models"] = models
                b["agents"] = agents
                b["servers"] = servers
                b["kinds"] = kinds
                src_list.append(b)
                g_total += b["total_tokens"]
                g_rows += b["rows"]
                g_est += b["estimated_rows"]
            out_groups[gname] = {"group": gname, "sources": src_list, "total_tokens": g_total,
                                 "rows": g_rows, "estimated_rows": g_est}
            total_rows += g_rows
            estimated_rows += g_est
        computer_actions = sum(1 for row in rows if str(row.get("kind") or "") == "computer_use")
        return {
            "ok": True,
            "window": key,
            "window_label": label,
            "windows": [{"value": w[0], "label": w[1]} for w in WINDOWS],
            "generated": _iso(now_dt),
            "groups": out_groups,
            "total_rows": total_rows,
            "estimated_rows": estimated_rows,
            "computer_actions": computer_actions,
            "model_totals": self.model_totals(),
            "estimated_note": "Rows marked estimated were not reported by the model; the note on each row says how they were estimated.",
        }
