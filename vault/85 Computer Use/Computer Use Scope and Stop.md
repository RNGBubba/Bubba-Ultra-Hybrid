# Computer Use Scope and Stop

Part: Computer Use. Folder: `85 Computer Use\`.

This note covers the wrapper that lets the site call the optional FreeDive helper: the bridge, the stop contract, the deny list, approval and the manual checklist. Feature view: [[FreeDive Computer Use]].

## Shape of the wrapper

- `scripts/freedive_service.py` is a loopback-only HTTP service on a guarded port from `config/freedive.json` (`portCandidates` 8090, 8091, 8092; fixed stack ports 8080 and 8084 to 8089 are refused). Every route except `GET /health` needs the per-run token from `data/freedive/service-token.txt` in the `X-Bubba-Token` header. The token is never logged or shown in the page.
- `scripts/freedive_helper.py` runs under FreeDive's own runtime Python and speaks one JSON request per line on stdin. It uses FreeDive's `mss` capture, `Executor` and `live_backend`. No app window, no MCP, no Rust client.
- `scripts/freedive_bridge.py` is embedded in the website service. It owns the off-by-default toggle, the every-time consent and whole-screen consent, the private deny list, approval modes and the pending list. `orchestrator_hook` is reserved for a later pass; this pass does not call FreeDive's planner.
- Five acting/seeing tools are offered to the model while the toggle is on: `freedive_screenshot`, `freedive_click(x, y)`, `freedive_type(text)`, `freedive_key(name)` and `freedive_open(app or url)`, plus `freedive_stop`. The 02 Chat tab and 03 Coding tab both attach them when FreeDive is on. A pending action appears in the reply and, when a project is linked, in the project Change log as a `freedive` row with Keep and Undo.
- The model picker in each composer row picks which model runs the chat and the FreeDive tools: Auto, a local model or an endpoint. Tokens for model calls are counted in the same usage totals. The reply meta line lists `computer use: freedive_...` when a tool ran.

## Stop contract

1. The bridge asks the service to stop.
2. The service sends `{"op":"stop"}` to the helper.
3. The helper calls `executor.release_all()`, checks that no keys or mouse buttons remain held, and replies with the released list and `confirmed: true`.
4. Only after that reply does the service terminate the helper process.
5. The bridge sets the toggle off and returns `stopped`, `confirmed`, `released` and a plain message. If the release did not confirm, the stop reports the error instead of claiming success.

The raw app hard-killed its client without releasing input first. This wrapper owns the release-first stop. Esc twice on the page calls the same stop.

## Deny list

The list is in `private/computer-scope.json` (private, not tracked, never copied into a public file). The bridge, the service and the helper each read it at run time. A request whose text names a protected drive or folder is refused with `blocked by the deny list: the request names a protected place.` and no helper call is made. This is a text filter, not a lock. The page gets folder names only from `GET /api/computer/scope` at run time.

## What is not local-only

BubbaAI's own models and services stay on `127.0.0.1`. While FreeDive is on, screen pictures and requests go to the AI service chosen in FreeDive; a safety-check vendor or cloud voice may also receive data. The site says so in the consent box, the `LOCAL ONLY*` badge title and the footer.

## What is proven with the fake helper and what needs real hands

`scripts/freedive_test.py` (14/14 checks) proves with `scripts/freedive_fake_helper.py`, no screen and no real input: toggle off blocks every call and starts nothing; consent is required; offline returns a clear `FreeDive is off` error; a screenshot returns an id, URL and JPEG bytes; click and type reach the helper with exact coordinates and text; ask/ask_once/auto approval; deny list in bridge, service and helper; stop releases held keys and confirms; the real helper without the runtime fails plainly; nothing writes under the real user profile or outside the configured data folder; licence hash and config safety; guarded port and one session; site wording.

Not proven here: the real FreeDive runtime and its pinned wheels are not installed in this repo or on the build PC, and no real mouse, click, screen capture or FreeDive window was used. That needs the owner's hands on the real PC. Checklist: `GamePlan/104-manual-checklist.md`.

## Links

[[FreeDive Computer Use]] · [[Trainer Website]] · [[Coding Workspace]] · [[Words List]] · [[Index]] · [[Start Here]]
