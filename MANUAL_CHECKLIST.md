# Manual Windows Verification Checklist

Run through these checks on Windows 10/11 before tagging `v1.0.0`:

| # | Check | Steps | Expected Result |
|---|---|---|---|
| 1 | Fresh portable launch | Copy `dist\TinyTufan\` to a PC without Python → double-click `TinyTufan.exe` | Transparent Tufan appears with no console window and a tray icon |
| 2 | Single instance | Launch `TinyTufan.exe` a second time | No duplicate cat spawns; existing Tufan surfaces |
| 3 | Movement & double-click | Drag gently, fling hard, double-click while perched | Gentle drag perches with swinging legs; fling tumbles/bounces/gets dizzy; double-click tumbles & sets upset |
| 4 | Persistent upset & apology | Restart while upset → try a game → right-click **Say sorry** or type `দুঃখিত` | Still upset after restart; refuses games; alerts still work; apology turns happy & unlocks games |
| 5 | All 7 moods | Right-click → **Moods** → trigger each mood | Distinct face, animation, and EN/BN speech bubble |
| 6 | Voices & fallbacks | Test English SAPI, blank Azure key, wrong key, real Azure key, Mute & Volume | Male English speaks; blank/wrong key shows notice once; real Bangla speaks & caches; Mute silences audio |
| 7 | Games | Play RPS, Guess My Number (1–100), 30s Catch Me | Each can be won, lost, drawn (RPS), restarted, and closed safely |
| 8 | Reminders & snooze | Add one-time, daily, weekly reminders; close past due; click Snooze 5/10/30m | Missed reminder shows on startup; snooze reschedules; daily/weekly advance cleanly |
| 9 | To-do & Focus stats | Add/check/delete a task; run Focus Timer & open Focus Statistics | Tasks persist; completed focus session appears in daily/weekly bar chart |
| 10 | Health breaks & ignore list | Add `notepad.exe` to ignored apps; test focus quiet mode | Ignored app gets no comments; water/eye/posture wait during focus and don't pile up |
| 11 | Size & click-through | Adjust Size slider (60–180%); turn Click-through ON → turn OFF from tray | Paws stay on taskbar at all sizes; clicks pass through when ON; tray always disables it |
| 12 | Feed, pet, skins & window-top walking | Click Feed treat / Pet Tufan; switch Ginger/Midnight/Cloud; enable window-top walking | Fish treat & hearts animate; skins switch cleanly; Tufan walks on window tops & drops when closed |
| 13 | DPI / multi-monitor / full-screen / sleep | Test 100–200% scaling, moved taskbar, full-screen video, sleep/wake | Never clips off-screen or spams stale alerts |
| 14 | 2-hour idle & clean exit | Leave running 2 hours → check Task Manager → Tray → **Quit TinyTufan** | Flat CPU/memory; tray icon and process exit completely |
