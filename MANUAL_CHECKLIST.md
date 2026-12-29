# Manual Windows Verification Checklist (`1.2.0-rc.1` → `v1.2.0`)

Run through these checks on Windows 10/11 before publishing `v1.2.0`:

| # | Check | Steps | Expected Result |
|---|---|---|---|
| 1 | Portable ZIP on clean PC (no Python) | Unzip `Tufan-portable.zip` into a path with spaces (e.g. `C:\Test Folder\Tufan\`) → double-click `Tufan.exe` | Tufan (`93×124 px`) appears with rooster icon and tray icon — zero console window, no Python needed |
| 2 | Developer fresh clone | `git clone` → `.\run.bat` (test with and without Python) | Missing Python prints `winget` command; Python `3.10–3.13` (64-bit) creates `.venv` and launches Tufan |
| 3 | Sound, `Test sound`, Mute & DND | Right-click → **Crow now!**; open **Settings → Sound → Test sound**; test Volume slider, **Mute**, and **Do Not Disturb** | Real rooster crow plays immediately; Volume scales loudness; Mute and DND completely silence audio |
| 4 | Legacy data migration | Start with existing `%APPDATA%\TinyTufan\tinytufan.db` | Settings, reminders, tasks, deadlines, DPAPI keys, and custom WAVs appear in `%APPDATA%\Tufan\tufan.db`; old folder remains intact |
| 5 | Every menu item & Settings tab | Click Play (RPS, Guess, Catch Me), Feed, Pet, Moods, Focus, Reminders, To-Do, Deadlines, Stats, Daily Summary, all 5 Settings tabs (light & dark) | Every dialog opens cleanly on top with crisp contrast and zero crashes |
| 6 | Study Mode with real PDF reader | **Start Study Mode...** → pick a `.pdf` (25 min or No limit) → Alt+Tab away → close PDF with `X` → try `Esc`/`Alt+F4` on Study Bar → **Exit Study Mode → Yes, Exit** | PDF opens & stays focused; dragging/menus/games locked; closing PDF reopens (capped at 3); exit records whole minutes to Focus Statistics |
| 7 | Optional `scripts/uninstall.bat` | Run `.\scripts\install.bat`, then `%LOCALAPPDATA%\Tufan\uninstall.bat` answering `N` then `Y` | First `N` cancels safely; `Y` removes `%LOCALAPPDATA%\Tufan`, shortcuts, and Run keys while honoring `Y/N` for `%APPDATA%\Tufan` |
| 8 | Hotkey, DPI, multi-monitor & 2-hour idle | Press `Ctrl+Alt+T`; check 100–200% scaling, moved taskbar, sleep/wake, 2-hour Task Manager CPU/RAM | Never clips off-screen, flat idle memory, exits cleanly on **Quit Tufan** |
