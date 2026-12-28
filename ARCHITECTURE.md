# TinyTufan Architecture (Plain-Language Guide)

TinyTufan is split into small, focused folders so each part has one clear job. You can read or change one feature (for example, a game or a mood) without having to touch the whole app.

## High-Level Diagram

```mermaid
flowchart LR
    M["Monitors\n(battery, active app,\nwindow tops)"] --> S["Scheduler\n(timers, breaks, DND,\nreminders, summaries)"]
    U["User Actions\n(drag, double-click,\nmenu, hotkey, chat)"] --> B["App Controller\n(bootstrap.py)"]
    S --> B
    B --> P["Pet Brain & Art\n(physics, moods, rooster\nanimation & painter)"]
    B --> UI["Windows & Dialogs\n(pet, bubble, tray,\nsettings, games, lists)"]
    B --> V["Voice Engine\n(Windows SAPI EN,\nAzure BN, cache, PTT)"]
    B <--> DB["Local Storage\n(SQLite in %APPDATA%,\nDPAPI secrets, backup)"]
```

## How the App Works (One Tick at a Time)

1. **`main.py`** starts TinyTufan and wraps startup in an error guard. If anything crashes before Qt opens, it saves the details to `%APPDATA%\TinyTufan\startup_error.log` and shows a friendly Windows popup.
2. **`tinytufan/app/bootstrap.py`** wires all pieces together:
   - Ensures only one copy of TinyTufan runs (`single_instance.py`).
   - Loads settings and saved reminders/tasks/deadlines/stats from SQLite (`storage/database.py`).
   - Registers the optional global shortcut (`Ctrl+Alt+T`) via Windows `RegisterHotKey` (`app/hotkey.py` — no keyboard hook).
   - Starts the pet window, speech bubble, tray icon, and lightweight timers.
3. **Every 5 seconds**, `monitors/` reads only the battery level and active app's **process name** (never screenshots or keystrokes), then passes them to `features/scheduler.py`.
4. **`scheduler.py`** checks timers (focus/break, water/eye/posture breaks, reminders, to-do nudges, sleep/wake gap). When **Do Not Disturb** is on, speech and popups are suppressed and due reminders are held until quiet hours end.
5. **`pet/`** updates the Deshi rooster's physics (falling, bouncing, perching), mood (7 interactive moods: `happy`, `bored`, `sleepy`, `excited`, `focused`, `dizzy`, `upset`, plus baseline `content` = 8 states total), unified `RoosterAnimator` poses (calmed when **Reduced motion** is on), and draws him with PySide6 vector shapes and soft gradients (`RoosterPainter`).
6. **`voice/`** speaks queued lines off the UI thread so Tufan never freezes: offline Windows SAPI for English, optional Azure Speech (`bn-BD-PradeepNeural`) for Bangla with local SHA-256 audio caching.

## Folder Map

| Folder | What lives here |
|---|---|
| `tinytufan/app/` | Startup (`bootstrap.py`), logging & crash hooks, single-instance guard, autostart, global hotkey, check-only updater |
| `tinytufan/pet/` | Bangladeshi Deshi rooster drawing (`rooster_painter.py`), animation (`rooster_animation.py`), physics, moods, dialogue lines, festivals, edge climbing |
| `tinytufan/ui/` | Pet window, companion friend pet, speech bubble, tray icon, Settings, First-Run Guide, games, To-Do, Deadlines, Stats, AI Chat |
| `tinytufan/features/` | Scheduler, dedicated Study Mode focus guard (`study_mode.py`), Do Not Disturb, Deadlines countdown, Daily Summary, optional Gemini AI chat client |
| `tinytufan/monitors/` | Battery & active process name (`system.py`), geometry-only window tops (`window_tops.py`) |
| `tinytufan/voice/` | Threaded speech engine, SAPI & Azure REST adapters, audio cache, Push-to-Talk WAV recorder |
| `tinytufan/games/` | Pure-Python logic for Rock Paper Scissors, Guess My Number, and Catch Me |
| `tinytufan/storage/` | SQLite database with safe migrations & damaged-setting repair, Windows DPAPI secret encryption, secret-free JSON backup/restore |
| `tests/` | Automated unit, UI, and regression tests (`pytest`) |
| `rooster-sounds/` | Optional user-supplied real WAV recordings (`crow_*.wav`, `cluck_*.wav`, `alarm_*.wav`; empty by default) |
| `assets/` | Procedurally generated screenshots, comparison chart, and demo GIF used in `README.md` |

## Where Your Data Lives

All personal data stays in **`%APPDATA%\TinyTufan\`**:
- `tinytufan.db` — settings, reminders, tasks, deadlines, focus statistics.
- `tinytufan.log` — rotating error log (API keys and tokens are redacted automatically).
- `audio_cache/` — cached spoken audio clips so repeated lines play instantly offline.
- `pre_restore_backup_*.json` — automatic safety snapshot created whenever you restore a backup.

API keys (Azure Speech, Gemini, optional read-only GitHub token) are encrypted per Windows user via **DPAPI** (`dpapi:...`) and are **excluded** from exported backups.
