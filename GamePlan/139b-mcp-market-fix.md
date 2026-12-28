# Pass 139b - MCP Marketplace tab console error fix

Date: 2026-12-28. Branch `main`, local only, no remotes, not pushed. Code base: `eb5b77e45c741b53049b7a6442a2bac674a01875` (pass 139).
Backup before edits: `python -B scripts/backup.py --label "pre-139b"` -> **PASS**, slot1/2026-12-28, 566 files / 25,744,109 bytes; backups total 249,620,226 bytes; vault 71 files / 2,177,725 B; scripts 389 / 20,926,216 B; config 40 / 186,681 B; website 65 files / 2,435,453 B.

## Cause

`website/market.js` called the missing helper `loadMcpMarket` from `marketInit()` while the real MCP marketplace loader is `mcpMarketLoad(query, opts)`. The call threw `ReferenceError: loadMcpMarket is not defined` on every page load, so the Settings > MCP > Marketplace panel stayed empty.

## Fix

One line in `website/market.js` inside `marketInit()`: `await mcpMarketLoad('', {});` replaces the missing name. No other source file changed.

## Real browser check

`python -B scripts/qa_139b_mcp_market.py`: a real headless browser (over the loopback debug port) opened `http://127.0.0.1:8089/?qa=139b#settings`, clicked the Settings tab, clicked the MCP Marketplace tab, typed `weather` into the search box and pressed Search.

- Before search: Settings visible, MCP card visible, Marketplace tab selected, panel visible, cached list already showed 1,974 result(s).
- After search: "31 result(s).", first card Precip (Official MCP Registry, author ai.precip) with a Get/Setup button. The registry was reachable from here, so the live network path ran; the cached fallback path and the plain unreachable notice were not needed.
- Console: the page error list, the browser protocol exception list and the browser protocol error log list were all empty. Before this pass the pass 139 browser JSON recorded `ReferenceError: loadMcpMarket is not defined` on both runs; the refreshed after JSON now has an empty page error list.
- Output: `logs/pass139b-mcp-market.json`, screenshot `logs/qa/pass139b/mcp-market-after.png`. Script: `scripts/qa_139b_mcp_market.py`. No model load and no GPU work.

## Regression tests

- New `scripts/pass139b_test.py`: **7/7 PASS**. Checks `mcpMarketLoad` exists and `marketInit` calls it, no `loadMcpMarket` in `market.js`, every bare helper call in `market.js` resolves to a function in `market.js` or `app.js`, index hooks, browser QA JSON has search results and zero console, browser protocol exception and log errors, screenshot saved.
- Updated `scripts/pass138c_test.py`: **52/52 PASS** (new `market_js_calls_only_defined_helpers` check; earlier count 51/51).
- Updated `scripts/pass139_test.py`: **44/44 PASS** (`qa_after_no_new_page_errors` now requires an empty page-error list; the old filter for `loadMcpMarket` is gone). The QA script `scripts/qa_139_coding_browser.py --tag after --extras` was rerun so `logs/pass139-coding-browser-after.json` has no page errors.
- Other suites: `scripts/website_mcp_test.py` **27/27 PASS**; `scripts/phase2_vault_check.py` PASS; `scripts/banned_names_scan_test.py` PASS; `scripts/no_hardcoded_pc_test.py` still fails the pre-existing drive/path scan (3 of 4 checks pass; the bad line is in `GamePlan/136-n7-n8-n11-fixes.md` and not touched here).

## Files changed

`website/market.js`, `scripts/pass139b_test.py`, `scripts/qa_139b_mcp_market.py`, `scripts/pass138c_test.py`, `scripts/pass139_test.py`, `GamePlan/139b-mcp-market-fix.md`, `GamePlan/139-qol-fixes.md`, `vault/60 Website/MCP Tool Servers.md`, `README.md`.
