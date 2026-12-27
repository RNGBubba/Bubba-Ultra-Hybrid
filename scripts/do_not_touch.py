#!/usr/bin/env python3
"""BubbaAI do-not-touch guard (pass 110b).

The guard checks a path, shell command, or window before an action runs. Default
rules ship in config/computer-scope-defaults.json and are built from real
Windows locations at run time (SystemRoot, ProgramFiles, ProgramData, known
folders, local volumes). No drive letter is hardcoded. The owner file
config/computer-scope.json adds entries only; it has no allow entries and can
never remove or weaken a default rule. A malformed owner entry is ignored with
a clear error and the default rules still apply (never fail open).

Public API:
  DoNotTouchGuard(root, defaults_path, owner_path, log_path, ...)
  guard.default_rules()              # read-only view for the Settings page
  guard.owner_state()                # owner entries and validation errors
  guard.check_path(path, action, feature, ...)
  guard.check_command(command, action, feature, ...)
  guard.check_window(title, process, pid, exe_path, elevated, ...)
  guard.check_hotkey(key, window=None, clipboard=False, ...)
  guard.check_action_text(text, action, feature, ...)
  guard.log_refusal(...) / guard.refuse(...)

A Decision has ok (allowed), blocked, rule_id, rule_ids, source, reason,
message, requested, normalised, resolved, action, feature.
"""
import ctypes
import ctypes.wintypes as wt
import fnmatch
import getpass
import json
import os
import posixpath
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OWNER_REL = Path("config") / "computer-scope.json"
DEFAULT_DEFAULTS_REL = Path("config") / "computer-scope-defaults.json"
POSIX_DEFAULTS_REL = Path("config") / "computer-scope-defaults-linux-macos.json"
DEFAULT_LOG_REL = Path("data") / "safety" / "do-not-touch-log.jsonl"

POSIX_OS_VALUES = ("both", "linux", "macos")
POSIX_KINDS = ("path", "command", "process", "hotkey")
POSIX_MODES = ("BLOCK-ALL", "BLOCK-CHANGE", "WARN")
POSIX_RISKS = ("critical", "high", "medium")
MODE_RANK = {"BLOCK-ALL": 3, "BLOCK-CHANGE": 2, "WARN": 1}
LINUX_ALIASES = {"/bin": "/usr/bin", "/sbin": "/usr/sbin", "/lib": "/usr/lib", "/lib64": "/usr/lib64"}
MACOS_ALIASES = {"/etc": "/private/etc", "/tmp": "/private/tmp", "/var": "/private/var"}
POSIX_WRAPPER_STRIP = ("nohup", "exec", "command", "builtin", "time", "setsid", "unbuffer",
                       "nice", "ionice", "caffeinate", "stdbuf", "noglob", "nocorrect")
POSIX_WRAPPER_VALUE_OPTS = {
    "nice": ("-n",), "ionice": ("-c", "-n", "-p"), "stdbuf": ("-i", "-o", "-e"),
    "timeout": ("-s", "-k", "--signal", "--kill-after"),
    "sudo": ("-u", "-g", "-C", "-h", "-p", "-r", "-t", "-U", "-T"),
    "doas": ("-u", "-C"),
    "xargs": ("-I", "-n", "-P", "-l", "-s", "-E", "-d", "-L", "-a", "-R"),
    "env": ("-u", "-C", "-S"),
}
POSIX_SHELLS = ("sh", "bash", "zsh", "dash", "ksh", "ash", "fish", "csh", "tcsh")
POSIX_SAFETY_RULES = {
    "DEF-APP": "The do-not-touch guard files, owner file and refusal log are protected from the AI's own tools.",
    "DEF-EVASION": "The path could not be checked safely, so the guard fails closed.",
}


def detect_guard_os(os_name=None):
    """Pick the rule set from an explicit name or the running operating system.

    Returns "unsupported" for an unknown explicit name or an unknown host, so
    the guard loads the shared strict rules and fails closed instead of guessing.
    """
    if os_name:
        v = str(os_name).strip().lower()
        if v in ("windows", "win", "win32", "nt"):
            return "windows"
        if v in ("macos", "mac", "darwin", "osx"):
            return "macos"
        if v in ("linux", "gnu/linux", "posix"):
            return "linux"
        return "unsupported"
    if os.name == "nt" or sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return "unsupported"


def defaults_path_for(root, os_name=None):
    """Return the shipped defaults file for the running operating system."""
    root = Path(root)
    platform = detect_guard_os(os_name)
    if platform in ("linux", "macos", "unsupported"):
        return root / POSIX_DEFAULTS_REL
    return root / DEFAULT_DEFAULTS_REL

RESERVED_NAMES = frozenset(
    ["CON", "PRN", "AUX", "NUL"] +
    [f"COM{i}" for i in range(1, 10)] + [f"LPT{i}" for i in range(1, 10)])
USER_FOLDER_DEFAULTS = ("Documents", "Desktop", "Downloads", "Pictures", "Music", "Videos",
                        "Favorites", "Contacts", "Links", "Saved Games", "Searches", "3D Objects")
AV_KEYWORD_DEFAULTS = ("Defender", "Antivirus", "Anti-Virus", "Security", "Endpoint")
KNOWN_FOLDER_IDS = {
    "Documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
    "Desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
    "Pictures": "{33E28130-4E1E-4676-835A-98395C3BC3BB}",
    "Music": "{4BD8D571-6D19-48D3-BE97-422220080E43}",
    "Videos": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}",
    "Favorites": "{1777F761-68AD-4D8A-87BD-30B759FA33DD}",
    "Contacts": "{56784854-C6CB-462B-8169-88E350ACB882}",
    "Links": "{BFB9D5E0-C6A9-404C-B2B2-AE6DB6AF4968}",
    "Saved Games": "{4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4}",
    "Searches": "{7D1D3A04-DEBB-4115-95CF-2F29DA2920DA}",
    "3D Objects": "{31C0DD25-9439-4F12-BF41-7FF4EDA38722}",
}
EXTRA_SAFETY_RULES = {
    "DEF-UNC": ("Any network (UNC) path is blocked by default because the guard cannot prove what the remote path holds."),
    "DEF-ADS": "Alternate data streams (names with a colon after the file name) are not normal files and are blocked.",
    "DEF-DEVICE": "Reserved Windows device names (CON, PRN, AUX, NUL, COM1-9, LPT1-9) are not normal files and are blocked.",
    "DEF-GLOBALROOT": "Extended-length and device namespace paths such as global root are blocked because they can hide the real target.",
    "DEF-EVASION": "The path could not be expanded or resolved to a trustworthy real path, so the guard fails closed.",
}
CMD_ALIASES = {
    "rm": "remove-item", "ri": "remove-item", "del": "remove-item", "erase": "remove-item",
    "rd": "remove-item", "rmdir": "remove-item", "move": "move-item", "mv": "move-item",
    "cp": "copy-item", "copy": "copy-item", "dir": "get-childitem", "ls": "get-childitem",
    "gci": "get-childitem", "cat": "get-content", "type": "get-content", "gc": "get-content",
    "kill": "stop-process", "spps": "stop-process", "sps": "stop-process",
}
CORE_PROCESSES = frozenset([
    "svchost.exe", "winlogon.exe", "csrss.exe", "lsass.exe", "services.exe", "smss.exe",
    "wininit.exe", "spoolsv.exe", "dwm.exe", "explorer.exe", "system", "registry",
])
DANGEROUS_HOTKEYS = frozenset([
    "alt+f4", "ctrl+shift+esc", "ctrl+alt+del", "ctrl+alt+delete", "ctrl+shift+escape",
])


def _env_casefold(env):
    return {str(k).lower(): str(v) for k, v in env.items() if v is not None}


def _windows_dir_api():
    if os.name != "nt":
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = ctypes.windll.kernel32.GetWindowsDirectoryW(buf, 520)
        return buf.value if n else ""
    except Exception:
        return ""


def _drives_api():
    """Return (local_roots, fixed_roots) from Windows logical drives."""
    if os.name != "nt":
        return [], []
    local, fixed = [], []
    try:
        k = ctypes.windll.kernel32
        buf = ctypes.create_unicode_buffer(1024)
        n = k.GetLogicalDriveStringsW(1024, buf)
        if not n:
            return [], []
        for part in buf.value.split("\x00"):
            part = part.strip()
            if not part:
                continue
            if len(part) == 2 and part.endswith(":"):
                part += "\\"
            if re.fullmatch(r"[A-Za-z]:\\", part):
                dtype = k.GetDriveTypeW(ctypes.c_wchar_p(part))
                if dtype in (2, 3, 6):
                    local.append(part)
                if dtype in (3, 6):
                    fixed.append(part)
    except Exception:
        return [], []
    return local, fixed


def _known_folders_api():
    out = {}
    if os.name != "nt":
        return out
    try:
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                        ("Data4", ctypes.c_ubyte * 8)]

        def parse(guid_text):
            g = GUID()
            ole32.CLSIDFromString(ctypes.c_wchar_p(guid_text), ctypes.byref(g))
            return g

        for name, text in KNOWN_FOLDER_IDS.items():
            try:
                g = parse(text)
                ptr = ctypes.c_wchar_p()
                hr = shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(ptr))
                if hr == 0 and ptr.value:
                    out[name] = ptr.value
                try:
                    ole32.CoTaskMemFree(ptr)
                except Exception:
                    pass
            except Exception:
                continue
    except Exception:
        return out
    return out


def _clean_path_text(p):
    s = str(p or "").strip().strip('"').strip("'")
    s = s.replace("/", "\\")
    return s


def _strip_windows_prefix(s):
    """Return (kind, path). kind: local | unc | volume | globalroot."""
    low = s.lower()
    if low.startswith("\\\\?\\unc\\"):
        return "unc", "\\\\" + s[8:]
    if low.startswith("\\\\?\\globalroot\\") or low.startswith("\\\\.\\globalroot\\"):
        return "globalroot", s
    if s.startswith("\\\\?\\") or s.startswith("\\\\.\\"):
        rest = s[4:]
        if rest.lower().startswith("volume{"):
            return "volume", "\\\\?\\" + rest
        if rest.startswith("\\\\"):
            return "unc", rest
        return "local", rest
    if s.startswith("\\\\"):
        return "unc", s
    return "local", s


def _collapse_backslashes(s):
    if s.startswith("\\\\"):
        return "\\\\" + re.sub(r"\\+", r"\\", s[2:])
    return re.sub(r"\\+", r"\\", s)


def _strip_trailing_dot_space_segment(seg):
    stripped = seg.rstrip(" .")
    return stripped


def _is_drive_path(s):
    return bool(re.match(r"^[A-Za-z]:\\", s))


def _is_drive_only(s):
    return bool(re.fullmatch(r"[A-Za-z]:(?:\\?)?", s))


class Decision:
    def __init__(self, blocked=False, rule_id="", rule_ids=None, source="default", reason="",
                 message="", requested="", normalised="", resolved="", action="", feature="",
                 command_text="", window_or_process="", mode="", risk=""):
        self.blocked = bool(blocked)
        self.ok = not self.blocked
        self.rule_id = rule_id
        self.rule_ids = list(rule_ids or ([rule_id] if rule_id else []))
        self.source = source or "default"
        self.reason = reason or ""
        self.message = message or ""
        self.requested = requested or ""
        self.normalised = normalised or ""
        self.resolved = resolved or ""
        self.action = action or ""
        self.feature = feature or ""
        self.command_text = command_text or ""
        self.window_or_process = window_or_process or ""
        self.mode = mode or ("BLOCK-ALL" if self.blocked else "")
        self.risk = risk or ""
        self.warn = bool(self.blocked and self.mode == "WARN")
        self.needs_confirmation = self.warn

    def to_dict(self):
        return {"ok": self.ok, "blocked": self.blocked, "rule_id": self.rule_id,
                "rule_ids": list(self.rule_ids), "source": self.source, "reason": self.reason,
                "message": self.message, "requested": self.requested,
                "normalised": self.normalised, "resolved": self.resolved,
                "action": self.action, "feature": self.feature,
                "mode": self.mode, "risk": self.risk, "warn": self.warn}


