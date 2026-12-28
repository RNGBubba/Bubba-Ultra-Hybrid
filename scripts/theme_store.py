#!/usr/bin/env python3
"""Pass 111: uploadable themes for the local website.

A theme is a small JSON file that sets colour and style values by named slots.
Built-in themes (system, light, dark) stay in the page and can never be
overwritten. Uploaded themes live under <data_dir>/themes/themes.json.

A theme file may never carry scripts or links: keys and slots are checked
against a fixed list, colour values must be plain hex colours and style
values must be one of a small set of safe choices.
"""
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

BUILTIN_IDS = ("system", "light", "dark")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}$")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

# Named colour slots -> CSS custom property on the page root.
COLOR_SLOTS = {
    "paper": "--paper",
    "sheet": "--sheet",
    "field": "--field",
    "ink": "--ink",
    "inkSurface": "--ink-surface",
    "onInk": "--on-ink",
    "muted": "--muted",
    "dim": "--dim",
    "accent": "--vermilion",
    "accentStrong": "--vermilion-deep",
    "onAccent": "--on-accent",
    "pine": "--pine",
    "danger": "--danger",
    "line": "--line",
    "lineStrong": "--line-strong",
    "topbar": "--topbar-bg",
    "assistant": "--assistant-bg",
    "codeBg": "--cm-bg",
    "codeFg": "--cm-fg",
}
# Named style slots -> allowed values (applied through safe CSS variables).
STYLE_SLOTS = {
    "radius": {"kind": "int", "min": 0, "max": 24, "unit": "px", "var": "--theme-radius"},
    "borderWidth": {"kind": "int", "min": 0, "max": 4, "unit": "px", "var": "--theme-border"},
    "headingFont": {"kind": "enum", "choices": ("serif", "sans", "mono"), "var": "--theme-heading"},
}
ALLOWED_KEYS = ("name", "base", "colors", "styles", "description")
BAD_WORDS = ("<", ">", "javascript:", "data:", "http:", "https:", "url(", "@import",
             "expression(", "script", "iframe", "src=", "href=", "\\", "</", "\\\\")
BAD_NAME_WORDS = ("<", ">", "http", "javascript:", "data:", "url(", "@", "script")


def _bad_text(value, words=BAD_WORDS):
    low = str(value).lower()
    return any(w in low for w in words)


def validate_theme(data, name_override=None, known_ids=None):
    """Return (clean_theme, None) or (None, plain error sentence)."""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception as e:
            return None, "That file is not valid JSON. Check that you picked a JSON theme file."
    if not isinstance(data, dict):
        return None, "Theme file must be a JSON object with name, colors and optional styles"
    extra = [k for k in data.keys() if k not in ALLOWED_KEYS]
    if extra:
        return None, "Theme file has unknown key(s): " + ", ".join(sorted(str(k) for k in extra))
    name = name_override if name_override is not None else data.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, "Theme name is required"
    name = name.strip()
    if len(name) > 40 or not NAME_RE.match(name) or _bad_text(name, BAD_NAME_WORDS):
        return None, "Theme name must be 1 to 40 plain letters, numbers, spaces, dots, dashes or underscores"
    base = data.get("base", "light")
    if base not in ("light", "dark"):
        return None, "Base must be light or dark"
    desc = data.get("description", "")
    if not isinstance(desc, str) or len(desc) > 200 or _bad_text(desc):
        return None, "Description must be short plain text with no links or scripts"
    colors = data.get("colors")
    if not isinstance(colors, dict) or not colors:
        return None, "Colors must be an object with at least one named colour slot"
    clean_colors = {}
    for key, value in colors.items():
        if key not in COLOR_SLOTS:
            return None, f"Unknown colour slot: {key}. Allowed slots: " + ", ".join(sorted(COLOR_SLOTS))
        if isinstance(value, str) and value.strip().lower() == "transparent":
            clean_colors[key] = value.strip().lower()
            continue
        if not isinstance(value, str) or not HEX_RE.match(value.strip()):
            return None, f"Colour slot {key} must be a plain hex colour such as #f2ecdb"
        clean_colors[key] = value.strip()
    styles = data.get("styles", {})
    if styles is None:
        styles = {}
    if not isinstance(styles, dict):
        return None, "Styles must be an object with named style slots"
    clean_styles = {}
    for key, value in styles.items():
        rule = STYLE_SLOTS.get(key)
        if not rule:
            return None, f"Unknown style slot: {key}. Allowed slots: " + ", ".join(sorted(STYLE_SLOTS))
        if rule["kind"] == "int":
            if isinstance(value, bool) or not isinstance(value, int) or not (rule["min"] <= value <= rule["max"]):
                return None, f"Style slot {key} must be a whole number between {rule['min']} and {rule['max']}"
            clean_styles[key] = value
        else:
            if not isinstance(value, str) or value not in rule["choices"]:
                return None, f"Style slot {key} must be one of: " + ", ".join(rule["choices"])
            clean_styles[key] = value
    out = {"name": name, "base": base, "colors": clean_colors, "styles": clean_styles}
    if desc:
        out["description"] = desc.strip()
    return out, None


