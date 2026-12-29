# Chat Attachments and Images

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `scripts\website_service.py` and `website\app.js` (pass 142h, 2026-12-29). No model was loaded for this note.

Chat and Coding accept files on a message. This note explains what a file attachment is, which files are allowed, where they are kept, how text files reach the model, and what happens to images. Read [[Chat Loop and Streaming]] for how a message is sent and [[Trainer Website]] for the whole site.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Attachment (file attachment) | A file added to one message: a text or code file, or an image. It travels with the message, not in a separate window. |
| Chip | The small label above the message box that shows one attached file's name, size and a remove **x**. |
| Attachment id | The safe folder name made by the server for one stored file, shaped `att-YYYYMMDD-HHMMSS-<8 hex>`. |
| Prompt block | The text the server adds to the model message for the attached text files, with the file name and a clear begin and end marker per file. |
| Token / context | The units a model reads and the window it can read at once. A big file uses many tokens; see [[Context Limits and GGUF Scan]]. |

## Limits (from `scripts\website_service.py`)

| Rule | Value |
| --- | --- |
| Largest text file | 256 KB (`ATTACH_MAX_TEXT_BYTES = 256 * 1024`) |
| Largest image | 1 MB (`ATTACH_MAX_IMAGE_BYTES = 1024 * 1024`) |
| Largest total per message | 1.5 MB (`ATTACH_MAX_MESSAGE_BYTES = 1536 * 1024`) |
| Most files per message | 10 (`ATTACH_MAX_FILES = 10`) |

Allowed text and code types include `.txt`, `.md`, `.markdown`, `.json`, `.csv`, `.tsv`, `.log`, `.py`, `.js`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.jsx`, `.html`, `.htm`, `.css`, `.scss`, `.xml`, `.yaml`, `.yml`, `.toml`, `.ini`, `.cfg`, `.conf`, `.sh`, `.bash`, `.bat`, `.cmd`, `.ps1`, `.c`, `.h`, `.cpp`, `.hpp`, `.cc`, `.java`, `.go`, `.rs`, `.rb`, `.php`, `.sql`, `.lua`, `.r`, `.swift`, `.kt`, `.kts`, `.cs`, `.vue`, `.svelte`, `.properties` and `.text`. Allowed images are `.png`, `.jpg`, `.jpeg`, `.gif` and `.webp`.

Both lists are allow-lists: an unknown or binary type is refused when you add it, with a plain sentence that names the limit. The composer never drops a file silently.

## How you add a file

There are three ways: press the **Attach files** button and pick files, drop files on the message box, or paste a text file or a copied image into the message box. Each file appears as a chip with its name, its size and a remove **x**. Nothing is sent until you press **Send**.

If a chip is removed before send, the server copy is deleted through `POST /api/attachments/delete`. When a chat is deleted, or an edited message drops an attachment, the server cleans up those stored files too (see [[Edit Resend, Branches and Reply Versions]]).

## Where files are stored and served

Upload sends the file to `POST /api/attachments/upload`. The server checks the extension, the size limits and the total for the message, then writes the file into its own folder under the data folder: `website\data\attachments\<attachment id>\`. The folder is never served as a static path. A chip is drawn from `GET /api/attachments/file` with the attachment id, and the server accepts only ids that match the strict pattern `att-<date>-<time>-<8 hex>` and stay inside the attachments folder.

## Text files and the model

When a message with text attachments is sent, `_attachment_prompt_block` in `scripts\website_service.py` builds the prompt block. Each text file is included with its file name and a clear begin and end marker, so the model can tell where one file stops and the next starts. The files count toward the message size and the context window. If a file is very large, the limits above stop it before it can flood the context.

## Images

Images are stored and saved with the message like text files. The page shows a thumbnail chip. This build has no image input path in chat, so the model never sees the pixels. The prompt block says this plainly: "Saved with the message. The model cannot read images yet." The page says the same before you send. Use [[Model Reasoning Levels]] or the vision notes in [[Main Brain - Bubba 4B]] for what the models can do outside chat.

## Worked example

1. You attach `notes.md` (2,048 bytes) and `chart.png` (120,000 bytes) in 02 Chat.
2. Two chips show: `notes.md · 2 KB` and `chart.png · 117 KB`.
3. You press Send. The upload route stores two attachment folders, the message sends, and the model reply can quote the text in `notes.md`. The image is saved; the prompt carries the "model cannot read images yet" line.
4. You try `archive.zip`. It is refused in the composer with a plain reason. You try a 400 KB `.txt`; it is refused because the text limit is 256 KB.
5. You remove the image chip before send. `POST /api/attachments/delete` removes its stored folder, and only `notes.md` travels with the message.

## Flow of one attachment

```mermaid
flowchart LR
    A[Attach files button, drop or paste] --> B[POST /api/attachments/upload]
    B --> C{Type and size checks}
    C -->|text or code up to 256 KB| D[website/data/attachments/att-id/]
    C -->|image up to 1 MB| D
    C -->|unknown or binary| E[Plain refusal in the composer]
    D --> F[Chip: name, size, remove X]
    F --> G[Send]
    G -->|text file| H[Prompt block with file name and begin/end markers]
    G -->|image| I[Saved with the message;<br/>prompt says the model cannot read images yet]
```

A chip removed before send calls `POST /api/attachments/delete`; deleting a chat or an edited-away message cleans up its stored attachments.

## Checks

`website_attachments_test.py` passes 27/27 and covers the folder creation, prompt markers, safe serving and delete cleanup. `pass142h_test.py` passes 30/30. The live browser walk reported 91/91 checks with 0 console errors. Details: `GamePlan\142h-qol-4.md`.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Composer and Controls]], [[Chat Loop and Streaming]], [[Chat History, Projects and Pins]], [[Message Queue]], [[Edit Resend, Branches and Reply Versions]]
- Related: [[Chat Model Choice Votes Panels]], [[Coding Workspace]], [[Context Limits and GGUF Scan]], [[Server and Ports]], [[Index]]
