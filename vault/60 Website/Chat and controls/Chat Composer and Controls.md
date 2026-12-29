# Chat Composer and Controls

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `website\index.html` and `website\app.js`. No model was loaded for this note.

The composer is the message box and its buttons at the bottom of **02 Chat** and **02 Coding**. It is built to stay small: one main row holds the controls you use most, and a **More** fold holds the rest. This note walks through each control and the reply display tools around it. Read [[Chat Loop and Streaming]] for what happens after Send, and [[Trainer Website]] for the whole site.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Composer | The form at the bottom of the chat: command bar, edit bar, attach bar, message box and control rows. |
| Main row | The always-visible row with Mode, Model, Reasoning, Stop and Send. |
| More fold | The closed `<details>` block named **More** that holds Agent, Tools and other less-used controls. |
| Markdown | A simple text markup for headings, bold, lists, tables, links and code blocks. The page draws it as safe page elements. |
| Fenced code block | A block wrapped in three backticks. The page draws it as a code box with a label and a Copy button. |
| Delta / streaming | Reply text that arrives in pieces while the model writes. See [[Chat Loop and Streaming]]. |
| Stop | The button that ends the running reply at once. Esc also stops. |

## The message box and its rows

- **Command menu and edit bar.** Typing `/` opens the command menu (see [[Slash Commands]]). Editing an old message shows the edit bar ("Editing your message. Send to replace it, or press Esc to cancel.") with **Cancel edit** (see [[Edit Resend, Branches and Reply Versions]]).
- **Attach bar.** The paperclip **Attach files** button opens the file picker. Attachment chips sit above the box; see [[Chat Attachments and Images]].
- **Message box.** A text area two rows tall, at most 8000 characters. The placeholder reads: "Ask Bubba anything... (Enter sends, Shift+Enter makes a new line, / opens commands)".
- **Main row.** Mode picker (Auto, Mode A Quick, Mode B Standard, Mode C Deep, Mode D Max, Off), Model picker (searchable; see [[Model Picker and Search]]), Reasoning picker, **Stop** and **Send**. Stop is hidden while idle and appears while a reply runs (pass 142e, 2026-12-29). It has the hover title "Stop the reply now (Esc also stops)".
- **More fold.** Holds the Agent picker (None or a saved agent) and the Tools picker (Auto, All, None, or one service named below it: Memory, J-Space, Graph).

While a reply runs, the connector stays usable and new messages go to the numbered queue (see [[Message Queue]]). If the token limit is set for the chat, the turn pauses at the limit and shows the resume bar; see [[Token Limits and Resume]].

## Reply display and copy buttons

Replies are drawn from safe text, never from raw HTML. Headings, bold, italic, inline code, lists, tables and links are built as page elements. Links open in a new tab and only `http(s)://` and `mailto:` addresses are allowed. Anything else, including raw HTML, is shown as plain text, so a model answer cannot inject a script or a harmful link into the page.

Fenced code blocks get a box with a language label and their own **Copy** button. A block starting `user@host:~$` is labelled **Command**, and a unified diff with `---` and `+++` lines is labelled **Diff**. Each whole reply also has a **Copy** button. The button copies the text, changes its label to **Copied** for a moment, and uses a fallback when the browser clipboard is not available. A failed copy says so in plain words; it never claims success.

Under each reply, the meta line shows the model that answered, the mode line, rounds, time, token total and the tool panels. **Good** and **Bad** vote buttons and the folded Memory, J-Space and Graph panels follow [[Chat Model Choice Votes Panels]].

## Worked example

1. You open 02 Chat. The main row is visible: Mode `Auto`, Model `Auto`, Reasoning `Auto` and **Send**. The browser walk checked this layout at 1366x768 and at 390x844.
2. You press **More**, set Tools to `Auto`, and press **More** again to close the fold. The choice sticks for the chat.
3. You paste a fenced Python code block in the question. The reply renders the code block with a Python label and a Copy button. A second block holds a shell command and is labelled Command.
4. While the answer streams, the **Stop** button appears in the main row. Press Esc and the turn stops; the partial reply stays visible with a plain line saying it was stopped.
5. You press Copy on the reply. The button reads Copied, and the reply text is in your clipboard.

## Checks

`pass142e_test.py` passes 24/24. The live browser walk reported 85/85 checks at 1366x768 and 390x844 with 0 console errors. Details are in the GamePlan report for pass 142e.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Loop and Streaming]], [[Model Picker and Search]], [[Chat Attachments and Images]], [[Message Queue]], [[Edit Resend, Branches and Reply Versions]], [[Slash Commands]], [[Prompts, Auto Rules and Tool Precedence]], [[Chat History, Projects and Pins]]
- Hub: [[Chat Model Choice Votes Panels]]
- Related: [[Bubba Modes and Stop]], [[Token Limits and Resume]], [[Coding Chat and Change Log]], [[Index]]
