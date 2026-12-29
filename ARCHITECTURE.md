# Tufan Architecture (Plain-Language Guide)

Tufan is split into small, focused folders so each part has one clear job.

## High-Level Diagram

```mermaid
flowchart LR
    M["Monitors\n(battery, active app,\nwindow tops)"] --> S["Scheduler\n(timers, breaks, DND,\nreminders, summaries)"]
    U["User Actions\n(drag, double-click,\nmenu, hotkey, Study Mode)"] --> B["App Controller\n(bootstrap.py)"]
    S --> B
    B --> P["Pet Brain & Art\n(physics, moods, rooster\nanimation & painter)"]
    B --> UI["Windows & Dialogs\n(pet, bubble, tray, Study Bar,\nsettings, games, lists)"]
    B --> V["Audio\n(real rooster WAVs,\nvolume/mute/DND)"]
    B <--> DB["Local Storage\n(SQLite in %APPDATA%\\Tufan,\nDPAPI secrets, migration)"]
```

## Folder Map

| Folder | What lives here |
|---|---|
| `tufan/app/` | Startup (`bootstrap.py`), logging & crash hooks, single-instance guard, autostart (w/ legacy migration), global hotkey, check-only updater |
| `tufan/pet/` | Rooster drawing (`rooster_painter.py`), unified animation (`rooster_animation.py`), physics, moods, dialogue lines, festivals, edge climbing |
| `tufan/ui/` | Pet window (`93 × 124` default), companion friend, speech bubble, tray icon, Settings (`Test sound`), Study Mode launcher/HUD, First-Run Guide, Startup Briefing, Reels Counter, games, To-Do, Deadlines, Stats, AI Chat |
| `tufan/features/` | Scheduler, dedicated Study Mode focus guard (`study_mode.py`), Daily Instagram Reels counter (`reels.py`), Cortana-inspired Startup Briefing (`startup_briefing.py`), Do Not Disturb, Deadlines countdown, Daily Summary, optional Gemini AI chat client |
| `tufan/monitors/` | Battery & active process name (`system.py`), geometry-only window tops (`window_tops.py`), optional local webcam stare detector (`eye_tracker.py`) |
| `tufan/voice/` | Real rooster WAV manager (`animal_audio.py`), PCM volume scaling, legacy TTS adapters, cache, PTT recorder |
| `tufan/games/` | Pure-Python logic for Rock Paper Scissors, Guess My Number, and Catch Me |
| `tufan/storage/` | SQLite database (`tufan.db`), safe copy-only legacy migration (`migration.py`), Windows DPAPI secret encryption, secret-free JSON backup/restore (accepts legacy `tinytufan-backup`) |
| `rooster-sounds/` | 5 Public Domain real starter WAV recordings (`crow_1..2`, `cluck_1..2`, `alarm_1`) |
| `scripts/` | Optional helper batch scripts (`build.bat`, `install.bat`, `uninstall.bat`) |
| `assets/` | Procedurally generated `tufan.ico`, screenshots, comparison chart, and demo GIF |
| `tests/` | Automated unit, UI, migration, sound, and installer tests (`pytest`) |

## Where Your Data Lives

All personal data lives in **`%APPDATA%\Tufan\`**:
- `tufan.db` — settings, reminders, tasks, deadlines, focus statistics.
- `tufan.log` — rotating error log (secrets automatically redacted).
- `rooster-sounds/` — optional user-added real WAV overrides.
- `pre_restore_backup_*.json` — automatic safety snapshot created before any restore.

On first launch, existing data in `%APPDATA%\TinyTufan\` is safely **copied** (never deleted) into `%APPDATA%\Tufan\`, and Windows DPAPI keys decrypt unchanged for the same Windows user account.
