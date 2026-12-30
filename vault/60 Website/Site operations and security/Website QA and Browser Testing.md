# Website QA and Browser Testing

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `60 Website\Site operations and security\`.

**QA** (quality assurance) means the checks that prove a website feature still works before a pass is called done. A **headless browser** is a browser that runs with no visible window. In this project a website QA script starts its own copy of the site on a temporary port and a temporary data folder, drives it with a headless browser or plain HTTP calls, and writes a JSON result plus screenshots. No model is loaded and no GPU work (work on the graphics card) runs.

## Temporary ports and data

Test copies must never touch the live site on 8089, the live data folder or the live ports.

- `service_guard.test_port_base()` asks the operating system for a free port, maps it into the 20000 to 48000 range and claims a block of ports with a lock file under `tmp/_test_port_claims`. The block moves the website and every service together.
- The environment variable `BUBBA_PORT_BASE` moves a whole stack copy to that block. `START.md` section 7b describes running a copy beside another stack.
- A test passes a temporary data folder and a temporary config copy, so chats, usage and settings in `website/data` stay untouched. `scripts/website_data_check.py` can prove the live folder is byte-for-byte the same after a test.

## Headless browser and fake helpers

Browser QA scripts use a real headless browser over a loopback debug port (a local port that only this PC can reach, using the browser debug protocol called CDP). The page is driven at desktop and phone widths, usually 1920, 1366 and 390 wide, in light and dark themes. Each run records console errors and page errors and fails on an unexpected one.

To keep QA light, the scripts use fake local helpers:

- `scripts/browser_fake_cdp.py`: a fake browser debug port for the built-in browser service.
- `scripts/freedive_fake_helper.py`: a fake FreeDive helper for computer-use checks.
- `scripts/mcp_fake_server.py`: a fake MCP tool server for MCP checks.
- A local fake chat-completions endpoint on this PC: chat and coding browser walks use it instead of a real model, so the page renders a reply with no GPU work.

## The browser QA scripts

The browser walks are named `qa_*.py`. Current examples include:

- `qa_142e_browser.py`: Markdown replies, copy buttons, model search and Stop at 1366 and 390 wide, with a fake chat endpoint.
- `qa_142f_browser.py`, `qa_142g_browser.py`, `qa_142h_browser.py`: edit/branches, message queue, attachments and related UI checks.
- `qa_142k_fresh_clone_browser.py`: fresh-clone walk that also checks the six stack ports answer `/health` and opens the site in a headless browser.
- `qa_142r_browser.py`, `qa_142w_browser.py`, `qa_137_look_browser.py`, `qa_132c_theme_browser.py`: skills upload and trashcan, start-up fixes, look pass and theme editor.

Feature tests live beside them as `website_*_test.py` (for example `website_theme_v2_test.py`, `website_settings_test.py`, `website_history_test.py`, `website_attachments_test.py`, `website_agents_test.py`, `website_skills_test.py`, `website_mcp_test.py`) and `pass*_test.py` (for example `pass142e_test.py` to `pass142h_test.py`, `pass142q_test.py`). Each QA run writes its screenshots and a JSON result under the `logs` QA folder. The JSON result holds one `checks` map, the screenshots list and the console error list.

## Worked example: run one browser QA script

1. Start the stack normally or start the test copy on a temporary port base.
2. Run one script, for example `python -B scripts/qa_142e_browser.py`. The script finds a free debug port, starts a headless browser, opens the site and runs its checks against the fake chat endpoint.
3. Read the JSON result file it writes. Each check is `true` or `false` with a short detail. The script fails on a false check or on an unexpected console error.
4. Look at the screenshots it names for the desktop and phone widths.
5. Stop the test stack. Check `scripts/website_data_check.py` if the run wrote near live data, and remove temporary folders under `tmp`.

## How to add a regression test

1. Add a light unit or HTTP test in `website_<feature>_test.py` that calls the route on a temporary port and data folder.
2. If the feature has a visible control, add a browser check in a `qa_*` script: one desktop width, one phone width, light and dark where colour matters, and the console error count.
3. Keep the test free of model loads: use a fake chat endpoint or a fake helper.
4. Record the result and the evidence path in the vault note for the feature the same pass.

## Flow

```
qa script (e.g. qa_142e_browser.py)
   |  temp config + temp data folder + claimed port block
   v
website_service.py copy (127.0.0.1:<temp port>)
   |  fake chat endpoint / fake CDP / fake FreeDive / fake MCP
   v
headless browser at 1366x768 and 390x844
   |
   v
JSON result (checks, screenshots, console errors) + screenshots
```

## Links

- Hub: [[Trainer Website]]
- Siblings: [[Website Service Architecture]], [[Front End, Static Files and CodeMirror]], [[Website Config, Data Folders and Privacy]], [[Website Request Guards and API Surface]], [[Website Troubleshooting and Recovery]]
- Related: [[Server and Ports]], [[Script Catalog - Tests, QA and Proofs]], [[Built-in Browser]], [[Chat Loop and Streaming]], [[Words - Website, Chat and Coding]], [[Index]]
