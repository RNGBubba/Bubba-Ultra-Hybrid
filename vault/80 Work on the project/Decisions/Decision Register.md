# Decision Register

Status: written 2026-12-30 for vault batch 3. Level: Beginner and Builder. Path: P1 and P4.
Folder: `80 Work on the project\Decisions\`.

A **decision record** is a short note that says what the owner chose, when, and why. The **decision register** is the one table that lists every decision record. It is the front door to this folder. A record with status **open** is not finished until Mr Bubba makes the choice. Never mark an open decision closed without evidence from Mr Bubba.

## All decisions

| Date | Decision | Status | Why | Note |
| --- | --- | --- | --- | --- |
| 2026-12-18 | New build only. The old project archive is not used. | Done | Mr Bubba chose a clean rebuild with no old notes or files. | [[Decision - New Build Only]] |
| 2026-12-21 to 2026-12-23, later passes 142d to 142u | One paths file and first-start setup | Done | One file, `config/paths.json`, holds every folder. A fresh clone asks plain setup questions and writes its own folders. | [[Decision - Paths and Setup]] |
| Raised 2026-12-18, updated 2026-12-19 | Keep MTP on for Bubba 4B at 32k | **Open** | MTP writes output about 25 percent faster, but a long read at 32k takes about 7 percent longer. `config/drafter.json` still says `draft-mtp`. | [[Open Decision - 32k MTP Trade-off and Plan Fixes]] |
| 2026-12-21 | Local-only website and safety guards | Done | Every service binds `127.0.0.1`, the shared guard checks Host and Origin, and `website/data/` is never served. | [[Decision - Local-Only Website and Safety]] |
| Passes 131b and 140 | Modes, routing and tool precedence | Done | Modes A to D point at model IDs `bubba-a` to `bubba-d`. Tool order is memory, then J-Space, then graph. | [[Decision - Modes, Routing and Tool Precedence]] |

## What is not a decision

An idea that was tried and dropped is in [[Dropped and Rejected Ideas]], not here. A plan fix in an old `GamePlan` report is history unless it changed a tracked config or note. An idea that was never built is not a decision either.

## How to write a decision record

1. Use the title `Decision - <short name>` for a done choice, or `Open Decision - <short name>` for a choice still open.
2. Start with the date, who decided (`Mr Bubba`), and the plain reason.
3. Write what the choice means in short bullets. Name the live files and config keys that hold it.
4. Add the evidence or measurement that supports it, and keep old numbers dated.
5. Add the row to this register and link both ways. Link [[Dropped and Rejected Ideas]] when the record rejects an idea.

Example of a filled row:

| Date | Decision | Status | Why | Note |
| --- | --- | --- | --- | --- |
| 2026-12-21 | One shared request guard for every local service | Done | One Host, Origin and JSON check stops another website from calling the local ports. | [[Decision - Local-Only Website and Safety]] |

## Current open items

Only one item in this folder is open: the 32k MTP trade-off on Bubba 4B. `config/drafter.json` still has `drafting.mode` set to `draft-mtp`. The note says no choice was made by Mr Bubba. The config agrees with the note.

## Links

- Glossary: [[Words - Models and Engine]]

- Hub: [[Index]]
- Siblings: [[Decision - New Build Only]], [[Decision - Paths and Setup]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]], [[Decision - Local-Only Website and Safety]], [[Decision - Modes, Routing and Tool Precedence]], [[Dropped and Rejected Ideas]]
- Related: [[Vault Rules - HARD]], [[Fresh Project - Stack]], [[Phase 0 - Log]], [[QoL and Release Log]]
