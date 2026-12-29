# Message Queue

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `website\app.js` (pass 142g, 2026-12-29). No model was loaded for this note.

While a reply is running, the composer in **02 Chat** and **02 Coding** stays usable. You can type the next message and press **Send** or Enter. Instead of interrupting the running turn, the message joins a numbered queue. This note explains how that queue works, where it is stored, and what happens when a reply ends, fails or is stopped. Read [[Chat Loop and Streaming]] for the running turn and [[Chat Composer and Controls]] for the composer layout.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Busy | The state while a reply is running. The Stop button is visible and the send button queues new messages. |
| Message queue | An ordered list of messages waiting for the running reply to finish. The first item sends next. |
| Queue item | One waiting message, drawn with a small order number, the text and a **Remove** button. |
| Browser storage | `localStorage`: a small key-value store inside the browser on this PC. It survives a page refresh but belongs to this browser only. |
| Queue pause | A hold set when the running reply fails, so waiting items do not fire blindly into a broken turn. |
| Send queued | A button that sends the first queued message now, without waiting for the automatic step. |
| Resume queue | A button shown after a failed reply that clears the pause and lets the queue run again. |

## How the queue behaves

1. A reply starts. The composer does not lock; you can type the next message.
2. You press **Send** (or Enter). The page adds the text to the queue with the next order number and clears the message box. The queue rows show Remove on each item.
3. When the running reply finishes, the first queued message sends by itself. The rest stay in order and wait their turn. Each queued message then follows the normal chat path (history, tools, votes and panels).
4. If the running reply fails, the queue pauses. The note says: "Queue paused because the last reply failed. Remove a message or press Resume queue to try again." You can fix or remove the bad item, then press **Resume queue**.
5. If you press **Stop** while a reply runs, the connector is cut server-side. The queue holds. The note says: "Stopped. Queued messages will send next. Press Send queued to send now." Press **Send queued** when you want the first item to go.
6. If you press Send while nothing is running, the message sends at once as usual. If the queue already holds items, the note says: "Queued. Press Send queued to send the first message."

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Busy: Send (no queue)
    Busy --> Busy: Send adds to queue
    Busy --> Idle: Reply done
    Idle --> Busy: First queued message sends
    Busy --> Paused: Reply fails
    Busy --> Held: Stop pressed
    Paused --> Busy: Resume queue
    Paused --> Paused: Remove item
    Held --> Busy: Send queued
```

## Where the queue is stored

The queue is a browser feature, not a server file. `website\app.js` keeps two keys in browser storage: `bubba-msg-queue-chat-v1` for 02 Chat and `bubba-msg-queue-coding-v1` for 02 Coding. A page refresh reads the keys back and redraws the rows, so a queued message is not lost by a refresh in the same browser. Another browser or another PC does not see the queue. The server only ever sees a message when the page actually sends it.

## Worked example

1. You send "Summarise the log file." The reply takes 20 seconds.
2. While it runs, you type "Now list the three errors." and press Enter. It appears as item 1, with a Remove button.
3. You type "Suggest a fix for the first error." and press Enter. It becomes item 2.
4. The first reply finishes. Item 1 sends by itself; item 2 waits. When item 1's reply ends, item 2 sends.
5. If item 1's reply failed, the note would show the pause sentence and both items would wait. Remove item 1, then press **Resume queue** to send item 2.

## Limits and honest notes

- Queue items are text messages. Attachments are added to the message box before send, not after a queue item is stored.
- Removing an item deletes it from browser storage at once. It does not touch the chat history.
- Because the queue lives in the browser, a chat opened in a second window has its own queue.
- The queue does not load a model by itself. The model work happens only when the website service sends the turn to llama-swap.

## Checks

`pass142g_test.py` passes 31/31. The live browser walk is recorded in `GamePlan\142g-qol-3.md` and covered adding while busy, automatic send, Remove, the failure pause and the stopped note. See also [[Token Limits and Resume]] for token-limit pauses, which are a different hold.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Composer and Controls]], [[Chat Loop and Streaming]], [[Edit Resend, Branches and Reply Versions]], [[Chat Attachments and Images]], [[Chat History, Projects and Pins]], [[Slash Commands]]
- Related: [[Coding Chat and Change Log]], [[Token Limits and Resume]], [[Bubba Modes and Stop]], [[Index]]
