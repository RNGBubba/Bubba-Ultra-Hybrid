# Token Limits and Resume

Status: **built in pass 105b** (2026-12-27). A token limit is an optional stop line for one chat, one agent or one mission. It is empty by default, which means off. The store and pause helpers are in `scripts/token_limits.py`; the routes and chat wiring are in `scripts/website_service.py`.

Part: Website. Folder: `60 Website\Chat and controls\` (moved there in vault batch 1, 2026-12-29). Parent hub: [[Trainer Website]]. Related notes: [[Chat Composer and Controls]], [[Message Queue]], [[Coding Missions]] and [[Coding Chat and Change Log]].

## The rule: empty means off

There is no token limit at all unless the user sets one. With the field empty, a long turn is never paused by this feature. With a number set, the catch is active for that chat, agent or mission.

Limits live in `website\data\usage\limits.json` under plain keys:

| Scope | Key | Where the field is |
| --- | --- | --- |
| Chat | `chat:<chat id>` | Token limit in the 02 Chat composer and 02 Coding chat composer (mission chats use the mission limit). |
| Agent | `agent:<agent id>` | Token limit in the Agents editor (04 Agents tab; tab 10 before pass 111). |
| Mission | `mission:<project id>` | Token limit in the coding mission panel. |

A blank value removes the key, so the scope is off again. A bad value (zero, negative or not a whole number) is refused with a plain reason.

## What happens at the limit

Before each model call the site works out how many tokens are left. The call's `max_tokens` is capped to the remaining tokens so a single reply cannot run far past the line. After a reply, if the reported usage reaches or passes the limit, the turn pauses before any further call. **The site never keeps spending past the limit without the user's answer.**

The reply carries a `limit_pause` block with the numbers used: `limit`, `used`, `prompt_tokens`, `completion_tokens`, `remaining` (0 at the line), a plain sentence such as `Token limit reached: used 60 of 50 tokens (prompt 30, completion 30). The turn is paused until you choose.` and four choices:

1. **Continue** — raise the limit and carry on.
2. **Switch to another model** — pick another model and carry on.
3. **Use Bubba to continue** — run the model's true top level plus our extras (see [[Model Reasoning Levels]]).
4. **Save current state until I resume** — save the work to memory so a later `continue` resumes on any model, even after a restart.

The page shows these as a pause card above the messages (`#chat-limit-pause` in 02 Chat, `#cw-limit-pause` in 02 Coding) with the numbers and four buttons.

## Saving and resuming state

Choosing Save writes one record to `website\data\usage\resume_state.json`. The record holds:

| Field | Meaning |
| --- | --- |
| `goal` | What the turn was trying to do. |
| `done` | List of work already completed (for example rounds finished). |
| `in_progress` | What was being worked on when the limit hit. |
| `next` | What was about to be worked on next. |
| `todo` | The pass to-do list to finish the job. |
| `model`, `reasoning`, `limit`, `tokens_used`, `chat_id`, `project_id`, `tab` | Context saved with the state. |

The record is stored per tab and chat (`chat:<id>`, `coding:<id>`) plus a latest key. The site also keeps the pause context from the paused turn so a Save action can fill the fields even when the caller sends only the action.

When the user later sends a message `continue` or `resume` in that chat, the site pops the saved record and puts a plain summary at the top of the prompt, for example:

`Resumed saved work. Goal: Build feature X. Done: read files; planned steps. In progress: wrote parser. Next: write tests. To-do: add tests; run checks.`

The reply carries `resumed` with that same text so the meta line names what it resumed. The record is consumed once, so a second `continue` has nothing left to resume.

## Routes and page markers

- `GET /api/limits` — current limits map.
- `POST /api/limits` — body `{scope, id, token_limit}`; saves or clears one limit.
- `POST /api/limits/action` — body `{action, ...}` with `action` one of `continue`, `switch_model`, `use_bubba`, `save_state`; also accepts `goal`, `done`, `in_progress`, `next_step`, `todo`, `model`, `reasoning`, `limit`, `tokens_used`, `tab`, `chat_id`, `project_id`.
- Chat, coding chat and agent chat accept `token_limit` in the body; an empty value means off.

## Checks

`scripts/website_limits_test.py` passed **14/14** checks (logs `logs\pass105b-website-limits-test.txt` and `.json`): no limit means no pause even with huge usage; a set limit pauses with four exact choices, used/prompt/completion/remaining numbers and only one model call; Continue raises the limit and carries on; Switch is validated; Use Bubba names the true top level; Save writes goal, done, in progress, next and to-do; a fresh service (restart) resumes on `continue` and names the state; the saved state is consumed once; limits save per agent and per mission and clear when empty; real website data is untouched.

## Links

- [[Trainer Website]]
- [[Token Usage Counter]]
- [[Model Reasoning Levels]]
- [[Agent Concurrency and Resource Guard]]
- [[Words List]]
- [[Index]]

## Pass 138 part B note: raw model window is separate

Pass 138 part B adds a per-model context limit that trims the raw message list and caps the output of one model call to fit that model's window (see [[Models and Endpoints]]). It is not the chat token-limit counter described on this note: the token-limit counter still counts prompt and completion tokens across the turn and pauses with Continue when the user's limit is reached. Memory, the graph, J-Space and multi-pass work are unchanged and still carry work past the model window.

## Pass 140 note: mode ids use the same mode context limit

Each set Bubba Mode is now a pointable model id (`bubba-a` to `bubba-d`) on the front door, and its entry carries that mode's context limit as `--ctx-size` from the one mode store (`website/data/model-sources/mode-models.json`). The Chat and Coding pickers still use the same saved context as the turn window when that mode runs. This window is separate from the chat token-limit counter on this note. See [[Bubba Modes and Stop]] and [[Models and Endpoints]].
