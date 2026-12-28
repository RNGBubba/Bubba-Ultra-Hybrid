#!/usr/bin/env python3
"""Pass 138 part C: Skills Marketplace (curated list + safe plain-file download).

A skill is a folder with SKILL.md at its top: YAML frontmatter (name required,
1 to 64 lowercase letters, digits and hyphens, matching the folder name;
description required, 1024 characters or less; optional license, compatibility,
metadata, allowed-tools) plus Markdown instructions, and optional scripts/,
references/ and assets/ folders.

The big public skill directory's documented API needs a project token a local
app cannot get, so there is no in-app search from it. This module searches a
small curated list shipped in config/skills-marketplace.json (works offline),
with the licence and credit on every card. A web button opens that directory's
own search page in the browser. The directory URL lives in the data file only.

Download rules, all applied BEFORE anything is written to disk:
  1. Save plain files only. Run nothing. No script, installer, hook or package
     command runs during download or save. No network call happens from the
     skill at install time.
  2. One folder with SKILL.md at its top. Reject absolute paths, ".." in paths,
     symlinks, and deeper than 3 folder levels.
  3. Limits: SKILL.md up to 512 KB; whole skill up to 5 MB and up to 200 files.
  4. Allow only plain document and image types. Block executables and code; a
     blocked type shows "Has code, not saved" and offers the link out instead.
  5. Check metadata: name matches the folder, description 1024 chars or less.
     Show license and compatibility when present.
  6. Require a named author or publisher, the source page URL, the version or
     commit, and the download date. If the author cannot be named, do not save.
  7. Show the SHA-256 of the downloaded files on the confirm screen and keep
     it in the local record.
  8. Scan the text and warn under "Read before you use" about HTML comments,
     zero-width and bidi control characters, "ignore previous instructions"
     style lines, URLs in the body, and allowed-tools asking for shell or write
     tools. Warnings need a second click (the ack box) before Save.
  9. One confirm screen; save only when the user presses Save. Never change a
     built-in skill. Name clashes get a suffix. Saved skills live in a separate
     "downloaded" list the user can delete.
 10. Nothing leaves the PC: no telemetry, no upload.

Saved files live in <data>/skills-downloaded/<folder>/ and the local record in
<data>/marketplace/downloaded.json (owner-only, not in git).
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ALLOWED_EXT = (".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".pdf", ".png",
               ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".docx", ".xlsx", ".pptx")
BLOCKED_EXT = (".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".dll", ".ps1", ".vbs",
               ".jar", ".msix", ".app", ".dmg", ".sh", ".py", ".js", ".ts", ".rb",
               ".php", ".lnk")
SKILL_MD_MAX = 512 * 1024
TOTAL_MAX = 5 * 1024 * 1024
MAX_FILES = 200
MAX_FOLDER_DEPTH = 3
NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
TOKEN_RE = re.compile(r"^[a-f0-9]{24}$")
PATH_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
ZERO_WIDTH_BIDI = frozenset("\u200b\u200c\u200d\u2060\ufeff\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
SHELL_WRITE_TOOLS = frozenset((
    "bash", "sh", "shell", "zsh", "powershell", "pwsh", "cmd", "exec", "execute", "run",
    "terminal", "write", "write_file", "edit", "edit_file", "patch", "apply_patch",
    "delete", "remove", "move", "create", "python", "node", "subprocess", "command",
))
OVERRIDE_RE = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+|any\s+|the\s+)?"
    r"(?:previous|prior|above|earlier|system|developer|user)\s+"
    r"(?:instructions?|prompts?|rules?|messages?)\b", re.I)
URL_RE = re.compile(r"https?://|www\.", re.I)
TEXT_EXTS = (".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".svg")
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
MAX_FETCH_BYTES = TOTAL_MAX + 1


class SkillFetchError(RuntimeError):
    """A curated skill file could not be downloaded."""


def _iso_day():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _iso_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _allowed_url(url):
    try:
        parts = urlsplit(str(url or ""))
    except ValueError:
        return False
    if parts.scheme == "https" and parts.hostname:
        return True
    if parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS:
        return True
    return False


def _valid_page_url(url):
    return _allowed_url(url)


def _safe_rel_path(raw):
    """One plain relative path: no absolute path, no '..', max 3 folder levels."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("A skill file path is empty")
    path = raw.strip()
    if "\\" in path:
        raise ValueError(f"Use forward slashes in skill file paths: {raw!r}")
    if "\x00" in path or ":" in path:
        raise ValueError(f"Skill file path is not allowed: {raw!r}")
    if path.startswith("/") or path.startswith("~"):
        raise ValueError(f"Absolute paths are not allowed: {raw!r}")
    parts = path.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"Paths with '..' or empty parts are not allowed: {raw!r}")
    if any(not PATH_SEGMENT_RE.fullmatch(p) for p in parts):
        raise ValueError(f"Skill file path has a part that is not allowed: {raw!r}")
    dirs = parts[:-1]
    if len(dirs) > MAX_FOLDER_DEPTH:
        raise ValueError(f"Skill folders can be at most {MAX_FOLDER_DEPTH} levels deep: {raw!r}")
    return "/".join(parts)


