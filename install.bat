@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "INSTALL_DIR=%LOCALAPPDATA%\TinyTufan"
set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "SOURCE_DIR="

if exist "%SCRIPT_DIR%\TinyTufan.exe" (
    set "SOURCE_DIR=%SCRIPT_DIR%"
) else if exist "%SCRIPT_DIR%\dist\TinyTufan\TinyTufan.exe" (
    set "SOURCE_DIR=%SCRIPT_DIR%\dist\TinyTufan"
) else (
    echo [TinyTufan] Portable build not found. Building it now...
    if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
        where py >nul 2>&1
        if not errorlevel 1 (
            py -3 -m venv "%SCRIPT_DIR%\.venv"
        ) else (
            python -m venv "%SCRIPT_DIR%\.venv"
        )
        if errorlevel 1 (
            echo [TinyTufan] Python 3.10+ is required to build from source.
            echo [TinyTufan] Download the portable ZIP from GitHub Releases to install without Python.
            pause
            exit /b 1
        )
    )
    call "%SCRIPT_DIR%\build.bat"
    if errorlevel 1 (
        echo [TinyTufan] Build failed.
        pause
        exit /b 1
    )
    set "SOURCE_DIR=%SCRIPT_DIR%\dist\TinyTufan"
)

if "%SOURCE_DIR:~-1%"=="\" set "SOURCE_DIR=%SOURCE_DIR:~0,-1%"

echo [TinyTufan] Stopping any running TinyTufan instance...
taskkill /IM TinyTufan.exe /F >nul 2>&1
timeout /t 1 /nobreak >nul 2>&1

echo [TinyTufan] Installing to "%INSTALL_DIR%"...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

if /i "%SOURCE_DIR%"=="%INSTALL_DIR%" goto skip_copy
robocopy "%SOURCE_DIR%" "%INSTALL_DIR%" /E /IS /IT /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
if errorlevel 8 (
    echo [TinyTufan] Failed to copy files. Close TinyTufan and try again.
    pause
    exit /b 1
)
:skip_copy

if exist "%SCRIPT_DIR%\uninstall.bat" (
    if /i not "%SCRIPT_DIR%"=="%INSTALL_DIR%" (
        copy /y "%SCRIPT_DIR%\uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
    )
)

echo [TinyTufan] Creating Desktop and Start Menu shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ws=New-Object -ComObject WScript.Shell; $target=Join-Path $env:LOCALAPPDATA 'TinyTufan\TinyTufan.exe'; $wd=Join-Path $env:LOCALAPPDATA 'TinyTufan'; $desk=Join-Path ([Environment]::GetFolderPath('Desktop')) 'TinyTufan.lnk'; $s1=$ws.CreateShortcut($desk); $s1.TargetPath=$target; $s1.WorkingDirectory=$wd; $s1.Description='TinyTufan Desktop Pet'; $s1.Save(); $menu=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\TinyTufan.lnk'; $s2=$ws.CreateShortcut($menu); $s2.TargetPath=$target; $s2.WorkingDirectory=$wd; $s2.Description='TinyTufan Desktop Pet'; $s2.Save()"
if errorlevel 1 (
    echo [TinyTufan] Installed files, but shortcut creation failed.
) else (
    echo [TinyTufan] Shortcuts created on Desktop and Start Menu.
)

echo.
echo [TinyTufan] Installation complete!
echo   App folder : %INSTALL_DIR%
echo   Executable : %INSTALL_DIR%\TinyTufan.exe
echo.
set /p "LAUNCH=Launch TinyTufan now? (Y/N): "
if /i "%LAUNCH%"=="Y" (
    start "" "%INSTALL_DIR%\TinyTufan.exe"
)
exit /b 0
