# Pass 141g - SkillsLLM live source inside the Skills Marketplace

Date: 2026-12-28. Branch `main`, local only, no remotes, not pushed.

## Backup before edits

`python -B scripts/backup.py --label "pre-141g"` -> **RESULT: PASS**.

- Destination: `E:\Bubba\backups\slot1\2026-12-28` (rotated oldest slot `slot1`, old date `2026-12-28` removed after verified copy).
- Backup size: 578 files / 29,790,709 bytes.
- Trees matched: vault 71 files / 2,193,621 bytes, scripts 397 files / 21,203,778 bytes, config 41 files / 194,522 bytes, website 68 files / 6,179,676 bytes.
- Backups total before: 253,648,489 bytes; after: 253,667,904 bytes; hard cap 429,496,729,600 bytes (429,243,061,696 bytes left).

## Live request made before coding (2026-12-28)

One live request to the SkillsLLM search API:

`GET https://discover.skillsllm.com/api/v1/search?q=pdf&limit=2`

Answer: `HTTP/1.1 200 OK`, `Content-Type: application/json; charset=utf-8`, `Cache-Control: no-store`, `Date: Mon, 28 Dec 2026 23:57:09 GMT`. Exact body:

```json
{"snapshotUpdatedAt":"2026-12-28T06:25:02.375Z","skills":[{"slug":"scansci-pdf","name":"scansci-pdf","description":"用 DOI、arXiv 链接或文献清单批量下载可访问的论文 PDF，导出引用。Academic paper search, batch PDF download and citation export via MCP server, CLI or agent skill.","owner":"Rimagination","repoUrl":"https://github.com/Rimagination/scansci-pdf","skillsllmUrl":"https://skillsllm.com/skill/scansci-pdf","stars":1352,"category":"ai-agents","topics":["academic-papers","agent-skill","arxiv","citation-management","cli","doi","literature-search","mcp-server","pdf-downloader"],"securityStatus":"PASSED","lastSecurityCheck":"2026-12-21T11:31:36.641Z","catalogSyncedAt":"2026-12-27T09:54:07.187Z"},{"slug":"pdf-reader-mcp","name":"pdf-reader-mcp","description":"Give your AI agent eyes for PDFs — structured text, tables, OCR, visual evidence, and page-level citations via MCP. Native Rust, local-first.","owner":"SylphxAI","repoUrl":"https://github.com/SylphxAI/pdf-reader-mcp","skillsllmUrl":"https://skillsllm.com/skill/pdf-reader-mcp","stars":935,"category":"ai-agents","topics":["agent-document-twin","ai-agent","ai-tools","citations","document-intelligence","document-processing","evidence-first","llm-tool","mcp","model-context-protocol","ocr","pdf","pdf-intelligence","pdf-reader","pdf-to-markdown","rag","rust","trust-report","visual-evidence"],"securityStatus":"PASSED","lastSecurityCheck":"2026-05-08T05:59:12.289Z","catalogSyncedAt":"2026-09-21T08:33:11.044Z"}]}
```

After the code was wired, one live call through our route `GET /api/skills-market/llm-search?q=pdf&limit=20` on the fresh stack gave 20 results, snapshot `2026-12-28T06:25:02.375Z`, first card `scansci-pdf`, owner `Rimagination`, 1,352 stars, category `ai-agents`, security line `SkillsLLM catalog scan: 2026-12-21`, listing `https://skillsllm.com/skill/scansci-pdf`, repo `https://github.com/Rimagination/scansci-pdf`; the next call was `cached: true` with no new upstream call.

## What changed

