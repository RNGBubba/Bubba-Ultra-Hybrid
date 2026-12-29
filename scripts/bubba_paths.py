#!/usr/bin/env python3
"""One root paths loader for BubbaAI. Reads config/paths.json.

The root may be on any drive. Every other folder key is either a folder name
relative to the root or a full path. No script or config hardcodes a drive.
Set BUBBA_ROOT in the environment to override the root for tests.
"""
import json
import os
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
INSTALL_ROOT = SCRIPT_DIR.parent
PATHS_FILE = Path(os.environ.get("BUBBA_PATHS") or (INSTALL_ROOT / "config" / "paths.json"))

DIR_KEYS = ["models", "tools", "data", "memory", "jspace", "graph", "logs",
            "backups", "vault", "website", "temp"]
ALL_KEYS = ["root"] + DIR_KEYS
DATA_ROOT_KEY = "data_root"
DEFAULTS = {
    "models": "models",
    "tools": "tools",
    "data": "data",
    "memory": "memory",
    "jspace": "jspace",
    "graph": "graph",
    "logs": "logs",
    "backups": "backups",
    "vault": "vault",
    "website": "website",
    "temp": "tmp",
}


def data_root_from_raw(raw):
    """Return the chosen setup data folder from a paths object, or None."""
    if not isinstance(raw, dict):
        return None
    val = raw.get(DATA_ROOT_KEY)
    if val is None or str(val).strip() == "":
        return None
    if is_unc_path(val):
        raise ValueError(f"The paths file {DATA_ROOT_KEY!r} must not be a network path (UNC): {val}")
    if not _rel_ok(val):
        raise ValueError(f"The paths file {DATA_ROOT_KEY!r} must not contain '..': {val}")
    p = Path(str(val))
    if not p.is_absolute():
        p = (INSTALL_ROOT / p).resolve()
    return p


def resolve_data_root(raw=None, path=None):
    """Resolve the optional chosen data folder (env BUBBA_DATA_ROOT overrides for tests)."""
    env_val = os.environ.get("BUBBA_DATA_ROOT")
    if env_val:
        if is_unc_path(env_val):
            raise ValueError(f"BUBBA_DATA_ROOT must not be a network path (UNC): {env_val}")
        p = Path(env_val)
        return p if p.is_absolute() else (INSTALL_ROOT / p).resolve()
    raw = raw if raw is not None else read_paths(path)
    return data_root_from_raw(raw)


def read_paths(path=None):
    """Return the raw paths.json object (defaults filled for missing keys).

    Refuses UNC values and '..' in any hand-edited value. When data_root is
    set, a folder key may sit inside the install root or inside data_root.
    """
    p = Path(path) if path else PATHS_FILE
    raw = {}
    if p.exists():
        raw = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise SystemExit(f"paths file must hold a JSON object: {p}")
    out = dict(raw)
    for key, default in DEFAULTS.items():
        val = out.get(key)
        if val is None or str(val).strip() == "":
            out[key] = default
    if out.get("root") not in (None, "") and is_unc_path(out["root"]):
        raise ValueError(f"The paths file root must not be a network path (UNC): {out['root']}")
    for key in ALL_KEYS:
        val = out.get(key)
        if val is None or str(val).strip() == "":
            continue
        if is_unc_path(val):
            raise ValueError(f"The paths file {key!r} must not be a network path (UNC): {val}")
        if key != "root" and not _rel_ok(val):
            raise ValueError(f"The paths file {key!r} must not contain '..': {val}")
    root = resolve_root(out)
    data_root = data_root_from_raw(out)
    for key in DIR_KEYS:
        val = out.get(key)
        if val is None or str(val).strip() == "":
            continue
        cand = resolve_value(val, root)
        allowed = is_inside(cand, root) or (data_root is not None and is_inside(cand, data_root))
        if is_unc_path(str(cand)) or not allowed:
            raise ValueError(f"The paths file {key!r} must be inside the main folder {root}: {val}")
    return out


