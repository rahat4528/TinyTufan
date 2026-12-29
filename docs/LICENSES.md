# Third-Party Licenses & Attribution

## TinyTufan Original Assets & Provenance

TinyTufan (`2.0.0-rc.1`, user-facing name: **Tufan**) contains original MIT-licensed Python source code and procedurally generated vector art (`tinytufan/pet/rooster_painter.py`). All preview media and icons in `assets/` were rendered directly from Tufan's own `RoosterPainter` and `QPainter`:

| Asset File | Provenance & License |
|---|---|
| `assets/tinytufan.ico` | Procedurally generated multi-size app icon (16–256 px) rendered with `RoosterPainter` (MIT) |
| `assets/deshi_rooster_demo.gif` | Procedurally generated original artwork rendered with `RoosterPainter` (MIT) |
| `assets/deshi_rooster_poses.png` | Procedurally generated pose sheet rendered with `RoosterPainter` (MIT) |
| `assets/deshi_rooster_bangla_bubble.png` | Procedurally generated UI/bubble preview rendered with `RoosterPainter` (MIT) |
| `assets/deshi_rooster_comparison.png` | Procedurally generated scale guide rendered with `QPainter` (MIT) |

- **No external sprites or synthetic/AI rooster audio** are bundled.
- Starter real field recordings bundled in `rooster-sounds/` (`crow_1.wav`, `crow_2.wav`, `cluck_1.wav`, `cluck_2.wav`, `alarm_1.wav`) are **Public domain** real recordings sourced from Wikimedia Commons / PDSounds (see [rooster-sounds/README.md](../rooster-sounds/README.md); not confirmed as Bangladeshi Deshi breed). Users may drop their own recordings or `rooster-photo.png` locally to override them.

## Runtime & Build Dependencies

Dependencies are pinned in `requirements.txt` and `requirements-dev.txt`:

| Package | Version | License | Role |
|---|---|---|---|
| PySide6-Essentials | 6.12.1 | LGPL-3.0-only / Commercial | Windows UI, transparency, animation, tray |
| psutil | 7.2.2 | BSD-3-Clause | Battery status & active process name |
| pywin32 | 312 | PSF-2.0 | Windows SAPI, DPAPI, window geometry |
| pytest | 9.2.0 | MIT | Unit & regression test runner |
| pytest-qt | 4.5.0 | MIT | Qt UI test plugin |
| PyInstaller | 6.22.3 | GPL-2.0-or-later (with bootloader exception) | Portable Windows `.exe` packaging |

When redistributing the packaged PyInstaller build, `PySide6-Essentials` (Qt 6) shared libraries are included under **LGPL-3.0-only** terms (users may replace the `_internal\PySide6\` libraries; full source code is available in this repository).
