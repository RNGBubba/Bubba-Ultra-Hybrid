#!/usr/bin/env python3
"""Pass 101 theme and dark mode test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder. The live services on 8080, 8084, 8087, 8088 and 8089
are never called. All temp files live under tmp/ and are removed at the end.

Checks:
  - both themes define every colour variable the site uses (no missing key);
  - no hardcoded hex or rgb colour is left in the theme-driven CSS rules;
  - the CodeMirror theme and syntax style use the site variables (no hex);
  - the saved choice is respected (boot script run in Node with mocks);
  - the boot script sets the theme before first paint and stays same-origin;
  - the page has the System / Light / Dark selector and no inline script or handler;
  - every site asset carries the same strict CSP (script-src 'self');
  - contrast is 4.5:1 or better for main text, muted text, buttons, diff lines
    and accent text in both themes.

Writes logs/pass101-website-theme-test.txt and logs/pass101-website-theme-test.json.
"""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass101-website-theme-test.txt"
OUT_JSON = LOGS / "pass101-website-theme-test.json"
TEST_DIR = bp.TEMP / f"_website_theme_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
SITE = ROOT / "website"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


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
    raise RuntimeError("could not pick a free test port outside 8080-8089")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, timeout=30):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        conn.request(method, path)
        resp = conn.getresponse()
        data = resp.read()
        res_headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed, res_headers


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:800]}", flush=True)
    return bool(cond)


def css_block(css, marker):
    i = css.find(marker)
    if i < 0:
        return ""
    j = css.find("{", i)
    k = css.find("}", j)
    if j < 0 or k < 0:
        return ""
    return css[j + 1:k]


def parse_vars(block):
    return {m.group(1): m.group(2).strip()
            for m in re.finditer(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block)}


def is_colour(value):
    v = value.strip().lower()
    return v.startswith("#") or v.startswith("rgb") or v.startswith("hsl")