- `scripts/skills_llm_market.py:209` `SkillsLlmMarket`: new read-only SkillsLLM client (standard library only). `scripts/skills_llm_market.py:347` `search` clamps `limit` to 1 to 20, never calls the service for a plain empty query, and caches each query for 60 seconds (`scripts/skills_llm_market.py:46` `CACHE_TTL_S`, up to 64 entries in memory). `scripts/skills_llm_market.py:135` `normalize_row` maps slug, name, owner, description (capped at 240 characters, `scripts/skills_llm_market.py:51` `MAX_DESCRIPTION_CHARS`), stars, category, topics, security line `SkillsLLM catalog scan` with the `lastSecurityCheck` date when present, and validated links. Unsafe links (`javascript:`, `data:`, `http:`, lookalike hosts) are dropped. `scripts/skills_llm_market.py:276` `_fetch` handles HTTP 400, 429 (one wait with `scripts/skills_llm_market.py:242` `_retry_wait`, capped at 3 seconds, then one retry; still 429 gives `scripts/skills_llm_market.py:62` `RATE_LIMIT_NOTICE` = "SkillsLLM is rate limiting us, try again in a moment. The curated list still works."), HTTP 5xx, timeouts, down and bad JSON with plain notices. Nothing is downloaded, installed, run or written to disk; there is no install path for remote skills.
- `scripts/website_service.py:121` `skillllm` import, `scripts/website_service.py:2076` `SkillsLlmMarket` instance, `scripts/website_service.py:3606` `skills_market_llm_search` wrapper, route `GET /api/skills-market/llm-search` at `scripts/website_service.py:8262`, and the route added to the `/api` endpoint list at `scripts/website_service.py:8541`. The route reads `q` and `limit` like the MCP market routes.
- `website/index.html:1773` `skills-curated-section` and `website/index.html:1779` `skills-llm-section`: the Skills Marketplace tab now has two sub-sections. The curated list keeps its existing ids and card rules; the SkillsLLM sub-section has `#skills-llm-status`, `#skills-llm-results`, and the credit line "Skill data from SkillsLLM" with a link to https://skillsllm.com at `website/index.html:1783` `skills-llm-credit`. Counts are labelled `Curated list:` and `SkillsLLM:`.
- `website/market.js:345` `renderSkillsMarket`, `website/market.js:371` `skillsMarketApplyFilter`, `website/market.js:379` `skillsMarketSearchNow`: one search box filters the curated list as before and schedules the SkillsLLM search (350 ms debounce; Search button and Enter run it at once). `website/market.js:601` `skillsLlmScheduleSearch` clears and never fetches for an empty query; Clear and Escape reset both lists. `website/market.js:556` `skillsLlmLoad` ignores out-of-date answers and never throws; the curated list stays visible during a slow or failed SkillsLLM call. `website/market.js:521` `renderSkillsLlm` shows the plain notice in the panel on 429, down, slow or bad answer. `website/market.js:485` `skillsLlmCard` shows name, owner, description, stars, category, the security line, and two buttons only: "Open SkillsLLM listing" and "Open GitHub repo"; `website/market.js:478` `skillsLlmLinkOk` allows only https skillsllm.com and github.com links. All API text is set with `textContent` (never `innerHTML`), so the browser escapes it for HTML and no markup or link is built from API text.
- `website/styles.css:3490` `market-count-for`, `website/styles.css:3491` `skills-llm-results`: the SkillsLLM box has the same fixed-height inner scroll as the MCP and curated boxes; the tab row and search row stay sticky.
- `scripts/pass138c_test.py:957`: one existing date check compared the UTC download date from `_iso_day` with the local date; it failed for the first time right after the UTC day rolled over. Changed it to `datetime.now(timezone.utc)` so it matches the UTC date the app uses. No check was deleted or weakened.
- New `scripts/pass141g_test.py` (24 checks) with a fake local SkillsLLM server, no dependence on their live service, and a Node harness for the card and search behaviour. New `scripts/qa_pass141g_skillsllm.py` for the live browser walk.

## Tests

Run results for the whole named suite set are in the final run output of this pass. The new test checks:

- good result mapping (name, owner, description, stars, category, security line with and without date, credit, both links);
- hostile text cleaned and capped, unsafe links dropped, front-end card escaped as text with zero anchors and only two buttons;
- empty query never calls the service (unit and route);
- limit clamp to 20 (50, 100, 20, 7, 0, -5, "abc");
- HTTP 400 plain notice; HTTP 429 waits once and retries once, then the exact notice; retry once then good result; service down, slow and bad JSON notices;
- 60 second cache hit per query, cache age, separate query fetch and expiry;
- curated list still works after SkillsLLM calls;
- no install path: module has no process, shell or file-write calls, route writes nothing into `skills-downloaded`, `downloaded.json` or staging, records carry `never_installs` and `never_runs`;
- route in `/api` endpoint list; one slow SkillsLLM call does not block the curated route;
- front-end Node harness: both counts labelled, Clear and Escape reset both lists, notice shown with curated list still working.

