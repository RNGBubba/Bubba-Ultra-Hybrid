# Themes

Part: Website. Folder: `60 Website\`.

Pass 111 (2026-12-27) adds uploadable themes beside the built-in System, Light and Dark themes from pass 101. The theme list sits in the top bar next to the tabs and applies to every page.

## Built-in themes

System follows the operating system, Light and Dark use the site colour variables. Built-in themes are safe: they cannot be overwritten, renamed or deleted. The choice is saved in browser storage under `bubba-theme`, and `website/theme-boot.js` applies it before first paint so the page never flashes the wrong theme.

## Uploaded theme file

A theme is a small JSON file:

```json
{
  "name": "Warm Desk",
  "base": "dark",
  "colors": { "paper": "#1c1b15", "ink": "#f7f1e1", "accent": "#e06a3f" },
  "styles": { "radius": 6, "headingFont": "sans" }
}
```

- `colors` uses named slots (`paper`, `sheet`, `field`, `ink`, `inkSurface`, `onInk`, `muted`, `dim`, `accent`, `accentStrong`, `onAccent`, `pine`, `danger`, `line`, `lineStrong`, `topbar`, `assistant`, `codeBg`, `codeFg`). Values are plain hex colours only.
- `styles` uses named slots: `radius` (0 to 24), `borderWidth` (0 to 4) and `headingFont` (`serif`, `sans` or `mono`).
- A theme file may never carry scripts, links, remote fonts or images. Validation refuses bad JSON, unknown keys or slots, non-hex colours, HTML in the name and link or script text with a clear reason.

## Using a theme

Open **Settings > Appearance**, choose the file and check the preview on the page. Nothing is saved until **Save theme** is pressed. A saved theme appears in the list with Activate, Rename and Delete, and in the top bar theme list beside the built-ins. Activating stores a local copy in browser storage so `theme-boot.js` can apply the colours and style slots before the first paint. The styles apply through `--theme-radius`, `--theme-border` and `--theme-heading` in `website/styles.css`. The page keeps the strict content security policy (`script-src 'self'`); theme values are rendered as text and set as CSS custom properties.

## Store and routes

Uploaded themes live in `website/data/themes/themes.json`, never in git or the release. Routes: `GET /api/themes`, `POST /api/themes/preview`, `POST /api/themes/save`, `POST /api/themes/rename`, `POST /api/themes/delete`.

## Related notes

- [[Trainer Website]]
- [[Settings]]
- [[Words List]]