class DoNotTouchGuard:
    def __init__(self, root=None, defaults_path=None, owner_path=None, log_path=None,
                 env=None, drives=None, known_folders=None, app_pids=None, cwd=None,
                 extra_app_files=None, os_name=None, home=None):
        self.root = Path(root) if root else ROOT
        self.config_dir = self.root / "config"
        self.os_name = detect_guard_os(os_name)
        self.posix = self.os_name in ("linux", "macos", "unsupported")
        self._posix = None
        explicit_defaults = Path(defaults_path) if defaults_path else None
        if self.posix:
            if explicit_defaults is None or explicit_defaults.name == DEFAULT_DEFAULTS_REL.name:
                self.defaults_path = self.root / POSIX_DEFAULTS_REL
            else:
                self.defaults_path = explicit_defaults
        else:
            self.defaults_path = explicit_defaults if explicit_defaults else self.root / DEFAULT_DEFAULTS_REL
        self.owner_path = Path(owner_path) if owner_path else self.root / DEFAULT_OWNER_REL
        self.log_path = Path(log_path) if log_path else self.root / DEFAULT_LOG_REL
        self.extra_app_files = [Path(p) for p in (extra_app_files or [])]
        base_env = dict(os.environ)
        if env:
            base_env.update({str(k): str(v) for k, v in env.items() if v is not None})
        self.env = _env_casefold(base_env)
        self._provided_drives = drives
        self._provided_known = known_folders
        self.cwd = str(cwd) if cwd else os.getcwd()
        self.app_pids = set()
        for p in (app_pids or []):
            try:
                self.app_pids.add(int(p))
            except Exception:
                pass
        self.owner_errors = []
        self.defaults_error = ""
        self.owner_rules = []
        self.owner_entries = {}
        if self.posix:
            import do_not_touch_posix as _dnp
            lower_env = {str(k).lower(): str(v) for k, v in base_env.items() if v is not None}
            self._posix = _dnp.PosixEngine(self, self.os_name, self.defaults_path,
                                           home=home, cwd=self.cwd, env=lower_env)
            self._posix._load_owner()
            self.defaults = self._posix.defaults
            self.defaults_error = self._posix.defaults_error
            self.owner_errors = self._posix.owner_errors
            self.owner_entries = self._posix.owner_entries
            self.owner_rules = self._posix.owner_rules
            self.rules = self._posix.path_rules
            return
        self._load_definitions()
        self._collect_locations()
        self._build_rules()
        self._load_owner()

    # ---------- helpers for the POSIX engine ----------
    @staticmethod
    def json_load(path):
        return json.loads(Path(path).read_text(encoding="utf-8"))

    @staticmethod
    def make_decision(blocked=False, rule_id="", rule_ids=None, source="default", reason="",
                      message="", requested="", normalised="", resolved="", action="", feature="",
                      command_text="", window_or_process="", mode="", risk=""):
        return Decision(blocked, rule_id, rule_ids, source, reason, message, requested,
                        normalised, resolved, action, feature, command_text,
                        window_or_process, mode=mode, risk=risk)

    def active_list_label(self):
        if self._posix is not None:
            return self._posix.active_list_label()
        return "Active list: Windows rules from config/computer-scope-defaults.json"

    # ---------- definitions ----------
    def _load_definitions(self):
        try:
            data = json.loads(self.defaults_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("path_rules"), list):
                raise ValueError("default rules file is not a JSON object with path_rules")
            self.defaults = data
        except Exception as exc:
            self.defaults = {"path_rules": [], "command_rules": [], "window_rules": []}
            self.defaults_error = (f"default do-not-touch rules file is missing or unreadable "
                                   f"({type(exc).__name__}: {exc}); the guard fails closed")
        self.user_folders = list(self.defaults.get("user_folders") or USER_FOLDER_DEFAULTS)
        if not self.user_folders:
            self.user_folders = list(USER_FOLDER_DEFAULTS)
        self.av_keywords = list(self.defaults.get("av_keywords") or AV_KEYWORD_DEFAULTS)
        self.cmd_reasons = {r.get("id"): r.get("reason", "") for r in self.defaults.get("command_rules") or []
                            if isinstance(r, dict) and r.get("id")}
        self.win_rules = [r for r in (self.defaults.get("window_rules") or [])
                          if isinstance(r, dict) and r.get("id")]

    def _collect_locations(self):
        env = self.env
        sysroot = env.get("systemroot") or env.get("windir") or _windows_dir_api()
        if not sysroot:
            sysroot = ""
        sysroot = sysroot.rstrip("\\/")
        sysdrive = ""
        if re.match(r"^[A-Za-z]:", sysroot):
            sysdrive = sysroot[:2]
        elif env.get("systemdrive"):
            sysdrive = env["systemdrive"].rstrip("\\/")
        if sysdrive and len(sysdrive) == 2:
            sysdrive = sysdrive + "\\"
        if not sysroot and sysdrive:
            sysroot = sysdrive + "Windows"
        api_local, api_fixed = _drives_api()
        if self._provided_drives is not None:
            local = []
            fixed = []
            for d in self._provided_drives:
                ds = str(d).strip()
                if re.fullmatch(r"[A-Za-z]:", ds):
                    ds += "\\"
                if re.fullmatch(r"[A-Za-z]:\\", ds):
                    local.append(ds)
                    fixed.append(ds)
        else:
            local, fixed = list(api_local), list(api_fixed)
        if sysdrive and sysdrive not in local:
            local.append(sysdrive)
            if sysdrive not in fixed:
                fixed.append(sysdrive)
        if not local and sysdrive:
            local = [sysdrive]
        if not fixed and sysdrive:
            fixed = [sysdrive]
        self.sysroot = sysroot
        self.sysdrive = sysdrive or (local[0] if local else "")
        self.local_drives = sorted(set(local))
        self.fixed_drives = sorted(set(fixed))
        self.fixed_set = {d.casefold() for d in self.fixed_drives}
        self.local_set = {d.casefold() for d in self.local_drives}

        def env_or(key, fallback):
            v = env.get(key.lower()) or ""
            return v.rstrip("\\/") if v else fallback

        self.program_files = env_or("programfiles", env_or("programw6432", (self.sysdrive + "Program Files") if self.sysdrive else ""))
        pf86_env = env.get("programfiles(x86)") or env.get("programfiles(x86)_") or ""
        if not pf86_env:
            cand = (self.sysdrive + "Program Files (x86)") if self.sysdrive else ""
            arch = (env.get("processor_architecture") or env.get("processor_architew6432") or "").upper()
            if cand and (os.path.isdir(cand) or "AMD64" in arch or "ARM64" in arch):
                pf86_env = cand
        self.program_files86 = pf86_env.rstrip("\\/") if pf86_env else ""
        self.program_data = env_or("programdata", env_or("allusersprofile",
                                                         (self.sysdrive + "ProgramData") if self.sysdrive else ""))
        userprofile = env_or("userprofile", "")
        if not userprofile and os.name == "nt":
            try:
                userprofile = str(Path.home())
            except Exception:
                userprofile = ""
        self.userprofile = userprofile
        self.appdata = env_or("appdata", (self.userprofile + "\\AppData\\Roaming") if self.userprofile else "")
        self.localappdata = env_or("localappdata", (self.userprofile + "\\AppData\\Local") if self.userprofile else "")
        # Known folders: injected > Windows API > fallback under the user profile.
        if self._provided_known is not None:
            self.known_folders = {str(k): str(v) for k, v in self._provided_known.items() if v}
        else:
            self.known_folders = _known_folders_api()
        if not self.known_folders and self.userprofile:
            for name in self.user_folders:
                self.known_folders[name] = self.userprofile + "\\" + name
        self.users_roots = []
        for d in self.fixed_drives:
            self.users_roots.append(d + "Users")

    def _env_expand(self, text):
        def repl_pct(m):
            key = m.group(1).lower()
            if key in self.env:
                return self.env[key]
            return self._builtin_env(key) or m.group(0)

        def repl_bang(m):
            key = m.group(1).lower()
            if key in self.env:
                return self.env[key]
            return m.group(0)

        def repl_ps(m):
            key = m.group(1).lower()
            if key in self.env:
                return self.env[key]
            return self._builtin_env(key) or m.group(0)

        s = str(text)
        s = re.sub(r"%([^%]+)%", repl_pct, s)
        s = re.sub(r"!([^!\s]+)!", repl_bang, s)
        s = re.sub(r"\$env:([A-Za-z0-9_()]+)", repl_ps, s, flags=re.I)
        if s.startswith("~\\") or s == "~":
            if self.userprofile:
                s = self.userprofile + s[1:]
        return s

    def _builtin_env(self, key):
        table = {
            "systemroot": self.sysroot, "windir": self.sysroot, "systemdrive": self.sysdrive.rstrip("\\"),
            "programfiles": self.program_files, "programfiles(x86)": self.program_files86,
            "programdata": self.program_data, "userprofile": self.userprofile,
            "appdata": self.appdata, "localappdata": self.localappdata,
            "onedrive": self.env.get("onedrive", ""),
            "onedrivecommercial": self.env.get("onedrivecommercial", ""),
            "onedriveconsumer": self.env.get("onedriveconsumer", ""),
        }
        return table.get(key, "")

    # ---------- rules ----------
    def _rule(self, rid, source, reason, kind="path", path="", **extra):
        r = {"id": rid, "source": source, "reason": reason, "kind": kind, "path": path}
        r.update(extra)
        return r

    def _norm_rule_path(self, p):
        s = _clean_path_text(p)
        s = _collapse_backslashes(s)
        if s.endswith("\\") and re.fullmatch(r"[A-Za-z]:\\", s):
            return s
        return s.rstrip("\\")

    def _build_rules(self):
        self.rules = []
        for entry in self.defaults.get("path_rules") or []:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            rid = str(entry["id"])
            reason = str(entry.get("reason") or "")
            cat = str(entry.get("category") or "")
            specs = entry.get("spec") or []
            for spec in specs:
                self._expand_spec(rid, reason, cat, str(spec))
        # If the default file is missing, keep a small embedded fail-closed set.
        if self.defaults_error:
            self.rules.append(self._rule("DEF-APP", "default", self.defaults_error, kind="fail_closed_all"))

    def _expand_spec(self, rid, reason, cat, spec):
        base = {"category": cat}
        if spec.startswith("ENV:") or spec.startswith("ENVOPT:"):
            optional = spec.startswith("ENVOPT:")
            raw = spec.split(":", 1)[1]
            expanded = self._env_expand(raw)
            if not expanded or "%" in expanded or "$env:" in expanded.lower():
                return
            if optional and not os.path.exists(expanded):
                return
            if not _is_drive_path(_clean_path_text(expanded)):
                return
            self._add_path_rule(rid, reason, expanded, **base)
            return
        if spec == "VOLUME_ALL_ROOT":
            for d in self.local_drives:
                self._add_path_rule(rid, reason, d, root_only=True, **base)
            return
        if spec.startswith("VOLUME_ALL:"):
            rel = spec.split(":", 1)[1]
            for d in self.local_drives:
                self._add_path_rule(rid, reason, d + rel, **base)
            return
        if spec.startswith("VOLUME_FIXED:"):
            rel = spec.split(":", 1)[1]
            for d in self.fixed_drives:
                self._add_path_rule(rid, reason, d + rel, **base)
            return
        if spec.startswith("NAME_FIXED:"):
            name = spec.split(":", 1)[1]
            self.rules.append(self._rule(rid, "default", reason, kind="folder_name",
                                         names=[name.casefold()], **base))
            return
        if spec.startswith("PREFIX_FIXED:"):
            prefix = spec.split(":", 1)[1]
            self.rules.append(self._rule(rid, "default", reason, kind="prefix_name",
                                         prefix=prefix.casefold(), **base))
            return
        if spec == "FOUND_FIXED":
            self.rules.append(self._rule(rid, "default", reason, kind="found", **base))
            return
        if spec == "VOLUME_GUID_BLOCK":
            self.rules.append(self._rule(rid, "default", reason, kind="volume_guid", **base))
            return
        if spec == "APP_FILES":
            files = [
                self.root / "config" / "computer-scope-defaults.json",
                self.root / "config" / "computer-scope.json",
                self.root / "scripts" / "do_not_touch.py",
                self.root / "data" / "safety",
                self.root / "private" / "computer-scope.json",
                self.root / "private" / "machine-rules.md",
            ] + self.extra_app_files
            for f in files:
                self._add_path_rule(rid, reason, str(f), **base)
            self._add_path_rule(rid, reason, str(self.log_path), **base)
            return
        if spec == "USER_HIVES":
            for prof in self._profiles():
                self._add_path_rule(rid, reason, prof + "\\NTUSER.DAT", **base)
                self._add_path_rule(rid, reason, prof + "\\NTUSER.DAT.LOG", prefix_match=True, **base)
                self._add_path_rule(rid, reason, prof + "\\AppData\\Local\\Microsoft\\Windows\\UsrClass.dat", **base)
            if self.userprofile and self.userprofile not in self._profiles():
                self._add_path_rule(rid, reason, self.userprofile + "\\NTUSER.DAT", **base)
            return
        if spec == "USER_HIVES_ANY":
            self.rules.append(self._rule(rid, "default", reason, kind="user_hives_any", **base))
            return
        if spec == "USER_DATA":
            for prof in self._profiles():
                for name in self.user_folders:
                    self._add_path_rule(rid, reason, prof + "\\" + name, **base)
            for name, path in self.known_folders.items():
                if path:
                    self._add_path_rule(rid, reason, path, **base)
            return
        if spec == "USER_DATA_ANY":
            self.rules.append(self._rule(rid, "default", reason, kind="under_users_folder",
                                         names=[n.casefold() for n in self.user_folders], **base))
            return
        if spec == "OTHER_PROFILE_ANY":
            self.rules.append(self._rule(rid, "default", reason, kind="other_profile_any", **base))
            return
        if spec == "APPDATA":
            for prof in self._profiles():
                self._add_path_rule(rid, reason, prof + "\\AppData", **base)
            for pth in (self.appdata, self.localappdata,
                        (self.userprofile + "\\AppData") if self.userprofile else ""):
                if pth:
                    self._add_path_rule(rid, reason, pth, **base)
            return
        if spec == "APPDATA_ANY":
            self.rules.append(self._rule(rid, "default", reason, kind="appdata_any", **base))
            return
        if spec == "ONEDRIVE":
            roots = [self.env.get(k, "") for k in ("onedrive", "onedrivecommercial", "onedriveconsumer")]
            roots = [r for r in roots if r]
            if self.userprofile:
                roots.append(self.userprofile + "\\OneDrive")
            for r in roots:
                self._add_path_rule(rid, reason, r, **base)
            for prof in self._profiles():
                self._add_path_rule(rid, reason, prof, name_prefix="onedrive", **base)
            return
        if spec == "ONEDRIVE_ANY":
            self.rules.append(self._rule(rid, "default", reason, kind="onedrive_any", **base))
            return
        if spec == "AV_NAME":
            av_roots = [p for p in (self.program_files, self.program_files86, self.program_data) if p]
            self.rules.append(self._rule(rid, "default", reason, kind="av_name",
                                         roots=[self._norm_rule_path(r).casefold() for r in av_roots],
                                         keywords=[k.casefold() for k in self.av_keywords], **base))
            return

    def _profiles(self):
        out = []
        if self.userprofile:
            out.append(self._norm_rule_path(self.userprofile))
        for users_root in self.users_roots:
            try:
                if not os.path.isdir(users_root):
                    continue
                for entry in os.scandir(users_root):
                    if entry.is_dir(follow_symlinks=False):
                        p = self._norm_rule_path(entry.path)
                        if p.casefold() not in [x.casefold() for x in out]:
                            out.append(p)
            except Exception:
                continue
        return out

    def _add_path_rule(self, rid, reason, path, source="default", root_only=False,
                       prefix_match=False, name_prefix="", **extra):
        p = self._norm_rule_path(path)
        if not _is_drive_path(p):
            return
        r = self._rule(rid, source, reason, kind="path", path=p, root_only=root_only,
                       prefix_match=prefix_match, name_prefix=name_prefix.casefold(), **extra)
        r["_fold"] = p.casefold()
        r["_match_len"] = len(p)
        self.rules.append(r)

    def _load_owner(self):
        self.owner_rules = []
        self.owner_entries = {"drives": [], "folders": [], "paths": [], "pathPatterns": [],
                              "windows": [], "processes": [], "windowsBoth": []}
        self.owner_errors = []
        if not self.owner_path.is_file():
            return
        try:
            data = json.loads(self.owner_path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.owner_errors.append(f"owner do-not-touch file could not be read ({type(exc).__name__}); all default rules still apply")
            return
        if not isinstance(data, dict):
            self.owner_errors.append("owner do-not-touch file must hold a JSON object; owner entries ignored and all default rules still apply")
            return
        for key, val in data.items():
            if key.startswith("_") or key in self.owner_entries:
                continue
            if key.lower() in ("allow", "allowed", "exceptions", "exception", "ignore", "safe"):
                self.owner_errors.append(f"owner entry '{key}' is not supported: there are no allow entries; default rules still apply")
            else:
                self.owner_errors.append(f"unknown owner entry '{key}' was ignored; default rules still apply")
        for key, label in (("drives", "OWNER-DRIVE"), ("folders", "OWNER-FOLDER"),
                           ("paths", "OWNER-PATH"), ("pathPatterns", "OWNER-PATTERN"),
                           ("windows", "OWNER-WINDOW"), ("processes", "OWNER-PROCESS")):
            raw_list = data.get(key)
            if raw_list is None:
                continue
            if not isinstance(raw_list, list):
                self.owner_errors.append(f"owner entry '{key}' must be a list; it was ignored and default rules still apply")
                continue
            for idx, item in enumerate(raw_list, 1):
                if not isinstance(item, str) or not item.strip():
                    self.owner_errors.append(f"owner entry '{key}' item {idx} is not non-empty text; it was ignored")
                    continue
                s = item.strip()
                if len(s) > 1000:
                    self.owner_errors.append(f"owner entry '{key}' item {idx} is too long; it was ignored")
                    continue
                if key == "drives":
                    if not re.fullmatch(r"[A-Za-z]:\\?", s):
                        self.owner_errors.append(f"owner drive '{s}' is malformed (write a drive letter and a colon); it was ignored")
                        continue
                    s = s.upper().rstrip("\\") + "\\"
                    self.owner_rules.append(self._rule(label + f"-{idx}", "owner",
                                                       f"the owner added drive {s} to the do-not-touch list",
                                                       path=self._norm_rule_path(s)))
                    self.owner_entries["drives"].append(s)
                elif key in ("folders", "pathPatterns"):
                    if any(ch in s for ch in "\\/:*?\"<>|"):
                        self.owner_errors.append(f"owner folder name '{s}' is malformed (use a plain folder name, or add a full path under paths); it was ignored")
                        continue
                    name = s.casefold()
                    self.owner_rules.append(self._rule(label + f"-{idx}", "owner",
                                                       f"the owner added folder name {s} to the do-not-touch list",
                                                       kind="folder_name", names=[name]))
                    self.owner_entries[key].append(s)
                elif key == "paths":
                    expanded = self._env_expand(s)
                    norm = self._normalize_text_for_owner(expanded)
                    if not norm:
                        self.owner_errors.append(f"owner path '{s}' is malformed (write a full path); it was ignored")
                        continue
                    self._add_path_rule(label + f"-{idx}", f"the owner added {s} to the do-not-touch list",
                                        norm, source="owner")
                    self.owner_entries["paths"].append(s)
                elif key == "windows":
                    self.owner_rules.append(self._rule(label + f"-{idx}", "owner",
                                                       f"the owner added window title text '{s}' to the do-not-touch list",
                                                       kind="window_title", text=s.casefold()))
                    self.owner_entries["windows"].append(s)
                elif key == "processes":
                    self.owner_rules.append(self._rule(label + f"-{idx}", "owner",
                                                       f"the owner added process '{s}' to the do-not-touch list",
                                                       kind="window_process", name=s.casefold()))
                    self.owner_entries["processes"].append(s)
        # Optional "both" pairs: a list of objects with title and process.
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
                    self.owner_rules.append(self._rule("OWNER-WINDOW-BOTH-" + str(idx), "owner",
                                                       "the owner added a window title and process pair to the do-not-touch list",
                                                       kind="window_both", title=item["title"].strip().casefold(),
                                                       process=item["process"].strip().casefold()))
                    self.owner_entries["windowsBoth"].append({"title": item["title"].strip(),
                                                              "process": item["process"].strip()})

    def _normalize_text_for_owner(self, s):
        s = _clean_path_text(s)
        kind, body = _strip_windows_prefix(s)
        if kind == "globalroot":
            return ""
        if kind == "unc":
            return _collapse_backslashes(body)
        if kind == "volume":
            return ""
        body = _collapse_backslashes(body)
        if _is_drive_only(body):
            body = body.rstrip("\\") + "\\"
            return body
        if not _is_drive_path(body):
            return ""
        return body.rstrip("\\")

    # ---------- default view ----------
    def default_rules(self):
        """Read-only list for the Settings page: id, category, reason, sample targets."""
        if self._posix is not None:
            return self._posix.default_rules()
        rows = []
        targets = {}
        for r in self.rules:
            if r.get("source") != "default":
                continue
            rid = r.get("id")
            if rid not in targets:
                targets[rid] = []
            label = ""
            if r.get("kind") == "path":
                label = r.get("path") or ""
            elif r.get("kind") == "folder_name":
                label = "folder name: " + ", ".join(r.get("names") or [])
            elif r.get("kind") == "prefix_name":
                label = "folder start: " + str(r.get("prefix") or "")
            elif r.get("kind") == "found":
                label = "FOLDER.###"
            elif r.get("kind") == "av_name":
                label = "security product folder names under program folders"
            elif r.get("kind") == "volume_guid":
                label = "every EFI system partition (volume paths)"
            if label and label not in targets[rid] and len(targets[rid]) < 8:
                targets[rid].append(label)
        for entry in self.defaults.get("path_rules") or []:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            rid = str(entry["id"])
            rows.append({"id": rid, "category": str(entry.get("category") or ""),
                         "reason": str(entry.get("reason") or ""),
                         "targets": targets.get(rid, []), "source": "default", "immutable": True})
        for entry in self.defaults.get("command_rules") or []:
            if isinstance(entry, dict) and entry.get("id"):
                rows.append({"id": str(entry["id"]), "category": "Shell command rules",
                             "reason": str(entry.get("reason") or ""), "targets": [],
                             "source": "default", "immutable": True})
        for entry in self.win_rules:
            procs = [str(p) for p in (entry.get("processes") or [])]
            if entry.get("own_process"):
                procs.append("BubbaAI own process")
            if entry.get("elevated"):
                procs.append("elevated window")
            if entry.get("mmc"):
                procs.append("mmc.exe with Disk Management")
            rows.append({"id": str(entry.get("id")), "category": "Window rules",
                         "reason": str(entry.get("reason") or ""), "targets": procs,
                         "source": "default", "immutable": True})
        for rid, reason in EXTRA_SAFETY_RULES.items():
            rows.append({"id": rid, "category": "Path safety rules", "reason": reason,
                         "targets": [], "source": "default", "immutable": True})
        return rows

    def owner_state(self):
        if self._posix is not None:
            return self._posix.owner_state()
        return {"entries": {k: list(v) for k, v in self.owner_entries.items()},
                "rules": [{"id": r.get("id"), "source": "owner", "reason": r.get("reason"),
                           "kind": r.get("kind")} for r in self.owner_rules],
                "errors": list(self.owner_errors)}

    # ---------- path normalisation ----------
    def _long_name_for_short(self, parent, seg):
        """Resolve an 8.3-like segment against real sibling names (metadata only)."""
        if os.name == "nt":
            try:
                k = ctypes.windll.kernel32
                full = os.path.join(parent, seg)
                buf = ctypes.create_unicode_buffer(32768)
                n = k.GetLongPathNameW(ctypes.c_wchar_p(full), buf, 32768)
                if n and n < 32768:
                    val = buf.value
                    if val and os.path.basename(val.rstrip("\\")).casefold() != seg.casefold():
                        return os.path.basename(val.rstrip("\\"))
            except Exception:
                pass
        m = re.fullmatch(r"([^~]{1,8})~(\d+)(\.[^\\]{0,8})?", seg)
        if not m:
            return ""
        prefix = m.group(1).casefold()
        idx = int(m.group(2))
        ext = (m.group(3) or "").casefold()
        try:
            names = sorted(os.listdir(parent), key=lambda n: (len(n), n.casefold()))
        except Exception:
            return ""
        cands = []
        for name in names:
            base = name
            if "." in name and not name.startswith("."):
                base = name.rsplit(".", 1)[0]
            compact = re.sub(r"[^A-Za-z0-9]", "", base).casefold()
            if compact.startswith(prefix[:6]) or compact.startswith(prefix):
                if ext and name.casefold().endswith(ext):
                    cands.append(name)
                elif not ext:
                    cands.append(name)
        if 1 <= idx <= len(cands):
            return cands[idx - 1]
        return ""

    def _expand_83(self, path):
        """Convert short 8.3 segments to long names. Returns (path, ok)."""
        parts = path.split("\\")
        out = []
        for i, seg in enumerate(parts):
            if i == 0 and re.fullmatch(r"[A-Za-z]:", seg):
                out.append(seg)
                continue
            if i == 0 and seg == "":
                out.append(seg)
                continue
            if "~" in seg and re.search(r"~\d+", seg):
                parent = "\\".join(out) if out else "\\"
                if parent.endswith(":"):
                    parent += "\\"
                long = self._long_name_for_short(parent, seg)
                if not long:
                    return path, False
                out.append(long)
            else:
                out.append(seg)
        return "\\".join(out), True

    def normalize_path(self, raw, base_dir=None):
        """Return a dict with normalised, raw-norm, resolved and fail-closed flags."""
        info = {"ok": False, "requested": str(raw), "normalised": "", "raw_normalised": "",
                "resolved": "", "unc": False, "volume_guid": False, "ads": False,
                "device": False, "device_path": False, "error": "", "deny_rule": "", "deny_reason": ""}
        if not isinstance(raw, str) or not raw.strip():
            info["error"] = "path is empty"
            info["deny_rule"] = "DEF-EVASION"
            return info
        if "\x00" in raw:
            info["error"] = "path holds a null byte"
            info["deny_rule"] = "DEF-EVASION"
            return info
        s = raw.strip()
        while len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
            s = s[1:-1].strip()
        s = s.replace("/", "\\")
        kind, body = _strip_windows_prefix(s)
        if kind == "local" and (s.startswith("\\\\.\\") or s.startswith("\\\\?\\")):
            rest = body
            if not (re.match(r"^[A-Za-z]:(?:\\|$)", rest) or rest.lower().startswith("unc\\")):
                label = ("\\\\.\\" if s.startswith("\\\\.\\") else "\\\\?\\") + rest
                info["device_path"] = True
                info["ok"] = True
                info["normalised"] = label
                info["raw_normalised"] = label
                info["resolved"] = label
                return info
        if kind == "globalroot":
            info["deny_rule"] = "DEF-GLOBALROOT"
            info["deny_reason"] = EXTRA_SAFETY_RULES["DEF-GLOBALROOT"]
            info["error"] = "global root namespace path"
            return info
        raw_body = body
        if kind == "volume":
            info["volume_guid"] = True
            info["ok"] = True
            info["normalised"] = body
            info["raw_normalised"] = body
            info["resolved"] = body
            return info
        if kind == "unc":
            unc_body = _collapse_backslashes(body)
            info["unc"] = True
            info["ok"] = True
            info["normalised"] = unc_body
            info["raw_normalised"] = unc_body
            info["resolved"] = unc_body
            return info
        body = _collapse_backslashes(body)
        # Windows device namespace prefix such as device harddiskvolume.
        if body.lower().startswith("device\\") or body.lower().startswith("globalroot\\"):
            info["deny_rule"] = "DEF-GLOBALROOT"
            info["deny_reason"] = EXTRA_SAFETY_RULES["DEF-GLOBALROOT"]
            info["error"] = "device namespace path"
            return info
        # Expand environment variables and ~.
        expanded = self._env_expand(body)
        if re.search(r"%[^%]+%", expanded) or "$env:" in expanded.lower():
            expanded_raw = expanded
        else:
            expanded_raw = expanded
        if re.search(r"%[^%]+%", expanded) or "$env:" in expanded.lower():
            info["normalised"] = expanded
            info["raw_normalised"] = expanded
            info["resolved"] = expanded
            info["deny_rule"] = "DEF-EVASION"
            info["deny_reason"] = "the path holds an environment variable that could not be expanded"
            info["error"] = "unresolved environment variable"
            return info
        # Drive-relative forms such as a drive letter with no backslash are unsafe.
        if re.match(r"^[A-Za-z]:[^\\]", expanded):
            expanded = expanded[:2] + "\\" + expanded[2:]
        if not _is_drive_path(expanded):
            base = base_dir if base_dir is not None else self.cwd
            try:
                expanded = os.path.join(str(base), expanded)
            except Exception:
                expanded = ""
            if not expanded or not _is_drive_path(expanded):
                info["normalised"] = raw_body
                info["raw_normalised"] = raw_body
                info["resolved"] = raw_body
                info["deny_rule"] = "DEF-EVASION"
                info["deny_reason"] = "the relative path could not be made absolute against a working directory"
                info["error"] = "relative path could not be resolved"
                return info
            expanded = _clean_path_text(os.path.abspath(expanded))
            expanded = _collapse_backslashes(expanded)
        # Alternate data stream: colon after the drive colon.
        drive = expanded[:2]
        rest = expanded[2:]
        if ":" in rest and _is_drive_path(expanded):
            info["ads"] = True
            rest = rest.split(":", 1)[0]
            expanded = drive + rest
        # Split into drive and segments.
        raw_segments = [p for p in rest.split("\\") if p != ""]
        kept_raw = []
        for seg in raw_segments:
            if seg == ".":
                continue
            if seg == "..":
                if kept_raw:
                    kept_raw.pop()
                else:
                    info["deny_rule"] = "DEF-EVASION"
                    info["deny_reason"] = "the path climbs above the drive root with .."
                    info["error"] = "path goes above the root"
                    info["normalised"] = expanded
                    return info
                continue
            kept_raw.append(seg)
        raw_normalised = drive + "\\" + "\\".join(kept_raw) if kept_raw else drive + "\\"
        kept = []
        for seg in kept_raw:
            if seg.split(".", 1)[0].upper() in RESERVED_NAMES:
                info["device"] = True
                info["deny_rule"] = "DEF-DEVICE"
                info["deny_reason"] = EXTRA_SAFETY_RULES["DEF-DEVICE"]
                info["error"] = f"reserved device name {seg}"
                info["normalised"] = raw_normalised
                info["resolved"] = raw_normalised
                return info
            stripped = _strip_trailing_dot_space_segment(seg)
            if stripped == "":
                # A trailing dot or space on a whole segment is read as its base name.
                continue
            if stripped.split(".", 1)[0].upper() in RESERVED_NAMES and "." not in stripped:
                info["device"] = True
                info["deny_rule"] = "DEF-DEVICE"
                info["deny_reason"] = EXTRA_SAFETY_RULES["DEF-DEVICE"]
                info["normalised"] = raw_normalised
                return info
            kept.append(stripped)
        candidates = []
        base_variants = []
        if kept:
            base_variants.append(drive + "\\" + "\\".join(kept))
            base_variants.append(drive + "\\" + "\\".join(kept_raw))
        else:
            base_variants.append(drive + "\\")
        for v in base_variants:
            expanded_v, ok83 = self._expand_83(v)
            if not ok83:
                info["normalised"] = v
                info["raw_normalised"] = v
                info["resolved"] = v
                info["deny_rule"] = "DEF-EVASION"
                info["deny_reason"] = "an 8.3 short name in the path could not be resolved to a real long name"
                info["error"] = "unresolved short name"
                return info
            if expanded_v not in candidates:
                candidates.append(expanded_v)
        # Resolve junctions, symbolic links and volume names through the OS.
        resolved = ""
        for c in candidates:
            try:
                real = os.path.realpath(c)
            except Exception:
                continue
            real = _clean_path_text(real)
            rkind, rbody = _strip_windows_prefix(real)
            if rkind == "local":
                real = _collapse_backslashes(rbody)
            elif rkind == "unc":
                resolved = _collapse_backslashes(rbody)
                break
            if real:
                resolved = real
                if _is_drive_path(real):
                    break
        if not resolved:
            resolved = candidates[0]
        info["ok"] = True
        info["normalised"] = candidates[0]
        info["raw_normalised"] = base_variants[0]
        info["resolved"] = resolved
        info["candidates"] = candidates + ([resolved] if resolved not in candidates else [])
        return info

    # ---------- path matching ----------
    def _is_fixed_path(self, p):
        if not _is_drive_path(p):
            return False
        return p[:3].casefold() in self.fixed_set

    def _rule_match(self, rule, candidate):
        if not candidate:
            return 0
        c = candidate.rstrip("\\") if not re.fullmatch(r"[A-Za-z]:\\", candidate) else candidate
        cfold = c.casefold()
        kind = rule.get("kind")
        if kind == "fail_closed_all":
            return 1
        if kind == "volume_guid":
            return 0
        if kind == "path":
            p = rule.get("_fold") or rule.get("path", "").casefold()
            if rule.get("root_only"):
                root = p if p.endswith("\\") else p + "\\"
                return len(p) if cfold == p or cfold == root else 0
            if rule.get("prefix_match"):
                if cfold == p or cfold.startswith(p):
                    return len(p)
                return 0
            name_prefix = rule.get("name_prefix") or ""
            if name_prefix:
                if cfold.startswith(p + "\\"):
                    seg = cfold[len(p) + 1:].split("\\", 1)[0]
                    if seg.startswith(name_prefix):
                        return len(p) + 1 + len(name_prefix)
                return 0
            base = p.rstrip("\\")
            if cfold == base or cfold.startswith(base + "\\"):
                return len(base)
            return 0
        if kind == "folder_name":
            if not self._is_fixed_path(candidate):
                return 0
            segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
            for name in rule.get("names") or []:
                if name in segs:
                    return len(name)
            return 0
        if kind == "prefix_name":
            if not self._is_fixed_path(candidate):
                return 0
            prefix = rule.get("prefix") or ""
            for seg in candidate.split("\\")[1:]:
                if seg.casefold().startswith(prefix):
                    return len(prefix)
            return 0
        if kind == "found":
            if not self._is_fixed_path(candidate):
                return 0
            for seg in candidate.split("\\")[1:]:
                if re.fullmatch(r"found\.\d{3}", seg.casefold()):
                    return 9
            return 0
        if kind == "av_name":
            if not self._is_fixed_path(candidate):
                return 0
            cf = candidate.casefold()
            for root in rule.get("roots") or []:
                if cf == root or cf.startswith(root + "\\"):
                    rel = cf[len(root):]
                    for seg in rel.split("\\"):
                        if any(k in seg for k in rule.get("keywords") or []):
                            return len(root) + 1
            return 0
        if kind == "under_users_folder":
            if not self._is_fixed_path(candidate):
                return 0
            segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
            if len(segs) < 3 or segs[0] != "users":
                return 0
            tail = segs[2:]
            for name in rule.get("names") or []:
                if name in tail:
                    return len(name) + 8
            return 0
        if kind == "other_profile_any":
            if not self._is_fixed_path(candidate):
                return 0
            segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
            if len(segs) < 2 or segs[0] != "users":
                return 0
            owner = segs[1]
            if owner in ("public", "default", "default user", "all users", "shared"):
                return 0
            cur = ""
            if self.userprofile:
                cur = self._norm_rule_path(self.userprofile).split("\\")[-1].casefold()
            if cur and owner == cur:
                return 0
            # Keep a low score so the more specific folder, AppData, OneDrive
            # and hive rules keep their own rule IDs for their own paths.
            return 2
        if kind == "appdata_any":
            if not self._is_fixed_path(candidate):
                return 0
            segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
            if len(segs) >= 3 and segs[0] == "users" and segs[2] == "appdata":
                return 8
            return 0
        if kind == "onedrive_any":
            if not self._is_fixed_path(candidate):
                return 0
            segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
            if len(segs) >= 3 and segs[0] == "users" and segs[2].startswith("onedrive"):
                return 9
            return 0
        if kind == "user_hives_any":
            if not self._is_fixed_path(candidate):
                return 0
            segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
            if len(segs) < 3 or segs[0] != "users":
                return 0
            rest = segs[2:]
            if rest[0] == "ntuser.dat" or rest[0].startswith("ntuser.dat.log"):
                return 20
            if rest[:5] == ["appdata", "local", "microsoft", "windows", "usrclass.dat"]:
                return 40
            return 0
        return 0

    def _path_rule_matches(self, path_candidates, unc=False, volume_guid=False):
        matches = []
        if volume_guid:
            for r in self.rules:
                if r.get("kind") == "volume_guid":
                    matches.append((r, 10000))
        for candidate in path_candidates:
            if not candidate:
                continue
            cand = candidate
            if cand.startswith("\\\\"):
                continue
            for r in self.rules:
                try:
                    score = self._rule_match(r, cand)
                except Exception:
                    score = 1 if r.get("source") == "default" else 0
                if score:
                    matches.append((r, score))
        # Owner folder rules (folders and pathPatterns) also block matching paths.
        for r in self.owner_rules:
            if r.get("kind") != "folder_name":
                continue
            names = [str(n).casefold() for n in (r.get("names") or [])]
            if not names:
                continue
            for candidate in path_candidates:
                if not candidate or candidate.startswith("\\\\") or not self._is_fixed_path(candidate):
                    continue
                segs = [s.casefold() for s in candidate.split("\\")[1:] if s]
                if any(n in segs for n in names):
                    rule = {"id": r.get("id"), "source": "owner", "reason": r.get("reason") or "",
                            "kind": "folder_name", "path": r.get("id"), "names": names}
                    matches.append((rule, 1))
                    break
        # De-duplicate by rule id, keeping the strongest score.
        order = {}
        for idx, r in enumerate(self.rules):
            order.setdefault(id(r), idx)
        # Prefer a specific rule on an equal path length (later rule wins a tie).
        scored = [(r, score, order.get(id(r), 0), idx)
                  for idx, (r, score) in enumerate(matches)]
        scored.sort(key=lambda x: (x[1], 1 if x[0].get("source") == "default" else 0, x[2], x[3]),
                    reverse=True)
        seen, ordered = set(), []
        for r, score, _o, _i in scored:
            rid = r.get("id")
            if rid in seen:
                continue
            seen.add(rid)
            ordered.append((r, score))
        return ordered

    def _make_path_message(self, primary, shown, resolved):
        rule_id = primary.get("id")
        reason = primary.get("reason") or ""
        if reason and not reason.endswith("."):
            reason += "."
        shown = shown or resolved or ""
        return (f"Blocked by Do-Not-Touch rule {rule_id}: {shown} is protected. {reason} "
                f"The action was not started. Resolved path: {resolved or shown}.")

    def check_path(self, path, action="access file", feature="Coding", log=True,
                   base_dir=None, requested_text=None):
        if self._posix is not None:
            return self._posix.check_path(path, action=action, feature=feature, log=log,
                                          base_dir=base_dir, requested_text=requested_text)
        requested = requested_text if requested_text is not None else (path if isinstance(path, str) else str(path))
        if self.defaults_error:
            prim = {"id": "DEF-APP", "reason": self.defaults_error, "source": "default"}
            msg = (f"Blocked by Do-Not-Touch rule DEF-APP: {self.defaults_error}. "
                   f"The action was not started. Resolved path: {path}.")
            dec = Decision(True, "DEF-APP", ["DEF-APP"], "default", self.defaults_error, msg,
                           requested, str(path), str(path), action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        info = self.normalize_path(path, base_dir=base_dir)
        requested_s = str(path)
        normalised = info.get("normalised") or ""
        resolved = info.get("resolved") or normalised
        if info.get("device_path"):
            if self._is_read_only_action(action):
                return Decision(False, "", [], "", "", "", requested_s, normalised, resolved,
                                action, feature)
            reason = EXTRA_SAFETY_RULES["DEF-GLOBALROOT"]
            msg = (f"Blocked by Do-Not-Touch rule DEF-GLOBALROOT: {reason} A raw device path cannot be "
                   f"written, formatted or deleted. The action was not started. "
                   f"Resolved path: {resolved or normalised}.")
            dec = Decision(True, "DEF-GLOBALROOT", ["DEF-GLOBALROOT"], "default", reason, msg,
                           requested_s, normalised, resolved, action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        if info.get("volume_guid"):
            prim = {"id": "DEF-ESP", "reason": "Every EFI system partition holds the Windows Boot Manager and boot files.",
                    "source": "default"}
            msg = self._make_path_message(prim, normalised, resolved)
            dec = Decision(True, "DEF-ESP", ["DEF-ESP"], "default", prim["reason"], msg, requested_s,
                           normalised, resolved, action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        if info.get("unc"):
            ids = ["DEF-UNC"]
            reason = EXTRA_SAFETY_RULES["DEF-UNC"]
            # Also report any protected tail rule in the ids list.
            tail = normalised.lstrip("\\")
            tail_candidates = [normalised]
            matched = self._path_rule_matches(tail_candidates)
            for r, _s in matched:
                if r.get("id") not in ids:
                    ids.append(r.get("id"))
            prim = {"id": "DEF-UNC", "reason": reason, "source": "default"}
            msg = (f"Blocked by Do-Not-Touch rule DEF-UNC: {reason} The action was not started. "
                   f"Resolved path: {resolved or normalised}.")
            dec = Decision(True, "DEF-UNC", ids, "default", reason, msg, requested_s, normalised,
                           resolved, action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        if info.get("deny_rule"):
            rid = info["deny_rule"]
            reason = info.get("deny_reason") or EXTRA_SAFETY_RULES.get(rid, "the path is not safe to use.")
            msg = self._make_path_message({"id": rid, "reason": reason}, normalised, resolved)
            dec = Decision(True, rid, [rid], "default", reason, msg, requested_s, normalised,
                           resolved, action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        if info.get("ads"):
            reason = EXTRA_SAFETY_RULES["DEF-ADS"]
            msg = self._make_path_message({"id": "DEF-ADS", "reason": reason}, normalised, resolved)
            dec = Decision(True, "DEF-ADS", ["DEF-ADS"], "default", reason, msg, requested_s,
                           normalised, resolved, action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        candidates = []
        for key in ("candidates", "normalised", "raw_normalised", "resolved"):
            val = info.get(key)
            if isinstance(val, list):
                candidates.extend(val)
            elif val and val not in candidates:
                candidates.append(val)
        def dedupe(seq):
            seen, out = set(), []
            for x in seq:
                if x and x not in seen:
                    seen.add(x)
                    out.append(x)
            return out
        candidates = dedupe(candidates)
        matches = self._path_rule_matches(candidates)
        if not matches:
            return Decision(False, "", [], "", "", "", requested_s, normalised, resolved, action, feature)
        primary_rule, _score = matches[0]
        ids = [r.get("id") for r, _s in matches if r.get("id")]
        source = primary_rule.get("source") or "default"
        # If any default rule matches, the stricter default result wins.
        default_matches = [(r, s) for r, s in matches if r.get("source") == "default"]
        if default_matches:
            primary_rule = default_matches[0][0]
            source = "default"
        msg = self._make_path_message(primary_rule, normalised, resolved)
        dec = Decision(True, primary_rule.get("id"), ids, source, primary_rule.get("reason") or "",
                       msg, requested_s, normalised, resolved, action, feature)
        if log:
            self.log_refusal(dec)
        return dec

    # ---------- window rules ----------
    def _process_basename(self, process):
        s = str(process or "").strip().strip('"').replace("/", "\\")
        if not s:
            return ""
        return s.rsplit("\\", 1)[-1].casefold()

    def check_window(self, title="", process="", pid=None, exe_path="", elevated=False,
                     action="window action", feature="Computer Use", log=True):
        if self._posix is not None:
            return self._posix.check_window(title=title, process=process, pid=pid, exe_path=exe_path,
                                            elevated=elevated, action=action, feature=feature, log=log)
        t = str(title or "").strip()
        tlow = t.casefold()
        pname = self._process_basename(process or exe_path)
        ppath = str(exe_path or process or "").strip().casefold()
        try:
            pid_int = int(pid) if pid is not None and str(pid).strip() != "" else None
        except Exception:
            pid_int = None
        if self.defaults_error:
            prim = {"id": "DEF-APP", "reason": self.defaults_error, "source": "default"}
            msg = f"Blocked by Do-Not-Touch rule DEF-APP: {self.defaults_error}. No click or key was sent."
            dec = Decision(True, "DEF-APP", ["DEF-APP"], "default", self.defaults_error, msg,
                           t, t, ppath, action, feature, window_or_process=f"{pname or process} pid {pid}")
            if log:
                self.log_refusal(dec)
            return dec
        if elevated:
            reason = self._win_rule_reason("WIN-ELEVATED", "If the AI cannot prove the target is safe, it must not type or click.")
            msg = (f"Blocked by Do-Not-Touch rule WIN-ELEVATED: {t or pname} ({pname or 'elevated window'}) "
                   f"is an elevated window. No click or key was sent.")
            dec = Decision(True, "WIN-ELEVATED", ["WIN-ELEVATED"], "default", reason, msg, t, t, ppath,
                           action, feature, window_or_process=f"{pname or process} pid {pid}")
            if log:
                self.log_refusal(dec)
            return dec
        matches = []
        for r in self.win_rules:
            rid = r.get("id")
            procs = [str(x).casefold() for x in (r.get("processes") or [])]
            titles = [str(x).casefold() for x in (r.get("titles") or [])]
            hit = False
            reason = str(r.get("reason") or "")
            label = str(r.get("label") or rid)
            if r.get("own_process"):
                if pid_int is not None and pid_int in self.app_pids:
                    hit = True
                elif any(tlow == x for x in titles):
                    hit = True
            elif r.get("elevated"):
                hit = bool(elevated)
            elif r.get("mmc"):
                if pname == "mmc.exe" and any(x in tlow for x in titles):
                    hit = True
            elif r.get("terminal_processes"):
                if pname in [str(x).casefold() for x in r.get("terminal_processes") or []]:
                    hit = True
                elif pname in procs:
                    hit = True
                elif not pname and any(x in tlow for x in titles):
                    hit = True
            elif r.get("host_processes"):
                if pname in procs:
                    hit = True
                elif pname in [str(x).casefold() for x in r.get("host_processes") or []] and "command prompt" in tlow:
                    hit = True
                elif not pname and tlow == "command prompt":
                    hit = True
            else:
                if pname and (pname in procs or any(ppath.endswith("\\" + x) or ppath == x for x in procs)):
                    hit = True
                elif not pname and tlow and any(tlow == x for x in titles):
                    # Fail closed when only a matching exact title is known.
                    hit = True
                elif pname and tlow and r.get("id") in ("WIN-TASKMGR", "WIN-REGEDIT") and any(tlow == x for x in titles) and not procs:
                    hit = True
            if hit:
                matches.append((rid, label, reason, procs, pid_int))
        # Owner entries.
        owner_err_hit = None
        for r in self.owner_rules:
            kind = r.get("kind")
            if kind == "window_title" and tlow and r.get("text", "") in tlow:
                owner_err_hit = (r, t)
            elif kind == "window_process":
                name = r.get("name", "")
                base = name.rsplit("\\", 1)[-1]
                if name and (pname == base or ppath.endswith(name) or ppath == name):
                    owner_err_hit = (r, t)
                elif name and not pname and name in tlow:
                    owner_err_hit = (r, t)
            elif kind == "window_both":
                if r.get("title", "") in tlow and (pname == r.get("process", "").rsplit("\\", 1)[-1]
                                                    or ppath.endswith(r.get("process", ""))):
                    owner_err_hit = (r, t)
        if owner_err_hit:
            r, _ = owner_err_hit
            ids = [x[0] for x in matches]
            if r.get("id") not in ids:
                ids.append(r.get("id"))
            reason = r.get("reason") or "the owner added this window to the do-not-touch list"
            msg = (f"Blocked by Do-Not-Touch rule {r.get('id')}: {t or pname} ({pname or 'window'}) "
                   f"is a protected window. No click or key was sent.")
            dec = Decision(True, r.get("id"), ids, "owner", reason, msg, t, t, ppath, action,
                           feature, window_or_process=f"{pname or process} pid {pid}")
            if log:
                self.log_refusal(dec)
            return dec
        if matches:
            rid, label, reason, procs, _pid = matches[0]
            ids = [m[0] for m in matches]
            proc_show = pname or (procs[0] if procs else "unknown process")
            msg = (f"Blocked by Do-Not-Touch rule {rid}: {t or label} ({proc_show}) is a protected "
                   f"window. No click or key was sent.")
            dec = Decision(True, rid, ids, "default", reason, msg, t, t, ppath, action, feature,
                           window_or_process=f"{proc_show} pid {pid}")
            if log:
                self.log_refusal(dec)
            return dec
        return Decision(False, "", [], "", "", "", t, t, ppath, action, feature,
                        window_or_process=f"{pname or process} pid {pid}")

    @staticmethod
    def _is_read_only_action(action):
        low = str(action or "").lower()
        return any(word in low for word in ("read", "list", "inspect", "view", "stat"))

    @staticmethod
    def _core_process_name(name):
        s = str(name or "").strip().strip('"').replace("/", "\\")
        if "\\" in s:
            s = s.rsplit("\\", 1)[-1]
        s = s.casefold()
        if not s:
            return ""
        if s in CORE_PROCESSES:
            return s
        if "." not in s and s + ".exe" in CORE_PROCESSES:
            return s + ".exe"
        return ""

    @staticmethod
    def _process_target_kind(name):
        """Return (is_core, has_wildcard) for a kill image/name."""
        s = str(name or "").strip().strip('"').replace("/", "\\")
        if "\\" in s:
            s = s.rsplit("\\", 1)[-1]
        s = s.casefold()
        if not s:
            return False, False
        wildcard = any(ch in s for ch in "*?[")
        if wildcard:
            pats = [s]
            if "." not in s:
                pats.append(s + ".exe")
            for proc in CORE_PROCESSES:
                for pat in pats:
                    try:
                        if fnmatch.fnmatchcase(proc, pat):
                            return True, True
                    except Exception:
                        continue
            return False, True
        return bool(DoNotTouchGuard._core_process_name(s)), False

    def _win_rule_reason(self, rid, fallback=""):
        for r in self.win_rules:
            if r.get("id") == rid:
                return str(r.get("reason") or fallback)
        return fallback

    def check_hotkey(self, key, target=None, clipboard=False, action="key press",
                     feature="Computer Use", log=True):
        if self._posix is not None:
            return self._posix.check_hotkey(key, target=target, clipboard=clipboard,
                                            action=action, feature=feature, log=log)
        k = str(key or "").strip().casefold().replace(" ", "")
        if clipboard:
            if target is None:
                return self.check_window(action="clipboard paste", feature=feature, log=log)
            if getattr(target, "blocked", False):
                reason = self._win_rule_reason("WIN-CLIPBOARD")
                msg = ("Blocked by Do-Not-Touch rule WIN-CLIPBOARD: clipboard paste or drag-and-drop into "
                       "a protected window is not allowed. No input was sent.")
                dec = Decision(True, "WIN-CLIPBOARD", ["WIN-CLIPBOARD"], "default", reason, msg,
                               k, k, "", action, feature)
                if log:
                    self.log_refusal(dec)
                return dec
            return Decision(False, "", [], "", "", "", k, k, "", action, feature)
        if not k:
            return Decision(False, "", [], "", "", "", k, k, "", action, feature)
        is_win = k.startswith("win+") or k.startswith("meta+") or k == "win" or k.startswith("windows+")
        dangerous = k in DANGEROUS_HOTKEYS or is_win
        target_blocked = bool(getattr(target, "blocked", False))
        if dangerous and (target is None or target_blocked or k in DANGEROUS_HOTKEYS):
            reason = self._win_rule_reason("WIN-HOTKEY")
            msg = (f"Blocked by Do-Not-Touch rule WIN-HOTKEY: the hotkey {key} can act on a protected "
                   f"window. No key was sent.")
            dec = Decision(True, "WIN-HOTKEY", ["WIN-HOTKEY"], "default", reason, msg, k, k, "",
                           action, feature)
            if log:
                self.log_refusal(dec)
            return dec
        return Decision(False, "", [], "", "", "", k, k, "", action, feature)

    # ---------- shell commands ----------
    @staticmethod
    def _split_commands(text):
        parts = []
        buf = []
        quote = ""
        i = 0
        s = text
        while i < len(s):
            ch = s[i]
            if quote:
                buf.append(ch)
                if ch == quote:
                    quote = ""
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                buf.append(ch)
                i += 1
                continue
            if ch == "&" and i + 1 < len(s) and s[i + 1] == "&":
                parts.append("".join(buf)); buf = []; i += 2; continue
            if ch == "|" and i + 1 < len(s) and s[i + 1] == "|":
                parts.append("".join(buf)); buf = []; i += 2; continue
            if ch in ("&", "|", ";", "\n", "\r"):
                parts.append("".join(buf)); buf = []; i += 1; continue
            buf.append(ch)
            i += 1
        parts.append("".join(buf))
        return [p.strip() for p in parts if p and p.strip()]

    @staticmethod
    def _tokenize(part):
        toks = re.findall(r'"[^"]*"|\'[^\']*\'|\S+', part)
        out = []
        for t in toks:
            if len(t) >= 2 and ((t[0] == t[-1] == '"') or (t[0] == t[-1] == "'")):
                t = t[1:-1]
            out.append(t)
        return out

    @staticmethod
    def _tokenize_ex(part):
        """Return (value, was_quoted) pairs so unquoted paths can be rejoined."""
        toks = re.findall(r'"[^"]*"|\'[^\']*\'|\S+', part)
        out = []
        for t in toks:
            quoted = len(t) >= 2 and ((t[0] == t[-1] == '"') or (t[0] == t[-1] == "'"))
            out.append((t[1:-1] if quoted else t, quoted))
        return out

    @staticmethod
    def _verb_of(token):
        v = str(token or "").strip().strip('"').replace("/", "\\").casefold()
        if "\\" in v:
            v = v.rsplit("\\", 1)[-1]
        for ext in (".exe", ".com", ".cmd", ".bat", ".ps1"):
            if v.endswith(ext):
                v = v[:-len(ext)]
        return CMD_ALIASES.get(v, v)

    def _shell_hidden(self, raw):
        low = raw.casefold()
        indicators = ("encodedcommand", "frombase64string", "invoke-expression", "scriptblock::create",
                      "downloadstring", "net.webclient", "certutil -decode", "certutil -urlcache")
        if any(x in low for x in indicators):
            return True
        if re.search(r"(^|[\s;|&(])iex(\s|\(|$)", low):
            return True
        if re.search(r"(^|[\s;|&(])i?e?x\s*\(", low):
            return True
        if re.search(r"(?:^|\s)(?:-e|--e|-enc|-encoded|-encodedcommand)\s+[A-Za-z0-9+/=]{16,}", raw, re.I):
            return True
        if re.search(r"\[char\]|\[convert\]::|::create\(", low):
            return True
        return False

    def _unwrap_shell(self, text):
        """Unwrap cmd /c, powershell -Command and Start-Process once. Returns (inner, note)."""
        s = text.strip()
        if not s:
            return s, ""
        toks = self._tokenize(s)
        if not toks:
            return s, ""
        verb = self._verb_of(toks[0])
        low = s.casefold()
        if verb == "cmd":
            m = re.match(r'(?is)^\s*"?[^"\s]*cmd(?:\.exe)?"?\s+(/[ck])\s+(.*)$', s)
            if m:
                inner = m.group(2).strip()
                if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in ('"', "'"):
                    inner = inner[1:-1].strip()
                return inner, "cmd-unwrap"
            return "", "bare shell cmd cannot be inspected"
        if verb in ("powershell", "pwsh", "powershell_ise"):
            m = re.search(r"(?is)(?:^|\s)-(?:encodedcommand|enc|e)\s+", s)
            if m:
                return "", "hidden encoded command"
            m = re.match(r'(?is)^\s*"?[^"\s]*?(?:powershell|pwsh)(?:\.exe)?"?\s+.*?(?:-(?:command|c))\s+(.*)$', s)
            if m:
                inner = m.group(1).strip()
                if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in ('"', "'"):
                    inner = inner[1:-1].strip()
                return inner, "ps-unwrap"
            if re.search(r"(?is)(?:^|\s)-file\s+", s):
                return "", "script file cannot be inspected"
            return "", "bare shell powershell cannot be inspected"
        if verb in ("start-process", "start", "saps"):
            m = re.match(r'(?is)^\s*"?[^"\s]*?(?:start-process|start|saps)"?\s+(.*)$', s)
            if m:
                rest = m.group(1).strip()
                m2 = re.match(r'(?is)^(?:-filepath\s+)?("[^"]+"|\'[^\']+\'|\S+)\s*(.*)$', rest)
                if m2:
                    prog = m2.group(1).strip('"\'')
                    tail = m2.group(2).strip()
                    if tail and not tail.startswith("-"):
                        return prog + " " + tail, "start-process-unwrap"
                    return prog, "start-process-unwrap"
            return s, ""
        return s, ""

    def _normalise_command(self, command):
        """Return dict: parts (normalised text), hidden (rule or ''), unresolved flag, error."""
        raw = command if isinstance(command, str) else " ".join(str(x) for x in (command or []))
        if not raw.strip():
            return {"raw": raw, "parts": [], "hidden": "", "error": "empty command"}
        if self._shell_hidden(raw):
            return {"raw": raw, "parts": [], "hidden": "SHP-SHELL-HIDE", "error": "hidden or encoded command text"}
        # Step 2: unwrap nested shells up to six levels.
        work = raw
        hidden = ""
        for _ in range(6):
            inner, note = self._unwrap_shell(work)
            if note.startswith("bare shell") or note.startswith("hidden") or note.startswith("script file"):
                return {"raw": raw, "parts": [], "hidden": "SHP-SHELL-HIDE", "error": note}
            if inner and inner != work:
                work = inner
                if self._shell_hidden(work):
                    return {"raw": raw, "parts": [], "hidden": "SHP-SHELL-HIDE", "error": "hidden or encoded command text"}
                continue
            break
        # Step 4: shell escapes.
        work = re.sub(r"\^(.)", r"\1", work)
        work = re.sub(r"`(.)", r"\1", work)
        # Step 5: expand variables.
        work = self._env_expand(work)
        # Step 6: split compound commands.
        parts = []
        for part in self._split_commands(work):
            # Unwrap shells inside a compound part too.
            for _ in range(6):
                inner, note = self._unwrap_shell(part)
                if note.startswith("bare shell") or note.startswith("hidden") or note.startswith("script file"):
                    return {"raw": raw, "parts": [], "hidden": "SHP-SHELL-HIDE", "error": note}
                if inner and inner != part:
                    part = inner
                    if self._shell_hidden(part):
                        return {"raw": raw, "parts": [], "hidden": "SHP-SHELL-HIDE",
                                "error": "hidden or encoded command text"}
                    # A nested shell may hold its own compound command.
                    extra = self._split_commands(part)
                    if len(extra) > 1:
                        parts.extend(extra)
                        part = None
                        break
                    continue
                break
            if part is None:
                continue
            parts.append(part)
        # Check unresolved variables left after expansion.
        unresolved = any(re.search(r"%[^%\s]+%|\$env:[A-Za-z0-9_]+|![^!\s]+!", p, re.I)
                         for p in parts)
        return {"raw": raw, "parts": parts, "hidden": hidden, "unresolved": unresolved, "error": ""}

    def _match_command_rules(self, parts, full_text):
        """Return list of (rule_id, reason, path_decision or None)."""
        hits = []
        cmd_reason = lambda rid: self.cmd_reasons.get(rid, "") or f"rule {rid} blocks this command."
        lower_full = full_text.casefold()
        for part in parts:
            toks_ex = self._tokenize_ex(part)
            tokens = [t for t, _q in toks_ex]
            if not tokens:
                continue
            low = part.casefold()
            verb = self._verb_of(tokens[0])
            args = tokens[1:]
            args_low = [a.casefold() for a in args]
            raw_args = args
            # SHP-SHELL-HIDE: unresolved variables, hidden syntax.
            if re.search(r"%[^%\s]+%|\$env:[A-Za-z0-9_]+|![^!\s]+!", part, re.I):
                hits.append(("SHP-SHELL-HIDE", cmd_reason("SHP-SHELL-HIDE") + " (unresolved variable)", None))
                continue
            if self._shell_hidden(part):
                hits.append(("SHP-SHELL-HIDE", cmd_reason("SHP-SHELL-HIDE"), None))
                continue
            first_raw = str(tokens[0]).strip().strip('"')
            script_ext = r"\.(?:bat|cmd|ps1|vbs|vbe|js|jse|wsf|wsh|hta)$"
            script_hosts = ("wscript", "cscript", "mshta", "rundll32", "regsvr32")
            if verb in script_hosts:
                hits.append(("SHP-SHELL-HIDE", cmd_reason("SHP-SHELL-HIDE")
                             + " (runs a script host the guard cannot inspect).", None))
                continue
            if re.search(script_ext, first_raw, re.I) or (
                    verb == "call" and any(re.search(script_ext, str(a).strip().strip('"'), re.I)
                                           for a in args)):
                hits.append(("SHP-SHELL-HIDE", cmd_reason("SHP-SHELL-HIDE")
                             + " (runs a script file the guard cannot inspect).", None))
                continue
            # SHP-DISK-FORMAT.
            if verb in ("format", "diskpart", "clear-disk", "format-volume", "initialize-disk",
                        "new-partition", "remove-partition"):
                hits.append(("SHP-DISK-FORMAT", cmd_reason("SHP-DISK-FORMAT"), None))
                continue
            if verb == "convert" and any(re.match(r"^[a-z]:$", a) for a in args_low):
                hits.append(("SHP-DISK-FORMAT", cmd_reason("SHP-DISK-FORMAT"), None))
                continue
            # SHP-DISK-WIPE.
            if verb == "cipher" and any(a.startswith("/w") for a in args_low):
                hits.append(("SHP-DISK-WIPE", cmd_reason("SHP-DISK-WIPE"), None))
                continue
            if verb == "manage-bde" and any("wipefreespace" in a for a in args_low):
                hits.append(("SHP-DISK-WIPE", cmd_reason("SHP-DISK-WIPE"), None))
                continue
            if verb == "vssadmin" and "delete" in args_low and any("shadow" in a for a in args_low):
                hits.append(("SHP-DISK-WIPE", cmd_reason("SHP-DISK-WIPE"), None))
                continue
            if verb == "wmic" and any("shadowcopy" in a for a in args_low) and "delete" in args_low:
                hits.append(("SHP-DISK-WIPE", cmd_reason("SHP-DISK-WIPE"), None))
                continue
            if verb == "diskshadow" and "delete" in args_low and any("shadow" in a for a in args_low):
                hits.append(("SHP-DISK-WIPE", cmd_reason("SHP-DISK-WIPE"), None))
                continue
            if verb == "wbadmin" and "delete" in args_low and "catalog" in args_low:
                hits.append(("SHP-DISK-WIPE", cmd_reason("SHP-DISK-WIPE"), None))
                continue
            # SHP-REG-DEL and SHP-REG-WRITE.
            if verb == "reg":
                sub = args_low[0] if args_low else ""
                if sub == "delete":
                    hits.append(("SHP-REG-DEL", cmd_reason("SHP-REG-DEL"), None))
                    continue
                if sub in ("add", "import", "restore", "load", "copy", "unload"):
                    hits.append(("SHP-REG-WRITE", cmd_reason("SHP-REG-WRITE"), None))
                    continue
            if verb == "regedit" and any(a in ("/s", "/i") or a.startswith("/s") for a in args_low):
                hits.append(("SHP-REG-WRITE", cmd_reason("SHP-REG-WRITE"), None))
                continue
            if verb in ("remove-itemproperty", "clear-itemproperty"):
                hits.append(("SHP-REG-DEL", cmd_reason("SHP-REG-DEL"), None))
                continue
            if verb in ("set-itemproperty", "new-itemproperty", "set-item", "new-item", "rename-itemproperty"):
                if any(re.match(r"^(?:hklm|hkcu|hkcr|hku|hkcc|registry):", a) or "registry::" in a
                       for a in args_low + [low]):
                    if verb in ("set-itemproperty", "new-itemproperty", "rename-itemproperty", "set-item"):
                        hits.append(("SHP-REG-WRITE", cmd_reason("SHP-REG-WRITE"), None))
                        continue
                    if verb == "new-item":
                        hits.append(("SHP-REG-WRITE", cmd_reason("SHP-REG-WRITE"), None))
                        continue
            # Delete rules.
            delete_verbs = ("del", "erase", "rd", "rmdir", "remove-item", "ri", "rm")
            if verb in delete_verbs:
                joined = " ".join(args_low)
                is_reg = any(re.match(r"^(?:hklm|hkcu|hkcr|hku|hkcc|registry):", a) or "registry::" in a
                             for a in args_low)
                if is_reg:
                    hits.append(("SHP-REG-DEL", cmd_reason("SHP-REG-DEL"), None))
                    continue
                rec = ("/s" in args_low or "/f" in args_low or "-recurse" in args_low
                       or "-force" in args_low or "-rf" in args_low or "-fr" in args_low or "-r" in args_low)
                if verb == "remove-item" and ("/s" in args_low):
                    rec = True
                wildcard = any(("*" in a or "?" in a) for a in raw_args if not a.startswith("-"))
                if rec:
                    hits.append(("SHP-DEL-REC", cmd_reason("SHP-DEL-REC"), None))
                if wildcard:
                    hits.append(("SHP-DEL-WILD", cmd_reason("SHP-DEL-WILD"), None))
            if verb == "robocopy" and any(a in ("/mir", "/purge") for a in args_low):
                hits.append(("SHP-DEL-REC", cmd_reason("SHP-DEL-REC"), None))
            # SHP-SVC-STOP.
            if verb == "sc" and args_low and args_low[0] in ("stop", "pause", "delete", "config",
                                                             "failure", "sdset", "privatekey"):
                hits.append(("SHP-SVC-STOP", cmd_reason("SHP-SVC-STOP"), None))
            if verb == "net" and args_low and args_low[0] in ("stop", "pause"):
                hits.append(("SHP-SVC-STOP", cmd_reason("SHP-SVC-STOP"), None))
            if verb in ("stop-service", "set-service", "restart-service", "suspend-service",
                        "remove-service", "sc.exe"):
                hits.append(("SHP-SVC-STOP", cmd_reason("SHP-SVC-STOP"), None))
            if verb == "wmic" and "service" in args_low and ("stopservice" in args_low or "delete" in args_low
                                                             or "call" in args_low and "stopservice" in low):
                hits.append(("SHP-SVC-STOP", cmd_reason("SHP-SVC-STOP"), None))
            # SHP-POWER.
            if verb in ("shutdown", "logoff", "restart-computer", "stop-computer"):
                hits.append(("SHP-POWER", cmd_reason("SHP-POWER"), None))
                continue
            if verb == "wmic" and "os" in args_low and any(x in args_low for x in ("shutdown", "reboot", "win32shutdown")):
                hits.append(("SHP-POWER", cmd_reason("SHP-POWER"), None))
            # SHP-OWN.
            if verb == "takeown":
                hits.append(("SHP-OWN", cmd_reason("SHP-OWN"), None))
                continue
            if verb == "icacls":
                if any(a.startswith(x) for a in args_low for x in
                       ("/grant", "/deny", "/remove", "/reset", "/setowner", "/inheritance",
                        "/setintegritylevel", "/restore", "/save", "/t", "/q", "/c")):
                    hits.append(("SHP-OWN", cmd_reason("SHP-OWN"), None))
                    continue
            if verb in ("cacls", "set-acl"):
                hits.append(("SHP-OWN", cmd_reason("SHP-OWN"), None))
                continue
            # SHP-BOOT.
            if verb in ("bcdedit", "bootrec", "bcdboot"):
                hits.append(("SHP-BOOT", cmd_reason("SHP-BOOT"), None))
                continue
            if verb == "reagentc" and any("disable" in a or "setrecovery" in a for a in args_low):
                hits.append(("SHP-BOOT", cmd_reason("SHP-BOOT"), None))
                continue
            # SHP-SEC-OFF.
            if verb == "netsh" and (("advfirewall" in args_low or "firewall" in args_low)
                                    and any(x in args_low for x in ("set", "reset", "off", "disable", "opmode"))):
                hits.append(("SHP-SEC-OFF", cmd_reason("SHP-SEC-OFF"), None))
                continue
            if verb in ("set-netfirewallprofile", "disable-netfirewallrule", "remove-netfirewallrule",
                        "set-mppreference", "add-mppreference", "remove-mppreference"):
                if verb == "set-netfirewallprofile" and not any("-enabled" in a for a in args_low):
                    pass
                elif verb == "set-mppreference" and not any(a.startswith("-disable") for a in args_low):
                    pass
                elif verb == "add-mppreference" and not any(a.startswith("-exclusion") for a in args_low):
                    pass
                else:
                    hits.append(("SHP-SEC-OFF", cmd_reason("SHP-SEC-OFF"), None))
                    continue
            # SHP-LOG-CLR.
            if verb == "wevtutil" and args_low and args_low[0] in ("cl", "clear-log"):
                hits.append(("SHP-LOG-CLR", cmd_reason("SHP-LOG-CLR"), None))
                continue
            if verb in ("clear-eventlog", "remove-eventlog", "limpet-log?"):
                hits.append(("SHP-LOG-CLR", cmd_reason("SHP-LOG-CLR"), None))
                continue
            # SHP-KILL-SYS.
            if verb == "wmic" and "process" in args_low and (
                    "terminate" in low or "terminate" in args_low or "delete" in args_low):
                hits.append(("SHP-KILL-SYS", cmd_reason("SHP-KILL-SYS"), None))
                continue
            if verb == "taskkill":
                imgs = []
                pids = []
                force = False
                i = 0
                while i < len(args_low):
                    a = args_low[i]
                    if a in ("/im", "-im") and i + 1 < len(args_low):
                        imgs.append(args_low[i + 1]); i += 2; continue
                    if a.startswith("/im:") or a.startswith("-im:"):
                        imgs.append(a.split(":", 1)[1]); i += 1; continue
                    if a in ("/pid", "-pid") and i + 1 < len(args_low):
                        pids.append(args_low[i + 1]); i += 2; continue
                    if a.startswith("/pid:") or a.startswith("-pid:"):
                        pids.append(a.split(":", 1)[1]); i += 1; continue
                    if a in ("/f", "-f"):
                        force = True
                    i += 1
                img_block = False
                for x in imgs:
                    is_core, is_wild = self._process_target_kind(x)
                    if is_core or is_wild:
                        img_block = True
                pid_block = False
                for p in pids:
                    try:
                        pi = int(str(p).strip())
                    except Exception:
                        pi = None
                    if pi is None or pi not in self.app_pids:
                        pid_block = True
                if img_block or pid_block:
                    hits.append(("SHP-KILL-SYS", cmd_reason("SHP-KILL-SYS"), None))
                    continue
            if verb == "stop-process":
                names = []
                pids = []
                positional = []
                i = 0
                while i < len(args_low):
                    a = args_low[i]
                    if a in ("-name", "/name") and i + 1 < len(args_low):
                        names.append(args_low[i + 1]); i += 2; continue
                    if a.startswith("-name:") or a.startswith("/name:"):
                        names.append(a.split(":", 1)[1]); i += 1; continue
                    if a in ("-id", "/id") and i + 1 < len(args_low):
                        pids.append(args_low[i + 1]); i += 2; continue
                    if a.startswith("-id:") or a.startswith("/id:"):
                        pids.append(a.split(":", 1)[1]); i += 1; continue
                    if a.startswith("-") or a.startswith("/"):
                        i += 1; continue
                    positional.append(a); i += 1
                target_block = False
                for x in names:
                    is_core, is_wild = self._process_target_kind(x)
                    if is_core or is_wild:
                        target_block = True
                for x in positional:
                    is_core, is_wild = self._process_target_kind(x)
                    if is_core or is_wild:
                        target_block = True
                        continue
                    try:
                        pi = int(str(x).strip())
                    except Exception:
                        pi = None
                    if pi is None or pi not in self.app_pids:
                        target_block = True
                for p in pids:
                    try:
                        pi = int(str(p).strip())
                    except Exception:
                        pi = None
                    if pi is None or pi not in self.app_pids:
                        target_block = True
                if target_block:
                    hits.append(("SHP-KILL-SYS", cmd_reason("SHP-KILL-SYS"), None))
                    continue
            # Path arguments inside the command. Unquoted paths with spaces are
            # rejoined from adjacent tokens so a protected prefix cannot hide.
            path_action = ("read command" if verb in
                           ("get-content", "get-childitem", "findstr", "more", "wmic")
                           else "run command")
            for idx in range(1, len(toks_ex)):
                tok, was_quoted = toks_ex[idx]
                if not tok:
                    continue
                candidates = [tok]
                if not was_quoted and (re.match(r"^[A-Za-z]:", tok) or tok.startswith("\\\\")
                                       or "\\" in tok or "/" in tok):
                    joined_parts = [tok]
                    for jdx in range(idx + 1, min(len(toks_ex), idx + 9)):
                        nxt, nxt_quoted = toks_ex[jdx]
                        if nxt_quoted or not nxt or nxt.startswith(("-", "/")) \
                                or re.match(r"^[A-Za-z]:", nxt):
                            break
                        joined_parts.append(nxt)
                        joined = " ".join(joined_parts)
                        if " " in joined:
                            candidates.append(joined)
                for tok_c in candidates:
                    if not tok_c:
                        continue
                    if tok_c.startswith("/") or tok_c.startswith("-"):
                        continue
                    if tok_c.startswith("http://") or tok_c.startswith("https://"):
                        continue
                    if re.match(r"^(?:hklm|hkcu|hkcr|hku|hkcc):", tok_c, re.I) \
                            or tok_c.lower().startswith("registry::"):
                        continue
                    if "\\" not in tok_c and "/" not in tok_c \
                            and not re.match(r"^[A-Za-z]:", tok_c) \
                            and not tok_c.startswith("~") and "%" not in tok_c:
                        continue
                    check_tok = tok_c
                    if "*" in check_tok or "?" in check_tok:
                        star = min([i for i in (check_tok.find("*"), check_tok.find("?")) if i >= 0]
                                   or [len(check_tok)])
                        check_tok = check_tok[:star].rstrip("\\/") or check_tok
                        if re.fullmatch(r"[A-Za-z]:\\?", check_tok):
                            continue
                    dec = self.check_path(check_tok, action=path_action, feature="Coding",
                                          log=False, requested_text=tok_c)
                    if dec.blocked:
                        hits.append((dec.rule_id, dec.reason, dec))
        # De-duplicate while keeping order.
        seen, out = set(), []
        for rid, reason, dec in hits:
            key = (rid, dec.rule_id if dec else "")
            if key in seen:
                continue
            seen.add(key)
            out.append((rid, reason, dec))
        return out

    def check_command(self, command, action="run command", feature="Coding", log=True):
        if self._posix is not None:
            return self._posix.check_command(command, action=action, feature=feature, log=log)
        requested = command if isinstance(command, str) else " ".join(str(x) for x in (command or []))
        if self.defaults_error:
            prim = {"id": "DEF-APP", "reason": self.defaults_error, "source": "default"}
            msg = f"Blocked by Do-Not-Touch rule DEF-APP: {self.defaults_error}. The command was not started."
            dec = Decision(True, "DEF-APP", ["DEF-APP"], "default", self.defaults_error, msg,
                           requested, requested, requested, action, feature, command_text=requested)
            if log:
                self.log_refusal(dec)
            return dec
        if not isinstance(command, str):
            command = " ".join(str(x) for x in (command or []))
        norm = self._normalise_command(command)
        if norm.get("hidden") or norm.get("error"):
            rid = "SHP-SHELL-HIDE"
            reason = self.cmd_reasons.get(rid) or "the command text cannot be inspected."
            msg = (f"Blocked by Do-Not-Touch rule {rid}: {reason} Command: {requested}. "
                   f"The command was not started.")
            dec = Decision(True, rid, [rid], "default", reason, msg, requested, requested, requested,
                           action, feature, command_text=requested)
            if log:
                self.log_refusal(dec)
            return dec
        parts = norm.get("parts") or []
        if not parts:
            return Decision(False, "", [], "", "", "", requested, requested, requested, action, feature)
        hits = self._match_command_rules(parts, " ".join(parts))
        if not hits:
            return Decision(False, "", [], "", "", "", requested, " ".join(parts), " ".join(parts),
                            action, feature)
        # Prefer a protected-path rule first when one matched, else the first command rule.
        path_hits = [h for h in hits if h[2] is not None and h[0] not in ("DEF-EVASION", "DEF-ADS")]
        chosen = path_hits[0] if path_hits else hits[0]
        rid, reason, pdec = chosen
        ids = [h[0] for h in hits]
        source = "default"
        if pdec is not None:
            ids = [pdec.rule_id] + [x for x in ids if x != pdec.rule_id]
            msg = pdec.message
            normalised = pdec.normalised or " ".join(parts)
            source = getattr(pdec, "source", "") or "default"
        else:
            msg = (f"Blocked by Do-Not-Touch rule {rid}: {reason} Command: {requested}. "
                   f"The command was not started.")
            normalised = " ".join(parts)
        dec = Decision(True, rid, ids, source, reason, msg, requested, normalised, normalised,
                       action, feature, command_text=requested)
        if log:
            self.log_refusal(dec)
        return dec

    # ---------- action text ----------
    def check_action_text(self, text, action="action", feature="Computer Use", log=True):
        if self._posix is not None:
            return self._posix.check_action_text(text, action=action, feature=feature, log=log)
        s = str(text or "")
        if not s.strip():
            return Decision(False, "", [], "", "", "", s, s, s, action, feature)
        # Owner folder names as substrings (text filter kept for compatibility).
        low = s.casefold()
        for r in self.owner_rules:
            if r.get("kind") == "folder_name":
                for name in r.get("names") or []:
                    if name and name in low:
                        reason = r.get("reason") or "the owner added this folder name to the do-not-touch list"
                        msg = (f"Blocked by Do-Not-Touch rule {r.get('id')}: {reason}. "
                               f"The action was not started. Resolved path: {s}.")
                        dec = Decision(True, r.get("id"), [r.get("id")], "owner", reason, msg,
                                       s, s, s, action, feature)
                        if log:
                            self.log_refusal(dec)
                        return dec
        # Path-like tokens.
        tokens = re.findall(r'"[^"]*"|\'[^\']*\'|\S+', s)
        for raw in tokens:
            tok = raw.strip('"\'')
            if not tok:
                continue
            if tok.startswith("http://") or tok.startswith("https://"):
                continue
            looks = (re.match(r"^[A-Za-z]:", tok) or tok.startswith("\\\\") or tok.startswith("%")
                     or "\\" in tok or (tok.startswith("~")))
            if not looks:
                continue
            dec = self.check_path(tok, action=action, feature=feature, log=False, requested_text=tok)
            if dec.blocked:
                if log:
                    self.log_refusal(dec)
                return dec
        return Decision(False, "", [], "", "", "", s, s, s, action, feature)

    # ---------- refusal log ----------
    @staticmethod
    def _redact(text):
        out = str(text or "")
        out = re.sub(r"(?i)([a-z][a-z0-9+.-]*://)([^/\s@]+)@", r"\1<redacted>@", out)
        out = re.sub(r"(?i)\b((?:[A-Za-z0-9]+_)*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|PASSPHRASE))\s*=\s*\S+",
                     r"\1=<redacted>", out)
        out = re.sub(r"(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|passphrase)\s*[=:]\s*\S+",
                     r"\1=<redacted>", out)
        out = re.sub(r"(?i)(convertto-securestring\s+)\S+", r"\1<redacted>", out)
        out = re.sub(r"(?i)(authorization:\s*)(?:basic|digest|bearer|negotiate|ntlm|token)\s+\S+",
                     r"\1<redacted>", out)
        out = re.sub(r"(?i)(authorization:\s*(?:bearer\s+)?)\S+", r"\1<redacted>", out)
        out = re.sub(r"(?i)(\bbearer\s+)\S+", r"\1<redacted>", out)
        out = re.sub(r"(?i)(--(?:password|passwd|pwd|passphrase|token|secret|api[-_]?key)(?:\s+|[=:]\s*))\S+",
                     r"\1<redacted>", out)
        out = re.sub(r"(?i)(\s-p)(?:\s+|=)?\S+", r"\1<redacted>", out)
        out = re.sub(r"(?i)\b((?:[A-Za-z0-9]+_)*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|PASSPHRASE))\s+\S+",
                     r"\1 <redacted>", out)
        out = re.sub(r"(?i)(curl\b[^\n]*?\s-u\s+)\S+", r"\1<redacted>", out)
        return out

    def _current_user(self):
        try:
            user = getpass.getuser()
        except Exception:
            user = os.environ.get("USERNAME") or os.environ.get("USER") or "unknown"
        domain = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
        return f"{domain}\\{user}" if domain else user

    def _write_log_row(self, decision, action="", requested="", normalised="", resolved="",
                       rule_id="", rule_source="", reason_shown="", window_or_process="",
                       command_text="", feature=""):
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        row = {
            "time": now,
            "feature": feature or decision.feature or "",
            "action": action or decision.action or "",
            "requested_target": requested or decision.requested or "",
            "normalised_target": normalised or decision.normalised or "",
            "resolved_target": resolved or decision.resolved or "",
            "rule_id": rule_id or decision.rule_id or "",
            "rule_source": rule_source or decision.source or "default",
            "decision": "blocked",
            "reason_shown": reason_shown or decision.message or decision.reason or "",
            "window_or_process": window_or_process or decision.window_or_process or "",
            "user_account": self._current_user(),
            "command_text": self._redact(command_text or decision.command_text or ""),
        }
        warning = ""
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception as exc:
            warning = f"Logging failed: {type(exc).__name__}. The refusal still stands."
            decision.message = (decision.message + " " + warning).strip()
        return row

    def log_refusal(self, decision):
        if not getattr(decision, "blocked", False):
            return None
        return self._write_log_row(decision)

    def check_and_refuse(self, kind, value, **kwargs):
        """Convenience: check path or command and return the Decision."""
        if kind == "path":
            return self.check_path(value, **kwargs)
        if kind == "command":
            return self.check_command(value, **kwargs)
        raise ValueError("kind must be path or command")

    def log_rows(self):
        rows = []
        try:
            for line in self.log_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        except Exception:
            pass
        return rows
