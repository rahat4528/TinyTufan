@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "DEBUG_MODE=0"
if /i "%~1"=="--debug" set "DEBUG_MODE=1"
if /i "%~1"=="-d" set "DEBUG_MODE=1"

set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "VENV_PYW=%VENV_DIR%\Scripts\pythonw.exe"
set "REQ_FILE=requirements.txt"
set "REQ_STAMP=%VENV_DIR%\.deps_installed"

if not exist "%VENV_PY%" goto create_venv
"%VENV_PY%" -c "import struct, sys; raise SystemExit(0 if ((3,10) <= sys.version_info[:2] <= (3,13) and struct.calcsize('P')*8 == 64) else 1)" >nul 2>&1
if errorlevel 1 goto bad_venv
"%VENV_PY%" -m pip --version >nul 2>&1
if not errorlevel 1 goto check_deps

:bad_venv
echo [TinyTufan] Existing .venv is incompatible (requires 64-bit Python 3.10-3.13 and healthy pip).
set /p "REBUILD=Delete and rebuild .venv now? (Y/N): "
if /i not "%REBUILD%"=="Y" exit /b 1
rmdir /s /q "%VENV_DIR%"

:create_venv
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
    echo.
    echo [TinyTufan] A supported 64-bit Python 3.10-3.13 was not found.
    echo   Python 3.14+ is not yet verified with PySide6 / PyInstaller pins.
    echo   Quick fix - copy and paste this in PowerShell:
    echo     winget install Python.Python.3.12
    echo   Then close and re-open this terminal and run run.bat again.
    echo.
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment .venv...
%SYS_PY% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo [TinyTufan] Failed to create virtual environment.
    pause
    exit /b 1
)

:check_deps
if not exist "%REQ_STAMP%" goto install_deps
fc /b "%REQ_FILE%" "%REQ_STAMP%" >nul 2>&1
if errorlevel 1 goto install_deps
"%VENV_PY%" -c "import PySide6.QtWidgets, PySide6.QtNetwork, psutil, win32api" >nul 2>&1
if errorlevel 1 goto install_deps
echo [2/3] Dependencies ready.
goto launch_app

:install_deps
echo [2/3] Installing TinyTufan dependencies - about 85 MB download, first time only...
"%VENV_PY%" -m pip install --upgrade pip --disable-pip-version-check >nul 2>&1
"%VENV_PY%" -m pip install --disable-pip-version-check -r "%REQ_FILE%"
if errorlevel 1 (
    echo.
    echo [TinyTufan] Dependency install failed. Check your internet connection and retry.
    echo.
    pause
    exit /b 1
)
copy /y "%REQ_FILE%" "%REQ_STAMP%" >nul

:launch_app
echo [3/3] Starting TinyTufan...
if "%DEBUG_MODE%"=="1" goto launch_debug

if exist "%VENV_PYW%" (
    start "" "%VENV_PYW%" "%~dp0main.py"
) else (
    start "" "%VENV_PY%" "%~dp0main.py"
)
exit /b 0

:launch_debug
"%VENV_PY%" "%~dp0main.py"
set "EXIT_CODE=%errorlevel%"
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
