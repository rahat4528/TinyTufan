@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "PYI_EXE=%VENV_DIR%\Scripts\pyinstaller.exe"

if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import struct, sys; raise SystemExit(0 if ((3,10) <= sys.version_info[:2] <= (3,13) and struct.calcsize('P')*8 == 64) else 1)" >nul 2>&1
    if not errorlevel 1 (
        "%VENV_PY%" -m pip --version >nul 2>&1
        if not errorlevel 1 goto check_deps
    )
    echo [TinyTufan] Existing .venv is incompatible - requires 64-bit Python 3.10-3.13 and healthy pip.
    exit /b 1
)

echo [1/3] Looking for 64-bit Python 3.10-3.13...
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
    echo [TinyTufan] A supported 64-bit Python 3.10-3.13 was not found. Copy and paste this in PowerShell:
    echo   winget install Python.Python.3.12
    exit /b 1
)

echo [1/3] Creating virtual environment (.venv)...
%SYS_PY% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo [TinyTufan] Failed to create virtual environment.
    exit /b 1
)

:check_deps
echo [2/3] Ensuring build dependencies are installed...
"%VENV_PY%" -c "import PySide6.QtWidgets, PySide6.QtNetwork, psutil, win32api, PyInstaller" >nul 2>&1
if errorlevel 1 (
    "%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt pyinstaller==6.22.3
    if errorlevel 1 (
        echo [TinyTufan] Failed to install build dependencies.
        exit /b 1
    )
    copy /y requirements.txt "%VENV_DIR%\.deps_installed" >nul
)

echo [3/3] Building portable dist\TinyTufan\TinyTufan.exe (~1 minute)...
"%PYI_EXE%" ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --name TinyTufan ^
    --icon assets\tinytufan.ico ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.QtPdf ^
    --exclude-module PySide6.QtPdfWidgets ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.QtMultimedia ^
    main.py
if errorlevel 1 (
    echo [TinyTufan] PyInstaller build failed.
    exit /b 1
)

if not exist "dist\TinyTufan\TinyTufan.exe" (
    echo [TinyTufan] Expected output dist\TinyTufan\TinyTufan.exe was not created.
    exit /b 1
)

if exist "rooster-sounds" (
    robocopy "rooster-sounds" "dist\TinyTufan\rooster-sounds" /E /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
)

echo [TinyTufan] Build succeeded: dist\TinyTufan\TinyTufan.exe
exit /b 0
