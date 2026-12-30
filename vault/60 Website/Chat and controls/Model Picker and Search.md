# Model Picker and Search

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `website\app.js` and `website\index.html` (pass 142q, 2026-12-29). No model was loaded for this note.

Every place where you choose a model uses the same searchable dropdown. This note explains where the picker appears, how to use it from the keyboard, how the search filters the list, and what the special rows like **Add Model...** do. Read [[Model Picker and Search]]'s neighbour [[Prompts, Auto Rules and Tool Precedence]] for what Auto picks, and [[Models and Endpoints]] for where models come from.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Model picker | The dropdown control that shows the chosen model and opens a searchable list. |
| Dropdown | The floating panel under the picker button that holds the search box and the model list. |
| Search input | The small text box at the top of the dropdown. It takes focus as soon as the dropdown opens. |
| Highlight | The row the keyboard is currently on. ArrowUp and ArrowDown move it; Enter picks it. |
| Group | A heading in the list that keeps related models together, for example shipped models or a source group. |
| Add Model... | The last row in the list. It opens the Add Model popup instead of choosing a model. |
| Swap dialog | The Models tab dialog that points an app model id at another model. It also uses the searchable picker. |

## Where the picker appears

The same widget is used in five places (`MODEL_SEARCH_IDS` in `website\app.js`): the 02 Chat Model picker (`chat-model`), the 02 Coding Model picker (`cw-chat-model`), the 04 Agents editor model pick (`agents-model`), the new-agent pick (`agents-new-model`) and the Swap dialog on the 03 Models cards (`swap-target`). In every place a separate "Search models" box used to sit beside the dropdown; pass 142q removed it and moved the search inside the dropdown, so the search box is always exactly where the list is.

The Mode picker above Model is a plain select with Auto, Mode A to D and Off. It is a different control; see [[Bubba Modes and Stop]].

## Keyboard and mouse

| Action | What happens |
| --- | --- |
| Open the picker | The dropdown opens with the cursor already in the search input. A model list is shown with the current choice highlighted. |
| Type letters | The list filters as you type. The search matches the model name or the model value, in any position, ignoring case. |
| ArrowDown / ArrowUp | Move the highlight through the filtered rows, wrapping as needed. |
| Enter | Pick the highlighted row and close the dropdown. |
| Escape | Close the dropdown and return focus to the picker button. The old choice stays. |
| Tab | Leave the open dropdown and move on. |
| Click a row | Pick it, as Enter does. |

Typing a printable letter while the closed picker button has focus opens the dropdown and starts the search with that letter. This makes keyboard-only use quick: Tab to Model, type `9b`, press Enter.

## Filtering rules

The pure functions in `website\app.js` (`modelPickMatch` and `modelPickFilterGroups`) power the search:

- A row matches when the typed text appears in its name or its value, with case ignored.
- Groups stay in their original order. A group whose rows all miss the filter is hidden.
- The **Add Model...** row is not a model and always stays available at the bottom, even when no model matches.
- When nothing matches, the list shows the message **No models match** inside the dropdown, and the live status line tells screen readers the list is empty.
- Clearing the box shows the full list again.

## Options and special rows

The list shows the models configured for the current page: the shipped front-door models (`bubba-4b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-9b`, `bubba-9b-long`), plus **Auto** where the page uses Auto routing, plus any mapped, local or endpoint models offered by the model source store. A model that differs in source is marked in its group so you can tell a local file from a remote endpoint. **Add Model...** at the bottom opens the popup described in [[Add Model, Model Mapping and Swap]]; it never closes the site or sends you to a different page.

```mermaid
flowchart TD
    A[Click or Tab+letter on Model] --> B[Dropdown opens, cursor in search input]
    B --> C[Type text]
    C --> D{modelPickMatch on name or value}
    D -->|match| E[Filtered rows, groups kept in order]
    D -->|no match| F[Show: No models match]
    E --> G{Arrow keys move highlight}
    G --> H[Enter picks row]
    G --> I[Escape closes, focus back]
    F --> J[Add Model... still at bottom]
```

## Worked example

1. In 02 Chat you Tab to the Model picker and press type letters `long`. The dropdown opens with `long` in the search box. Only `bubba-9b-long` remains under its group, with **Add Model...** at the bottom.
2. Press Enter. The picker label shows the model name, and the hidden form select holds the model value. The next message sends that model id.
3. You reopen the picker and type `zzz`. The list shows **No models match**. You press ArrowDown; the highlight lands on **Add Model...**; Enter opens the Add Model popup.
4. You press Escape to close the popup. The old model is still chosen; nothing changed by accident.

## Checks

`pass142q_test.py` passes 7/7. It runs the pure filter functions in Node and checks the page contract (one search input inside each dropdown, the empty message, the Add Model row and the keyboard wiring). The pass-142q live browser walk at 1366x900 reported 101/101 checks with 0 console errors; earlier page walks (pass 142e to 142h) reported 85/85, 93/93 and 91/91. Details: `GamePlan\142q-model-search-in-dropdown.md`.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Composer and Controls]], [[Prompts, Auto Rules and Tool Precedence]], [[Chat Loop and Streaming]], [[Chat History, Projects and Pins]], [[Chat Attachments and Images]]
- Hub: [[Models and Endpoints]]
- Related: [[Models Tab and Fleet Control]], [[Add Model, Model Mapping and Swap]], [[Remote Endpoints and Local Model Servers]], [[Chat Model Choice Votes Panels]], [[Index]]
## Pass 142w note: picker button follows the real select

The visible model picker button now refreshes whenever a path changes the hidden select: loading a saved chat, Pick again, loading a Coding chat and starting a new Coding chat. Before this, the button could show the old model while sends used the new one. Proof: `scripts\pass142w_test.py` 33/33 (source guard) plus the live browser walk `scripts\qa_142w_browser.py` 13/13 (`logs/pass142w-browser.json`, screenshots in `logs/qa/pass142w/`). The reload check `h5_reload_picker_label_matches_select` confirms the saved-chat reload label matches the hidden select.
