# Third-Party Licenses & Attribution

TinyTufan contains only original Python code and procedural cat art. Runtime and build dependencies are pinned in `requirements.txt` and `requirements-dev.txt`:

| Package | Version | License | Role |
|---|---|---|---|
| PySide6-Essentials | 6.12.1 | LGPL-3.0-only / Commercial | Windows UI, transparency, animation, tray |
| psutil | 7.2.2 | BSD-3-Clause | Battery status & active process name |
| pywin32 | 312 | PSF-2.0 | Windows SAPI, DPAPI, window geometry |
| pytest | 9.2.0 | MIT | Unit & regression test runner |
| pytest-qt | 4.5.0 | MIT | Qt UI test plugin |
| PyInstaller | 6.22.3 | GPL-2.0-or-later (with bootloader exception) | Portable Windows build |

Ideas for desktop-pet UX (e.g. tray click-through toggle, window-ledge snapping) are inspired by general desktop-pet conventions; no code was copied from external pet repositories.
