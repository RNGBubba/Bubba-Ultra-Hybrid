# Edit Resend, Branches and Reply Versions

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `scripts\website_service.py` and `website\app.js` (pass 142f, 2026-12-29). No model was loaded for this note.

This note explains two ways to change a chat without losing what was there before: **Edit and resend** on a user message, and **Regenerate** on an assistant reply. The old path is kept as a branch on disk; older replies for the same question are kept as numbered versions. Read [[Chat History, Projects and Pins]] for chat files and [[Chat Loop and Streaming]] for the turn that runs after a resend.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Edit and resend | Changing a message you sent earlier and sending it again. The messages after it are replaced in the visible chat. |
| Branch | A saved copy of the chat as it was before an edit. It is a JSONL file under the branches folder. |
| Branch id | The name of a branch file: `<chat_id>.<stamp>.<hex>` (the chat id, a time stamp and a short hex tail). |
| Restore | Putting a saved branch back as the live chat. |
| Reply version | One assistant answer for the same user message. Answers to the same prompt share a reply group and are numbered 1, 2, 3 and so on. |
| `reply_group` | The id that ties the versions of one reply together in the chat file. |
| `version_index` | The number of one version inside its reply group. |
| Regenerate | Asking the model for another answer to the same user message. The old answers stay as earlier versions. |

## Edit and resend

Every user message in 02 Chat and 02 Coding has an **Edit** button. The button is shown on saved messages only; it is refused while a reply is running.

1. Press **Edit**. The full original text goes into the message box, an edit bar appears ("Editing your message. Send to replace it, or press Esc to cancel.") and the box takes focus. **Cancel edit** or Escape closes the bar and gives your earlier draft back.
2. Change the text and press **Send**. A plain confirm asks how many replies and later messages will be replaced, and says that the earlier messages stay saved in history. Cancel if you change your mind.
3. The server first saves the current chat as a branch, then drops the target message and everything after it from the live chat, appends the edited message, and runs the turn as usual. Attachments of dropped messages are cleaned up.

Chat branches live under `website\data\chat\branches\`. Coding branches live under `website\data\coding\chat\branches\<project id>\`. `GET /api/chat/branches` lists branches for a chat; `POST /api/chat/branch/restore` puts one back. The matching coding routes do the same for a coding chat. A message that differs from the saved original shows a small **Edited** badge.

## Reply versions

Press **Regenerate** under an assistant reply to get another answer. On the server, the replacement assistant record joins the same `reply_group` with the next `version_index`. The chat history returns the list of versions for that reply, and the page shows small `‹` and `›` arrows with a count such as `1 of 2`, plus a **Newest** marker. Only one version is shown at a time; the other versions stay on disk with their own time and text.

Copy copies the version currently on screen. Regenerate is refused while a reply is streaming, so two turns never race on the same reply group. If you edit a user message after regenerating, the newer branch includes the versions as they were at that moment.

```mermaid
flowchart LR
    A[Live chat with 1 reply] --> B{Edit user message}
    B --> C[Save branch JSONL]
    C --> D[Drop target message and later]
    D --> E[Send edited message]
    E --> F[New live chat]
    F --> G{Regenerate reply}
    G --> H[Add version 2 in same reply_group]
    H --> I[Arrows: 1 of 2]
```

## Worked example

1. You ask "Explain the memory tiers." The reply is version 1 of group `rg-1`.
2. You press **Regenerate**. The new reply is version 2 of `rg-1`. The page shows `2 of 2` with a Newest mark; the `‹` arrow shows version 1 again.
3. You press **Edit** on your question, fix a typo and confirm. The server saves the whole chat to `website\data\chat\branches\chat-20261229-101530-a1b2.20261229-102012-4f2a.jsonl` (example shape), drops the old question and both replies from the live chat, and sends the fixed question. The edited question carries an **Edited** badge.
4. Later you open the branch list and press **Restore** on that branch. The chat goes back to the state before the edit, with both reply versions intact.

## Limits and honest notes

- A branch is a full copy of the chat at that moment; it is not a short diff.
- The live chat only shows the newest branch path. Earlier branches stay on disk until you delete the chat or remove the branch files yourself.
- Editing replaces the message and every later message in the live chat. The confirm counts them before anything is dropped.
- Branch files sit inside the data folder, which is never served to the browser.

## Checks

`pass142f_test.py` passes 19/19. The live browser walk (with Stop, queue and attachment walks) reported 93/93 checks with 0 console errors. Details: `GamePlan\142f-qol-2.md`.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Loop and Streaming]], [[Chat History, Projects and Pins]], [[Chat Attachments and Images]], [[Message Queue]], [[Chat Composer and Controls]]
- Hub: [[Chat Model Choice Votes Panels]]
- Related: [[Coding Chat and Change Log]], [[Coding Workspace]], [[Chat History, Projects and Pins]], [[Index]]
