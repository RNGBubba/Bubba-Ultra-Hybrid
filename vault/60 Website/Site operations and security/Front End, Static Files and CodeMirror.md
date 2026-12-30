# Front End, Static Files and CodeMirror

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3.
Folder: `60 Website\Site operations and security\`.

The website page is plain HTML, CSS and JavaScript served from the `website` folder. HTML builds the page, CSS sets its look and JavaScript adds its behaviour. There is **no build step**: the browser loads the files as they are on disk. SVG is a vector image format used for the icons. This note maps those files, their loading order and the bundled editor. The page shell is `website/index.html`, the main logic is `website/app.js`, and the editor is CodeMirror 6 in `website/vendor/codemirror.bundle.js`.

## The static files

Sizes below are live bytes measured on 2026-12-30. They change as passes add code, so treat them as a dated snapshot, not a fixed rule.

| File | Purpose | Bytes |
| --- | --- | ---: |
| `website/index.html` | Page shell: top bar, tab panels, forms, SVG icons inline in the page. | 187,486 |
| `website/app.js` | Page logic: tabs, chat, coding, models, settings, fine-tuner and benchmark cards. | 712,479 |
| `website/styles.css` | Base page styles, light and dark variables and layout breakpoints. | 232,168 |
| `website/favicon.svg` | Local ledger mark. | 505 |
| `website/market.js` | Marketplace browser logic for skills and MCP servers. | 36,549 |
| `website/theme-boot.js` | Early theme script that sets the saved theme before first paint. | 3,630 |
| `website/theme-editor.js` | Theme editor logic for Settings > Appearance. | 51,734 |
| `website/vendor/codemirror.bundle.js` | CodeMirror 6 editor bundle served same origin. | 603,247 |
| `website/vendor/LICENSES.txt` | Licence texts for the bundled editor and vendor files. | 38,848 |

The 7 top-level files sum to 1,224,551 bytes. The 9 tracked website files sum to 1,866,646 bytes.

## Page shell and load order

`website/index.html` holds the top bar with a **Home** link and five numbered tabs (01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings). Only the active tab panel is visible; inactive panels stay in the page so status refresh and chat state keep working. Old links such as `#folders`, `#finetune` and `#benchmarks` open the matching Settings section. The page has no external URLs, no external fonts and no inline script handlers.

The load order in `index.html` is:

1. `theme-boot.js` in the head, so the saved theme mode is known before paint.
2. `styles.css`, then the active theme CSS link that the server injects before `</head>` (see [[Appearance, Theme Schema and Editor]]).
3. At the end of the body: `vendor/codemirror.bundle.js`, `app.js`, `market.js` and `theme-editor.js`.

The strict Content-Security-Policy from `scripts/website_service.py` allows scripts and styles only from this site (`script-src 'self'`, `connect-src 'self'`; styles allow inline style attributes for live layout). The page must not add an external script, stylesheet or font.

## How the page scripts split work

- `app.js` owns the tab router (`data-page` on the root element follows the tab hash), the shared state, status polling, chat and coding panels, model pickers, settings forms, the fine-tuner and the benchmark cards. It calls the `/api/...` routes with `fetch`.
- `market.js` drives the Skills and MCP marketplace tabs. It uses the marketplace and private-entry routes.
- `theme-editor.js` builds the Appearance editor controls from `GET /api/themes` and previews theme changes through the page CSS object model, never raw text in a stylesheet.
- `theme-boot.js` reads `data-theme-active` and `data-theme-mode` from `<html>`, so a fresh browser with no saved choice shows the theme's saved light or dark set.

## CodeMirror bundle and licence

The code editor in 02 Coding and in file preview panels is CodeMirror 6, bundled into one file at `website/vendor/codemirror.bundle.js` and served same origin (no network call). It exposes `BubbaCM`. The bundle covers JavaScript and TypeScript, Python, Markdown, JSON, CSS and HTML. If the bundle fails to load, the page falls back to a plain text box with line numbers and Tab handling. The licence texts for the bundle and vendor files are in `website/vendor/LICENSES.txt`; the CSP stays the same.

## Worked example: follow a tab click

1. The user clicks **02 Coding**. The hash changes and `app.js` sets `data-page="coding"` on the root element.
2. `styles.css` shows the coding panel and the theme CSS block for `data-page="coding"` applies any page override.
3. `app.js` calls `GET /api/coding/projects` and `GET /api/coding/state` through the local site on 8089.
4. `Handler.do_GET` in `scripts/website_service.py` matches the route and returns JSON with `no-store`.
5. `app.js` draws the project list and file tree. A file click opens CodeMirror via `BubbaCM`.

```
GET / -> index.html
        |
        +--> theme-boot.js (head)
        +--> styles.css + /theme-css/<hash>.css (after styles.css)
        +--> body end: codemirror.bundle.js -> app.js -> market.js -> theme-editor.js
        |
        v
app.js tab router (data-page) -> fetch /api/... on 127.0.0.1:8089
        |
        v
JSON reply (no-store) or NDJSON stream drawn in the open panel (NDJSON: one small JSON object per line)
```

## Links

- Hub: [[Trainer Website]]
- Siblings: [[Website Service Architecture]], [[Website Config, Data Folders and Privacy]], [[Website Request Guards and API Surface]], [[Website QA and Browser Testing]], [[Website Troubleshooting and Recovery]]
- Related: [[Appearance, Theme Schema and Editor]], [[Coding Workspace]], [[Chat Loop and Streaming]], [[API and Route Reference]], [[Words - Website, Chat and Coding]], [[Index]]
