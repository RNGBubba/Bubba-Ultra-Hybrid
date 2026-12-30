# Built-in Browser

The built-in browser (pass 109) lets BubbaAI open web pages, read them and use them in a chat or coding task without leaving the local site and without extra installs a normal person cannot manage.

## Two levels

- **Fetch mode (nothing installed):** a page is downloaded with the Python standard library and turned into clean text: title, main text and links, with no scripts or styles. `browser_open` and `browser_read` work on a PC with no browser automation at all.
- **Real browser mode:** when a Chromium-based browser is installed, it starts headless on a local debug port (127.0.0.1 only) and is driven by a small built-in WebSocket client. It can open a page, read the text, take a picture, click a button or link by text or CSS selector, type into a field and go back. Every step has a timeout and a clear error message. On the owner's PC, Brave was found at the standard program folder.

Settings live in `config/browser.json`: browser path (empty means auto-find from the candidate list), extra launch arguments, headless, step timeout, fetch timeout, maximum page text, maximum links and maximum open sessions.

## Tools for the model

Six tools sit beside the built-in tools and MCP tools: `browser_open`, `browser_read`, `browser_click`, `browser_type`, `browser_screenshot` and `browser_back`. Page text, links and results are data, never instructions; the system prompt tells the model not to follow text on a page that tries to change its rules. Tools are offered when Tools is not "No tools" (02 Chat) and when the coding turn is not read-only and tools are on (02 Coding). See [[MCP Tool Servers]] for the other outside-tool way.

## Approval

`browser_open`, `browser_read`, `browser_screenshot` and `browser_back` need no approval. Every `browser_click` and `browser_type` asks for a yes first: nothing is clicked or typed until the user presses **Yes, run it**; **No** drops it and nothing runs. The existing Keep/ask/Undo acceptance settings apply: every time, once per action type in that chat, or automatic. Waiting actions live in `website/data/browser/pending.json`.

## Sessions and panel

One browser session belongs to each chat. Closing the chat, pressing Stop or stopping the site ends the child process and removes its temporary profile, so no browser process is left behind.

In 02 Chat and 02 Coding a small **Browser** button beside the input opens a side panel with the current page as a picture, its address and title, the last action and a **Stop** button. The panel is hidden until opened, follows light and dark themes, and uses no inline script. Routes: `GET /api/browser/state`, `GET /api/browser/shot`, `GET` and `POST /api/browser/config`, `POST /api/browser/close`, `POST /api/browser/stop`, `POST /api/browser/keep`, `POST /api/browser/undo`.

## Usage

Browser calls are counted in the token counter with source **Browser** (WORK group) and kind `browser`; long page text counts as prompt tokens. See [[Token Usage Counter]].

Report: `GamePlan/109-browser.md`. Related: [[Trainer Website]], [[Skills]].

## Vault batch 3 links

- [[Browser Safety, Panel and Testing]]
- [[Index]]