class ThemeStore:
    def __init__(self, data_dir, log=None):
        self.base = Path(data_dir) / "themes"
        self.file = self.base / "themes.json"
        self.log = log or (lambda _msg: None)
        self._lock = threading.Lock()

    def _read(self):
        if not self.file.is_file():
            return []
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except Exception:
            return []
        items = data.get("themes") if isinstance(data, dict) else data
        if not isinstance(items, list):
            return []
        return [t for t in items if isinstance(t, dict) and isinstance(t.get("id"), str)]

    def _write(self, items):
        self.base.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_name(self.file.name + f".tmp-{os.getpid()}")
        doc = {"format": "bubba-themes-v1", "themes": items}
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.file)

    def _next_id(self, items, name):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "theme"
        slug = slug[:24]
        if slug in BUILTIN_IDS:
            slug = "my-" + slug
        ids = {t.get("id") for t in items} | set(BUILTIN_IDS)
        cand = slug
        n = 2
        while cand in ids:
            cand = f"{slug}-{n}"
            n += 1
        return cand

    def list_themes(self):
        items = self._read()
        return {
            "ok": True,
            "builtins": list(BUILTIN_IDS),
            "themes": items,
            "slots": {"colors": sorted(COLOR_SLOTS), "styles": sorted(STYLE_SLOTS)},
            "css_vars": {"colors": COLOR_SLOTS,
                         "styles": {k: v["var"] for k, v in STYLE_SLOTS.items()}},
        }

    def preview(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        raw = body.get("data", body.get("theme", body))
        name = body.get("name") if isinstance(body, dict) else None
        clean, err = validate_theme(raw, name_override=name.strip() if isinstance(name, str) and name.strip() else None)
        if err:
            raise ValueError(err)
        return {"ok": True, "theme": clean, "note": "Preview only. Nothing was saved."}

    def save(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        raw = body.get("data", body.get("theme", body))
        clean, err = validate_theme(raw, name_override=(str(body.get("name")).strip()
                                                        if isinstance(body.get("name"), str) and body.get("name").strip() else None))
        if err:
            raise ValueError(err)
        with self._lock:
            items = self._read()
            base_id = body.get("id")
            if base_id in BUILTIN_IDS or base_id in ("system", "light", "dark"):
                raise ValueError("Built-in themes are safe and cannot be overwritten")
            if clean["name"].lower() in {str(t.get("name", "")).lower() for t in items}:
                raise ValueError(f"A theme named '{clean['name']}' already exists; pick another name")
            tid = self._next_id(items, clean["name"])
            clean["id"] = tid
            clean["builtin"] = False
            clean["created"] = datetime.now().astimezone().isoformat(timespec="seconds")
            items.append(clean)
            self._write(items)
        return {"ok": True, "theme": clean, "themes": items, "note": f"Saved theme '{clean['name']}'."}

    def rename(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        tid = str(body.get("id") or "").strip()
        name = body.get("name")
        if tid in BUILTIN_IDS:
            raise ValueError("Built-in themes are safe and cannot be renamed")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("New theme name is required")
        name = name.strip()
        if len(name) > 40 or not NAME_RE.match(name) or _bad_text(name, BAD_NAME_WORDS):
            raise ValueError("Theme name must be 1 to 40 plain letters, numbers, spaces, dots, dashes or underscores")
        with self._lock:
            items = self._read()
            row = next((t for t in items if t.get("id") == tid), None)
            if not row:
                raise ValueError(f"Theme '{tid}' was not found")
            if any(t.get("id") != tid and str(t.get("name", "")).lower() == name.lower() for t in items):
                raise ValueError(f"A theme named '{name}' already exists; pick another name")
            row["name"] = name
            self._write(items)
        return {"ok": True, "theme": row, "themes": items, "note": f"Theme renamed to '{name}'."}

    def delete(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        tid = str(body.get("id") or "").strip()
        if tid in BUILTIN_IDS:
            raise ValueError("Built-in themes are safe and cannot be deleted")
        with self._lock:
            items = self._read()
            row = next((t for t in items if t.get("id") == tid), None)
            if not row:
                raise ValueError(f"Theme '{tid}' was not found")
            items = [t for t in items if t.get("id") != tid]
            self._write(items)
        return {"ok": True, "deleted": tid, "themes": items, "note": f"Deleted theme '{row.get('name')}'."}
