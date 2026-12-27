#!/usr/bin/env python3
"""Pass 105: Agent Hub store.

Eight preset agents live under <data_dir>/agents/<id>/:
  agents.md    the job text (seeded from a built-in template, editable)
  agents.json  name, role, model pick (auto, local or endpoint model) and
               default reasoning tier

An agent whose agents.md still matches its template is marked is_template.
The Agent Hub tab shows a small "!" badge while any agent is still template text.
"""
import json
import os
import threading
from datetime import datetime
from pathlib import Path

DEFAULT_REASONING = "medium"
REASONING_CHOICES = ("auto", "low", "medium", "high", "ultra", "bubba")

AGENT_DEFS = (
    ("brain", "Brain", "Planner", "high",
     "Breaks a goal into steps and picks who does what. Reads the whole request, "
     "splits it into short ordered steps, and names the agent best suited to each step. "
     "Returns a numbered plan and stops there unless asked to start."),
    ("code", "Code", "Coder", "medium",
     "Writes and changes code for one clear task. Reads the files it needs first, keeps "
     "edits small, names every file it touched, and says what it changed in plain words."),
    ("reviewer", "Reviewer", "Code Reviewer", "high",
     "Reads work and lists what is wrong, what is missing and what to check next. "
     "Points at exact lines or files, ranks findings by risk, and keeps the answer short."),
    ("qa", "QA", "Quality Checks", "high",
     "Checks work against the request with plain test steps. Lists what was tried, what "
     "passed, what failed and what still needs a real run on this PC."),
    ("critic", "Critic", "Critic", "medium",
     "Looks for weak spots in a plan or answer. Says plainly which parts hold up, which "
     "parts are guesses and which choice would be safer. Offers one better option."),
    ("user_tester", "User Tester", "User Tester", "medium",
     "Acts like a careful new user. Tries the main path and one or two awkward cases, "
     "reports what a person sees on screen and where they would get stuck."),
    ("security", "Security", "Security", "high",
     "Checks code and settings for unsafe input, leaked secrets, open files or keys, "
     "and unsafe defaults. Names the risk, the place it lives and a plain fix."),
    ("vulnerability_checker", "Vulnerability Checker", "Vulnerability Checker", "high",
     "Looks for known weak spots in dependencies, endpoints and file handling. Lists each "
     "finding with what an attacker could do, how likely it is and how to close it."),
)
AGENT_IDS = tuple(a[0] for a in AGENT_DEFS)
AGENT_DEFAULTS = {a[0]: {"id": a[0], "name": a[1], "role": a[2], "reasoning": a[3],
                         "model": "auto"} for a in AGENT_DEFS}


def template_text(aid):
    for a in AGENT_DEFS:
        if a[0] == aid:
            aid_, name, role, _tier, job = a
            return (
                f"# {name}\n\n"
                f"Role: {role}\n\n"
                f"## Job\n\n"
                f"{job}\n\n"
                f"## How to answer\n\n"
                f"- Stay in this role. Do the job above and nothing outside it.\n"
                f"- Use short, plain sentences. Name facts, files or steps you used.\n"
                f"- If something is missing, say what you need instead of guessing.\n"
            )
    raise ValueError(f"unknown agent: {aid!r}")


def default_config():
    return {"default_reasoning": DEFAULT_REASONING, "fallback_model": "auto"}


def load_agent_config(config_dir):
    out = default_config()
    path = Path(config_dir) / "agents.json"
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if str(data.get("default_reasoning") or "") in REASONING_CHOICES:
                    out["default_reasoning"] = str(data["default_reasoning"])
                if isinstance(data.get("fallback_model"), str) and data["fallback_model"].strip():
                    out["fallback_model"] = data["fallback_model"].strip()
        except Exception:
            pass
    return out


