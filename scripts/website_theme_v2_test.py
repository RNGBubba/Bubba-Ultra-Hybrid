#!/usr/bin/env python3
"""Pass 132a theme engine v2 test (light; no GPU, no model load).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder. Temp files live under tmp/ and are removed at the end.

Checks:
  - schema version 2 with 80 named roles, labels and groups; no duplicate role;
  - all six built-in themes stored as theme.json and round-trip through the schema
    in both modes; built-in rendered variables equal the existing styles.css values;
  - hostile inputs get typed 4xx results (unknown keys, script in a value, path
    climb, SVG, oversized asset, zip with two themes, zip that climbs out);
  - contrast failure names the failing pair in plain words; state contrast warns
    only and does not block saving;
  - per-page override and all-pages fallback in CSS and read?page=;
  - active theme CSS is linked in the head before </head> and served same-origin
    as text/css with the strict CSP on every page;
  - duplicate built-in, reset one role from its built-in, delete removes assets,
    built-ins cannot be deleted;
  - export then import (zip and folder) gives an identical theme;
  - a corrupt theme.json does not crash the server or the active page;
  - routes return typed 4xx for bad input, never 500.

Writes logs/pass132a-website-theme-v2-test.txt and .json.
"""
import base64
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import socket
import sys
import threading
import time
import traceback
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import theme_store as ts  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass132a-website-theme-v2-test.txt"
OUT_JSON = LOGS / "pass132a-website-theme-v2-test.json"
TEST_DIR = bp.TEMP / f"_website_theme_v2_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=")
WOFF2_MIN = b"wOF2" + b"\x00" * 60
SVG_BYTES = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("could not pick a free test port")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = {}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        res_headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data
        return resp.status, parsed, res_headers

    def post(self, path, body=None, timeout=60):
        st, data, _h = self.req("POST", path, body if body is not None else {}, timeout=timeout)
        return st, data


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False, default=str)[:900]}", flush=True)


def base_theme(tid="packtest", name="Pack Test"):
    t = json.loads(json.dumps(ts.builtin_theme("light")))
    t["id"] = tid
    t["name"] = name
    t["builtin"] = False
    t["basedOn"] = "light"
    return t


def asset_meta(aid, kind, data, ext=None):
    if ext is None:
        ext = "woff2" if kind == "font" else "png"
    return {"file": f"assets/{aid}.{ext}", "kind": kind,
            "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
            "media_type": ts.MEDIA_TYPES[ext]}


def make_zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries:
            zf.writestr(name, data)
    return buf.getvalue()


def b64(data):
    return base64.b64encode(data).decode("ascii")


