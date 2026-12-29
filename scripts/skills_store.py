#!/usr/bin/env python3
"""Pass 107: Skills = saved instruction packs the model loads when a task matches.

A skill is a file under <data>/skills/ or a folder <data>/skills/<id>/SKILL.md.
Each file has a small front matter block and a Markdown instruction body:

  ---
  name: Memory Use
  description: Use saved memory facts before answering.
  keywords: memory, remember, recall
  enabled: true
  builtin: true
  ---
  Instructions in Markdown...

Built-in starter skills ship for BubbaAI's six specialties: memory use, coding,
agentic workflow, sub-agents, reasoning and tool use. Users can add, edit, disable
and delete their own skills; built-ins can be reset. Matching is by message text
(name, description and keywords) and by hand (picked in the "/" menu or sent as
an explicit id list). Disabled skills are never attached.
"""
import base64
import os
import re
import threading
from pathlib import Path

SKILL_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")
UPLOAD_MAX_BYTES = 64 * 1024
MAX_SKILL_NAME = 80
MAX_SKILL_DESCRIPTION = 240
MAX_SKILL_INSTRUCTIONS = 12000
MAX_SKILL_KEYWORDS = 30
_WINDOWS_RESERVED = ({"con", "prn", "aux", "nul"}
                     | {f"com{i}" for i in range(1, 10)}
                     | {f"lpt{i}" for i in range(1, 10)})


class SkillExistsError(ValueError):
    """Pass 142r: an uploaded skill would replace an own skill without asking."""

    def __init__(self, message, skill_id="", existing_name=""):
        super().__init__(message)
        self.skill_id = skill_id
        self.existing_name = existing_name


def _declared_skill_name(text):
    """Name written in the front matter or a plain heading, else empty."""
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if ":" in line:
                k, v = line.split(":", 1)
                if k.strip().lower() == "name":
                    return v.strip()
        return ""
    for line in lines:
        if not line.strip():
            continue
        if line.lstrip().startswith("#"):
            return line.strip().lstrip("#").strip()
        break
    return ""