def resolve_root(raw=None, path=None):
    raw = raw if raw is not None else read_paths(path)
    env_root = os.environ.get("BUBBA_ROOT")
    root_val = env_root or raw.get("root") or str(INSTALL_ROOT)
    if is_unc_path(root_val):
        raise ValueError(f"Root must not be a network path (UNC): {root_val}")
    root = Path(str(root_val))
    if not root.is_absolute():
        root = (INSTALL_ROOT / root).resolve()
    return root


def resolve_value(value, root):
    """Resolve one path value against root (absolute values stay as given)."""
    p = Path(str(value))
    if not p.is_absolute():
        p = root / p
    return p


def load_paths(path=None):
    """Return (root, {key: Path}, raw). Fresh read each call.

    Refuses UNC values and any folder key that resolves outside the root and
    the optional chosen data folder.
    """
    raw = read_paths(path)
    root = resolve_root(raw, path)
    data_root = data_root_from_raw(raw)
    resolved = {"root": root}
    for key in DIR_KEYS:
        cand = resolve_value(raw[key], root)
        allowed = is_inside(cand, root) or (data_root is not None and is_inside(cand, data_root))
        if is_unc_path(str(raw[key])) or is_unc_path(str(cand)):
            raise ValueError(f"The paths file {key!r} must not be a network path (UNC): {raw[key]}")
        if not allowed:
            raise ValueError(f"The paths file {key!r} must be inside the main folder {root}, got {cand}")
        resolved[key] = cand
    resolved["config"] = root / "config"
    return root, resolved, raw


def is_inside(path, root=None):
    root = Path(root) if root is not None else ROOT
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except Exception:
        return False


def validate_inside(path, root, label, data_root=None):
    """Exit with a clear message when a path is outside the install root and data folder."""
    if data_root is None:
        try:
            data_root = resolve_data_root()
        except Exception:
            data_root = None
    if is_inside(path, root) or (data_root is not None and is_inside(path, data_root)):
        return Path(path)
    if data_root is None:
        raise SystemExit(f"{label} must be inside the install root {root}, got {path}")
    raise SystemExit(f"{label} must be inside the install root {root} or the chosen data folder {data_root}, got {path}")


def check_dir(path):
    """Return exists/is_dir/writable for a folder. Read-only: it never writes a file.

    writable is a best-effort check (os.access); Windows ACLs can still refuse a write.
    """
    p = Path(path)
    info = {"path": str(p), "exists": p.exists(), "is_dir": p.is_dir(), "writable": False}
    if info["exists"] and info["is_dir"]:
        info["writable"] = bool(os.access(str(p), os.W_OK))
    return info


def is_unc_path(value):
    r"""True for a network path (\\server\share or //server/share)."""
    s = str(value or "").strip()
    return s.startswith("\\\\") or s.startswith("//")


def _rel_ok(value):
    p = Path(str(value))
    parts = p.parts
    if ".." in parts:
        return False
    return True


def _check_value_for_root(key, value, root, data_root=None):
    """Structural check for one stored value against the root or chosen data folder."""
    if is_unc_path(value):
        raise ValueError(f"Network paths (UNC) are not allowed: {value}")
    if not _rel_ok(value):
        raise ValueError(f"Path for {key!r} must not contain '..'")
    cand = resolve_value(value, root)
    if is_unc_path(str(cand)):
        raise ValueError(f"Network paths (UNC) are not allowed: {cand}")
    allowed = is_inside(cand, root) or (data_root is not None and is_inside(cand, data_root))
    if not allowed:
        raise ValueError(f"Folder for {key!r} must be inside the main folder {root}: {cand}")
    return cand


