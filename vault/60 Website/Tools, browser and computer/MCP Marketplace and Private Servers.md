# MCP Marketplace and Private Servers

Status: written 2026-12-30 for vault batch 3. Level: User. Path: P2.
Folder: `60 Website\Tools, browser and computer\`.

Settings > MCP has two tabs: **Current** and **Marketplace**. Current holds the servers already set up on this PC and the private local entries. Marketplace holds the merged public list from two sources. Read [[MCP Tool Servers]] for the hub and [[MCP Setup, Tools and Safety]] for adding, testing and approving one server.

## Two public sources

`scripts/mcp_market.py` merges two sources into one cached list:

| Source | Address | Notes |
| --- | --- | --- |
| Official MCP Registry | `GET /v0.1/servers` | No key. CC0 1.0. Records are marked as the registry source. |
| mcpHQ | `https://mcphq.org/api/servers.json` | MIT. Every mcpHQ card shows credit and a link back to its repository. |

Records are cached in `website/data/marketplace/cache.json` for one hour by default. An explicit refresh (`refresh=1`) or a search after the cache expires does a full crawl of up to `sync_max_pages` pages of 100 and sets the `updated_since` watermark for later syncs. Retries use backoff and do not retry 4xx errors. Records with `status: deleted` are dropped. Queries under 3 characters never send `search` to the registry and use cached or mcpHQ results only.

## Search, cards and Get/Setup

The Marketplace search box filters the cached public list in the browser as you type. It matches name, description and tags, ignores case, and every word must match. A plain count shows the matches out of the total. The Clear button and Escape empty the box. The result list scrolls inside a fixed-height box so the page does not grow with the list.

Each card shows name, description, author or publisher, repository link, and whether the server needs a key or a command. **Get/Setup** opens the server's own page in the browser and shows a copyable setup guide for Settings > MCP. It never installs, runs or connects anything. The card says plainly that the user finishes the install on that page.

If the registry is not reachable, a plain notice says so and says that this computer's servers still work. Cached rows, mcpHQ rows, local servers and private entries keep working. A malformed answer gets the same plain notice.

mcpmarket.com has no public catalogue API and its terms forbid redistribution, so the app only opens a server's own page there and never scrapes it or hides its bot check. Glama is off; the `marketplace.glama_enabled` setting is the clean place to add it later.

## Current and private entries

The app's own servers come from `website/data/mcp/servers.json` (env values blanked). Private entries live in one local file, `website/data/marketplace/private-mcps.json`, and are marked **"Never uploaded"**. They never merge into the public list and never appear in the public cache. Each private entry can hold:

- `id` and `name`; the id is a short lowercase slug;
- `kind`, `command`, `args`, `folder` or `url`, so you can note how the server runs on this PC;
- `key`, shown masked (for example `••••1234`) and never written to logs.

Private entries can be saved and deleted from the list. A bad id or a name that does not start with a letter gets a plain error. Deleting one private entry leaves the other servers, the public cache and the configured servers unchanged.

## Routes and pass 139b fix

| Route | Purpose |
| --- | --- |
| `GET /api/mcp-market/search` | Search the merged public list with `q`, `cursor`, `limit` and optional `refresh`. |
| `GET /api/mcp-market/list` | Read the merged public cache, with optional refresh. |
| `GET /api/mcp-market/this-computer` | Configured servers plus private entries. |
| `POST /api/mcp-market/private` | Save or update one private entry. |
| `POST /api/mcp-market/private/delete` | Delete one private entry. |

`website/market.js` first started the MCP Marketplace tab with a call to a missing loader name, so the panel never filled and the console logged an error on every page load (pass 139b). The call now awaits `mcpMarketLoad('', {})`, so the cached list shows at once and Search works. The fix also added a test that checks the marketplace script calls only helpers it defines.

## Worked example

Browse the catalog and add a private entry:

1. Open Settings > MCP > Marketplace. The cached list shows at once. Type `weather` in the search box; the count updates and cards from the registry and mcpHQ show.
2. Press **Get/Setup** on one card. A new tab opens the server's own page. Copy the setup guide and use it in Settings > MCP to add the server as one of your own (see [[MCP Setup, Tools and Safety]]).
3. Switch to the **Current** tab. In the private entry form enter the name `Home Files`, a folder on this PC and a key if the server needs one. Press Save. The entry shows with the never-uploaded mark and the masked key.
4. Press Delete beside that private entry. It is removed from the local file only.

```text
Marketplace tab --> GET /api/mcp-market/search or /list
                      |-- cache website/data/marketplace/cache.json (1 hour)
                      |-- Official MCP Registry (no key, CC0 1.0)
                      +-- mcpHQ static list (MIT, credit on each card)
                   --> cards --> Get/Setup opens the server page and a setup guide

Current tab --> configured servers (website/data/mcp/servers.json)
                + private entries (website/data/marketplace/private-mcps.json)
                --> never uploaded, never merged into the public list
```

Source: `scripts/mcp_market.py`, `scripts/website_service.py`, `website/market.js`, `website/data/marketplace/`, `website/data/mcp/`.

## Links

- Parent hub: [[MCP Tool Servers]]
- Siblings: [[MCP Setup, Tools and Safety]], [[Tool Loop and Tool Services]], [[Browser Safety, Panel and Testing]], [[Skills Marketplace and SkillsLLM]]
- Related: [[Settings]], [[Trainer Website]], [[Token Usage Counter]], [[Words - Website, Chat and Coding]], [[Index]]
