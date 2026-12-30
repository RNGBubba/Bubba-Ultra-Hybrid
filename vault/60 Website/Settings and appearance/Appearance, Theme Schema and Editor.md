# Appearance, Theme Schema and Editor

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `60 Website\Settings and appearance\`.

A **theme** is a set of named style values, called **style roles**, saved as JSON data. A **schema** is the list of allowed keys and value types. CSS is the style sheet language of the page. Theme text is never pasted into CSS. The server checks every value, builds one CSS file from the role table and links it in the page head before the body paints. The theme engine lives in `scripts/theme_store.py` (`ThemeStore`), and the editor lives in `website/theme-editor.js`.

## The six built-in themes

The six built-in themes sit in `website/data/themes/<id>/theme.json` in schema v2 format:

| Id | Name |
| --- | --- |
| `system` | System, follows the operating system light or dark set |
| `light` | Light, the warm paper light theme |
| `dark` | Dark, the warm charcoal theme |
| `sepia` | Sepia |
| `midnight` | Midnight |
| `contrast` | High Contrast |

Built-in themes cannot be deleted, renamed or overwritten. Duplicate one to make an editable user theme.

## Schema version 2

Each theme is a JSON object with `format: "bubba.theme"`, `version: 2`, `id`, `name`, `description`, `builtin`, `basedOn`, `assets`, `modes` and `pages`. Unknown keys are refused. `modes` has a complete `light` set and a complete `dark` set, each with all 80 style roles.

The 80 roles are split into 11 groups: Surfaces (9), Text (5), Accent (5), Borders (4), State (8), Code (7), Charts (10), Type (7), Shape (14), Layering (5) and Images (6). Each role has a plain label and a group, so the editor builds its controls from `GET /api/themes`.

Values are typed:

- Colours use `#RRGGBB`, `#RRGGBBAA`, `rgb(...)` or `rgba(...)`.
- Lengths are numbers with `px` or `rem` inside a safe limit.
- Line height is 1.0 to 3.0, text weight is 100 to 900 in steps of 100, and layers are 0 to 10000.
- Enums cover font choice, shadow and image position.
- Images are empty or an asset id stored in `assets/`.

Forbidden text such as `<`, `>`, `;`, `{`, `}`, `url(`, `javascript:`, `data:` and `http://` is refused. `build_css()` writes the CSS from the checked role table only.

## Contrast check on save

`check_contrast()` checks both light and dark sets. Text pairs need a **contrast ratio** of at least 4.5:1. Interface parts such as input borders, focus rings and chart series need at least 3:1. State colour contrast is a warning only and does not block saving. A failure returns a plain sentence naming the role labels, both colours, the ratio and the needed ratio, for example: `Muted text #8A8F98 on Page background #FFFFFF is 3.21:1 in light mode; needs 4.5:1.`

## The theme editor

Settings > Appearance holds the editor. It edits all 80 roles in their 11 groups:

- Light and Dark switch, plus **Copy from other mode**.
- **Contrast panel** with the same check as save.
- **Undo and redo**, and **Reset role** from the built-in named in `basedOn`.
- **Live preview** on the current page, then **Save** or **Revert**.
- Uploads: a WOFF2 font (a compressed web font file) and a PNG, JPEG or WebP image (common image files) for the page background, header, chat **wallpaper** or logo.
- **Per-page overrides** for the six pages (`overview`, `chat`, `coding`, `models`, `agents`, `settings`), including a **Page wallpaper** picker.
- **Packs**: import a zip or folder, export a zip, duplicate, rename, delete and **Reset everything to System**.

Wrong uploads and bad packs are refused with a plain sentence and leave no file. The whole themes folder has a 96 MB quota. The active theme id and mode are saved in `website/data/themes/active.json`. The CSS builder caches one file per hash at `website/data/themes/cache/<sha256>.css` and serves it at `/theme-css/<sha256>.css`.

## Routes

`GET /api/themes`, `GET /api/themes/read`, `GET /api/themes/export`, `GET /api/themes/active`, `POST /api/themes/save`, `POST /api/themes/duplicate`, `POST /api/themes/rename`, `POST /api/themes/delete`, `POST /api/themes/active`, `POST /api/themes/import`, `POST /api/themes/export`, `POST /api/themes/validate`, `POST /api/themes/preview`, `POST /api/themes/reset-role`, `POST /api/themes/upload-asset`, `GET /api/themes/editor-prefs`, `POST /api/themes/editor-prefs`.

## Worked example: duplicate a theme and change one role

1. Open **05 Settings > Appearance** and press **Duplicate** on Sepia.
2. Give the copy a new id and name. `POST /api/themes/duplicate` copies the 80 roles and counts copied assets against the 96 MB quota.
3. Pick the copy in the Theme list and open **Advanced** in the editor.
4. Change `accent.base` in the Light set. The live preview updates before save.
5. Press **Save**. `POST /api/themes/save` validates types and contrast, writes `theme.json`, builds a new CSS hash and swaps the head link.
6. To undo one role, press **Reset role**. The role returns to the value from the built-in named in `basedOn`.

## Flow

```
theme.json (schema v2: 80 roles in 11 groups)
        |
        v
validate_theme()  ->  type checks, forbidden text, size and asset checks
        |
        v
check_contrast()  ->  text 4.5:1, interface 3:1 (state warns only)
        |
        v
build_css()  ->  cache/<sha256>.css  ->  /theme-css/<sha256>.css
        |
        v
index.html head link (before the body paints)  +  data-theme-active / data-theme-mode
```

## Links

- Hub: [[Settings]]
- Siblings: [[Settings Pages and Forms]], [[Settings Import, Export and Presets]], [[Themes]], [[Token Usage Counter]]
- Related: [[Trainer Website]], [[Front End, Static Files and CodeMirror]], [[Words - Website, Chat and Coding]], [[Index]]
