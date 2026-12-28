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

if exist "%VENV_PY%" goto check_deps

echo [1/3] Looking for Python 3.10+...
set "SYS_PY="
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "SYS_PY=py -3"
)
if not defined SYS_PY (
    where python >nul 2>&1
    if not errorlevel 1 (
        python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if not errorlevel 1 set "SYS_PY=python"
    )
)
if not defined SYS_PY (
    echo.
    echo [TinyTufan] Python 3.10 or newer was not found.
    echo   Quick fix - copy and paste this in PowerShell:
    echo     winget install Python.Python.3.12
    echo   Then close and re-open this terminal and run run.bat again.
    echo.
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment (.venv)...
%SYS_PY% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo [TinyTufan] Failed to create virtual environment.
    pause
    exit /b 1
)

:check_deps
set "NEED_INSTALL=0"
if not exist "%REQ_STAMP%" set "NEED_INSTALL=1"
if "%NEED_INSTALL%"=="0" (
    fc /b "%REQ_FILE%" "%REQ_STAMP%" >nul 2>&1
    if errorlevel 1 set "NEED_INSTALL=1"
)
if "%NEED_INSTALL%"=="0" (
    "%VENV_PY%" -c "import PySide6.QtWidgets, PySide6.QtNetwork, psutil, win32api" >nul 2>&1
    if errorlevel 1 set "NEED_INSTALL=1"
)

if "%NEED_INSTALL%"=="1" (
    echo [2/3] Installing TinyTufan dependencies (~85 MB, first time only)...
    "%VENV_PY%" -m pip install --disable-pip-version-check -r "%REQ_FILE%"
    if errorlevel 1 (
        echo.
        echo [TinyTufan] Dependency install failed. Check your internet connection and retry.
        echo.
        pause
        exit /b 1
    )
    copy /y "%REQ_FILE%" "%REQ_STAMP%" >nul
) else (
    echo [2/3] Dependencies ready.
)

echo [3/3] Starting TinyTufan...
if "%DEBUG_MODE%"=="1" (
    "%VENV_PY%" "%~dp0main.py"
    set "EXIT_CODE=%errorlevel%"
    if not "%EXIT_CODE%"=="0" pause
    exit /b %EXIT_CODE%
)

if exist "%VENV_PYW%" (
    start "" "%VENV_PYW%" "%~dp0main.py"
) else (
    start "" "%VENV_PY%" "%~dp0main.py"
)
exit /b 0
