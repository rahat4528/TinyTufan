# TinyTufan Blueprint & QA Audit

Strict independent QA audit against [BLUEPRINT.md](BLUEPRINT.md) prior to tagging `v1.0.0`.

> Release tag `1.0.0` is intentionally **not** created yet. Tag only after you confirm the **Needs my check** items pass on your Windows PC.

## Test & Runtime Metrics (Actually Run)

| Check | Result |
|---|---|
| Automated suite (`pytest -v`) | **67 passed in 2.98s** |
| Clean `git clone` into scratch folder | **PASS** — matches README file list (`run.bat`, `requirements*.txt`, `main.py`, `tinytufan/`, `tests/`) |
| Secret scan (current tree, full Git history, `dist/`) | **PASS** — no API keys, `.env`, `.key`, `.db`, or `secrets.json` found |
| Idle CPU (60 FPS animated, 3s sample) | **1.79%** normalized across cores |
| Idle memory (RSS, 3s sample) | **51.2 MB** |
| 2-hour continuous idle run | **Needs my check** (only short 3–4s live samples run here) |
| PyInstaller rebuild (`build.bat`) | **PASS** — **123.7 MB** (`dist\TinyTufan\TinyTufan.exe`, no secrets/DB bundled) |

## Requirement-by-Requirement Audit Table

| Requirement | Status | Evidence / Notes |
|---|---|---|
| Cute male cat with soft 3D look | **Pass** | Layered `CatPainter` with gradients, contact shadows, collar + brass tag; PNG contact sheets inspected |
| Speaks English (Windows offline male voice) | **Needs my check** | SAPI code prefers male voices (David/Mark/George/etc.) with volume/rate; live audio not verified here |
| Speaks Bangla (`bn-BD-PradeepNeural` online) | **Needs my check** | SSML escaping, HTTP 401/403 vs offline handling, cache & sanitizer unit-tested; live Azure call requires your key |
| Perch anywhere on screen & swing legs | **Pass** | Tested in `test_physics.py`, `test_animation.py`, `test_qa_regressions.py` |
| Behaves as usual during full-screen videos/games | **Needs my check** | `WindowStaysOnTopHint` set; exclusive-fullscreen DirectX/Vulkan games may hide overlays by OS design |
| Draggable, right-click menu, 7 moods, natural falls | **Pass** | Full mouse sequence, all 7 moods, gravity/bounce/dizzy/recovery, and every menu item tested |
| Double-click while perched tumbles & stays upset until apology | **Pass** | **Bug fixed!** Real Qt `press → release → press → dblclick` sequence now tested in `test_qa_regressions.py` |
| Apology via `"Say sorry"` or `"sorry"` / `"দুঃখিত"` | **Pass** | Menu action + `ApologyDialog` + SQLite `is_upset` persistence across restarts tested |
| Refuses games while upset, still delivers alerts | **Pass** | `MoodEngine.can_play_games` blocks games; Catch Me timer also stops on upset/hide |
| Games: RPS, Guess My Number (1–100), 30s Catch Me | **Pass** | Win, loss, draw (RPS), invalid/boundary inputs (0, 1, 100, 101), restart, close midway, and multi-monitor dodge tested |
| One-time & daily reminders, missed at startup | **Pass** | Tested including past due times, migration, daily advance, and completion |
| Focus timer (25/5, quiet mode), water (60m), battery (20%/100%/none) | **Pass** | Exact 20% discharging, 100% charging, 100% discharging (no alert), `battery=None`, and sleep past focus+break tested |
| App comments (process name only, 10m cooldown, off switch) | **Pass** | Cooldown, off switch, focus quiet mode, and privacy sanitizer tested |
| Sleep/wake & corrupted SQLite recovery | **Pass** | **Bug fixed!** Corrupted DB backed up to `.corrupt` and recreated cleanly with user notice |
| Offline use, missing key & wrong key (401/403) | **Pass** | **Bug fixed!** HTTP 401/403 now raises `AzureAuthError` and notifies once cleanly |
| Long Bangla text & moved taskbar | **Pass** | **Bug fixed!** Bubble capped/wrapped inside screen; `ensure_on_screen()` preserves paw ledge on top/left/right/bottom taskbars |
| Multi-monitor disconnect & 100–200% DPI scaling | **Needs my check** | Virtual bounds, disconnect recovery & Catch Me current-monitor dodge unit-tested; visually verify real DPI scaling |
| Single-instance guard | **Pass** | Real cross-process test passes (`test_single_instance.py`) |
| Start with Windows default **off** | **Pass** | Default `False`; HKCU Run key helper only writes when toggled |
| Privacy & no bundled API keys | **Pass** | No keylogging/screenshots; DPAPI-encrypted key; paths & `.exe`/`.pdf`/`.docx`/`.py`/`.txt`/`.db` stripped before Bangla TTS |
| Clean Windows PC without Python (`dist\TinyTufan\`) | **Needs my check** | Build succeeds; copy folder to a clean PC without Python and follow steps in `README.md` |
| Release tag `v1.0.0` | **Pending your check** | Not tagged yet |

## Bugs Found & Fixed During QA

1. **Real Qt double-click never tumbled (`ui/pet_window.py`, `pet/physics.py`):** Qt always fires `mousePressEvent` (setting `DRAGGED`) right before `mouseDoubleClickEvent`, causing `trigger_double_click_tumble()` to reject the click. Fixed by tracking `_state_before_press` and adding `allow_from_drag=True`.
2. **Double-click while dizzy stuck Tufan in `DRAGGED` (`ui/pet_window.py`):** Fixed by restoring `_state_before_press` if double-click isn't allowed.
3. **Corrupted SQLite database crashed startup (`storage/database.py`, `app/bootstrap.py`):** Now backs up damaged DB to `.corrupt`, recreates a clean DB, and shows a bilingual notice once.
4. **Wrong Azure API key (401/403) looked like a generic network error (`voice/engine.py`):** Added `AzureAuthError` to emit a distinct one-time `"auth_error"` notice.
5. **Catch Me ignored secondary monitors (`app/bootstrap.py`):** Now uses `pick_screen_for_point(...)` instead of hardcoded `screens[0]`.
6. **Catch Me kept running when hidden or upset, and duplicate game/settings windows could spawn (`app/bootstrap.py`):** Now stops Catch Me on hide/upset and reuses/raises existing visible dialogs.
7. **`ensure_on_screen()` broke paw ledge height above the taskbar (`pet/physics.py`):** Updated clamping to preserve `FOOT_PADDING`.
8. **Very long Bangla text could overflow screen height (`ui/speech_bubble.py`):** Added max width/height bounds and clean ellipsis truncation.
9. **Privacy sanitizer missed non-`.exe` filenames & UNC paths (`voice/base.py`):** Extended to strip UNC paths and common document/code extensions (`.pdf`, `.docx`, `.xlsx`, `.pptx`, `.txt`, `.py`, `.js`, `.ts`, `.md`, `.json`, `.db`, `.sqlite`, `.dll`, `.bat`, `.cmd`, `.ps1`).
10. **Sleep past focus + break left a stale break timer (`features/scheduler.py`):** Now ends focus cleanly when waking after both focus and break elapsed.
11. **Region case/whitespace normalization (`ui/settings_window.py`, `voice/engine.py`):** Azure region is normalized to lowercase trimmed form.
