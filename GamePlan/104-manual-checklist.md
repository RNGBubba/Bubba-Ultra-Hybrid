# Pass 104 manual checklist (real FreeDive, real mouse)

Run this only on a PC with FreeDive installed and the vendored runtime in place, with your own hands off the mouse during automated steps. The fake-helper and runtime tests prove the wrapper and the offline runtime; this list proves the real screen and real mouse. Pass 104b installed the vendored runtime and ran the self-check only (no screenshot, no mouse, no window); steps 2 to 14 were not run here.

1. Done in pass 104b: the runtime and pinned wheels are in `tools/freedive/vendor` and `freedive_runtime_test` proved the imports and `/health` `runtime_ready: true`. Rebuild offline if needed with `tools/freedive/vendor/install-offline.cmd` (see `tools/freedive/vendor/README.md`).
2. Start the stack with `Start-Bubba.cmd`; confirm `http://127.0.0.1:8090/health` shows `runtime_ready: true` (or 8091/8092 if 8090 was busy) and the other ports are unchanged.
3. Open `http://127.0.0.1:8089`. On 02 Chat and 03 Coding the toggle reads `FreeDive: OFF` in grey. Ask for a screenshot; the reply is a clear `FreeDive is off` error, and no helper starts.
4. Click the toggle. The consent box opens every time. `I agree — turn on FreeDive` stays disabled until you tick the box; Cancel leaves it OFF.
5. Tick the main box only, turn it on, and check the banner `Computer is being controlled by FreeDive.` with `Stop now` appears in the chat and the toggle is lit.
6. Ask the chat for a screenshot. Confirm the picture in the reply matches the real screen, and the meta line lists `computer use: freedive_screenshot`.
7. Ask for a click without ticking the whole-screen line. It is refused with a plain whole-screen consent message and the mouse does not move.
8. Turn it off, turn it on again, tick both consent lines. Ask for one click on a safe test page; the real pointer clicks at the stated point. Deny-list check: ask to open a protected folder or drive from the private list; it is refused before any helper call.
9. Ask for a click with approval on `ask` (02 Chat default). The reply says the action waits; nothing happens until Keep; Undo drops it with no click. Check the 03 Coding Change log shows the same pending row.
10. Hold a key or start a drag step, then press `Stop now`. The stop message lists the released keys/buttons, the toggle goes off, and Task Manager shows no helper python process left.
11. Turn it on, start a step, then press Esc twice within one second. It stops the same way; one Esc does nothing.
12. Move the mouse or type during a Whole screen step. It stops at once (Whole screen only).
13. With a window running as administrator focused, press Esc twice; record whether it stops. Then click `Stop now` and record the result.
14. Check `data/freedive` holds the helper files and shots, and that no new FreeDive folder appeared under the real user profile (`%USERPROFILE%\.freedive`, `AppData\Roaming\FreeDive`, `AppData\Local\FreeDive`). Search the user profile folders for `freedive` and record what, if anything, is there.

Record each step as pass or fail with the date, and attach the log lines.
