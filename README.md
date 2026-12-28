# TinyTufan

A playful, soft-3D-styled male desktop cat companion for Windows 10 and 11 that speaks English and Bangla.

<p align="center">
  <img src="assets/tufan_demo.gif" alt="TinyTufan animated preview" width="180" />
  <img src="assets/tufan_bangla_bubble.png" alt="TinyTufan long Bangla speech bubble at 14pt" width="240" />
</p>

<p align="center">
  <img src="assets/tufan_preview.png" alt="TinyTufan skins and moods" width="540" />
</p>

<p align="center">
  <img src="assets/tufan_outfits.png" alt="TinyTufan outfits" width="640" />
</p>

<p align="center">
  <img src="assets/cat_vs_rooster_desktop_size.png" alt="Cat vs Deshi Rooster 100% desktop scale" width="420" />
  <img src="assets/deshi_rooster_demo.gif" alt="Deshi Rooster animated crow preview" width="180" />
</p>

See [BLUEPRINT.md](BLUEPRINT.md), [ARCHITECTURE.md](ARCHITECTURE.md), [CHANGELOG.md](CHANGELOG.md), [MANUAL_CHECKLIST.md](MANUAL_CHECKLIST.md), and [docs/LICENSES.md](docs/LICENSES.md).

## Quick Start (Choose One)

### Option 1: Easy Install — No Python Needed (Recommended)
1. Download **`TinyTufan-v1.1.0-Windows-Portable.zip`** from the GitHub **Releases** page.
2. Unzip it anywhere.
3. Double-click **`install.bat`** to install to `%LOCALAPPDATA%\TinyTufan` with Desktop & Start Menu shortcuts (no admin rights needed).
   - Or double-click **`TinyTufan.exe`** to run immediately without installing.

### Option 2: Run Directly from GitHub (3 Commands)
Requires **Python 3.10+**. If you don't have Python yet, install it in PowerShell:
```powershell
winget install Python.Python.3.12
```
Then copy and paste:
```powershell
git clone https://github.com/rahat4528/TinyTufan.git
cd TinyTufan
.\run.bat
```
`run.bat` automatically creates `.venv`, installs the compact pinned dependencies (~85 MB using `PySide6-Essentials`), and launches Tufan.

### Option 3: Build & Install from Source
```powershell
git clone https://github.com/rahat4528/TinyTufan.git
cd TinyTufan
.\install.bat
```
This builds `dist\TinyTufan\TinyTufan.exe`, installs it to `%LOCALAPPDATA%\TinyTufan`, and creates Desktop & Start Menu shortcuts.

To uninstall anytime, run:
```powershell
& "$env:LOCALAPPDATA\TinyTufan\uninstall.bat"
```

