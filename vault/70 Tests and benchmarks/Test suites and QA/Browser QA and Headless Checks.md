# Browser QA and Headless Checks

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `70 Tests and benchmarks\Test suites and QA\`.

**Browser QA** means real page checks in an automated browser. **Headless** means the browser runs with no visible window and a script drives it. The script opens the local site, clicks controls, types text, reads the page and saves screenshots and a JSON result. A **console error** is an error the browser reports for the page script; a passing walk expects zero. The hub is [[Benchmarks]]. How to run light suites safely is in [[Test Suites and How to Run Them]].

## The QA script family

The `scripts\` folder holds the browser walk scripts. They share a pattern: a temporary or copy-port stack, no model load, a fixed viewport, light and dark themes, and a JSON result.

| Script | What it checks |
| --- | --- |
| `qa_132c_theme_browser.py` | Theme editor and theme fixes in a real browser on a copy port. |
| `qa_137_look_browser.py` | The look pass sweep: pages, tabs, widths, light and dark. |
| `qa_139_coding_browser.py`, `qa_140_browser.py`, `qa_141_browser.py` | Coding page, model ids and modes, agents and compact chat walks. |
| `qa_139b_mcp_market.py`, `qa_pass141e_marketplace.py`, `qa_pass141g_skillsllm.py` | MCP and Skills marketplace tabs, search, and the SkillsLLM source. |
| `qa_142e_browser.py` to `qa_142h_browser.py` | Markdown replies and copy, edit and branches, message queue and pins, attachments. |
| `qa_142i_fixes_browser.py` | The five fixes from user-test rows 12 to 27. |
| `qa_142k_fresh_clone_browser.py` | Fresh clone site: six ports, Home overview, tabs, theme switch, seven Settings pages. |
| `qa_142r_browser.py`, `qa_142w_browser.py` | Skill upload and trashcan delete; the release-gate browser walk. |

## Ports, data and cleanup

- QA runs on a **copy port block** outside 8080 to 8090. The look pass used ports 18080 to 18092; the usual pattern is a block from 18080 up. Copy ports keep the live stack and the owner data safe.
- The script points the website at a temporary data folder and a temporary config, then removes them on exit. It never writes to `website\data\`.
- A **fake CDP helper** is `scripts\browser_fake_cdp.py`. It speaks enough of the Chrome DevTools Protocol for `scripts\browser_service_test.py` to test open, read, click, type, screenshot and back without a real browser.
- A **fake FreeDive helper** is `scripts\freedive_fake_helper.py`. It lets the computer-use tests run with no screen and no real input.
- Screenshots and JSON results go under the logs folder, which is local only. Check that no temp folder is left behind after a failed run.

## Viewports, themes and screenshots

The look pass used a fixed set of sizes: 1920x1080 desktop, 1366x768 laptop and 390x844 phone, each in light and dark. It produced 198 screenshots from 33 page areas. A passing sweep expects 0 overflow, 0 clipped controls, a minimum contrast ratio of 4.84:1 and 0 console errors. Theme tests also check the contrast rule of 4.5:1.

## Worked example: run one browser walk

The fresh clone walk checks a running site on the default ports. Its header says it drives `http://127.0.0.1:8089` in a real headless browser with no model load and no GPU work. It checks:

1. All six stack ports answer `/health` with HTTP 200.
2. The site opens on the Home overview and shows the tabs Home, 01 Chat, 02 Coding, 03 Models, 04 Agents and 05 Settings.
3. Clicking 01 Chat opens the Chat panel.
4. A theme switch loads and changes the resolved theme.
5. The Settings tab opens and each of the seven page sections expands.
6. The page reports zero page, script or console errors.

Run the script from the project root:

```
python -B scripts/qa_142k_fresh_clone_browser.py
```

Read the JSON result under the logs folder. It lists each check and the console error count. Read the screenshots in the `142k` folder under the QA screenshot folder. The pass 142k record reports 11 of 11 checks with 0 console, page or script errors at 1366x768.

## What a browser walk proves and what it does not

- It proves the real page scripts run, the controls work, the page fits the viewport and the console stays clean.
- It does not prove a model answer is correct. Model chats in a walk use a stub or a dry run unless the pass says it loaded a real model.
- It does not replace the unit tests. The light feature suites cover route guards, validation and saved files; the browser walk covers the page.

## How to add a QA script

1. Start the website on a copy port with a temporary config and data folder.
2. Drive the page in headless Chromium with a fixed viewport and both themes.
3. Assert the visible result and collect console and page errors.
4. Save the JSON result and the screenshots under the logs folder.
5. Add the script to this table, to [[Regression Map and Test Evidence]] and to the pass report.
6. If the script checks a fake browser or fake helper, reuse `browser_fake_cdp.py` or `freedive_fake_helper.py`.

## Limits

- A real Linux or macOS browser run was not done. The scripts ran on Windows with a installed Chromium-based browser.
- Browser QA needs the page assets and the service; a docs-only pass does not run it.
- Screenshots are not part of the vault. Only the results and the script names are recorded here.

## Links

- Glossary: [[Words - Training, Benchmarks, Safety and Release]]

- Hub: [[Test Suites and How to Run Them]]
- Siblings: [[Regression Map and Test Evidence]], [[Vault Check and Doc Truth]]
- Related: [[Benchmarks]], [[Website and Launcher Proofs]], [[Trainer Website]], [[Built-in Browser]], [[Website QA and Browser Testing]], [[Script Catalog - Tests, QA and Proofs]], [[Index]]
