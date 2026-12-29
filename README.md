# TinyTufan — Bangladeshi Deshi Rooster Desktop Pet

A lightweight, user-friendly Windows 10/11 desktop companion featuring a **Bangladeshi Deshi Rooster (দেশি মোরগ)** with smooth natural animations, English & Bangla text bubbles, real WAV rooster sound support, focus timer, reminders, deadlines, games, and more.

<p align="center">
  <img src="assets/deshi_rooster_demo.gif" alt="Deshi Rooster animated crow preview" width="180" />
  <img src="assets/deshi_rooster_bangla_bubble.png" alt="Deshi Rooster Bangla speech bubble" width="240" />
</p>

<p align="center">
  <img src="assets/deshi_rooster_poses.png" alt="Deshi Rooster poses: Idle, Walk, Forage, Crow, React" width="680" />
</p>

<p align="center">
  <img src="assets/deshi_rooster_comparison.png" alt="Scale Check: Adult 1.65 m vs Deshi Rooster ~45 cm" width="520" />
</p>

See [ARCHITECTURE.md](ARCHITECTURE.md), [CHANGELOG.md](CHANGELOG.md), [BLUEPRINT.md](BLUEPRINT.md), and [docs/LICENSES.md](docs/LICENSES.md).

## Quick Start (Simple & Fast)

### Option 1 — Portable ZIP (No Python Needed)
> *Note:* The older `v1.1.0` ZIP on GitHub Releases predates the Deshi Rooster-only refactor. Until **`v2.0.0`** is published, use **Option 2** (running from source) or run `.\install.bat` after cloning to build the latest Deshi Rooster edition locally.

### Option 2 — Direct from GitHub (3 Commands)
Requires **64-bit Python 3.10–3.13** (`winget install Python.Python.3.12` if missing; Python 3.14+ is not yet verified against pinned `PySide6` / `PyInstaller`):
```powershell
git clone https://github.com/rahat4528/TinyTufan.git
cd TinyTufan
.\run.bat
```
`run.bat` verifies 64-bit Python 3.10–3.13 and `.venv` `pip` health, installs compact dependencies (~85 MB download; ~279 MB installed `.venv` on disk using `PySide6-Essentials`), and launches TinyTufan.

## Real Rooster Sounds & Optional Real Photo

- **Real WAV sounds (zero synthetic/AI/cartoon imitations):**
  Includes 5 **Public Domain** starter real rooster/chicken WAV recordings (`crow_1..2.wav`, `cluck_1..2.wav`, `alarm_1.wav` from Wikimedia Commons / PDSounds; not confirmed as Bangladeshi Deshi breed). Open **Settings → Sound → Open rooster-sounds Folder** anytime to replace them with your own recordings:
  - `crow_1.wav` .. `crow_5.wav` (≥20 s automatic cooldown; **`Crow now!`** plays immediately; beak syncs to waveform!)
  - `cluck_1.wav` .. `cluck_2.wav`
  - `alarm_1.wav` .. `alarm_2.wav`
- **Optional real photo:** Drop a transparent PNG named **`rooster-photo.png`** into `%APPDATA%\TinyTufan\` (or `assets\`) to display your own real Deshi rooster photograph with gentle breathing movement.

## Easy-to-Use Interface

- **Right-click menu:** Quick **`Crow now!`**, clean groups (**Play**, **Productivity**, **Settings**), and top-level **Mute**, **Hide**, **Quit**.
- **5 scrollable Settings tabs:** **General**, **Sound**, **Focus & Alerts**, **Reminders**, **Extras & Backup**.
- **Moods:** 7 reactive moods (`happy`, `bored`, `sleepy`, `excited`, `focused`, `dizzy`, `upset`) plus baseline `content` (8 total `Mood` states).
- **Tray icon safety:** **Show Deshi Rooster**, **Bring back (reset position)**, **Click-through mode**, **Do Not Disturb**, and **Quit**.
- **Global shortcut:** Press **`Ctrl+Alt+T`** anytime to hide or recall (uses Windows `RegisterHotKey`, no keyboard hook).

## Key Features

- **Natural Rooster Behavior:** Idle (head turns, blinking, feather ruffle), Walk (1 head bob per step), Forage (scratches + deep pecks), Crow (stand tall, flap, chest out, neck stretch, beak synced to audio), React, plus dragging, perching, gravity, tumbling & persistent `upset` until apology (`Say sorry` or type `sorry` / `দুঃখিত`).
- **Productivity:** **Study Mode** (external PDF reader focus guard — **not** an embedded reader: opens validated PDFs in a standalone reader or tabless `--app` window with optional 25/50/custom countdown, blocks multi-tab browsers, locks Tufan dragging/menus/games/hotkeys, unclosable Study Bar, Yes/No Exit confirmation, keeps water/eye/posture break bubbles unless DND is on), Focus Timer (25/5 adjustable, persistent), Daily & Weekly stats, Reminders (one-time/daily/weekly + snooze 5/10/30m), To-Do List, **Exams & Deadlines** (7/3/1/0-day nudges), **Do Not Disturb** (manual + quiet hours holding reminders), **Daily Summary**, coordinated water/eye/posture breaks, battery alerts, and app comments w/ ignore list.
- **Safety & Privacy:** Secret-free **Backup & Restore** (auto-saves current data before restore), damaged-settings repair, rotating logs, **Reduced motion**, and optional DPAPI-encrypted API keys (never committed or bundled).
- **Games:** Rock Paper Scissors, Guess My Number (1–100), and 30-second Catch Me!.

## Troubleshooting

- **Nothing opens from `run.bat`:** run `.\run.bat --debug` to view full output.
- **Lost off-screen / can't click:** right-click the **tray icon** → **Bring back (reset position)** or uncheck **Click-through mode**.
- **Uninstall keeping data:** run `%LOCALAPPDATA%\TinyTufan\uninstall.bat` and answer `N` when asked to delete saved data.

## License

MIT License — see [LICENSE](LICENSE). Third-party runtime licenses are listed in [docs/LICENSES.md](docs/LICENSES.md).