def css_vars_from_block(text):
    return {m.group(1): m.group(2).strip()
            for m in re.finditer(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", text)}


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = None
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 132a theme engine v2 test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)

        # ---------- schema and built-ins ----------
        schema = ts.schema_public()
        names = [r["name"] for r in schema["roles"]]
        ck(checks, "schema_version_2_and_80_roles",
           schema["version"] == 2 and schema["role_count"] == 80 and len(names) == 80
           and len(set(names)) == 80 and len(schema["groups"]) >= 8,
           {"version": schema["version"], "count": len(names)})
        ck(checks, "every_role_has_plain_label_and_group",
           all(r["label"].strip() and r["group"].strip() and not re.search(r"[<>;{}]", r["label"])
               for r in schema["roles"]))
        must_roles = ("bg.canvas", "bg.surface", "text.primary", "text.muted", "accent.base",
                      "border.focus", "success", "dangerBg", "code.bg", "chart.1", "chart.8",
                      "font.ui", "size.base", "radius.md", "space.6", "z.modal",
                      "image.scrim", "image.wallpaperAsset", "image.position")
        ck(checks, "research_roles_present", all(r in names for r in must_roles),
           {"missing": [r for r in must_roles if r not in names]})
        ck(checks, "six_builtins_present", len(ts.BUILTIN_IDS) == 6
           and ts.BUILTIN_IDS == ("system", "light", "dark", "sepia", "midnight", "contrast"))

        store = ts.ThemeStore(TEST_DATA, log=log)
        roundtrip = {}
        builtin_ok = True
        for bid in ts.BUILTIN_IDS:
            rd = store.read(bid)
            theme = rd.get("theme") or {}
            again = ts.validate_theme(theme)
            text = json.dumps(theme, sort_keys=True)
            from_file = json.loads((TEST_DATA / "themes" / bid / "theme.json").read_text(encoding="utf-8"))
            ok = (rd.get("ok") and again.get("ok") and len(theme.get("modes", {}).get("light", {})) == 80
                  and len(theme.get("modes", {}).get("dark", {})) == 80
                  and json.dumps(again.get("theme"), sort_keys=True) == text
                  and json.dumps(from_file, sort_keys=True) == text)
            roundtrip[bid] = {"ok": bool(ok), "stored": bool(ok)}
            builtin_ok = builtin_ok and ok
        ck(checks, "schema_round_trip_all_six_builtins", builtin_ok, roundtrip)

        # Built-in values equal existing styles.css values for the mapped variables.
        css_text = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        def block(marker):
            i = css_text.find(marker)
            j = css_text.find("}", i)
            return css_text[i:j + 1]
        old_light = css_vars_from_block(block(":root {"))
        old_dark = css_vars_from_block(block(':root[data-theme="dark"]'))
        sys_theme = store.read("system")["theme"]
        sys_css = ts.build_css(sys_theme)
        m_light = re.search(r":root \{\n(.*?)\n\}", sys_css, re.S)
        m_dark = re.search(r':root\[data-theme="dark"\] \{\n(.*?)\n\}', sys_css, re.S)
        new_light = css_vars_from_block(m_light.group(1)) if m_light else {}
        new_dark = css_vars_from_block(m_dark.group(1)) if m_dark else {}
        mapped = ["--paper", "--sheet", "--paper-2", "--sheet-2", "--topbar-bg", "--field",
                  "--field-hover", "--tab-bg", "--backdrop", "--ink", "--ink-soft", "--muted",
                  "--pine", "--on-ink", "--vermilion", "--vermilion-deep", "--accent-soft",
                  "--on-accent", "--line", "--line-strong", "--lamp", "--chip-ok-bg",
                  "--mustard", "--chip-warn-bg", "--danger", "--danger-soft", "--cm-bg",
                  "--cm-fg", "--diff-add-bg", "--diff-add-text", "--diff-del-bg",
                  "--diff-del-text", "--cm-gutter-bg", "--theme-radius", "--theme-border",
                  "--sans", "--mono"]
        mismatch_l = {v: [old_light.get(v), new_light.get(v)] for v in mapped if old_light.get(v) != new_light.get(v)}
        mismatch_d = {v: [old_dark.get(v, old_light.get(v)), new_dark.get(v)] for v in mapped
                      if old_dark.get(v, old_light.get(v)) != new_dark.get(v)}
        ck(checks, "builtin_render_same_values_both_modes",
           not mismatch_l and not mismatch_d, {"light": mismatch_l, "dark": mismatch_d})

        # ---------- start real service on temp port ----------
        port = pick_port()
        web_cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log",
                                 request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json",
                                 children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}")

        st_l, listed, _h = c.req("GET", "/api/themes")
        ck(checks, "list_route_lists_builtins_and_schema",
           st_l == 200 and listed.get("ok") and listed.get("builtins") == list(ts.BUILTIN_IDS)
           and listed.get("schema", {}).get("role_count") == 80
           and listed.get("active") == "system" and len(listed.get("builtin_themes", [])) == 6,
           {"status": st_l, "keys": sorted(listed.keys()) if isinstance(listed, dict) else listed})

        st_r, rd_l, _h = c.req("GET", "/api/themes/read?id=light")
        ck(checks, "read_route_returns_schema_theme",
           st_r == 200 and rd_l.get("ok") and rd_l["theme"]["version"] == 2
           and len(rd_l["theme"]["modes"]["dark"]) == 80)

        # ---------- hostile packs ----------
        hostile = {}
        # unknown key
        t = base_theme("h1", "H1"); t["css"] = "body{display:none}"
        st_v, r_v = c.post("/api/themes/validate", {"theme": t})
        hostile["unknown_key"] = st_v == 400 and r_v.get("ok") is False and any(e["code"] == "unknown_key" for e in r_v.get("errors", []))
        # script in a value
        t = base_theme("h2", "<script>alert(1)</script>")
        st_v, r_v = c.post("/api/themes/validate", {"theme": t})
        hostile["script_in_name"] = st_v == 400 and r_v.get("ok") is False
        t = base_theme("h3", "H3"); t["modes"]["light"]["text.primary"] = "red; } body { background: url(javascript:alert(1))"
        st_v, r_v = c.post("/api/themes/validate", {"theme": t})
        hostile["script_in_role"] = st_v == 400 and r_v.get("ok") is False and any(e.get("role") == "text.primary" for e in r_v.get("errors", []))
        # path climbing out
        t = base_theme("h4", "H4")
        t["assets"] = {"a1": {"file": "assets/../evil.png", "kind": "image",
                              "sha256": hashlib.sha256(PNG_1X1).hexdigest(), "size": len(PNG_1X1),
                              "media_type": "image/png"}}
        st_v, r_v = c.post("/api/themes/validate", {"theme": t})
        hostile["asset_path_climb"] = st_v == 400 and any(e["code"] == "bad_asset_path" for e in r_v.get("errors", []))
        # SVG asset refused
        t = base_theme("h5", "H5")
        t["assets"] = {"s1": {"file": "assets/s1.svg", "kind": "image",
                              "sha256": hashlib.sha256(SVG_BYTES).hexdigest(), "size": len(SVG_BYTES),
                              "media_type": "image/svg+xml"}}
        st_v, r_v = c.post("/api/themes/validate", {"theme": t})
        hostile["svg_refused"] = st_v == 400 and any(e["code"] in ("svg_refused", "bad_asset_type", "bad_asset_path") for e in r_v.get("errors", []))
        # oversized asset declared
        t = base_theme("h6", "H6")
        t["assets"] = {"big": {"file": "assets/big.png", "kind": "image",
                               "sha256": hashlib.sha256(PNG_1X1).hexdigest(),
                               "size": ts.IMAGE_MAX + 1, "media_type": "image/png"}}
        st_v, r_v = c.post("/api/themes/validate", {"theme": t})
        hostile["oversized_asset"] = st_v == 400 and any(e["code"] == "asset_too_large" for e in r_v.get("errors", []))
        # zip with two themes
        good = base_theme("zipok", "Zip Ok")
        good_text = json.dumps(good)
        z_two = make_zip([("theme.json", good_text), ("other/theme.json", good_text)])
        st_i, r_i = c.post("/api/themes/import", {"zip_b64": b64(z_two)})
        hostile["zip_two_themes"] = st_i == 400 and r_i.get("ok") is False and isinstance(r_i.get("errors"), list)
        # zip that climbs out
        z_slip = make_zip([("theme.json", good_text), ("../evil.txt", "x")])
        st_i2, r_i2 = c.post("/api/themes/import", {"zip_b64": b64(z_slip)})
        hostile["zip_climb"] = st_i2 == 400 and any(e["code"] in ("zip_slip", "bad_zip_entry") for e in r_i2.get("errors", []))
        # zip with SVG asset entry
        z_svg = make_zip([("theme.json", good_text), ("assets/s1.svg", SVG_BYTES)])
        st_i3, r_i3 = c.post("/api/themes/import", {"zip_b64": b64(z_svg)})
        hostile["zip_svg_entry"] = st_i3 == 400 and r_i3.get("ok") is False
        # zip with oversized compressed file
        big_raw = b"wOF2" + b"\x00" * (ts.FONT_MAX + 10)
        z_big = make_zip([("theme.json", good_text), ("assets/big.woff2", big_raw)])
        st_i4, r_i4 = c.post("/api/themes/import", {"zip_b64": b64(z_big)})
        hostile["zip_oversized_file"] = st_i4 == 413 and any(e["code"] in ("file_too_large", "bad_pack", "file_too_large") for e in r_i4.get("errors", []))
        # bad base64 and folder traversal
        st_i5, r_i5 = c.post("/api/themes/import", {"zip_b64": "not base64!!"})
        hostile["bad_zip_b64"] = st_i5 == 400 and r_i5.get("ok") is False
        st_s, r_s = c.post("/api/themes/save", {"theme": good})
        ck(checks, "hostile_inputs_typed_4xx", all(hostile.values()) and st_s == 200,
           {"hostile": hostile, "save": st_s})

        # ---------- contrast failure names the pair; state warns only ----------
        bad = base_theme("badcontrast", "Bad Contrast")
        bad["modes"]["light"]["text.primary"] = "#e8e2d2"
        st_b, r_b = c.post("/api/themes/save", {"theme": bad})
        err0 = (r_b.get("errors") or [{}])[0]
        msg = err0.get("message", "")
        ck(checks, "contrast_failure_names_pair_and_blocks",
           st_b == 400 and r_b.get("ok") is False and err0.get("code") == "contrast"
           and err0.get("role") == "text.primary" and err0.get("on") == "bg.canvas"
           and err0.get("required") == 4.5 and "Main text" in msg and "Page background" in msg
           and "#e8e2d2" in msg and "#f2ecdb" in msg and "needs 4.5:1" in msg
           and not (TEST_DATA / "themes" / "badcontrast").exists(),
           {"status": st_b, "error": err0})
        warn = base_theme("warnstate", "Warn State")
        warn["modes"]["light"]["warning"] = "#d8c9a0"
        st_w, r_w = c.post("/api/themes/save", {"theme": warn})
        w0 = (r_w.get("warnings") or [{}])[0]
        ck(checks, "state_contrast_warns_only",
           st_w == 200 and r_w.get("ok") and w0.get("code") == "contrast"
           and w0.get("role") == "warning" and "Warning colour" in w0.get("message", ""),
           {"status": st_w, "warnings": r_w.get("warnings"), "errors": r_w.get("errors")})
        c.post("/api/themes/delete", {"id": "warnstate"})

        # ---------- per-page override and fallback ----------
        pt = base_theme("pagetest", "Page Test")
        pt["assets"] = {"wall": asset_meta("wall", "image", PNG_1X1)}
        pt["modes"]["light"]["image.logoAsset"] = "wall"
        pt["pages"] = {"chat": {"light": {"bg.canvas": "#101010", "text.primary": "#f0f0f0"},
                                "dark": {"bg.canvas": "#202020", "text.primary": "#f0f0f0"},
                                "wallpaper": "wall"}}
        st_p, r_p = c.post("/api/themes/save", {"theme": pt})
        # saved without storing the asset bytes -> must be rejected typed (missing asset), so import via pack
        ck(checks, "save_missing_asset_is_typed_4xx",
           st_p == 400 and r_p.get("ok") is False and any(e["code"] == "missing_asset" for e in r_p.get("errors", [])),
           {"status": st_p, "errors": r_p.get("errors")})
        z_pt = make_zip([("theme.json", json.dumps(pt)), ("assets/wall.png", PNG_1X1)])
        st_pt, r_pt = c.post("/api/themes/import", {"zip_b64": b64(z_pt)})
        css_r = store.css_for("pagetest")
        css_p = css_r.get("css", "")
        page_block = re.search(r':root\[data-page="chat"\]:not\(\[data-theme="dark"\]\) \{\n(.*?)\n\}', css_p, re.S)
        base_block = re.search(r":root \{\n(.*?)\n\}", css_p, re.S)
        ck(checks, "per_page_override_and_fallback_in_css",
           st_pt == 200 and r_pt.get("ok")
           and page_block and "--paper: #101010;" in page_block.group(1)
           and base_block and "--paper: #f2ecdb;" in base_block.group(1)
           and ':root[data-theme="dark"][data-page="chat"]' in css_p
           and ':root[data-page="chat"]:not([data-theme="dark"])' in css_p
           and '--paper:' in css_p and 'var(--bg-canvas)' not in css_p
           and 'background-color: var(--paper)' in css_p
           and 'background-image: url("/theme-assets/pagetest/wall")' in css_p
           and "background-attachment: scroll" in css_p,
           {"status": st_pt, "errors": r_pt.get("errors")})
        st_rp, rp, _h_rp = c.req("GET", "/api/themes/read?id=pagetest&page=chat")
        ck(checks, "read_page_returns_override_with_base_fallback",
           st_rp == 200 and rp.get("modes", {}).get("light", {}).get("bg.canvas") == "#101010"
           and rp.get("modes", {}).get("light", {}).get("bg.surface") == "#fbf7ea"
           and rp.get("modes", {}).get("dark", {}).get("bg.canvas") == "#202020",
           {"status": st_rp, "modes": rp.get("modes", {}).get("light", {}) if isinstance(rp, dict) else None})
        bad_page = base_theme("badpage", "Bad Page")
        bad_page["pages"] = {"nowhere": {"light": {"bg.canvas": "#ffffff"}}}
        st_bp, r_bp = c.post("/api/themes/validate", {"theme": bad_page})
        bad_role = base_theme("badrole", "Bad Role")
        bad_role["modes"]["light"]["no.such.role"] = "#ffffff"
        st_br, r_br = c.post("/api/themes/validate", {"theme": bad_role})
        ck(checks, "unknown_page_and_role_rejected",
           st_bp == 400 and any(e["code"] == "unknown_page" for e in r_bp.get("errors", []))
           and st_br == 400 and any(e["code"] == "unknown_role" for e in r_br.get("errors", [])))

        # ---------- active theme in the head of every page ----------
        st_h0, html0, hh0 = c.req("GET", "/")
        html0 = html0.decode("utf-8") if isinstance(html0, bytes) else html0
        head0 = html0.split("</head>", 1)[0] if isinstance(html0, str) else ""
        m0 = re.search(r'<link rel="stylesheet" href="(/theme-css/[0-9a-f]{64}\.css)" data-theme-active="([a-z0-9-]+)"', head0)
        st_act, act_r = c.post("/api/themes/active", {"id": "pagetest"})
        st_h1, html1, hh1 = c.req("GET", "/")
        html1 = html1.decode("utf-8") if isinstance(html1, bytes) else html1
        st_h2, html2, hh2 = c.req("GET", "/index.html")
        html2 = html2.decode("utf-8") if isinstance(html2, bytes) else html2
        head1 = html1.split("</head>", 1)[0] if isinstance(html1, str) else ""
        head2 = html2.split("</head>", 1)[0] if isinstance(html2, str) else ""
        m1 = re.search(r'<link rel="stylesheet" href="(/theme-css/[0-9a-f]{64}\.css)" data-theme-active="([a-z0-9-]+)"', head1)
        m2 = re.search(r'<link rel="stylesheet" href="(/theme-css/[0-9a-f]{64}\.css)" data-theme-active="([a-z0-9-]+)"', head2)
        ck(checks, "active_theme_linked_in_head_every_page",
           st_h0 == 200 and m0 and m0.group(2) == "system"
           and st_act == 200 and act_r.get("ok")
           and m1 and m1.group(2) == "pagetest" and m2 and m2.group(2) == "pagetest"
           and head1.find("styles.css") < head1.find("/theme-css/")
           and '"stylesheet"' in head1 and html1.find("</head>") > html1.find("/theme-css/")
           and html1.find("<body") > html1.find("/theme-css/"),
           {"system": m0.group(0) if m0 else None, "active": m1.group(0) if m1 else None})
        css_href = m1.group(1) if m1 else "/theme-css/none.css"
        st_css, css_body, css_h = c.req("GET", css_href)
        ck(checks, "theme_css_same_origin_hash_cache_and_csp",
           st_css == 200 and isinstance(css_body, bytes) and b":root {" in css_body
           and css_h.get("content-type", "").startswith("text/css")
           and css_h.get("content-security-policy") == CSP_EXPECTED
           and css_h.get("x-content-type-options") == "nosniff"
           and css_href.endswith(act_r.get("css", "x")),
           {"status": st_css, "type": css_h.get("content-type"), "href": css_href})
        st_a, a_body, a_h = c.req("GET", "/theme-assets/pagetest/wall")
        ck(checks, "theme_asset_served_with_fixed_type",
           st_a == 200 and a_body == PNG_1X1 and a_h.get("content-type") == "image/png"
           and a_h.get("x-content-type-options") == "nosniff"
           and a_h.get("content-security-policy") == CSP_EXPECTED,
           {"status": st_a, "type": a_h.get("content-type")})
        st_badasset, _, _ = c.req("GET", "/theme-assets/system/../../x")
        ck(checks, "bad_asset_route_is_4xx", 400 <= st_badasset < 500)

        # ---------- duplicate built-in, reset one role, export/import, delete ----------
        st_dup, dup = c.post("/api/themes/duplicate", {"id": "sepia", "name": "My Sepia"})
        dup_theme = dup.get("theme") or {}
        dup_id = dup_theme.get("id")
        ck(checks, "duplicate_builtin_creates_user_theme",
           st_dup == 200 and dup.get("ok") and dup_id and dup_id not in ts.BUILTIN_IDS
           and dup_theme.get("builtin") is False and dup_theme.get("basedOn") == "sepia"
           and (TEST_DATA / "themes" / dup_id / "theme.json").is_file(), {"status": st_dup, "id": dup_id})
        edited = json.loads(json.dumps(dup_theme))
        edited["id"] = dup_id
        edited["modes"]["light"]["text.primary"] = "#112233"
        edited["modes"]["dark"]["text.primary"] = "#f0f0f0"
        edited["modes"]["light"]["text.secondary"] = "#445566"
        st_ed, r_ed = c.post("/api/themes/save", {"id": dup_id, "theme": edited})
        st_reset, r_reset = c.post("/api/themes/reset-role", {"id": dup_id, "role": "text.primary", "mode": "both"})
        rt = r_reset.get("theme") or {}
        sep = ts.builtin_theme("sepia")
        ck(checks, "reset_one_role_from_builtin",
           st_ed == 200 and st_reset == 200 and r_reset.get("ok")
           and edited["modes"]["light"]["text.primary"] != sep["modes"]["light"]["text.primary"]
           and rt["modes"]["light"]["text.primary"] == sep["modes"]["light"]["text.primary"]
           and rt["modes"]["dark"]["text.primary"] == sep["modes"]["dark"]["text.primary"]
           and rt["modes"]["light"]["text.secondary"] == "#445566"
           and r_reset.get("from") == "sepia", {"status": st_reset, "theme": rt})

        # export then import zip gives identical theme
        st_ex, ex = c.post("/api/themes/export", {"id": dup_id})
        exported_theme = r_reset.get("theme") or dup_theme
        st_del1, del1 = c.post("/api/themes/delete", {"id": dup_id})
        folder_gone = not (TEST_DATA / "themes" / dup_id).exists()
        st_imp, imp = c.post("/api/themes/import", {"zip_b64": ex.get("zip_b64", "")})
        imp_theme = imp.get("theme") or {}
        ck(checks, "export_then_import_zip_identical",
           st_ex == 200 and ex.get("ok") and st_del1 == 200 and folder_gone
           and st_imp == 200 and imp.get("ok")
           and json.dumps(imp_theme.get("modes"), sort_keys=True) == json.dumps(exported_theme.get("modes"), sort_keys=True)
           and imp_theme.get("name") == exported_theme.get("name")
           and imp_theme.get("id") == dup_id and imp_theme.get("builtin") is False,
           {"export": st_ex, "delete": st_del1, "import": st_imp, "import_error": imp.get("errors")})
        # folder import: only a relative folder inside the themes folder is allowed
        pack_dir = TEST_DATA / "themes" / ".importsrc" / "pack"
        (pack_dir / "assets").mkdir(parents=True, exist_ok=True)
        (pack_dir / "theme.json").write_text(json.dumps(exported_theme), encoding="utf-8")
        st_del2, _ = c.post("/api/themes/delete", {"id": dup_id})
        st_impf, impf = c.post("/api/themes/import", {"folder": ".importsrc/pack"})
        ck(checks, "import_from_folder_validates_same",
           st_del2 == 200 and st_impf == 200 and impf.get("ok")
           and impf.get("theme", {}).get("id") == dup_id
           and impf["theme"]["modes"] == exported_theme["modes"],
           {"status": st_impf, "errors": impf.get("errors")})

        # ---------- Pass 132c blocker: folder import cannot read outside themes ----------
        outside_dir = TEST_DIR / "outside_pack"
        (outside_dir / "assets").mkdir(parents=True, exist_ok=True)
        outside_theme = base_theme("outsidepack", "Outside Pack")
        (outside_dir / "theme.json").write_text(json.dumps(outside_theme), encoding="utf-8")
        escape = {}
        st_ea, r_ea = c.post("/api/themes/import", {"folder": str(outside_dir)})
        escape["absolute"] = {"status": st_ea, "ok": r_ea.get("ok") if isinstance(r_ea, dict) else None,
                             "code": ((r_ea.get("errors") or [{}])[0].get("code") if isinstance(r_ea, dict) else None)}
        st_ed, r_ed = c.post("/api/themes/import", {"folder": "../outside_pack"})
        escape["dotdot"] = {"status": st_ed, "ok": r_ed.get("ok") if isinstance(r_ed, dict) else None}
        st_ed2, r_ed2 = c.post("/api/themes/import", {"folder": ".importsrc/../../outside_pack"})
        escape["inner_dotdot"] = {"status": st_ed2, "ok": r_ed2.get("ok") if isinstance(r_ed2, dict) else None}
        st_eb, r_eb = c.post("/api/themes/import", {"folder": str(TEST_DATA / "themes" / ".importsrc" / "pack")})
        escape["absolute_inside"] = {"status": st_eb, "ok": r_eb.get("ok") if isinstance(r_eb, dict) else None}
        # symlink / junction that points outside the themes folder
        link_dir = TEST_DATA / "themes" / ".linkpack"
        junction_made = False
        try:
            if os.name == "nt":
                rr = __import__("subprocess").run(
                    ["cmd", "/c", "mklink", "/J", str(link_dir), str(outside_dir)],
                    capture_output=True, text=True, timeout=20)
                junction_made = rr.returncode == 0 and link_dir.exists()
            else:
                os.symlink(str(outside_dir), str(link_dir), target_is_directory=True)
                junction_made = True
        except Exception:
            junction_made = False
        if junction_made:
            st_es, r_es = c.post("/api/themes/import", {"folder": ".linkpack"})
            escape["symlink_folder"] = {"status": st_es, "ok": r_es.get("ok") if isinstance(r_es, dict) else None,
                                       "code": ((r_es.get("errors") or [{}])[0].get("code") if isinstance(r_es, dict) else None)}
            try:
                os.rmdir(str(link_dir))
            except Exception:
                pass
        # symlink / junction inside a pack folder
        sympack = TEST_DATA / "themes" / ".sympack"
        (sympack / "assets").mkdir(parents=True, exist_ok=True)
        (sympack / "theme.json").write_text(json.dumps(base_theme("sympack", "Sym Pack")), encoding="utf-8")
        inner_link = sympack / "assets" / "linked"
        inner_made = False
        try:
            if os.name == "nt":
                rr2 = __import__("subprocess").run(
                    ["cmd", "/c", "mklink", "/J", str(inner_link), str(outside_dir)],
                    capture_output=True, text=True, timeout=20)
                inner_made = rr2.returncode == 0 and inner_link.exists()
            else:
                os.symlink(str(outside_dir), str(inner_link), target_is_directory=True)
                inner_made = True
        except Exception:
            inner_made = False
        if inner_made:
            st_ei, r_ei = c.post("/api/themes/import", {"folder": ".sympack"})
            escape["symlink_inside"] = {"status": st_ei, "ok": r_ei.get("ok") if isinstance(r_ei, dict) else None,
                                       "code": ((r_ei.get("errors") or [{}])[0].get("code") if isinstance(r_ei, dict) else None)}
            try:
                os.rmdir(str(inner_link))
            except Exception:
                pass
        ck(checks, "folder_import_refuses_escape_and_symlinks",
           escape.get("absolute", {}).get("status") == 400
           and escape.get("dotdot", {}).get("status") == 400
           and escape.get("inner_dotdot", {}).get("status") == 400
           and escape.get("absolute_inside", {}).get("status") == 400
           and junction_made and inner_made
           and escape.get("symlink_folder", {}).get("status") == 400
           and escape.get("symlink_inside", {}).get("status") == 400
           and (TEST_DATA / "themes" / "outsidepack").exists() is False
           and not (TEST_DATA / "themes" / "sympack").exists(),
           {"escape": escape, "junction_made": junction_made, "inner_made": inner_made})

        # delete removes assets
        asset_theme = base_theme("withasset", "With Asset")
        asset_theme["assets"] = {"logo": asset_meta("logo", "image", PNG_1X1),
                                 "font": asset_meta("font", "font", WOFF2_MIN)}
        asset_theme["modes"]["light"]["image.logoAsset"] = "logo"
        asset_theme["modes"]["dark"]["image.logoAsset"] = "logo"
        asset_theme["modes"]["light"]["font.ui"] = "font"
        asset_theme["modes"]["dark"]["font.ui"] = "font"
        z_as = make_zip([("theme.json", json.dumps(asset_theme)),
                         ("assets/logo.png", PNG_1X1), ("assets/font.woff2", WOFF2_MIN)])
        st_ias, r_ias = c.post("/api/themes/import", {"zip_b64": b64(z_as)})
        asset_dir = TEST_DATA / "themes" / "withasset" / "assets"
        css_has_font = "@font-face" in store.css_for("withasset").get("css", "")
        asset_before = asset_dir.is_dir() and (asset_dir / "logo.png").is_file()
        st_da, r_da = c.post("/api/themes/delete", {"id": "withasset"})
        ck(checks, "delete_removes_assets_and_folder",
           st_ias == 200 and r_ias.get("ok") and asset_before and css_has_font
           and st_da == 200 and not (TEST_DATA / "themes" / "withasset").exists()
           and not asset_dir.exists(), {"import": st_ias, "delete": st_da, "errors": r_ias.get("errors")})
        st_db, r_db = c.post("/api/themes/delete", {"id": "dark"})
        ck(checks, "builtin_cannot_be_deleted",
           st_db == 400 and r_db.get("ok") is False and (TEST_DATA / "themes" / "dark" / "theme.json").is_file())
        st_ow, r_ow = c.post("/api/themes/save", {"id": "light", "theme": base_theme("light", "Hijack")})
        ck(checks, "builtin_cannot_be_overwritten",
           st_ow == 400 and r_ow.get("ok") is False
           and json.loads((TEST_DATA / "themes" / "light" / "theme.json").read_text(encoding="utf-8"))["builtin"] is True)

        # ---------- bad input routes typed 4xx ----------
        st1, r1, _ = c.req("GET", "/api/themes/read?id=Bad_ID")
        st2, r2, _ = c.req("GET", "/api/themes/read?id=nosuchtheme")
        st3, r3 = c.post("/api/themes/save", {"theme": "{not json"})
        st4, r4 = c.post("/api/themes/save", {"theme": base_theme("x", "X")})
        st5, r5 = c.post("/api/themes/duplicate", {"id": "../x"})
        st6, r6 = c.post("/api/themes/active", {"id": "nosuch"})
        st7, r7 = c.post("/api/themes/reset-role", {"id": "dark", "role": "bg.canvas"})
        st8, r8 = c.post("/api/themes/delete", {"id": "nosuchtheme"})
        bad_routes = {"id_bad": st1, "not_found": st2, "bad_json": st3, "dup_ok": st4,
                      "dup_bad": st5, "active_missing": st6, "reset_builtin": st7, "delete_missing": st8}
        ck(checks, "bad_routes_typed_4xx_never_500",
           st1 == 400 and st2 == 404 and st3 == 400 and st4 == 200 and st5 == 400
           and st6 == 404 and st7 == 400 and st8 == 404
           and all(isinstance(x, dict) and x.get("ok") is False for x in (r1, r2, r3, r5, r6, r7, r8)),
           bad_routes)

        # ---------- corrupt theme.json does not crash the server ----------
        corrupt_dir = TEST_DATA / "themes" / "brokentheme"
        (corrupt_dir / "assets").mkdir(parents=True, exist_ok=True)
        (corrupt_dir / "theme.json").write_text("{ this is not json", encoding="utf-8")
        st_cl, cl, _ = c.req("GET", "/api/themes")
        st_cr, cr, _ = c.req("GET", "/api/themes/read?id=brokentheme")
        st_ch, ch, _ = c.req("GET", "/")
        # make the broken theme active, then check page and CSS still work from the built-in fallback
        (TEST_DATA / "themes" / "active.json").write_text(json.dumps({"id": "brokentheme"}), encoding="utf-8")
        st_ch2, ch2, _ = c.req("GET", "/")
        ch2 = ch2.decode("utf-8") if isinstance(ch2, bytes) else ch2
        headch = ch2.split("</head>", 1)[0] if isinstance(ch2, str) else ""
        st_ca, ca, _ = c.req("GET", "/api/themes/active")
        ck(checks, "corrupt_theme_json_does_not_crash_server",
           st_cl == 200 and any(b.get("id") == "brokentheme" for b in cl.get("broken", []))
           and st_cr == 400 and cr.get("ok") is False
           and st_ch == 200 and st_ch2 == 200 and st_ca == 200
           and "data-theme-active=\"system\"" in headch,
           {"list": st_cl, "read": st_cr, "head": st_ch2})
        # restore active
        c.post("/api/themes/active", {"id": "system"})

        # ---------- CSS builder rules present ----------
        sys_css2 = store.css_for("system")["css"]
        ck(checks, "css_builder_emits_light_dark_and_root_scheme",
           ":root {" in sys_css2 and ':root[data-theme="dark"]' in sys_css2
           and "color-scheme: light;" in sys_css2 and "color-scheme: dark;" in sys_css2
           and "--paper:" in sys_css2 and "--z-modal: 300;" in sys_css2
           and ":focus-visible { outline-color: var(--focus-ring); }" in sys_css2)

        # ---------- Pass 132b: schema fields for the editor ----------
        sch = ts.schema_public()
        ck(checks, "schema_exposes_editor_fields",
           all(r.get("css") == ts.ROLES[r["name"]]["css"] for r in sch["roles"])
           and sch.get("page_roles") == list(ts.PAGE_OVERRIDE_ROLES)
           and all(r.get("choices") == ["sans", "serif", "mono"] for r in sch["roles"] if r["type"] == "font")
           and isinstance(sch.get("image_targets"), dict) and len(sch["image_targets"]) == 4
           and isinstance(sch.get("font_stacks"), dict) and isinstance(sch.get("shadow_values"), dict),
           {"roles_without_css": [r["name"] for r in sch["roles"] if not r.get("css")]})

        # ---------- Pass 132b: browser asset upload route ----------
        up_theme = base_theme("uploadtest", "Upload Test")
        st_us, r_us = c.post("/api/themes/save", {"theme": up_theme})
        st_f, r_f = c.post("/api/themes/upload-asset", {
            "id": "uploadtest", "kind": "font", "name": "My Font.woff2",
            "data_b64": b64(WOFF2_MIN + b"font-bytes")})
        st_g, r_g = c.post("/api/themes/upload-asset", {
            "id": "uploadtest", "kind": "image", "name": "bg.png", "data_b64": b64(PNG_1X1)})
        fa = (r_f.get("asset") or {})
        ga = (r_g.get("asset") or {})
        up_dir = TEST_DATA / "themes" / "uploadtest" / "assets"
        ck(checks, "upload_asset_font_and_image_ok",
           st_us == 200 and st_f == 200 and r_f.get("ok") and st_g == 200 and r_g.get("ok")
           and fa.get("kind") == "font" and ga.get("kind") == "image"
           and up_dir.joinpath(fa.get("meta", {}).get("file", "x").split("/")[-1]).is_file()
           and up_dir.joinpath(ga.get("meta", {}).get("file", "x").split("/")[-1]).is_file()
           and fa.get("url") == "/theme-assets/uploadtest/%s" % fa.get("id")
           and len((r_g.get("theme") or {}).get("assets", {})) == 2,
           {"save": st_us, "font": [st_f, fa, r_f.get("errors")], "image": [st_g, ga, r_g.get("errors")]})
        ref_theme = (r_g.get("theme") or {})
        ref_theme["modes"]["light"]["font.ui"] = fa.get("id")
        ref_theme["modes"]["light"]["image.wallpaperAsset"] = ga.get("id")
        ref_theme["modes"]["light"]["image.headerAsset"] = ga.get("id")
        ref_theme["modes"]["light"]["image.pageAsset"] = ga.get("id")
        ref_theme["modes"]["light"]["image.logoAsset"] = ga.get("id")
        st_rs, r_rs = c.post("/api/themes/save", {"theme": ref_theme})
        st_css, css_u, _h_u = c.req("GET", (r_rs.get("css") or "/theme-css/" + "0" * 64 + ".css"))
        css_u = css_u.decode("utf-8") if isinstance(css_u, bytes) else css_u
        st_af, af, h_af = c.req("GET", fa.get("url", "/theme-assets/uploadtest/none"))
        st_ag, ag, h_ag = c.req("GET", ga.get("url", "/theme-assets/uploadtest/none"))
        ck(checks, "uploaded_assets_used_in_css_and_served",
           st_rs == 200 and st_css == 200 and st_af == 200 and st_ag == 200
           and "@font-face" in css_u and "BubbaThemeFont-" in css_u
           and ('.topbar { background-image: url("/theme-assets/uploadtest/%s")' % ga.get("id")) in css_u
           and ('.brand-mark { background-image: url("/theme-assets/uploadtest/%s")' % ga.get("id")) in css_u
           and ('.brand-mark svg { display: none; }' in css_u)
           and ("main { background-image: url(\"/theme-assets/uploadtest/%s\")" % ga.get("id")) in css_u
           and h_af.get("content-type", "").startswith("font/woff2")
           and h_ag.get("content-type", "").startswith("image/png")
           and af == WOFF2_MIN + b"font-bytes" and ag == PNG_1X1,
           {"save": st_rs, "css": st_css, "font": [st_af, h_af.get("content-type")], "img": [st_ag, h_ag.get("content-type")]})
        bad_uploads = {}
        cases = [
            ("wrong_image_type", {"id": "uploadtest", "kind": "image", "name": "evil.exe", "data_b64": b64(b"MZ")}, 400),
            ("svg_image", {"id": "uploadtest", "kind": "image", "name": "x.svg", "data_b64": b64(SVG_BYTES)}, 400),
            ("font_wrong_ext", {"id": "uploadtest", "kind": "font", "name": "font.ttf", "data_b64": b64(WOFF2_MIN)}, 400),
            ("font_bad_magic", {"id": "uploadtest", "kind": "font", "name": "font.woff2", "data_b64": b64(b"not a font at all")}, 400),
            ("image_bad_magic", {"id": "uploadtest", "kind": "image", "name": "pic.png", "data_b64": b64(b"not a png")}, 400),
            ("font_too_big", {"id": "uploadtest", "kind": "font", "name": "big.woff2", "data_b64": b64(b"wOF2" + b"\x00" * (ts.FONT_MAX + 1))}, 413),
            ("bad_kind", {"id": "uploadtest", "kind": "exe", "name": "a.png", "data_b64": b64(PNG_1X1)}, 400),
            ("bad_base64", {"id": "uploadtest", "kind": "image", "name": "a.png", "data_b64": "not base64!!"}, 400),
            ("builtin_refused", {"id": "light", "kind": "image", "name": "a.png", "data_b64": b64(PNG_1X1)}, 400),
            ("bad_name", {"id": "uploadtest", "kind": "image", "name": "<script>.png", "data_b64": b64(PNG_1X1)}, 400),
            ("bad_id", {"id": "../escape", "kind": "image", "name": "a.png", "data_b64": b64(PNG_1X1)}, 400),
        ]
        for label, payload, want in cases:
            st_x, r_x = c.post("/api/themes/upload-asset", payload)
            msg = ((r_x.get("errors") or [{}])[0].get("message") if isinstance(r_x, dict) else "") or ""
            bad_uploads[label] = {"status": st_x, "ok": r_x.get("ok") if isinstance(r_x, dict) else None, "message": msg}
        ck(checks, "upload_asset_refused_plain_errors",
           all(v["status"] in (400, 413) and v["ok"] is False and v["message"]
               and "<" not in v["message"] for v in bad_uploads.values())
           and bad_uploads["wrong_image_type"]["status"] == 400
           and bad_uploads["svg_image"]["status"] == 400
           and bad_uploads["font_too_big"]["status"] == 413
           and "SVG" in bad_uploads["svg_image"]["message"]
           and "WOFF2" in bad_uploads["font_bad_magic"]["message"]
           and "too large" in bad_uploads["font_too_big"]["message"]
           and "built-in" in bad_uploads["builtin_refused"]["message"].lower(),
           bad_uploads)
        files_after = sorted(p.name for p in up_dir.iterdir()) if up_dir.is_dir() else []
        ck(checks, "upload_asset_refusals_leave_no_files",
           len(files_after) == 2 and all(f.endswith((".woff2", ".png")) for f in files_after),
           {"files": files_after})

        # ---------- Pass 132b: browser folder import (files map) ----------
        fm = base_theme("foldermap", "Folder Map")
        fm["assets"] = {"pic": asset_meta("pic", "image", PNG_1X1)}
        fm["modes"]["light"]["image.logoAsset"] = "pic"
        fm_text = json.dumps(fm)
        st_fm, r_fm = c.post("/api/themes/import", {"files": {
            "theme.json": b64(fm_text.encode("utf-8")), "assets/pic.png": b64(PNG_1X1)}})
        st_fmc, fm_css, _h_fmc = c.req("GET", (r_fm.get("css") or "/theme-css/" + "0" * 64 + ".css"))
        fm_css = fm_css.decode("utf-8") if isinstance(fm_css, bytes) else fm_css
        ck(checks, "import_files_map_folder_ok",
           st_fm == 200 and r_fm.get("ok") and (r_fm.get("theme") or {}).get("id") == "foldermap"
           and (TEST_DATA / "themes" / "foldermap" / "assets" / "pic.png").is_file()
           and st_fmc == 200 and 'background-image: url("/theme-assets/foldermap/pic")' in fm_css,
           {"status": st_fm, "errors": r_fm.get("errors") if isinstance(r_fm, dict) else r_fm})
        fm_hostile = {}
        fm_cases = [
            ("climb", {"../evil.json": b64(b"{}")}),
            ("svg_file", {"theme.json": b64(fm_text.encode("utf-8")), "assets/x.svg": b64(SVG_BYTES)}),
            ("extra_file", {"theme.json": b64(fm_text.encode("utf-8")), "notes.txt": b64(b"x")}),
            ("no_theme", {"assets/pic.png": b64(PNG_1X1)}),
            ("empty", {}),
            ("bad_b64", {"theme.json": "not base64!!"}),
            ("not_a_map", ["theme.json"]),
        ]
        for label, payload in fm_cases:
            st_x, r_x = c.post("/api/themes/import", {"files": payload})
            fm_hostile[label] = {"status": st_x, "ok": r_x.get("ok") if isinstance(r_x, dict) else None}
        ck(checks, "import_files_map_hostile_typed_4xx",
           all(v["status"] == 400 and v["ok"] is False for v in fm_hostile.values()), fm_hostile)

        # ---------- Pass 132c majors: contrast, quota, two-theme text, cache, seed, active mode ----------
        builtin_pair_bad = {}
        for bid in ts.BUILTIN_IDS:
            btheme = store.read(bid)["theme"]
            bres = ts.validate_theme(btheme)
            if not bres.get("ok"):
                builtin_pair_bad[bid] = [e.get("message") for e in bres.get("errors", [])][:3]
        topbar_bad = base_theme("topbarbad", "Topbar Bad")
        topbar_bad["modes"]["light"]["bg.topbar"] = "#111111"
        st_tb, r_tb = c.post("/api/themes/validate", {"theme": topbar_bad})
        tb_errs = r_tb.get("errors") or []
        topbar_pair = any(e.get("role") == "text.primary" and e.get("on") == "bg.topbar"
                          and e.get("code") == "contrast" for e in tb_errs)
        sel_bad = base_theme("selbad", "Selected Bad")
        sel_bad["modes"]["light"]["bg.selected"] = "#111111"
        st_sb, r_sb = c.post("/api/themes/validate", {"theme": sel_bad})
        sb_errs = r_sb.get("errors") or []
        sel_pair = any(e.get("role") == "text.primary" and e.get("on") == "bg.selected"
                       and e.get("code") == "contrast" for e in sb_errs)
        ck(checks, "contrast_covers_topbar_and_selected_rows",
           not builtin_pair_bad and st_tb == 400 and topbar_pair and st_sb == 400 and sel_pair,
           {"builtins": builtin_pair_bad, "topbar_errors": tb_errs[:3], "selected_errors": sb_errs[:3]})

        # duplicate counts copied assets against the quota and leaves no partial folder
        qsrc = base_theme("quotasrc", "Quota Src")
        qsrc["assets"] = {"pic": asset_meta("pic", "image", PNG_1X1)}
        qsrc["modes"]["light"]["image.logoAsset"] = "pic"
        qsrc["modes"]["dark"]["image.logoAsset"] = "pic"
        z_q = make_zip([("theme.json", json.dumps(qsrc)), ("assets/pic.png", PNG_1X1)])
        st_qi, r_qi = c.post("/api/themes/import", {"zip_b64": b64(z_q)})
        before_folders = {p.name for p in (TEST_DATA / "themes").iterdir() if p.is_dir()}
        orig_cap = ts.QUOTA_MAX
        try:
            ts.QUOTA_MAX = store._quota_used()
            st_dq, r_dq = c.post("/api/themes/duplicate", {"id": "quotasrc", "name": "Quota Copy"})
            st_sq, r_sq = c.post("/api/themes/save", {"id": "quotasrc", "theme": dict(qsrc, name="Quota Src 2")})
            st_uq, r_uq = c.post("/api/themes/upload-asset", {"id": "quotasrc", "kind": "image",
                                                              "name": "more.png", "data_b64": b64(PNG_1X1)})
            z_q2 = make_zip([("theme.json", json.dumps(base_theme("quotaimport", "Quota Import")))])
            st_iq, r_iq = c.post("/api/themes/import", {"zip_b64": b64(z_q2)})
        finally:
            ts.QUOTA_MAX = orig_cap
        after_folders = {p.name for p in (TEST_DATA / "themes").iterdir() if p.is_dir()}
        dup_src_assets = sorted(p.name for p in (TEST_DATA / "themes" / "quotasrc" / "assets").iterdir())
        ck(checks, "quota_refuses_duplicate_save_upload_import",
           st_qi == 200 and st_dq == 413 and r_dq.get("ok") is False
           and any(e.get("code") == "quota" for e in r_dq.get("errors", []))
           and "before duplicating" in ((r_dq.get("errors") or [{}])[0].get("message", ""))
           and after_folders == before_folders
           and st_sq == 413 and any(e.get("code") == "quota" for e in r_sq.get("errors", []))
           and st_uq == 413 and any(e.get("code") == "quota" for e in r_uq.get("errors", []))
           and dup_src_assets == ["pic.png"]
           and st_iq == 413 and any(e.get("code") == "quota" for e in r_iq.get("errors", [])),
           {"import": st_qi, "duplicate": [st_dq, r_dq.get("errors")], "save": st_sq,
            "upload": st_uq, "import_quota": st_iq,
            "new_folders": sorted(after_folders - before_folders), "assets": dup_src_assets})

        # a description that mentions the format name is not a second theme
        desc_theme = base_theme("desccheck", "Desc Check")
        desc_theme["description"] = "Notes about the bubba.theme format for my desk."
        st_dc, r_dc = c.post("/api/themes/import", {"files": {
            "theme.json": b64(json.dumps(desc_theme).encode("utf-8"))}})
        ck(checks, "two_theme_check_ignores_description_text",
           st_dc == 200 and r_dc.get("ok") is True
           and (r_dc.get("theme") or {}).get("description", "").startswith("Notes about the bubba.theme"),
           {"status": st_dc, "errors": r_dc.get("errors") if isinstance(r_dc, dict) else r_dc})

        # cache files are pruned on save and delete
        ct = base_theme("cachetest", "Cache Test")
        ct["modes"]["light"]["text.primary"] = "#15140f"
        ct["modes"]["dark"]["text.primary"] = "#f1ebdd"
        st_c1, r_c1 = c.post("/api/themes/save", {"theme": ct})
        h1 = str((r_c1.get("css") or "")).rsplit("/", 1)[-1].replace(".css", "")
        ct["modes"]["light"]["text.primary"] = "#111111"
        st_c2, r_c2 = c.post("/api/themes/save", {"theme": ct})
        h2 = str((r_c2.get("css") or "")).rsplit("/", 1)[-1].replace(".css", "")
        cache_dir = TEST_DATA / "themes" / "cache"
        old_after_save = (cache_dir / (h1 + ".css")).is_file() if h1 else True
        new_after_save = (cache_dir / (h2 + ".css")).is_file() if h2 else False
        st_cd, _ = c.post("/api/themes/delete", {"id": "cachetest"})
        new_after_delete = (cache_dir / (h2 + ".css")).is_file() if h2 else True
        ck(checks, "css_cache_pruned_on_save_and_delete",
           st_c1 == 200 and st_c2 == 200 and st_cd == 200 and h1 and h2 and h1 != h2
           and not old_after_save and new_after_save and not new_after_delete,
           {"h1": h1, "h2": h2, "old_after_save": old_after_save,
            "new_after_save": new_after_save, "new_after_delete": new_after_delete})

        # startup seed leaves an existing user theme untouched
        upload_json = TEST_DATA / "themes" / "uploadtest" / "theme.json"
        upload_before = upload_json.read_bytes() if upload_json.is_file() else b""
        store2 = ts.ThemeStore(TEST_DATA, log=log)
        upload_after = upload_json.read_bytes() if upload_json.is_file() else b""
        st_list2, list2, _ = c.req("GET", "/api/themes")
        ck(checks, "startup_seed_preserves_existing_user_theme",
           bool(upload_before) and upload_before == upload_after
           and store2.read("uploadtest").get("ok") is True
           and st_list2 == 200 and any(t.get("id") == "uploadtest" for t in (list2.get("themes") or [])),
           {"before_len": len(upload_before), "after_len": len(upload_after)})

        # active theme mode is saved and rendered into the page head for a fresh browser
        st_m, r_m = c.post("/api/themes/active", {"id": "uploadtest", "mode": "dark"})
        st_ma, ma, _ = c.req("GET", "/api/themes/active")
        st_mh, mh, _ = c.req("GET", "/")
        mh = mh.decode("utf-8") if isinstance(mh, bytes) else mh
        st_mbad, r_mbad = c.post("/api/themes/active", {"id": "uploadtest", "mode": "purple"})
        html_attr = '<html lang="en" data-theme-active="uploadtest" data-theme-mode="dark">' in mh
        link_attr = re.search(r'<link rel="stylesheet" href="/theme-css/[0-9a-f]{64}\.css" data-theme-active="uploadtest" data-theme-mode="dark"', mh) is not None
        st_m2, r_m2 = c.post("/api/themes/active", {"id": "system", "mode": "system"})
        ck(checks, "active_theme_mode_saved_and_in_page_head",
           st_m == 200 and r_m.get("mode") == "dark"
           and st_ma == 200 and ma.get("mode") == "dark"
           and html_attr and link_attr
           and st_mbad == 400 and r_mbad.get("ok") is False
           and st_m2 == 200 and r_m2.get("ok") is True,
           {"active": st_m, "mode": r_m.get("mode"), "html_attr": html_attr,
            "link_attr": link_attr, "bad": st_mbad})


        # Pass 134b: a real folder import with two bubba.theme mentions in its text
        two_dir = TEST_DATA / "themes" / ".twomentions"
        two_theme = base_theme("twomention", "Two Mention Pack")
        two_theme["description"] = ("This pack explains the bubba.theme format and how a bubba.theme "
                                    "file is checked before import.")
        two_dir.mkdir(parents=True, exist_ok=True)
        (two_dir / "theme.json").write_text(json.dumps(two_theme), encoding="utf-8")
        st_tm, r_tm = c.post("/api/themes/import", {"folder": ".twomentions"})
        ck(checks, "folder_import_two_theme_mentions_ok",
           st_tm == 200 and r_tm.get("ok") is True
           and (r_tm.get("theme") or {}).get("id") == "twomention"
           and (TEST_DATA / "themes" / "twomention" / "theme.json").is_file()
           and two_theme["description"].lower().count("bubba.theme") == 2,
           {"status": st_tm, "errors": r_tm.get("errors") if isinstance(r_tm, dict) else r_tm})


        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"THEME V2 RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("THEME V2 ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        try:
            if server is not None:
                server.shutdown()
                server.server_close()
        except Exception:
            pass
        try:
            if "svc" in locals():
                svc.missions.shutdown()
        except Exception:
            pass
        try:
            if TEST_DIR.exists():
                shutil.rmtree(TEST_DIR, ignore_errors=True)
        except Exception:
            pass
        res["finished"] = now()
        res["pass"] = bool(res.get("checks")) and not res.get("error") and all(
            v is True for v in (res.get("checks") or {}).values())
        if not res["pass"] and not res.get("traceback"):
            res["failure_summary"] = sg.check_failure_summary(res)
        failed = not res.get("pass")
        res["exit_code"] = 0 if res.get("pass") else 1
        text = "\n".join(lines) + "\n"
        for path, body in ((OUT_TXT, text), (OUT_JSON, json.dumps(res, indent=2, ensure_ascii=False))):
            copy = sg.write_log(path, body, failed=failed)
            if copy:
                log("FAILED_RUN_LOG: " + str(copy))
        passed = sum(1 for v in (res.get("checks") or {}).values() if v is True)
        total = len(res.get("checks") or {})
        log(f"checks passed {passed}/{total}")
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
