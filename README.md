# TinyTufan

A playful, soft-3D-styled male desktop cat companion for Windows 10 and 11 that speaks English and Bangla.

See [BLUEPRINT.md](BLUEPRINT.md), [AUDIT.md](AUDIT.md), [MANUAL_CHECKLIST.md](MANUAL_CHECKLIST.md), and [docs/LICENSES.md](docs/LICENSES.md).

## Easy Install on Windows (Recommended — No Python Needed)

1. Go to the **Releases** page on GitHub and download **`TinyTufan-Windows-Portable.zip`**.
2. Extract (unzip) the folder anywhere.
3. Double-click **`install.bat`** to install TinyTufan to `%LOCALAPPDATA%\TinyTufan` and create **Desktop** and **Start Menu** shortcuts (no admin rights required).
   - Or just double-click **`TinyTufan.exe`** to run portably without installing.

To uninstall later, run **`%LOCALAPPDATA%\TinyTufan\uninstall.bat`**.

## Run from Source (Developers)

Requires **Python 3.10+** on Windows 10 or 11.

```powershell
git clone https://github.com/rahat4528/TinyTufan.git
cd TinyTufan
.\run.bat
```

`run.bat` automatically creates `.venv`, installs pinned dependencies from `requirements.txt` (`PySide6==6.12.1`, `psutil==7.2.2`, `pywin32==312`), and launches Tufan silently via `pythonw.exe`.

For development & tests:
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\pytest.exe -v
```

## Features

- **Movement & Moods:** Drag & perch anywhere with swinging legs, natural gravity, taskbar bounce, dizziness/recovery, double-click tumble + persistent `upset` until apology (`Say sorry` or type `sorry` / `দুঃখিত`). Seven moods: `happy`, `bored` (10m idle), `sleepy` (late night / long idle), `excited`, `focused`, `dizzy`, `upset`. Refuses games while upset while still delivering alerts.
- **Voice & Language:** Offline Windows SAPI male voice for English; online Azure `bn-BD-PradeepNeural` for Bangla (user-entered key encrypted via Windows DPAPI). Includes rounded screen-clamped speech bubbles, SHA-256 audio cache, mute, volume, FIFO queue, and one-time missing-key/401/offline notices.
- **Games:** Rock Paper Scissors (with scores & reset), Guess My Number (1–100, hints, 7 tries), and 30-second cursor-dodging Catch Me!.
- **Productivity & Alerts:**
  - One-time, daily, and weekly (chosen weekdays) reminders, **snooze 5/10/30 min**, missed reminders at startup.
  - To-do list (add/complete/delete) with gentle nudges and off switch.
  - Focus Timer (25/5 adjustable, quiet mode) + daily & weekly bar-chart statistics.
  - Coordinated health breaks: **water (60m)**, **eye (20m)**, **posture (45m)** — never pile up and wait during focus.
  - Battery alerts at **20%** (discharging) and **100%** (charging); handles PCs without a battery.
  - Category-based app comments (max every 10m, process-name ignore list, off switch).
- **Extras (each can be turned off):**
  - **Size slider (60–180%)** & **Click-through mode** (always reversible from the tray icon).
  - **Feed treat** & **Pet Tufan** animations (no harsh penalties for being away).
  - **Window-top walking** (geometry-only via `win32gui.EnumWindows`, no window titles or screenshots; off by default).
  - **3 original character skins:** `Tufan (Ginger)` (default), `Midnight (Tuxedo)`, `Cloud (Snow)`.
- **AI Chat & Push-to-Talk Voice:** Off by default — awaiting provider/privacy approval.

## Azure Speech API Key (Optional, for Bangla Voice)

1. Create an Azure AI Speech resource in the Azure Portal.
2. Right-click Tufan → **Settings** → **General & Voice**.
3. Enter your **Azure Speech Key** and **Azure Region** (e.g. `southeastasia`), then click **Save**.
4. Keys are encrypted per-user with Windows DPAPI in `%APPDATA%\TinyTufan\tinytufan.db` and are never bundled or committed.

## Packaging (Portable Windows App)

```powershell
build.bat
```

Output: `dist\TinyTufan\TinyTufan.exe`. Run `install.bat` afterward to install locally with shortcuts.

## Privacy & Logs

- No keylogging or screenshots. Only the active app's **process name** (and window rectangle geometry when window-top walking is turned on) is read locally.
- The **only network call** is optional Bangla TTS via Azure Speech (sanitized text only; paths and filenames stripped defensively).
- Rotating diagnostic logs are stored at `%APPDATA%\TinyTufan\tinytufan.log` (never log API keys).

## Troubleshooting

- **Can't click Tufan:** Click-through mode is probably ON. Right-click the **TinyTufan** tray icon → uncheck **Click-through mode**.
- **Tufan hidden or off-screen:** Right-click the tray icon → **Show Tufan** (or launch `TinyTufan.exe` again).
- **Windows SmartScreen warning:** Expected for unsigned locally built apps; click *More info → Run anyway*.
- **No English voice:** Check Windows *Settings → Time & language → Speech* for an installed male English voice (David/Mark/etc.).
- **No Bangla voice:** Check your Azure key, region, internet connection, **Mute**, and **Volume** in Settings.
- **Reset local data:** Quit TinyTufan and delete `%APPDATA%\TinyTufan\tinytufan.db` (and optionally `audio_cache\`).
