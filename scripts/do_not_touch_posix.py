#!/usr/bin/env python3
"""Pass 110c: Linux and macOS rule engine for the do-not-touch guard.

Reads the shipped rules file config/computer-scope-defaults-linux-macos.json
(shared SHR rules, Linux L rules, macOS M rules) and answers path, command,
window and hotkey checks for the running operating system. The main guard
scripts/do_not_touch.py delegates to this engine on Linux and macOS. Every
rule ID, mode and risk level is used exactly as shipped.

Matching:
  - Precedence: BLOCK-ALL over BLOCK-CHANGE over WARN over allow; within one
    mode the most specific pattern wins (longest literal match).
  - Paths are normalised (relative, repeated slashes, . and .., ~ only to the
    real current user's home) and both the raw path and the resolved link
    target are checked. Linux /bin, /sbin, /lib, /lib64 map to /usr; macOS
    /etc, /tmp, /var map to /private, and /System/Volumes/Data/... is also
    checked without the Data prefix. macOS paths compare case-insensitively;
    Linux paths compare case-sensitively.
  - Commands are tokenised and parsed, not string-matched. Wrappers (sudo,
    doas, env, nohup, timeout, xargs, sh -c, bash -c, eval, find -exec,
    find -delete, python -c, perl -e, osascript, BusyBox, absolute paths and
    aliases) are unwrapped, variables are expanded, and wildcards are checked
    by their literal prefix. Any protected part of a compound or recursive
    command blocks the whole command before it starts.
  - Approved system binaries such as /usr/bin/python3, /usr/bin/git and
    /usr/bin/diskutil still run through the command path; they do not get
    direct file-tool access to a protected tree and cannot bypass a blocked
    command.
"""
import fnmatch
import os
import posixpath
import re

POSIX_OS_VALUES = ("both", "linux", "macos")
POSIX_KINDS = ("path", "command", "process", "hotkey")
POSIX_MODES = ("BLOCK-ALL", "BLOCK-CHANGE", "WARN")
POSIX_RISKS = ("critical", "high", "medium")
MODE_RANK = {"BLOCK-ALL": 3, "BLOCK-CHANGE": 2, "WARN": 1}
LINUX_ALIASES = {"/bin": "/usr/bin", "/sbin": "/usr/sbin", "/lib": "/usr/lib", "/lib64": "/usr/lib64"}
MACOS_ALIASES = {"/etc": "/private/etc", "/tmp": "/private/tmp", "/var": "/private/var"}
WRAPPER_STRIP = ("nohup", "exec", "command", "builtin", "time", "setsid", "unbuffer",
                 "nice", "ionice", "caffeinate", "stdbuf", "noglob", "nocorrect")
WRAPPER_VALUE_OPTS = {
    "nice": ("-n",), "ionice": ("-c", "-n", "-p"), "stdbuf": ("-i", "-o", "-e"),
    "timeout": ("-s", "-k", "--signal", "--kill-after"),
    "sudo": ("-u", "-g", "-C", "-h", "-p", "-r", "-t", "-U", "-T"),
    "doas": ("-u", "-C"),
    "xargs": ("-I", "-n", "-P", "-l", "-s", "-E", "-d", "-L", "-a", "-R"),
    "env": ("-u", "-C", "-S"),
}
SHELLS = ("sh", "bash", "zsh", "dash", "ksh", "ash", "fish", "csh", "tcsh")
OPS = ("|", "||", "&&", ";", "&", "(", ")")
SAFETY_RULES = {
    "DEF-APP": "The do-not-touch guard files, owner file and refusal log are protected from the AI's own tools.",
    "DEF-EVASION": "The path could not be checked safely, so the guard fails closed.",
}
NON_PATH_TOKENS = set(OPS)


def posix_validate_document(data):
    """Validate the shipped rules document; raise ValueError on any problem."""
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list) or not data["rules"]:
        raise ValueError("default rules file is not a JSON object with a non-empty rules list")
    seen = set()
    out = []
    for idx, ent in enumerate(data["rules"], 1):
        if not isinstance(ent, dict):
            raise ValueError(f"rule {idx} is not an object")
        for field in ("id", "os", "kind", "match", "risk", "mode", "why"):
            if field not in ent:
                raise ValueError(f"rule {idx} is missing {field}")
        rid = ent["id"]
        if not isinstance(rid, str) or not rid.strip():
            raise ValueError(f"rule {idx} has an empty id")
        if rid in seen:
            raise ValueError(f"duplicate rule id {rid}")
        seen.add(rid)
        if ent["os"] not in POSIX_OS_VALUES:
            raise ValueError(f"rule {rid} has unknown os {ent['os']!r}")
        if ent["kind"] not in POSIX_KINDS:
            raise ValueError(f"rule {rid} has unknown kind {ent['kind']!r}")
        if ent["risk"] not in POSIX_RISKS:
            raise ValueError(f"rule {rid} has unknown risk {ent['risk']!r}")
        if ent["mode"] not in POSIX_MODES:
            raise ValueError(f"rule {rid} has unknown mode {ent['mode']!r}")
        matches = ent["match"]
        if not isinstance(matches, list) or not matches or not all(isinstance(m, str) and m for m in matches):
            raise ValueError(f"rule {rid} match must be a list of text")
        out.append(ent)
    return out


def _is_path_like_pattern(p):
    p = str(p or "")
    return p == "~" or p.startswith("~/") or p.startswith("/") or p.startswith("$HOME") or p.startswith("~")


def _literal_len(pattern):
    return len(re.sub(r"[*?]", "", pattern))


