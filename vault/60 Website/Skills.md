# Skills

Skills are saved instruction packs the model loads when a task matches. They live as Markdown files under `website/data/skills/` (or the folder in `config/website.json` `skills.dir`), one folder per skill with a `SKILL.md` file, or a single `<id>.md` file.

## Format

- Front matter: `name`, `description` (one line), `keywords` (comma list), `enabled` (true/false), `builtin` (true/false).
- Body: Markdown instructions loaded into the system prompt when the skill attaches.

## Built-in starter skills

Six built-ins ship and seed on first run: Memory Use, Coding, Agentic Workflow, Sub-agents, Reasoning and Tool Use. They can be edited, disabled and reset to the shipped text; built-ins cannot be deleted. Users can add, edit, disable and delete their own skills.

## How a skill attaches

- **By hand:** type `/` in 02 Chat or 02 Coding. The command menu lists enabled skills with a Skills badge. Pick one to attach it to the next message; picked skills show as removable chips near the composer. Calling `/api/chat`, `/api/coding/chat`, `/api/agents/chat` or `POST /api/coding/mission/start` with `skills: ["id"]` attaches it directly.
- **By message:** the server matches the user message against skill names, descriptions and keywords before a chat or coding reply.
- Disabled skills never attach. The total attached to one message is capped by `skills.max_attach` in `config/website.json` (default 3); manual picks go first.
- The same path is used for 02 Chat, 02 Coding, missions, Agent Hub agent chats, local models and chat-completions compatible endpoints.

## Meta line and usage

- Reply meta line shows the attached skills with how each attached, for example `skills: Coding (auto), Memory Use (manual)`.
- Skill text is part of the system prompt, so prompt tokens include it. Usage rows from model calls carry `skills` (names) and `skill_source` (`manual`, `auto` or `manual+auto`).

## Manage in Settings

Settings > Skills lists every skill with a Built-in or Custom tag and On/Off state. The editor changes name, one-line description, keywords, Enabled and Markdown instructions. Buttons: Save, New skill, Reset built-in (built-ins only) and Delete (own only). Routes: `GET /api/skills`, `POST /api/skills`, `POST /api/skills/delete`, `POST /api/skills/reset`. Report: `GamePlan/107-skills.md`.

## Marketplace and Current (pass 138 part C, tabs and search pass 141e)

Settings > Skills has a **Current** tab and a **Marketplace** tab beside the existing list. Only one panel shows at a time. Current holds what is already installed or saved on this PC: the skill list and editor, downloaded skills, and local or private skills. Marketplace holds the public curated list. The last used tab stays selected while the page stays open (pass 141e).

- **Keyword search (pass 141e):** the Marketplace tab has a search box that filters the whole curated list in the browser as the user types. It matches name, description and tags, ignores case, and every word must match. A plain count shows the matches out of the total, for example `1 of 5 result(s).`. The Clear button empties the box and Escape clears it too. The shipped list, data source and cache format are unchanged. The result list has its own scrollbar with a fixed height of 60 percent of the window at most 520 px, and the tab row and search row stay sticky, so the page does not grow with the list.

