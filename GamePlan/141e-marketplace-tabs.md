# Pass 141e - Marketplace tabs, keyword search and inner-scroll lists

Date: 2026-12-28. Branch `main`, local only, no remotes, not pushed.

## Backup before edits

`python -B scripts/backup.py --label "pre-141e"` -> **PASS**.

- Destination: `E:\Bubba\backups\slot1\2026-12-28` (rotated oldest slot `slot1`, old date `2026-12-28` removed after verified copy).
- Backup size: 577 files / 29,700,809 bytes.
- Trees matched: vault 71 files / 2,188,932 bytes, scripts 396 files / 21,123,198 bytes, config 41 files / 194,522 bytes, website 68 files / 6,175,315 bytes.
- Backups total before: 253,577,599 bytes; after: 253,577,734 bytes; hard cap 429,496,729,600 bytes.

## What changed

- `website/index.html:1726` and `website/index.html:1727`: Skills tab buttons are labelled **Current** and **Marketplace**. `website/index.html:1781` and `website/index.html:1782`: MCP tab buttons are labelled **Current** and **Marketplace** in the same order. The Current panels show by default and the Marketplace panels start hidden (`website/index.html:1784`, `website/index.html:1798`); existing ids and panels stay in place.
- `website/index.html:1769` and `website/index.html:1789`: new Clear buttons `skills-market-clear` and `mcp-market-clear` in the two search rows; placeholders now say the search covers name, description and tags.
- `website/market.js:30` `bindMarketTabs`: stores the last used tab per marketplace in `state.marketTabs` while the page stays open and restores it; only one panel shows at a time.
- `website/market.js:44` `marketWords`, `marketMatches`, `marketFilterList` and `website/market.js:73` `marketCountText`: shared keyword filter over name, title, description and tags, case-insensitive, every word must match; count text like `28 of 1,989 result(s).`.
- `website/market.js:147` `renderMcpMarket`, `website/market.js:165` `mcpMarketApplyFilter`, `website/market.js:172` `mcpMarketClearSearch`, `website/market.js:187` `mcpMarketLoad`: the Marketplace loads the whole cached public list once through `GET /api/mcp-market/list`, filters as the user types, keeps Search, Clear, Escape and Refresh from registry; Next page is hidden and kept for compatibility.
- `website/market.js:344` `renderSkillsMarket`, `website/market.js:369` `skillsMarketApplyFilter`, `website/market.js:376` `skillsMarketClearSearch`, `website/market.js:494` `loadSkillsCatalogue`: the Skills Marketplace loads the whole curated list once (`q=` empty) and filters in the browser; Search, Clear, Escape and the public directory button still work.
- `website/market.js:271` `initMcpMarket` and `website/market.js:592` `initSkillsMarket`: input listeners, Clear buttons, Escape key and tab binding.
- `website/styles.css:3478` to `website/styles.css:3485`: sticky tab row (`position: sticky`), sticky search row, and `#skills-market-results, #mcp-market-results` fixed height `min(60vh, 520px)` with `overflow-y: auto` so the list scrolls inside itself and the page does not grow. Cards and actions are unchanged.
- `scripts/mcp_market.py:714` `list_all`: returns the whole merged public list from the existing cache with the same sources and cache format; it only runs the normal sync when due.
- `scripts/website_service.py:3683` `mcp_market_list`, route `GET /api/mcp-market/list` at `scripts/website_service.py:8268`, and the endpoint list at `scripts/website_service.py:8532`. Existing search route, data sources, cache format and `config/skills-marketplace.json` are unchanged.
- `scripts/pass138c_test.py:522`, `scripts/pass138c_test.py:536`, `scripts/pass138c_test.py:561`, `scripts/pass138c_test.py:839`, `scripts/pass138c_test.py:1275`: new tests for the tab split, filter controls and CSS, a Node harness at `scripts/pass138c_test.py:316` for single word, two words, no match, Clear, Escape, count text and tab restore, the full public list method and its route.
- New live check `scripts/qa_pass141e_marketplace.py:40`.
- Docs: `GamePlan/README.md` loop log row, `vault/60 Website/MCP Tool Servers.md` and `vault/60 Website/Skills.md` updated for the Current/Marketplace tabs, search, count and scroll box.

## Tests