BUILTINS = {
    "memory-use": {
        "name": "Memory Use",
        "description": "Use saved memory facts before answering and save new facts when asked.",
        "keywords": ["memory", "remember", "recall", "saved fact", "save this", "forget", "stored"],
        "instructions": (
            "Use the memory tools for facts that matter across chats.\n"
            "- Before you answer a question about something saved before, call memory_search first and answer from its result.\n"
            "- When the user asks you to remember or save a fact, call memory_save with the exact fact.\n"
            "- When the user corrects a saved fact, call memory_update; when the user asks to remove one, call memory_delete.\n"
            "- Do not invent a memory. If the tool returns nothing, say you found no saved fact.\n"
            "- Keep answers short and name the fact you used."
        ),
    },
    "coding": {
        "name": "Coding",
        "description": "Read first, change small pieces, keep edits exact and explain each file changed.",
        "keywords": ["code", "coding", "bug", "debug", "fix", "refactor", "function", "test", "compile", "traceback", "error"],
        "instructions": (
            "Work like a careful coding helper.\n"
            "- Read the relevant files before you change anything.\n"
            "- Make the smallest change that fixes the problem. Do not rewrite unrelated code.\n"
            "- For an edit, copy the exact old text and include enough lines so it matches once.\n"
            "- Run or read the check that proves the change works when one is available.\n"
            "- Name every file you changed and say what changed in one plain sentence per file.\n"
            "- If you are unsure, say what you need to know instead of guessing."
        ),
    },
    "agentic-workflow": {
        "name": "Agentic Workflow",
        "description": "Plan steps, do one step at a time, check the result and keep the work moving.",
        "keywords": ["workflow", "plan", "goal", "steps", "mission", "finish", "organize", "multi-step", "task"],
        "instructions": (
            "Work through a task in an agentic loop.\n"
            "1. State the goal in one line and list the steps that reach it.\n"
            "2. Do one step at a time with the tools you have, then look at the tool result before the next step.\n"
            "3. Check each step against the goal; if it failed, read the error and try another way.\n"
            "4. Keep a short running note of what is done and what is next.\n"
            "5. Stop when the goal is met and give a short result with what was done and what is left."
        ),
    },
    "sub-agents": {
        "name": "Sub-agents",
        "description": "Split a wide task into clear parts and use specialist agents well.",
        "keywords": ["sub-agent", "subagent", "agent", "specialist", "reviewer", "delegate", "parallel", "second opinion"],
        "instructions": (
            "Use sub-agents when one task has several clear parts.\n"
            "- Give each agent one narrow job with the facts it needs and the files or limits it may use.\n"
            "- Do not send the same job to two agents unless you want a second opinion.\n"
            "- Treat an agent reply as advice: check it against the real files or tool results before you rely on it.\n"
            "- A reviewer or critic agent finds faults; fix them in the main answer and say what you changed.\n"
            "- Name which agent did what when you combine their work."
        ),
    },
    "reasoning": {
        "name": "Reasoning",
        "description": "Break hard problems into small checked steps and show only the useful reason.",
        "keywords": ["reason", "reasoning", "think", "hard", "puzzle", "logic", "math", "prove", "why", "analyse", "analyze"],
        "instructions": (
            "For a hard question, reason before you answer.\n"
            "- Restate what is being asked and list the facts you are given.\n"
            "- Go one step at a time and say why each step follows from the last.\n"
            "- Check your result against the question and try one simple case if it helps.\n"
            "- Show the short reason in your answer, not a long internal monologue.\n"
            "- If the facts are not enough, say so and name what is missing."
        ),
    },
    "tool-use": {
        "name": "Tool Use",
        "description": "Pick the right tool, send valid arguments and use the result before answering.",
        "keywords": ["tool", "tools", "j-space", "jspace", "graph", "search", "workspace", "lookup", "note", "linked"],
        "instructions": (
            "Use tools before you guess.\n"
            "- Pick the tool that fits the need: memory for saved facts, J-Space for step-by-step work, graph for linked notes, file tools for the open project.\n"
            "- Call one tool at a time and wait for its result.\n"
            "- Send arguments that match the tool schema; copy ids and paths from the real result.\n"
            "- Answer from the tool result and say plainly if the tool returned nothing useful.\n"
            "- Never claim a tool ran if you did not call it."
        ),
    },
}
BUILTIN_IDS = list(BUILTINS)


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower()).strip("-")
    s = re.sub(r"-{2,}", "-", s)
    return s[:48].strip("-")


def _parse_bool(value, default=True):
    if isinstance(value, bool):
        return value
    v = str(value or "").strip().lower()
    if v in ("false", "no", "off", "0"):
        return False
    if v in ("true", "yes", "on", "1"):
        return True
    return default


def parse_skill_text(text, fallback_id=""):
    """Parse one SKILL.md-style text into a record dict."""
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    meta = {}
    body_start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            line = lines[i]
            if line.strip() == "---":
                body_start = i + 1
                break
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()
    else:
        # No front matter: a plain file uses "# Name" and "Description:" lines.
        i = 0
        if lines and lines[0].strip().startswith("#"):
            meta["name"] = lines[0].strip().lstrip("#").strip()
            i = 1
        while i < len(lines):
            low = lines[i].strip().lower()
            if low.startswith("description:"):
                meta["description"] = lines[i].split(":", 1)[1].strip()
                i += 1
            elif low.startswith("keywords:"):
                meta["keywords"] = lines[i].split(":", 1)[1].strip()
                i += 1
            elif low.startswith("enabled:"):
                meta["enabled"] = lines[i].split(":", 1)[1].strip()
                i += 1
            elif not lines[i].strip():
                i += 1
            else:
                break
        body_start = i
    instructions = "\n".join(lines[body_start:]).strip()
    kws = meta.get("keywords") or ""
    if isinstance(kws, list):
        keywords = [str(k).strip().lower() for k in kws if str(k).strip()]
    else:
        keywords = [k.strip().lower() for k in re.split(r"[,;]", kws) if k.strip()]
    return {
        "name": str(meta.get("name") or fallback_id or "Skill").strip(),
        "description": str(meta.get("description") or "").strip(),
        "keywords": keywords,
        "enabled": _parse_bool(meta.get("enabled"), True),
        "builtin": _parse_bool(meta.get("builtin"), False),
        "instructions": instructions,
    }


