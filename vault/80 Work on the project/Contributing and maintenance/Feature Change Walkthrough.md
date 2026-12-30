# Feature Change Walkthrough

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3 and P4.
Folder: `80 Work on the project\Contributing and maintenance\`.

This note walks through one small website feature change from first read to commit. It uses the **pinned folders** change from pass 142g as the real example. That pass lets a user pin a project or chat folder in the history list, saves the pin in `website\data\coding\projects.json`, and adds the route `POST /api/coding/projects/pin`. The report is `GamePlan\142g-qol-3.md`. This is a guide to the pattern, not a request to build a new feature.

## The parts of a website feature

A website feature has six parts. Each part has one home.

| Part | Home | Example from pass 142g |
| --- | --- | --- |
| Choice and limits | `config\website.json` or a feature config under `config\` | The pin state is per project; the rule lives in the website service. |
| Server route | `scripts\website_service.py` class `WebsiteService`, with `do_GET` and `do_POST` | `POST /api/coding/projects/pin` handles the pin action. |
| Saved data | `website\data\<feature>\` (never served, never in git) | `website\data\coding\projects.json` holds the project list and pins. |
| Page markup | `website\index.html` | History row menu and pinned row markup. |
| Page logic and style | `website\app.js`, `website\styles.css` | Pin and Unpin handlers, pinned-first order, row style. |
| Tests | `scripts\<feature>_test.py`, `scripts\pass*_test.py`, `scripts\qa_*_browser.py` | `scripts\pass142g_test.py`, `scripts\website_history_test.py`, `scripts\qa_142g_browser.py`. |

## Step by step

1. **Read and back up.** Read [[Chat History, Projects and Pins]], [[API and Route Reference]] and `GamePlan\142g-qol-3.md`. Check `git status`. Run `python -B scripts\backup.py --label "pre-pin-change"` and wait for `RESULT: PASS`.
2. **Decide the config and limits.** If the feature has a tunable value or a cap, put it in a tracked config file with a plain key name. Never hard-code a personal path or a drive letter. If no value is tunable, do not add a config key.
3. **Add the saved data shape.** Choose a folder under `website\data\` and a small JSON file or JSONL file. The data folder is never served by the static file handler and is never committed. Write through a temporary file and replace, so a crash cannot leave half a file.
4. **Add the route.** In `scripts\website_service.py`, add the route path and handler. The shared request guard in `scripts\service_guard.py` already checks the Host header, the same-origin Origin header, the JSON Content-Type and the body cap. A POST must return a plain JSON error with a useful message on a bad body. A route that only reads uses GET. Keep the route under the `/api/...` family that owns it.
5. **Add the page code.** Put markup in `website\index.html`, behaviour in `website\app.js` and style in `website\styles.css`. The page must stay same-origin only: no inline scripts, no inline event handlers and no external links or CDNs. Load state with a GET call and save with a POST call. Show a plain error in the page when the route refuses.
6. **Add tests.** Add a unit-level check in a `*_test.py` or `pass*_test.py` script that starts the real handler on a temporary port with a temporary data folder and fake tool servers. Add a check to the nearest shared test script if the change touches a shared list or order. Add a browser walk under `scripts\qa_*.py` when the page changes. Run them and keep the evidence.
7. **Write the docs in the same pass.** Update the feature note, the hub (for the website, [[Trainer Website]]), [[Index]], the right reading path and the right domain glossary. Add a dated row to [[QoL and Release Log]]. Link every new note in both directions.
8. **Run the checks and commit.** Run the vault check, the banned-name scan, the no-hard-coded-path test and the doc truth checks. Commit on `main` as MrBubba. Do not push.

## Worked example: the pin request path

The real request flow for a pin looks like this:

```
page row menu
   |  user clicks Pin
   v
website\app.js sends POST /api/coding/projects/pin (JSON body, same origin)
   |
   v
scripts\website_service.py WebsiteService.do_POST
   |  shared guard: Host, Origin, Content-Type, body cap
   |  handler checks the project id and the pin value
   v
website\data\coding\projects.json (temp file, then atomic replace)
   |
   v
JSON reply --> page moves the pinned row to the top
   |
   v
scripts\pass142g_test.py + scripts\qa_142g_browser.py prove the result
```

The exact body keys are defined by the handler in `scripts\website_service.py`. Read the handler before you send a request; never guess a field name.

## Annotated mini-feature plan

Before you edit, write a short plan like this:

- Goal: let the user pin a folder in the history list.
- Data: one pin flag per folder in `website\data\coding\projects.json`.
- Route: `POST /api/coding/projects/pin`, JSON body, guarded.
- Page: menu item, pinned-first order, Unpin action.
- Tests: unit test on a temporary port and temporary data folder, plus one headless browser walk.
- Docs: history note, hub, Index, reading path, glossary term "pinned folder".
- Risk: a wrong order could break the existing history list, so run the shared history test too.
- Not in scope: server sync, multi-user pins, an external account.

## What to watch for

- **CSP and same-origin:** the page runs with a strict content security policy. A new inline script or an external request fails the browser check.
- **Data folder safety:** never place a new file in `website\` root. The static handler serves that folder and blocks `website\data\`.
- **Temp ports:** a test must not use 8080 to 8090. Use a block from 18080 up and release it on exit. See [[Server and Ports]].
- **Clean temp data:** delete the temporary data folder at the end. A test must not touch the live `website\data\`.
- **Docs truth:** a new route belongs in [[API and Route Reference]] and a new script belongs in [[Script Catalog - Website and Features]].

## Links

- Glossary: [[Words - Website, Chat and Coding]]

- Hub: [[How a Pass Works]]
- Related: [[Trainer Website]], [[API and Route Reference]], [[Script Catalog - Website and Features]], [[Test Suites and How to Run Them]], [[Vault Maintenance and Style Guide]], [[Vault Rules - HARD]], [[Chat History, Projects and Pins]], [[Server and Ports]], [[Index]]
