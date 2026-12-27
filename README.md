# TinyTufan

A cute, soft-3D-styled male desktop cat companion for Windows 10 and 11 that speaks English and Bangla.

See [BLUEPRINT.md](BLUEPRINT.md) for the full design and [MANUAL_CHECKLIST.md](MANUAL_CHECKLIST.md) for the Windows manual test checklist.

## Quick Start (Windows)

Double-click **`run.bat`** (or run it from Command Prompt / PowerShell).

On first launch, `run.bat`:
1. Creates a local `.venv` virtual environment (requires Python 3.10+).
2. Installs the pinned dependencies from `requirements.txt`.
3. Launches Tufan silently in the background (`pythonw.exe`).

Right-click Tufan or his system tray icon to access **Games**, **Focus Timer**, **Settings & Reminders**, **Drop to taskbar**, **Say sorry / Type apology**, and **Quit TinyTufan**.

## Features

- **Original soft-3D male cat:** Drawn from separate shaded parts with breathing, blinking (and double-blinks), tail wagging, alternating dangling leg swings, ear twitches, held pose, tumbling, squash-and-stretch bounces, and dizzy spiral eyes + stars.
- **Physics & multi-monitor:** Drag and perch anywhere, natural gravity, taskbar bounce, wall bounce, double-click tumble (stays upset until you apologize via menu or typing `sorry` / `দুঃখিত`), and automatic clamping across monitors and DPI scaling.
- **Bilingual voice:** Offline Windows SAPI male voice for English; user-configured Azure Speech (`bn-BD-PradeepNeural`) for Bangla with silent bubble fallback when unconfigured or offline.
- **Mini-games:** Rock Paper Scissors, Guess My Number, and Catch Me!.
- **Productivity & alerts:** SQLite reminders (`%APPDATA%\TinyTufan\tinytufan.db`), Focus Timer (25/5 min), Water alert (60 min), Battery alerts (20% / 100% while charging), and privacy-safe app-category comments (max once per 10 min).
- **Portable Windows build:** Run `build.bat` to generate `dist\TinyTufan\TinyTufan.exe`.

## Privacy

- **No keylogging** and **no screenshots**.
- Only the active app's **process name** is read locally (never window titles or file names).
- The **only network use** is optional Bangla speech synthesis via Azure Speech: it sends only the sanitized text to be spoken—never app or file names.
- API keys are **never bundled or committed**; each user enters their own in **Settings & Reminders...**.

## Testing

```powershell
.\.venv\Scripts\pytest.exe -v
```