class AgentHub:
    def __init__(self, data_dir, defaults=None, log=None):
        self.base = Path(data_dir) / "agents"
        self.defaults = defaults or default_config()
        self.log = log or (lambda _msg: None)
        self._lock = threading.Lock()
        try:
            self.ensure()
        except Exception as e:
            self.log(f"agent hub seed error: {type(e).__name__}: {e}")

    def dir_for(self, aid):
        if aid not in AGENT_IDS:
            raise ValueError(f"unknown agent: {aid!r}")
        return self.base / aid

    def md_path(self, aid):
        return self.dir_for(aid) / "agents.md"

    def meta_path(self, aid):
        return self.dir_for(aid) / "agents.json"

    def _read_meta(self, aid):
        meta = dict(AGENT_DEFAULTS[aid])
        path = self.meta_path(aid)
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for k in ("name", "role", "model", "reasoning"):
                        if isinstance(data.get(k), str) and data[k].strip():
                            meta[k] = data[k].strip()
            except Exception:
                pass
        return meta

    def _write_meta(self, aid, meta):
        path = self.meta_path(aid)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
        tmp.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def ensure(self):
        """Seed all eight agents from templates when missing or empty."""
        with self._lock:
            for aid in AGENT_IDS:
                d = self.dir_for(aid)
                d.mkdir(parents=True, exist_ok=True)
                md = self.md_path(aid)
                if not md.is_file() or not md.read_text(encoding="utf-8").strip():
                    md.write_text(template_text(aid), encoding="utf-8")
                meta = self._read_meta(aid)
                if meta.get("reasoning") not in REASONING_CHOICES:
                    meta["reasoning"] = self.defaults.get("default_reasoning", DEFAULT_REASONING)
                if not meta.get("model"):
                    meta["model"] = self.defaults.get("fallback_model", "auto")
                self._write_meta(aid, meta)
        return True

    def available(self):
        """True when the hub holds at least one usable agent file."""
        if not self.base.is_dir():
            return False
        for aid in AGENT_IDS:
            md = self.md_path(aid)
            if md.is_file():
                try:
                    if md.read_text(encoding="utf-8").strip():
                        return True
                except Exception:
                    continue
        return False

    def get(self, aid):
        if aid not in AGENT_IDS:
            return None
        md = self.md_path(aid)
        if not md.is_file():
            return None
        try:
            text = md.read_text(encoding="utf-8")
        except Exception:
            return None
        if not text.strip():
            return None
        meta = self._read_meta(aid)
        job = ""
        for line in text.splitlines():
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("Role:"):
                job = s
                break
        return {
            "id": aid,
            "name": meta.get("name") or AGENT_DEFAULTS[aid]["name"],
            "role": meta.get("role") or AGENT_DEFAULTS[aid]["role"],
            "model": meta.get("model") or "auto",
            "reasoning": meta.get("reasoning") or DEFAULT_REASONING,
            "job": job,
            "text": text,
            "template_text": template_text(aid),
            "is_template": text.strip() == template_text(aid).strip(),
            "md_file": str(md),
            "meta_file": str(self.meta_path(aid)),
        }

    def list_agents(self):
        rows = [a for a in (self.get(aid) for aid in AGENT_IDS) if a is not None]
        template_ids = [a["id"] for a in rows if a["is_template"]]
        return {
            "ok": True,
            "available": self.available() and bool(rows),
            "agents": rows,
            "template_ids": template_ids,
            "template_count": len(template_ids),
            "badge": len(template_ids) > 0,
            "default_reasoning": self.defaults.get("default_reasoning", DEFAULT_REASONING),
        }

    def save(self, aid, model=None, reasoning=None, text=None):
        aid = str(aid or "").strip()
        if aid not in AGENT_IDS:
            raise ValueError("agent id must be one of: " + ", ".join(AGENT_IDS))
        with self._lock:
            meta = self._read_meta(aid)
            if model is not None:
                m = str(model).strip()
                if not m:
                    raise ValueError("model pick is required")
                meta["model"] = m
            if reasoning is not None:
                r = str(reasoning).strip().lower()
                if r not in REASONING_CHOICES:
                    raise ValueError("reasoning must be one of: " + ", ".join(REASONING_CHOICES))
                meta["reasoning"] = r
            if text is not None:
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("agents.md text must not be empty")
                if len(text) > 40000:
                    raise ValueError("agents.md text must be at most 40000 characters")
                md = self.md_path(aid)
                md.parent.mkdir(parents=True, exist_ok=True)
                md.write_text(text, encoding="utf-8")
            meta["updated"] = datetime.now().astimezone().isoformat(timespec="seconds")
            self._write_meta(aid, meta)
        return self.get(aid)

    def reset(self, aid):
        aid = str(aid or "").strip()
        if aid not in AGENT_IDS:
            raise ValueError("agent id must be one of: " + ", ".join(AGENT_IDS))
        with self._lock:
            md = self.md_path(aid)
            md.parent.mkdir(parents=True, exist_ok=True)
            md.write_text(template_text(aid), encoding="utf-8")
            meta = dict(AGENT_DEFAULTS[aid])
            meta["reasoning"] = self.defaults.get("default_reasoning", DEFAULT_REASONING)
            meta["model"] = self.defaults.get("fallback_model", "auto")
            meta["updated"] = datetime.now().astimezone().isoformat(timespec="seconds")
            self._write_meta(aid, meta)
        return self.get(aid)
