# Settings Pages and Forms

Status: written 2026-12-30 for vault batch 3. Level: User. Path: P2.
Folder: `60 Website\Settings and appearance\`.

**Settings** is tab **05 Settings** in the local website. JSON is a plain text data format. Settings is the one page where a user changes every config value without editing a JSON file by hand. A **setting row** is one line on that page: a plain label, a help sentence, the config key and file, a typed control, a Save button and a Reset to default button. The page reads and writes through `scripts/website_settings.py` (`SettingsStore`).

## Page map

The top bar has a **Home** link plus five numbered tabs: 01 Chat, 02 Coding, 03 Models, 04 Agents and 05 Settings. Inside Settings the page has seven main sections:

| Section | What it holds |
| --- | --- |
| Services | Status and controls for the local services. |
| Modes | The Bubba Modes model and context editor (A to D). |
| Models | Front-door mapping table, context limits per model, saved local models and endpoints. |
| Graph | Graph notes and the explorer view. |
| Folders | The folder paths from `config/paths.json`. |
| Fine-tuner | Base model picker, datasets, run form and run list. See [[Fine-tuner UI Guide]]. |
| Benchmarks | Per-part tests, full system, public and diagnostic cards. See [[Benchmarks Guide]]. |

Other cards on the same page cover Usage, Appearance and themes, the Do-not-touch list, Skills, MCP tool servers and local server presets. The **Config** area adds 13 collapsible dynamic sections: General, Models, Endpoints, Chat, Coding, Agents, Tools, Memory, Missions, Benchmarks, Fine-Tune, Backups and Advanced. Every non-underscore value in the tracked `config/*.json` files becomes one row there. The row count is not fixed in this note because it grows with each config key.

## How a setting row works

`SettingsStore.catalog()` walks the config files and builds one row per value. Each row carries an id made from the file name and key path, the current value, a plain help line, the control type and the saved default.

| Setting kind | Control |
| --- | --- |
| True or false | Switch. |
| Whole number or number | Number box with the safe `min` and `max` range. |
| Fixed list of choices | Select box. |
| List | Rows with Add item and Remove. |
| Object | JSON text box. |
| Text | Text box or multi-line box. |

Saving sends `POST /api/settings/save` with the row id and value. `validate_value()` checks the type and range, and `_cross_check()` checks values that depend on each other, for example the site host and port. A bad value is refused with an exact inline sentence, such as `host must be 127.0.0.1, because the site stays on this PC only` or `Max tokens must be between 1 and 131072`. A valid save writes the same config file the code reads and returns a **restart hint**: one short sentence from `restart_note(file)` that names the service which reads that file only at start.

**Reset to default** sends `POST /api/settings/reset`. The page asks once before it resets. The saved default comes from `website/data/settings/defaults.json`, so a reset works even after the config file was changed by hand.

## Routes

- `GET /api/settings` lists the catalog and the current values.
- `GET /api/settings/export` returns a JSON export with no API keys. See [[Settings Import, Export and Presets]].
- `POST /api/settings/save` saves one value.
- `POST /api/settings/reset` resets one value to its saved default.
- `POST /api/settings/import` previews or applies an export file.
- `POST /api/settings/scan` checks local server preset ports.
- `POST /api/settings/presets/add` saves a local server preset.

## Worked example: change one setting and reset it

1. Open `http://127.0.0.1:8089` and click **05 Settings**.
2. Open the **Config** area and find the row for the website message limit, config key `service.max_message_chars` in `config/website.json`.
3. Type a small value below the allowed range and press **Save**. The page shows the inline validation sentence and writes nothing.
4. Type a valid value and press **Save**. The row shows the new value and the restart hint line under the notice.
5. Press **Reset to default** and confirm once. `POST /api/settings/reset` writes the saved default back to `config/website.json`.

```
Settings page (05 Settings)
        |  GET  /api/settings          -> rows: label, help, key, value, control
        |  POST /api/settings/save     -> validate -> write config -> restart hint
        |  POST /api/settings/reset    -> write saved default -> restart hint
        v
SettingsStore (scripts/website_settings.py)
        |
        v
config/<file>.json  +  website/data/settings/defaults.json
```

## Links

- Hub: [[Settings]]
- Siblings: [[Settings Import, Export and Presets]], [[Appearance, Theme Schema and Editor]], [[Themes]], [[Token Usage Counter]]
- Related: [[Trainer Website]], [[Fine-tuner UI Guide]], [[Benchmarks Guide]], [[Models and Endpoints]], [[Words - Website, Chat and Coding]], [[Index]]
