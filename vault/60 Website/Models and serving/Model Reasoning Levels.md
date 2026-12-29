# Model Reasoning Levels

Status: **built in pass 105b** (2026-12-27). Reasoning levels now come from each model instead of a fixed five. The resolver is `scripts/model_reasoning.py`; the website serves it at `GET /api/reasoning?model=<model pick>` and uses it in 02 Chat, 02 Coding and the Agents picker.

Part: Website. Folder: `60 Website\Models and serving\` (moved there in vault batch 1, 2026-12-29). Parent hub: [[Trainer Website]]. Live related notes: [[Models Tab and Fleet Control]], [[Chat Composer and Controls]] and [[Coding Chat and Change Log]].

## Where the real levels come from

A reasoning level is a named amount of thinking the model can do, for example Low, Medium, High or Ultra. A model does not have every name; this pass shows only the levels the model really has.

| Source | How its levels are read |
| --- | --- |
| Local model | `config/coding.json` entry under `modelReasoning` (per model, else the `default` entry), then `config/model-cards.json` card fields (`reasoning_levels`, `top`, `supports_extra`), then llama-swap `/v1/models` metadata (`reasoning_levels` or a `reasoning` object with `levels`, `top`, `supports_extra`). |
| chat-completions compatible endpoint | The site asks the endpoint's models route (`/models` or `/v1/models`). If an entry carries documented reasoning metadata (`reasoning_levels` or a `reasoning` object), those real levels are shown. If the endpoint does not say, a plain list is shown and marked `declared: false`, never as fact. |

The plain list for a silent endpoint lives in `config/coding.json` under `plainEndpointLevels` (default low, medium, high, ultra). Its note says: `This source did not say which reasoning levels the model has, so a plain list is shown.`

## What the user sees

- The Reasoning select starts with **Auto** and then only the model's real levels. Each choice has a plain hint from `reasoningHints` or the built-in defaults (for example `low` = quick answer, short search; `ultra` = long work with a self check).
- Changing the model in the composer row (02 Chat or 02 Coding) or in the Agents editor refreshes its Reasoning list from `/api/reasoning`.
- **Bubba** is added as the top option only when the model's true highest level can be pushed further (`supports_extra`). If the source cannot take extras, Bubba is not shown. The fixed option list was removed from the page; a model with only Low and Medium shows Auto, Low and Medium and nothing else.

## What Bubba means now

On the Bubba tier the model runs at its **own highest real level**, and our extras run on top of that model work:

1. Agent loop
2. Self-check
3. Review pass
4. Sub-agents
5. Widest memory and graph search

The reply carries `reasoning` (the effective level, for example `ultra`), `reasoning_requested` (`bubba`), `reasoning_true_top`, `reasoning_extras` and `reasoning_note`. The meta line says what happened, for example:

`Model true top reasoning level: ultra. Bubba extras ran on top: agent loop, self-check, review pass, sub-agents, widest memory and graph.`

If the source cannot take extras, the reply runs at the highest real level and the note says plainly:

`Bubba extras cannot run on this source, so the model ran at its highest real level (medium).`

No level is invented: a request for a level the model does not offer is refused with HTTP 400 and a sentence naming the model and the levels it offers (for example `It offers: low, medium`). Saving an agent with an unreal level for its chosen model is refused the same way.

## Files and routes

- `scripts/model_reasoning.py` — reads config, cards and model metadata; builds the public choice list; resolves a requested level; returns the note and extras.
- `scripts/website_service.py` — attaches metadata to a model pick and serves `GET /api/reasoning`; chat, coding chat, agent chat, missions and the Agents save route use the resolver.
- `config/coding.json` — `modelReasoning`, `plainEndpointLevels`, `reasoningHints`.
- `config/model-cards.json` — per-model card metadata (levels, top, supports_extra).
- `website/app.js` — `refreshReasoning`, `fillReasoningSelect`, `loadAgentReasoning`; the choice text includes the hint.

## Checks

`scripts/website_reasoning_test.py` passed **13/13** checks (logs `logs\pass105b-website-reasoning-test.txt` and `.json`): local model levels only real ones plus Bubba where allowed; limited local model has no invented level and no Bubba; endpoint reporting metadata shows its real levels and endpoint without metadata gets the plain list; Bubba runs the true top level with extras and the meta line names both; source without extras falls back and says so; a refused level is rejected with a reason in chat and in Agent save; real website data is untouched and no test deletes it.

## Links

- [[Trainer Website]]
- [[Agent Hub]]
- [[Token Limits and Resume]]
- [[Words List]]
- [[Index]]