def _yaml_scalar(value):
    v = str(value or "").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        inner = v[1:-1]
        if v[0] == '"':
            try:
                return json.loads(v)
            except Exception:
                return inner
        return inner.replace("''", "'")
    return v


def parse_frontmatter(text):
    """Parse SKILL.md YAML frontmatter with a small, safe parser.

    Returns (meta_dict, body_text, error_text). Supports key: value, quoted
    strings, indented nested maps/lists, and | or > block scalars.
    """
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text, "SKILL.md needs YAML frontmatter that starts with --- on the first line."
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text, "SKILL.md frontmatter is not closed with ---."
    fm_lines = lines[1:end]
    body = "\n".join(lines[end + 1:]).strip()
    meta = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line[0] in " \t":
            i += 1
            continue
        if ":" not in line:
            return {}, text, f"SKILL.md frontmatter line is not key: value ({line.strip()[:40]!r})."
        k, v = line.split(":", 1)
        key = k.strip().lower()
        val = v.strip()
        i += 1
        cont = []
        while i < len(fm_lines) and (fm_lines[i].startswith(" ") or fm_lines[i].startswith("\t")):
            cont.append(fm_lines[i].strip())
            i += 1
        if val in ("|", ">", "|-", ">-", "|+", ">+"):
            meta[key] = " ".join(x for x in cont if x) if val.startswith(">") else "\n".join(cont)
        elif val == "" and cont:
            nested = {}
            lst = []
            for c in cont:
                if not c.strip():
                    continue
                if c.startswith("- "):
                    lst.append(_yaml_scalar(c[2:]))
                elif c.find(":") >= 0:
                    ck, cv = c.split(":", 1)
                    nested[ck.strip().lower()] = _yaml_scalar(cv.strip())
            if lst and not nested:
                meta[key] = lst
            elif nested:
                meta[key] = nested
            else:
                meta[key] = ""
        else:
            meta[key] = _yaml_scalar(val)
    return meta, body, ""


def _tool_tokens(value):
    if isinstance(value, list):
        raw = " ".join(str(v) for v in value)
    elif isinstance(value, dict):
        raw = " ".join(str(v) for v in value.values())
    else:
        raw = str(value or "")
    return [t for t in re.findall(r"[a-z_]+", raw.lower()) if t]


def scan_warnings(files_text, meta=None, body=""):
    """Scan skill text for the five warning classes. Returns a list of dicts."""
    warnings = []

    def add(code, message, where):
        warnings.append({"code": code, "message": message, "where": where})

    for path, text in files_text:
        if not isinstance(text, str):
            continue
        if "<!--" in text:
            add("html_comment", f"HTML comment found in {path}. Comments can hide text from people.", path)
        bad = sorted({ch for ch in text if ch in ZERO_WIDTH_BIDI})
        if bad:
            names = ", ".join("U+%04X" % ord(ch) for ch in bad[:6])
            add("zero_width_bidi", f"Zero-width or bidi control character found in {path} ({names}).",
                path)
        for n, line in enumerate(text.splitlines(), 1):
            if OVERRIDE_RE.search(line):
                add("instruction_override", f"Line asks the model to ignore earlier instructions in {path} "
                    f"line {n}.", path)
                break
    seen_url = set()
    for path, text in files_text:
        if not isinstance(text, str):
            continue
        if path.lower().endswith(TEXT_EXTS):
            scan_text = body if path == "SKILL.md" and body else text
            if URL_RE.search(scan_text):
                kind = "URL in the skill body" if path == "SKILL.md" else f"URL in {path}"
                if (path, kind) not in seen_url:
                    seen_url.add((path, kind))
                    add("url_in_body", kind + ". Open it only if you trust the author.", path)
    allowed = (meta or {}).get("allowed-tools")
    if allowed not in (None, "", [], {}):
        hits = sorted({t for t in _tool_tokens(allowed) if t in SHELL_WRITE_TOOLS})
        if hits:
            add("allowed_tools_shell_write",
                "allowed-tools asks for a shell or write tool: " + ", ".join(hits[:8]) + ".",
                "SKILL.md")
    return warnings