- **Curated list:** the catalogue is the tracked repo file `config/skills-marketplace.json`, built from pinned MIT sources (a commit is in each raw URL), so the tab works offline. It filters by name, what it does and tags. Each card shows the licence, the credit line its source requires, the author and what the skill needs. The `web_search` object holds the label `Open a public skills directory` and the directory's own search URL template (`{query}` slot); the directory name and URL live in that data file only.
- **Rules applied before anything is written** (`scripts/skills_market.py`): plain files only (nothing runs, no installer, no hook, no network call from the skill at save); allowed types only (`.md`, `.txt`, `.json`, `.yaml`, `.yml`, `.csv`, `.pdf`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.svg`, `.docx`, `.xlsx`, `.pptx`); code types (`.exe`, `.msi`, `.bat`, `.cmd`, `.com`, `.scr`, `.dll`, `.ps1`, `.vbs`, `.jar`, `.msix`, `.app`, `.dmg`, `.sh`, `.py`, `.js`, `.ts`, `.rb`, `.php`, `.lnk`) give **Has code, not saved** with a link to the source page; one folder with `SKILL.md` at its top; no absolute paths, no `..`, no backslashes, no symlinks, at most 3 folder levels; `SKILL.md` at most 512 KB, whole skill at most 5 MB, at most 200 files.
- **Metadata and record:** frontmatter `name` (1 to 64 lowercase letters, digits, hyphens) must match the folder name; `description` is required (at most 1024 characters); `license` and `compatibility` show when present. A named author, source page URL, version or commit, and the download date are required. The SHA-256 hash of the file set shows on the confirm screen and stays in the local record.
- **Warnings:** "Read before you use" names HTML comments, zero-width and bidi characters, "ignore previous instructions" lines, URLs in the body, and `allowed-tools` asking for shell or write tools. Those need a second tick and click before Save.
- **Confirm and save:** one confirm screen shows name, author, what it does, file list, types, size and hash. Save writes only after the user presses Save; the folder goes to `website/data/skills-downloaded/<folder>/` and the record to `website/data/marketplace/downloaded.json`. A name clash gets `-2`, `-3` and the saved `SKILL.md` `name:` line is changed to match the new folder (the record keeps both hashes). Built-ins are never changed. The downloaded list has Delete.
- **Current:** lists the local built-in and own skills and the downloaded list side by side, read from the local folders only, never uploaded and separate from built-ins.
- Nothing leaves the PC: no telemetry and no upload.
- Routes: `GET /api/skills-market/catalogue` (`q` filter), `GET /api/skills-market/this-computer`, `POST /api/skills-market/prepare`, `POST /api/skills-market/save`, `POST /api/skills-market/discard`, `POST /api/skills-market/delete`. Test: `scripts/pass138c_test.py`. Report: `GamePlan/138-front-door-swap.md` part C.
- **Pass 141e checks:** `scripts/pass138c_test.py` checks the tab split, the filter (single word, two words, no match, clear, Escape), the count text and the inner-scroll CSS. Live browser walk: `scripts/qa_pass141e_marketplace.py` at 1920x1080, 1366x768 and 390x844, including osw download then delete, screenshots in `logs/qa/pass141e/`, zero console errors. Report: `GamePlan/141e-marketplace-tabs.md`.

## SkillsLLM live source (pass 141g)

The Marketplace tab now has two clear sub-sections: the curated shipped list (unchanged) and **SkillsLLM**, a live public skills catalog at skillsllm.com. One search box filters the curated list in the browser and searches SkillsLLM through our own backend route `GET /api/skills-market/llm-search?q=...&limit=...`. Each count has its own label: `Curated list:` and `SkillsLLM:`. The empty query never calls the service.

- **Backend:** `scripts/skills_llm_market.py` calls `https://discover.skillsllm.com/api/v1/search?q=...&limit=...` with no API key. The limit is clamped to 1 to 20. The answer is cached per query for 60 seconds in the website process, so repeat typing does not spend the 30 requests/minute rate limit. On HTTP 429 it waits once (backoff capped at 3 seconds) and retries once; if still 429 it shows the plain notice `SkillsLLM is rate limiting us, try again in a moment.` and the curated list keeps working. A down, slow or unreadable service shows a plain notice instead of an error. One slow SkillsLLM call does not block the curated list.
- **Cards:** each SkillsLLM card shows name, owner, description, stars, category and a security line `SkillsLLM catalog scan` with the date from `lastSecurityCheck` when present. The credit line is `Skill data from SkillsLLM` with a link to https://skillsllm.com. Two buttons open the SkillsLLM listing (`skillsllmUrl`) or the GitHub repo (`repoUrl`) in a new tab; these buttons are the only links on the card. The user finishes the install on the site: nothing is downloaded, installed or run, and nothing is written into the local skills folders from this source.
- **Untrusted text:** every API string is cleaned (control, zero-width and bidi characters removed) and capped (description 240 characters). Links are kept only when they are https URLs on skillsllm.com or github.com; no URL is built from API text. The page renders every field with `textContent`, so the browser escapes it for HTML; no markup or link is built from API text.
- **Unchanged rules:** private local skills and the curated list keep their current rules. Private skills never upload and never appear in any public list. The existing save checks and plain-file download flow for the curated list are unchanged.
- **Routes and checks:** route `GET /api/skills-market/llm-search` (also in the `/api` endpoint list). The shared site guard in `scripts/finetune_bench_test.py` allows the exact `https://skillsllm.com` credit link, with a self-test that lookalike hosts and extra paths still fail. Tests: `scripts/pass141g_test.py` against a fake local SkillsLLM response (24 checks); live browser walk `scripts/qa_pass141g_skillsllm.py` at 1920x1080, 1366x768 and 390x844 with screenshots in `logs/qa/pass141g/` and 0 console errors; report `GamePlan/141g-skillsllm-marketplace.md`.
