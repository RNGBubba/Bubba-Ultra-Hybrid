# Themes

Part: Website. Folder: `60 Website\`.

Pass 132a (2026-12-28) turns themes into typed data, and pass 132b adds the editor screen in Settings > Appearance. A theme is never code. The server checks every value, checks contrast, builds one same-origin CSS file and links it in the page head before the body paints. The strict page CSP is not loosened.

## Built-in themes

Six built-in themes are stored in the schema v2 format under `website/data/themes/<id>/theme.json`:

| Id | Name | Notes |
| --- | --- | --- |
| `system` | System | Follows the operating system light or dark set. |
| `light` | Light | The warm paper light theme. |
| `dark` | Dark | The warm charcoal dark theme. |
| `sepia` | Sepia | Warmer paper and coffee tones. |
| `midnight` | Midnight | Cool blue night tones. |
| `contrast` | High Contrast | Black and white with strong borders and bright accents. |

Built-in themes cannot be deleted, renamed or overwritten. Duplicate one to make a user theme. The original `light` and `dark` sets emit the same values as the pass 101 `website/styles.css` variables, so a user who touches nothing sees the same look as before.

## Schema version 2

Each theme is a JSON object with `format` `bubba.theme`, `version` 2, `id`, `name`, `description`, `builtin`, `basedOn`, `assets`, `modes` and `pages`. Unknown keys are refused. `modes` has a complete `light` set and a complete `dark` set, each with all 80 named style roles. A missing role or an unknown role is refused. Values are typed:

- **Colours:** `#RRGGBB`, `#RRGGBBAA`, `rgb(r, g, b)` or `rgba(r, g, b, a)`.
- **Lengths:** a number with `px` or `rem` and a sane limit (for example corners 0 to 64 px, gaps 0 to 128 px, border width 0 to 8 px).
- **Numbers, weights, layers:** line height 1.0 to 3.0, text weight 100 to 900 in steps of 100, layer 0 to 10000.
- **Enums:** font choice (`sans`, `serif`, `mono` or a font asset id), shadow (`none`, `subtle`, `medium`, `strong`), image position (`center`, `top`, `bottom`, `left`, `right`).
- **Images:** empty or an image asset id. Fonts and images live in `assets/<id>.<ext>` in the theme folder.

Forbidden text (`<`, `>`, `;`, `{`, `}`, `url(`, `javascript:`, `data:`, `http://`, `https://`, `@import`, backslash, quotes in colours) is refused. CSS is built by the server from the role table; theme text is never pasted into CSS.

## The 80 roles

Each role has a plain-word label and a group so the editor can build itself from `GET /api/themes`.

### Surfaces (9)
`bg.canvas` page background, `bg.surface` card and panel background, `bg.surfaceAlt` second panel background, `bg.sidebar` side panel background, `bg.topbar` top bar background, `bg.input` input box background, `bg.hover` hover background, `bg.selected` selected row background, `bg.overlay` popup dim overlay.

### Text (5)
`text.primary` main text, `text.secondary` second text, `text.muted` muted text, `text.link` link text, `text.inverse` text on dark fills.

### Accent (5)
`accent.base` accent, `accent.hover` accent on hover, `accent.active` accent while pressed, `accent.subtle` soft accent fill, `accent.fg` text on accent.

### Borders (4)
`border.base` normal border, `border.strong` strong border, `border.focus` focus ring, `border.input` input border.

### State (8)
`success` success colour, `successBg` success background, `warning` warning colour, `warningBg` warning background, `danger` danger colour, `dangerBg` danger background, `info` info colour, `infoBg` info background. State contrast problems warn only.

### Code (7)
`code.bg` code background, `code.text` code text, `code.addBg` added line background, `code.addFg` added line text, `code.delBg` removed line background, `code.delFg` removed line text, `code.gutter` code gutter.

### Charts (10)
`chart.bg` chart background, `chart.1` to `chart.8` chart series 1 to 8, `chart.label` chart label text.

### Type (7)
`font.ui` interface font, `font.code` code font, `size.base` base text size, `size.small` small text size, `line.height` line height, `weight.normal` normal text weight, `weight.bold` bold text weight.

### Shape (14)
`radius.sm`, `radius.md`, `radius.lg`, `radius.pill`, `space.1` to `space.6`, `border.width`, `shadow.sm`, `shadow.md`, `shadow.lg`.

### Layering (5)
`z.dropdown`, `z.sticky`, `z.modal`, `z.toast`, `z.tooltip`.

### Images (6)
`image.scrim` image text scrim, `image.pageAsset` page image, `image.headerAsset` header image, `image.wallpaperAsset` chat wallpaper, `image.logoAsset` logo image, `image.position` image position.

## Pages and overrides

Allowlisted page names: `overview`, `chat`, `coding`, `models`, `agents`, `settings`. A theme's `pages` object can hold per-page light and dark colour overrides plus a wallpaper asset id. The CSS builder writes the base `:root` set as the all-pages fallback, then `:root[data-page="<name>"]` and dark page blocks for the override. `website/theme-boot.js` and `website/app.js` set `data-page` from the tab hash. A theme page override may only use colour roles the schema allows; unknown pages and other roles are refused.

## Contrast on save