## Development & Tests

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\pytest.exe -q
```

## Features

- **Movement & Moods:** Drag & perch anywhere with swinging legs, natural gravity, taskbar bounce, dizziness/recovery, double-click tumble + persistent `upset` until apology (`Say sorry` or type `sorry` / `দুঃখিত`). Seven moods: `happy`, `bored` (10m idle), `sleepy` (late night / long idle), `excited`, `focused`, `dizzy`, `upset`. Refuses games while upset while still delivering alerts.
- **Voice & Language:** Offline Windows SAPI male voice for English; online Azure `bn-BD-PradeepNeural` for Bangla (your own key, DPAPI-encrypted). Includes rounded screen-clamped speech bubbles, SHA-256 audio cache, mute, volume, speed, pitch, test buttons, FIFO queue, and one-time error notices.
- **Games:** Rock Paper Scissors (with scores & reset), Guess My Number (1–100, hints, 7 tries), and 30-second cursor-dodging Catch Me!.
- **Productivity & Alerts:**
  - One-time, daily, and weekly reminders, **snooze 5/10/30 min**, and missed reminders at startup.
  - **Exams & Deadlines** countdown with automatic nudges **7, 3, and 1 days before** and **on the day**.
  - **Do Not Disturb** manual switch + scheduled quiet hours (suppresses speech/popups and delivers held reminders afterwards).
  - **Daily Summary** of today's focus time and completed tasks (configurable time + off switch).
  - To-do list (add/complete/delete/clear done) with gentle nudges and off switch.
  - Focus Timer (25/5 adjustable, persistent across restarts, quiet mode) + daily & weekly bar-chart statistics.
  - **Backup & Restore** JSON export/import (strictly excludes API keys, validates schema, auto-saves current data before restore).
  - Coordinated health breaks: **water (60m)**, **eye (20m)**, **posture (45m)** — never pile up and wait during focus.
  - Battery alerts at **20%** (discharging) and **100%** (charging); handles PCs without a battery.
  - Category-based app comments (max every 10m, process-name ignore list, off switch).
- **Menus, Shortcuts & Readability:**
  - Clean grouped right-click menu: **Play**, **Productivity**, and **Settings**, with **Say sorry** (when upset), **Mute**, **Hide**, and **Quit** directly at top level.
  - **Global show/hide shortcut** (`Ctrl+Alt+T` default, configurable) using Windows `RegisterHotKey` — **no keyboard hook**.
  - **Bubble text size** slider (`8–18 pt`) with crisp Bangla rendering (`Nirmala UI`).
- **Extras (all toggleable):**
  - **Size slider (60–180%)** & **Click-through mode** (always reversible from the tray icon).
  - **Feed treat** & **Pet Tufan** animations (no harsh penalties for being away).
  - **3 cat skins, 5 outfits & optional Deshi Rooster (দেশি মোরগ):** `Ginger`, `Midnight`, `Cloud` cat skins + `Party Hat`, `Wizard Hat`, `Sunglasses`, `Red Bowtie`, `Winter Scarf` + optional **Deshi Rooster** pack with idle/walk/forage/crow/react animations and real-WAV audio routing (`crow_*.wav`, `cluck_*.wav`, `alarm_*.wav` in `rooster-sounds\`; keeps bubbles, leaves cat voice unchanged, zero synthetic sounds).
  - **Reduced motion** option (calms cat & rooster animations) & **First-Run Guide** (`Settings → View First-Run Guide`).
  - **Tray recovery & safe reset:** **Bring Tufan back (reset position)** in tray and **Reset Settings...** with confirmation keeping all reminders, tasks, deadlines, and stats.
  - **Time-of-day greetings & optional festivals:** Morning/afternoon/evening/night greetings + New Year, Pohela Boishakh, and editable Eid date.
  - **Window-top walking** & **screen-edge climbing** (geometry-only, off by default).
  - **Second pet friend** (toggleable companion cat, off by default).
  - **Check-only update notifier** (off by default, never auto-installs; private repo uses optional DPAPI read-only GitHub token or public HTTPS `version.json`).
  - **Opt-in AI Chat & Push-to-Talk Voice Commands** (Gemini Interactions API, `gemini-helium` default, `store=false`, off by default — enter your own DPAPI-encrypted Gemini API key in `Settings → Extras & AI`).

## Optional API Keys (Enter in Settings — Never Committed)

- **Bangla Voice (Azure Speech):** Right-click Tufan → **Settings** → **General & Voice** → enter your Azure Speech Key & Region.
- **AI Chat & Push-to-Talk (Gemini):** Right-click Tufan → **Settings** → **Extras & AI** → enable AI Chat & enter your Gemini API Key.
- **Private-repo update check (Optional):** Right-click Tufan → **Settings** → **Extras & AI** → add a read-only GitHub PAT (`Contents: read`) or a public HTTPS `version.json` URL.
- **Deshi Rooster real recordings (Optional):** Drop your own licensed real WAV recordings (`crow_1..5.wav`, `cluck_1..2.wav`, `alarm_1..2.wav`) into `rooster-sounds\` beside `TinyTufan.exe` (or in `%APPDATA%\TinyTufan\rooster-sounds\`). No synthetic, AI, or cartoon sounds are bundled.

All keys are encrypted per-user with Windows DPAPI in `%APPDATA%\TinyTufan\tinytufan.db` and redacted from logs.

## Privacy & Logs

- No keylogging or screenshots. Only the active app's **process name** (and window geometry when window-top walking is enabled) is read locally.
- Network calls happen only for features you enable: Bangla TTS (sanitized text only), opt-in AI chat/push-to-talk (`store=false`, explicit user message/clip only; temp audio deleted immediately), and opt-in check-only updates.
- Logs: `%APPDATA%\TinyTufan\tinytufan.log` and `%APPDATA%\TinyTufan\startup_error.log`.

## Clean-PC Installer Test Steps (Windows 10/11 without Python)

1. Copy the unzipped portable build folder (containing `TinyTufan.exe`, `_internal\`, `install.bat`, and `uninstall.bat`) to a clean Windows PC without Python.
2. Double-click **`install.bat`**. *(Because the app is unsigned, Windows SmartScreen may show a warning — click **More info → Run anyway**.)*
3. Confirm Desktop and Start Menu shortcuts appear and launch **TinyTufan**.
4. Right-click Tufan → verify **Play**, **Productivity**, **Settings**, **Mute**, **Hide**, and **Quit** work.
5. Run `%LOCALAPPDATA%\TinyTufan\uninstall.bat`, answer `N` to keeping personal data, and verify `%APPDATA%\TinyTufan\tinytufan.db` is preserved.

## Troubleshooting

- **Nothing opens when double-clicking `run.bat`:** Run it in debug mode to see the exact error:
  ```powershell
  .\run.bat --debug
  ```
- **Can't click Tufan:** Right-click the **TinyTufan** tray icon → uncheck **Click-through mode**.
- **Tufan hidden or off-screen:** Right-click the tray icon → **Show Tufan** (or launch `TinyTufan.exe` again).
- **Windows SmartScreen warning:** Expected for unsigned locally built apps; click *More info → Run anyway*.
- **Reset local data:** Quit TinyTufan and delete `%APPDATA%\TinyTufan\tinytufan.db`.
