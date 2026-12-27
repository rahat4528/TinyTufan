# Changelog

All notable changes to TinyTufan are documented here.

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