def save_paths(updates, path=None):
    """Validate and save folder changes to paths.json. Returns (root, resolved, raw).

    When root changes, every stored folder key is revalidated against the new root.
    """
    p = Path(path) if path else PATHS_FILE
    raw = read_paths(p)
    raw_clean = {k: v for k, v in raw.items() if k == "_comment" or k in ALL_KEYS or k == DATA_ROOT_KEY}
    if not isinstance(updates, dict) or not updates:
        raise ValueError("Path updates must be a non-empty object")
    ordered = list(updates.items())
    for key, _value in ordered:
        if key not in ALL_KEYS:
            raise ValueError(f"Unknown folder key {key!r}; valid keys: {', '.join(ALL_KEYS)}")
    ordered.sort(key=lambda item: 0 if item[0] == "root" else 1)
    for key, value in ordered:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Path for {key!r} must be a non-empty string")
        value = value.strip()
        if is_unc_path(value):
            raise ValueError(f"Network paths (UNC) are not allowed: {value}")
        if key == "root":
            cand = Path(value)
            if not cand.is_absolute():
                cand = (INSTALL_ROOT / cand).resolve()
            info = check_dir(cand)
            if not info["exists"]:
                raise ValueError(f"Root folder does not exist: {cand}")
            if not info["is_dir"]:
                raise ValueError(f"Root path is not a folder: {cand}")
            if not info["writable"]:
                raise ValueError(f"Root folder is not writable: {cand}")
            if not (cand / "scripts" / "bubba_paths.py").is_file() or not (cand / "config" / "paths.json").is_file():
                raise ValueError(
                    f"Main folder must contain scripts/bubba_paths.py and config/paths.json: {cand}")
            raw_clean["root"] = str(cand).replace("\\", "/")
            continue
        final_root = resolve_root(raw_clean)
        final_data_root = data_root_from_raw(raw_clean)
        cand = _check_value_for_root(key, value, final_root, final_data_root)
        info = check_dir(cand)
        if not info["exists"]:
            raise ValueError(f"Folder for {key!r} does not exist: {cand}")
        if not info["is_dir"]:
            raise ValueError(f"Path for {key!r} is not a folder: {cand}")
        if not info["writable"]:
            raise ValueError(f"Folder for {key!r} is not writable: {cand}")
        raw_clean[key] = value
    final_root = resolve_root(raw_clean)
    final_data_root = data_root_from_raw(raw_clean)
    if "root" in updates:
        for key in DIR_KEYS:
            if key in updates:
                continue
            _check_value_for_root(key, str(raw_clean.get(key) or DEFAULTS[key]), final_root, final_data_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp-" + str(os.getpid()))
    tmp.write_text(json.dumps(raw_clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return load_paths(p)


MODEL_4B_FILENAME = "Qwen3.5-4B-Q4_K_M.gguf"
ROOT, _RESOLVED, _RAW = load_paths()
DATA_ROOT = data_root_from_raw(_RAW)
MODELS = _RESOLVED["models"]
TOOLS = _RESOLVED["tools"]
DATA = _RESOLVED["data"]
MEMORY = _RESOLVED["memory"]
JSPACE = _RESOLVED["jspace"]
GRAPH = _RESOLVED["graph"]
LOGS = _RESOLVED["logs"]
BACKUPS = _RESOLVED["backups"]
VAULT = _RESOLVED["vault"]
WEBSITE = _RESOLVED["website"]
TEMP = _RESOLVED["temp"]
CONFIG = ROOT / "config"


def print_path(key):
    mapping = {"root": ROOT, "config": CONFIG, "models": MODELS, "tools": TOOLS, "data": DATA,
               "memory": MEMORY, "jspace": JSPACE, "graph": GRAPH, "logs": LOGS,
               "backups": BACKUPS, "vault": VAULT, "website": WEBSITE, "temp": TEMP}
    if key not in mapping:
        raise SystemExit(f"unknown path key {key!r}; valid: {', '.join(mapping)}")
    print(str(mapping[key]).replace("\\", "/"))


if __name__ == "__main__":
    import sys
    print_path(sys.argv[1] if len(sys.argv) > 1 else "root")
