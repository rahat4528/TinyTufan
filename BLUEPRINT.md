# TinyTufan Blueprint

## 1. Role and Status
Lead developer, UI/UX designer, and tester. Planning is complete and this blueprint is approved. Deliver a finished, production-ready app, reusing and extending existing verified code.

## 2. Product
A playful, polished Python desktop pet for Windows. Tufan is a cute male cat with a soft 3D look and a manly voice who behaves like a tiny friend.

## 3. Movement and Moods
- Transparent, always-on-top; original art with smooth animation.
- Draggable; perches anywhere on screen and swings his legs.
- Natural dragging, falling, landing, bouncing and recovery.
- Double-click while perched or a hard fling makes him tumble.
- Behaves as usual during full-screen videos and games.
- Moods: happy (play or petting), bored (ignored 10 minutes), sleepy (late night or long idle), excited (games), focused (timer), dizzy (after a fall), upset (after double-click).
- Upset survives restarts until I choose "Say sorry" or type "sorry" / "দুঃখিত". He refuses games but still delivers alerts.

## 4. Voice and Language
English and Bangla. Offline Windows male voice for English; Azure `bn-BD-PradeepNeural` for Bangla. Users enter their own API key in Settings. Includes speech bubbles, caching, mute, volume, queued lines, and offline fallback. Speech never freezes the app.

## 5. Menu and Games
- Right-click menu for every feature, language, settings, hide, and quit, plus a tray icon.
- Rock Paper Scissors, Guess My Number (1-100), and 30-second Catch Me.

## 6. Productivity and Alerts
- One-time, daily, and weekly reminders, snooze 5/10/30 minutes, and missed reminders at startup.
- To-do list with gentle nudges.
- Focus timer (25/5, adjustable), daily and weekly statistics.
- Water every 60 minutes, eye break every 20, posture every 45; they do not pile up and wait during focus.
- Battery alerts at 20% and at 100% while charging; handle no battery.
- App comments at most every 10 minutes, with ignore list and off switch.

## 7. Extras
- Size slider and click-through mode, reversible from the tray.
- Feeding and petting without harsh penalties.
- Walking on window tops, with an off switch.
- Character packs, using only original or licensed art.
- AI chat and push-to-talk voice commands: propose service, cost, and privacy effects and get approval first. Off by default.

## 8. UI/UX
Warm colors, rounded speech bubbles that stay on screen, readable Bangla, small game panels, simple settings window, and clear error messages.

## 9. Technology and Architecture
Python 3.10+, PySide6, Windows SAPI, Azure Speech, `psutil`, `pywin32`, SQLite in `%APPDATA%\TinyTufan`, `pytest`, `pytest-qt`, PyInstaller.
Folders: `app`, `pet`, `voice`, `games`, `features`, `monitors`, `ui`, `storage`, `assets`, `tests`, and `docs`.
Monitors send events to a behavior state machine that controls animation and speech. Database migrations, error logs, single-instance control, Windows 10/11, multiple monitors, and 100-200% scaling. Easy source setup with `run.bat`; portable packaged build. Start with Windows is off.

## 10. Privacy and Open Source
No keylogging or screenshots; read only the active app's process name (and window top geometry only when window-top walking is enabled). Only Bangla speech text and approved AI features go online; never send app or file names. Store keys securely (DPAPI) and never commit or bundle them. Check and credit licenses; never copy unlicensed code.

## 11. Phases
1. Setup and character: `run.bat` starts him on a fresh PC.
2. Movement: he never gets lost off screen.
3. Moods and apology: every mood can be triggered.
4. Voice: both languages work; network failures are harmless.
5. Menu and games: each game can be won, lost, and closed.
6. Productivity and alerts: data survives restart and sleep.
7. Extras: each can be turned off.
8. Final QA and release.

## 12. Testing
Unit, UI, and regression tests. Test offline use, wrong API key, sleep and wake, no battery, corrupted data, opening twice, and a 2-hour idle run for CPU and memory. Check Git history for keys. Test the package on a clean PC. Finish with a table of every requirement marked Pass, Fail, or Needs my check.

## 13. Working Rules
Private GitHub repository. Continue through the phases without waiting for new prompts; commit, push, and report progress after each. Ask one short question at a time only when input or approval is needed. Never claim untested work was tested. No placeholders. Tag `1.0.0` only after manual Windows checks are confirmed.
