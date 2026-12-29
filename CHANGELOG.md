# Changelog

All notable changes to Tufan are documented here.

## [1.3.0] - 2026-12-30

### Added
- **Chrome Instagram Reels Extension (Native Messaging, Zero Open Ports):** Bundled MV3 extension (`extensions/tufan_reels_chrome/`, fixed ID `cimjibkofboklfbjlbjmodnnjaemhcga` via public-key-only `"key"`) in both `Tufan-portable.zip` and `scripts/install.bat`. Counts unique Reels watched ≥ 2 s per day (never reads messages, passwords, or history). Auto-registers `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.tufan.reels` on install/launch and removes it cleanly on uninstall while keeping `tufan.db`. `ReelsDialog` shows **Total**, **PC (Chrome)** (or **`Not connected`**), **Phone (manual)**, **Pause PC**, **Reset Today**, 7-day chart, and 2 s live refresh.
- **Screen-Staring Reminder (20 min / 20 s Reset + Video-Aware Idle Estimator):** Merged with scheduled eye breaks (`FeatureScheduler.notify_eye_break_sent()`) so alerts never double. Explicitly shows `Camera mode: Disabled (OpenCV not included in this build)` when `cv2` is absent, estimates from mouse/keyboard activity (`GetLastInputInfo`, never logs keys), and ignores idle resets during full-screen video/presentation (`SHQueryUserNotificationState`). Includes live `● CAM ON` pill with one-click **Off** when optional `opencv-python` webcam mode is installed and consented.
- **Cortana-Style Offline-First Assistant Commands:** Safe allowlisted English/Bangla commands (`time/date`, `my tasks`, `reels count`, `start/stop focus`, `dnd on/off`, `set timer`, `remind me in X min to ...`, HTTPS web search, allowlisted apps with `shell=False`). Confirmation dialog required before `clear completed tasks` or `quit tufan`. Live **`● MIC ON` / `Mic: Off`** indicator, EN/BN Gemini `store=false` speech disclosure, and `"Hey Tufan"` wake word disabled & labeled **Not available yet**.

### Fixed & Optimized
- **Idle CPU reduced >2×:** Adaptive frame-rate throttling in `PetWindow` (`10 FPS` idle perched, `~6.3 FPS` sleepy/reduced-motion/Study Mode, full `30 FPS` when dragging, falling, bouncing, tumbling, crowing, or playing Catch Me). Measured on Windows 11: `6.13%` avg CPU (10-min baseline) dropped to ~`2.5%` steady CPU with flat memory.
- **`scripts/uninstall.bat`:** Fixed self-exit `RC=1` (`The system cannot find the path specified.`) by transferring control without `call` after `%TEMP%` staging; fixed interactive `Y/N` parse-time bug and piped stdin drain by switching to `choice /c YN /n /m ...` + `<nul`; added trailing-backslash process prefix guard and `DATA_DIR` deletion check. Added live temp-sandbox tests.

## [1.2.0] - 2026-12-29

*(Published after `v1.1.0`; earlier release history below retains legacy names.)*

