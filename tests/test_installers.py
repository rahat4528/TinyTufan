"""Live Windows and structural regression tests for run.bat, install.bat, and uninstall.bat."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_batch_scripts_contain_required_safety_guards() -> None:
    run_txt = (ROOT / "run.bat").read_text(encoding="utf-8")
    inst_txt = (ROOT / "install.bat").read_text(encoding="utf-8")
    uninst_txt = (ROOT / "uninstall.bat").read_text(encoding="utf-8")

    # run.bat checks Python 3.10-3.13, 64-bit, and pip health before reusing .venv
    assert "3,10" in run_txt and "3,13" in run_txt
    assert "struct.calcsize('P')*8 == 64" in run_txt
    assert "-m pip --version" in run_txt

    # install.bat requires verified runtime files, mirrors _internal safely, and stamps identity marker
    assert "TinyTufan.exe" in inst_txt and "_internal" in inst_txt
    assert "/MIR" in inst_txt
    assert ".tinytufan_install" in inst_txt
    assert "StartsWith($dir" in inst_txt

    # uninstall.bat self-relocates, requires identity marker, prompts first, and returns real exit codes
    assert "--from-temp" in uninst_txt
    assert ".tinytufan_install" in uninst_txt
    assert "CONFIRM_UNINST" in uninst_txt
    assert "exit /b %RC%" in uninst_txt


@pytest.mark.skipif(sys.platform != "win32", reason="Windows batch test requires cmd.exe")
def test_uninstall_bat_live_refuses_unverified_dir_and_cancel_preserves_files(tmp_path: Path) -> None:
    """Live-run uninstall.bat in an isolated LOCALAPPDATA/APPDATA sandbox."""
    local_app = tmp_path / "LocalAppData"
    app_data = tmp_path / "AppData"
    install_dir = local_app / "TinyTufan"
    install_dir.mkdir(parents=True)
    app_data.mkdir(parents=True)

    # Copy uninstall.bat cleanly without identity marker -> must refuse with non-zero exit
    exe_dummy = install_dir / "TinyTufan.exe"
    exe_dummy.write_bytes(b"stub")
    env = os.environ.copy()
    env["LOCALAPPDATA"] = str(local_app)
    env["APPDATA"] = str(app_data)

    res_missing = subprocess.run(
        ["cmd.exe", "/c", str(ROOT / "uninstall.bat")],
        env=env,
        input="N\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res_missing.returncode == 1
    assert "Install marker missing" in res_missing.stdout
    assert exe_dummy.exists()

    # With invalid marker content, uninstall.bat refuses removal with exit code 1
    marker = install_dir / ".tinytufan_install"
    marker.write_text("SomeOtherApp\n", encoding="utf-8")
    res_bad_marker = subprocess.run(
        ["cmd.exe", "/c", str(ROOT / "uninstall.bat")],
        env=env,
        input="Y\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res_bad_marker.returncode == 1
    assert "marker content is invalid" in res_bad_marker.stdout
    assert exe_dummy.exists()

    # With valid identity marker present, answering N to uninstall confirmation exits 0 and deletes nothing
    marker.write_text("TinyTufan\n", encoding="utf-8")
    res_cancel = subprocess.run(
        ["cmd.exe", "/c", str(ROOT / "uninstall.bat")],
        env=env,
        input="N\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res_cancel.returncode == 0
    assert "Uninstall cancelled" in res_cancel.stdout
    assert exe_dummy.exists()
