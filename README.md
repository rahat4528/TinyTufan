# TinyTufan

A cute, soft-3D-styled male desktop cat companion for Windows 10 and 11.

See [BLUEPRINT.md](BLUEPRINT.md) for the full design, privacy rules, and roadmap.

## Quick Start (Windows)

Double-click **`run.bat`** (or run it from Command Prompt / PowerShell).

On first launch, `run.bat`:
1. Creates a local `.venv` virtual environment (requires Python 3.10+).
2. Installs the pinned dependencies from `requirements.txt`.
3. Launches Tufan silently in the background (`pythonw.exe`).

To close Tufan, right-click his icon in the Windows system tray (or right-click Tufan himself) and choose **Quit TinyTufan**.

## Running Manually

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python main.py
```

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Phase 1 Scope

- Transparent, frameless, always-on-top, single-instance desktop window with system tray icon.
- Original soft-3D male tabby cat drawn from separate shaded parts (tail, dangling back legs, torso, collar + brass tag, front paws, head, ears, expressive eyes, whiskers).
- Smooth animations: breathing, blinking (with occasional double-blinks), tail swaying, alternating leg swinging, and occasional ear twitches.
- Clean exit from the system tray or right-click menu.

## Privacy

TinyTufan does not record keystrokes or capture screenshots. See [BLUEPRINT.md](BLUEPRINT.md#privacy) for full details.
