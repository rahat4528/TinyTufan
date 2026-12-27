# TinyTufan

A cute, soft-3D-styled male desktop cat companion for Windows 10 and 11 that speaks English and Bangla.

See [BLUEPRINT.md](BLUEPRINT.md) for the full blueprint, [AUDIT.md](AUDIT.md) for the Phase 7 requirement audit, and [MANUAL_CHECKLIST.md](MANUAL_CHECKLIST.md) for the Windows verification checklist.

## Setup & Running from Source

Requires **Python 3.10+** on Windows 10 or 11.

Double-click **`run.bat`** (or run it from Command Prompt / PowerShell):
1. Creates `.venv` automatically if missing.
2. Installs the pinned runtime dependencies from `requirements.txt` (`PySide6`, `psutil`, `pywin32`).
3. Launches Tufan silently via `pythonw.exe`.

For development and tests:
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\pytest.exe -v
```

## Usage

- **Drag & perch:** Left-drag Tufan gently to perch him anywhere (he swings his legs).
- **Fling / drop:** Fling him hard to watch him tumble, bounce on the taskbar, get dizzy, and recover.
- **Double-click while perched:** Makes him tumble and become **upset** (persists across restarts). While upset, he refuses games until you apologize — right-click → **Say sorry** or **Type apology...** (`sorry` / `দুঃখিত`). Alerts and reminders still fire normally.
- **Right-click menu:** **Say sorry**, **Games** (Rock Paper Scissors, Guess My Number 1–100, 30s Catch Me!), **Moods** (preview all 7 moods), **Reminders**, **Start/Stop Focus Timer**, **Settings**, **Language**, **Mute**, **Hide**, **Drop to taskbar**, **Quit TinyTufan**.
- **System tray icon:** Double-click or right-click to restore Tufan, launch games, toggle Focus Timer, open Settings, or quit anytime.

## Azure Speech API Key (Optional, for Bangla Voice)

English uses the **offline Windows SAPI male voice** automatically.

For online Bangla speech (`bn-BD-PradeepNeural`):
1. Create a free/paid Azure AI Speech resource in the Azure Portal.
2. Open TinyTufan → right-click → **Settings**.
3. Enter your **Azure Speech Key** and **Azure Region** (e.g. `southeastasia`) and click **Save**.

- Keys are **never bundled or committed**. Each user supplies their own.
- On Windows, keys are encrypted per-user at rest with **Windows DPAPI** in `%APPDATA%\TinyTufan\tinytufan.db`.
- Synthesized Bangla audio is cached locally under `%APPDATA%\TinyTufan\audio_cache\`.
- If offline or without a key, Tufan continues showing speech bubbles and explains the issue once.

## Packaging (Portable Windows App)

```powershell
build.bat
```

Output is created at `dist\TinyTufan\TinyTufan.exe` (heavy unused Qt modules like `QtWebEngine`, `QtPdf`, `QtQuick`, and `QtQml` are excluded).

### Clean-PC Test Steps

1. Copy the entire `dist\TinyTufan\` folder onto a Windows 10/11 PC **without Python installed**.
2. Double-click `TinyTufan.exe`.
3. Confirm Tufan appears on screen with transparent edges, smooth animation, and a system tray icon (no console window).
4. Drag, perch, fling, and double-click Tufan; confirm apology restores his mood even after closing and reopening.
5. Open **Settings**, verify defaults, add a reminder, and test English speech (and Bangla speech with your own Azure key).
6. Quit from the tray icon (**Quit TinyTufan**) and confirm no background process remains.

## Privacy

- **No keylogging** and **no screenshots**.
- Active-app comments read **only the process name** locally (never window titles or file names).
- The **only network call** is optional Bangla TTS via Azure Speech, sending only the sanitized text to be spoken—never app or file names.

## Troubleshooting

- **Tufan won't appear:** Launch again to bring the running instance to front, or right-click the **TinyTufan** tray icon → **Show Tufan**.
- **No English voice:** Check Windows *Settings → Time & language → Speech* to verify a male English voice (e.g., Microsoft David/Mark) is installed.
- **No Bangla voice:** Verify your Azure key, region, and internet connection in **Settings**. Check **Mute** is unchecked and **Volume** > 0%.
- **Reset local data:** Close TinyTufan and delete `%APPDATA%\TinyTufan\tinytufan.db` (and optionally `audio_cache\`).
- **Windows SmartScreen warning on portable exe:** Expected for unsigned locally built apps; click *More info → Run anyway* for your own build.
