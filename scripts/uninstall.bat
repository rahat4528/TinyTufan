@echo off
setlocal EnableExtensions

set "INSTALL_DIR=%LOCALAPPDATA%\Tufan"
set "DATA_DIR=%APPDATA%\Tufan"

set "AUTO_YES=0"
if /i "%~1"=="--yes" set "AUTO_YES=1"
if /i "%~1"=="/y" set "AUTO_YES=1"
if /i "%~1"=="-y" set "AUTO_YES=1"
if /i "%~2"=="--yes" set "AUTO_YES=1"

REM Self-relocate to %TEMP% and transfer control (no CALL) so deleting %INSTALL_DIR%
REM never returns to a deleted parent batch file ("The system cannot find the path specified.").
if /i "%~1"=="--from-temp" goto run_uninstall
if not exist "%~f0" goto run_uninstall
set "TMP_BAT=%TEMP%\tufan_uninstall.bat"
copy /y "%~f0" "%TMP_BAT%" >nul 2>&1
if errorlevel 1 (
    echo [Tufan] Could not stage uninstaller in TEMP folder. Aborting safely.
    exit /b 1
)
cd /d "%TEMP%"
if "%AUTO_YES%"=="1" goto launch_temp_yes
"%TMP_BAT%" --from-temp

:launch_temp_yes
"%TMP_BAT%" --from-temp --yes

:run_uninstall
if not exist "%INSTALL_DIR%\Tufan.exe" (
    echo [Tufan] Nothing found to uninstall in "%INSTALL_DIR%".
    exit /b 1
)
if not exist "%INSTALL_DIR%\.tufan_install" (
    echo [Tufan] Install marker missing in "%INSTALL_DIR%". Refusing unverified removal.
    echo   Pre-marker installs can be removed manually after backing up %%APPDATA%%\Tufan.
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m=(Get-Content -Raw -LiteralPath (Join-Path $env:LOCALAPPDATA 'Tufan\.tufan_install')).Trim(); if ($m -ieq 'Tufan') { exit 0 } else { exit 1 }" <nul >nul 2>&1
if errorlevel 1 (
    echo [Tufan] Install marker content is invalid in "%INSTALL_DIR%". Refusing unverified removal.
    exit /b 1
)

if "%AUTO_YES%"=="1" goto after_confirm
echo.
choice /c YN /n /m "Uninstall Tufan from %INSTALL_DIR%? (Y/N): "
if not "%ERRORLEVEL%"=="1" (
    echo [Tufan] Uninstall cancelled.
    exit /b 0
)

:after_confirm
echo.
set "DELDATA=N"
if "%AUTO_YES%"=="0" (
    choice /c YN /n /m "Also delete your saved settings, reminders, and tasks in %DATA_DIR%? (Y/N): "
    if errorlevel 1 if not errorlevel 2 set "DELDATA=Y"
)

echo [Tufan] Stopping Tufan if running...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dir=[IO.Path]::GetFullPath($env:LOCALAPPDATA + '\Tufan') + '\'; Get-Process Tufan -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($dir, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force" <nul >nul 2>&1
timeout /t 1 /nobreak >nul 2>&1

if not "%TUFAN_TEST_SKIP_RUN_KEY%"=="1" (
    echo [Tufan] Removing startup and Chrome native host entries...
    reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "Tufan" /f >nul 2>&1
    reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "TinyTufan" /f >nul 2>&1
    reg delete "HKCU\Software\Google\Chrome\NativeMessagingHosts\com.tufan.reels" /f >nul 2>&1
)
if exist "%DATA_DIR%\native_host" rmdir /s /q "%DATA_DIR%\native_host"

echo [Tufan] Removing shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dDir=if ($env:TUFAN_TEST_DESKTOP_DIR) { $env:TUFAN_TEST_DESKTOP_DIR } else { [Environment]::GetFolderPath('Desktop') }; $mDir=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'; foreach ($lnk in @('Tufan.lnk','TinyTufan.lnk')) { $p1=Join-Path $dDir $lnk; if (Test-Path -LiteralPath $p1) { Remove-Item -Force -LiteralPath $p1 }; $p2=Join-Path $mDir $lnk; if (Test-Path -LiteralPath $p2) { Remove-Item -Force -LiteralPath $p2 } }" <nul

echo [Tufan] Removing program files from "%INSTALL_DIR%"...
set "RC=0"
if exist "%INSTALL_DIR%" (
    rmdir /s /q "%INSTALL_DIR%"
    if exist "%INSTALL_DIR%" (
        echo [Tufan] Could not remove every file in "%INSTALL_DIR%". Close any open app windows and retry.
        set "RC=1"
    )
)

if /i "%DELDATA%"=="Y" (
    if exist "%DATA_DIR%" rmdir /s /q "%DATA_DIR%"
    if exist "%DATA_DIR%" (
        echo [Tufan] Could not remove every file in "%DATA_DIR%".
        set "RC=1"
    ) else (
        echo [Tufan] Personal data removed.
    )
) else (
    echo [Tufan] Personal data kept at %DATA_DIR%.
)

if "%RC%"=="0" (
    echo [Tufan] Uninstall complete.
    exit /b 0
)
echo [Tufan] Uninstall finished with errors.
if "%AUTO_YES%"=="0" pause
exit /b %RC%
