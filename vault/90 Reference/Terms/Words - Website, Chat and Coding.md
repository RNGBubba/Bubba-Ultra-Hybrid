# Words - Website, Chat and Coding

Status: written 2026-12-29 for vault batch 2. Level: User and Builder.
Folder: `90 Reference\Terms\`. Part of the hub [[Words List]].

This page is the entry point for website, chat and coding words (vault batch 3, 2026-12-30). It defines website, API and chat words added or sharpened in vault batches 2 and 3. The main table
in [[Words List]] still holds every older term.

| Word | Plain meaning |
| --- | --- |
| Route family | A group of website addresses that share a first part, for example all `/api/coding/...` routes or all `/api/benchmarks/...` routes. See [[API and Route Reference]]. |
| Path literal | The exact text of a route in the code, for example `/api/chat`. The website service matched 183 unique `/api/...` path literals at the 2026-12-29 check. |
| HTTP method | The verb at the start of a web request. GET reads something; POST asks the server to do an action. |
| JSON body | The data a POST request sends, in the JSON text format. The shared request guard refuses a POST without a JSON content type. |
| Same-origin guard | The check that a POST comes from the site's own page on the same address, and that the Host header names this PC. It stops another website from making your browser call the local site. |
| Request guard | The shared function in `scripts\service_guard.py` that every local service uses for Host, Origin, JSON and body-size checks. |
| Static shell | The `website\` files the browser loads once: HTML, page styles and page scripts. Page data comes from `/api/...` routes. |
| Report stream | The streaming reply used by chat and coding: NDJSON lines with deltas while the text grows, then one done line or one error line. |
| `POST /api/chat` | The main chat route. It takes the message, model, mode, reasoning, tools, project and history, runs tool rounds, and returns the reply together with `reply_details`. |
| Reply details | The block in a chat answer that holds the panel data: memory items and actions, J-Space workspaces and steps, graph notes and links. |
| Run id | The unique folder name of one fine-tune or benchmark run: `ft-YYYYMMDD-HHMMSS-xxxxxx` for fine-tunes (six hex digits at the end), `bm-...` for per-part benchmark runs, and other prefixes for public, style and diagnostic runs. |
| Run card | The box on the Fine-tuner page that shows one run: percent, step, loss, checkpoint count, session history, control buttons and the Export and Rollback actions. |
| Run folder | The saved folder for one run under `website\data\finetune\runs\<run id>\` or the benchmark runs folder. It holds the record, progress, events and checkpoints or replies. |
| Run record | The `run.json` file that holds the saved facts of one run: target, state, settings, times, guard result and export facts. |
| Progress file | `progress.json` written by the worker each step with the current step, percent, loss and state. |
| Control file | `control.json` written by the website and read by the worker to pause or stop at a safe point. |
| Saved dataset | A dataset record and file under `website\data\finetune\datasets\`, named by a short id and saved with its row count and guard result. |
| Dataset cap | The largest dataset file the Fine-tuner accepts: 50 MiB. A larger or unparsable file is refused and leaves nothing on disk. |
| Suggest settings | The `POST /api/finetune/suggest` call that recommends safe starting settings for a chosen model and dataset. |
| Dry run (fine-tune) | A run that loads no model and does no GPU work but writes real records, progress, events and small text checkpoints. |
| Paused (state) | Run state after Pause saved a checkpoint at a safe step. Resume continues from that step. |
| More steps | The optional box on a run's detail card that raises the target steps for that one run only. |
| Coding route family | The `/api/coding/...` routes behind the 03 Coding tab: projects, tree, read, write, search, chat, changes and missions. |
| Change route | One `/api/coding/changes/...` route: list and get changes, keep a change, or undo it. |
| Mission route | One `/api/coding/mission/...` route: start, state, pause, resume, stop or clear the long mission. |
| Browser route family | The `/api/browser/...` routes for the built-in browser: config, state, shot, keep, undo, close and stop. |
| Computer route family | The `/api/computer/...` routes for computer use: state, scope, read-only switch, continue, emergency stop and log save. |
| Trashcan (Skills delete) | The small trashcan button beside a skill box or MCP server box (pass 142r). The first click turns it red and asks for a second click to confirm; the second click deletes that skill or server. Clicking elsewhere, pressing Escape or moving to another box resets it. See [[Skills]]. |
| SkillsLLM | A public skill search service (skillsllm.com) whose free search API the Skills Marketplace can query for extra skill cards (pass 141g). The website backend makes the call; the API needs no key, the results are cached for 60 seconds, and rate limits get one short retry. See [[Skills]]. |
| Wallpaper | A background picture behind the page, chosen in Settings > Appearance from the theme editor (theme schema v2). See [[Themes]]. |
| NDJSON | Newline-delimited JSON: one small JSON object per line. `POST /api/chat/stream` answers with `Content-Type: application/x-ndjson`: `{"type":"delta","text":...}` lines while the reply grows, then one `{"type":"done","result":...}` line, or an `{"type":"error",...}` line. See [[Chat Loop and Streaming]]. |
| Reply branch | A saved copy of a chat taken before an edit or resend: a JSONL file under `website/data/chat/branches/` for Chat, or `website/data/coding/chat/branches/<project id>/` for Coding, named `<chat id>.<stamp>.<hex>`. Restore puts that copy back. See [[Edit Resend, Branches and Reply Versions]]. |
| Message queue | A numbered list of messages waiting while a reply runs is shown under the composer in Chat and Coding (pass 142g). Remove deletes one item; the first queued message sends by itself when the reply finishes; the list is kept in browser storage under `bubba-msg-queue-chat-v1` and `bubba-msg-queue-coding-v1`. See [[Message Queue]]. |
| Pinned folder | A coding project folder pinned to the top of the history list so it stays first. The pin is saved in the project record and the page shows a "Pinned folder:" notice. See [[Coding Projects and File Tree]]. |
| Attachment (file attachment) | A file added to a chat message: text and code files up to 256 KB each, images up to 1 MB each, at most 10 files and 1.5 MB per message (pass 142h). Stored under `website/data/attachments/<attachment id>/` and placed in the prompt with clear begin and end markers. Images are saved but the model cannot read them yet. See [[Chat Attachments and Images]]. |

## Links

- [[Words List]]
- [[Words - Models and Engine]]
- [[Words - Memory, J-Space and Graph]]
- [[Words - Training, Benchmarks, Safety and Release]]
- [[API and Route Reference]]
- [[Fine-tuner UI Guide]]
- [[Index]]