Contrast is checked in both modes. Text pairs need 4.5:1; interface parts (input border, focus ring, chart series) need 3:1. A failure returns a typed error naming the role labels, both colours, the ratio and the needed ratio, for example: `Muted text #8A8F98 on Page background #FFFFFF is 3.21:1 in light mode; needs 4.5:1.` State colour contrast is a warning only and does not block saving.

## Storage, packs and routes

- One folder per theme under `website/data/themes/<id>/` with `theme.json` and `assets/`. Files are owner-only, writes are atomic (temp file then rename), ids are lowercase letters, digits and dashes only, and the whole themes folder has a size quota (96 MB).
- Delete removes the whole theme folder, assets included. Built-ins cannot be deleted.
- A pack is `theme.json` plus `assets/<id>.<ext>`. Import reads a zip (`zip_b64`) or a folder path; export writes a zip. Both ways run the same validation. Only `theme.json` and `assets/<id>.woff2|png|jpg|jpeg|webp` are allowed; zip paths that climb out, symlinks, encrypted entries, duplicate names, two themes, SVG files, unknown types and oversized files are refused. Fonts must be WOFF2 (`wOF2` magic, 2 MB cap); images must be PNG, JPEG or WebP (5 MB cap, no animated WebP).
- The CSS builder caches one file per content hash under `website/data/themes/cache/<sha256>.css` and serves it at `/theme-css/<sha256>.css` as `text/css` with `nosniff` and the same strict CSP. Theme assets are served at `/theme-assets/<theme-id>/<asset-id>` with a fixed type.
- Routes: `GET /api/themes` (list), `GET /api/themes/read?id=...&page=...`, `GET /api/themes/export?id=...` (zip), `GET /api/themes/active`, `POST /api/themes/save`, `POST /api/themes/duplicate`, `POST /api/themes/rename`, `POST /api/themes/delete`, `POST /api/themes/active` (set active), `POST /api/themes/import`, `POST /api/themes/export` (zip as base64), `POST /api/themes/validate` (validate only), `POST /api/themes/reset-role`. Bad input returns a typed 4xx result with plain words, never a 500.

## Reset one role and active theme

`POST /api/themes/reset-role` with `id`, `role` and `mode` (`light`, `dark` or `both`) copies that one role back from the built-in named in the theme's `basedOn`. The active theme id is stored in `website/data/themes/active.json` (default `system`). Every page request injects `<link rel="stylesheet" href="/theme-css/<hash>.css" data-theme-active="<id>">` before `</head>`, after `styles.css`, so the active theme applies on every page before the body paints. A corrupt `theme.json` is reported in the list and never stops the server; the active page falls back to the built-in `system` theme.

## Theme editor (pass 132b)

Settings > Appearance holds the editor. It reads `GET /api/themes` and builds every control from the schema: all 80 roles in their 11 groups, each with its plain label. Colours get a colour picker and a text box; lengths, weights, radii, spacing, shadows and layers get a number box with a slider; font, shadow, image and image-position choices get a dropdown. No role name is hard-coded in the page script, so the screen stays in step with the schema.

- **Light and dark:** a Light/Dark switch picks which set you edit; **Copy from other mode** copies every role of the other set into this one.
- **Contrast panel:** runs the same check as save and lists each failing pair by plain label with both colours. Text pairs need 4.5:1, interface parts need 3:1; state colours warn only.
- **Undo and redo:** every role edit is one step; **Reset role** copies that one role back from the built-in named in the theme's `basedOn`.
- **Live preview:** changes show on the page you are on before saving. Preview uses the schema-checked draft through the page's CSS object model, never raw text in a stylesheet. **Save** writes the theme and swaps the head CSS link; **Revert** drops unsaved edits.
- **Uploads in the browser:** a WOFF2 font and a PNG, JPEG or WebP image for the page background, header, chat wallpaper or logo go through `POST /api/themes/upload-asset`. A refused file (wrong type, too big, SVG, bad font) shows a plain sentence such as `SVG images are not allowed. Use PNG, JPEG or WebP.` and leaves no file behind.
- **Per-page overrides:** pick one of the six allowed pages (`overview`, `chat`, `coding`, `models`, `agents`, `settings`), edit only that page, and see which roles differ from the all-pages value; **Clear override** removes one page value.
- **Packs and list controls:** import a zip or a folder, export the current theme as a zip, delete a user theme after a warning, duplicate a built-in into an editable copy, rename a user theme, and **Reset everything to System**.
- **Phone width:** below 760 px the editor is one column with stacked controls and the contrast panel above the roles.

Real-browser proof: 17/17 checks in `logs/pass132b-browser-qa.json`, screenshots in `logs/qa/pass132b-*.png` (light, dark, page override, bad upload, phone). Report: `GamePlan/132b-theme-editor.md`.

## Pass 133: one example pack and the slot list on the page

Pass 133 adds a plain note on Settings > Appearance that the style role list in the editor **is** the slot list (every slot with a plain label), and a **Download example theme** button beside the export button. The button downloads the built-in Sepia theme as a valid zip pack; a user can edit `theme.json` inside it and import it again. A **zip pack** is one compressed file that holds a theme folder and its files. See [[Settings]] and `GamePlan/133-qa-swarm-fixes.md`.

## Related notes

- [[Trainer Website]]
- [[Settings]]
- [[Words List]]