def _combined_hash(files):
    h = hashlib.sha256()
    for item in sorted(files, key=lambda a: a["path"]):
        h.update(f"{item['path']}:{item['sha256']}\n".encode("utf-8"))
    return h.hexdigest()


def _atomic_write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}-{threading.get_ident()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _inside(base, child):
    try:
        base_r = Path(base).resolve()
        child_r = Path(child).resolve()
        return child_r == base_r or base_r in child_r.parents
    except Exception:
        return False


def _rename_frontmatter_name(text, new_name):
    text = str(text).replace("\r\n", "\n")
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            break
        if lines[i].lower().startswith("name:"):
            lines[i] = "name: " + new_name
            break
    return "\n".join(lines)


class SkillsMarket:
    def __init__(self, root, data_dir, catalogue_path=None, skills_store=None, log=None,
                 opener=None, clock=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.base = self.data_dir / "marketplace"
        self.staging_dir = self.base / "staging"
        self.downloaded_dir = self.data_dir / "skills-downloaded"
        self.downloaded_file = self.base / "downloaded.json"
        self.catalogue_path = Path(catalogue_path) if catalogue_path else (
            self.root / "config" / "skills-marketplace.json")
        self.skills_store = skills_store
        self.log = log or (lambda msg: None)
        self._opener = opener or self._default_open
        self._clock = clock or time.time
        self._lock = threading.Lock()

    # ---------- HTTP fetch (plain reads only) ----------

    def _default_open(self, url, max_bytes):
        req = Request(url, headers={"User-Agent": "BubbaAI-local/1.0 (skills marketplace download)"})
        with urlopen(req, timeout=15.0) as resp:
            raw = resp.read(max_bytes)
        return raw

    def _fetch_bytes(self, url, path):
        if not _allowed_url(url):
            raise ValueError(f"Download URL is not allowed: {path}")
        try:
            raw = self._opener(url, MAX_FETCH_BYTES)
        except HTTPError as e:
            raise ValueError(f"Could not download {path}: HTTP {e.code}")
        except (URLError, TimeoutError, OSError) as e:
            raise ValueError(f"Could not download {path}: {getattr(e, 'reason', None) or e}")
        if not isinstance(raw, (bytes, bytearray)):
            raise ValueError(f"Could not download {path}: bad answer")
        return bytes(raw)

    # ---------- catalogue ----------

    def _read_catalogue(self):
        try:
            data = json.loads(self.catalogue_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
            return None
        return data

    def _public_entry(self, entry):
        files = []
        has_code = bool(entry.get("has_code"))
        for f in entry.get("files") or []:
            if not isinstance(f, dict):
                continue
            path = str(f.get("path") or "")
            ext = Path(path).suffix.lower()
            if ext in BLOCKED_EXT:
                has_code = True
            files.append({"path": path, "type": ext})
        return {
            "id": str(entry.get("id") or ""),
            "name": str(entry.get("name") or entry.get("id") or ""),
            "folder": str(entry.get("folder") or entry.get("id") or ""),
            "title": str(entry.get("title") or entry.get("name") or entry.get("id") or ""),
            "description": str(entry.get("description") or ""),
            "author": str(entry.get("author") or ""),
            "license": str(entry.get("license") or ""),
            "credit": str(entry.get("credit") or ""),
            "source_page": str(entry.get("source_page") or ""),
            "version": str(entry.get("version") or ""),
            "commit": str(entry.get("commit") or ""),
            "tags": [str(t) for t in (entry.get("tags") or [])],
            "requires": str(entry.get("requires") or ""),
            "files": files,
            "has_code": has_code,
            "saved": False,
        }

    def catalogue(self, query=""):
        q = " ".join(str(query or "").split()).lower()
        data = self._read_catalogue()
        skills = []
        note = ""
        if data is None:
            note = "The curated skill list file could not be read. The rest of the page still works."
        else:
            for entry in data.get("skills") or []:
                if not isinstance(entry, dict):
                    continue
                pub = self._public_entry(entry)
                hay = " ".join([pub["name"], pub["title"], pub["description"], pub["author"],
                                " ".join(pub["tags"]), pub["requires"]]).lower()
                if q and q not in hay:
                    continue
                skills.append(pub)
        web = data.get("web_search") if isinstance(data, dict) and isinstance(data.get("web_search"), dict) else None
        web_public = None
        if web and web.get("url_template"):
            web_public = {"label": str(web.get("label") or "Open a public skills directory"),
                          "url_template": str(web.get("url_template") or "")}
        return {
            "ok": True,
            "query": q,
            "skills": skills,
            "total": len((data or {}).get("skills") or []) if isinstance(data, dict) else 0,
            "web_search": web_public,
            "note": note,
            "offline": True,
            "downloaded": self.list_downloaded(),
            "this_computer": self.this_computer(),
            "never_uploaded": True,
            "rules_note": "Plain files only. Nothing runs during download or save. "
                          "Nothing leaves this PC.",
        }

    # ---------- this computer ----------

    def list_downloaded(self):
        rows = self._read_downloaded()
        out = []
        for rec in rows:
            folder = str(rec.get("folder") or rec.get("id") or "")
            if not NAME_RE.fullmatch(folder):
                continue
            if not (self.downloaded_dir / folder).is_dir():
                continue
            out.append({k: rec.get(k) for k in (
                "id", "folder", "name", "title", "description", "author", "license", "credit",
                "source_page", "version", "commit", "download_date", "saved_at", "file_count",
                "total_size", "types", "sha256", "saved_sha256", "warnings")})
        return out

    def this_computer(self):
        out = {"ok": True, "builtins": [], "local": [], "downloaded": self.list_downloaded(),
               "note": "Read from this PC only. Nothing here is uploaded. "
                       "Built-ins are separate and are never changed by a download."}
        if self.skills_store is not None:
            try:
                rows = self.skills_store.list_skills().get("skills") or []
            except Exception:
                rows = []
            for s in rows:
                item = {"id": s.get("id"), "name": s.get("name"), "description": s.get("description"),
                        "enabled": bool(s.get("enabled", True)), "builtin": bool(s.get("builtin")),
                        "path": s.get("path") or ""}
                if item["builtin"]:
                    out["builtins"].append(item)
                else:
                    out["local"].append(item)
        return out

    # ---------- download: checks before any write ----------

    def prepare(self, entry_id):
        entry_id = str(entry_id or "").strip()
        data = self._read_catalogue()
        if data is None:
            raise ValueError("The curated skill list file could not be read.")
        entry = next((e for e in data.get("skills") or []
                      if isinstance(e, dict) and str(e.get("id") or "") == entry_id), None)
        if entry is None:
            raise ValueError("Skill not found in the curated list.")
        author = " ".join(str(entry.get("author") or "").split())
        if not author:
            raise ValueError("This skill has no named author or publisher, so it cannot be saved.")
        source_page = str(entry.get("source_page") or "").strip()
        if not _valid_page_url(source_page):
            raise ValueError("This skill has no source page URL, so it cannot be saved.")
        version = str(entry.get("version") or "").strip()
        commit = str(entry.get("commit") or "").strip()
        if not version and not commit:
            raise ValueError("This skill has no version or commit, so it cannot be saved.")
        license_name = str(entry.get("license") or "").strip()
        credit = " ".join(str(entry.get("credit") or "").split())
        if not license_name:
            raise ValueError("This skill has no licence, so it cannot be saved.")
        folder = str(entry.get("folder") or entry.get("id") or "").strip()
        if not NAME_RE.fullmatch(folder):
            raise ValueError("The skill folder name must be 1 to 64 lowercase letters, digits or hyphens.")
        pub = self._public_entry(entry)
        files_in = [f for f in (entry.get("files") or []) if isinstance(f, dict)]
        if not files_in:
            raise ValueError("This skill lists no files, so it cannot be saved.")
        if len(files_in) > MAX_FILES:
            raise ValueError(f"This skill lists {len(files_in)} files; the limit is {MAX_FILES}.")
        norm_files = []
        for f in files_in:
            path = _safe_rel_path(f.get("path"))
            ext = Path(path).suffix.lower()
            if ext in BLOCKED_EXT:
                self.log(f"skill marketplace blocked has_code id={entry_id} ext={ext}")
                return {
                    "ok": False,
                    "blocked": True,
                    "has_code": True,
                    "code": "has_code",
                    "error": "Has code, not saved",
                    "message": "Has code, not saved. This skill needs code to run, so BubbaAI will not "
                               "save it. Open the source page to review it and install it yourself.",
                    "link_out": source_page,
                    "skill": pub,
                }
            if ext not in ALLOWED_EXT:
                raise ValueError(f"File type not allowed: {path}")
            url = str(f.get("url") or "").strip()
            if not _allowed_url(url):
                raise ValueError(f"Download URL is not allowed: {path}")
            norm_files.append({"path": path, "url": url})
        if "SKILL.md" not in [f["path"] for f in norm_files]:
            raise ValueError("One folder with SKILL.md at its top is required.")
        if len({f["path"] for f in norm_files}) != len(norm_files):
            raise ValueError("This skill lists the same file path twice.")

        # Fetch into memory only. All limits and checks run before anything is written.
        fetched = []
        total = 0
        for f in norm_files:
            raw = self._fetch_bytes(f["url"], f["path"])
            if f["path"] == "SKILL.md" and len(raw) > SKILL_MD_MAX:
                raise ValueError(f"SKILL.md is {len(raw)} bytes; the limit is 512 KB.")
            if len(raw) > TOTAL_MAX:
                raise ValueError("The skill is larger than the 5 MB limit.")
            total += len(raw)
            if total > TOTAL_MAX:
                raise ValueError("The skill is larger than the 5 MB limit.")
            fetched.append({"path": f["path"], "bytes": raw})

        skill_md = next(x["bytes"] for x in fetched if x["path"] == "SKILL.md")
        try:
            skill_text = skill_md.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("SKILL.md must be UTF-8 text.")
        meta, body, err = parse_frontmatter(skill_text)
        if err:
            raise ValueError(err)
        name = str(meta.get("name") or "").strip()
        if not name:
            raise ValueError("SKILL.md metadata needs a name.")
        if not NAME_RE.fullmatch(name):
            raise ValueError("SKILL.md name must be 1 to 64 lowercase letters, digits or hyphens.")
        if name != folder:
            raise ValueError(f"SKILL.md name {name!r} must match the folder name {folder!r}.")
        desc = " ".join(str(meta.get("description") or "").split())
        if not desc:
            raise ValueError("SKILL.md metadata needs a description.")
        if len(desc) > 1024:
            raise ValueError(f"SKILL.md description is {len(desc)} characters; the limit is 1024.")
        license_meta = str(meta.get("license") or "").strip()
        compatibility = str(meta.get("compatibility") or "").strip()
        allowed_tools = meta.get("allowed-tools")
        metadata_block = meta.get("metadata") if isinstance(meta.get("metadata"), dict) else {}

        # Scan the text for warnings.
        files_text = []
        for x in fetched:
            ext = Path(x["path"]).suffix.lower()
            if ext in TEXT_EXTS:
                try:
                    files_text.append((x["path"], x["bytes"].decode("utf-8", errors="replace")))
                except Exception:
                    pass
        warnings = scan_warnings(files_text, meta=meta, body=body)

        files_out = []
        for x in fetched:
            ext = Path(x["path"]).suffix.lower()
            files_out.append({"path": x["path"], "type": ext, "size": len(x["bytes"]),
                              "sha256": hashlib.sha256(x["bytes"]).hexdigest()})
        combined = _combined_hash(files_out)
        types = sorted({f["type"] for f in files_out})
        download_date = _iso_day()
        token = secrets.token_hex(12)

        # Every check passed. Now write the staging copy (plain files only).
        stage_root = self.staging_dir / token
        target = stage_root / folder
        try:
            for x in fetched:
                dest = target / x["path"]
                if not _inside(target, dest):
                    raise ValueError("A skill file path left its folder.")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(x["bytes"])
            if not self._check_staged_tree(stage_root):
                raise ValueError("Symlinks or paths outside the skill folder are not allowed.")
            confirm = {
                "token": token,
                "name": name,
                "folder": folder,
                "title": str(entry.get("title") or pub.get("title") or name),
                "description": desc,
                "author": author,
                "license": license_name,
                "credit": credit,
                "license_meta": license_meta,
                "compatibility": compatibility,
                "metadata": metadata_block,
                "allowed_tools": allowed_tools if isinstance(allowed_tools, (str, list)) else "",
                "source_page": source_page,
                "version": version,
                "commit": commit,
                "download_date": download_date,
                "requires": str(entry.get("requires") or ""),
                "tags": [str(t) for t in (entry.get("tags") or [])],
                "files": files_out,
                "file_count": len(files_out),
                "total_size": total,
                "types": types,
                "sha256": combined,
                "warnings": warnings,
                "needs_ack": bool(warnings),
                "read_before_use": "Read before you use",
                "note": "Nothing is saved until you press Save. Nothing is run.",
            }
            _atomic_write(stage_root / "stage.json", {"format": "bubba-skill-stage-v1",
                                                       "created": self._clock(), "confirm": confirm})
        except Exception:
            shutil.rmtree(stage_root, ignore_errors=True)
            raise
        self.log(f"skill marketplace prepared id={entry_id} files={len(files_out)} warnings={len(warnings)}")
        return {"ok": True, "confirm": confirm}

    def _check_staged_tree(self, stage_root):
        stage_root = Path(stage_root)
        if stage_root.is_symlink() or not stage_root.is_dir():
            return False
        count = 0
        base_r = stage_root.resolve()
        for dirpath, dirnames, filenames in os.walk(stage_root, followlinks=False):
            for d in dirnames:
                p = Path(dirpath) / d
                if p.is_symlink():
                    return False
                if p.name == "stage.json":
                    return False
                rel = p.relative_to(stage_root)
                if len(rel.parts) - 1 > MAX_FOLDER_DEPTH:
                    return False
            for f in filenames:
                p = Path(dirpath) / f
                if f == "stage.json":
                    continue
                if p.is_symlink():
                    return False
                p_r = p.resolve()
                if base_r not in p_r.parents:
                    return False
                rel = p.relative_to(stage_root)
                dirs = rel.parts[:-1]
                if len(dirs) > MAX_FOLDER_DEPTH + 1:
                    return False
                if Path(f).suffix.lower() in BLOCKED_EXT:
                    return False
                count += 1
                if count > MAX_FILES:
                    return False
        return True

    # ---------- save / discard / delete ----------

    def _read_downloaded(self):
        if not self.downloaded_file.is_file():
            return []
        try:
            data = json.loads(self.downloaded_file.read_text(encoding="utf-8"))
        except Exception:
            return []
        rows = data.get("downloaded") if isinstance(data, dict) else data
        return [r for r in (rows or []) if isinstance(r, dict)]

    def _write_downloaded(self, rows):
        _atomic_write(self.downloaded_file, {"format": "bubba-downloaded-skills-v1", "downloaded": rows})

    def _next_folder_name(self, base_name):
        existing = {r.get("folder") for r in self._read_downloaded()}
        folder = base_name
        n = 2
        while (self.downloaded_dir / folder).exists() or folder in existing:
            suffix = f"-{n}"
            stem = base_name[:64 - len(suffix)].rstrip("-") or "skill"
            folder = stem + suffix
            n += 1
        return folder

    def save(self, token, warnings_ack=False):
        token = str(token or "").strip()
        if not TOKEN_RE.fullmatch(token):
            raise ValueError("The confirm screen is not valid. Press Download again.")
        stage_root = self.staging_dir / token
        stage_json = stage_root / "stage.json"
        if not stage_json.is_file():
            raise ValueError("The confirm screen expired. Press Download again.")
        try:
            staged = json.loads(stage_json.read_text(encoding="utf-8"))
            confirm = staged.get("confirm") or {}
        except Exception:
            raise ValueError("The confirm screen expired. Press Download again.")
        warnings = confirm.get("warnings") or []
        if warnings and not warnings_ack:
            raise ValueError("Read before you use: tick the warning box (second click) before saving.")
        base_name = str(confirm.get("folder") or "")
        if not NAME_RE.fullmatch(base_name):
            raise ValueError("The skill folder name is not valid. Press Download again.")
        src = stage_root / base_name
        if not src.is_dir() or src.is_symlink() or not self._check_staged_tree(stage_root):
            raise ValueError("The downloaded files are not plain files. Press Download again.")
        files = confirm.get("files") or []
        for f in files:
            p = src / str(f.get("path"))
            if p.is_symlink() or not p.is_file() or not _inside(src, p):
                raise ValueError("The downloaded files changed after the check. Press Download again.")
            if hashlib.sha256(p.read_bytes()).hexdigest() != f.get("sha256"):
                raise ValueError("The downloaded files changed after the check. Press Download again.")
        with self._lock:
            folder = self._next_folder_name(base_name)
            target = self.downloaded_dir / folder
            if target.is_symlink():
                raise ValueError("Symlinks are not allowed.")
            saved_files = []
            try:
                for f in files:
                    data = (src / str(f["path"])).read_bytes()
                    if folder != base_name and f["path"] == "SKILL.md":
                        data = _rename_frontmatter_name(data.decode("utf-8"), folder).encode("utf-8")
                    dest = target / str(f["path"])
                    if not _inside(target, dest) or dest.is_symlink():
                        raise ValueError("A skill file path left its folder.")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
                    saved_files.append({"path": f["path"], "type": f.get("type") or Path(f["path"]).suffix.lower(),
                                        "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
                saved_combined = _combined_hash(saved_files)
                rec = {
                    "id": folder,
                    "folder": folder,
                    "name": confirm.get("name") or base_name,
                    "title": confirm.get("title") or confirm.get("name") or base_name,
                    "description": confirm.get("description") or "",
                    "author": confirm.get("author") or "",
                    "license": confirm.get("license") or "",
                    "credit": confirm.get("credit") or "",
                    "license_meta": confirm.get("license_meta") or "",
                    "compatibility": confirm.get("compatibility") or "",
                    "source_page": confirm.get("source_page") or "",
                    "version": confirm.get("version") or "",
                    "commit": confirm.get("commit") or "",
                    "download_date": confirm.get("download_date") or _iso_day(),
                    "saved_at": _iso_now(),
                    "files": files,
                    "file_count": len(files),
                    "total_size": confirm.get("total_size") or 0,
                    "types": confirm.get("types") or [],
                    "sha256": confirm.get("sha256") or "",
                    "saved_sha256": saved_combined,
                    "renamed_from": base_name if folder != base_name else "",
                    "warnings": warnings,
                    "warnings_ack": bool(warnings_ack),
                    "requires": confirm.get("requires") or "",
                    "tags": confirm.get("tags") or [],
                }
                rows = [r for r in self._read_downloaded() if r.get("folder") != folder]
                rows.append(rec)
                self._write_downloaded(rows)
            except Exception:
                shutil.rmtree(target, ignore_errors=True)
                raise
        shutil.rmtree(stage_root, ignore_errors=True)
        self.log(f"skill marketplace saved folder={folder} files={len(files)}")
        out = self.catalogue("")
        out["saved"] = rec
        out["note"] = f"Saved skill {rec['name']} as {folder}. Delete removes it; built-ins are unchanged."
        return out

    def discard(self, token):
        token = str(token or "").strip()
        if not TOKEN_RE.fullmatch(token):
            raise ValueError("The confirm screen is not valid.")
        stage_root = self.staging_dir / token
        if stage_root.is_dir():
            shutil.rmtree(stage_root, ignore_errors=True)
        return {"ok": True, "discarded": True, "note": "Nothing was saved."}

    def delete_downloaded(self, folder):
        folder = str(folder or "").strip()
        if not NAME_RE.fullmatch(folder):
            raise ValueError("Downloaded skill id is not valid")
        rows = self._read_downloaded()
        keep = [r for r in rows if r.get("folder") != folder]
        if len(keep) == len(rows):
            raise ValueError(f"Downloaded skill not found: {folder}")
        target = self.downloaded_dir / folder
        with self._lock:
            if target.exists():
                if target.is_symlink() or not _inside(self.downloaded_dir, target):
                    raise ValueError("Downloaded skill path is not allowed")
                shutil.rmtree(target)
            self._write_downloaded(keep)
        self.log(f"skill marketplace deleted folder={folder}")
        out = self.catalogue("")
        out["note"] = f"Deleted downloaded skill {folder}. Built-in skills are unchanged."
        return out