def hex_to_rgb(value):
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if len(v) != 6:
        raise ValueError(f"not a 6-digit hex colour: {value!r}")
    return tuple(int(v[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def luminance(hex_colour):
    r, g, b = hex_to_rgb(hex_colour)

    def chan(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def contrast_group(palette, pairs):
    out = {}
    low = []
    for fg, bg in pairs:
        ratio = round(contrast(palette['--' + fg], palette['--' + bg]), 2)
        out[f"{fg} on {bg}"] = ratio
        if ratio < 4.5:
            low.append({"pair": f"{fg} on {bg}", "ratio": ratio})
    return out, low


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = None
    log = lambda s: (lines.append(str(s)), print(s, flush=True))

    log(f"=== Pass 101 website theme test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)

        # ---------- stylesheet: variables and hardcoded colour checks ----------
        css = (SITE / "styles.css").read_text(encoding="utf-8")
        light_block = css_block(css, ":root {")
        dark_block = css_block(css, ':root[data-theme="dark"]')
        light_all = parse_vars(light_block)
        dark_all = parse_vars(dark_block)
        light_colours = {k: v for k, v in light_all.items() if is_colour(v)}
        dark_colours = {k: v for k, v in dark_all.items() if is_colour(v)}
        ck(checks, "light_theme_has_colour_vars", len(light_colours) >= 100,
           {"count": len(light_colours)})
        missing_dark = sorted(set(light_colours) - set(dark_colours))
        missing_light = sorted(set(dark_colours) - set(light_colours))
        ck(checks, "both_themes_define_every_colour_var",
           not missing_dark and not missing_light,
           {"missing_dark": missing_dark, "missing_light": missing_light})

        app_js = (SITE / "app.js").read_text(encoding="utf-8")
        boot_js = (SITE / "theme-boot.js").read_text(encoding="utf-8")
        bundle = (SITE / "vendor" / "codemirror.bundle.js").read_text(encoding="utf-8")
        used = set(re.findall(r"var\((--[a-z0-9-]+)", css))
        used |= set(re.findall(r"var\((--[a-z0-9-]+)", app_js))
        used |= set(re.findall(r"var\((--[a-z0-9-]+)", bundle))
        # --pb-bench is set inline by app.js; --scroll-offset is set by the CodeMirror bundle at run time.
        data_vars = {"--pb-bench", "--scroll-offset"}
        used -= data_vars
        # Pass 102: every var() reference must exist; a typo such as --inkk is never filtered out.
        non_colour_fonts = {"--serif", "--sans", "--mono", "--theme-radius", "--theme-border", "--theme-heading"}
        used_colour = sorted(v for v in used if v not in non_colour_fonts)
        missing_used_light = sorted(v for v in used_colour if v not in light_colours)
        missing_used_dark = sorted(v for v in used_colour if v not in dark_colours)
        ck(checks, "every_used_colour_var_defined_in_both_themes",
           not missing_used_light and not missing_used_dark,
           {"light": missing_used_light, "dark": missing_used_dark, "used": len(used_colour)})
        missing_fonts = sorted(v for v in non_colour_fonts if v in used and v not in light_all)
        ck(checks, "every_used_font_var_defined", not missing_fonts, {"missing": missing_fonts})

        # Theme-driven rules = CSS minus the two theme variable blocks.
        rules = css
        i = rules.find(":root {")
        j = rules.find("}", i)
        rules = rules[:i] + rules[j + 1:]
        i = rules.find(':root[data-theme="dark"]')
        j = rules.find("}", i)
        rules = rules[:i] + rules[j + 1:]
        leftover = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)", rules)
        ck(checks, "no_hardcoded_colour_in_theme_rules", not leftover,
           {"leftover": leftover[:8]})
        ck(checks, "app_js_has_no_hardcoded_hex",
           not re.findall(r"#[0-9a-fA-F]{3,8}\b", app_js),
           {"found": re.findall(r"#[0-9a-fA-F]{3,8}\b", app_js)[:5]})
        html_text = (SITE / "index.html").read_text(encoding="utf-8")
        ck(checks, "index_html_has_no_hardcoded_colour",
           not re.findall(r"(?<!&)#[0-9a-fA-F]{3,8}\b", html_text),
           {"found": re.findall(r"(?<!&)#[0-9a-fA-F]{3,8}\b", html_text)[:5]})

        # CodeMirror theme and syntax style use variables.
        cm_a = bundle.find("Vx=X.theme({")
        cm_b = bundle.find("},{dark:!1});", cm_a)
        cm_theme = bundle[cm_a:cm_b] if cm_a >= 0 and cm_b > cm_a else ""
        syn_a = bundle.find("kO=ts.define([")
        syn_b = bundle.find("]),X0=X.baseTheme", syn_a)
        cm_syntax = bundle[syn_a:syn_b] if syn_a >= 0 and syn_b > syn_a else ""
        cm_literal = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", cm_theme + cm_syntax)
        ck(checks, "codemirror_theme_uses_variables",
           bool(cm_theme) and bool(cm_syntax) and not cm_literal
           and "var(--cm-bg)" in cm_theme and "var(--cm-fg)" in cm_theme
           and "var(--cm-keyword)" in cm_syntax and "var(--cm-string)" in cm_syntax,
           {"literals": cm_literal[:8], "theme": len(cm_theme), "syntax": len(cm_syntax)})
        ck(checks, "codemirror_css_overrides_present",
           all(x in css for x in (".cw-cm-host .cm-editor", "var(--cm-selection)",
                                  ".cm-selectionBackground", "var(--cm-active-line)")))
        ck(checks, "chart_fallback_uses_variable",
           "var(--chart-default)" in app_js and "--chart-default" in light_colours
           and "--chart-default" in dark_colours)
        tab_vars = ("--cw-tab-bg", "--cw-tab-fg", "--cw-tab-active-bg", "--cw-tab-active-fg")
        ck(checks, "coding_sidebar_tab_colours_both_themes",
           all(v in light_colours and v in dark_colours for v in tab_vars)
           and all(x in css for x in (".cw-side-tabs", ".cw-side-tab",
                                      '.cw-side-tab[aria-selected="true"]',
                                      "var(--cw-tab-bg)", "var(--cw-tab-active-bg)")),
           {"light": [v for v in tab_vars if v not in light_colours],
            "dark": [v for v in tab_vars if v not in dark_colours]})

        # ---------- contrast checks ----------
        groups = {
            "main_text": [("ink", "paper"), ("ink", "sheet"), ("ink", "field")],
            "muted_text": [("muted", "paper"), ("muted", "sheet"), ("muted", "field"),
                           ("dim", "paper"), ("dim", "sheet")],
            "buttons": [("on-ink", "ink-surface"), ("on-ink", "ink-surface-2"),
                        ("on-accent", "vermilion"), ("on-accent", "danger"),
                        ("on-accent", "pine"), ("ink", "paper"), ("ink", "sheet")],
            "diff_lines": [("diff-add-text", "diff-add-bg"), ("diff-del-text", "diff-del-bg"),
                           ("diff-legend-add-text", "diff-legend-add-bg"),
                           ("diff-legend-del-text", "diff-legend-del-bg"),
                           ("pending-text", "pending-bg"), ("paused-text", "paused-bg"),
                           ("assistant-error-text", "assistant-error-bg")],
            "coding_tabs": [("cw-tab-fg", "cw-tab-bg"), ("cw-tab-active-fg", "cw-tab-active-bg")],
            "accent_text": [("vermilion", "paper"), ("vermilion", "sheet"),
                            ("vermilion-deep", "paper"), ("vermilion-deep", "sheet"),
                            ("pine", "paper"), ("pine", "sheet"),
                            ("danger", "paper"), ("danger", "sheet")],
            "syntax": [("cm-keyword", "cm-bg"), ("cm-atom", "cm-bg"), ("cm-literal", "cm-bg"),
                       ("cm-string", "cm-bg"), ("cm-regexp", "cm-bg"), ("cm-def", "cm-bg"),
                       ("cm-local", "cm-bg"), ("cm-type", "cm-bg"), ("cm-class", "cm-bg"),
                       ("cm-special", "cm-bg"), ("cm-property", "cm-bg"), ("cm-comment", "cm-bg"),
                       ("cm-invalid", "cm-bg"), ("cm-meta", "cm-bg"), ("cm-gutter-fg", "cm-gutter-bg")],
        }
        # Chart bars and swatches sit on the row track (--paper-2): bar contrast 3:1 or better.
        bench_vars = sorted(k for k in light_colours if k.startswith("--bench-"))
        res["bench_colours"] = {"count": len(bench_vars), "low_light": [], "low_dark": []}
        for theme_name, palette, bucket in (("light", light_colours, "low_light"),
                                            ("dark", dark_colours, "low_dark")):
            low = []
            for k in bench_vars:
                ratio = round(contrast(palette[k], palette["--paper-2"]), 2)
                if ratio < 3.0:
                    low.append({"var": k, "ratio": ratio})
            res["bench_colours"][bucket] = low
        ck(checks, "chart_bar_contrast_both_themes",
           len(bench_vars) >= 19 and not res["bench_colours"]["low_light"]
           and not res["bench_colours"]["low_dark"], res["bench_colours"])
        res["contrast"] = {"light": {}, "dark": {}}
        for theme_name, palette in (("light", light_colours), ("dark", dark_colours)):
            for group, pairs in groups.items():
                ratios, low = contrast_group(palette, pairs)
                res["contrast"][theme_name][group] = ratios
                ck(checks, f"contrast_{theme_name}_{group}",
                   not low, {"under_4_5": low, "min": min(ratios.values())})
            log(f"{theme_name} contrast minimum: {min(r for g in res['contrast'][theme_name].values() for r in g.values()):.2f}")

        # ---------- page markup and boot script before paint ----------
        theme_at = html_text.find('<script src="/theme-boot.js"></script>')
        css_at = html_text.find('<link rel="stylesheet" href="/styles.css">')
        head_end = html_text.find("</head>")
        ck(checks, "boot_script_in_head_before_stylesheet",
           0 <= theme_at < css_at < head_end and '<script src="/app.js"></script>' in html_text,
           {"theme_at": theme_at, "css_at": css_at, "head_end": head_end})
        ck(checks, "theme_selector_has_three_choices",
           all(x in html_text for x in ('id="theme-pick"', 'data-theme-choice="system"',
                                        'data-theme-choice="light"', 'data-theme-choice="dark"',
                                        'aria-pressed="true"', ">System</button>",
                                        ">Light</button>", ">Dark</button>")))
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+\s*=", html_text)
           and "javascript:" not in html_text.lower()
           and len(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html_text)) == 0)
        ck(checks, "boot_script_sets_theme_immediately",
           "setAttribute('data-theme'" in boot_js and "apply();" in boot_js
           and "DOMContentLoaded" not in boot_js and "load" not in boot_js
           and "localStorage" in boot_js and "matchMedia" in boot_js)
        ck(checks, "app_js_theme_logic_present",
           all(x in app_js for x in ("THEME_KEY", "bubba-theme", "function initTheme",
                                     "function applyTheme", "localStorage.setItem",
                                     "theme-btn", "themeChoice() === 'system'",
                                     "data-theme-choice"))
           and app_js.find("initTheme();") < app_js.find("initTabs();"))

        # Pass 102: named colours outside the theme blocks are caught too.
        named_re = r"\b(white|black|red|blue|green|yellow|orange|purple|grey|gray|silver|maroon|navy|teal|aqua|fuchsia|lime|olive)\b"
        prop_pat = (r"(?:^|[;{\s])(color|background|background-color|background-image|border(?:-[a-z]+)?-color|"
                    r"border|fill|stroke|outline|outline-color|box-shadow|text-shadow)\s*:\s*([^;{}]+)")
        def named_colour_hits(css_text):
            body = css_text
            for marker in (":root {", ':root[data-theme="dark"]'):
                while True:
                    i = body.find(marker)
                    if i < 0:
                        break
                    j = body.find("}", i)
                    body = body[:i] + body[j + 1:]
            out = []
            for m in re.finditer(prop_pat, body):
                if re.search(named_re, m.group(2)):
                    out.append(m.group(0)[:80])
            return out
        named_css = named_colour_hits(css)
        named_js = re.findall(r"(?:color|background)\s*[:=]\s*['\"](?:" + named_re + r")['\"]", app_js)
        named_html = re.findall(r"(?:color|background)\s*:\s*(?:" + named_re + r")\b", html_text)
        ck(checks, "no_named_colour_in_theme_rules",
           not named_css and not named_js and not named_html,
           {"css": named_css[:5], "js": named_js[:5], "html": named_html[:5]})

        # Pass 102: the missing-variable and named-colour checks fail on a broken copy.
        sabotaged = css + "\n.zz-typo { color: var(--typo-not-defined); background: white; }\n"
        sab_used = set(re.findall(r"var\((--[a-z0-9-]+)", sabotaged))
        sab_light = parse_vars(css_block(sabotaged, ":root {"))
        sab_light = {k: v for k, v in sab_light.items() if is_colour(v)}
        sab_missing = sorted(v for v in sab_used if v != "--pb-bench" and v not in sab_light)
        sab_named = named_colour_hits(sabotaged)
        ck(checks, "missing_var_and_named_colour_detected",
           "--typo-not-defined" in sab_missing and bool(sab_named),
           {"missing": sab_missing, "named": sab_named})

        # Pass 102: run the real theme selector click handler in Node (save path).
        node = shutil.which("node")
        sel_node_ok = False
        sel_result = {}
        if node:
            sel_harness = TEST_DIR / "theme_click_harness.js"
            sel_harness.write_text(
                "const fs=require('fs'),vm=require('vm');\n"
                "const js=fs.readFileSync(process.argv[2],'utf8');\n"
                "const a=js.indexOf('const THEME_KEY'); const b=js.indexOf('const state = {');\n"
                "const block=js.slice(a,b);\n"
                "const store={}; const attrs={}; const btns={}; const metaAttrs={};\n"
                "for(const c of ['system','light','dark']) btns[c]={dataset:{themeChoice:c},attrs:{},setAttribute(k,v){this.attrs[k]=v;}};\n"
                "const list=Object.values(btns);\n"
                "const pick={listener:null,addEventListener(t,fn){this.listener=fn;}};\n"
                "const document={documentElement:{setAttribute(k,v){attrs[k]=v;}},\n"
                "  querySelector(sel){ if(sel.includes('color-scheme')) return {setAttribute(k,v){metaAttrs[k]=v;}}; return null; }};\n"
                "const mq={matches:false,addEventListener(){},addListener(){}};\n"
                "const window={localStorage:{getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=v;}},\n"
                "  matchMedia:()=>mq,addEventListener(){}};\n"
                "const $=(sel)=>sel==='#theme-pick'?pick:null;\n"
                "const $$=(sel)=>sel==='.theme-btn'?list:[];\n"
                "const ctx={window,document,$,$$}; vm.createContext(ctx); vm.runInContext(block,ctx);\n"
                "ctx.initTheme();\n"
                "const out={};\n"
                "out.load={theme:attrs['data-theme'],choice:attrs['data-theme-choice'],pressed:Object.fromEntries(list.map(b=>[b.dataset.themeChoice,b.attrs['aria-pressed']]))};\n"
                "function click(name){ pick.listener({target:{closest:()=>btns[name]}}); }\n"
                "click('dark');\n"
                "out.dark={stored:store['bubba-theme'],theme:attrs['data-theme'],choice:attrs['data-theme-choice'],pressed:Object.fromEntries(list.map(b=>[b.dataset.themeChoice,b.attrs['aria-pressed']]))};\n"
                "click('light');\n"
                "out.light={stored:store['bubba-theme'],theme:attrs['data-theme'],choice:attrs['data-theme-choice'],pressed:Object.fromEntries(list.map(b=>[b.dataset.themeChoice,b.attrs['aria-pressed']]))};\n"
                "click('system');\n"
                "out.system={stored:store['bubba-theme'],theme:attrs['data-theme'],choice:attrs['data-theme-choice'],pressed:Object.fromEntries(list.map(b=>[b.dataset.themeChoice,b.attrs['aria-pressed']]))};\n"
                "console.log(JSON.stringify(out));\n", encoding="utf-8")
            proc_sel = subprocess.run([node, str(sel_harness), str(SITE / "app.js")],
                                      capture_output=True, text=True, timeout=30)
            if proc_sel.returncode == 0 and proc_sel.stdout.strip():
                try:
                    sel_result = json.loads(proc_sel.stdout.strip().splitlines()[-1])
                    sel_node_ok = True
                except Exception:
                    sel_result = {}
            res["selector_proc"] = {"returncode": proc_sel.returncode, "stderr": proc_sel.stderr[-400:]}
        _html134 = (SITE / "index.html").read_text(encoding="utf-8")
        ck(checks, "pass134_topbar_choice_persists_for_fresh_browser",
           "themeApplyActive(picked)" in app_js and "data-theme-active" in app_js
           and "data-theme-mode" in app_js
           and all(('data-theme-choice="%s"' % x) in _html134 for x in ("system", "light", "dark")),
           {"has_apply": "themeApplyActive(picked)" in app_js})
        ck(checks, "theme_selector_click_saves_and_moves_pressed",
           sel_node_ok
           and sel_result.get("load", {}).get("pressed") == {"system": "true", "light": "false", "dark": "false"}
           and sel_result.get("dark", {}).get("stored") == "dark"
           and sel_result.get("dark", {}).get("theme") == "dark"
           and sel_result.get("dark", {}).get("pressed") == {"system": "false", "light": "false", "dark": "true"}
           and sel_result.get("light", {}).get("stored") == "light"
           and sel_result.get("light", {}).get("theme") == "light"
           and sel_result.get("light", {}).get("pressed") == {"system": "false", "light": "true", "dark": "false"}
           and sel_result.get("system", {}).get("stored") == "system"
           and sel_result.get("system", {}).get("choice") == "system"
           and sel_result.get("system", {}).get("pressed") == {"system": "true", "light": "false", "dark": "false"},
           {"result": sel_result, "node": bool(node)})

        # Saved choice respected: run the real boot script in Node with small mocks.
        node = shutil.which("node")
        boot_cases = {
            "default_os_dark": (None, True),
            "default_os_light": (None, False),
            "saved_light_os_dark": ("light", True),
            "saved_dark_os_light": ("dark", False),
            "saved_system_os_dark": ("system", True),
            "saved_bogus_os_dark": ("bogus", True),
        }
        boot_results = {}
        node_ok = False
        if node:
            harness = TEST_DIR / "boot_harness.js"
            harness.write_text(
                "const fs=require('fs'),vm=require('vm');\n"
                "const code=fs.readFileSync(process.argv[2],'utf8');\n"
                "function run(choice,osDark){\n"
                "  const store={}; if(choice!==null) store['bubba-theme']=choice;\n"
                "  const attrs={};\n"
                "  const mq={matches:osDark,addEventListener(){},addListener(){}};\n"
                "  const win={localStorage:{getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=v;}}"
                ",matchMedia:()=>mq,addEventListener(){}};\n"
                "  const ctx={window:win,document:{documentElement:{setAttribute:(k,v)=>{attrs[k]=v;}}}};\n"
                "  vm.createContext(ctx); vm.runInContext(code,ctx); return attrs;\n"
                "}\n"
                "const cases=JSON.parse(process.argv[3]); const out={};\n"
                "for(const [name,[choice,osDark]] of Object.entries(cases)){out[name]=run(choice,osDark);}\n"
                "console.log(JSON.stringify(out));\n",
                encoding="utf-8")
            proc = subprocess.run([node, str(harness), str(SITE / "theme-boot.js"), json.dumps(boot_cases)],
                                  capture_output=True, text=True, timeout=30)
            node_ok = proc.returncode == 0 and bool(proc.stdout.strip())
            if node_ok:
                try:
                    boot_results = json.loads(proc.stdout.strip().splitlines()[-1])
                except Exception:
                    boot_results = {}
            res["boot_proc"] = {"returncode": proc.returncode, "stderr": proc.stderr[-400:]}
        expected = {
            "default_os_dark": ("dark", "system"),
            "default_os_light": ("light", "system"),
            "saved_light_os_dark": ("light", "light"),
            "saved_dark_os_light": ("dark", "dark"),
            "saved_system_os_dark": ("dark", "system"),
            "saved_bogus_os_dark": ("dark", "system"),
        }
        if node_ok and boot_results:
            wrong = {}
            for name, (want_theme, want_choice) in expected.items():
                got = boot_results.get(name) or {}
                if got.get("data-theme") != want_theme or got.get("data-theme-choice") != want_choice:
                    wrong[name] = got
            ck(checks, "saved_choice_is_respected", not wrong,
               {"wrong": wrong, "results": boot_results})
        else:
            # Static fallback when Node is not on PATH.
            ck(checks, "saved_choice_is_respected",
               "localStorage.getItem" in boot_js and "localStorage.setItem" in app_js
               and "data-theme-choice" in boot_js and "prefers-color-scheme: dark" in boot_js,
               {"node": node, "node_ok": node_ok})

        # ---------- run site on temp port: CSP and assets ----------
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

        asset_checks = {}
        for path in ("/", "/styles.css", "/app.js", "/theme-boot.js", "/favicon.svg",
                     "/vendor/codemirror.bundle.js"):
            st, body, hdrs = c.req("GET", path)
            asset_checks[path] = {"status": st, "csp": hdrs.get("content-security-policy"),
                                  "type": hdrs.get("content-type")}
        ck(checks, "site_assets_ok",
           all(v["status"] == 200 for v in asset_checks.values()), asset_checks)
        ck(checks, "strict_csp_on_all_assets",
           all(v["csp"] == CSP_EXPECTED for v in asset_checks.values())
           and "script-src 'self'" in CSP_EXPECTED and "unsafe-inline" not in CSP_EXPECTED.split("script-src")[1].split(";")[0],
           {"bad": {k: v["csp"] for k, v in asset_checks.items() if v["csp"] != CSP_EXPECTED}})
        st_boot, boot_body, boot_h = c.req("GET", "/theme-boot.js")
        ck(checks, "boot_script_served_same_origin",
           st_boot == 200 and isinstance(boot_body, str)
           and "javascript" in (boot_h.get("content-type") or "")
           and "data-theme" in boot_body and len(boot_body) < 4000,
           {"status": st_boot, "type": boot_h.get("content-type"), "bytes": len(boot_body) if isinstance(boot_body, str) else 0})

        res["variables"] = {"light_colour_vars": len(light_colours),
                            "dark_colour_vars": len(dark_colours),
                            "used_colour_vars": len(used_colour)}
        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"WEBSITE THEME RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("WEBSITE THEME ERROR: " + res["error"])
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
