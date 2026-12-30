# Tufan

A compact, friendly Windows 10/11 desktop pet featuring **Tufan** — a Bangladeshi Deshi rooster (**দেশি মোরগ**) with natural animations, real rooster/chicken WAV sounds, English & Bangla text bubbles, Study Mode, Focus Timer, reminders, deadlines, and mini-games.

## Simple Install

### For Users (No Python, No Install Script)
1. Download **`Tufan-portable.zip`** from the latest [v1.3.0 Release](https://github.com/rahat4528/Tufan/releases/latest).
2. Unzip it anywhere (even a folder path with spaces).
3. Double-click **`Tufan\Tufan.exe`**.

### For Developers (3 Commands)
Requires **64-bit Python 3.10–3.13** (`winget install Python.Python.3.12` if missing; Python 3.14+ is not yet verified against pinned `PySide6` / `PyInstaller`):
```powershell
git clone https://github.com/rahat4528/Tufan.git
cd Tufan
.\run.bat
```
`run.bat` validates 64-bit Python `3.10–3.13` and `pip`, installs dependencies (~85 MB download; ~279 MB installed `.venv` using `PySide6-Essentials`), and launches Tufan.

> Optional helper scripts live in `scripts\`: `.\scripts\build.bat` (builds `dist\Tufan\Tufan.exe` and `dist\Tufan-portable.zip`), `.\scripts\install.bat` (optional Desktop/Start Menu shortcuts), and `.\scripts\uninstall.bat` (safe removal with confirmation).

<p align="center">
  <img src="assets/deshi_rooster_demo.gif" alt="Tufan animated crow preview" width="180" />
  <img src="assets/deshi_rooster_bangla_bubble.png" alt="Tufan Bangla speech bubble" width="240" />
</p>

<p align="center">
  <img src="assets/deshi_rooster_poses.png" alt="Tufan poses: Idle, Walk, Forage, Crow, React" width="680" />
</p>

See [ARCHITECTURE.md](ARCHITECTURE.md), [CHANGELOG.md](CHANGELOG.md), [BLUEPRINT.md](BLUEPRINT.md), [MANUAL_CHECKLIST.md](MANUAL_CHECKLIST.md), and [docs/LICENSES.md](docs/LICENSES.md).

## Real Rooster Sounds & Optional Real Photo

- **Real WAV sounds (zero synthetic/AI/cartoon imitations):**
  Includes 5 **Public Domain** starter real rooster/chicken field recordings (`crow_1..2.wav`, `cluck_1..2.wav`, `alarm_1.wav` from Wikimedia Commons / PDSounds; not confirmed as Bangladeshi Deshi breed). Use **Settings → Sound → Test sound** to preview live volume, Mute, and Do Not Disturb, or click **Open rooster-sounds Folder** to replace them with your own recordings.
- **Optional real photo:** Drop a transparent PNG named **`rooster-photo.png`** into `%APPDATA%\Tufan\` (or `assets\`) to display your own real Deshi rooster photograph with gentle breathing movement.
- **Automatic data migration:** Existing data, DPAPI-encrypted keys, custom WAVs, photos, and autostart entries from `%APPDATA%\TinyTufan\` are safely copied to `%APPDATA%\Tufan\` on first launch (legacy folder stays intact as backup).

## Key Features

- **Easy UI:** Right-click Tufan for **`Crow now!`**, **`Start Study Mode...`**, grouped **Play**, **Productivity**, **Settings**, and top-level **Mute**, **Hide**, **Quit**. Default size is a compact **`93 × 124 px`** (adjustable `60%–180%`).
- **5 scrollable Settings tabs:** **General**, **Sound** (with **`Test sound`**), **Focus & Alerts**, **Reminders**, **Extras & Backup**.
- **Study Mode (External PDF Reader Guard — not an embedded reader):** Opens validated PDFs (`%PDF-` check) in a standalone reader (`SumatraPDF`, `Acrobat`, `Foxit`, `PDF-XChange`) or tabless `--app` browser window, blocks regular multi-tab browsers, offers duration countdown (`No limit`, `25`, `50`, or `Custom 1–240 min`), caps auto-reopens, locks dragging/menus/games/hotkeys, shows an unclosable Study Bar with Yes/No **Exit Study Mode** confirmation, and includes an optional toggle to silence water/eye/posture and stare alerts during Study Mode.
- **Moods:** 7 interactive moods (`happy`, `bored`, `sleepy`, `excited`, `focused`, `dizzy`, `upset`) plus baseline `content` (8 `Mood` enum states). Double-clicking while perched tumbles Tufan and keeps him upset until you apologize (`Say sorry` or type `sorry` / `দুঃখিত`).
- **Productivity & Safety:** Focus Timer (25/5 adjustable, persistent), Daily & Weekly stats, Reminders (one-time/daily/weekly + snooze 5/10/30m), To-Do List, Exams & Deadlines (7/3/1/0-day nudges), **Daily Instagram Reels Counter** (bundled Chrome MV3 extension with fixed ID `cimjibkofboklfbjlbjmodnnjaemhcga` over native messaging — zero open ports, auto-registered on install/launch, `≥ 2 s` unique Reel count, pause toggle, `"Not connected"` status — **plus** manual `+1 Phone Reel` / `Ctrl+Alt+R` hotkey, Total/PC/Phone breakdown, daily limit nudge, 7-day chart, SQLite + backup), **Screen-Staring Reminder** (off by default, `20 min` / `20 s` look-away reset, merged with timed eye breaks; camera mode disabled in the portable ZIP because OpenCV is not bundled, estimating from mouse/keyboard activity without logging keys, and full-screen video/presentation does not reset the timer), **Cortana-Style Assistant** (offline-first allowlisted EN/BN commands: time/date, tasks, Reels, focus, DND, timers, reminders, HTTPS web search, allowlisted apps only, confirmation before destructive actions, live mic indicator, `"Hey Tufan"` wake word labeled *Not available yet*), **Startup Briefing** (`Off` / `One-time next startup` / `Every sign-in` + optional Windows toast), Do Not Disturb, Daily Summary, battery alerts, app comments w/ ignore list, secret-free Backup & Restore, DPAPI secrets (`plain:` warning fallback), Reduced motion, and `Ctrl+Alt+T` global hotkey (`RegisterHotKey`, no keyboard hook).
- **Games:** Rock Paper Scissors, Guess My Number (1–100), and 30-second Catch Me!.

## Troubleshooting

- **Nothing opens from `run.bat`:** run `.\run.bat --debug` to inspect full output.
- **Lost off-screen / can't click:** right-click the **tray icon** (check the **`^`** taskbar overflow arrow) → **Bring back (reset position)** or uncheck **Click-through mode**.
- **SmartScreen warning:** unsigned `.exe` — click **More info → Run anyway** on Windows SmartScreen.

## License

MIT License — see [LICENSE](LICENSE). Third-party runtime licenses and audio/art attributions are in [docs/LICENSES.md](docs/LICENSES.md).
