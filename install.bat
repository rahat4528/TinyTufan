@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "AUTO_YES=0"
if /i "%~1"=="--yes" set "AUTO_YES=1"
if /i "%~1"=="/y" set "AUTO_YES=1"
if /i "%~1"=="-y" set "AUTO_YES=1"

set "INSTALL_DIR=%LOCALAPPDATA%\TinyTufan"
set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "SOURCE_DIR="

if exist "%SCRIPT_DIR%\TinyTufan.exe" if exist "%SCRIPT_DIR%\_internal" (
    echo [TinyTufan] Found verified portable build beside install.bat.
    set "SOURCE_DIR=%SCRIPT_DIR%"
    goto do_install
)
if exist "%SCRIPT_DIR%\dist\TinyTufan\TinyTufan.exe" if exist "%SCRIPT_DIR%\dist\TinyTufan\_internal" (
    echo [TinyTufan] Found built app in dist\TinyTufan.
    set "SOURCE_DIR=%SCRIPT_DIR%\dist\TinyTufan"
    goto do_install
)

echo [TinyTufan] No verified portable build found - building from source first...
echo   Tip: To skip building, download the latest portable ZIP from GitHub Releases.
call "%SCRIPT_DIR%\build.bat"
if errorlevel 1 (
    echo.
    echo [TinyTufan] Build failed. Fix the error above and try again.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
set "SOURCE_DIR=%SCRIPT_DIR%\dist\TinyTufan"

:do_install
if "%SOURCE_DIR:~-1%"=="\" set "SOURCE_DIR=%SOURCE_DIR:~0,-1%"

echo [TinyTufan] Stopping any running TinyTufan instance in "%INSTALL_DIR%"...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dir=[IO.Path]::GetFullPath($env:LOCALAPPDATA + '\TinyTufan'); Get-Process TinyTufan -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($dir, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force" >nul 2>&1
timeout /t 1 /nobreak >nul 2>&1

echo [TinyTufan] Installing to "%INSTALL_DIR%"...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

if /i "%SOURCE_DIR%"=="%INSTALL_DIR%" goto verify_exe
robocopy "%SOURCE_DIR%\_internal" "%INSTALL_DIR%\_internal" /MIR /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
if errorlevel 8 (
    echo [TinyTufan] Failed to update _internal runtime files. Close Tufan and try again.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
copy /y "%SOURCE_DIR%\TinyTufan.exe" "%INSTALL_DIR%\TinyTufan.exe" >nul
if errorlevel 1 (
    echo [TinyTufan] Failed to copy TinyTufan.exe. Close Tufan and try again.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
if exist "%SOURCE_DIR%\rooster-sounds" (
    robocopy "%SOURCE_DIR%\rooster-sounds" "%INSTALL_DIR%\rooster-sounds" /E /XC /XN /XO /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
)

:verify_exe
if not exist "%INSTALL_DIR%\TinyTufan.exe" (
    echo [TinyTufan] Install verification failed: TinyTufan.exe missing in "%INSTALL_DIR%".
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
echo TinyTufan>"%INSTALL_DIR%\.tinytufan_install"

if exist "%SCRIPT_DIR%\uninstall.bat" (
    if /i not "%SCRIPT_DIR%"=="%INSTALL_DIR%" (
        copy /y "%SCRIPT_DIR%\uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
    )
)

echo [TinyTufan] Creating Desktop and Start Menu shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ws=New-Object -ComObject WScript.Shell; $target=Join-Path $env:LOCALAPPDATA 'TinyTufan\TinyTufan.exe'; $wd=Join-Path $env:LOCALAPPDATA 'TinyTufan'; $dDir=[Environment]::GetFolderPath('Desktop'); $mDir=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'; foreach ($old in @((Join-Path $dDir 'TinyTufan.lnk'),(Join-Path $mDir 'TinyTufan.lnk'))) { if (Test-Path $old) { Remove-Item -Force $old } }; $desk=Join-Path $dDir 'Tufan.lnk'; $s1=$ws.CreateShortcut($desk); $s1.TargetPath=$target; $s1.WorkingDirectory=$wd; $s1.IconLocation=$target+',0'; $s1.Description='Tufan'; $s1.Save(); $menu=Join-Path $mDir 'Tufan.lnk'; $s2=$ws.CreateShortcut($menu); $s2.TargetPath=$target; $s2.WorkingDirectory=$wd; $s2.IconLocation=$target+',0'; $s2.Description='Tufan'; $s2.Save()"
if errorlevel 1 (
    echo [TinyTufan] Failed to create shortcuts.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)

echo.
echo [TinyTufan] Installation complete!
echo   App folder : %INSTALL_DIR%
echo   Executable : %INSTALL_DIR%\TinyTufan.exe
echo   Uninstall  : %INSTALL_DIR%\uninstall.bat (keeps your saved data unless you choose to delete it)
echo   Note       : Unsigned app - Windows SmartScreen may ask you to click "More info -> Run anyway".
echo.

if "%AUTO_YES%"=="1" exit /b 0
set /p "LAUNCH=Launch TinyTufan now? (Y/N): "
if /i "%LAUNCH%"=="Y" (
    start "" "%INSTALL_DIR%\TinyTufan.exe"
)
exit /b 0