### Added
- **Daily Instagram Reels Counter (manual + optional hotkey):** SQLite `reels_daily` table with midnight rollover, `+1`/`-1`/reset dialog & 7-day chart (`ReelsDialog`), `Productivity → +1 Instagram Reel / Reels Counter...`, optional `Ctrl+Alt+R` `RegisterHotKey`, once-per-day limit nudge, and backup/restore support (zero scraping, zero telemetry).
- **Optional Local Eye-Tracking / Screen-Stare Alert:** Off-by-default background detector (`tufan/monitors/eye_tracker.py`) using lazy-imported `opencv-python` (excluded from default `Tufan.exe` so `Tufan-portable.zip` stays small), in-memory grayscale processing only (zero frames saved/uploaded), configurable continuous-stare threshold (`15–600 s`), brief look-away grace, cooldown, and graceful notice if `opencv-python` or a webcam is unavailable.
- **Cortana-Inspired Startup Briefing:** Optional local startup card (`Off` default / `One-time next startup` / `Every sign-in`) showing greeting, today/overdue reminders, open to-dos, upcoming deadlines, quick Focus/To-Do buttons, and optional Windows toast via env-var-isolated PowerShell WinRT call (no deprecated Cortana APIs, never disables global Windows notifications).
- **Study Mode Health-Break Silence Toggle:** Added `Silence water/eye/posture and stare alerts during Study Mode` in Settings (`study_silence_health_breaks`, default `False`).
- **`Test sound` button** in **Settings → Sound** honoring live Volume, Mute, and Do Not Disturb.
- **One Name (`Tufan`) & Safe Migration:** Renamed package `tinytufan` → `tufan`, app/exe/ZIP `TinyTufan.exe` → `Tufan.exe` / `Tufan-portable.zip`, icon `assets/tufan.ico`, shortcuts `Tufan.lnk`, and data folder `%APPDATA%\TinyTufan\` → `%APPDATA%\Tufan\`. Added copy-only legacy migration (`tufan/storage/migration.py`), legacy `HKCU\...\Run\TinyTufan` autostart migration, and backward-compatible `tinytufan-backup` restore.
- **Simplified Install & Scripts:** Moved `build.bat`, `install.bat`, and `uninstall.bat` into `scripts/` (creating `dist\Tufan-portable.zip` automatically), kept `run.bat` at root, updated `docs/ci.yml.example` to build/upload `Tufan-portable.zip`, and placed both simple install methods at the top of `README.md`.
- **Dedicated Study Mode (External PDF Reader Guard):** Separate launcher (`Start Study Mode...` in pet right-click & tray menus) that opens a validated `.pdf` (`%PDF-` header check) in an installed standalone PDF reader (`SumatraPDF`, `Acrobat`, `Foxit`, `PDF-XChange`) or an isolated tabless `--app` browser window, or attaches to an open standalone PDF window (blocking regular multi-tab browsers). Adds optional study duration (`No limit`, `25 min`, `50 min`, or `Custom 1–240 min`) with countdown and target-reached prompt (`Take a Break / Exit`, `+15 min`, or `Keep Studying`). Keeps the PDF focused, caps auto-reopens (`3` in `60 s`) before prompting to re-attach, locks Tufan dragging/games/chat/menus/hotkeys, shows an unclosable floating Study Bar with **Exit Study Mode** (Yes/No confirmation; records whole minutes to Focus Statistics), holds modal reminders until exit, and keeps Tufan perched in `FOCUSED` mood with water/eye/posture break bubbles (active by choice unless DND is on). Note: not an embedded PDF reader.
- **Custom Icon, Half Size & Unified Name:** Added multi-size `assets/tufan.ico` (`--icon` + shortcut `IconLocation`), reduced default pet size by half (`93 × 124 px`, `FOOT_PADDING=14`), and unified user-facing app/pet/shortcut names to **`Tufan`**.
- **Starter Real Rooster Sounds:** Bundled 5 Public Domain real chicken/rooster field recordings (`crow_1..2.wav`, `cluck_1..2.wav`, `alarm_1.wav`, trimmed and peak-normalized) in `rooster-sounds/`, copied by `build.bat`/`install.bat`, stopped prior async clip before rewriting scaled temp WAV, and allowed manual **`Crow now!`** to bypass the 20 s automatic cooldown.

### Fixed & Changed (QA Audit Remediation)
- **P0 Startup Crash Fixed:** Removed undefined `OUTFITS` stub in `PetWindow` and added headless boot + settings save smoke tests (`tests/test_boot_smoke.py`).
- **Rooster-Only Cleanup:** Deleted dead `tinytufan/pet/animation.py` (`CatAnimator`), unified mood/physics/interaction channels into `RoosterAnimator` and `RoosterPainter`, cleaned remaining cat wording in Bangla menu & docs, and aligned docs (`AUDIT.md`, `MANUAL_CHECKLIST.md`, `BLUEPRINT.md`, `ARCHITECTURE.md`, `docs/LICENSES.md`, `README.md`) to the Bangladeshi Deshi Rooster identity (`7 interactive moods + baseline content = 8 Mood states`, `64-bit Python 3.10–3.13`).
- **Security:** Enforced `KNOWN_AZURE_REGIONS` + `^[a-z0-9]+$` validation on Azure Speech region load, backup restore, and HTTPS host construction; added explicit `'plain:'` marker and visible Settings/bubble warning when DPAPI fallback occurs (`tinytufan/storage/secrets.py`).
- **DND, Sound & Settings:** Routed AI chat replies and auto-update bubbles through DND checks; added live Settings volume PCM scaling to `RoosterSoundManager.play_async`; appended missing-WAV notice softly without overwriting the main message; wrapped the `Reminders` tab in `QScrollArea` so all 5 tabs scroll cleanly.
- **Installers & CI Portability:** Pinned `pywin32==312; sys_platform == "win32"`, platform-gated DPAPI tests, hardened `uninstall.bat` (`%TEMP%` relocation, `.tinytufan_install` verification, confirmation prompt before removal, real exit codes), hardened `install.bat` (`/MIR` on `_internal`, scoped stop, marker file), and hardened `run.bat` (64-bit Python 3.10–3.13 + `pip` health validation).

## [1.1.0] - 2026-12-29

### Added
- **Step 2 (Highest Priority):** Manual + scheduled **Do Not Disturb** (holds reminders and delivers them when quiet hours end), secret-free **Backup & Restore** (validates JSON, excludes API keys, auto-saves current data before restore), **Exams & Deadlines** countdown with 7/3/1/0-day nudges, and **damaged-settings repair** with rotating logs that leaves reminders/tasks untouched.
- **Step 3 (Polish):** Grouped right-click menu into **Play**, **Productivity**, and **Settings** while keeping **Say sorry**, **Mute**, **Hide**, and **Quit** at top level; added **Bring Tufan back (reset position)** in the tray and **Reset Settings...** with confirmation preserving user data.
- **Step 4 (Extras):** **Daily Summary** (focus time + completed tasks, configurable time & off switch), **Global Show/Hide Hotkey** via Windows `RegisterHotKey` (no keyboard hook), **Bubble Text Size** slider (`8–18 pt`), **First-Run Guide** dialog, **Reduced Motion** option, and unsigned-app SmartScreen notice in `install.bat`.
- **Optional Deshi Rooster (দেশি মোরগ) Pack:** Original procedural Deshi rooster (`45 cm` proportion, `193 px` vs cat's `189 px` at 100% desktop scale), natural non-repeating animations (`idle`, `walk` with head bob, `forage`, `crow` with neck stretch & beak sync, `react`), and real-WAV sound manager (`crow`/`cluck`/`alarm` in `rooster-sounds\` or `%APPDATA%\TinyTufan\rooster-sounds\`, ≥20 s crow cooldown, replaces TTS while keeping bubbles, leaves cat voice untouched, one-time missing-files notice, zero synthetic audio).
- **P3-A–D:** Time-of-day greetings & festival reactions, 5 outfits, optional screen-edge climbing, toggleable second pet friend, check-only update notifier, and opt-in Gemini API AI Chat & Push-to-Talk (`gemini-helium`, `store: false`, DPAPI-encrypted key).
- **Docs & Media:** Added plain-language `ARCHITECTURE.md` with Mermaid diagram, real screenshots, animated demo GIFs, and cat-vs-rooster desktop scale comparison in `assets/`.

### Fixed
- Cut idle CPU over **2×** (`24.70%` → `8.90%` source / `11.82%` built `.exe` of one core) by switching to a 30 FPS standard timer, skipping repaints when hidden, and pausing `walk_timer` when walking/climbing are disabled.
- Switched runtime dependency from `PySide6==6.12.1` to `PySide6-Essentials==6.12.1` (~175 MB smaller fresh install — drops unused `WebEngine`/`PDF`/`Addons` wheels).
- Fixed `run.bat` `cmd.exe` syntax crash (unescaped parenthesis in `if` block), hardened `build.bat` error checks and `install.bat`, and added native Windows startup error dialog + `startup_error.log` fallback in `main.py`.
- Aligned Deshi rooster default desktop height (`179 px` → `193 px`) with feet resting cleanly on the taskbar ledge.

## [1.0.0] - 2026-12-28

### Added
- **Character & Movement:** Original soft-3D male ginger tabby cat (`Tufan`), 3 procedural skins (`Ginger`, `Midnight`, `Cloud`), breathing, blinking/double-blinks, tail sway, dangling leg swings, ear twitches, drag/perch anywhere, gravity, taskbar bounce, dizziness/recovery, multi-monitor clamping, and moved-taskbar paw ledge preservation.
- **Moods & Apology:** 7 moods (`happy`, `bored` at 10m idle, `sleepy`, `excited`, `focused`, `dizzy`, `upset`) with distinct faces, animations, and varied English/Bangla lines; double-click tumble + persistent `upset` across restarts until `"Say sorry"` or typing `"sorry"` / `"দুঃখিত"`; refuses games while upset while still delivering alerts.
- **Voice & Language:** Offline Windows SAPI male voice for English, online Azure `bn-BD-PradeepNeural` for Bangla (user-supplied key encrypted with Windows DPAPI), SHA-256 audio cache, FIFO queue, volume, speed (`rate`), pitch, **Test English / Test Bangla** buttons, immediate Mute stop, and one-time missing-key / HTTP 401 / offline notices.
- **Games:** Rock Paper Scissors (scores & reset), Guess My Number (1–100, hints, 7 tries), and 30-second cursor-dodging Catch Me with smooth eased hops.
- **Productivity & Alerts:** One-time, daily, and weekly reminders with **Snooze 5/10/30m** and top-most queued missed reminders at startup; persistent active Focus Timer (25/5 adjustable, quiet mode) + daily/weekly `QPainter` bar charts; To-Do list with counters, Clear Done, and gentle nudges; coordinated water (60m), eye (20m), and posture (45m) breaks; battery alerts (20% / 100% charging / no battery PCs); category-based app comments with cooldown, ignore list, and off switch; sleep/wake resilience.
- **Extras & Polish:** Size slider (60–180%), click-through mode reversible from tray, Feed treat & Pet animations, geometry-only window-top walking (off by default), unified WCAG AA light/dark theme (`#1F7A70` teal, `#B8472E` red, `#3A2A20` ink, `#FFF8EF`/`#FFE6C4` light, `#1F1A17`/`#2B231E` dark), Bangla menu labels, first-run tip, last-position persistence, rotating logs + global crash hooks, corrupted DB recovery, and one-click `install.bat` / `uninstall.bat` + portable PyInstaller build.
- **GitHub & CI:** Windows GitHub Actions CI (`pytest` + PyInstaller build) and issue templates for bugs and feature requests.

### Fixed
- Real Qt double-click sequence (`press → release → press → dblclick`) now tumbles cleanly when perched and never sticks in `DRAGGED` when dizzy.
- Double-clicking during active Catch Me counts as a catch instead of tumbling/upsetting Tufan.
- Fixed `install.bat` trailing-backslash `robocopy` quote escaping and batch parse-time `%errorlevel%` check.
- Fixed dark-mode contrast in Focus Statistics chart and mute race condition in background voice error notices.
- Fixed Catch Me multi-monitor dodge, duplicate game/settings windows, and sleep past focus + break.