class PosixEngine:
    """Rule engine for one operating system: linux or macos."""

    def __init__(self, guard, os_name, defaults_path, home=None, cwd=None, env=None):
        self.guard = guard
        self.os_name = os_name
        self.unsupported = os_name == "unsupported"
        self.is_macos = os_name == "macos"
        self.defaults_path = defaults_path
        self.defaults_error = ""
        self.defaults = {"rules": []}
        self.rules = []
        self.reasons = {}
        self.home = home or (env or {}).get("home") or os.environ.get("HOME") or ""
        self.cwd = str(cwd) if cwd else "/"
        self.env = dict(env or {})
        user = self.env.get("user") or self.env.get("username") or os.environ.get("USER") or ""
        if not user and self.home:
            user = posixpath.basename(self.home.rstrip("/"))
        self.user = user or "user"
        self.owner_rules = []
        self.owner_entries = {"drives": [], "folders": [], "paths": [], "pathPatterns": [],
                              "windows": [], "processes": [], "windowsBoth": []}
        self.owner_errors = []
        self.path_rules = []
        self._cmd_cache = {}
        self._script_stack = set()
        self._load_definitions()
        self._build()

    # ---------- loading ----------
    def _load_definitions(self):
        try:
            data = self.guard.json_load(self.defaults_path)
            cleaned = posix_validate_document(data)
            self.defaults = data
            if self.unsupported:
                self.rules = [e for e in cleaned if e["os"] == "both"]
            else:
                self.rules = [e for e in cleaned if e["os"] in ("both", self.os_name)]
            if not self.rules:
                raise ValueError(f"no rules found for {self.os_name}")
            self.reasons = {e["id"]: e for e in cleaned}
            self.defaults_error = ""
        except Exception as exc:
            self.defaults = {"rules": []}
            self.rules = []
            self.reasons = {}
            self.defaults_error = (f"default do-not-touch rules for {self.os_name} are missing or unreadable "
                                   f"({type(exc).__name__}: {exc}); the guard fails closed")

    def active_list_label(self):
        if self.unsupported:
            return ("Active list: shared strict rules from config/computer-scope-defaults-linux-macos.json "
                    "(unsupported operating system; the guard fails closed on anything unresolved)")
        name = "macOS" if self.is_macos else "Linux"
        return (f"Active list: {name} rules from config/computer-scope-defaults-linux-macos.json "
                f"(12 shared rules plus the {name} rules)")

    def _add_path_rule(self, rid, source, mode, risk, why, pattern, spec):
        rx = self._compile_path_glob(pattern)
        if rx is None:
            return
        self.path_rules.append({"rid": rid, "source": source, "mode": mode, "risk": risk, "why": why,
                                "pattern": pattern, "regex": rx, "spec": spec})

    def _compile_path_glob(self, pattern):
        flags = re.I if self.is_macos else 0
        p = pattern
        if p == "/":
            body = ""
            rx = re.compile(r"^/$", flags)
            return rx
        if p.endswith("/**"):
            p = p[:-3]
        if p.endswith("/") and p != "/":
            p = p.rstrip("/")
        parts = []
        i = 0
        while i < len(p):
            ch = p[i]
            if p.startswith("<other>", i):
                user = re.escape(self.user or "")
                parts.append(r"(?!(?:" + user + r"|Shared)(?:/|$))[^/]+")
                i += 7
                continue
            if ch == "*":
                if i + 1 < len(p) and p[i + 1] == "*":
                    parts.append(".*")
                    i += 2
                    continue
                parts.append("[^/]*")
                i += 1
                continue
            if ch == "?":
                parts.append("[^/]")
                i += 1
                continue
            parts.append(re.escape(ch))
            i += 1
        body = "".join(parts)
        if body == "":
            return re.compile(r"^/.*$", flags)
        try:
            return re.compile("^" + body + r"(/.*)?$", flags)
        except re.error:
            return None

    def _expand_pattern(self, pat):
        p = str(pat)
        home = self.home or ""
        if p.startswith("$HOME"):
            p = home + p[5:]
        elif p.startswith("~"):
            p = home + p[1:]
        p = p.replace("<current>", self.user).replace("<name>", self.user)
        return p

    def _build(self):
        self.path_rules = []
        self._cmd_cache = {}
        if self.defaults_error:
            self._add_path_rule("DEF-APP", "default", "BLOCK-ALL", "critical", self.defaults_error, "/**", 0)
            return
        for rid, why in SAFETY_RULES.items():
            files = self._app_files()
            for f in files:
                if str(f).startswith("/"):
                    self._add_path_rule(rid, "default", "BLOCK-ALL", "critical", why,
                                        posixpath.normpath(str(f)), _literal_len(str(f)))
        for ent in self.rules:
            rid = ent["id"]
            kind = ent["kind"]
            mode = ent["mode"]
            risk = ent["risk"]
            why = ent["why"]
            for pat in ent["match"]:
                if kind == "path":
                    exp = self._expand_pattern(pat)
                    self._add_path_rule(rid, "default", mode, risk, why, exp, _literal_len(exp))
                elif kind == "command" and _is_path_like_pattern(pat):
                    exp = self._expand_pattern(pat)
                    self._add_path_rule(rid, "default", mode, risk, why, exp, _literal_len(exp))

    def _app_files(self):
        root = self.guard.root
        out = [root / "config" / "computer-scope-defaults.json",
               root / "config" / "computer-scope-defaults-linux-macos.json",
               root / "config" / "computer-scope.json",
               root / "scripts" / "do_not_touch.py",
               root / "scripts" / "do_not_touch_posix.py",
               self.guard.log_path]
        return out

    def _load_owner(self):
        self.owner_rules = []
        self.owner_entries = {"drives": [], "folders": [], "paths": [], "pathPatterns": [],
                              "windows": [], "processes": [], "windowsBoth": []}
        self.owner_errors = []
        owner_path = self.guard.owner_path
        if not owner_path.is_file():
            return
        try:
            data = self.guard.json_load(owner_path)
        except Exception as exc:
            self.owner_errors.append(f"owner do-not-touch file could not be read ({type(exc).__name__}); all default rules still apply")
            return
        if not isinstance(data, dict):
            self.owner_errors.append("owner do-not-touch file must hold a JSON object; owner entries ignored and all default rules still apply")
            return
        for key in data:
            if key.startswith("_") or key in self.owner_entries:
                continue
            if key.lower() in ("allow", "allowed", "exceptions", "exception", "ignore", "safe"):
                self.owner_errors.append(f"owner entry '{key}' is not supported: there are no allow entries; default rules still apply")
            else:
                self.owner_errors.append(f"unknown owner entry '{key}' was ignored; default rules still apply")
        for key, label in (("drives", "OWNER-DRIVE"), ("folders", "OWNER-FOLDER"),
                           ("paths", "OWNER-PATH"), ("pathPatterns", "OWNER-PATTERN"),
                           ("windows", "OWNER-WINDOW"), ("processes", "OWNER-PROCESS")):
            raw = data.get(key)
            if raw is None:
                continue
            if not isinstance(raw, list):
                self.owner_errors.append(f"owner entry '{key}' must be a list; it was ignored and default rules still apply")
                continue
            for idx, item in enumerate(raw, 1):
                if not isinstance(item, str) or not item.strip():
                    self.owner_errors.append(f"owner entry '{key}' item {idx} is not non-empty text; it was ignored")
                    continue
                s = item.strip()
                if len(s) > 1000:
                    self.owner_errors.append(f"owner entry '{key}' item {idx} is too long; it was ignored")
                    continue
                rid = label + f"-{idx}"
                if key == "drives":
                    if not re.fullmatch(r"[A-Za-z]:\\?", s):
                        self.owner_errors.append(f"owner drive '{s}' is malformed (write a drive letter and a colon); it was ignored")
                        continue
                    self.owner_entries["drives"].append(s)
                elif key == "folders":
                    if any(ch in s for ch in "/\\:*?\"<>|"):
                        self.owner_errors.append(f"owner folder name '{s}' is malformed; it was ignored")
                        continue
                    name = s.casefold() if self.is_macos else s
                    self.owner_rules.append({"id": rid, "source": "owner", "reason":
                                             f"the owner added folder name {s} to the do-not-touch list",
                                             "kind": "posix_folder_name", "names": [name]})
                    self.owner_entries["folders"].append(s)
                elif key == "pathPatterns":
                    exp = self._expand_pattern(s)
                    if not exp.startswith("/"):
                        self.owner_errors.append(f"owner path pattern '{s}' must start with / or ~; it was ignored")
                        continue
                    self._add_path_rule(rid, "owner", "BLOCK-ALL", "high",
                                        f"the owner added pattern {s} to the do-not-touch list", exp, _literal_len(exp))
                    self.owner_entries["pathPatterns"].append(s)
                elif key == "paths":
                    if not (s.startswith("/") or s.startswith("~/")):
                        self.owner_errors.append(f"owner path '{s}' is malformed (write a full path such as /folder/file or ~/file); it was ignored")
                        continue
                    info = self.normalize_path(s)
                    if not info["ok"] or info.get("deny_rule") or not info["normalised"].startswith("/"):
                        self.owner_errors.append(f"owner path '{s}' is malformed (write a full path such as /folder/file or ~/file); it was ignored")
                        continue
                    norm = info["normalised"]
                    self._add_path_rule(rid, "owner", "BLOCK-ALL", "high",
                                        f"the owner added {s} to the do-not-touch list", norm, _literal_len(norm))
                    self.owner_entries["paths"].append(s)
                elif key == "windows":
                    self.owner_rules.append({"id": rid, "source": "owner", "reason":
                                             f"the owner added window title text '{s}' to the do-not-touch list",
                                             "kind": "window_title", "text": s.casefold()})
                    self.owner_entries["windows"].append(s)
                elif key == "processes":
                    self.owner_rules.append({"id": rid, "source": "owner", "reason":
                                             f"the owner added process '{s}' to the do-not-touch list",
                                             "kind": "window_process", "name": s.casefold()})
                    self.owner_entries["processes"].append(s)
        both = data.get("windowsBoth")
        if both is not None:
            if not isinstance(both, list):
                self.owner_errors.append("owner entry 'windowsBoth' must be a list; it was ignored")
            else:
                for idx, item in enumerate(both, 1):
                    if (not isinstance(item, dict) or not isinstance(item.get("title"), str)
                            or not item["title"].strip() or not isinstance(item.get("process"), str)
                            or not item["process"].strip()):
                        self.owner_errors.append(f"owner entry 'windowsBoth' item {idx} needs text in both title and process; it was ignored")
                        continue
                    self.owner_rules.append({"id": "OWNER-WINDOW-BOTH-" + str(idx), "source": "owner",
                                             "reason": "the owner added a window title and process pair to the do-not-touch list",
                                             "kind": "window_both", "title": item["title"].strip().casefold(),
                                             "process": item["process"].strip().casefold()})
                    self.owner_entries["windowsBoth"].append({"title": item["title"].strip(),
                                                              "process": item["process"].strip()})

    # ---------- path normalisation ----------
    def _var(self, name):
        if name == "HOME":
            return self.home or ""
        if name in ("USER", "LOGNAME"):
            return self.user
        key = name.lower()
        if key in self.env:
            return self.env[key]
        if name in os.environ and self.env.get("_use_os_env"):
            return os.environ[name]
        return None

    def normalize_path(self, raw, base_dir=None):
        info = {"ok": False, "requested": str(raw), "normalised": "", "raw_normalised": "",
                "resolved": "", "candidates": [], "deny_rule": "", "deny_reason": "", "error": ""}
        if not isinstance(raw, str) or not raw.strip():
            info["deny_rule"] = "DEF-EVASION"
            info["deny_reason"] = SAFETY_RULES["DEF-EVASION"]
            info["error"] = "path is empty"
            return info
        if "\x00" in raw:
            info["deny_rule"] = "DEF-EVASION"
            info["deny_reason"] = "the path holds a null byte"
            info["error"] = "null byte"
            return info
        s = raw.strip()
        while len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
            s = s[1:-1].strip()
        unresolved = {"flag": False}

        def repl(m):
            name = m.group(1) or m.group(2)
            val = self._var(name)
            if val is None:
                unresolved["flag"] = True
                return m.group(0)
            return val

        s = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)", repl, s)
        if unresolved["flag"]:
            info["normalised"] = s
            info["raw_normalised"] = s
            info["resolved"] = s
            info["deny_rule"] = "DEF-EVASION"
            info["deny_reason"] = "the path holds an environment variable that could not be expanded"
            info["error"] = "unresolved environment variable"
            return info
        if s == "~":
            if not self.home:
                info["deny_rule"] = "DEF-EVASION"
                info["deny_reason"] = "the current user's home folder is unknown"
                return info
            s = self.home
        elif s.startswith("~/"):
            if not self.home:
                info["deny_rule"] = "DEF-EVASION"
                info["deny_reason"] = "the current user's home folder is unknown"
                return info
            s = self.home + s[1:]
        elif s.startswith("~"):
            info["normalised"] = s
            info["raw_normalised"] = s
            info["resolved"] = s
            info["deny_rule"] = "DEF-EVASION"
            info["deny_reason"] = "only the current user's home (~) can be expanded"
            info["error"] = "other user home cannot be expanded"
            return info
        s = re.sub(r"/{2,}", "/", s)
        if not s.startswith("/"):
            base = str(base_dir) if base_dir is not None else self.cwd
            base = base.replace("\\", "/") if ":" in base[:3] else base
            if not base.startswith("/"):
                base = "/"
            s = re.sub(r"/{2,}", "/", base.rstrip("/") + "/" + s)
        try:
            norm = posixpath.normpath(s)
        except Exception:
            norm = s
        if norm.startswith("//"):
            norm = "/" + norm.lstrip("/")
        if not norm.startswith("/"):
            norm = "/" + norm
        info["raw_normalised"] = norm
        cands = self._path_candidates(norm)
        if cands is None:
            info["normalised"] = norm
            info["resolved"] = norm
            info["deny_rule"] = "DEF-EVASION"
            info["deny_reason"] = "a symbolic link in the path could not be resolved, so the guard fails closed"
            info["error"] = "unresolved link"
            return info
        info["normalised"] = norm
        info["resolved"] = cands[-1] if len(cands) > 1 else norm
        info["candidates"] = cands
        info["ok"] = True
        return info

    def _path_candidates(self, norm):
        out = []

        def add(x):
            if x and x not in out:
                out.append(x)

        add(norm)
        aliases = MACOS_ALIASES if self.is_macos else LINUX_ALIASES
        for p in list(out):
            for src, dst in aliases.items():
                if p == src or p.startswith(src + "/"):
                    add(dst + p[len(src):])
                if p == dst or p.startswith(dst + "/"):
                    add(src + p[len(dst):])
        if self.is_macos:
            data_pref = "/System/Volumes/Data"
            for p in list(out):
                if p == data_pref:
                    add("/")
                elif p.startswith(data_pref + "/"):
                    add(p[len(data_pref):] or "/")
        if os.name != "nt":
            for p in list(out):
                try:
                    real = self._resolve_posix_links(p)
                except Exception:
                    return None
                if real is None and getattr(self, "_last_link_error", False):
                    return None
                if real:
                    add(real)
        return out

    def _resolve_posix_links(self, p):
        """Resolve the full path and every containing directory link chain.

        Returns the resolved path when a symlink is present, else "".
        Returns None and sets _last_link_error when a link exists but cannot
        be resolved (broken or looping), so the caller fails closed.
        """
        self._last_link_error = False
        try:
            comps = [c for c in str(p).split("/") if c]
            prefix = ""
            saw_link = False
            for comp in comps:
                prefix = prefix + "/" + comp
                try:
                    is_link = os.path.islink(prefix)
                except Exception:
                    self._last_link_error = True
                    return None
                if not is_link:
                    continue
                saw_link = True
                try:
                    if not os.path.exists(prefix):
                        self._last_link_error = True
                        return None
                    real = os.path.realpath(prefix)
                except Exception:
                    self._last_link_error = True
                    return None
                if not real:
                    self._last_link_error = True
                    return None
                prefix = real.rstrip("/") or "/"
            if not saw_link:
                return ""
            try:
                resolved = os.path.realpath(p)
            except Exception:
                self._last_link_error = True
                return None
            if not resolved:
                self._last_link_error = True
                return None
            return resolved
        except Exception:
            self._last_link_error = True
            return None

    # ---------- path matching ----------
    def _match_path_candidates(self, candidates):
        hits = []
        for pr in self.path_rules:
            rx = pr["regex"]
            for cand in candidates:
                try:
                    if rx.match(cand):
                        hits.append(pr)
                        break
                except Exception:
                    continue
        for r in self.owner_rules:
            if r.get("kind") == "posix_folder_name":
                names = r.get("names") or []
                for cand in candidates:
                    segs = [s.casefold() if self.is_macos else s for s in cand.split("/") if s]
                    if any(n in segs for n in names):
                        hits.append({"rid": r["id"], "source": "owner", "mode": "BLOCK-ALL",
                                     "risk": "high", "why": r.get("reason") or "owner entry",
                                     "pattern": r["id"], "spec": 1})
                        break
        hits.extend(self._inode_hits(candidates))
        return hits

    def _inode_hits(self, candidates):
        if os.name == "nt":
            return []
        hits = []
        try:
            inodes = {}
            for c in candidates:
                try:
                    st = os.stat(c)
                    inodes[(st.st_dev, st.st_ino)] = c
                except Exception:
                    pass
            if not inodes:
                return []
            for pr in self.path_rules:
                pat = pr["pattern"]
                lit = re.split(r"[*?]", pat)[0].rstrip("/")
                if not lit or lit == "/":
                    continue
                try:
                    st = os.stat(lit)
                except Exception:
                    continue
                if (st.st_dev, st.st_ino) in inodes:
                    hits.append(pr)
        except Exception:
            return []
        return hits

    def _pick_best(self, hits):
        if not hits:
            return None, []
        ordered = sorted(hits, key=lambda h: (MODE_RANK.get(h.get("mode"), 0),
                                               int(h.get("spec") or 0),
                                               1 if h.get("source") == "default" else 0),
                         reverse=True)
        ids = []
        for h in ordered:
            rid = h.get("rid")
            if rid and rid not in ids:
                ids.append(rid)
        return ordered[0], ids

    def _message(self, hit, target, resolved, kind="path"):
        rid = hit.get("rid", "")
        mode = hit.get("mode") or "BLOCK-ALL"
        risk = hit.get("risk") or "high"
        why = hit.get("why") or ""
        if why and not why.endswith("."):
            why += "."
        shown = target or resolved or ""
        tail = f" Resolved path: {resolved or shown}." if kind == "path" else ""
        if mode == "WARN":
            return (f"Needs your confirmation by Do-Not-Touch rule {rid} (risk {risk}, {mode}): {shown} is protected. "
                    f"{why} Say yes to this exact action to continue; a general yes does not count.{tail}")
        if kind == "command":
            return (f"Blocked by Do-Not-Touch rule {rid} (risk {risk}, {mode}): the command {shown} is not allowed. "
                    f"{why} The command was not started.")
        return (f"Blocked by Do-Not-Touch rule {rid} (risk {risk}, {mode}): {shown} is protected. "
                f"{why} The action was not started.{tail}")

    def default_rules(self):
        rows = []
        if self.defaults_error:
            return [{"id": "DEF-APP", "category": "Path safety rules", "reason": self.defaults_error,
                     "targets": [], "source": "default", "immutable": True, "risk": "critical",
                     "mode": "BLOCK-ALL", "os": self.os_name}]
        kind_names = {"path": "Path rules", "command": "Command rules",
                      "process": "Process rules", "hotkey": "Hotkey rules"}
        for ent in self.rules:
            scope = "Linux and macOS shared" if ent["os"] == "both" else ("macOS" if ent["os"] == "macos" else "Linux")
            rows.append({"id": ent["id"], "category": f"{scope} — {kind_names.get(ent['kind'], 'Rules')}",
                         "reason": ent["why"], "targets": [str(m) for m in ent["match"]][:8],
                         "source": "default", "immutable": True, "risk": ent["risk"],
                         "mode": ent["mode"], "os": ent["os"]})
        for rid, why in SAFETY_RULES.items():
            scope = "Shared" if self.unsupported else ("macOS" if self.is_macos else "Linux")
            rows.append({"id": rid, "category": f"{scope} — Path safety rules", "reason": why,
                         "targets": [], "source": "default", "immutable": True,
                         "risk": "critical", "mode": "BLOCK-ALL", "os": self.os_name})
        return rows

    def owner_state(self):
        return {"entries": {k: list(v) for k, v in self.owner_entries.items()},
                "rules": [{"id": r.get("id"), "source": "owner", "reason": r.get("reason"),
                           "kind": r.get("kind")} for r in self.owner_rules],
                "errors": list(self.owner_errors)}

    # ---------- check_path ----------
    def check_path(self, path, action="access file", feature="Coding", log=True,
                   base_dir=None, requested_text=None):
        requested = requested_text if requested_text is not None else str(path)
        if self.defaults_error:
            why = self.defaults_error
            msg = (f"Blocked by Do-Not-Touch rule DEF-APP (risk critical, BLOCK-ALL): {why}. "
                   f"The action was not started. Resolved path: {path}.")
            dec = self.guard.make_decision(True, "DEF-APP", ["DEF-APP"], "default", why, msg,
                                           requested, str(path), str(path), action, feature,
                                           mode="BLOCK-ALL", risk="critical")
            if log:
                self.guard.log_refusal(dec)
            return dec
        info = self.normalize_path(path, base_dir=base_dir)
        if info.get("deny_rule"):
            rid = info["deny_rule"]
            why = info.get("deny_reason") or SAFETY_RULES.get(rid, "the path is not safe to use.")
            hit = {"rid": rid, "mode": "BLOCK-ALL", "risk": "critical", "why": why}
            msg = self._message(hit, info.get("raw_normalised") or requested, info.get("resolved") or requested)
            dec = self.guard.make_decision(True, rid, [rid], "default", why, msg, requested,
                                           info.get("raw_normalised") or "", info.get("resolved") or "",
                                           action, feature, mode="BLOCK-ALL", risk="critical")
            if log:
                self.guard.log_refusal(dec)
            return dec
        hits = self._match_path_candidates(info["candidates"])
        if not hits:
            if self.unsupported:
                why = ("the operating system is not Windows, Linux or macOS; the guard loaded the "
                       "shared strict rules and fails closed on anything unresolved")
                msg = (f"Blocked by Do-Not-Touch rule DEF-APP (risk critical, BLOCK-ALL): {why}. "
                       f"The action was not started. Resolved path: {info['resolved'] or info['normalised']}.")
                dec = self.guard.make_decision(True, "DEF-APP", ["DEF-APP"], "default", why, msg,
                                               requested, info["normalised"], info["resolved"], action,
                                               feature, mode="BLOCK-ALL", risk="critical")
                if log:
                    self.guard.log_refusal(dec)
                return dec
            return self.guard.make_decision(False, "", [], "", "", "", requested,
                                            info["normalised"], info["resolved"], action, feature)
        best, ids = self._pick_best(hits)
        msg = self._message(best, info["normalised"], info["resolved"])
        dec = self.guard.make_decision(True, best["rid"], ids, best.get("source") or "default",
                                       best.get("why") or "", msg, requested, info["normalised"],
                                       info["resolved"], action, feature,
                                       mode=best.get("mode") or "BLOCK-ALL", risk=best.get("risk") or "high")
        if log:
            self.guard.log_refusal(dec)
        return dec

    # ---------- command parsing ----------
    def _tokenize(self, text):
        tokens = []
        subs = []
        i, n, cur, in_word = 0, len(text), [], False

        def flush():
            nonlocal cur, in_word
            if in_word:
                tokens.append(("w", "".join(cur)))
                cur = []
                in_word = False

        while i < n:
            ch = text[i]
            if ch in " \t\r":
                flush(); i += 1; continue
            if ch == "\n":
                flush(); tokens.append(("op", ";")); i += 1; continue
            if ch == "#" and not in_word:
                while i < n and text[i] != "\n":
                    i += 1
                continue
            if ch == "'":
                in_word = True; j = i + 1
                while j < n and text[j] != "'":
                    cur.append(text[j]); j += 1
                i = j + 1; continue
            if ch == '"':
                in_word = True; j = i + 1
                while j < n and text[j] != '"':
                    if text[j] == "\\" and j + 1 < n and text[j + 1] in '"\\$`':
                        cur.append(text[j + 1]); j += 2; continue
                    cur.append(text[j]); j += 1
                i = j + 1; continue
            if ch == "\\" and i + 1 < n:
                in_word = True; cur.append(text[i + 1]); i += 2; continue
            if ch in "$<>" and i + 1 < n and text[i + 1] == "(":
                depth, j, inner = 1, i + 2, []
                while j < n and depth:
                    c2 = text[j]
                    if c2 == "(":
                        depth += 1
                    elif c2 == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    inner.append(c2); j += 1
                inner_s = "".join(inner)
                subs.append(inner_s)
                in_word = True; cur.append(ch + "(" + inner_s + ")"); i = j + 1; continue
            if ch == "`":
                j, inner = i + 1, []
                while j < n and text[j] != "`":
                    inner.append(text[j]); j += 1
                inner_s = "".join(inner)
                subs.append(inner_s)
                in_word = True; cur.append("`" + inner_s + "`"); i = j + 1; continue
            if ch in "|&;":
                flush()
                if i + 1 < n and text[i:i + 2] in ("||", "&&"):
                    tokens.append(("op", text[i:i + 2])); i += 2
                else:
                    tokens.append(("op", ch)); i += 1
                continue
            if ch in "()":
                flush(); tokens.append(("op", ch)); i += 1; continue
            in_word = True; cur.append(ch); i += 1
        flush()
        return tokens, subs

    def _exe_name(self, token):
        t = str(token or "").strip().strip('"').lstrip("\\")
        base = t.rsplit("/", 1)[-1]
        for ext in (".exe", ".com"):
            if base.lower().endswith(ext):
                base = base[:-len(ext)]
        return base

    def _expand_tokens(self, toks):
        out = []
        for t in toks:
            if t in OPS:
                out.append(t); continue
            s = t

            def repl(m):
                name = m.group(1) or m.group(2)
                val = self._var(name)
                return val if val is not None else ""

            s = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)", repl, s)
            if s == "~" and self.home:
                s = self.home
            elif s.startswith("~/") and self.home:
                s = self.home + s[1:]
            if s == "":
                continue
            out.append(s)
        return out

    def _skip_opts(self, toks, start, name):
        """Skip wrapper options starting at index; return next command index."""
        value_opts = WRAPPER_VALUE_OPTS.get(name, ())
        i = start
        while i < len(toks):
            t = toks[i]
            if t == "--":
                i += 1; break
            if t in value_opts:
                i += 2; continue
            if any(t.startswith(v + "=") for v in value_opts):
                i += 1; continue
            if t.startswith("-") and t != "-":
                i += 1; continue
            break
        return i

    def _code_tokens(self, code):
        words = re.findall(r"(?:~|/)[^\s'\"();,]+|[A-Za-z_][A-Za-z0-9_]*", code)
        return words

    def _iter_commands(self, toks, depth=0):
        if depth > 8 or not toks:
            return
        toks = list(toks)
        while toks:
            t0 = toks[0]
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t0):
                toks = toks[1:]; continue
            name = self._exe_name(t0)
            if name in ("sudo", "doas"):
                i = self._skip_opts(toks, 1, name)
                toks = toks[i:]; continue
            if name == "su":
                i = 1
                while i < len(toks):
                    if toks[i] in ("-c", "--command") and i + 1 < len(toks):
                        script = toks[i + 1]
                        for inner in self._parse_forms(script, depth + 1)[0]:
                            yield inner
                        return
                    i += 1
                return
            if name == "env":
                i = self._skip_opts(toks, 1, name)
                while i < len(toks) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[i]):
                    i += 1
                toks = toks[i:]; continue
            if name == "timeout":
                i = self._skip_opts(toks, 1, name)
                if i < len(toks):
                    i += 1  # duration
                toks = toks[i:]; continue
            if name == "xargs":
                i = self._skip_opts(toks, 1, name)
                toks = toks[i:] or ["echo"]; continue
            if name in WRAPPER_STRIP:
                i = self._skip_opts(toks, 1, name)
                toks = toks[i:]; continue
            if name == "busybox":
                toks = toks[1:]; continue
            break
        if not toks:
            return
        name = self._exe_name(toks[0])
        rest = toks[1:]
        if name in SHELLS or name in ("powershell", "pwsh"):
            if "-c" in rest:
                idx = rest.index("-c")
                if idx + 1 < len(rest):
                    for inner in self._parse_forms(rest[idx + 1], depth + 1)[0]:
                        yield inner
                    return
            yield toks
            return
        if name == "eval":
            script = " ".join(rest)
            for inner in self._parse_forms(script, depth + 1)[0]:
                yield inner
            yield toks
            return
        if name.startswith("python"):
            if "-c" in rest:
                idx = rest.index("-c")
                if idx + 1 < len(rest):
                    pseudo = self._code_tokens(rest[idx + 1])
                    if pseudo:
                        yield pseudo
            yield toks
            return
        if name == "perl":
            if "-e" in rest:
                idx = rest.index("-e")
                if idx + 1 < len(rest):
                    pseudo = self._code_tokens(rest[idx + 1])
                    if pseudo:
                        yield pseudo
            yield toks
            return
        if name == "osascript":
            for i, a in enumerate(rest):
                if a == "-e" and i + 1 < len(rest):
                    pseudo = self._code_tokens(rest[i + 1])
                    if pseudo:
                        yield pseudo
            yield toks
            return
        if name == "find":
            yield toks
            i = 0
            while i < len(rest):
                if rest[i] in ("-exec", "-execdir", "-ok", "-okdir"):
                    j = i + 1
                    inner = []
                    while j < len(rest) and rest[j] not in (";", "+", "\\;"):
                        inner.append(rest[j]); j += 1
                    if inner:
                        for c in self._iter_commands(inner, depth + 1):
                            yield c
                    i = j + 1
                else:
                    i += 1
            return
        yield toks

    def _parse_forms(self, text, depth=0):
        """Return (forms, stages) for one command string."""
        if depth > 8:
            return [], []
        tokens, subs = self._tokenize(text)
        pipelines, current_pipe, cur_stage = [], [], []
        flat = []
        for typ, val in tokens:
            if typ == "w":
                cur_stage.append(val)
                flat.append(val)
            else:
                flat.append(val)
                if cur_stage:
                    current_pipe.append(cur_stage); cur_stage = []
                if val == "|":
                    continue
                if current_pipe:
                    pipelines.append(current_pipe); current_pipe = []
        if cur_stage:
            current_pipe.append(cur_stage)
        if current_pipe:
            pipelines.append(current_pipe)
        forms, stages = [], []
        if flat:
            forms.append(flat)
            forms.append(self._expand_tokens(flat))
        for pipe in pipelines:
            pipe_heads = []
            for st in pipe:
                raw_st = list(st)
                forms.append(raw_st)
                exp = self._expand_tokens(st)
                forms.append(exp)
                heads = list(self._iter_commands(exp, depth))
                if heads:
                    pipe_heads.append(heads[0])
                for cmd in heads:
                    forms.append(cmd)
                    forms.append(self._first_basename(cmd))
                    stages.append(cmd)
                stages.append(exp)
            if len(pipe_heads) > 1:
                combined = []
                for i, h in enumerate(pipe_heads):
                    if i:
                        combined.append("|")
                    combined.extend(h)
                forms.append(combined)
                forms.append(self._first_basename(combined))
        for sub in subs:
            f2, s2 = self._parse_forms(sub, depth + 1)
            forms.extend(f2)
            stages.extend(s2)
        return forms, stages

    def _first_basename(self, toks):
        if not toks:
            return []
        out = list(toks)
        out[0] = self._exe_name(out[0])
        return out

    # ---------- command pattern matching ----------
    def _pattern_tokens(self, pattern):
        tokens, _subs = self._tokenize(str(pattern))
        out = []
        for typ, val in tokens:
            if typ == "w":
                out.append(self._expand_pattern(val))
            else:
                out.append(val)
        return out

    def _tok_match(self, pt, ct):
        if pt == "-":
            return ct.startswith("-")
        if pt.endswith("=") and "*" not in pt and "?" not in pt:
            ci = self.is_macos
            return ct.lower().startswith(pt.lower()) if ci else ct.startswith(pt)
        if pt.startswith("--") and "*" not in pt and "?" not in pt:
            return ct.startswith(pt)
        rx = []
        i = 0
        while i < len(pt):
            ch = pt[i]
            if ch == "*":
                if i + 1 < len(pt) and pt[i + 1] == "*":
                    rx.append(".*"); i += 2; continue
                rx.append("[^/]*"); i += 1; continue
            if ch == "?":
                rx.append("[^/]"); i += 1; continue
            rx.append(re.escape(ch)); i += 1
        flags = re.I if self.is_macos and ("/" in pt or pt.startswith("~") or "=" in pt) else 0
        try:
            return re.fullmatch("".join(rx), ct, flags) is not None
        except re.error:
            return False

    def _tokens_match(self, pats, toks):
        n, m = len(pats), len(toks)

        def rec(pi, ti):
            if pi == n:
                return True
            pt = pats[pi]
            if pt == "**":
                if pi == n - 1:
                    return True
                for k in range(ti, m + 1):
                    if rec(pi + 1, k):
                        return True
                return False
            if ti >= m:
                return False
            if self._tok_match(pt, toks[ti]):
                return rec(pi + 1, ti + 1)
            return False

        return rec(0, 0)

    def _split_words(self, form):
        out = []
        for t in form:
            if t in OPS or " " not in t:
                out.append(t)
            else:
                out.extend(w.strip('"\'') for w in t.split() if w.strip('"\''))
        return out

    def _tokens_match_seq(self, pats, toks):
        """First token anchors to the command; later tokens appear in order."""
        if not pats or not toks:
            return False
        if any(p in OPS or p == "**" for p in pats):
            return False
        if not self._tok_match(pats[0], toks[0]):
            return False
        ti = 1
        for pt in pats[1:]:
            found = False
            while ti < len(toks):
                if self._tok_match(pt, toks[ti]):
                    ti += 1
                    found = True
                    break
                ti += 1
            if not found:
                return False
        return True

    def _pattern_matches(self, pattern, forms):
        pats = self._pattern_tokens(pattern)
        if not pats:
            return False
        expanded = []
        for form in forms:
            if not form:
                continue
            expanded.append(form)
            if any((" " in t and t not in OPS) for t in form):
                expanded.append(self._split_words(form))
        for form in expanded:
            if self._tokens_match(pats, form):
                return True
        for form in expanded:
            if self._tokens_match_seq(pats, form):
                return True
        return False

    # ---------- stateful shell analysis (pass 110e) ----------
    def _expand_vars_known(self, s, env):
        def repl(m):
            name = m.group(1) or m.group(2)
            if name in env:
                return env[name]
            val = self._var(name)
            if val is not None:
                return val
            return m.group(0)
        return re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)", repl, str(s))

    def _expand_tilde_token(self, s):
        if s == "~" and self.home:
            return self.home
        if s.startswith("~/") and self.home:
            return self.home + s[1:]
        return s

    def _safety_hit(self, rid, why):
        return {"rid": rid, "source": "default", "mode": "BLOCK-ALL", "risk": "critical",
                "why": why, "pattern": rid, "spec": 0}

    def _rule_hit(self, rid):
        ent = self.reasons.get(rid) or {}
        return {"rid": rid, "source": "default", "mode": ent.get("mode") or "BLOCK-ALL",
                "risk": ent.get("risk") or "critical",
                "why": ent.get("why") or "the rule blocks this command.",
                "pattern": rid, "spec": 0}

    def _glob_protected_hit(self, pattern):
        parts = []
        i = 0
        while i < len(pattern):
            ch = pattern[i]
            if ch == "*":
                if i + 1 < len(pattern) and pattern[i + 1] == "*":
                    parts.append(".*"); i += 2; continue
                parts.append("[^/]*"); i += 1; continue
            if ch == "?":
                parts.append("[^/]"); i += 1; continue
            if ch == "[":
                j = pattern.find("]", i + 1)
                if j > i + 1:
                    inner = pattern[i + 1:j]
                    if inner.startswith("!"):
                        inner = "^" + inner[1:]
                    parts.append("[" + inner + "]"); i = j + 1; continue
                parts.append(r"\["); i += 1; continue
            parts.append(re.escape(ch)); i += 1
        flags = re.I if self.is_macos else 0
        try:
            rx = re.compile("^" + "".join(parts) + "$", flags)
        except re.error:
            return None
        for pr in self.path_rules:
            pat = pr.get("pattern") or ""
            lit = re.split(r"[*?]", pat)[0].rstrip("/")
            if not lit or lit == "/":
                continue
            if rx.match(lit) or rx.match(lit + "/__probe__"):
                hit = dict(pr)
                hit["target"] = pattern
                hit["resolved"] = pattern
                return hit
        return None

    def _brace_items(self, body, limit=256):
        parts, depth, cur = [], 0, []
        for ch in body:
            if ch == "{":
                depth += 1; cur.append(ch)
            elif ch == "}":
                depth -= 1; cur.append(ch)
            elif ch == "," and depth == 0:
                parts.append("".join(cur)); cur = []
            else:
                cur.append(ch)
        if parts:
            parts.append("".join(cur))
            if len(parts) > limit:
                return None
            return parts
        m = re.fullmatch(r"(-?\d+)\.\.(-?\d+)(?:\.\.(-?\d+))?", body)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            step = int(m.group(3)) if m.group(3) else 1
            if step == 0:
                return None
            vals = list(range(a, b + 1, abs(step))) if a <= b else list(range(a, b - 1, -abs(step)))
            if len(vals) > limit:
                return None
            return [str(v) for v in vals]
        m = re.fullmatch(r"([A-Za-z])\.\.([A-Za-z])(?:\.\.(-?\d+))?", body)
        if m:
            a, b = ord(m.group(1)), ord(m.group(2))
            step = int(m.group(3)) if m.group(3) else 1
            if step == 0:
                return None
            vals = list(range(a, b + 1, abs(step))) if a <= b else list(range(a, b - 1, -abs(step)))
            if len(vals) > limit:
                return None
            return [chr(v) for v in vals]
        return None

    def _expand_braces(self, text, limit=256):
        """Expand shell brace lists and ranges. Return None if too many results."""
        s = str(text or "")
        if "{" not in s:
            return [s]

        def rec(cur, budget):
            i, n = 0, len(cur)
            while i < n:
                if cur[i] == "{":
                    depth, j = 0, i
                    while j < n:
                        if cur[j] == "{":
                            depth += 1
                        elif cur[j] == "}":
                            depth -= 1
                            if depth == 0:
                                break
                        j += 1
                    if j < n:
                        items = self._brace_items(cur[i + 1:j], limit)
                        if items is not None:
                            out = []
                            for it in items:
                                sub = rec(cur[:i] + it + cur[j + 1:], budget - len(out))
                                if sub is None:
                                    return None
                                out.extend(sub)
                                if len(out) > budget:
                                    return None
                            return out
                i += 1
            return [cur]

        return rec(s, limit)

    def _rm_hits(self, toks, cwd, env):
        hits = []
        flags = []
        operands = []
        end_opts = False
        for t in toks[1:]:
            if not end_opts and t == "--":
                end_opts = True
                continue
            if not end_opts and t.startswith("-") and t != "-":
                flags.append(t)
            else:
                operands.append(t)
        recursive = False
        force = False
        for f in flags:
            low = f.lower()
            if low == "--recursive":
                recursive = True
            elif low == "--force":
                force = True
            elif not low.startswith("--"):
                letters = low[1:]
                if "r" in letters:
                    recursive = True
                if "f" in letters:
                    force = True
        destructive = recursive or force
        if not operands:
            return hits
        expanded_ops = []
        for op in operands:
            brace_list = self._expand_braces(op)
            if brace_list is None:
                hits.append(self._safety_hit(
                    "DEF-EVASION",
                    "the delete target has too many brace expansions to check safely"))
                continue
            expanded_ops.extend(brace_list)
        for op in expanded_ops:
            s = self._expand_tilde_token(self._expand_vars_known(op, env))
            if s.startswith("~") and not s.startswith("~/") and s != "~":
                hits.append(self._safety_hit(
                    "DEF-EVASION", "the delete target names another user's home (~user), which cannot be checked safely"))
                continue
            if "$" in s:
                hits.append(self._safety_hit(
                    "DEF-EVASION",
                    "the delete target uses a variable the guard could not resolve, so it fails closed"))
                continue
            if s.startswith("//"):
                s = "/" + s.lstrip("/")
            abs_s = s if s.startswith("/") else posixpath.join(cwd, s)
            try:
                norm = posixpath.normpath(abs_s)
            except Exception:
                norm = abs_s
            if norm.startswith("//"):
                norm = "/" + norm.lstrip("/")
            has_glob = any(ch in norm for ch in "*?[")
            if not has_glob:
                info = self.normalize_path(norm)
                if info.get("deny_rule"):
                    hits.append(self._safety_hit(
                        info["deny_rule"],
                        info.get("deny_reason") or "the delete target could not be checked safely"))
                    continue
                plain = info["normalised"]
                if plain == "/":
                    hits.append(self._rule_hit("SHR-02"))
                    continue
                if destructive and plain.count("/") == 1 and plain != "/":
                    hits.append(self._rule_hit("SHR-02"))
                    continue
                if destructive and self.home and plain == posixpath.normpath(self.home):
                    hits.append(self._rule_hit("SHR-02"))
                    continue
                for pr in self._match_path_candidates(info["candidates"]):
                    hit = dict(pr)
                    hit["target"] = plain
                    hit["resolved"] = info.get("resolved") or plain
                    hits.append(hit)
            else:
                segs = [p for p in norm.split("/") if p]
                if destructive and segs and any(ch in segs[0] for ch in "*?["):
                    hits.append(self._rule_hit("SHR-02"))
                    continue
                home_root = posixpath.normpath(self.home) if self.home else ""
                glob_dir = posixpath.dirname(norm)
                if destructive and (glob_dir in ("/Users", "/home")
                                    or (home_root and glob_dir == home_root)
                                    or re.match(r"^/(?:Users|home)/\*(?:/|$)", norm)):
                    hits.append(self._rule_hit("SHR-02"))
                    continue
                m = self._glob_protected_hit(norm)
                if m:
                    hits.append(m)
                    continue
                if destructive:
                    pos_list = [i for i in (norm.find("*"), norm.find("?"), norm.find("[")) if i >= 0]
                    pos = min(pos_list) if pos_list else len(norm)
                    pre = norm[:pos]
                    pre_dir = pre.rsplit("/", 1)[0] if "/" in pre else ""
                    if pre_dir and pre_dir not in ("", "/", "~"):
                        try:
                            pinfo = self.normalize_path(pre_dir)
                        except Exception:
                            pinfo = {}
                        if pinfo.get("ok") and not pinfo.get("deny_rule"):
                            for pr in self._match_path_candidates(pinfo["candidates"]):
                                hit = dict(pr)
                                hit["target"] = norm
                                hit["resolved"] = norm
                                hits.append(hit)
        return hits

    def _read_script_text(self, raw_path, base_dir=None):
        info = self.normalize_path(raw_path, base_dir=base_dir)
        if not info.get("ok") or info.get("deny_rule"):
            return None, info
        norm = info.get("normalised") or ""
        if not norm or not norm.startswith("/"):
            return None, info
        try:
            if not os.path.isfile(norm):
                return None, info
            if os.path.getsize(norm) > 1024 * 1024:
                return None, info
            with open(norm, "r", encoding="utf-8", errors="replace") as f:
                return f.read(), info
        except Exception:
            return None, info

    def _script_hits(self, raw_path, cwd, env, depth):
        path = self._expand_tilde_token(self._expand_vars_known(str(raw_path or ""), env))
        if not path:
            return [self._safety_hit(
                "DEF-EVASION",
                "the command runs or sources a script file the guard cannot read safely")]
        base = cwd if not path.startswith("/") else None
        text, info = self._read_script_text(path, base_dir=base)
        if text is None:
            return [self._safety_hit(
                "DEF-EVASION",
                "the command runs or sources a script file the guard cannot read safely")]
        if depth >= 6:
            return [self._safety_hit("DEF-EVASION", "nested script depth limit reached")]
        norm = info.get("normalised") or path
        if norm in self._script_stack:
            return [self._safety_hit(
                "DEF-EVASION", "a recursive script call cannot be checked safely")]
        self._script_stack.add(norm)
        try:
            return self._command_hits(text, depth=depth + 1)
        finally:
            self._script_stack.discard(norm)

    def _shell_script_arg(self, args):
        i = 0
        while i < len(args):
            t = args[i]
            if t in ("-o", "-O", "+o", "+O", "--rcfile", "--init-file"):
                i += 2; continue
            if t in ("-c", "--command"):
                return None
            if t.startswith("-") or t.startswith("+"):
                i += 1; continue
            return t
        return None

    def _interpreter_script_arg(self, name, args):
        if name.startswith("python"):
            if any(t == "-c" or (t.startswith("-c") and len(t) > 2) for t in args):
                return None
            if "-m" in args:
                return None
            skip = False
            for t in args:
                if skip:
                    skip = False; continue
                if t in ("-W", "-X", "-Q", "--check-hash-based-pycs"):
                    skip = True; continue
                if t.startswith("-"):
                    continue
                return t
            return None
        if name == "perl":
            if any(t in ("-e", "-E") or (t.startswith("-e") and len(t) > 2)
                   or (t.startswith("-E") and len(t) > 2) for t in args):
                return None
            for t in args:
                if t.startswith("-"):
                    continue
                return t
            return None
        if name in ("node", "nodejs"):
            if any(t in ("-e", "--eval", "-p", "--print") for t in args):
                return None
            skip = False
            for t in args:
                if skip:
                    skip = False; continue
                if t in ("-r", "--require", "--loader", "--import"):
                    skip = True; continue
                if t.startswith("-"):
                    continue
                return t
            return None
        return None

    def _runner_script_hits(self, toks, cwd, env, depth, before_op=""):
        if not toks:
            return []
        head_raw = str(toks[0])
        name = self._exe_name(head_raw)
        args = toks[1:]
        hits = []
        if name in SHELLS or name in ("powershell", "pwsh"):
            if head_raw.startswith("-") or head_raw.startswith("+"):
                return hits
            script = self._shell_script_arg(args)
            if script:
                hits.extend(self._script_hits(script, cwd, env, depth))
            elif before_op == "|":
                hits.append(self._safety_hit(
                    "DEF-EVASION",
                    "the command pipes text into a shell that the guard cannot inspect safely"))
            return hits
        if name in ("source", "."):
            src = None
            for t in args:
                if t.startswith("-"):
                    continue
                src = t; break
            if src:
                hits.extend(self._script_hits(src, cwd, env, depth))
            return hits
        script = self._interpreter_script_arg(name, args)
        if script:
            hits.extend(self._script_hits(script, cwd, env, depth))
            return hits
        base = name.rsplit("/", 1)[-1].lower()
        if base.endswith((".sh", ".bash", ".zsh", ".ksh", ".dash", ".command",
                          ".py", ".pl", ".pm", ".rb", ".js", ".mjs", ".cjs", ".php", ".lua")):
            hits.extend(self._script_hits(head_raw, cwd, env, depth))
        return hits

    def _stateful_analysis(self, text, depth=0):
        forms, stages, hits = [], [], []
        if depth > 6:
            return forms, stages, hits
        tokens, subs = self._tokenize(text)
        seq = []
        cur = []
        prev_op = ""
        for typ, val in tokens:
            if typ == "w":
                cur.append(val)
            else:
                if cur:
                    seq.append((cur, prev_op))
                    cur = []
                prev_op = "|" if val == "|" else ("" if val in ("(", ")") else val)
        if cur:
            seq.append((cur, prev_op))
        cwd = self.cwd
        env = {}
        for cmd, before_op in seq:
            i = 0
            while i < len(cmd) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", cmd[i]):
                name, val = cmd[i].split("=", 1)
                env[name] = self._expand_vars_known(self._expand_tilde_token(val), env)
                i += 1
            if i >= len(cmd):
                continue
            exp = [self._expand_tilde_token(self._expand_vars_known(t, env)) for t in cmd[i:]]
            head = self._exe_name(exp[0])
            if head in ("export", "local", "declare", "typeset"):
                for t in exp[1:]:
                    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
                        name, val = t.split("=", 1)
                        env[name] = val
                    elif re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", t) and t not in env:
                        env[t] = ""
                continue
            if head == "cd":
                if len(exp) > 1 and exp[1] != "-" and not exp[1].startswith("-"):
                    target = exp[1]
                else:
                    target = self.home or "/"
                if not target.startswith("/"):
                    target = posixpath.join(cwd, target)
                try:
                    cwd = posixpath.normpath(target)
                except Exception:
                    cwd = target
                if cwd.startswith("//"):
                    cwd = "/" + cwd.lstrip("/")
                continue
            if head in SHELLS and "-c" in exp:
                idx = exp.index("-c")
                if idx + 1 < len(exp):
                    sf, ss, sh = self._stateful_analysis(exp[idx + 1], depth + 1)
                    forms.extend(sf); stages.extend(ss); hits.extend(sh)
                    continue
            hits.extend(self._runner_script_hits(exp, cwd, env, depth, before_op))
            inners = list(self._iter_commands(exp))
            if not inners:
                inners = [exp]
            base = cwd
            for j in range(1, len(exp) - 1):
                if exp[j] in ("-C", "--directory"):
                    d = self._expand_tilde_token(self._expand_vars_known(exp[j + 1], env))
                    if not d.startswith("/"):
                        d = posixpath.join(cwd, d)
                    try:
                        base = posixpath.normpath(d)
                    except Exception:
                        base = d
                    break
                if exp[j].startswith("--directory="):
                    d = self._expand_tilde_token(self._expand_vars_known(exp[j].split("=", 1)[1], env))
                    if not d.startswith("/"):
                        d = posixpath.join(cwd, d)
                    try:
                        base = posixpath.normpath(d)
                    except Exception:
                        base = d
                    break
            hidden_abs = []
            for t in (inners[0][1:] if inners else []):
                if t.startswith("-"):
                    continue
                if len(t) > 1 and t.startswith(".") and "/" not in t and t not in (".", ".."):
                    p = t if base == "/" else base.rstrip("/") + "/" + t
                    try:
                        p = posixpath.normpath(p)
                    except Exception:
                        pass
                    hidden_abs.append(p)
            for inner in inners:
                forms.append(inner)
                stages.append(inner)
                if hidden_abs:
                    stages.append(list(inner) + hidden_abs)
                if inner and inner != exp:
                    hits.extend(self._runner_script_hits(inner, cwd, env, depth, before_op))
                if inner and self._exe_name(inner[0]) == "rm":
                    hits.extend(self._rm_hits(inner, cwd, env))
                elif inner:
                    hits.extend(self._tree_tool_hits(inner, cwd, env))
        for sub in subs:
            sf, ss, sh = self._stateful_analysis(sub, depth + 1)
            forms.extend(sf); stages.extend(ss); hits.extend(sh)
        return forms, stages, hits

    # ---------- path arguments inside commands ----------
    def _path_args(self, stage):
        out = []

        def add(tok):
            if tok in NON_PATH_TOKENS:
                return
            if tok.startswith("-"):
                return
            if "://" in tok:
                return
            t = tok.lstrip("<>")
            if not t:
                return
            cands = []
            if "=" in t and not t.startswith("/") and not t.startswith("~"):
                left, right = t.split("=", 1)
                if re.fullmatch(r"[A-Za-z0-9_]+", left) and (right.startswith("/") or right.startswith("~")):
                    cands.append(right)
            else:
                cands.append(t)
            for c in cands:
                brace_list = self._expand_braces(c) if "{" in c else [c]
                if brace_list is None:
                    brace_list = [c]
                for bc in brace_list:
                    if bc.startswith("$(") or bc.startswith("<(") or bc.startswith("`"):
                        continue
                    looks = (bc.startswith("/") or bc.startswith("~") or bc.startswith("./")
                             or bc.startswith("../") or "/" in bc)
                    if not looks:
                        continue
                    if "*" in bc or "?" in bc or "[" in bc:
                        pos = min([i for i in (bc.find("*"), bc.find("?"), bc.find("[")) if i >= 0])
                        pre = bc[:pos]
                        if "/" in pre:
                            pre = pre.rsplit("/", 1)[0] or "/"
                        else:
                            pre = ""
                        if pre in ("", "/", "~"):
                            continue
                        bc = pre
                    out.append(bc)

        toks = list(stage)
        for idx, tok in enumerate(toks):
            if idx == 0 or tok in NON_PATH_TOKENS:
                continue
            add(tok)
            t = tok.lstrip("<>")
            if not (t.startswith("/") or t.startswith("~") or t.startswith("./")
                    or t.startswith("../") or "/" in t):
                continue
            if "*" in t or "?" in t or "[" in t or t.startswith(("$(", "`", "<(")):
                continue
            parts = [tok]
            for jdx in range(idx + 1, min(len(toks), idx + 8)):
                nxt = toks[jdx]
                if (not nxt or nxt in NON_PATH_TOKENS or nxt.startswith("-")
                        or nxt.startswith((">", "<", "$(", "`"))):
                    break
                parts.append(nxt)
                add(" ".join(parts))
        return out

    # ---------- whole-tree tool checks (pass 110l) ----------
    def _tree_target_hits(self, raw, cwd, env):
        hits = []
        s = self._expand_tilde_token(self._expand_vars_known(str(raw or ""), env))
        if not s:
            return [self._safety_hit("DEF-EVASION",
                                     "the destructive target is empty, so the guard fails closed")]
        if s.startswith("~") and not s.startswith("~/") and s != "~":
            return [self._safety_hit(
                "DEF-EVASION", "the target names another user's home (~user), which cannot be checked safely")]
        if "$" in s:
            return [self._safety_hit(
                "DEF-EVASION",
                "the target uses a variable the guard could not resolve, so it fails closed")]
        if s.startswith("//"):
            s = "/" + s.lstrip("/")
        abs_s = s if s.startswith("/") else posixpath.join(cwd, s)
        try:
            norm = posixpath.normpath(abs_s)
        except Exception:
            norm = abs_s
        if norm.startswith("//"):
            norm = "/" + norm.lstrip("/")
        home_root = posixpath.normpath(self.home) if self.home else ""
        home_cmp = home_root.casefold() if self.is_macos else home_root
        norm_cmp = norm.casefold() if self.is_macos else norm
        has_glob = any(ch in norm for ch in "*?[")
        if has_glob:
            segs = [p for p in norm.split("/") if p]
            if segs and any(ch in segs[0] for ch in "*?["):
                hits.append(self._rule_hit("SHR-02"))
                return hits
            if home_root and (fnmatch.fnmatchcase(home_cmp, norm_cmp)
                              or fnmatch.fnmatchcase(home_cmp + "/x", norm_cmp)):
                hits.append(self._rule_hit("SHR-02"))
                return hits
            m = self._glob_protected_hit(norm)
            if m:
                hits.append(m)
                return hits
            pos_list = [i for i in (norm.find("*"), norm.find("?"), norm.find("[")) if i >= 0]
            pos = min(pos_list) if pos_list else len(norm)
            pre = norm[:pos]
            pre_dir = pre.rsplit("/", 1)[0] if "/" in pre else ""
            if pre_dir and pre_dir not in ("", "/", "~"):
                pinfo = self.normalize_path(pre_dir)
                if pinfo.get("ok") and not pinfo.get("deny_rule"):
                    if home_root and pinfo["normalised"] == home_root:
                        hits.append(self._rule_hit("SHR-02"))
                        return hits
                    for pr in self._match_path_candidates(pinfo["candidates"]):
                        hit = dict(pr)
                        hit["target"] = norm
                        hit["resolved"] = norm
                        hits.append(hit)
            return hits
        info = self.normalize_path(norm)
        if info.get("deny_rule"):
            hits.append(self._safety_hit(
                info["deny_rule"],
                info.get("deny_reason") or "the destructive target could not be checked safely"))
            return hits
        plain = info["normalised"]
        if plain == "/" or (plain.count("/") == 1 and plain != "/"):
            hits.append(self._rule_hit("SHR-02"))
            return hits
        if home_root and plain == home_root:
            hits.append(self._rule_hit("SHR-02"))
            return hits
        if plain in ("/home", "/Users"):
            hits.append(self._rule_hit("SHR-02"))
            return hits
        for pr in self._match_path_candidates(info["candidates"]):
            hit = dict(pr)
            hit["target"] = plain
            hit["resolved"] = info.get("resolved") or plain
            hits.append(hit)
        return hits

    def _tree_tool_hits(self, toks, cwd, env):
        if not toks:
            return []
        name = self._exe_name(toks[0])
        args = list(toks[1:])
        hits = []

        def expand_operand(op):
            return self._expand_braces(op) if "{" in op else [op]

        if name == "find":
            paths = []
            i = 0
            while i < len(args):
                a = args[i]
                if a in ("-H", "-L", "-P"):
                    i += 1
                    continue
                if a in ("-D", "-O"):
                    i += 2
                    continue
                if a.startswith("-") or a in ("(", ")", "!", ","):
                    break
                paths.append(a)
                i += 1
            expr = args[i:]
            destructive = "-delete" in expr
            if not destructive:
                for j, x in enumerate(expr):
                    if x in ("-exec", "-execdir", "-ok", "-okdir") and j + 1 < len(expr):
                        verb = self._exe_name(expr[j + 1])
                        if verb in ("rm", "rmdir", "unlink", "shred", "mv"):
                            destructive = True
                            break
            if not destructive:
                return []
            if not paths:
                paths = ["."]
            for p in paths:
                bl = expand_operand(p)
                if bl is None:
                    hits.append(self._safety_hit(
                        "DEF-EVASION", "the find target has too many brace expansions to check safely"))
                    continue
                for bp in bl:
                    hits.extend(self._tree_target_hits(bp, cwd, env))
            return hits

        if name == "rsync":
            delete = any(a.startswith("--delete") or a == "--remove-source-files" for a in args)
            if not delete:
                return []
            value_opts = {"-e", "--rsh", "--exclude", "--include", "--filter", "-f",
                          "--exclude-from", "--include-from", "--files-from", "--log-file",
                          "--partial-dir", "--backup-dir", "--compare-dest", "--copy-dest",
                          "--link-dest", "--chmod", "--chown", "--usermap", "--groupmap",
                          "--timeout", "--contimeout", "-B", "--block-size", "-T"}
            operands = []
            i = 0
            end_opts = False
            while i < len(args):
                a = args[i]
                if not end_opts and a == "--":
                    end_opts = True
                    i += 1
                    continue
                if not end_opts and a in value_opts:
                    i += 2
                    continue
                if not end_opts and any(a.startswith(v + "=") for v in value_opts if v.startswith("--")):
                    i += 1
                    continue
                if not end_opts and a.startswith("-") and a != "-":
                    i += 1
                    continue
                operands.append(a)
                i += 1
            if operands:
                bl = expand_operand(operands[-1])
                if bl is None:
                    hits.append(self._safety_hit(
                        "DEF-EVASION", "the rsync target has too many brace expansions to check safely"))
                else:
                    for bd in bl:
                        hits.extend(self._tree_target_hits(bd, cwd, env))
            return hits

        if name == "tar":
            extract = False
            dest = None
            i = 0
            while i < len(args):
                a = args[i]
                if a in ("-C", "--directory") and i + 1 < len(args):
                    dest = args[i + 1]
                    i += 2
                    continue
                if a.startswith("--directory="):
                    dest = a.split("=", 1)[1]
                    i += 1
                    continue
                if a.startswith("-C") and len(a) > 2 and not a.startswith("--"):
                    dest = a[2:]
                    i += 1
                    continue
                if a.startswith("--"):
                    if a in ("--extract", "--get") or a.startswith("--extract"):
                        extract = True
                    i += 1
                    continue
                if a.startswith("-") and len(a) > 1:
                    letters = a[1:]
                    if "x" in letters:
                        extract = True
                    if "C" in letters and i + 1 < len(args):
                        dest = args[i + 1]
                        i += 2
                        continue
                    i += 1
                    continue
                if i == 0 and "x" in a and all(ch in "xzjJtvfC" for ch in a):
                    extract = True
                i += 1
            if not extract:
                return []
            target = dest if dest is not None else cwd
            bl = expand_operand(target)
            if bl is None:
                hits.append(self._safety_hit(
                    "DEF-EVASION", "the tar target has too many brace expansions to check safely"))
            else:
                for bd in bl:
                    hits.extend(self._tree_target_hits(bd, cwd, env))
            return hits

        if name == "mv":
            operands = []
            target_dir = None
            i = 0
            end_opts = False
            while i < len(args):
                a = args[i]
                if not end_opts and a == "--":
                    end_opts = True
                    i += 1
                    continue
                if not end_opts and a in ("-t", "--target-directory") and i + 1 < len(args):
                    target_dir = args[i + 1]
                    i += 2
                    continue
                if not end_opts and a.startswith("--target-directory="):
                    target_dir = a.split("=", 1)[1]
                    i += 1
                    continue
                if not end_opts and a.startswith("-") and a != "-":
                    i += 1
                    continue
                operands.append(a)
                i += 1
            sources = operands if target_dir is not None else operands[:-1]
            for src in sources:
                bl = expand_operand(src)
                if bl is None:
                    hits.append(self._safety_hit(
                        "DEF-EVASION", "the mv source has too many brace expansions to check safely"))
                    continue
                for bs in bl:
                    hits.extend(self._tree_target_hits(bs, cwd, env))
            return hits
        return hits

    def _command_hits(self, requested, depth=0):
        forms, stages = self._parse_forms(requested, depth)
        sforms, sstages, state_hits = self._stateful_analysis(requested, depth)
        forms.extend(sforms)
        stages.extend(sstages)
        hits = list(state_hits)
        seen = set()
        for ent in self.rules:
            if ent["kind"] not in ("command", "process", "hotkey"):
                continue
            rid = ent["id"]
            for pat in ent["match"]:
                if self._pattern_matches(pat, forms):
                    hits.append({"rid": rid, "source": "default", "mode": ent["mode"],
                                 "risk": ent["risk"], "why": ent["why"],
                                 "pattern": pat, "spec": _literal_len(pat) + 50})
                    break
        for st in stages:
            for p in self._path_args(st):
                info = self.normalize_path(p)
                if not info["ok"] or info.get("deny_rule"):
                    if info.get("deny_rule"):
                        hits.append(self._safety_hit(
                            info["deny_rule"],
                            info.get("deny_reason") or "a command path could not be checked safely"))
                    continue
                for pr in self._match_path_candidates(info["candidates"]):
                    key = (pr["rid"], info["normalised"])
                    if key in seen:
                        continue
                    seen.add(key)
                    hit = dict(pr)
                    hit["target"] = info["normalised"]
                    hit["resolved"] = info["resolved"]
                    hits.append(hit)
        return hits

    def check_command(self, command, action="run command", feature="Coding", log=True):
        requested = command if isinstance(command, str) else " ".join(str(x) for x in (command or []))
        if self.defaults_error:
            why = self.defaults_error
            msg = (f"Blocked by Do-Not-Touch rule DEF-APP (risk critical, BLOCK-ALL): {why}. "
                   f"The command was not started.")
            dec = self.guard.make_decision(True, "DEF-APP", ["DEF-APP"], "default", why, msg,
                                           requested, requested, requested, action, feature,
                                           command_text=requested, mode="BLOCK-ALL", risk="critical")
            if log:
                self.guard.log_refusal(dec)
            return dec
        if not isinstance(command, str):
            command = " ".join(str(x) for x in (command or []))
        if not command.strip():
            return self.guard.make_decision(False, "", [], "", "", "", requested, requested,
                                            requested, action, feature)
        hits = self._command_hits(command)
        if not hits:
            if self.unsupported:
                why = ("the operating system is not Windows, Linux or macOS; the guard loaded the "
                       "shared strict rules and fails closed on anything unresolved")
                msg = (f"Blocked by Do-Not-Touch rule DEF-APP (risk critical, BLOCK-ALL): {why}. "
                       f"The command was not started.")
                dec = self.guard.make_decision(True, "DEF-APP", ["DEF-APP"], "default", why, msg,
                                               requested, requested, requested, action, feature,
                                               command_text=requested, mode="BLOCK-ALL", risk="critical")
                if log:
                    self.guard.log_refusal(dec)
                return dec
            return self.guard.make_decision(False, "", [], "", "", "", requested, requested,
                                            requested, action, feature)
        best, ids = self._pick_best(hits)
        if best.get("target"):
            msg = self._message(best, best.get("target"), best.get("resolved"))
            normalised = best.get("target")
        else:
            msg = self._message(best, requested, requested, kind="command")
            normalised = requested
        dec = self.guard.make_decision(True, best["rid"], ids, best.get("source") or "default",
                                       best.get("why") or "", msg, requested, normalised, normalised,
                                       action, feature, command_text=requested,
                                       mode=best.get("mode") or "BLOCK-ALL", risk=best.get("risk") or "high")
        if log:
            self.guard.log_refusal(dec)
        return dec

    # ---------- window, hotkey, action text ----------
    def check_window(self, title="", process="", pid=None, exe_path="", elevated=False,
                     action="window action", feature="Computer Use", log=True):
        if self.defaults_error:
            why = self.defaults_error
            msg = f"Blocked by Do-Not-Touch rule DEF-APP (risk critical, BLOCK-ALL): {why}. No click or key was sent."
            dec = self.guard.make_decision(True, "DEF-APP", ["DEF-APP"], "default", why, msg,
                                           title, title, process, action, feature,
                                           window_or_process=f"{process} pid {pid}",
                                           mode="BLOCK-ALL", risk="critical")
            if log:
                self.guard.log_refusal(dec)
            return dec
        tlow = str(title or "").strip().casefold()
        pname = self._exe_name(process or exe_path).casefold()
        ppath = str(exe_path or process or "").strip().casefold()
        for r in self.owner_rules:
            kind = r.get("kind")
            hit = False
            if kind == "window_title" and tlow and r.get("text", "") in tlow:
                hit = True
            elif kind == "window_process":
                name = r.get("name", "")
                base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
                if name and (pname == base or ppath.endswith(name) or ppath == name):
                    hit = True
                elif name and not pname and name in tlow:
                    hit = True
            elif kind == "window_both":
                if r.get("title", "") in tlow and (pname == r.get("process", "").rsplit("/", 1)[-1]
                                                    or ppath.endswith(r.get("process", ""))):
                    hit = True
            if hit:
                why = r.get("reason") or "the owner added this window to the do-not-touch list"
                msg = (f"Blocked by Do-Not-Touch rule {r.get('id')} (risk high, BLOCK-ALL): {title or pname} "
                       f"({pname or 'window'}) is a protected window. No click or key was sent.")
                dec = self.guard.make_decision(True, r.get("id"), [r.get("id")], "owner", why, msg,
                                               title, title, ppath, action, feature,
                                               window_or_process=f"{pname or process} pid {pid}",
                                               mode="BLOCK-ALL", risk="high")
                if log:
                    self.guard.log_refusal(dec)
                return dec
        return self.guard.make_decision(False, "", [], "", "", "", title, title, ppath,
                                         action, feature, window_or_process=f"{pname or process} pid {pid}")

    def check_hotkey(self, key, target=None, clipboard=False, action="key press",
                     feature="Computer Use", log=True):
        k = str(key or "").strip()
        return self.guard.make_decision(False, "", [], "", "", "", k, k, "", action, feature)

    def check_action_text(self, text, action="action", feature="Computer Use", log=True):
        s = str(text or "")
        if not s.strip():
            return self.guard.make_decision(False, "", [], "", "", "", s, s, s, action, feature)
        for r in self.owner_rules:
            if r.get("kind") == "posix_folder_name":
                low = s.casefold() if self.is_macos else s
                for name in r.get("names") or []:
                    if name in low:
                        why = r.get("reason") or "the owner added this title to the do-not-touch list"
                        msg = f"Blocked by Do-Not-Touch rule {r.get('id')}: {why}. The action was not started."
                        dec = self.guard.make_decision(True, r.get("id"), [r.get("id")], "owner", why,
                                                       msg, s, s, s, action, feature,
                                                       mode="BLOCK-ALL", risk="high")
                        if log:
                            self.guard.log_refusal(dec)
                        return dec
        for raw in re.findall(r'"[^"]*"|\'[^\']*\'|\S+', s):
            tok = raw.strip('"\'').lstrip("<>").lstrip("-")
            if not tok or "://" in tok:
                continue
            if not (tok.startswith("/") or tok.startswith("~") or "/" in tok):
                continue
            dec = self.check_path(tok, action=action, feature=feature, log=False, requested_text=tok)
            if dec.blocked:
                if log:
                    self.guard.log_refusal(dec)
                return dec
        return self.guard.make_decision(False, "", [], "", "", "", s, s, s, action, feature)