- `python -B scripts/pass138c_test.py`: **57/57 PASS** (was 52/52; adds `market_tabs_current_and_marketplace`, `market_filter_controls_and_inner_scroll_css`, `market_filter_single_two_words_no_match_clear_escape_count`, `mcp_market_list_returns_whole_public_list`, `routes_mcp_full_public_list`).
- `python -B scripts/qa_139b_mcp_market.py` rerun on the new stack: search `weather` gave `28 of 1,989 result(s).`, 28 cards, first card Precip, Get/Setup present, zero console errors, zero CDP exceptions, zero log errors; `logs/pass139b-mcp-market.json` refreshed.
- `python -B scripts/pass139b_test.py`: **7/7 PASS**.
- `python -B scripts/pass139_test.py`: **44/44 PASS**.
- `python -B scripts/website_mcp_test.py`: **27/27 PASS**.
- `python -B -m py_compile scripts/mcp_market.py scripts/website_service.py scripts/pass138c_test.py`: PASS; `node --check website/market.js`: PASS.
- `python -B scripts/phase2_vault_check.py`: see the run output in this pass (run after docs were written).
- `python -B scripts/banned_names_scan_test.py`: PASS.

## Live user test

Stack was stopped fully with `python -B scripts/stop_bubba.py` (`Stop verified: ports 8080, 8084, 8085, 8086, 8087, 8088, 8089, 8090 are closed`, exit 0) and started again with `python -B scripts/start_bubba.py --no-browser` (memory, jspace, graph, website, freedive and llama-swap all started, exit 0). Stack was left running at the end.

Script: `python -B scripts/qa_pass141e_marketplace.py` -> exit 0, JSON `logs/pass141e-marketplace.json`, screenshots in `logs/qa/pass141e/`.

At all three sizes the same walk passed:

| Step | 1920x1080 | 1366x768 | 390x844 |
| --- | --- | --- | --- |
| Tabs | Current and Marketplace labels, MCP Current visible only, click Marketplace hides Current | same | same (last used Skills tab stayed on Marketplace while the page stayed open) |
| Search `weather` | `28 of 1,989 result(s).`, 28 cards, first card Precip, box height 520 px, `overflow-y: auto`, sticky tabs and search row, no sideways scroll | `28 of 1,989 result(s).`, 28 cards, box height 461 px, sticky rows, no sideways scroll | `28 of 1,989 result(s).`, 28 cards, box height 506 px, box 326 px wide inside 390, sticky rows, no sideways scroll |
| Scroll box to end | scrollTop 10,787 of scrollHeight 11,307, atEnd true, page itself did not grow | scrollTop 10,846 of 11,307, atEnd true | scrollTop 15,128 of 15,634, atEnd true |
| Current and back | Current shown alone, back to Marketplace kept `weather` and 28 cards | same | same |
| Open one card | Get/Setup opened `https://api-docs.precip.ai/mcp` | same | same |
| Private MCP install then remove | Saved "QA 141e Server", card shown, deleted with confirm, card gone | same | same |
| Download osw then delete | Filter `1 of 5 result(s).`, confirm screen with SHA-256 `8336702213a83f5677dbb23e55e4d51b4fef740ca0933943e4be2c8c9385f17d`, saved, downloaded card shown, deleted with confirm, gone | same | same |
| Escape clear | Search box empty, `5 of 5 result(s).`, 5 cards | same | same |
| Console errors | 0 page errors, 0 CDP exceptions, 0 error log entries | 0 | 0 |

Screenshots (all in `logs/qa/pass141e/`):

- 1920x1080: `141e-1920x1080-mcp-weather.png`, `141e-1920x1080-mcp-scrolled.png`, `141e-1920x1080-mcp-current.png`, `141e-1920x1080-mcp-private.png`, `141e-1920x1080-mcp-private-removed.png`, `141e-1920x1080-skills-osw-downloaded.png`, `141e-1920x1080-skills-osw-deleted.png`.
- 1366x768: `141e-1366x768-mcp-weather.png`, `141e-1366x768-mcp-scrolled.png`, `141e-1366x768-mcp-current.png`, `141e-1366x768-mcp-private.png`, `141e-1366x768-mcp-private-removed.png`, `141e-1366x768-skills-osw-downloaded.png`, `141e-1366x768-skills-osw-deleted.png`.
- 390x844: `141e-390x844-mcp-weather.png`, `141e-390x844-mcp-scrolled.png`, `141e-390x844-mcp-current.png`, `141e-390x844-mcp-private.png`, `141e-390x844-mcp-private-removed.png`, `141e-390x844-skills-osw-downloaded.png`, `141e-390x844-skills-osw-deleted.png`.

After the walk the empty test files `website/data/marketplace/private-mcps.json`, `website/data/marketplace/downloaded.json` and the empty staging and skills-downloaded folders were removed, so the data folder is back to `cache.json` only as found.

## Files changed

`website/market.js`, `website/index.html`, `website/styles.css`, `scripts/mcp_market.py`, `scripts/website_service.py`, `scripts/pass138c_test.py`, `scripts/qa_pass141e_marketplace.py` (new), `vault/60 Website/MCP Tool Servers.md`, `vault/60 Website/Skills.md`, `GamePlan/README.md`, `GamePlan/141e-marketplace-tabs.md`.

Commit: local only, not pushed.
