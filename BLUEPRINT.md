# Tufan Blueprint

## 1. Role and Status
Lead developer, UI/UX designer, and tester. Approved specification updated for **Tufan (`1.2.0-rc.1`)** before the `v1.2.0` release.

## 2. Product
A playful, polished Python desktop companion for Windows featuring a realistic animated **Bangladeshi Deshi Rooster (দেশি মোরগ)** with real rooster WAV sound support and bilingual English/Bangla text bubbles.

## 3. Movement and Moods
- Transparent, always-on-top original procedural vector art with smooth 30 FPS animation (`RoosterPainter` & unified `RoosterAnimator`).
- Draggable; perches anywhere on screen and swings his legs playfully while idle-perched.
- Natural dragging, falling, landing, bouncing, dizziness, and recovery.
- Double-click while perched or a hard fling makes him tumble.
- Behaves normally during full-screen videos and games.
- **Moods (7 interactive moods + baseline `content` = 8 `Mood` enum states):** `happy` (play or petting), `bored` (ignored 10 minutes), `sleepy` (late night or long idle), `excited` (games), `focused` (timer), `dizzy` (after a fall), `upset` (after double-click), plus baseline `content`.
- `upset` survives restarts until the user chooses `"Say sorry"` or types `"sorry"` / `"দুঃখিত"`. He refuses games while upset but still delivers alerts.

## 4. Audio and Language
- Bilingual English and Bangla UI/bubbles (`lang`: `en`, `bn`, `both`).
- Rooster mode ships 5 **Public Domain real starter WAV recordings** (`crow_1..2.wav`, `cluck_1..2.wav`, `alarm_1.wav` in `rooster-sounds/`, not confirmed as Bangladeshi Deshi breed; users can replace/add `crow_1..5.wav`, `cluck_1..2.wav`, `alarm_1..2.wav`), scaled by Settings volume with ≥20 s crow gap, never synthetic/AI rooster audio, with a one-time missing-files notice appended non-destructively.
- Offline Windows SAPI and optional online Azure `bn-BD-PradeepNeural` remain cleanly gated and strictly validated against `KNOWN_AZURE_REGIONS` to prevent host injection.

## 5. Menu and Games
- Right-click menu (`Crow now!`, grouped **Play**, **Productivity**, **Settings**, plus top-level **Mute**, **Hide**, **Quit**) and tray safety menu.
- Rock Paper Scissors, Guess My Number (1–100), and 30-second Catch Me!.

## 6. Productivity and Alerts
- One-time, daily, and weekly reminders, snooze 5/10/30 minutes, and missed reminders shown sequentially at startup.
- To-do list with gentle nudges and **Exams & Deadlines** (7/3/1/0-day nudges).
- Focus timer (25/5, adjustable, persistent across restarts) + daily and weekly statistics charts.
- Water (60m), eye break (20m), and posture break (45m); coordinated to avoid pile-up and deferred during focus.
- Battery alerts at 20% and 100% while charging (safely handles desktops without batteries).
- App comments at most every 10 minutes, with process-name ignore list and off switch.
- Manual & scheduled Do Not Disturb (suppresses alerts/AI replies/update banners and holds due reminders until quiet hours end).

## 7. Extras
- Size slider (`60–180%`) and click-through mode, reversible from tray.
- Feeding grain and petting animations without harsh penalties.
- Optional geometry-only window-top walking & edge climbing, with off switches.
- Optional companion rooster friend (`FriendPetWindow`), opt-in check-only updater, and opt-in Gemini AI Chat / Push-to-Talk (off by default).

## 8. Technology and Architecture
Python **3.10–3.13** (64-bit), `PySide6-Essentials`, `psutil`, `pywin32`, SQLite in `%APPDATA%\Tufan`, `pytest`, `pytest-qt`, PyInstaller.
Folders: `tufan/{app,pet,voice,games,features,monitors,ui,storage}`, `assets`, `rooster-sounds`, `scripts`, `tests`, `docs`.

## 9. Privacy and Security
No keylogging or screenshots; reads only active app process name (and window top geometry only when window-top walking is active). Exported backups exclude API keys and auto-save existing data first. Secrets use per-user Windows DPAPI (`dpapi:`) or explicitly warn and mark fallback values with `plain:`. Check `docs/LICENSES.md` for all asset and dependency attribution.
