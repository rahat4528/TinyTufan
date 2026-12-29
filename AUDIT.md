# Tufan Audit (`2.0.0-rc.1`, Bangladeshi Deshi Rooster)

> Note: Code version is **`2.0.0-rc.1`** (release `v2.0.0` is **not published yet**; the public `v1.1.0` ZIP is stale). User-facing display name is **Tufan**; internal package/paths stay `tinytufan` / `%APPDATA%\TinyTufan` to preserve saved data.

| Requirement | Status | Evidence / Notes |
|---|---|---|
| Authentic Bangladeshi Deshi rooster (`দেশি মোরগ`) only, smooth animation | **Pass** | `RoosterPainter` + unified `RoosterAnimator`; cat code (`CatAnimator`, `animation.py`, `cat_painter.py`) removed |
| Perch anywhere, swinging legs, drag, fall, bounce, dizzy, recovery | **Pass** | `test_physics.py`, `test_animation.py`, `test_deshi_rooster.py`, `test_qa_regressions.py` |
| Double-click while perched tumbles & stays upset across restart | **Pass** | Real Qt `press → release → press → dblclick` regression test + SQLite `is_upset` |
| Apology via `"Say sorry"` or `"sorry"` / `"দুঃখিত"` | **Pass** | Menu + `ApologyDialog`; refuses games while upset, delivers alerts |
| 7 interactive moods (+ baseline `content` = 8 `Mood` states total) | **Pass** | `BORED` (10m), `SLEEPY` (late night / 25m), `HAPPY`, `EXCITED`, `FOCUSED`, `DIZZY`, `UPSET` + `CONTENT` |
| Real WAV rooster audio (crow/cluck/alarm) w/ volume scaling & bring-your-own disclosure | **Pass** | `RoosterSoundManager` scales PCM by Settings volume; missing WAV notice appends cleanly without overwriting bubble |
| Behaves normally during full-screen videos/games | **Needs my check** | Always-on-top flags set; exclusive-fullscreen DirectX/Vulkan may hide overlays by OS design |
| Offline English SAPI + optional online Azure `bn-BD-PradeepNeural` + strict region validation | **Pass (unit) / Needs live audio check** | `KNOWN_AZURE_REGIONS` allowlist blocks host injection (`test_step2_dnd_backup_deadlines.py`); SAPI/Azure mocked & unit-tested |
| Speech bubbles, readable Bangla, long-text clamping | **Pass** | PlainText rendering, screen clamping & font-size slider tested; visually verify Nirmala UI on Windows |
| Right-click menu & tray icon for every feature | **Pass** | `Crow now!`, grouped `Play` / `Productivity` / `Settings`, top-level `Mute`, `Hide`, `Quit` + tray recovery controls |
| RPS, Guess My Number (1–100), 30s Catch Me | **Pass** | Win, lose, draw (RPS), invalid/boundary inputs, restart, close, Catch Me double-click safe handling |
| Reminders (one-time/daily/weekly, snooze 5/10/30m), To-Do, Focus Stats, Deadlines | **Pass** | Safe SQLite schema migrations, Focus chart contrast, deadline 7/3/1/0-day nudges tested |
| Water (60m), eye (20m), posture (45m) breaks + DND suppression | **Pass** | No pile-up during focus; AI replies, scheduler alerts, and update bubbles respect DND (`test_step4_p1_fixes.py`) |
| 5 scrollable Settings tabs | **Pass** | `General`, `Sound`, `Focus & Alerts`, `Reminders`, `Extras & Backup` all wrapped in `QScrollArea` (`test_p3_occasions_outfits.py`) |
| Secrets protection (`dpapi:` / explicit `plain:` fallback warning) & backup hygiene | **Pass** | DPAPI on win32; non-DPAPI fallback explicitly prefixed `plain:` + surfaced visibly in UI (`test_voice_cache_and_secrets.py`) |
| Windows scripts (`run.bat`, `install.bat`, `uninstall.bat`) | **Pass (scripted sandbox) / Needs clean-PC check** | `uninstall.bat` self-relocation, `.tinytufan_install` identity guard, `N/Y` prompts; `run.bat` checks 64-bit Python 3.10–3.13 + pip |
| GitHub Actions CI | **Blocked (OAuth scope)** | Ready workflow maintained in `docs/ci.yml.example`; pushing `.github/workflows/ci.yml` requires `workflow` OAuth scope (`gh auth refresh -s workflow`) |
| Portable PyInstaller build & clean-PC check | **Needs my check** | Rebuild ZIP from fixed `main` after Step 9 approval and run manual clean-PC checklist |
| Publish `v2.0.0` release | **Pending approval** | Held per user instructions until manual checks pass and user approves |
