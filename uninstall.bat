@echo off
setlocal EnableExtensions

set "INSTALL_DIR=%LOCALAPPDATA%\TinyTufan"
set "DATA_DIR=%APPDATA%\TinyTufan"

echo [TinyTufan] Stopping TinyTufan if running...
taskkill /IM TinyTufan.exe /F >nul 2>&1

echo [TinyTufan] Removing startup entry (if enabled)...
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "TinyTufan" /f >nul 2>&1

echo [TinyTufan] Removing shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'TinyTufan.lnk'; " ^
    "if (Test-Path $desk) { Remove-Item -Force $desk }; " ^
    "$menu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\TinyTufan.lnk'; " ^
    "if (Test-Path $menu) { Remove-Item -Force $menu }"

echo [TinyTufan] Removing program files from "%INSTALL_DIR%"...
if exist "%INSTALL_DIR%" (
    rmdir /s /q "%INSTALL_DIR%"
)

echo.
set /p "DELDATA=Also delete your saved settings, reminders, and to-dos in %DATA_DIR%? (Y/N): "
if /i "%DELDATA%"=="Y" (
    if exist "%DATA_DIR%" rmdir /s /q "%DATA_DIR%"
    echo [TinyTufan] Personal data removed.
) else (
    echo [TinyTufan] Personal data kept at %DATA_DIR%.
)

echo [TinyTufan] Uninstall complete.
pause
exit /b 0
