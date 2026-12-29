"""Live Windows and structural regression tests for run.bat and scripts/*.bat."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_batch_scripts_contain_required_safety_guards() -> None:
    run_txt = (ROOT / "run.bat").read_text(encoding="utf-8")
    build_txt = (ROOT / "scripts" / "build.bat").read_text(encoding="utf-8")
    inst_txt = (ROOT / "scripts" / "install.bat").read_text(encoding="utf-8")
    uninst_txt = (ROOT / "scripts" / "uninstall.bat").read_text(encoding="utf-8")

    # run.bat and build.bat check 64-bit Python 3.10-3.13 and pip health
    for txt in (run_txt, build_txt):
        assert "3,10" in txt and "3,13" in txt
        assert "struct.calcsize('P')*8 == 64" in txt
        assert "-m pip --version" in txt

    # build.bat creates Tufan.exe, copies rooster-sounds, and creates Tufan-portable.zip
    assert "--name Tufan" in build_txt
    assert "assets\\tufan.ico" in build_txt
    assert "Tufan-portable.zip" in build_txt
    assert "rooster-sounds" in build_txt
    assert 'cd /d "%~dp0.."' in build_txt

    # install.bat requires verified runtime files, mirrors _internal, stamps .tufan_install
    assert "Tufan.exe" in inst_txt and "_internal" in inst_txt
    assert "/MIR" in inst_txt
    assert ".tufan_install" in inst_txt
    assert "StartsWith($d1" in inst_txt
    assert 'cd /d "%SCRIPT_DIR%\\.."' in inst_txt

    # uninstall.bat self-relocates, requires valid .tufan_install content, prompts first, exits %RC%
    assert "--from-temp" in uninst_txt
    assert ".tufan_install" in uninst_txt
    assert "CONFIRM_UNINST" in uninst_txt
    assert "exit /b %RC%" in uninst_txt


@pytest.mark.skipif(sys.platform != "win32", reason="Windows batch test requires cmd.exe")
def test_uninstall_bat_live_refuses_unverified_dir_and_cancel_preserves_files(tmp_path: Path) -> None:
    """Live-run scripts/uninstall.bat in an isolated LOCALAPPDATA/APPDATA sandbox."""
    local_app = tmp_path / "LocalAppData"
    app_data = tmp_path / "AppData"
    install_dir = local_app / "Tufan"
    install_dir.mkdir(parents=True)
    app_data.mkdir(parents=True)

    exe_dummy = install_dir / "Tufan.exe"
    exe_dummy.write_bytes(b"stub")
    env = os.environ.copy()
    env["LOCALAPPDATA"] = str(local_app)
    env["APPDATA"] = str(app_data)

    res_missing = subprocess.run(
        ["cmd.exe", "/c", str(ROOT / "scripts" / "uninstall.bat")],
        env=env,
        input="N\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res_missing.returncode == 1
    assert "Install marker missing" in res_missing.stdout
    assert exe_dummy.exists()

    marker = install_dir / ".tufan_install"
    marker.write_text("SomeOtherApp\n", encoding="utf-8")
    res_bad_marker = subprocess.run(
        ["cmd.exe", "/c", str(ROOT / "scripts" / "uninstall.bat")],
        env=env,
        input="Y\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res_bad_marker.returncode == 1
    assert "marker content is invalid" in res_bad_marker.stdout
    assert exe_dummy.exists()

    marker.write_text("Tufan\n", encoding="utf-8")
    res_cancel = subprocess.run(
        ["cmd.exe", "/c", str(ROOT / "scripts" / "uninstall.bat")],
        env=env,
        input="N\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res_cancel.returncode == 0
    assert "Uninstall cancelled" in res_cancel.stdout
    assert exe_dummy.exists()
