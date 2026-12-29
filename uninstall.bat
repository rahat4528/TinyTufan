@echo off
setlocal EnableExtensions

set "INSTALL_DIR=%LOCALAPPDATA%\TinyTufan"
set "DATA_DIR=%APPDATA%\TinyTufan"

set "AUTO_YES=0"
if /i "%~1"=="--yes" set "AUTO_YES=1"
if /i "%~1"=="/y" set "AUTO_YES=1"
if /i "%~1"=="-y" set "AUTO_YES=1"
if /i "%~2"=="--yes" set "AUTO_YES=1"

REM Self-relocate to %TEMP% so uninstall.bat never deletes its own running folder.
if /i "%~1"=="--from-temp" goto run_uninstall
if not exist "%~f0" goto run_uninstall
set "TMP_BAT=%TEMP%\tinytufan_uninstall.bat"
copy /y "%~f0" "%TMP_BAT%" >nul 2>&1
if errorlevel 1 (
    echo [TinyTufan] Could not stage uninstaller in TEMP folder. Aborting safely.
    exit /b 1
)
if "%AUTO_YES%"=="1" (
    call "%TMP_BAT%" --from-temp --yes
) else (
    call "%TMP_BAT%" --from-temp
)
exit /b %errorlevel%

:run_uninstall
if not exist "%INSTALL_DIR%\TinyTufan.exe" (
    echo [TinyTufan] Nothing found to uninstall in "%INSTALL_DIR%".
    exit /b 1
)
if not exist "%INSTALL_DIR%\.tinytufan_install" (
    echo [TinyTufan] Install marker missing in "%INSTALL_DIR%". Refusing unverified removal.
    echo   Pre-marker installs can be removed manually after backing up %%APPDATA%%\TinyTufan.
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m=(Get-Content -Raw -LiteralPath (Join-Path $env:LOCALAPPDATA 'TinyTufan\.tinytufan_install')).Trim(); if ($m -ieq 'TinyTufan') { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo [TinyTufan] Install marker content is invalid in "%INSTALL_DIR%". Refusing unverified removal.
    exit /b 1
)

if "%AUTO_YES%"=="0" (
    echo.
    set "CONFIRM_UNINST=N"
    set /p "CONFIRM_UNINST=Uninstall TinyTufan from %INSTALL_DIR%? (Y/N): "
    if /i not "%CONFIRM_UNINST%"=="Y" (
        echo [TinyTufan] Uninstall cancelled.
        exit /b 0
    )
)

echo.
set "DELDATA=N"
if "%AUTO_YES%"=="0" (
    set /p "DELDATA=Also delete your saved settings, reminders, and tasks in %DATA_DIR%? (Y/N): "
)

echo [TinyTufan] Stopping TinyTufan if running...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dir=[IO.Path]::GetFullPath($env:LOCALAPPDATA + '\TinyTufan'); Get-Process TinyTufan -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($dir, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force" >nul 2>&1
timeout /t 1 /nobreak >nul 2>&1

echo [TinyTufan] Removing startup entry (if enabled)...
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "TinyTufan" /f >nul 2>&1

echo [TinyTufan] Removing shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dDir=[Environment]::GetFolderPath('Desktop'); $mDir=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'; foreach ($lnk in @('Tufan.lnk','TinyTufan.lnk')) { $p1=Join-Path $dDir $lnk; if (Test-Path $p1) { Remove-Item -Force $p1 }; $p2=Join-Path $mDir $lnk; if (Test-Path $p2) { Remove-Item -Force $p2 } }"

echo [TinyTufan] Removing program files from "%INSTALL_DIR%"...
set "RC=0"
if exist "%INSTALL_DIR%" (
    rmdir /s /q "%INSTALL_DIR%"
    if exist "%INSTALL_DIR%" (
        echo [TinyTufan] Could not remove every file in "%INSTALL_DIR%". Close any open app windows and retry.
        set "RC=1"
    )
)

if /i "%DELDATA%"=="Y" (
    if exist "%DATA_DIR%" rmdir /s /q "%DATA_DIR%"
    echo [TinyTufan] Personal data removed.
) else (
    echo [TinyTufan] Personal data kept at %DATA_DIR%.
)

echo [TinyTufan] Uninstall complete.
if "%RC%"=="0" exit /b 0
pause
exit /b %RC%
