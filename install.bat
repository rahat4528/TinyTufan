@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "INSTALL_DIR=%LOCALAPPDATA%\TinyTufan"
set "SOURCE_DIR="

if exist "%~dp0TinyTufan.exe" (
    set "SOURCE_DIR=%~dp0"
) else if exist "%~dp0dist\TinyTufan\TinyTufan.exe" (
    set "SOURCE_DIR=%~dp0dist\TinyTufan"
) else (
    echo [TinyTufan] Portable build not found. Building it now...
    if not exist "%~dp0.venv\Scripts\python.exe" (
        where py >nul 2>&1
        if %errorlevel%==0 (
            py -3 -m venv "%~dp0.venv"
        ) else (
            python -m venv "%~dp0.venv"
        )
        if errorlevel 1 (
            echo [TinyTufan] Python 3.10+ is required to build from source.
            echo [TinyTufan] Download the portable ZIP from GitHub Releases to install without Python.
            pause
            exit /b 1
        )
    )
    call "%~dp0build.bat"
    if errorlevel 1 (
        echo [TinyTufan] Build failed.
        pause
        exit /b 1
    )
    set "SOURCE_DIR=%~dp0dist\TinyTufan"
)

echo [TinyTufan] Installing to "%INSTALL_DIR%"...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

robocopy "%SOURCE_DIR%" "%INSTALL_DIR%" /E /IS /IT /NFL /NDL /NJH /NJS /NC /NS >nul
if %errorlevel% GEQ 8 (
    echo [TinyTufan] Failed to copy files. Close TinyTufan if it is running and try again.
    pause
    exit /b 1
)

if exist "%~dp0uninstall.bat" (
    copy /y "%~dp0uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
)

echo [TinyTufan] Creating Desktop and Start Menu shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ws = New-Object -ComObject WScript.Shell; " ^
    "$target = Join-Path $env:LOCALAPPDATA 'TinyTufan\TinyTufan.exe'; " ^
    "$wd = Join-Path $env:LOCALAPPDATA 'TinyTufan'; " ^
    "$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'TinyTufan.lnk'; " ^
    "$s1 = $ws.CreateShortcut($desk); $s1.TargetPath = $target; $s1.WorkingDirectory = $wd; $s1.Description = 'TinyTufan Desktop Pet'; $s1.Save(); " ^
    "$menu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\TinyTufan.lnk'; " ^
    "$s2 = $ws.CreateShortcut($menu); $s2.TargetPath = $target; $s2.WorkingDirectory = $wd; $s2.Description = 'TinyTufan Desktop Pet'; $s2.Save()"

if errorlevel 1 (
    echo [TinyTufan] Installed files, but shortcut creation failed.
)

echo.
echo [TinyTufan] Installation complete!
echo   App folder : %INSTALL_DIR%
echo   Shortcuts  : Desktop and Start Menu
echo.
set /p "LAUNCH=Launch TinyTufan now? (Y/N): "
if /i "%LAUNCH%"=="Y" (
    start "" "%INSTALL_DIR%\TinyTufan.exe"
)
exit /b 0