def render_skill_text(rec):
    kws = ", ".join(rec.get("keywords") or [])
    lines = [
        "---",
        f"name: {rec.get('name') or ''}",
        f"description: {rec.get('description') or ''}",
        f"keywords: {kws}",
        f"enabled: {'true' if rec.get('enabled', True) else 'false'}",
        f"builtin: {'true' if rec.get('builtin') else 'false'}",
        "---",
        str(rec.get("instructions") or "").strip(),
        "",
    ]
    return "\n".join(lines)


def _word_hit(text, word):
    w = str(word or "").strip().lower()
    if not w:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text) is not None


class SkillsStore:
    def __init__(self, root, data_dir, skills_dir=None, max_attach=3, log=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.base = Path(skills_dir) if skills_dir else self.data_dir / "skills"
        try:
            self.max_attach = max(1, min(20, int(max_attach)))
        except (TypeError, ValueError):
            self.max_attach = 3
        self.log = log or (lambda msg: None)
        self._lock = threading.Lock()
        self.ensure_builtins()

    # ---------- storage ----------

    def _skill_paths(self):
        """Return (id -> path, id -> is_folder) for every readable skill file."""
        out = {}
        if not self.base.is_dir():
            return out
        for p in sorted(self.base.glob("*.md")):
            if p.is_file() and p.name.lower() != "readme.md" and SKILL_ID_RE.fullmatch(p.stem.lower()):
                out[p.stem.lower()] = (p, False)
        for d in sorted(self.base.iterdir()):
            if d.is_dir() and SKILL_ID_RE.fullmatch(d.name.lower()):
                f = d / "SKILL.md"
                if f.is_file():
                    out[d.name.lower()] = (f, True)
        return out

    def ensure_builtins(self):
        with self._lock:
            self.base.mkdir(parents=True, exist_ok=True)
            paths = self._skill_paths()
            for sid in BUILTIN_IDS:
                if sid in paths:
                    continue
                b = BUILTINS[sid]
                rec = {"name": b["name"], "description": b["description"],
                       "keywords": list(b["keywords"]), "enabled": True,
                       "builtin": True, "instructions": b["instructions"]}
                f = self.base / sid / "SKILL.md"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(render_skill_text(rec), encoding="utf-8")

    def _read_one(self, sid, path):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return None
        rec = parse_skill_text(text, fallback_id=sid)
        rec["id"] = sid
        if sid in BUILTINS:
            b = BUILTINS[sid]
            rec["builtin"] = True
            if not rec["name"]:
                rec["name"] = b["name"]
            if not rec["description"]:
                rec["description"] = b["description"]
            if not rec["keywords"]:
                rec["keywords"] = list(b["keywords"])
            if not rec["instructions"]:
                rec["instructions"] = b["instructions"]
        rec["path"] = path.relative_to(self.base).as_posix()
        return rec

    def _all(self):
        self.ensure_builtins()
        rows = []
        for sid, (path, _is_dir) in self._skill_paths().items():
            rec = self._read_one(sid, path)
            if rec:
                rows.append(rec)
        order = {sid: i for i, sid in enumerate(BUILTIN_IDS)}
        rows.sort(key=lambda r: (order.get(r["id"], 999), r["name"].lower()))
        return rows

    @staticmethod
    def _public(rec):
        return {"id": rec["id"], "name": rec["name"], "description": rec["description"],
                "keywords": list(rec["keywords"]), "enabled": bool(rec["enabled"]),
                "builtin": bool(rec["builtin"]), "instructions": rec["instructions"],
                "path": rec.get("path", "")}

    def list_skills(self, include_disabled=True):
        rows = self._all()
        if not include_disabled:
            rows = [r for r in rows if r["enabled"]]
        return {"ok": True, "skills": [self._public(r) for r in rows],
                "max_attach": self.max_attach, "builtins": list(BUILTIN_IDS)}

    def get(self, sid):
        sid = str(sid or "").strip().lower()
        if not SKILL_ID_RE.fullmatch(sid):
            return None
        self.ensure_builtins()
        for rec in self._all():
            if rec["id"] == sid:
                return rec
        return None

    def save_skill(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        sid_in = body.get("id")
        existing = None
        if sid_in not in (None, ""):
            sid_in = str(sid_in).strip().lower()
            if not SKILL_ID_RE.fullmatch(sid_in):
                raise ValueError("Skill ID is not valid")
            existing = self.get(sid_in)
        name = body.get("name")
        if name is None and existing:
            name = existing["name"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Skill name is required")
        name = " ".join(name.split())
        if len(name) > 80:
            raise ValueError("Skill name must be at most 80 chars")
        desc = body.get("description")
        if desc is None and existing:
            desc = existing["description"]
        desc = " ".join(str(desc or "").split())
        if len(desc) > 240:
            raise ValueError("Skill description must be one line of at most 240 chars")
        if not desc:
            raise ValueError("Skill description is required (one line)")
        kws_in = body.get("keywords")
        if kws_in is None and existing:
            kws_in = existing["keywords"]
        if isinstance(kws_in, str):
            kws_raw = re.split(r"[,;]", kws_in)
        elif isinstance(kws_in, list):
            kws_raw = [str(k) for k in kws_in]
        else:
            kws_raw = []
        keywords = []
        for k in kws_raw:
            k = " ".join(k.strip().lower().split())
            if k and k not in keywords:
                keywords.append(k[:40])
        if len(keywords) > 30:
            raise ValueError("Too many keywords (max 30)")
        instructions = body.get("instructions")
        if instructions is None and existing:
            instructions = existing["instructions"]
        if not isinstance(instructions, str) or not instructions.strip():
            raise ValueError("Skill instructions are required")
        if len(instructions) > 12000:
            raise ValueError("Skill instructions are too long (max 12000 chars)")
        instructions = instructions.strip()
        enabled = body.get("enabled")
        if enabled is None:
            enabled = existing["enabled"] if existing else True
        enabled = _parse_bool(enabled, True)

        if existing:
            sid = existing["id"]
            path = self.base / existing["path"]
            builtin = existing["builtin"] or sid in BUILTINS
        else:
            sid = slugify(name)
            if not SKILL_ID_RE.fullmatch(sid):
                raise ValueError("Skill name must start with a letter and use letters, numbers, dash or underscore")
            if sid in _WINDOWS_RESERVED:
                raise ValueError("Skill name is a reserved device name on Windows; pick another name")
            if self.get(sid) is not None or (self.base / f"{sid}.md").is_file():
                raise ValueError(f"A skill with the ID {sid!r} already exists; edit it or pick another name")
            path = self.base / sid / "SKILL.md"
            builtin = False
        rec = {"name": name, "description": desc, "keywords": keywords,
               "enabled": enabled, "builtin": builtin, "instructions": instructions}
        with self._lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
            tmp.write_text(render_skill_text(rec), encoding="utf-8")
            os.replace(tmp, path)
        self.log(f"skill saved id={sid} builtin={builtin} enabled={enabled}")
        out = self.list_skills()
        out["skill"] = self._public(self.get(sid))
        return out

    def delete_skill(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        sid = str(body.get("id") or body.get("name") or "").strip().lower()
        if not SKILL_ID_RE.fullmatch(sid):
            raise ValueError("Skill ID is not valid")
        if sid in BUILTINS:
            raise ValueError("Built-in skills cannot be deleted; use Reset built-in")
        paths = self._skill_paths()
        if sid not in paths:
            raise ValueError(f"Skill not found: {sid}")
        path, is_dir = paths[sid]
        try:
            path.unlink()
            if is_dir:
                try:
                    path.parent.rmdir()
                except OSError:
                    pass
        except OSError as e:
            raise ValueError(f"Could not delete skill {sid}: {e}")
        self.log(f"skill deleted id={sid}")
        return self.list_skills()

    def upload_skill(self, body):
        """Pass 142r: save one uploaded Markdown skill file into this skills folder.

        Every check runs before any write: allowed type (.md), size limit,
        non-empty UTF-8 text, a sane name from the front matter or the file name,
        no folder path in the file name or skill name, and no overwrite of an
        existing skill unless the request says overwrite. A bad file raises
        ValueError and changes nothing.
        """
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        raw_name = body.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError("Choose a Markdown skill file (.md) to upload.")
        file_name = raw_name.strip()
        if len(file_name) > 200:
            raise ValueError("The file name is too long.")
        if (any(ch in file_name for ch in ("/", "\\", ":"))
                or ".." in file_name
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in file_name)):
            raise ValueError("The file name must not contain a folder path or special characters.")
        if not file_name.lower().endswith(".md"):
            raise ValueError("Only Markdown skill files (.md) can be uploaded, for example SKILL.md.")
        if not file_name[:-3].strip():
            raise ValueError("The file name needs a name before .md.")
        b64 = body.get("data")
        if not isinstance(b64, str) or not b64.strip():
            raise ValueError("The file is empty. Choose a Markdown skill file with instructions.")
        if len(b64) > ((UPLOAD_MAX_BYTES + 2) // 3) * 4 + 16:
            raise ValueError(f"The file is too big. A skill file can be at most {UPLOAD_MAX_BYTES // 1024} KB.")
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception:
            raise ValueError("The file could not be read. Upload a plain Markdown (.md) text file.")
        if not raw:
            raise ValueError("The file is empty. Choose a Markdown skill file with instructions.")
        if len(raw) > UPLOAD_MAX_BYTES:
            raise ValueError(f"The file is too big ({len(raw)} bytes). A skill file can be at most {UPLOAD_MAX_BYTES // 1024} KB.")
        if b"\x00" in raw:
            raise ValueError("The file looks like a binary file. Upload a plain Markdown (.md) text file.")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("The file is not UTF-8 text. Save it as UTF-8 Markdown (.md) and try again.")
        if not text.strip():
            raise ValueError("The file is empty. Choose a Markdown skill file with instructions.")
        rec = parse_skill_text(text, fallback_id="")
        name = _declared_skill_name(text)
        if not name:
            stem = file_name[:-3].strip()
            if stem.lower() == "skill":
                raise ValueError("The file needs a skill name in its front matter (name: ...). A file named SKILL.md has no name of its own.")
            name = " ".join(re.split(r"[\-_\s]+", stem)).strip()
        name = " ".join(str(name).split())
        if not name:
            raise ValueError("The skill needs a name in its front matter (name: ...).")
        if (len(name) > MAX_SKILL_NAME
                or any(ch in name for ch in ("/", "\\")) or ".." in name
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in name)):
            raise ValueError("The skill name must be one line of at most 80 characters with no folder path.")
        sid = slugify(name)
        if not SKILL_ID_RE.fullmatch(sid):
            raise ValueError("The skill name must start with a letter and use letters, numbers, dash or underscore (max 48 chars).")
        if sid in _WINDOWS_RESERVED:
            raise ValueError("The skill name is a reserved device name on Windows. Pick another name.")
        desc = " ".join(str(rec.get("description") or "").split())
        if not desc:
            raise ValueError("The file needs a one-line description (description: ... in its front matter).")
        if len(desc) > MAX_SKILL_DESCRIPTION:
            raise ValueError("The skill description must be one line of at most 240 chars.")
        keywords = []
        for k in rec.get("keywords") or []:
            k = " ".join(str(k).strip().lower().split())
            if k and k not in keywords:
                keywords.append(k[:40])
        if len(keywords) > MAX_SKILL_KEYWORDS:
            raise ValueError("Too many keywords (max 30).")
        instructions = str(rec.get("instructions") or "").strip()
        if not instructions:
            raise ValueError("The skill has no instructions. Add the Markdown text below the front matter.")
        if len(instructions) > MAX_SKILL_INSTRUCTIONS:
            raise ValueError("The skill instructions are too long (max 12000 chars).")
        existing = self.get(sid)
        if sid in BUILTINS or (existing and existing.get("builtin")):
            raise ValueError(f"A built-in skill with the name {name!r} already exists. Change the skill name in the file and upload again.")
        overwrite = _parse_bool(body.get("overwrite"), False)
        if existing is not None:
            if not overwrite:
                raise SkillExistsError(
                    f"A skill named {name!r} already exists. Confirm Overwrite to replace it, or change the name in the file.",
                    skill_id=sid, existing_name=existing.get("name") or sid)
            # Pass 142s: a plain overwrite true is not enough on the server.
            # The request must carry the explicit confirmation value the page
            # sends only after the user presses Overwrite skill.
            confirm = body.get("confirm")
            if not (isinstance(confirm, str) and confirm.strip() == "OVERWRITE"):
                raise ValueError(
                    "Overwriting an existing skill needs an explicit confirmation. "
                    "Send overwrite true with confirm set to OVERWRITE.")
        payload = {"name": name, "description": desc, "keywords": keywords,
                   "enabled": bool(rec.get("enabled", True)), "instructions": instructions}
        if existing is not None:
            payload["id"] = existing["id"]
        out = self.save_skill(payload)
        out["uploaded"] = True
        out["overwritten"] = bool(existing is not None)
        self.log(f"skill uploaded id={sid} overwritten={bool(existing is not None)}")
        return out

    def reset_skill(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        sid = str(body.get("id") or body.get("name") or "").strip().lower()
        if sid not in BUILTINS:
            raise ValueError("Only built-in skills can be reset")
        b = BUILTINS[sid]
        rec = {"name": b["name"], "description": b["description"],
               "keywords": list(b["keywords"]), "enabled": True,
               "builtin": True, "instructions": b["instructions"]}
        path = self.base / sid / "SKILL.md"
        with self._lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
            tmp.write_text(render_skill_text(rec), encoding="utf-8")
            os.replace(tmp, path)
        self.log(f"skill reset id={sid}")
        out = self.list_skills()
        out["skill"] = self._public(self.get(sid))
        return out

    # ---------- matching ----------

    def match(self, message, manual_ids=None, cap=None):
        """Pick enabled skills for one message. Manual picks first, then message matches.

        Returns {"attached": [{"id","name","source"}], "instructions": [...], "skipped": [...]}.
        Disabled skills are never attached. The total is capped at max_attach (default 3).
        """
        limit = self.max_attach if cap is None else max(1, min(20, int(cap)))
        rows = [r for r in self._all()]
        by_id = {r["id"]: r for r in rows}
        attached = []
        seen = set()
        skipped = []
        for raw in (manual_ids or []):
            if not isinstance(raw, str):
                continue
            sid = raw.strip().lower()
            if not sid or sid in seen:
                continue
            rec = by_id.get(sid)
            if rec is None:
                skipped.append({"id": sid, "reason": "not found"})
                continue
            if not rec["enabled"]:
                skipped.append({"id": sid, "reason": "disabled"})
                continue
            if len(attached) >= limit:
                skipped.append({"id": sid, "reason": "cap"})
                continue
            seen.add(sid)
            attached.append({"id": sid, "name": rec["name"], "source": "manual"})

        text = str(message or "").lower()
        scored = []
        for rec in rows:
            if rec["id"] in seen or not rec["enabled"]:
                continue
            score = 0
            name_tokens = [w for w in re.split(r"[^a-z0-9]+", rec["name"].lower()) if len(w) >= 3]
            for tok in name_tokens:
                if _word_hit(text, tok):
                    score += 3
            for kw in rec["keywords"]:
                if _word_hit(text, kw):
                    score += 2
            for w in re.split(r"[^a-z0-9]+", rec["description"].lower()):
                if len(w) >= 5 and w not in ("skill", "skills") and _word_hit(text, w):
                    score += 1
            if score > 0:
                scored.append((score, rec["name"].lower(), rec))
        scored.sort(key=lambda x: (-x[0], x[1]))
        for score, _n, rec in scored:
            if len(attached) >= limit:
                break
            seen.add(rec["id"])
            attached.append({"id": rec["id"], "name": rec["name"], "source": "auto"})
        instructions = []
        for item in attached:
            rec = by_id.get(item["id"])
            if rec:
                instructions.append({"id": rec["id"], "name": rec["name"],
                                     "source": item["source"], "text": rec["instructions"]})
        return {"attached": attached, "instructions": instructions, "skipped": skipped,
                "cap": limit}


def prompt_block(instructions):
    """Build the system-prompt text for attached skills."""
    parts = []
    for item in instructions or []:
        parts.append(f"## Skill: {item['name']}\n{item['text'].strip()}")
    if not parts:
        return ""
    return "Skills attached for this message:\n\n" + "\n\n".join(parts)


def attach_summary(attached):
    """One-line meta summary: names with how each was attached."""
    return ", ".join(f"{a['name']} ({a['source']})" for a in (attached or []))


def usage_marks(attached):
    """Fields stored on a usage row: skill names and what attached them."""
    if not attached:
        return {}
    names = [a["name"] for a in attached]
    sources = []
    for a in attached:
        if a["source"] not in sources:
            sources.append(a["source"])
    return {"skills": names, "skill_source": "+".join(sources)}
