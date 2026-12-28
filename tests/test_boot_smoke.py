"""End-to-end boot and Settings save smoke tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.settings_window import SettingsWindow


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


def test_settings_save_does_not_crash(qtbot, tmp_path: Path) -> None:
    """Verify SettingsWindow._on_save and PetWindow updates run without error."""
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        win = PetWindow()
        qtbot.addWidget(win)
        dlg = SettingsWindow(storage, storage.load_settings(), win)
        qtbot.addWidget(dlg)
        dlg._volume_slider.setValue(65)
        with qtbot.waitSignal(dlg.settings_saved, timeout=1000) as blocker:
            dlg._on_save()
        saved: AppSettings = blocker.args[0]
        assert saved.voice_volume == 65
        win.set_volume(saved.voice_volume)
        assert win._volume == 65
    finally:
        storage.close()
