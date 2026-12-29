@echo off
setlocal EnableExtensions
cd /d "%~dp0.."

set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "PYI_EXE=%VENV_DIR%\Scripts\pyinstaller.exe"

if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import struct, sys; raise SystemExit(0 if ((3,10) <= sys.version_info[:2] <= (3,13) and struct.calcsize('P')*8 == 64) else 1)" >nul 2>&1
    if not errorlevel 1 (
        "%VENV_PY%" -m pip --version >nul 2>&1
        if not errorlevel 1 goto check_deps
    )
    echo [Tufan] Existing .venv is incompatible - requires 64-bit Python 3.10-3.13 and healthy pip.
    exit /b 1
)

echo [1/4] Looking for 64-bit Python 3.10-3.13...
set "SYS_PY="
for %%V in (3.13 3.12 3.11 3.10) do (
    if not defined SYS_PY (
        py -%%V -c "import struct, sys; raise SystemExit(0 if ((3,10) <= sys.version_info[:2] <= (3,13) and struct.calcsize('P')*8 == 64) else 1)" >nul 2>&1
        if not errorlevel 1 set "SYS_PY=py -%%V"
    )
)
if not defined SYS_PY (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 -c "import struct, sys; raise SystemExit(0 if ((3,10) <= sys.version_info[:2] <= (3,13) and struct.calcsize('P')*8 == 64) else 1)" >nul 2>&1
        if not errorlevel 1 set "SYS_PY=py -3"
    )
)
if not defined SYS_PY (
    where python >nul 2>&1
    if not errorlevel 1 (
        python -c "import struct, sys; raise SystemExit(0 if ((3,10) <= sys.version_info[:2] <= (3,13) and struct.calcsize('P')*8 == 64) else 1)" >nul 2>&1
        if not errorlevel 1 set "SYS_PY=python"
    )
)
if not defined SYS_PY (
    echo [Tufan] A supported 64-bit Python 3.10-3.13 was not found. Copy and paste this in PowerShell:
    echo   winget install Python.Python.3.12
    exit /b 1
)

echo [1/4] Creating virtual environment .venv...
%SYS_PY% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo [Tufan] Failed to create virtual environment.
    exit /b 1
)

:check_deps
echo [2/4] Ensuring build dependencies are installed...
"%VENV_PY%" -c "import PySide6.QtWidgets, PySide6.QtNetwork, psutil, win32api, PyInstaller" >nul 2>&1
if errorlevel 1 (
    "%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt pyinstaller==6.22.3
    if errorlevel 1 (
        echo [Tufan] Failed to install build dependencies.
        exit /b 1
    )
    copy /y requirements.txt "%VENV_DIR%\.deps_installed" >nul
)

echo [3/4] Building portable dist\Tufan\Tufan.exe (~1 minute)...
"%PYI_EXE%" ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --name Tufan ^
    --icon assets\tufan.ico ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.QtPdf ^
    --exclude-module PySide6.QtPdfWidgets ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module cv2 ^
    main.py
if errorlevel 1 (
    echo [Tufan] PyInstaller build failed.
    exit /b 1
)

if not exist "dist\Tufan\Tufan.exe" (
    echo [Tufan] Expected output dist\Tufan\Tufan.exe was not created.
    exit /b 1
)

if exist "rooster-sounds" (
    robocopy "rooster-sounds" "dist\Tufan\rooster-sounds" /E /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
    if errorlevel 8 (
        echo [Tufan] Failed to copy rooster-sounds into dist\Tufan\rooster-sounds.
        exit /b 1
    )
)

if exist "extensions\tufan_reels_chrome" (
    robocopy "extensions\tufan_reels_chrome" "dist\Tufan\extensions\tufan_reels_chrome" /E /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
    if errorlevel 8 (
        echo [Tufan] Failed to copy Reels Chrome extension into dist\Tufan\extensions\tufan_reels_chrome.
        exit /b 1
    )
)

echo [4/4] Packaging dist\Tufan-portable.zip...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; if (Test-Path 'dist\Tufan-portable.zip') { Remove-Item -Force 'dist\Tufan-portable.zip' }; Compress-Archive -Path 'dist\Tufan' -DestinationPath 'dist\Tufan-portable.zip' -Force"
if errorlevel 1 (
    echo [Tufan] Failed to create dist\Tufan-portable.zip.
    exit /b 1
)

echo [Tufan] Build succeeded: dist\Tufan\Tufan.exe and dist\Tufan-portable.zip
exit /b 0