Shared check update: `scripts/finetune_bench_test.py` `site_external_urls` now allows the exact `https://skillsllm.com` credit link in `website/index.html`, with self-tests showing lookalike hosts (`skillsllm.com.example.com`) and extra paths (`/skill/pdf`) still fail. Reason: the old no-external-link guard was written before this live source, and the owner asked for a credit link to skillsllm.com. No other external link is allowed.

## Live browser walk

Stack stopped with `python -B scripts/stop_bubba.py` (`Stop verified: ports 8080, 8084, 8085, 8086, 8087, 8088, 8089, 8090 are closed`, exit 0) and started fresh with `python -B scripts/start_bubba.py --no-browser` (memory, jspace, graph, website, freedive and llama-swap started, exit 0). Left running at the end.

Script: `python -B scripts/qa_pass141g_skillsllm.py` -> exit 0, JSON `logs/pass141g-browser.json`, screenshots in `logs/qa/pass141g/`.

Exact search strings and counts at all three sizes:

| Step | 1920x1080 | 1366x768 | 390x844 |
| --- | --- | --- | --- |
| `pdf` (live SkillsLLM search) | Curated list: `0 of 5 result(s).` (0 cards); SkillsLLM: `20 result(s).` (20 cards); first card `scansci-pdf` | same | same |
| First SkillsLLM card | Owner: Rimagination; Stars: 1,352 · Category: ai-agents; `SkillsLLM catalog scan: 2026-12-21`; buttons "Open SkillsLLM listing" and "Open GitHub repo"; 0 links on the card | same | same |
| Credit line | "Skill data from SkillsLLM." with link `https://skillsllm.com/` | same | same |
| Scroll SkillsLLM box to end | box 520 px, scrollHeight 4,339, scrollTop 3,819, atEnd true, page did not grow; box width 1,286 px, no sideways scroll | box 461 px, scrollHeight 4,339, scrollTop 3,878, atEnd true; box width 1,269 px | box 506 px, scrollHeight 5,676, scrollTop 5,170, atEnd true; box width 330 px inside 390, no sideways scroll |
| Tabs and search row | both sticky; both result boxes `overflow-y: auto` | same | same |
| Open listing in new tab and close | real new tab opened `https://skillsllm.com/skill/scansci-pdf`, closed; original page kept `pdf` and 20 cards | same | same |
| Clear | box empty; Curated list `5 of 5 result(s).`, 5 cards; SkillsLLM `Type a keyword to search SkillsLLM.`, 0 cards | same | same |
| `osw` (curated filter) | Curated list `1 of 5 result(s).`, card "One-line simple answer (osw)"; SkillsLLM showed `Searching SkillsLLM...` when Escape was pressed | same | same |
| Escape | box empty; Curated list `5 of 5 result(s).`, 5 cards, 4 Download buttons plus the code-only card; SkillsLLM `Type a keyword to search SkillsLLM.`, 0 cards; curated credit line present | same | same |
| Console errors | 0 page errors, 0 CDP exceptions, 0 error log entries | 0 | 0 |

Screenshots (all in `logs/qa/pass141g/`):

- 1920x1080: `141g-1920x1080-skillsllm-pdf.png`, `141g-1920x1080-skillsllm-scrolled.png`, `141g-1920x1080-skillsllm-cleared.png`, `141g-1920x1080-skillsllm-curated.png`.
- 1366x768: `141g-1366x768-skillsllm-pdf.png`, `141g-1366x768-skillsllm-scrolled.png`, `141g-1366x768-skillsllm-cleared.png`, `141g-1366x768-skillsllm-curated.png`.
- 390x844: `141g-390x844-skillsllm-pdf.png`, `141g-390x844-skillsllm-scrolled.png`, `141g-390x844-skillsllm-cleared.png`, `141g-390x844-skillsllm-curated.png`.

After the walk `website/data/marketplace` still held only `cache.json`; no `skills-downloaded` folder and no `downloaded.json` were created.

## Files changed

New: `scripts/skills_llm_market.py`, `scripts/pass141g_test.py`, `scripts/qa_pass141g_skillsllm.py`, `GamePlan/141g-skillsllm-marketplace.md`.
Edited: `scripts/website_service.py`, `website/index.html`, `website/market.js`, `website/styles.css`, `scripts/pass138c_test.py` (UTC date fix), `vault/60 Website/Skills.md`, `GamePlan/README.md`.
`README.md` stays 77 lines; no banned name is used; not pushed.

Commit: local only on `main` in the existing message style, not pushed.
