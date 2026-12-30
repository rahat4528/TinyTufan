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

    # build.bat creates Tufan.exe, copies rooster-sounds + Chrome extension, creates Tufan-portable.zip
    assert "--name Tufan" in build_txt
    assert "assets\\tufan.ico" in build_txt
    assert "Tufan-portable.zip" in build_txt
    assert "rooster-sounds" in build_txt
    assert "tufan_reels_chrome" in build_txt
    assert 'cd /d "%~dp0.."' in build_txt

    # install.bat requires verified runtime files, mirrors _internal, copies extension, auto-registers host
    assert "Tufan.exe" in inst_txt and "_internal" in inst_txt
    assert "/MIR" in inst_txt
    assert ".tufan_install" in inst_txt
    assert "tufan_reels_chrome" in inst_txt
    assert "--register-reels-host" in inst_txt
    assert "StartsWith($d1" in inst_txt
    assert 'cd /d "%SCRIPT_DIR%\\.."' in inst_txt

    # uninstall.bat self-relocates, requires valid .tufan_install content, cleans native host, prompts first, exits %RC%
    assert "--from-temp" in uninst_txt
    assert ".tufan_install" in uninst_txt
    assert "choice /c YN" in uninst_txt
    assert "com.tufan.reels" in uninst_txt
    assert "call \"%TMP_BAT%\"" not in uninst_txt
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


@pytest.mark.skipif(sys.platform != "win32", reason="Windows batch test requires cmd.exe")
def test_uninstall_bat_live_kept_removed_spaces_and_locked_failure(tmp_path: Path) -> None:
    """Verify self-deleting uninstall.bat exits 0 cleanly (kept, removed, spaced paths)
    and returns non-zero on real deletion failure, strictly inside a temp sandbox.
    """
    import shutil

    def make_sandbox(name: str):
        base = tmp_path / name
        local_app = base / "Local App Data"
        app_data = base / "Roaming App Data"
        desk_dir = base / "My Desktop"
        temp_dir = base / "Temp Dir"
        install_dir = local_app / "Tufan"
        data_dir = app_data / "Tufan"
        menu_dir = app_data / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        for d in (install_dir, data_dir, desk_dir, temp_dir, menu_dir):
            d.mkdir(parents=True, exist_ok=True)
        (install_dir / "Tufan.exe").write_bytes(b"stub")
        (install_dir / ".tufan_install").write_text("Tufan\n", encoding="utf-8")
        uninst_copy = install_dir / "uninstall.bat"
        shutil.copy2(ROOT / "scripts" / "uninstall.bat", uninst_copy)
        (data_dir / "tufan.db").write_bytes(b"db-stub")
        (desk_dir / "Tufan.lnk").write_bytes(b"lnk")
        (menu_dir / "Tufan.lnk").write_bytes(b"lnk")
        env = os.environ.copy()
        env["LOCALAPPDATA"] = str(local_app)
        env["APPDATA"] = str(app_data)
        env["TEMP"] = str(temp_dir)
        env["TMP"] = str(temp_dir)
        env["TUFAN_TEST_DESKTOP_DIR"] = str(desk_dir)
        env["TUFAN_TEST_SKIP_RUN_KEY"] = "1"
        return install_dir, data_dir, desk_dir, menu_dir, uninst_copy, env

    # Case 1: Path with spaces, invoked from inside install_dir, data KEPT (Y then N)
    inst1, data1, desk1, menu1, bat1, env1 = make_sandbox("case kept spaces")
    r_kept = subprocess.run(
        ["cmd.exe", "/c", str(bat1)],
        cwd=str(inst1),
        env=env1,
        input="Y\nN\n",
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert r_kept.returncode == 0, f"stdout={r_kept.stdout!r} stderr={r_kept.stderr!r}"
    assert "cannot find the path" not in (r_kept.stdout + r_kept.stderr).lower()
    assert r_kept.stderr.strip() == ""
    assert "Uninstall complete." in r_kept.stdout
    assert not inst1.exists()
    assert (data1 / "tufan.db").exists()
    assert not (desk1 / "Tufan.lnk").exists()
    assert not (menu1 / "Tufan.lnk").exists()

    # Case 2: Path with spaces, invoked with --yes (data KEPT automatically)
    inst2, data2, desk2, menu2, bat2, env2 = make_sandbox("case yes spaces")
    r_yes = subprocess.run(
        ["cmd.exe", "/c", str(bat2), "--yes"],
        cwd=str(inst2),
        env=env2,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert r_yes.returncode == 0, f"stdout={r_yes.stdout!r} stderr={r_yes.stderr!r}"
    assert r_yes.stderr.strip() == ""
    assert not inst2.exists()
    assert (data2 / "tufan.db").exists()

    # Case 3: Path with spaces, data REMOVED (Y then Y)
    inst3, data3, desk3, menu3, bat3, env3 = make_sandbox("case remove spaces")
    r_rem = subprocess.run(
        ["cmd.exe", "/c", str(bat3)],
        cwd=str(inst3),
        env=env3,
        input="Y\nY\n",
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert r_rem.returncode == 0, f"stdout={r_rem.stdout!r} stderr={r_rem.stderr!r}"
    assert r_rem.stderr.strip() == ""
    assert "Personal data removed." in r_rem.stdout
    assert not inst3.exists()
    assert not data3.exists()

    # Case 4: Real failure — locked file inside install_dir returns non-zero (1)
    inst4, data4, _desk4, _menu4, bat4, env4 = make_sandbox("case locked fail")
    lock_file = inst4 / "locked.bin"
    lock_file.write_bytes(b"busy")
    with open(lock_file, "rb"):
        r_fail = subprocess.run(
            ["cmd.exe", "/c", str(bat4), "--yes"],
            cwd=str(tmp_path),
            env=env4,
            capture_output=True,
            text=True,
            timeout=20,
        )
    assert r_fail.returncode == 1
    assert "Uninstall finished with errors." in r_fail.stdout
    assert "Uninstall complete." not in r_fail.stdout
    assert lock_file.exists()
    assert (data4 / "tufan.db").exists()
