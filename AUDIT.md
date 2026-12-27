# TinyTufan Blueprint Audit (Phase 7)

Audit status of every requirement from [BLUEPRINT.md](BLUEPRINT.md) prior to tagging `v1.0.0`.

> Version tag `1.0.0` is intentionally **not** created yet. It will be tagged only after you confirm the `NEEDS MY CHECK` items pass on your Windows PC.

## Summary

| Metric | Result |
|---|---|
| Automated tests (`pytest`) | **55 passed** |
| Idle CPU (60 FPS animated) | **1.66%** normalized across cores |
| Idle memory (RSS) | **51.1 MB** |
| Hardcoded API keys / secrets | **None found** |
| PyInstaller portable build | **123.7 MB** (`dist\TinyTufan\TinyTufan.exe`, no console) |

## Requirement-by-Requirement Status

| Requirement | Status | Evidence / Notes |
|---|---|---|
| Cute male cat with soft 3D look | **PASS** | Layered `CatPainter` with gradients, contact shadows, collar + brass tag, visually inspected contact sheets |
| Speaks English (Windows offline male voice) | **NEEDS MY CHECK** | Code prefers David/Mark/George/etc. via SAPI (`win32com`); verify on your Windows voice pack |
| Speaks Bangla (`bn-BD-PradeepNeural` online) | **NEEDS MY CHECK** | Direct HTTPS REST + SSML escaping + cache + silent fallback verified via tests; test live with your own Azure key/region |
| Perch anywhere on screen & swing legs | **PASS** | `PetPhysics` + `CatAnimator` verified by unit & UI tests |
| Behaves as usual during full-screen videos/games | **NEEDS MY CHECK** | `WindowStaysOnTopHint` set; exclusive-fullscreen DirectX/Vulkan games can hide overlays by OS design |
| Draggable, right-click menu, several moods, natural falls | **PASS** | Drag/held pose, 7 moods (`happy`, `bored`, `sleepy`, `excited`, `focused`, `dizzy`, `upset`), gravity, bounce, recovery |
| Double-click while perched tumbles & stays upset until apology | **PASS** | Tested in `test_physics.py`, `test_pet_window.py`, `test_moods.py`; persists `is_upset` in SQLite across restarts |
| Apology via `"Say sorry"` or `"sorry"` / `"দুঃখিত"` | **PASS** | Menu action + `ApologyDialog` verified in tests |
| Refuses games while upset, still delivers alerts | **PASS** | `MoodEngine.can_play_games` blocks game launch while alerts/reminders continue |
| Games: RPS, Guess My Number (1–100), 30s Catch Me | **PASS** | Win, lose, reset/restart, close, and cursor-dodge screen clamping all tested |
| One-time & daily reminders, missed at startup | **PASS** | SQLite `recurrence` migration + startup missed alert + daily reschedule tested in `test_phase6.py` |
| Adjustable focus timer (25/5) with quiet mode | **PASS** | Suppresses app comments during active focus while keeping battery/timer alerts |
| Water alert (60 min) & battery alerts (20% / 100% charging) | **PASS** | Tested including desktop PCs with no battery (`battery is None`) |
| App comments (process name only, 10 min cooldown, off switch) | **PASS** | Never reads window titles or leaks names into Bangla TTS |
| Sleep/wake resilience | **PASS** | Gap >2 min triggers `"wake"`, refreshes screens, and resets water timer cleanly |
| Start with Windows default **off** | **PASS** | Default `False`; HKCU Run helper only touches registry when toggled |
| SQLite under `%APPDATA%\TinyTufan` | **PASS** | `tinytufan.db` + DPAPI-encrypted Azure key (`dpapi:` prefix) |
| Transparent always-on-top rounded bubbles with Bangla text | **NEEDS MY CHECK** | Screen clamping tested; visually verify `Nirmala UI` Bangla conjunct shaping on your PC |
| 100%–200% DPI scaling & multi-monitor clamping | **NEEDS MY CHECK** | Virtual-screen & disconnect clamping unit-tested; verify visually at 125% / 150% / 200% scaling |
| Privacy: no keylogging, no screenshots, text-only Bangla TTS | **PASS** | Audited codebase; sanitizer strips `.exe` and file paths defensively; disclosed in Settings & README |
| Offline use & network failure never crashes/freezes | **PASS** | Non-blocking worker thread, cached audio, one-time missing-key/offline bubble notice |
| Portable PyInstaller build | **PASS** | Built via `build.bat` into `dist\TinyTufan\TinyTufan.exe` |
| Clean-PC Windows test | **NEEDS MY CHECK** | See clean-PC steps in `README.md` and `MANUAL_CHECKLIST.md` |
| Tag `v1.0.0` | **PENDING USER** | Will tag after manual Windows checks are confirmed |
