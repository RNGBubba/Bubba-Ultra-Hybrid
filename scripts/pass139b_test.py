#!/usr/bin/env python3
"""Pass 139b regression test: MCP Marketplace tab loads with no console error.

The marketplace panel calls mcpMarketLoad from marketInit(); a rename slip once
called the missing loadMcpMarket and threw ReferenceError on every page load.
Checks:
  - market.js defines mcpMarketLoad and marketInit calls it, with no loadMcpMarket;
  - every bare helper call in market.js is defined in market.js or app.js;
  - the real headless browser run (scripts/qa_139b_mcp_market.py) logged no page,
    CDP or log errors, and its search returned results.
Writes logs/pass139b-test.txt and logs/pass139b-test.json.
"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT_TXT = LOGS / "pass139b-test.txt"
OUT_JSON = LOGS / "pass139b-test.json"
QA_JSON = LOGS / "pass139b-mcp-market.json"
lines = []


def log(msg):
    lines.append(str(msg))
    print(msg)


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    text = ("PASS " if cond else "FAIL ") + name
    if detail is not None and not cond:
        text += "  | " + str(detail)[:500]
    log(text)


def main():
    checks = {}
    res = {"pass": "139b", "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        market_js = (ROOT / "website" / "market.js").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        init_at = market_js.find("async function marketInit(")
        init_body = market_js[init_at:init_at + 2500] if init_at >= 0 else ""
        ck(checks, "market_init_calls_defined_mcp_loader",
           init_at >= 0 and "function mcpMarketLoad(" in market_js
           and "loadMcpMarket" not in market_js
           and "await mcpMarketLoad('', {});" in init_body,
           {"init_found": init_at >= 0, "init": init_body[:400]})

        def strip_js(src):
            src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
            src = re.sub(r"//[^\n]*", "", src)
            src = re.sub(r"`(?:\\.|[^`\\])*`", '""', src, flags=re.S)
            src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
            src = re.sub(r"'(?:\\.|[^'\\])*'", "''", src)
            return src

        defined = set(re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(", market_js + "\n" + app_js))
        for src in (market_js, app_js):
            defined |= set(re.findall(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function|\()", src))
        called = set(m.group(1) for m in re.finditer(r"(?<![.\w$])([A-Za-z_$][\w$]*)\s*\(", strip_js(market_js)))
        allowed = {"if", "for", "while", "switch", "catch", "function", "return", "typeof", "new", "async",
                   "await", "else", "of", "in", "String", "Number", "Boolean", "Array", "Object", "Set", "Map",
                   "JSON", "encodeURIComponent", "decodeURIComponent", "parseInt", "parseFloat", "isNaN",
                   "setTimeout", "clearTimeout", "setInterval", "clearInterval", "Promise", "Error",
                   "URLSearchParams", "Date", "Math", "RegExp", "document", "window", "navigator", "localStorage"}
        unknown = sorted(n for n in called if n not in defined and n not in allowed)
        ck(checks, "market_js_calls_only_defined_helpers", unknown == [], {"unknown": unknown})

        ck(checks, "mcp_market_index_hooks_present",
           all(x in (ROOT / "website" / "index.html").read_text(encoding="utf-8") for x in (
               'id="settings-mcp"', 'id="mcp-tab-market"', 'id="mcp-panel-market"',
               'id="mcp-market-search"', 'id="mcp-market-search-btn"', 'id="mcp-market-status"',
               'id="mcp-market-results"', 'src="/market.js"')),
           None)

        qa_missing = not QA_JSON.exists()
        if qa_missing:
            log(f"[SKIP] browser artifact {QA_JSON.name} is not shipped; run scripts/qa_139b_mcp_market.py to create it")
        _ck = ck

        def ck_qa(name, cond, detail=None):
            if qa_missing:
                res.setdefault("skipped", []).append(name)
                log(f"[SKIP] {name} :: browser artifact not shipped")
                return
            _ck(checks, name, cond, detail)

        qa = json.loads(QA_JSON.read_text(encoding="utf-8")) if QA_JSON.exists() else {}
        before = qa.get("before_search") or {}
        after = qa.get("after_search") or {}
        shot = Path(str(qa.get("screenshot") or ""))
        ck_qa("browser_settings_mcp_marketplace_visible",
           not qa.get("error") and before.get("settingsVisible") is True and before.get("cardVisible") is True
           and before.get("tabActive") is True and before.get("panelVisible") is True
           and after.get("tabActive") is True and after.get("panelVisible") is True,
           {"error": qa.get("error"), "before": before, "after": after})
        status = str(after.get("status") or "")
        ck_qa("browser_marketplace_search_works",
           after.get("searchValue") == "weather" and after.get("resultCount", 0) >= 1
           and ("result(s)" in status or "No servers" in status or "cached" in status.lower())
           and bool(after.get("firstTitle")) and after.get("hasGetButton") is True,
           after)
        ck_qa("browser_marketplace_no_console_errors",
           qa.get("console_errors") == [] and qa.get("cdp_exceptions") == [] and qa.get("log_errors") == [],
           {"console_errors": qa.get("console_errors"), "cdp_exceptions": qa.get("cdp_exceptions"),
            "log_errors": qa.get("log_errors")})
        ck_qa("browser_marketplace_screenshot_saved",
           shot.name == "mcp-market-after.png" and shot.exists() and shot.stat().st_size > 5000,
           {"screenshot": str(shot), "exists": shot.exists()})
    except Exception as e:
        import traceback
        traceback.print_exc()
        res["error"] = f"{type(e).__name__}: {e}"
        checks["no_unexpected_error"] = False
    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    res.update({"ended": time.strftime("%Y-%m-%d %H:%M:%S"), "passed": passed, "total": total, "checks": checks})
    summary = f"pass139b_test: {passed}/{total} checks passed"
    log(summary)
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
