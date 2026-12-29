# Manual Windows Verification Checklist (`2.0.0-rc.1` → `v2.0.0`)

Run through these checks on clean Windows 10/11 before publishing `v2.0.0`:

| # | Check | Steps | Expected Result |
|---|---|---|---|
| 1 | Clean path with spaces + `install.bat` | Extract the portable ZIP to e.g. `C:\Test Folder\TinyTufan\`, run `install.bat` | Copies verified build to `%LOCALAPPDATA%\TinyTufan`, stamps `.tinytufan_install`, creates shortcuts, launches Deshi Rooster |
| 2 | Source launch (`run.bat`) with & without Python | Test `run.bat` with missing Python and with 64-bit Python 3.10–3.13 | Missing Python prints `winget` command and exits 1; supported Python creates `.venv`, validates pip, launches cleanly |
| 3 | Uninstall answering `N` then `Y` | Run `%LOCALAPPDATA%\TinyTufan\uninstall.bat`: first cancel (`N`), then re-run confirming uninstall (`Y`) and keeping data (`N`) or deleting (`Y`) | First `N` cancels safely without deleting files; confirmed `Y` removes `%LOCALAPPDATA%\TinyTufan` safely from `%TEMP%` and honors `Y/N` for `%APPDATA%\TinyTufan` |
| 4 | Single instance & tray safety | Launch `TinyTufan.exe` twice; test Tray **Show**, **Bring back (reset position)**, **Click-through**, **Do Not Disturb**, **Quit** | Second launch surfaces existing rooster; tray controls toggle click-through and recover off-screen position |
| 5 | Global hotkey & contrast | Press `Ctrl+Alt+T`; open Settings & Stats in dark mode | `Ctrl+Alt+T` toggles visibility cleanly; all text, tabs, and charts remain crisp in dark mode |
| 6 | Drag, fall, tumble & persistent upset | Drag gently, fling hard, double-click while perched → restart → **Say sorry** or type `দুঃখিত` | Swings legs when perched, tumbles cleanly, stays upset across restart, unlocks games after apology |
| 7 | All moods & real WAV sounds | Trigger moods via **Play → Moods**; test with empty `rooster-sounds/` and with sample `crow_1.wav` | 7 reactive moods + `content` show distinct visuals; Volume slider scales WAV loudness; missing-WAV notice appears once without overwriting main bubble |
| 8 | Games, reminders, focus & DND | Play RPS, Guess My Number, Catch Me; test snooze 5/10/30m, Focus Timer, deadlines & DND quiet hours | Games open/win/lose/close safely (double-clicking Catch Me never tumbles); DND suppresses AI/alert popups cleanly |
| 9 | Multi-monitor, DPI & 2-hour idle | Check 100–200% scaling, moved taskbar, full-screen video, sleep/wake, 2-hour idle Task Manager check | Rooster stays clamped on screen, survives sleep/wake, keeps flat CPU/RAM, exits cleanly on Quit |
