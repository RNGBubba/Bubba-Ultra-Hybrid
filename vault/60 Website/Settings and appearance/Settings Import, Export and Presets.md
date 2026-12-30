# Settings Import, Export and Presets

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P2 and P4.
Folder: `60 Website\Settings and appearance\`.

**Export** means writing the current settings to one JSON file. **Import** means reading such a file back. An import first runs as a **dry-run preview**: it lists what would change and writes nothing until the user confirms. **Presets** are saved local server records (name, base URL, port and model). An **endpoint** is a chat-completions compatible address the website can send prompts to. An **API key** is a secret string that lets a program call a service. The logic lives in `scripts/website_settings.py` (`SettingsStore`).

## Export

`GET /api/settings/export` calls `SettingsStore.export_settings()`. The reply is one JSON object:

```
{
  "ok": true,
  "format": "bubba-settings-v1",
  "exported": "2026-12-30T10:15:00+00:00",
  "settings": {
    "website.json::service.max_tokens": 1024
  },
  "count": 1,
  "note": "No API key is included. Keys stay in the local endpoint store and are never exported."
}
```

The export holds one entry per setting row id. The id is the file name plus the key path. It skips comment keys that start with `_`, and it skips secret or runtime files in `SKIP_FILES`, such as `serving-auth.json` and `llama-swap.runtime.yaml`. **No API key ever appears in an export.** Keys stay in the local endpoint store under `website/data/endpoints/`, which is never in git.

## Import and the dry-run preview

`POST /api/settings/import` takes two fields:

- `data`: the export file text or the parsed JSON object.
- `apply`: `true` to write the changes; anything else or a missing value means a dry-run preview.

`import_settings()` reads the incoming `settings` map and compares every id with the live catalog. Each id gets one result row:

| Status | Meaning |
| --- | --- |
| `ok` or changed | The value is valid and differs from the current value. The row shows `old` and `new`. |
| `unchanged` | The value is already the same. |
| `error` | The id is unknown ("Unknown setting.") or `validate_value()` refused the new value with a plain sentence. |

When `apply` is not true, nothing is written. When `apply` is true, the valid rows are set into copies of the config files, cross-checked, and written one file at a time. A bad JSON file is refused with: "That file is not valid JSON. Check that you picked a settings export file."

Back up before a large import: `python -B scripts/backup.py --label "before settings import"`. The backup tool writes a dated copy of `vault`, `scripts`, `config` and `website` into a rotating slot and verifies the copy before it rotates an old slot.

## Presets and scan

`POST /api/settings/scan` checks the known local server presets. The optional body can pass `ports` overrides and a `timeout_s` between 0.05 and 3.0 seconds (default 0.5). Each preset row reports `answering`, `models`, `busy`, `free`, `base_url`, `alt_url` and a plain `note`. The `llamacpp` preset on port 8080 checks the running llama-swap front door.

`POST /api/settings/presets/add` saves a local server preset into the endpoint store, the same store the model endpoints use. Preset records hold no secret text in git; the user copy lives under the local data folder.

## Worked example: export, edit, dry-run import

1. Call `GET /api/settings/export` and save the reply as `settings-export.json`.
2. Change one value in the file, for example the website `max_tokens` row.
3. Call `POST /api/settings/import` with `{"data": <file text>}` and no `apply` field. The reply lists the changed row with `old` and `new`. No config file changed.
4. Add a bad row id or a value out of range. The reply marks that row `error` with a plain reason.
5. Call `POST /api/settings/import` again with `{"data": <file text>, "apply": true}`. Only valid rows are written. The page shows the restart hint for each file that needs a service restart.

## Flow

```
GET /api/settings/export
        |
        v
settings-export.json (format bubba-settings-v1, no API keys)
        |
        v
POST /api/settings/import {data}                -> dry-run diff (old/new/error), writes nothing
        |
        v
POST /api/settings/import {data, apply: true}   -> validate -> cross-check -> write config files
        |
        v
SettingsStore (scripts/website_settings.py)  ->  config/*.json
```

## Links

- Hub: [[Settings]]
- Siblings: [[Settings Pages and Forms]], [[Appearance, Theme Schema and Editor]], [[Themes]], [[Token Usage Counter]]
- Related: [[Remote Endpoints and Local Model Servers]], [[Paths and Portability]], [[Decision - Paths and Setup]], [[Words - Website, Chat and Coding]], [[Index]]
