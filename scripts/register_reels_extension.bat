@echo off
setlocal EnableExtensions
cd /d "%~dp0.."

set "EXT_ID=%~1"
if "%EXT_ID%"=="" (
    echo Paste your 32-letter Chrome Extension ID from chrome://extensions/
    set /p "EXT_ID=Extension ID: "
)

set "EXE_PATH=%LOCALAPPDATA%\Tufan\Tufan.exe"
if not exist "%EXE_PATH%" set "EXE_PATH=%~dp0..\.venv\Scripts\python.exe"
if not exist "%EXE_PATH%" (
    echo [Tufan] Could not find Tufan.exe or .venv\Scripts\python.exe.
    exit /b 1
)

if exist ".venv\Scripts\python.exe" (
    set "PY_CMD=.venv\Scripts\python.exe"
) else (
    set "PY_CMD=python"
)

"%PY_CMD%" -c "import sys; from pathlib import Path; from tufan.features.reels_native_host import write_native_host_manifest, register_chrome_native_host; p = write_native_host_manifest(sys.argv[1], target_exe=Path(sys.argv[2])); ok = register_chrome_native_host(p); print('Manifest:', p); raise SystemExit(0 if ok else 1)" "%EXT_ID%" "%EXE_PATH%"
if errorlevel 1 (
    echo [Tufan] Registration failed. Check that the Extension ID is 32 lowercase letters (a-p).
    exit /b 1
)
echo [Tufan] Chrome native messaging host registered! Reload your instagram.com tab.
exit /b 0
