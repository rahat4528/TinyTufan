@echo off
setlocal EnableExtensions

cd /d "%~dp0"

set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "REQ_FILE=requirements.txt"
set "REQ_STAMP=%VENV_DIR%\.deps_installed"

if not exist "%VENV_PY%" (
    echo [TinyTufan] Creating virtual environment...
    where py >nul 2>&1
    if %errorlevel%==0 (
        py -3 -m venv "%VENV_DIR%"
    ) else (
        python -m venv "%VENV_DIR%"
    )
    if errorlevel 1 (
        echo [TinyTufan] Failed to create virtual environment. Install Python 3.10+ and try again.
        pause
        exit /b 1
    )
)

set "NEED_INSTALL=0"
if not exist "%REQ_STAMP%" (
    set "NEED_INSTALL=1"
) else (
    fc /b "%REQ_FILE%" "%REQ_STAMP%" >nul 2>&1
    if errorlevel 1 set "NEED_INSTALL=1"
)

if "%NEED_INSTALL%"=="1" (
    echo [TinyTufan] Installing dependencies...
    "%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
    "%VENV_PY%" -m pip install -r "%REQ_FILE%"
    if errorlevel 1 (
        echo [TinyTufan] Failed to install dependencies.
        pause
        exit /b 1
    )
    copy /y "%REQ_FILE%" "%REQ_STAMP%" >nul
)

echo [TinyTufan] Starting Tufan...
start "" "%VENV_DIR%\Scripts\pythonw.exe" "%~dp0main.py"
exit /b 0
