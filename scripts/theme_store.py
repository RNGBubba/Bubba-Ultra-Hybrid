#!/usr/bin/env python3
"""Pass 132a: theme engine v2 for the local website.

A theme is data, never code. The schema has 80 named style roles, each with a
plain-word label and a group, and a complete light and dark set. Built-in
themes are stored in the same schema under website/data/themes/<id>/theme.json.
Every value is typed and checked; hostile input gets a typed error result.

The server builds one same-origin CSS file per theme from the roles and stores
it in the cache by content hash. No theme text is ever concatenated into CSS.
"""
import base64
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import threading
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

VERSION = 2
FORMAT = "bubba.theme"
BUILTIN_IDS = ("system", "light", "dark", "sepia", "midnight", "contrast")
PAGE_IDS = ("overview", "chat", "coding", "models", "agents", "settings")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,59}$")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
RGB_RE = re.compile(r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*(0|1|0?\.\d{1,3}))?\s*\)$")
LEN_RE = re.compile(r"^(\d{1,4}(?:\.\d{1,2})?)(px|rem)$")
ASSET_FILE_RE = re.compile(r"^assets/[a-z0-9][a-z0-9-]{0,63}\.(woff2|png|jpg|jpeg|webp)$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
BAD_TEXT = ("<", ">", "javascript:", "data:", "http://", "https://", "url(", "@import",
            "expression(", "script", "iframe", "src=", "href=", "\\", "</", "{", "}", ";")
ALLOWED_KEYS = ("format", "version", "id", "name", "description", "builtin", "basedOn",
                "assets", "modes", "pages")
MANIFEST_MAX = 256 * 1024
PACK_COMPRESSED_MAX = 32 * 1024 * 1024
PACK_UNCOMPRESSED_MAX = 64 * 1024 * 1024
PACK_FILES_MAX = 20
FONT_MAX = 2 * 1024 * 1024
IMAGE_MAX = 5 * 1024 * 1024
QUOTA_MAX = 96 * 1024 * 1024
ZIP_B64_MAX = 32 * 1024 * 1024
MAX_DEPTH = 24
SHADOW_VALUES = {
    "none": "none",
    "subtle": "0 1px 2px rgba(0, 0, 0, 0.10)",
    "medium": "0 2px 6px rgba(0, 0, 0, 0.16)",
    "strong": "0 4px 14px rgba(0, 0, 0, 0.24)",
}
MEDIA_TYPES = {
    "woff2": "font/woff2",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}

FONT_STACKS = {
    "sans": '"Segoe UI Variable Text", "Segoe UI", "Aptos", Calibri, system-ui, -apple-system, sans-serif',
    "serif": '"Palatino Linotype", "Book Antiqua", Palatino, "Iowan Old Style", Georgia, serif',
    "mono": '"Cascadia Code", "Cascadia Mono", Consolas, "Courier New", ui-monospace, monospace',
}

# name, plain label, group, type, options, css variable
ROLE_DEFS = [
    ("bg.canvas", "Page background", "Surfaces", "color", {}, "--paper"),
    ("bg.surface", "Card and panel background", "Surfaces", "color", {}, "--sheet"),
    ("bg.surfaceAlt", "Second panel background", "Surfaces", "color", {}, "--paper-2"),
    ("bg.sidebar", "Side panel background", "Surfaces", "color", {}, "--sheet-2"),
    ("bg.topbar", "Top bar background", "Surfaces", "color", {}, "--topbar-bg"),
    ("bg.input", "Input box background", "Surfaces", "color", {}, "--field"),
    ("bg.hover", "Hover background", "Surfaces", "color", {}, "--field-hover"),
    ("bg.selected", "Selected row background", "Surfaces", "color", {}, "--tab-bg"),
    ("bg.overlay", "Popup dim overlay", "Surfaces", "color", {}, "--backdrop"),
    ("text.primary", "Main text", "Text", "color", {}, "--ink"),
    ("text.secondary", "Second text", "Text", "color", {}, "--ink-soft"),
    ("text.muted", "Muted text", "Text", "color", {}, "--muted"),
    ("text.link", "Link text", "Text", "color", {}, "--pine"),
    ("text.inverse", "Text on dark fills", "Text", "color", {}, "--on-ink"),
    ("accent.base", "Accent", "Accent", "color", {}, "--vermilion"),
    ("accent.hover", "Accent on hover", "Accent", "color", {}, "--vermilion-deep"),
    ("accent.active", "Accent while pressed", "Accent", "color", {}, "--accent-active"),
    ("accent.subtle", "Soft accent fill", "Accent", "color", {}, "--accent-soft"),
    ("accent.fg", "Text on accent", "Accent", "color", {}, "--on-accent"),
    ("border.base", "Normal border", "Borders", "color", {}, "--line"),
    ("border.strong", "Strong border", "Borders", "color", {}, "--line-strong"),
    ("border.focus", "Focus ring", "Borders", "color", {}, "--focus-ring"),
    ("border.input", "Input border", "Borders", "color", {}, "--border-input"),
    ("success", "Success colour", "State", "color", {}, "--lamp"),
    ("successBg", "Success background", "State", "color", {}, "--chip-ok-bg"),
    ("warning", "Warning colour", "State", "color", {}, "--mustard"),
    ("warningBg", "Warning background", "State", "color", {}, "--chip-warn-bg"),
    ("danger", "Danger colour", "State", "color", {}, "--danger"),
    ("dangerBg", "Danger background", "State", "color", {}, "--danger-soft"),
    ("info", "Info colour", "State", "color", {}, "--state-info"),
    ("infoBg", "Info background", "State", "color", {}, "--state-info-bg"),
    ("code.bg", "Code background", "Code", "color", {}, "--cm-bg"),
    ("code.text", "Code text", "Code", "color", {}, "--cm-fg"),
    ("code.addBg", "Added line background", "Code", "color", {}, "--diff-add-bg"),
    ("code.addFg", "Added line text", "Code", "color", {}, "--diff-add-text"),
    ("code.delBg", "Removed line background", "Code", "color", {}, "--diff-del-bg"),
    ("code.delFg", "Removed line text", "Code", "color", {}, "--diff-del-text"),
    ("code.gutter", "Code gutter", "Code", "color", {}, "--cm-gutter-bg"),
    ("chart.bg", "Chart background", "Charts", "color", {}, "--chart-bg"),
    ("chart.1", "Chart series 1", "Charts", "color", {}, "--bench-gpqa-diamond"),
    ("chart.2", "Chart series 2", "Charts", "color", {}, "--bench-mmlu-pro"),
    ("chart.3", "Chart series 3", "Charts", "color", {}, "--bench-mmlu-redux"),
    ("chart.4", "Chart series 4", "Charts", "color", {}, "--bench-supergpqa"),
    ("chart.5", "Chart series 5", "Charts", "color", {}, "--bench-ifeval"),
    ("chart.6", "Chart series 6", "Charts", "color", {}, "--bench-hmmt-feb-2025"),
    ("chart.7", "Chart series 7", "Charts", "color", {}, "--bench-hmmt-nov-2025"),
    ("chart.8", "Chart series 8", "Charts", "color", {}, "--bench-aa-lcr"),
    ("chart.label", "Chart label text", "Charts", "color", {}, "--chart-label"),
    ("font.ui", "Interface font", "Type", "font", {}, "--sans"),
    ("font.code", "Code font", "Type", "font", {}, "--mono"),
    ("size.base", "Base text size", "Type", "length", {"min": 8, "max": 32, "units": ("px", "rem")}, "--font-size-base"),
    ("size.small", "Small text size", "Type", "length", {"min": 6, "max": 24, "units": ("px", "rem")}, "--font-size-small"),
    ("line.height", "Line height", "Type", "number", {"min": 1.0, "max": 3.0}, "--line-height"),
    ("weight.normal", "Normal text weight", "Type", "weight", {"min": 100, "max": 900}, "--font-weight-normal"),
    ("weight.bold", "Bold text weight", "Type", "weight", {"min": 100, "max": 900}, "--font-weight-bold"),
    ("radius.sm", "Small corner", "Shape", "length", {"min": 0, "max": 32, "units": ("px", "rem")}, "--radius-sm"),
    ("radius.md", "Corner", "Shape", "length", {"min": 0, "max": 64, "units": ("px", "rem")}, "--theme-radius"),
    ("radius.lg", "Large corner", "Shape", "length", {"min": 0, "max": 96, "units": ("px", "rem")}, "--radius-lg"),
    ("radius.pill", "Pill corner", "Shape", "length", {"min": 0, "max": 999, "units": ("px", "rem")}, "--radius-pill"),
    ("space.1", "Small gap 1", "Shape", "length", {"min": 0, "max": 128, "units": ("px", "rem")}, "--space-1"),
    ("space.2", "Small gap 2", "Shape", "length", {"min": 0, "max": 128, "units": ("px", "rem")}, "--space-2"),
    ("space.3", "Small gap 3", "Shape", "length", {"min": 0, "max": 128, "units": ("px", "rem")}, "--space-3"),
    ("space.4", "Medium gap 4", "Shape", "length", {"min": 0, "max": 128, "units": ("px", "rem")}, "--space-4"),
    ("space.5", "Large gap 5", "Shape", "length", {"min": 0, "max": 128, "units": ("px", "rem")}, "--space-5"),
    ("space.6", "Large gap 6", "Shape", "length", {"min": 0, "max": 128, "units": ("px", "rem")}, "--space-6"),
    ("border.width", "Border width", "Shape", "length", {"min": 0, "max": 8, "units": ("px",)}, "--theme-border"),
    ("shadow.sm", "Small shadow", "Shape", "enum", {"choices": ("none", "subtle", "medium", "strong")}, "--shadow-sm"),
    ("shadow.md", "Shadow", "Shape", "enum", {"choices": ("none", "subtle", "medium", "strong")}, "--shadow-md"),
    ("shadow.lg", "Large shadow", "Shape", "enum", {"choices": ("none", "subtle", "medium", "strong")}, "--shadow-lg"),
    ("z.dropdown", "Dropdown layer", "Layering", "int", {"min": 0, "max": 10000}, "--z-dropdown"),
    ("z.sticky", "Sticky layer", "Layering", "int", {"min": 0, "max": 10000}, "--z-sticky"),
    ("z.modal", "Popup layer", "Layering", "int", {"min": 0, "max": 10000}, "--z-modal"),
    ("z.toast", "Toast layer", "Layering", "int", {"min": 0, "max": 10000}, "--z-toast"),
    ("z.tooltip", "Tooltip layer", "Layering", "int", {"min": 0, "max": 10000}, "--z-tooltip"),
    ("image.scrim", "Image text scrim", "Images", "color", {}, "--image-scrim"),
    ("image.pageAsset", "Page image", "Images", "image", {}, "--image-page"),
    ("image.headerAsset", "Header image", "Images", "image", {}, "--image-header"),
    ("image.wallpaperAsset", "Chat wallpaper", "Images", "image", {}, "--image-wallpaper"),
    ("image.logoAsset", "Logo image", "Images", "image", {}, "--image-logo"),
    ("image.position", "Image position", "Images", "enum",
     {"choices": ("center", "top", "bottom", "left", "right")}, "--image-position"),
]
ROLES = {}
ROLE_ORDER = []
for _n, _l, _g, _t, _o, _v in ROLE_DEFS:
    ROLES[_n] = {"name": _n, "label": _l, "group": _g, "type": _t, "options": _o, "css": _v}
    ROLE_ORDER.append(_n)
assert len(ROLE_ORDER) == 80, len(ROLE_ORDER)
COLOR_ROLES = [r for r in ROLE_ORDER if ROLES[r]["type"] == "color"]
PAGE_OVERRIDE_ROLES = tuple(COLOR_ROLES)
GROUPS = []
for _r in ROLE_ORDER:
    if ROLES[_r]["group"] not in GROUPS:
        GROUPS.append(ROLES[_r]["group"])

# Contrast pairs: (foreground, background, minimum ratio, kind)
TEXT_PAIRS = [
    ("text.primary", "bg.canvas", 4.5, "text"), ("text.primary", "bg.surface", 4.5, "text"),
    ("text.primary", "bg.surfaceAlt", 4.5, "text"), ("text.primary", "bg.sidebar", 4.5, "text"),
    ("text.primary", "bg.input", 4.5, "text"), ("text.primary", "bg.hover", 4.5, "text"),
    ("text.primary", "bg.topbar", 4.5, "text"), ("text.primary", "bg.selected", 4.5, "text"),
    ("text.secondary", "bg.canvas", 4.5, "text"), ("text.secondary", "bg.surface", 4.5, "text"),
    ("text.secondary", "bg.surfaceAlt", 4.5, "text"), ("text.secondary", "bg.sidebar", 4.5, "text"),
    ("text.secondary", "bg.input", 4.5, "text"), ("text.secondary", "bg.hover", 4.5, "text"),
    ("text.secondary", "bg.topbar", 4.5, "text"), ("text.secondary", "bg.selected", 4.5, "text"),
    ("text.muted", "bg.canvas", 4.5, "text"), ("text.muted", "bg.surface", 4.5, "text"),
    ("text.muted", "bg.surfaceAlt", 4.5, "text"), ("text.muted", "bg.sidebar", 4.5, "text"),
    ("text.muted", "bg.input", 4.5, "text"), ("text.muted", "bg.hover", 4.5, "text"),
    ("text.muted", "bg.topbar", 4.5, "text"), ("text.muted", "bg.selected", 4.5, "text"),
    ("text.link", "bg.canvas", 4.5, "text"), ("text.link", "bg.surface", 4.5, "text"),
    ("accent.base", "bg.canvas", 4.5, "text"), ("accent.base", "bg.surface", 4.5, "text"),
    ("accent.fg", "accent.base", 4.5, "text"), ("accent.fg", "accent.hover", 4.5, "text"),
    ("accent.fg", "accent.active", 4.5, "text"),
    ("code.text", "code.bg", 4.5, "text"),
    ("code.addFg", "code.addBg", 4.5, "text"), ("code.delFg", "code.delBg", 4.5, "text"),
    ("chart.label", "chart.bg", 4.5, "text"),
    ("border.input", "bg.input", 3.0, "ui"), ("border.input", "bg.canvas", 3.0, "ui"),
    ("border.input", "bg.surface", 3.0, "ui"),
    ("border.focus", "bg.canvas", 3.0, "ui"), ("border.focus", "bg.surface", 3.0, "ui"),
    ("border.focus", "bg.input", 3.0, "ui"),
]
CHART_PAIRS = [("chart.%d" % i, "chart.bg", 3.0, "ui") for i in range(1, 9)]
STATE_PAIRS = [
    ("success", "bg.canvas", 4.5, "state"), ("success", "successBg", 4.5, "state"),
    ("warning", "bg.canvas", 4.5, "state"), ("warning", "warningBg", 4.5, "state"),
    ("danger", "bg.canvas", 4.5, "state"), ("danger", "dangerBg", 4.5, "state"),
    ("info", "bg.canvas", 4.5, "state"), ("info", "infoBg", 4.5, "state"),
]
CONTRAST_PAIRS = TEXT_PAIRS + CHART_PAIRS + STATE_PAIRS


def schema_public():
    roles = []
    for name in ROLE_ORDER:
        r = ROLES[name]
        row = {"name": name, "label": r["label"], "group": r["group"], "type": r["type"],
               "css": r["css"]}
        if r["options"]:
            row.update(r["options"])
        if r["type"] == "font":
            row["choices"] = ["sans", "serif", "mono"]
        roles.append(row)
    return {"format": FORMAT, "version": VERSION, "role_count": len(ROLE_ORDER),
            "roles": roles, "groups": GROUPS, "pages": list(PAGE_IDS),
            "page_roles": list(PAGE_OVERRIDE_ROLES),
            "image_targets": {"image.pageAsset": "page", "image.headerAsset": "header",
                              "image.wallpaperAsset": "wallpaper", "image.logoAsset": "logo"},
            "font_stacks": dict(FONT_STACKS), "shadow_values": dict(SHADOW_VALUES),
            "builtin_ids": list(BUILTIN_IDS), "modes": ["light", "dark"]}


def _bad(value):
    low = str(value).lower()
    return any(w in low for w in BAD_TEXT)


def _plain_name(value, max_len=60):
    return (isinstance(value, str) and 1 <= len(value.strip()) <= max_len
            and NAME_RE.match(value.strip()) is not None and not _bad(value))


def parse_color(value):
    """Return (r, g, b, a) or None for a strictly valid colour."""
    if not isinstance(value, str):
        return None
    v = value.strip()
    m = HEX_RE.match(v)
    if m:
        h = m.group(1)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (r, g, b, a)
    m = RGB_RE.match(v)
    if m:
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if max(r, g, b) > 255:
            return None
        a = float(m.group(4)) if m.group(4) is not None else 1.0
        return (r, g, b, a)
    return None


def color_hex(c):
    r, g, b, _a = c
    return "#%02X%02X%02X" % (r, g, b)


def composite(fg, bg):
    fr, fg_, fb, fa = fg
    br, bg_, bb, ba = bg
    a = fa + ba * (1 - fa)
    if a <= 0:
        return (0, 0, 0, 0.0)
    r = (fr * fa + br * ba * (1 - fa)) / a
    g = (fg_ * fa + bg_ * ba * (1 - fa)) / a
    b = (fb * fa + bb * ba * (1 - fa)) / a
    return (r, g, b, a)


def luminance(c):
    def ch(x):
        x = x / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def contrast_ratio(fg, bg):
    l1, l2 = luminance(fg), luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _err(code, message, **extra):
    row = {"code": code, "message": message}
    row.update({k: v for k, v in extra.items() if v is not None})
    return row


def _strict_loads(text):
    if not isinstance(text, str):
        raise ValueError("Theme file must be JSON text.")
    seen = set()

    def hook(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                seen.add(k)
                raise ValueError("Theme file holds the key '%s' more than once." % k)
            out[k] = v
        return out

    try:
        data = json.loads(text, object_pairs_hook=hook)
    except ValueError as e:
        msg = str(e)
        if "more than once" in msg:
            return None, msg
        return None, "That file is not valid JSON. Check that you picked a theme file."
    except Exception:
        return None, "That file is not valid JSON. Check that you picked a theme file."
    depth = 0

    def walk(v, d):
        nonlocal depth
        depth = max(depth, d)
        if d > MAX_DEPTH:
            return
        if isinstance(v, dict):
            for x in v.values():
                walk(x, d + 1)
        elif isinstance(v, list):
            for x in v:
                walk(x, d + 1)
    walk(data, 0)
    if depth > MAX_DEPTH:
        return None, "Theme file is nested too deeply."
    return data, None


def _validate_value(role, value, assets):
    r = ROLES.get(role)
    if not r:
        return None, "Unknown role '%s'." % role
    t, opt = r["type"], r["options"]
    if t == "color":
        if not isinstance(value, str) or parse_color(value) is None:
            return None, "%s must be a hex colour (#RRGGBB or #RRGGBBAA) or rgb(r, g, b)." % r["label"]
        return value.strip(), None
    if t == "font":
        if not isinstance(value, str):
            return None, "%s must pick a font choice." % r["label"]
        if value in ("sans", "serif", "mono"):
            return value, None
        aid = value
        if aid not in assets or assets[aid].get("kind") != "font":
            return None, "%s must be sans, serif, mono or a font asset id." % r["label"]
        return aid, None
    if t == "length":
        if not isinstance(value, str):
            return None, "%s must be a number with px or rem." % r["label"]
        m = LEN_RE.match(value.strip())
        if not m or m.group(2) not in opt.get("units", ("px", "rem")):
            return None, "%s must be a length with a real unit (%s)." % (r["label"], " or ".join(opt.get("units", ("px", "rem"))))
        num = float(m.group(1))
        px = num * 16 if m.group(2) == "rem" else num
        if px < opt["min"] or px > opt["max"]:
            return None, "%s must be between %s and %s px." % (r["label"], opt["min"], opt["max"])
        return value.strip(), None
    if t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, "%s must be a number between %s and %s." % (r["label"], opt["min"], opt["max"])
        if not (opt["min"] <= float(value) <= opt["max"]):
            return None, "%s must be between %s and %s." % (r["label"], opt["min"], opt["max"])
        return value, None
    if t == "weight":
        if isinstance(value, bool) or not isinstance(value, int) or value % 100 != 0 \
                or not (opt["min"] <= value <= opt["max"]):
            return None, "%s must be a whole weight from 100 to 900 in steps of 100." % r["label"]
        return value, None
    if t == "int":
        if isinstance(value, bool) or not isinstance(value, int) or not (opt["min"] <= value <= opt["max"]):
            return None, "%s must be a whole number between %s and %s." % (r["label"], opt["min"], opt["max"])
        return value, None
    if t == "enum":
        if not isinstance(value, str) or value not in opt["choices"]:
            return None, "%s must be one of: %s." % (r["label"], ", ".join(opt["choices"]))
        return value, None
    if t == "image":
        if not isinstance(value, str):
            return None, "%s must be an image asset id or empty." % r["label"]
        if value == "":
            return "", None
        if value not in assets or assets[value].get("kind") != "image":
            return None, "%s names an image asset that is not in this theme." % r["label"]
        return value, None
    return None, "Unknown role type for %s." % role


def _check_assets(assets, errors):
    clean = {}
    if not isinstance(assets, dict):
        errors.append(_err("bad_assets", "Theme assets must be an object."))
        return clean
    if len(assets) > PACK_FILES_MAX:
        errors.append(_err("too_many_assets", "A theme can hold at most %d files." % PACK_FILES_MAX))
        return clean
    files = set()
    for aid, meta in assets.items():
        if not isinstance(aid, str) or not ID_RE.match(aid):
            errors.append(_err("bad_asset_id", "Asset id '%s' is not allowed. Use lowercase letters, digits and dashes." % (aid,)))
            continue
        if not isinstance(meta, dict) or set(meta.keys()) != {"file", "kind", "sha256", "size", "media_type"}:
            errors.append(_err("bad_asset_meta", "Asset '%s' must hold file, kind, sha256, size and media_type." % aid, asset=aid))
            continue
        file, kind, sha, size, media = (meta.get("file"), meta.get("kind"), meta.get("sha256"),
                                        meta.get("size"), meta.get("media_type"))
        if not isinstance(file, str) or not ASSET_FILE_RE.match(file) or ".." in file or "\\" in file:
            errors.append(_err("bad_asset_path", "Asset '%s' has a file name that could climb out of the theme folder." % aid, asset=aid))
            continue
        ext = file.rsplit(".", 1)[1].lower()
        if kind == "font" and ext != "woff2":
            errors.append(_err("bad_asset_type", "Asset '%s' is a font; fonts must be WOFF2 files." % aid, asset=aid))
            continue
        if kind == "image" and ext == "svg":
            errors.append(_err("svg_refused", "Asset '%s' is an SVG image. SVG is not allowed; use PNG, JPEG or WebP." % aid, asset=aid))
            continue
        if kind not in ("font", "image") or (kind == "image" and ext not in ("png", "jpg", "jpeg", "webp")):
            errors.append(_err("bad_asset_type", "Asset '%s' has an unknown file type." % aid, asset=aid))
            continue
        if media != MEDIA_TYPES.get(ext):
            errors.append(_err("bad_asset_type", "Asset '%s' has the wrong media type." % aid, asset=aid))
            continue
        if not isinstance(sha, str) or not SHA_RE.match(sha):
            errors.append(_err("bad_asset_hash", "Asset '%s' has a bad SHA-256 hash." % aid, asset=aid))
            continue
        cap = FONT_MAX if kind == "font" else IMAGE_MAX
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0 or size > cap:
            errors.append(_err("asset_too_large", "Asset '%s' is too large. The limit is %d MB." % (aid, cap // (1024 * 1024)), asset=aid))
            continue
        if file in files:
            errors.append(_err("duplicate_asset_file", "Two assets use the same file name '%s'." % file, asset=aid))
            continue
        files.add(file)
        clean[aid] = {"file": file, "kind": kind, "sha256": sha, "size": size, "media_type": media}
    return clean


def check_contrast(modes):
    """Return (errors, warnings, summary) with plain-word failure messages."""
    errors, warnings, ratios = [], [], {}
    for mode in ("light", "dark"):
        pal = modes.get(mode, {})
        parsed = {k: parse_color(pal.get(k)) for k in ROLE_ORDER if ROLES[k]["type"] == "color"}
        canvas = parsed.get("bg.canvas") or (255, 255, 255, 1.0)
        for fg_role, bg_role, need, kind in CONTRAST_PAIRS:
            fg_s, bg_s = pal.get(fg_role), pal.get(bg_role)
            fg, bg = parsed.get(fg_role), parsed.get(bg_role)
            if fg is None or bg is None:
                continue
            bgc = composite(bg, canvas) if bg[3] < 1 else bg
            fgc = composite(fg, bgc) if fg[3] < 1 else fg
            ratio = round(contrast_ratio(fgc, bgc), 2)
            ratios["%s:%s/%s" % (mode, fg_role, bg_role)] = ratio
            if ratio + 1e-9 < need:
                row = {
                    "code": "contrast", "mode": mode, "role": fg_role, "on": bg_role,
                    "role_label": ROLES[fg_role]["label"], "on_label": ROLES[bg_role]["label"],
                    "foreground": fg_s, "background": bg_s, "ratio": ratio, "required": need,
                    "message": "%s %s on %s %s is %s:1 in %s mode; needs %s:1." % (
                        ROLES[fg_role]["label"], fg_s, ROLES[bg_role]["label"], bg_s,
                        ratio, mode, need),
                }
                if kind == "state":
                    warnings.append(row)
                else:
                    errors.append(row)
    return errors, warnings, ratios


def validate_theme(data, assets_bytes=None, check_asset_files=False):
    """Validate a theme. Return typed result; never raise."""
    errors, warnings = [], []
    try:
        if isinstance(data, (bytes, bytearray)):
            try:
                data = data.decode("utf-8")
            except Exception:
                return {"ok": False, "errors": [_err("bad_json", "Theme file must be UTF-8 JSON.")], "warnings": []}
        if isinstance(data, str):
            if len(data.encode("utf-8", errors="ignore")) > MANIFEST_MAX:
                return {"ok": False, "errors": [_err("manifest_too_large", "Theme file is too large. The limit is 256 KB.")], "warnings": []}
            data, perr = _strict_loads(data)
            if perr:
                return {"ok": False, "errors": [_err("bad_json", perr)], "warnings": []}
        if not isinstance(data, dict):
            return {"ok": False, "errors": [_err("bad_shape", "Theme file must be a JSON object.")], "warnings": []}
        extra = sorted(k for k in data.keys() if k not in ALLOWED_KEYS)
        for k in extra:
            errors.append(_err("unknown_key", "Theme file has an unknown key: %s." % k, key=str(k)[:80]))
        if data.get("format") != FORMAT:
            errors.append(_err("bad_format", "Theme file format must be '%s'." % FORMAT))
        ver = data.get("version")
        if isinstance(ver, bool) or not isinstance(ver, int) or ver != VERSION:
            errors.append(_err("bad_version", "Theme file version must be %d. Newer or older versions are refused." % VERSION))
        tid = data.get("id")
        if not isinstance(tid, str) or not ID_RE.match(tid):
            errors.append(_err("bad_id", "Theme id must be lowercase letters, digits and dashes (max 64)."))
        name = data.get("name")
        if not _plain_name(name):
            errors.append(_err("bad_name", "Theme name must be 1 to 60 plain letters, numbers, spaces, dots, dashes or underscores."))
        desc = data.get("description", "")
        if not isinstance(desc, str) or len(desc) > 200 or _bad(desc):
            errors.append(_err("bad_description", "Description must be short plain text with no links, scripts or HTML."))
        builtin = data.get("builtin", False)
        if not isinstance(builtin, bool):
            errors.append(_err("bad_builtin", "Built-in flag must be true or false."))
        based = data.get("basedOn", "light")
        if not isinstance(based, str) or based not in BUILTIN_IDS:
            errors.append(_err("bad_based_on", "basedOn must name a built-in theme."))
        assets = _check_assets(data.get("assets", {}), errors)
        modes = data.get("modes")
        clean_modes = {}
        if not isinstance(modes, dict) or set(modes.keys()) != {"light", "dark"}:
            errors.append(_err("bad_modes", "Theme must hold a complete light set and a complete dark set."))
            modes = {}
        for mode in ("light", "dark"):
            raw = modes.get(mode)
            if not isinstance(raw, dict):
                if "modes" in data:
                    errors.append(_err("bad_mode", "The %s colour set is missing." % mode, mode=mode))
                continue
            missing = [r for r in ROLE_ORDER if r not in raw]
            extra_r = [k for k in raw.keys() if k not in ROLES]
            for k in extra_r:
                errors.append(_err("unknown_role", "Unknown style role '%s' in the %s set." % (k, mode), role=str(k)[:80], mode=mode))
            if missing:
                errors.append(_err("missing_roles", "The %s set is missing %d role(s): %s." % (
                    mode, len(missing), ", ".join(missing[:6]) + (" ..." if len(missing) > 6 else "")),
                    mode=mode, missing=missing[:20]))
            clean = {}
            for r in ROLE_ORDER:
                if r not in raw:
                    continue
                val, verr = _validate_value(r, raw[r], assets)
                if verr:
                    errors.append(_err("bad_value", verr, role=r, mode=mode))
                else:
                    clean[r] = val
            clean_modes[mode] = clean
        pages_raw = data.get("pages", {})
        clean_pages = {}
        if not isinstance(pages_raw, dict):
            errors.append(_err("bad_pages", "Pages must be an object keyed by page name."))
            pages_raw = {}
        for page, cfg in pages_raw.items():
            if not isinstance(page, str) or page not in PAGE_IDS:
                errors.append(_err("unknown_page", "Unknown page '%s'. Allowed pages: %s." % (page, ", ".join(PAGE_IDS)), page=str(page)[:60]))
                continue
            if not isinstance(cfg, dict):
                errors.append(_err("bad_page", "Page '%s' settings must be an object." % page, page=page))
                continue
            extra_p = sorted(k for k in cfg.keys() if k not in ("light", "dark", "wallpaper"))
            for k in extra_p:
                errors.append(_err("unknown_key", "Page '%s' has an unknown key: %s." % (page, k), page=page))
            pclean = {"light": {}, "dark": {}, "wallpaper": ""}
            for mode in ("light", "dark"):
                ov = cfg.get(mode, {})
                if ov is None:
                    ov = {}
                if not isinstance(ov, dict):
                    errors.append(_err("bad_page", "Page '%s' %s override must be an object." % (page, mode), page=page, mode=mode))
                    continue
                for role, val in ov.items():
                    if role not in ROLES:
                        errors.append(_err("unknown_role", "Unknown style role '%s' on page '%s'." % (role, page), page=page, role=str(role)[:80]))
                        continue
                    if role not in PAGE_OVERRIDE_ROLES:
                        errors.append(_err("role_not_allowed", "%s cannot be overridden per page." % ROLES[role]["label"], page=page, role=role))
                        continue
                    cv, verr = _validate_value(role, val, assets)
                    if verr:
                        errors.append(_err("bad_value", verr, page=page, role=role, mode=mode))
                    else:
                        pclean[mode][role] = cv
            wall = cfg.get("wallpaper", "")
            if wall is None:
                wall = ""
            if not isinstance(wall, str) or (wall != "" and (wall not in assets or assets[wall].get("kind") != "image")):
                errors.append(_err("bad_page", "Page '%s' wallpaper must be an image asset in this theme." % page, page=page))
            else:
                pclean["wallpaper"] = wall
            clean_pages[page] = pclean
        if assets_bytes is not None:
            aerr = validate_pack_assets(assets, assets_bytes)
            errors.extend(aerr)
        if check_asset_files:
            errors.extend(validate_asset_refs_only(assets))
        if errors:
            return {"ok": False, "errors": errors, "warnings": warnings}
        contrast_errors, contrast_warnings, ratios = check_contrast(clean_modes)
        errors.extend(contrast_errors)
        warnings.extend(contrast_warnings)
        if errors:
            return {"ok": False, "errors": errors, "warnings": warnings, "contrast": ratios}
        clean = {
            "format": FORMAT, "version": VERSION, "id": tid, "name": name.strip(),
            "description": desc.strip(), "builtin": bool(builtin), "basedOn": based,
            "assets": assets, "modes": clean_modes,
            "pages": clean_pages,
        }
        return {"ok": True, "theme": clean, "errors": [], "warnings": warnings, "contrast": ratios}
    except Exception as e:
        return {"ok": False, "errors": [_err("validation_error", "The theme could not be checked: %s." % type(e).__name__)], "warnings": []}


def _magic_ok(ext, kind, raw):
    if kind == "font":
        return ext == "woff2" and raw[:4] == b"wOF2"
    if ext == "png":
        return raw[:8] == b"\x89PNG\r\n\x1a\n"
    if ext in ("jpg", "jpeg"):
        return raw[:3] == b"\xff\xd8\xff"
    if ext == "webp":
        if not (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
            return False
        return b"ANIM" not in raw[:64]
    return False


def validate_pack_assets(assets, assets_bytes):
    errors = []
    declared_files = {m["file"] for m in assets.values()}
    for rel in assets_bytes.keys():
        if rel == "theme.json":
            continue
        if rel not in declared_files:
            errors.append(_err("extra_asset", "Pack holds a file that theme.json does not list: %s." % rel[:120]))
    for aid, meta in assets.items():
        rel = meta["file"]
        raw = assets_bytes.get(rel)
        if raw is None:
            errors.append(_err("missing_asset", "Asset file is missing from the pack: %s." % rel, asset=aid))
            continue
        if len(raw) > meta["size"]:
            errors.append(_err("asset_too_large", "Asset '%s' is larger than the size theme.json lists." % aid, asset=aid))
            continue
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            errors.append(_err("bad_asset_hash", "Asset '%s' does not match its SHA-256 hash." % aid, asset=aid))
            continue
        ext = rel.rsplit(".", 1)[1].lower()
        if not _magic_ok(ext, meta["kind"], raw):
            if ext == "svg":
                errors.append(_err("svg_refused", "SVG images are not allowed."))
            else:
                errors.append(_err("bad_asset_content", "Asset '%s' is not a real %s file." % (aid, ext.upper()), asset=aid))
    return errors


def validate_asset_refs_only(assets):
    errors = []
    for aid, meta in assets.items():
        if meta["kind"] == "font" and not meta["file"].endswith(".woff2"):
            errors.append(_err("bad_asset_type", "Asset '%s' must be WOFF2." % aid, asset=aid))
    return errors


# ---------- Built-in palettes (converted from the pass 101/111 variables) ----------

COMMON_ROLES = {
    "font.ui": "sans", "font.code": "mono", "size.base": "15px", "size.small": "12px",
    "line.height": 1.55, "weight.normal": 400, "weight.bold": 700,
    "radius.sm": "2px", "radius.md": "2px", "radius.lg": "6px", "radius.pill": "999px",
    "space.1": "4px", "space.2": "8px", "space.3": "12px", "space.4": "16px",
    "space.5": "24px", "space.6": "32px", "border.width": "1px",
    "shadow.sm": "subtle", "shadow.md": "medium", "shadow.lg": "strong",
    "z.dropdown": 100, "z.sticky": 200, "z.modal": 300, "z.toast": 400, "z.tooltip": 500,
    "image.scrim": "#00000073", "image.pageAsset": "", "image.headerAsset": "",
    "image.wallpaperAsset": "", "image.logoAsset": "", "image.position": "center",
}
LIGHT = {
    "bg.canvas": "#f2ecdb", "bg.surface": "#fbf7ea", "bg.surfaceAlt": "#e7dec7",
    "bg.sidebar": "#f5efdf", "bg.topbar": "rgba(242, 236, 219, 0.98)", "bg.input": "#fffdf6",
    "bg.hover": "#fffdf5", "bg.selected": "rgba(251, 247, 234, 0.4)",
    "bg.overlay": "rgba(28, 27, 21, 0.45)",
    "text.primary": "#1c1b15", "text.secondary": "#2c2921", "text.muted": "#5c5749",
    "text.link": "#1f5a4e", "text.inverse": "#f7f1e1",
    "accent.base": "#b83b17", "accent.hover": "#9f3213", "accent.active": "#7d2710",
    "accent.subtle": "rgba(195, 65, 28, 0.07)", "accent.fg": "#fff8ea",
    "border.base": "rgba(28, 27, 21, 0.18)", "border.strong": "rgba(28, 27, 21, 0.46)",
    "border.focus": "#b83b17", "border.input": "#6b6453",
    "success": "#2a6e46", "successBg": "rgba(31, 90, 78, 0.08)",
    "warning": "#ad7714", "warningBg": "rgba(173, 119, 20, 0.09)",
    "danger": "#a82c17", "dangerBg": "rgba(168, 44, 23, 0.07)",
    "info": "#1f5a7a", "infoBg": "rgba(31, 90, 122, 0.08)",
    "code.bg": "#fbf7ea", "code.text": "#1c1b15", "code.addBg": "#d8f3df",
    "code.addFg": "#0f3d22", "code.delBg": "#fbe0d9", "code.delFg": "#6b160c",
    "code.gutter": "#f5efdf",
    "chart.bg": "#e7dec7", "chart.1": "#2f5d50", "chart.2": "#b5532e", "chart.3": "#3c5f8a",
    "chart.4": "#7a4f8f", "chart.5": "#946d12", "chart.6": "#2d7f80", "chart.7": "#8a5a3a",
    "chart.8": "#55606b", "chart.label": "#1c1b15",
}
DARK = {
    "bg.canvas": "#171513", "bg.surface": "#201d1a", "bg.surfaceAlt": "#232019",
    "bg.sidebar": "#282420", "bg.topbar": "rgba(23, 21, 19, 0.98)", "bg.input": "#241f1b",
    "bg.hover": "#2b2622", "bg.selected": "rgba(32, 29, 26, 0.55)",
    "bg.overlay": "rgba(8, 7, 6, 0.68)",
    "text.primary": "#ece5d4", "text.secondary": "#d8cfbb", "text.muted": "#b8af9b",
    "text.link": "#6fc29a", "text.inverse": "#f6f0e0",
    "accent.base": "#e06a3f", "accent.hover": "#f08a62", "accent.active": "#f29a70",
    "accent.subtle": "rgba(224, 106, 63, 0.14)", "accent.fg": "#1a120e",
    "border.base": "rgba(236, 229, 212, 0.16)", "border.strong": "rgba(236, 229, 212, 0.40)",
    "border.focus": "#e06a3f", "border.input": "#a39a87",
    "success": "#5fbf8a", "successBg": "rgba(111, 194, 154, 0.15)",
    "warning": "#d9a441", "warningBg": "rgba(217, 164, 65, 0.16)",
    "danger": "#f07a66", "dangerBg": "rgba(240, 122, 102, 0.12)",
    "info": "#7fb6d9", "infoBg": "rgba(127, 182, 217, 0.16)",
    "code.bg": "#201d1a", "code.text": "#ece5d4", "code.addBg": "#173323",
    "code.addFg": "#b9ebc9", "code.delBg": "#3a1f1a", "code.delFg": "#ffc0b0",
    "code.gutter": "#282420",
    "chart.bg": "#232019", "chart.1": "#4f9a86", "chart.2": "#d97b52", "chart.3": "#6d97cf",
    "chart.4": "#b27bc7", "chart.5": "#cba23e", "chart.6": "#55b3b4", "chart.7": "#c08a66",
    "chart.8": "#8f9aa6", "chart.label": "#ece5d4",
}
SEPIA_LIGHT = dict(LIGHT, **{
    "bg.canvas": "#f4ead5", "bg.surface": "#fcf4e2", "bg.surfaceAlt": "#ebe0c8",
    "bg.sidebar": "#f6edda", "bg.topbar": "rgba(244, 234, 213, 0.98)", "bg.input": "#fffcf2",
    "bg.hover": "#fffaf0", "bg.selected": "rgba(252, 244, 226, 0.45)",
})
SEPIA_DARK = dict(DARK, **{
    "bg.canvas": "#1a1510", "bg.surface": "#221c15", "bg.surfaceAlt": "#261f17",
    "bg.sidebar": "#2b231a", "bg.topbar": "rgba(26, 21, 16, 0.98)", "bg.input": "#271f17",
    "bg.hover": "#2f261c", "bg.selected": "rgba(34, 28, 21, 0.58)",
})
MIDNIGHT_LIGHT = dict(LIGHT, **{
    "bg.canvas": "#e8edf2", "bg.surface": "#f4f7fa", "bg.surfaceAlt": "#dde5ee",
    "bg.sidebar": "#edf1f6", "bg.topbar": "rgba(232, 237, 242, 0.98)", "bg.input": "#fbfdff",
    "bg.hover": "#f7fafd", "bg.selected": "rgba(244, 247, 250, 0.45)",
    "text.primary": "#101820", "text.secondary": "#1c2833", "text.muted": "#4a5866",
    "text.link": "#1f5a7e", "accent.base": "#1f5f9e", "accent.hover": "#184c80",
    "accent.active": "#123a63", "accent.fg": "#f7fbff", "border.focus": "#1f5f9e",
    "border.input": "#5b6b7a",
})
MIDNIGHT_DARK = dict(DARK, **{
    "bg.canvas": "#0f141a", "bg.surface": "#151b23", "bg.surfaceAlt": "#19212b",
    "bg.sidebar": "#1b2430", "bg.topbar": "rgba(15, 20, 26, 0.98)", "bg.input": "#18202a",
    "bg.hover": "#1e2834", "bg.selected": "rgba(21, 27, 35, 0.6)",
    "text.primary": "#e3ebf3", "text.secondary": "#c9d4e0", "text.muted": "#a3b1c0",
    "text.link": "#7fc0ea", "accent.base": "#5aa7e0", "accent.hover": "#7cbbeb",
    "accent.active": "#3f89c4", "accent.fg": "#06111b", "border.focus": "#5aa7e0",
    "border.input": "#94a4b4",
})
CONTRAST_LIGHT = {
    "bg.canvas": "#ffffff", "bg.surface": "#ffffff", "bg.surfaceAlt": "#f2f2f2",
    "bg.sidebar": "#f5f5f5", "bg.topbar": "rgba(255, 255, 255, 0.98)", "bg.input": "#ffffff",
    "bg.hover": "#f0f0f0", "bg.selected": "#e0e0e0", "bg.overlay": "rgba(0, 0, 0, 0.7)",
    "text.primary": "#000000", "text.secondary": "#000000", "text.muted": "#333333",
    "text.link": "#0000aa", "text.inverse": "#ffffff",
    "accent.base": "#0000aa", "accent.hover": "#000080", "accent.active": "#000055",
    "accent.subtle": "rgba(0, 0, 170, 0.10)", "accent.fg": "#ffffff",
    "border.base": "#000000", "border.strong": "#000000", "border.focus": "#000000",
    "border.input": "#000000",
    "success": "#006600", "successBg": "rgba(0, 102, 0, 0.08)",
    "warning": "#7a4f00", "warningBg": "rgba(122, 79, 0, 0.08)",
    "danger": "#a80000", "dangerBg": "rgba(168, 0, 0, 0.08)",
    "info": "#004488", "infoBg": "rgba(0, 68, 136, 0.08)",
    "code.bg": "#ffffff", "code.text": "#000000", "code.addBg": "#e0ffe0",
    "code.addFg": "#004400", "code.delBg": "#ffe0e0", "code.delFg": "#660000",
    "code.gutter": "#f0f0f0",
    "chart.bg": "#ffffff", "chart.1": "#2f5d50", "chart.2": "#a3411f", "chart.3": "#2c4f7a",
    "chart.4": "#6a3f7f", "chart.5": "#7a5900", "chart.6": "#1d696a", "chart.7": "#744a2c",
    "chart.8": "#3f4a55", "chart.label": "#000000",
}
CONTRAST_DARK = {
    "bg.canvas": "#000000", "bg.surface": "#000000", "bg.surfaceAlt": "#111111",
    "bg.sidebar": "#0a0a0a", "bg.topbar": "rgba(0, 0, 0, 0.98)", "bg.input": "#000000",
    "bg.hover": "#1a1a1a", "bg.selected": "#222222", "bg.overlay": "rgba(0, 0, 0, 0.8)",
    "text.primary": "#ffffff", "text.secondary": "#ffffff", "text.muted": "#dddddd",
    "text.link": "#9999ff", "text.inverse": "#000000",
    "accent.base": "#ffff00", "accent.hover": "#ffff66", "accent.active": "#e6e600",
    "accent.subtle": "rgba(255, 255, 0, 0.14)", "accent.fg": "#000000",
    "border.base": "#ffffff", "border.strong": "#ffffff", "border.focus": "#ffffff",
    "border.input": "#ffffff",
    "success": "#00ff66", "successBg": "rgba(0, 255, 102, 0.12)",
    "warning": "#ffcc00", "warningBg": "rgba(255, 204, 0, 0.12)",
    "danger": "#ff6666", "dangerBg": "rgba(255, 102, 102, 0.12)",
    "info": "#66ccff", "infoBg": "rgba(102, 204, 255, 0.12)",
    "code.bg": "#000000", "code.text": "#ffffff", "code.addBg": "#003300",
    "code.addFg": "#b3ffb3", "code.delBg": "#330000", "code.delFg": "#ffb3b3",
    "code.gutter": "#111111",
    "chart.bg": "#000000", "chart.1": "#66d9c0", "chart.2": "#ff9e75", "chart.3": "#8fb8ff",
    "chart.4": "#d1a6e8", "chart.5": "#e6c25a", "chart.6": "#7fe0e1", "chart.7": "#e0b08a",
    "chart.8": "#b8c4d0", "chart.label": "#ffffff",
}
BUILTIN_NAMES = {
    "system": "System", "light": "Light", "dark": "Dark",
    "sepia": "Sepia", "midnight": "Midnight", "contrast": "High Contrast",
}
BUILTIN_DESC = {
    "system": "Follows the light or dark set from the operating system.",
    "light": "The warm paper light theme.",
    "dark": "The warm charcoal dark theme.",
    "sepia": "A warmer paper and coffee theme.",
    "midnight": "A cool blue night theme.",
    "contrast": "Black and white with strong borders and bright accents.",
}
BUILTIN_PALETTES = {
    "system": (LIGHT, DARK), "light": (LIGHT, DARK), "dark": (LIGHT, DARK),
    "sepia": (SEPIA_LIGHT, SEPIA_DARK), "midnight": (MIDNIGHT_LIGHT, MIDNIGHT_DARK),
    "contrast": (CONTRAST_LIGHT, CONTRAST_DARK),
}


def builtin_theme(tid):
    lp, dp = BUILTIN_PALETTES[tid]
    modes = {"light": dict(COMMON_ROLES, **lp), "dark": dict(COMMON_ROLES, **dp)}
    return {
        "format": FORMAT, "version": VERSION, "id": tid, "name": BUILTIN_NAMES[tid],
        "description": BUILTIN_DESC[tid], "builtin": True, "basedOn": tid,
        "assets": {}, "modes": modes, "pages": {},
    }


# ---------- CSS builder ----------

def _resolve_value(role, value, theme_id, assets):
    r = ROLES[role]
    t = r["type"]
    if t == "color":
        return value
    if t == "font":
        if value in FONT_STACKS:
            return FONT_STACKS[value]
        fam = "BubbaThemeFont-%s" % re.sub(r"[^a-z0-9-]", "", value)
        return '"%s", system-ui, sans-serif' % fam
    if t == "length":
        return value
    if t == "number":
        return str(value)
    if t == "weight":
        return str(value)
    if t == "int":
        return str(value)
    if t == "enum":
        if role.startswith("shadow."):
            return SHADOW_VALUES.get(value, "none")
        return value
    if t == "image":
        if value == "":
            return "none"
        meta = assets.get(value) or {}
        if meta.get("kind") != "image":
            return "none"
        return 'url("/theme-assets/%s/%s")' % (theme_id, value)
    return ""


def build_css(theme):
    tid = theme["id"]
    assets = theme.get("assets", {})
    light, dark = theme["modes"]["light"], theme["modes"]["dark"]
    out = ["/* BubbaAI theme %s v%d. Built by the server from typed roles. */" % (tid, VERSION)]
    for aid, meta in sorted(assets.items()):
        if meta["kind"] == "font":
            fam = "BubbaThemeFont-%s" % re.sub(r"[^a-z0-9-]", "", aid)
            out.append('@font-face { font-family: "%s"; src: url("/theme-assets/%s/%s") format("woff2"); font-display: swap; }'
                       % (fam, tid, aid))
    def role_lines(mode, only=None):
        lines = []
        keys = only if only is not None else ROLE_ORDER
        for role in keys:
            if role not in mode or role not in ROLES:
                continue
            val = _resolve_value(role, mode[role], tid, assets)
            lines.append("  %s: %s;" % (ROLES[role]["css"], val))
        return lines
    out.append(":root {\n  color-scheme: light;\n" + "\n".join(role_lines(light)) + "\n}")
    out.append(':root[data-theme="dark"] {\n  color-scheme: dark;\n' + "\n".join(role_lines(dark)) + "\n}")
    for page in sorted(theme.get("pages", {})):
        cfg = theme["pages"][page]
        if cfg.get("light"):
            out.append(':root[data-page="%s"]:not([data-theme="dark"]) {\n%s\n}' % (page, "\n".join(role_lines(cfg["light"]))))
        if cfg.get("dark"):
            out.append(':root[data-theme="dark"][data-page="%s"] {\n%s\n}'
                       % (page, "\n".join(role_lines(cfg["dark"]))))
        wall = cfg.get("wallpaper") or ""
        if wall and wall in assets:
            out.append(':root[data-page="%s"] body { background-color: var(--paper); background-image: url("/theme-assets/%s/%s"); background-position: var(--image-position); background-size: cover; background-attachment: scroll; }'
                       % (page, tid, wall))
    wall = light.get("image.wallpaperAsset") or ""
    if wall and wall in assets:
        out.append('body { background-color: var(--paper); background-image: url("/theme-assets/%s/%s"); background-position: var(--image-position); background-size: cover; background-attachment: scroll; }'
                   % (tid, wall))
    header = light.get("image.headerAsset") or ""
    if header and header in assets:
        out.append('.topbar { background-image: url("/theme-assets/%s/%s"); background-position: var(--image-position); background-size: cover; background-repeat: no-repeat; }'
                   % (tid, header))
    pageimg = light.get("image.pageAsset") or ""
    if pageimg and pageimg in assets:
        out.append('main { background-image: url("/theme-assets/%s/%s"); background-position: var(--image-position); background-size: cover; background-repeat: no-repeat; }'
                   % (tid, pageimg))
    logo = light.get("image.logoAsset") or ""
    if logo and logo in assets:
        out.append('.brand-mark { background-image: url("/theme-assets/%s/%s"); background-size: contain; background-position: center; background-repeat: no-repeat; }'
                   % (tid, logo))
        out.append('.brand-mark svg { display: none; }')
    out.append(":focus-visible { outline-color: var(--focus-ring); }")
    return "\n".join(out) + "\n"


def _chmod(path, mode):
    """Make one theme file or folder owner-only; raise if it cannot be done."""
    if os.name == "nt":
        user = os.environ.get("USERNAME") or ""
        if not user:
            raise RuntimeError("could not find the current Windows user name for the theme folder ACL")
        # Pass 142a: a folder keeps the grant inheritable (OI)(CI). Without
        # it, Windows removes the inherited ACEs from the files already inside
        # (the theme CSS cache) and they become unreadable on the next start.
        grant = f"{user}:(OI)(CI)F" if Path(path).is_dir() else f"{user}:F"
        proc = subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", grant],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            msg = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"icacls could not set owner-only permissions on {Path(path).name}: {msg}")
        return
    os.chmod(path, mode)
    if not (mode & 0o077) and (os.stat(path).st_mode & 0o077):
        raise RuntimeError(f"{Path(path).name} permissions are not owner-only")


class ThemeStore:
    def __init__(self, data_dir, log=None):
        self.base = Path(data_dir) / "themes"
        self.cache = self.base / "cache"
        self.active_file = self.base / "active.json"
        self.log = log or (lambda _msg: None)
        self._lock = threading.RLock()
        try:
            self.base.mkdir(parents=True, exist_ok=True)
            _chmod(self.base, 0o700)
            self.cache.mkdir(parents=True, exist_ok=True)
            _chmod(self.cache, 0o700)
            self._seed_builtins()
        except Exception as e:
            self.log("theme store init warning: %s: %s" % (type(e).__name__, e))

    # ----- paths and safe helpers -----
    def theme_dir(self, tid):
        if not isinstance(tid, str) or not ID_RE.match(tid):
            return None
        p = (self.base / tid).resolve()
        try:
            p.relative_to(self.base.resolve())
        except Exception:
            return None
        return p

    def _atomic_write(self, path, data, mode=0o600):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp-%d-%d" % (os.getpid(), threading.get_ident()))
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
        _chmod(tmp, mode)
        os.replace(str(tmp), str(path))
        _chmod(path, mode)

    def _seed_builtins(self):
        for tid in BUILTIN_IDS:
            td = self.base / tid
            tf = td / "theme.json"
            need = True
            if tf.is_file():
                res = validate_theme(self._read_json(tf))
                need = not (res.get("ok") and res["theme"].get("builtin") and res["theme"].get("id") == tid)
            if need:
                td.mkdir(parents=True, exist_ok=True)
                _chmod(td, 0o700)
                (td / "assets").mkdir(exist_ok=True)
                _chmod(td / "assets", 0o700)
                self._atomic_write(tf, json.dumps(builtin_theme(tid), indent=2, ensure_ascii=False) + "\n")

    def _read_json(self, path):
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            return None

    def _load(self, tid):
        td = self.theme_dir(tid)
        if td is None:
            return None, _err("bad_id", "Theme id is not allowed.")
        tf = td / "theme.json"
        if not tf.is_file():
            return None, _err("not_found", "Theme '%s' was not found." % tid)
        try:
            raw = tf.read_text(encoding="utf-8")
        except Exception:
            return None, _err("corrupt", "Theme '%s' could not be read." % tid)
        res = validate_theme(raw, check_asset_files=False)
        if not res.get("ok"):
            msg = res["errors"][0]["message"] if res.get("errors") else "Theme file is corrupt."
            return None, _err("corrupt", "Theme '%s' has a broken theme.json: %s" % (tid, msg))
        return res["theme"], None

    # ----- active theme -----
    def get_active(self):
        try:
            if self.active_file.is_file():
                doc = json.loads(self.active_file.read_text(encoding="utf-8"))
                tid = doc.get("id") if isinstance(doc, dict) else None
                if isinstance(tid, str) and ID_RE.match(tid) and self.theme_dir(tid).joinpath("theme.json").is_file():
                    theme, err = self._load(tid)
                    if theme:
                        return tid
        except Exception:
            pass
        return "system"

    def get_active_mode(self):
        """The mode saved with the active theme: light, dark or system."""
        try:
            if self.active_file.is_file():
                doc = json.loads(self.active_file.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    m = doc.get("mode")
                    if m in ("light", "dark", "system"):
                        return m
                    if doc.get("id") == "dark":
                        return "dark"
                    if doc.get("id") == "light":
                        return "light"
        except Exception:
            pass
        return "system"

    # ----- public API -----
    def list_themes(self):
        with self._lock:
            builtins, users, bad = [], [], []
            for tid in BUILTIN_IDS:
                theme, err = self._load(tid)
                if theme:
                    builtins.append(self._summary(theme))
                else:
                    bad.append({"id": tid, "error": err["message"] if err else "broken"})
            try:
                entries = sorted(self.base.iterdir(), key=lambda p: p.name)
            except Exception:
                entries = []
            for p in entries:
                if not p.is_dir() or p.name in BUILTIN_IDS or p.name == "cache" or p.name.startswith("."):
                    continue
                if not ID_RE.match(p.name):
                    continue
                if not (p / "theme.json").is_file():
                    continue
                theme, err = self._load(p.name)
                if theme:
                    users.append(self._summary(theme))
                else:
                    bad.append({"id": p.name, "error": err["message"] if err else "broken"})
            active = self.get_active()
            return {"ok": True, "builtins": list(BUILTIN_IDS), "themes": users,
                    "all": builtins + users, "builtin_themes": builtins, "broken": bad,
                    "active": active, "schema": schema_public(), "pages": list(PAGE_IDS),
                    "role_count": len(ROLE_ORDER)}

    def _summary(self, theme):
        return {"id": theme["id"], "name": theme["name"], "builtin": bool(theme.get("builtin")),
                "basedOn": theme.get("basedOn"), "description": theme.get("description", ""),
                "assets": len(theme.get("assets", {})), "pages": sorted(theme.get("pages", {}).keys())}

    def read(self, tid, page=None):
        if not isinstance(tid, str) or not ID_RE.match(tid):
            return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
        theme, err = self._load(tid)
        if err:
            return {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
        out = {"ok": True, "theme": theme, "builtin": bool(theme.get("builtin"))}
        if page:
            if page not in PAGE_IDS:
                return {"ok": False, "http_status": 400, "errors": [_err("unknown_page", "Unknown page '%s'." % page)]}
            eff = {"light": dict(theme["modes"]["light"]), "dark": dict(theme["modes"]["dark"])}
            for mode in ("light", "dark"):
                eff[mode].update((theme.get("pages", {}).get(page) or {}).get(mode, {}))
            out["page"] = page
            out["modes"] = eff
        return out

    def validate_only(self, body):
        raw = body.get("theme", body.get("data", body)) if isinstance(body, dict) else body
        res = validate_theme(raw)
        res.setdefault("ok", False)
        if res.get("ok"):
            res["valid"] = True
            res["note"] = "Theme is valid. Nothing was saved."
        else:
            res["valid"] = False
        return res

    def save(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            raw = body.get("theme", body.get("data", body))
            if not isinstance(raw, dict):
                res = validate_theme(raw)
                return dict(res, http_status=400)
            raw = dict(raw)
            req_id = body.get("id") or raw.get("id")
            if req_id in BUILTIN_IDS:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("builtin_readonly", "Built-in themes cannot be overwritten. Duplicate it first.")]}
            name_override = None
            if isinstance(body.get("name"), str) and body["name"].strip():
                name_override = body["name"].strip()
                raw["name"] = name_override
            if "format" not in raw:
                raw["format"] = FORMAT
            if "version" not in raw:
                raw["version"] = VERSION
            if not raw.get("basedOn"):
                raw["basedOn"] = "light"
            res = validate_theme(raw)
            if not res.get("ok"):
                return dict(res, http_status=400)
            theme = res["theme"]
            with self._lock:
                wanted = raw.get("id")
                if isinstance(wanted, str) and ID_RE.match(wanted) and wanted not in BUILTIN_IDS:
                    if self.theme_dir(wanted).joinpath("theme.json").is_file():
                        existing, _ = self._load(wanted)
                        if existing and existing.get("builtin"):
                            return {"ok": False, "http_status": 400,
                                    "errors": [_err("builtin_readonly", "Built-in themes cannot be overwritten.")]}
                        tid = wanted
                    else:
                        tid = wanted
                else:
                    tid = self._next_id(theme["name"])
                theme["id"] = tid
                theme["builtin"] = False
                theme["basedOn"] = raw.get("basedOn", "light")
                td = self.theme_dir(tid)
                # check that referenced assets exist on disk before creating a new folder
                if theme.get("assets"):
                    aerr = validate_pack_assets(theme["assets"], self._read_asset_dir(td, theme["assets"]))
                    if aerr:
                        return {"ok": False, "http_status": 400, "errors": aerr}
                size = len((json.dumps(theme, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
                old_manifest = 0
                old_tf = td / "theme.json"
                try:
                    old_manifest = old_tf.stat().st_size if old_tf.is_file() else 0
                except Exception:
                    old_manifest = 0
                if self._quota_used() - old_manifest + size > QUOTA_MAX:
                    return {"ok": False, "http_status": 413,
                            "errors": [_err("quota", "The themes folder is full. Delete a theme before saving another.")]}
                td.mkdir(parents=True, exist_ok=True)
                _chmod(td, 0o700)
                (td / "assets").mkdir(exist_ok=True)
                _chmod(td / "assets", 0o700)
                self._atomic_write(td / "theme.json", json.dumps(theme, indent=2, ensure_ascii=False) + "\n")
                css_hash, _css = self._css_for_theme(theme)
                self._prune_cache()
            return {"ok": True, "theme": theme, "themes": self._user_list(),
                    "css": "/theme-css/%s.css" % css_hash, "warnings": res.get("warnings", []),
                    "note": "Saved theme '%s'." % theme["name"]}
        except Exception as e:
            self.log("theme save error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("save_error", "The theme could not be saved.")]}

    def _user_list(self):
        out = []
        for p in sorted(self.base.iterdir(), key=lambda x: x.name) if self.base.is_dir() else []:
            if p.is_dir() and ID_RE.match(p.name) and p.name not in BUILTIN_IDS and (p / "theme.json").is_file():
                t, err = self._load(p.name)
                if t:
                    out.append(self._summary(t))
        return out

    def _next_id(self, name):
        slug = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-") or "theme"
        slug = slug[:48]
        if slug in BUILTIN_IDS:
            slug = "my-" + slug
        ids = set(BUILTIN_IDS)
        if self.base.is_dir():
            ids |= {p.name for p in self.base.iterdir() if p.is_dir()}
        cand, n = slug, 2
        while cand in ids:
            cand = "%s-%d" % (slug, n)
            n += 1
        return cand

    def duplicate(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            sid = body.get("id")
            if not isinstance(sid, str) or not ID_RE.match(sid):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            src, err = self._load(sid)
            if err:
                return {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
            with self._lock:
                name = body.get("name")
                if not _plain_name(name):
                    base = src["name"][:50].strip()
                    name = base + " Copy"
                tid = self._next_id(name)
                theme = json.loads(json.dumps(src))
                theme["id"] = tid
                theme["name"] = name.strip()
                theme["builtin"] = False
                theme["basedOn"] = sid if sid in BUILTIN_IDS else (src.get("basedOn") or "light")
                td = self.theme_dir(tid)
                asset_items = []
                asset_total = 0
                if src.get("assets"):
                    sdir = self.theme_dir(sid)
                    for aid, meta in theme["assets"].items():
                        sp = (sdir / meta["file"]).resolve()
                        try:
                            sp.relative_to((sdir / "assets").resolve())
                        except Exception:
                            return {"ok": False, "http_status": 400, "errors": [_err("bad_asset_path", "Asset path is not safe.")]}
                        if not sp.is_file():
                            return {"ok": False, "http_status": 400, "errors": [_err("missing_asset", "Asset file is missing.")]}
                        asset_total += sp.stat().st_size
                        asset_items.append((sp, td / meta["file"]))
                res = validate_theme(theme)
                if not res.get("ok"):
                    return dict(res, http_status=400)
                manifest_bytes = json.dumps(theme, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"
                if self._quota_used() + asset_total + len(manifest_bytes) > QUOTA_MAX:
                    return {"ok": False, "http_status": 413,
                            "errors": [_err("quota", "The themes folder is full. Delete a theme before duplicating.")]}
                created = False
                try:
                    td.mkdir(parents=True, exist_ok=True)
                    created = True
                    _chmod(td, 0o700)
                    if asset_items:
                        adir = td / "assets"
                        adir.mkdir(exist_ok=True)
                        _chmod(adir, 0o700)
                        for sp, dest in asset_items:
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            self._atomic_write(dest, sp.read_bytes())
                    self._atomic_write(td / "theme.json", manifest_bytes)
                except Exception:
                    if created:
                        shutil.rmtree(td, ignore_errors=True)
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("duplicate_error", "The theme could not be duplicated.")]}
                css_hash, _ = self._css_for_theme(theme)
                self._prune_cache()
            return {"ok": True, "theme": theme, "themes": self._user_list(),
                    "css": "/theme-css/%s.css" % css_hash, "note": "Duplicated '%s' as '%s'." % (src["name"], theme["name"])}
        except Exception as e:
            self.log("theme duplicate error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("duplicate_error", "The theme could not be duplicated.")]}

    def delete(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            tid = body.get("id")
            if tid in BUILTIN_IDS:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("builtin_readonly", "Built-in themes cannot be deleted.")]}
            if not isinstance(tid, str) or not ID_RE.match(tid):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            with self._lock:
                td = self.theme_dir(tid)
                if td is None or not td.is_dir():
                    return {"ok": False, "http_status": 404, "errors": [_err("not_found", "Theme '%s' was not found." % tid)]}
                theme, _err0 = self._load(tid)
                shutil.rmtree(td)
                self._prune_cache()
                if self.get_active() == tid:
                    self._atomic_write(self.active_file, json.dumps({"id": "system", "mode": "system"}, indent=2) + "\n")
            return {"ok": True, "deleted": tid, "themes": self._user_list(),
                    "note": "Deleted theme '%s'." % ((theme or {}).get("name", tid))}
        except Exception as e:
            self.log("theme delete error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("delete_error", "The theme could not be deleted.")]}

    def rename(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            tid = body.get("id")
            name = body.get("name")
            if tid in BUILTIN_IDS:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("builtin_readonly", "Built-in themes cannot be renamed.")]}
            if not isinstance(name, str) or not name.strip():
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_name", "New theme name is required.")]}
            if not _plain_name(name):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_name", "Theme name must be 1 to 60 plain letters, numbers, spaces, dots, dashes or underscores.")]}
            if not isinstance(tid, str) or not ID_RE.match(tid):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            with self._lock:
                theme, err = self._load(tid)
                if err:
                    return {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
                theme["name"] = name.strip()
                res = validate_theme(theme)
                if not res.get("ok"):
                    return dict(res, http_status=400)
                self._atomic_write(self.theme_dir(tid) / "theme.json", json.dumps(theme, indent=2, ensure_ascii=False) + "\n")
                css_hash, _ = self._css_for_theme(theme)
                self._prune_cache()
            return {"ok": True, "theme": theme, "themes": self._user_list(),
                    "css": "/theme-css/%s.css" % css_hash, "note": "Theme renamed to '%s'." % theme["name"]}
        except Exception as e:
            self.log("theme rename error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("rename_error", "The theme could not be renamed.")]}

    def set_active(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            tid = body.get("id")
            mode = body.get("mode")
            if not isinstance(tid, str) or not ID_RE.match(tid):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            if mode is not None and mode not in ("light", "dark", "system"):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_mode", "Mode must be light, dark or system.")]}
            theme, err = self._load(tid)
            if err:
                return {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
            with self._lock:
                if mode is None:
                    mode = self.get_active_mode()
                self._atomic_write(self.active_file, json.dumps({"id": tid, "mode": mode,
                    "set": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2) + "\n")
                css_hash, _ = self._css_for_theme(theme)
            return {"ok": True, "active": tid, "mode": mode, "css": "/theme-css/%s.css" % css_hash,
                    "note": "Active theme is now '%s'." % theme["name"]}
        except Exception as e:
            self.log("theme active error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("active_error", "The active theme could not be changed.")]}

    def reset_role(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            tid = body.get("id")
            role = body.get("role")
            mode = body.get("mode", "both")
            if tid in BUILTIN_IDS:
                return {"ok": False, "http_status": 400, "errors": [_err("builtin_readonly", "Built-in themes cannot be changed.")]}
            if not isinstance(tid, str) or not ID_RE.match(tid):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            if role not in ROLES:
                return {"ok": False, "http_status": 400, "errors": [_err("unknown_role", "Unknown style role '%s'." % (role,))]}
            if mode not in ("light", "dark", "both"):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_mode", "Mode must be light, dark or both.")]}
            with self._lock:
                theme, err = self._load(tid)
                if err:
                    return {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
                base_id = theme.get("basedOn")
                if base_id not in BUILTIN_IDS:
                    base_id = "light"
                builtin = builtin_theme(base_id)
                modes = ("light", "dark") if mode == "both" else (mode,)
                for m in modes:
                    theme["modes"][m][role] = builtin["modes"][m][role]
                res = validate_theme(theme)
                if not res.get("ok"):
                    return dict(res, http_status=400)
                td = self.theme_dir(tid)
                self._atomic_write(td / "theme.json", json.dumps(theme, indent=2, ensure_ascii=False) + "\n")
                css_hash, _ = self._css_for_theme(theme)
                self._prune_cache()
            return {"ok": True, "theme": theme, "role": role, "mode": mode,
                    "from": base_id, "css": "/theme-css/%s.css" % css_hash,
                    "warnings": res.get("warnings", []),
                    "note": "Reset %s to the built-in '%s' value." % (ROLES[role]["label"], BUILTIN_NAMES[base_id])}
        except Exception as e:
            self.log("theme reset error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("reset_error", "The role could not be reset.")]}

    # ----- pack import / export -----
    def _read_asset_dir(self, td, assets):
        out = {}
        for aid, meta in assets.items():
            p = td / meta["file"]
            try:
                out[meta["file"]] = p.read_bytes()
            except Exception:
                pass
        return out

    def export_pack(self, tid):
        try:
            if not isinstance(tid, str) or not ID_RE.match(tid):
                return None, {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            with self._lock:
                theme, err = self._load(tid)
                if err:
                    return None, {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
                td = self.theme_dir(tid)
                assets_bytes = {}
                for aid, meta in theme.get("assets", {}).items():
                    p = td / meta["file"]
                    raw = p.read_bytes() if p.is_file() else None
                    if raw is None:
                        return None, {"ok": False, "http_status": 400,
                                      "errors": [_err("missing_asset", "Asset '%s' is missing from the theme folder." % aid, asset=aid)]}
                    assets_bytes[meta["file"]] = raw
                # same validation both ways: validate the pack before writing it
                res = validate_theme(theme, assets_bytes=assets_bytes)
                if not res.get("ok"):
                    return None, dict(res, http_status=400)
                clean = res["theme"]
                manifest = json.dumps(clean, indent=2, ensure_ascii=False) + "\n"
                buf = BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("theme.json", manifest)
                    for rel in sorted(assets_bytes):
                        zf.writestr(rel, assets_bytes[rel])
                raw_zip = buf.getvalue()
                if len(raw_zip) > PACK_COMPRESSED_MAX:
                    return None, {"ok": False, "http_status": 413,
                                  "errors": [_err("pack_too_large", "The theme pack is too large.")]}
                return raw_zip, {"ok": True, "id": tid, "name": clean["name"],
                                 "bytes": len(raw_zip), "files": 1 + len(assets_bytes)}
        except Exception as e:
            self.log("theme export error: %s: %s" % (type(e).__name__, e))
            return None, {"ok": False, "http_status": 400, "errors": [_err("export_error", "The theme could not be exported.")]}

    def _validate_pack_tree(self, theme_text, assets_bytes):
        data, perr = _strict_loads(theme_text) if isinstance(theme_text, str) else (theme_text, None)
        if perr:
            return {"ok": False, "errors": [_err("bad_json", perr)], "warnings": []}
        res = validate_theme(data, assets_bytes=assets_bytes)
        return res

    def import_pack(self, body):
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            if "zip_b64" in body:
                raw_zip = self._decode_zip_b64(body.get("zip_b64"))
                if isinstance(raw_zip, dict):
                    return raw_zip
                got = self._unpack_zip(raw_zip)
                if isinstance(got, dict):
                    return got
                theme_text, assets_bytes = got
            elif "folder" in body:
                folder = body.get("folder")
                if not isinstance(folder, str) or not folder.strip():
                    return {"ok": False, "http_status": 400, "errors": [_err("bad_folder", "Folder path is required.")]}
                got = self._read_pack_folder(folder)
                if isinstance(got, dict):
                    return got
                theme_text, assets_bytes = got
            elif "files" in body:
                got = self._read_pack_files_map(body.get("files"))
                if isinstance(got, dict):
                    return got
                theme_text, assets_bytes = got
            else:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_request", "Send a zip_b64 pack, a folder path or a files map.")]}
            res = self._validate_pack_tree(theme_text, assets_bytes)
            if not res.get("ok"):
                return dict(res, http_status=400)
            theme = res["theme"]
            with self._lock:
                wanted = theme["id"]
                if wanted in BUILTIN_IDS or self.theme_dir(wanted).joinpath("theme.json").is_file():
                    tid = self._next_id(theme["name"])
                else:
                    tid = wanted
                theme["id"] = tid
                theme["builtin"] = False
                total = sum(len(v) for v in assets_bytes.values()) + len(json.dumps(theme).encode("utf-8"))
                if self._quota_used() + total > QUOTA_MAX:
                    return {"ok": False, "http_status": 413,
                            "errors": [_err("quota", "The themes folder is full. Delete a theme before importing.")]}
                tmp = self.base / (".import-%d-%d" % (os.getpid(), threading.get_ident()))
                if tmp.exists():
                    shutil.rmtree(tmp, ignore_errors=True)
                tmp.mkdir(parents=True, exist_ok=True)
                _chmod(tmp, 0o700)
                try:
                    (tmp / "assets").mkdir(exist_ok=True)
                    _chmod(tmp / "assets", 0o700)
                    for rel, raw in assets_bytes.items():
                        if rel == "theme.json":
                            continue
                        dest = (tmp / rel).resolve()
                        try:
                            dest.relative_to(tmp.resolve())
                        except Exception:
                            return {"ok": False, "http_status": 400,
                                    "errors": [_err("bad_asset_path", "A pack path climbs out of the theme folder.")]}
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        self._atomic_write(dest, raw)
                    self._atomic_write(tmp / "theme.json", json.dumps(theme, indent=2, ensure_ascii=False) + "\n")
                    dest_dir = self.theme_dir(tid)
                    if dest_dir.exists():
                        shutil.rmtree(dest_dir)
                    os.replace(str(tmp), str(dest_dir))
                    _chmod(dest_dir, 0o700)
                finally:
                    if tmp.exists():
                        shutil.rmtree(tmp, ignore_errors=True)
                css_hash, _ = self._css_for_theme(theme)
                self._prune_cache()
            return {"ok": True, "theme": theme, "themes": self._user_list(),
                    "css": "/theme-css/%s.css" % css_hash, "warnings": res.get("warnings", []),
                    "note": "Imported theme '%s'." % theme["name"]}
        except Exception as e:
            self.log("theme import error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400, "errors": [_err("import_error", "The theme pack could not be imported.")]}

    def _decode_zip_b64(self, val):
        if not isinstance(val, str) or not val.strip():
            return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "zip_b64 must hold the zip pack as base64.")]}
        if len(val) > ZIP_B64_MAX * 2:
            return {"ok": False, "http_status": 413, "errors": [_err("pack_too_large", "The theme pack is too large.")]}
        try:
            raw = base64.b64decode(val, validate=True)
        except Exception:
            return {"ok": False, "http_status": 400, "errors": [_err("bad_zip", "The pack is not valid base64 data.")]}
        if len(raw) > PACK_COMPRESSED_MAX:
            return {"ok": False, "http_status": 413, "errors": [_err("pack_too_large", "The theme pack is too large.")]}
        return raw

    def _unpack_zip(self, raw):
        try:
            zf = zipfile.ZipFile(BytesIO(raw))
        except Exception:
            return {"ok": False, "http_status": 400, "errors": [_err("bad_zip", "That file is not a valid zip pack.")]}
        try:
            infos = zf.infolist()
            if len(infos) > PACK_FILES_MAX:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("too_many_files", "A theme pack can hold at most %d files." % PACK_FILES_MAX)]}
            names, total = set(), 0
            theme_entries = 0
            out = {}
            for info in infos:
                name = info.filename
                if name in names:
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("duplicate_entry", "The zip pack holds the same file twice: %s." % name[:120])]}
                names.add(name)
                if info.flag_bits & 0x1:
                    return {"ok": False, "http_status": 400, "errors": [_err("encrypted_zip", "Encrypted zip packs are not supported.")]}
                if "\\" in name or name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in name.split("/"):
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("zip_slip", "The zip pack has a path that climbs out of the folder: %s." % name[:120])]}
                if (info.create_system == 3 and ((info.external_attr >> 16) & 0o170000) == 0o120000):
                    return {"ok": False, "http_status": 400, "errors": [_err("zip_symlink", "The zip pack holds a symbolic link.")]}
                if name.endswith("/"):
                    continue
                if name == "theme.json":
                    theme_entries += 1
                elif not ASSET_FILE_RE.match(name):
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("bad_zip_entry", "The zip pack holds a file that is not allowed: %s." % name[:120])]}
                total += max(0, info.file_size)
                if total > PACK_UNCOMPRESSED_MAX:
                    return {"ok": False, "http_status": 413,
                            "errors": [_err("pack_too_large", "The unpacked theme pack is larger than 64 MB.")]}
                cap = MANIFEST_MAX if name == "theme.json" else (FONT_MAX if name.endswith(".woff2") else IMAGE_MAX)
                if info.file_size > cap:
                    return {"ok": False, "http_status": 413,
                            "errors": [_err("file_too_large", "A file in the pack is too large: %s." % name[:120])]}
                try:
                    raw_item = zf.read(info)
                except Exception:
                    return {"ok": False, "http_status": 400, "errors": [_err("bad_zip", "A file in the zip pack could not be read.")]}
                if name != "theme.json":
                    out[name] = raw_item
                else:
                    out[name] = raw_item
            if theme_entries != 1:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_pack", "A theme pack must hold exactly one theme.json at its top level.")]}
            try:
                theme_text = out["theme.json"].decode("utf-8")
            except Exception:
                return {"ok": False, "http_status": 400, "errors": [_err("bad_json", "theme.json must be UTF-8 JSON.")]}
            assets = {k: v for k, v in out.items() if k != "theme.json"}
            return theme_text, assets
        finally:
            try:
                zf.close()
            except Exception:
                pass

    def _read_pack_files_map(self, files):
        """Browser folder import: same rules as a folder on disk, files sent as base64."""
        if not isinstance(files, dict) or not files:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_pack", "Folder import must send a map of file path to base64 data.")]}
        if len(files) > PACK_FILES_MAX:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("too_many_files", "A theme pack can hold at most %d files." % PACK_FILES_MAX)]}
        total = 0
        theme_text = None
        assets = {}
        for rel in sorted(files.keys()):
            raw_val = files[rel]
            if not isinstance(rel, str) or not rel or ".." in rel or "\\" in rel or rel.startswith("/") \
                    or re.match(r"^[A-Za-z]:", rel):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_pack", "A pack path is not allowed: %s" % str(rel)[:120])]}
            if rel != "theme.json" and not ASSET_FILE_RE.match(rel):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_pack", "The folder holds a file that is not allowed: %s" % rel[:120])]}
            if rel == "theme.json" and theme_text is not None:
                return {"ok": False, "http_status": 400, "errors": [_err("two_themes", "The folder holds more than one theme.json.")]}
            if not isinstance(raw_val, str) or not raw_val.strip() or len(raw_val) > ZIP_B64_MAX * 2:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_pack", "A file in the folder is not valid base64 data: %s" % rel[:120])]}
            try:
                raw = base64.b64decode(raw_val, validate=True)
            except Exception:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_pack", "A file in the folder is not valid base64 data: %s" % rel[:120])]}
            total += len(raw)
            if total > PACK_UNCOMPRESSED_MAX:
                return {"ok": False, "http_status": 413, "errors": [_err("pack_too_large", "The theme pack is larger than 64 MB.")]}
            cap = MANIFEST_MAX if rel == "theme.json" else (FONT_MAX if rel.endswith(".woff2") else IMAGE_MAX)
            if len(raw) > cap:
                return {"ok": False, "http_status": 413,
                        "errors": [_err("file_too_large", "A file in the pack is too large: %s" % rel[:120])]}
            if rel == "theme.json":
                try:
                    theme_text = raw.decode("utf-8")
                except Exception:
                    return {"ok": False, "http_status": 400, "errors": [_err("bad_json", "theme.json must be UTF-8 JSON.")]}
            else:
                assets[rel] = raw
        if theme_text is None:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_pack", "The folder must hold theme.json at its top level.")]}
        return theme_text, assets

    def upload_asset(self, body):
        """Browser file upload for one theme asset (WOFF2 font or PNG/JPEG/WebP image)."""
        try:
            if not isinstance(body, dict):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_request", "Request body must be a JSON object.")]}
            tid = body.get("id")
            kind = body.get("kind")
            if tid in BUILTIN_IDS:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("builtin_readonly", "Built-in themes cannot be changed. Duplicate it first.")]}
            if not isinstance(tid, str) or not ID_RE.match(tid):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_id", "Theme id is not allowed.")]}
            if kind not in ("font", "image"):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_kind", "Upload kind must be font or image.")]}
            name = body.get("name")
            if not isinstance(name, str) or not name.strip() or len(name) > 120 or _bad(name):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_name", "File name is not allowed.")]}
            low = name.strip().lower()
            ext = low.rsplit(".", 1)[1] if "." in low else ""
            if kind == "font":
                if ext == "svg":
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("svg_refused", "SVG files are not allowed. Use PNG, JPEG or WebP for images and WOFF2 for fonts.")]}
                if ext != "woff2":
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("bad_asset_type", "Fonts must be WOFF2 files (.woff2).")]}
                cap, cap_word = FONT_MAX, "2 MB"
            else:
                if ext == "svg":
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("svg_refused", "SVG images are not allowed. Use PNG, JPEG or WebP.")]}
                if ext not in ("png", "jpg", "jpeg", "webp"):
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("bad_asset_type", "Images must be PNG, JPEG or WebP files.")]}
                cap, cap_word = IMAGE_MAX, "5 MB"
            b64 = body.get("data_b64")
            if not isinstance(b64, str) or not b64.strip():
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_request", "File data is missing. Pick a file and try again.")]}
            if len(b64) > cap * 2:
                return {"ok": False, "http_status": 413,
                        "errors": [_err("asset_too_large", "The %s file is too large. The limit is %s." % ("font" if kind == "font" else "image", cap_word))]}
            try:
                raw = base64.b64decode(b64, validate=True)
            except Exception:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_request", "File data is not valid base64.")]}
            if not raw:
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_request", "That file is empty.")]}
            if len(raw) > cap:
                return {"ok": False, "http_status": 413,
                        "errors": [_err("asset_too_large", "The %s file is too large (%d bytes). The limit is %s." % (
                            "font" if kind == "font" else "image", len(raw), cap_word))]}
            if not _magic_ok(ext, kind, raw):
                msg = ("That file is not a real WOFF2 font." if kind == "font"
                       else "That file is not a real %s image." % ext.upper())
                return {"ok": False, "http_status": 400, "errors": [_err("bad_asset_content", msg)]}
            with self._lock:
                theme, err = self._load(tid)
                if err:
                    return {"ok": False, "http_status": 404 if err["code"] == "not_found" else 400, "errors": [err]}
                if theme.get("builtin"):
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("builtin_readonly", "Built-in themes cannot be changed. Duplicate it first.")]}
                stem = re.sub(r"[^a-z0-9]+", "-", low.rsplit(".", 1)[0]).strip("-")[:32] or kind
                existing = set(theme.get("assets", {}).keys())
                aid, n = stem, 2
                while aid in existing:
                    aid = "%s-%d" % (stem, n)
                    n += 1
                meta = {"file": "assets/%s.%s" % (aid, ext), "kind": kind,
                        "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw),
                        "media_type": MEDIA_TYPES[ext]}
                td = self.theme_dir(tid)
                new_theme = dict(theme)
                new_theme["assets"] = dict(theme.get("assets") or {})
                new_theme["assets"][aid] = meta
                new_manifest = len((json.dumps(new_theme, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
                old_tf = td / "theme.json"
                old_manifest = old_tf.stat().st_size if old_tf.is_file() else 0
                if self._quota_used() + len(raw) + max(0, new_manifest - old_manifest) > QUOTA_MAX:
                    return {"ok": False, "http_status": 413,
                            "errors": [_err("quota", "The themes folder is full. Delete a theme before uploading.")]}
                dest = td / meta["file"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                _chmod(dest.parent, 0o700)
                self._atomic_write(dest, raw)
                theme = new_theme
                res = validate_theme(theme)
                if not res.get("ok"):
                    try:
                        dest.unlink()
                    except Exception:
                        pass
                    return dict(res, http_status=400)
                self._atomic_write(td / "theme.json", json.dumps(theme, indent=2, ensure_ascii=False) + "\n")
                css_hash, _ = self._css_for_theme(theme)
                self._prune_cache()
            return {"ok": True, "theme": theme,
                    "asset": {"id": aid, "kind": kind, "meta": meta,
                              "url": "/theme-assets/%s/%s" % (tid, aid)},
                    "themes": self._user_list(), "css": "/theme-css/%s.css" % css_hash,
                    "warnings": res.get("warnings", []),
                    "note": "Uploaded %s '%s'." % ("font" if kind == "font" else "image", name.strip())}
        except Exception as e:
            self.log("theme upload error: %s: %s" % (type(e).__name__, e))
            return {"ok": False, "http_status": 400,
                    "errors": [_err("upload_error", "The file could not be uploaded.")]}

    def _read_pack_folder(self, folder):
        """Read a pack from a folder inside the themes folder only.

        The path must be relative, must not climb with '..', must not hold a
        symbolic link or junction, must resolve inside the themes folder, and
        every file must stay inside the same folder. Browser folder import uses
        the `files` map instead so a user can pick a folder on disk.
        """
        try:
            raw_path = str(folder)
        except Exception:
            return {"ok": False, "http_status": 400, "errors": [_err("bad_folder", "The folder path is not valid.")]}
        if "\\" in raw_path or raw_path.startswith("/") or re.match(r"^[A-Za-z]:", raw_path):
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_folder", "Folder import only accepts a relative folder path inside the themes folder. Pick the folder in the browser instead.")]}
        parts = [seg for seg in raw_path.replace("\\", "/").split("/") if seg != ""]
        if not parts or any(seg == ".." for seg in parts):
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_folder", "Folder path must not climb out of the themes folder.")]}
        try:
            base_res = self.base.resolve()
        except Exception:
            return {"ok": False, "http_status": 400, "errors": [_err("bad_folder", "The themes folder is not valid.")]}
        cur = base_res
        for seg in parts:
            cur = cur / seg
            try:
                if cur.is_symlink() or (hasattr(cur, "is_junction") and cur.is_junction()):
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("bad_pack", "A folder import cannot follow a symbolic link.")]}
            except Exception:
                return {"ok": False, "http_status": 400, "errors": [_err("bad_folder", "The folder path is not valid.")]}
        try:
            root = (base_res / Path(*parts)).resolve()
            root.relative_to(base_res)
        except Exception:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_folder", "That folder is outside the themes folder.")]}
        if root == base_res:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_folder", "Pick a pack folder inside the themes folder.")]}
        if not root.is_dir():
            return {"ok": False, "http_status": 400, "errors": [_err("bad_folder", "The theme folder was not found.")]}
        files = []
        try:
            for p in sorted(root.rglob("*")):
                if p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction()):
                    return {"ok": False, "http_status": 400, "errors": [_err("bad_pack", "A pack cannot hold symbolic links.")]}
                try:
                    rp = p.resolve()
                    rp.relative_to(root)
                except Exception:
                    return {"ok": False, "http_status": 400,
                            "errors": [_err("bad_folder", "A file in the pack is outside the pack folder.")]}
                q = p.parent
                while q != root and q != q.parent:
                    if q.is_symlink() or (hasattr(q, "is_junction") and q.is_junction()):
                        return {"ok": False, "http_status": 400, "errors": [_err("bad_pack", "A pack cannot hold symbolic links.")]}
                    q = q.parent
                if p.is_dir():
                    continue
                rel = rp.relative_to(root).as_posix()
                files.append((rel, p))
        except Exception:
            return {"ok": False, "http_status": 400, "errors": [_err("bad_folder", "The theme folder could not be read.")]}
        if len(files) > PACK_FILES_MAX:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("too_many_files", "A theme pack can hold at most %d files." % PACK_FILES_MAX)]}
        total = 0
        theme_text = None
        assets = {}
        for rel, p in files:
            if ".." in rel or "\\" in rel or rel.startswith("/"):
                return {"ok": False, "http_status": 400, "errors": [_err("bad_pack", "A pack path is not allowed: %s" % rel[:120])]}
            if rel not in ("theme.json",) and not ASSET_FILE_RE.match(rel):
                return {"ok": False, "http_status": 400,
                        "errors": [_err("bad_pack", "The folder holds a file that is not allowed: %s" % rel[:120])]}
            if rel == "theme.json" and theme_text is not None:
                return {"ok": False, "http_status": 400, "errors": [_err("two_themes", "The folder holds more than one theme.json.")]}
            try:
                size = p.stat().st_size
            except Exception:
                return {"ok": False, "http_status": 400, "errors": [_err("bad_pack", "A file in the folder could not be read.")]}
            total += size
            if total > PACK_UNCOMPRESSED_MAX:
                return {"ok": False, "http_status": 413, "errors": [_err("pack_too_large", "The theme pack is larger than 64 MB.")]}
            cap = MANIFEST_MAX if rel == "theme.json" else (FONT_MAX if rel.endswith(".woff2") else IMAGE_MAX)
            if size > cap:
                return {"ok": False, "http_status": 413, "errors": [_err("file_too_large", "A file in the pack is too large: %s" % rel[:120])]}
            try:
                raw = p.read_bytes()
            except Exception:
                return {"ok": False, "http_status": 400, "errors": [_err("bad_pack", "A file in the folder could not be read.")]}
            if rel == "theme.json":
                try:
                    theme_text = raw.decode("utf-8")
                except Exception:
                    return {"ok": False, "http_status": 400, "errors": [_err("bad_json", "theme.json must be UTF-8 JSON.")]}
            else:
                assets[rel] = raw
        if theme_text is None:
            return {"ok": False, "http_status": 400,
                    "errors": [_err("bad_pack", "The folder must hold theme.json at its top level.")]}
        return theme_text, assets

    # ----- CSS cache and assets -----
    def _prune_cache(self):
        """Delete cached CSS files that no theme references any more."""
        keep = set()
        ids = set(BUILTIN_IDS)
        try:
            ids |= {p.name for p in self.base.iterdir()
                    if p.is_dir() and p.name != "cache" and ID_RE.match(p.name)}
        except Exception:
            pass
        for tid in ids:
            theme, err = self._load(tid)
            if err or not theme:
                continue
            try:
                css = build_css(theme).encode("utf-8")
                keep.add(hashlib.sha256(css).hexdigest() + ".css")
            except Exception:
                pass
        try:
            for p in sorted(self.cache.iterdir()):
                if p.is_file() and re.match(r"^[0-9a-f]{64}\.css$", p.name) and p.name not in keep:
                    try:
                        p.unlink()
                    except Exception:
                        pass
        except Exception:
            pass

    def _css_for_theme(self, theme):
        css = build_css(theme).encode("utf-8")
        digest = hashlib.sha256(css).hexdigest()
        path = self.cache / (digest + ".css")
        with self._lock:
            ok = False
            try:
                ok = path.is_file() and path.read_bytes() == css
            except OSError:
                ok = False
            if not ok:
                self._atomic_write(path, css)
        return digest, css.decode("utf-8")

    def css_for(self, tid):
        try:
            theme, err = self._load(tid)
            if err:
                theme, err = self._load("system")
            if err:
                theme = builtin_theme("system")
                res = validate_theme(theme)
                theme = res.get("theme", theme)
            digest, css = self._css_for_theme(theme)
            return {"ok": True, "id": theme["id"], "hash": digest, "href": "/theme-css/%s.css" % digest,
                    "css": css, "theme": theme}
        except Exception as e:
            self.log("theme css error: %s: %s" % (type(e).__name__, e))
            theme = validate_theme(builtin_theme("system"))["theme"]
            digest, css = self._css_for_theme(theme)
            return {"ok": True, "id": "system", "hash": digest, "href": "/theme-css/%s.css" % digest,
                    "css": css, "theme": theme}

    # ----- editor preferences (pass 138b: Advanced section open or closed) -----
    def editor_prefs_file(self):
        return self.base / "editor-prefs.json"

    def get_editor_prefs(self):
        doc = self._read_json(self.editor_prefs_file())
        adv = bool(doc.get("advanced_open")) if isinstance(doc, dict) else False
        return {"ok": True, "advanced_open": adv}

    def save_editor_prefs(self, body):
        if not isinstance(body, dict):
            return {"ok": False, "error": "request body must be a JSON object.", "http_status": 400}
        raw = body.get("advanced_open")
        if not isinstance(raw, bool):
            return {"ok": False, "error": "advanced_open must be true or false.", "http_status": 400}
        with self._lock:
            self._atomic_write(self.editor_prefs_file(),
                               json.dumps({"advanced_open": raw}, indent=2) + "\n")
        return {"ok": True, "advanced_open": raw}

    def active_css(self):
        tid = self.get_active()
        info = self.css_for(tid)
        if info["id"] != tid:
            info = self.css_for("system")
        return info

    def read_css_cache(self, name):
        m = re.match(r"^([0-9a-f]{64})\.css$", str(name))
        if not m:
            return None
        p = (self.cache / name).resolve()
        try:
            p.relative_to(self.cache.resolve())
        except Exception:
            return None
        if not p.is_file():
            return None
        try:
            return p.read_bytes()
        except Exception:
            return None

    def asset_file(self, tid, aid):
        theme, err = self._load(tid)
        if err or not isinstance(aid, str) or not ID_RE.match(aid):
            return None, None
        meta = theme.get("assets", {}).get(aid)
        if not meta:
            return None, None
        td = self.theme_dir(tid)
        p = (td / meta["file"]).resolve()
        try:
            p.relative_to((td / "assets").resolve())
        except Exception:
            return None, None
        if not p.is_file():
            return None, None
        return p, meta["media_type"]

    def _quota_used(self, exclude=None):
        total = 0
        try:
            for p in self.base.rglob("*"):
                if not p.is_file():
                    continue
                if exclude and (self.base / exclude) in p.parents:
                    continue
                try:
                    rel = p.relative_to(self.base)
                except Exception:
                    continue
                if rel.parts and rel.parts[0] == "cache":
                    continue
                try:
                    total += p.stat().st_size
                except Exception:
                    pass
        except Exception:
            pass
        return total

    # ----- HTML head link helper -----
    def head_link(self):
        try:
            info = self.active_css()
            return {'href': info["href"], 'id': info["id"], 'hash': info["hash"],
                    'mode': self.get_active_mode()}
        except Exception:
            try:
                info = self.css_for("system")
                return {'href': info["href"], 'id': "system", 'hash': info["hash"], 'mode': "system"}
            except Exception:
                return None
