# Skills Marketplace and SkillsLLM

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `60 Website\Agents and skills\`.

Settings > Skills has two tabs: **Current** and **Marketplace**. Current holds the skills already installed or saved on this PC: the built-in and own skills, the downloaded skills and the private local list. Marketplace holds two sub-sections: the curated shipped list and **SkillsLLM**, a live public skills catalog. Read [[Skills]] for the file format and [[Skills Library, Upload and Trashcan]] for local skills and upload.

## The curated list

The curated list is the tracked file `config/skills-marketplace.json`. It ships with 5 entries, each from a licence-clear public source pinned to a commit, so the tab works offline. Each entry carries its name, title, description, author, licence, required credit line, version, commit, tags, what it needs and its file URLs. One entry needs code (`has_code: true`); it shows **Has code, not saved** with a link to its source page instead of a Save flow.

The Marketplace search box filters the curated list in the browser as you type. It matches name, description and tags, ignores case, and every typed word must match. A plain count shows the matches out of the total. The Clear button and the Escape key empty the box. The result list scrolls inside a fixed-height box so the page does not grow with the list.

## Rules before anything is saved

`scripts/skills_market.py` applies these rules before it writes a downloaded skill:

| Check | Rule |
| --- | --- |
| File types | Plain files only: `.md`, `.txt`, `.json`, `.yaml`, `.yml`, `.csv`, `.pdf`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.svg`, `.docx`, `.xlsx`, `.pptx`. Code types such as `.exe`, `.bat`, `.cmd`, `.dll`, `.ps1`, `.sh`, `.py`, `.js` get **Has code, not saved**. |
| Tree | One folder with `SKILL.md` at its top; no absolute paths, no `..`, no backslashes, no symlinks; at most 3 folder levels. |
| Size | `SKILL.md` at most 512 KB, the whole skill at most 5 MB, at most 200 files. |
| Front matter | `name` (1 to 64 lowercase letters, digits or hyphens) must match the folder name; `description` is required (at most 1024 characters); `license` and `compatibility` show when present. |
| Record | A named author, source page URL, version or commit, and the download date are required. The SHA-256 hash of the file set shows on the confirm screen and stays in the local record. |
| Warnings | HTML comments, zero-width and bidi characters, `ignore previous instructions` lines, URLs in the body and `allowed-tools` asking for shell or write tools each add a warning. They need a second tick and click before Save. |

**Prepare** downloads the files to a staging folder and shows one confirm screen with name, author, description, file list, types, size and hash. **Save** writes the folder to `website/data/skills-downloaded/<folder>/` and the record to `website/data/marketplace/downloaded.json` only after the user presses Save. A name clash gets `-2`, `-3` and the saved `SKILL.md` `name:` line is changed to match the new folder; the record keeps both hashes. Built-in skills are never changed. The downloaded list has a Delete button. Nothing leaves the PC: no telemetry and no upload.

## SkillsLLM live source

The Marketplace also has a **SkillsLLM** sub-section. One search box filters the curated list in the browser and searches SkillsLLM through our own backend route `GET /api/skills-market/llm-search?q=...&limit=...`. Each count has its own label: `Curated list:` and `SkillsLLM:`. An empty query never calls the service.

`scripts/skills_llm_market.py` calls `https://discover.skillsllm.com/api/v1/search?q=...&limit=...` with no API key. The limit is clamped from 1 to 20. The answer is cached per query for 60 seconds in the website process, so repeat typing does not spend the 30 requests per minute rate limit. On HTTP 429 it waits once (backoff capped at 3 seconds) and retries once; if still rate limited it shows a plain notice and the curated list keeps working. A down, slow or unreadable service shows a plain notice instead of an error. One slow SkillsLLM call does not block the curated list.

Each SkillsLLM card shows name, owner, description, stars, category and a security line `SkillsLLM catalog scan` with the date from `lastSecurityCheck` when present. The credit line is `Skill data from SkillsLLM` with a link to https://skillsllm.com. Two buttons open the SkillsLLM listing or the GitHub repo in a new tab. The user finishes the install on that site: nothing is downloaded, installed or run, and nothing is written into the local skills folders from this source. Every API string is cleaned (control, zero-width and bidi characters removed) and capped (description 240 characters). Links are kept only when they are https URLs on skillsllm.com or github.com. The page renders every field with `textContent`, so the browser escapes it for HTML. Private local skills never upload and never appear in any public list.

## Routes and worked example

| Route | Purpose |
| --- | --- |
| `GET /api/skills-market/catalogue` | Curated list, optional `q` filter, downloaded list and this-computer list. |
| `GET /api/skills-market/llm-search` | SkillsLLM search with `q` and `limit`. |
| `GET /api/skills-market/this-computer` | Local built-in, own, downloaded and private skills. |
| `POST /api/skills-market/prepare` | Fetch one curated entry to staging and return its confirm data. |
| `POST /api/skills-market/save` | Save the prepared skill after the user confirms. |
| `POST /api/skills-market/discard` | Delete one staging folder. |
| `POST /api/skills-market/delete` | Delete one downloaded skill folder and its record. |

Worked example: open Settings > Skills > Marketplace and type `plain language` in the search box. The curated list narrows to the matching card. Press Prepare on the `osw` card, read the confirm screen and press **Save**. The card now appears in Current and in the downloaded list. Then type `review` in the same box: the SkillsLLM count updates and cards from the live catalog show with their security line. Open one card's listing button, install on that site if you want it, or press Delete on a downloaded card to remove it.

```text
browser search box
   |-- curated filter (in browser) --> config/skills-marketplace.json
   |-- SkillsLLM query --> GET /api/skills-market/llm-search --> server cache (60 s)
   |                                                           --> discover.skillsllm.com
   |                                                           --> cards (textContent only)
   v
Prepare --> staging --> confirm screen --> Save --> website/data/skills-downloaded/
                                           |          website/data/marketplace/downloaded.json
                                           +--> Discard removes staging only
```

Source: `scripts/skills_market.py`, `scripts/skills_llm_market.py`, `config/skills-marketplace.json`, `scripts/website_service.py`, `website/market.js`, `website/app.js`.

## Links

- Parent hub: [[Skills]]
- Siblings: [[Skills Library, Upload and Trashcan]], [[MCP Marketplace and Private Servers]], [[Agent Editor, Add and Delete]]
- Related: [[Settings]], [[Trainer Website]], [[Chat Loop and Streaming]], [[Words - Website, Chat and Coding]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]
