"""End-to-end boot smoke test ensuring main.py starts cleanly with a fresh database."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_real_main_boots_without_crash(tmp_path: Path) -> None:
    """Boot real bootstrap.main() under offscreen Qt with isolated APPDATA and assert exit 0."""
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["APPDATA"] = str(tmp_path)
    env["LOCALAPPDATA"] = str(tmp_path)

    script = (
        "import os, sys\n"
        "import tinytufan.app.bootstrap as b\n"
        "orig_guard = b.SingleInstanceGuard\n"
        "b.SingleInstanceGuard = lambda parent=None: orig_guard(\n"
        "    server_name='TinyTufan.SmokeTest.' + str(os.getpid()), parent=parent\n"
        ")\n"
        "def fake_exec(self):\n"
        "    self.processEvents()\n"
        "    return 0\n"
        "b.QApplication.exec = fake_exec\n"
        "rc = b.main([])\n"
        "print('BOOT_OK', rc, flush=True)\n"
        "os._exit(rc)\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res.returncode == 0, f"Boot failed! stdout={res.stdout}\nstderr={res.stderr}"
    assert "BOOT_OK 0" in res.stdout
    assert not (tmp_path / "TinyTufan" / "startup_error.log").exists()
