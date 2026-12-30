@echo off
setlocal EnableExtensions
set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
cd /d "%SCRIPT_DIR%\.."
set "REPO_DIR=%CD%"

set "AUTO_YES=0"
if /i "%~1"=="--yes" set "AUTO_YES=1"
if /i "%~1"=="/y" set "AUTO_YES=1"
if /i "%~1"=="-y" set "AUTO_YES=1"

set "INSTALL_DIR=%LOCALAPPDATA%\Tufan"
set "SOURCE_DIR="

if exist "%SCRIPT_DIR%\Tufan.exe" if exist "%SCRIPT_DIR%\_internal" (
    echo [Tufan] Found verified portable build beside install.bat.
    set "SOURCE_DIR=%SCRIPT_DIR%"
    goto do_install
)
if exist "%REPO_DIR%\dist\Tufan\Tufan.exe" if exist "%REPO_DIR%\dist\Tufan\_internal" (
    echo [Tufan] Found built app in dist\Tufan.
    set "SOURCE_DIR=%REPO_DIR%\dist\Tufan"
    goto do_install
)

echo [Tufan] No verified portable build found - building from source first...
echo   Tip: Users can simply download Tufan-portable.zip, unzip, and double-click Tufan.exe.
call "%SCRIPT_DIR%\build.bat"
if errorlevel 1 (
    echo.
    echo [Tufan] Build failed. Fix the error above and try again.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
set "SOURCE_DIR=%REPO_DIR%\dist\Tufan"

:do_install
if "%SOURCE_DIR:~-1%"=="\" set "SOURCE_DIR=%SOURCE_DIR:~0,-1%"

echo [Tufan] Stopping any running Tufan or legacy TinyTufan instance...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d1=[IO.Path]::GetFullPath($env:LOCALAPPDATA + '\Tufan'); $d2=[IO.Path]::GetFullPath($env:LOCALAPPDATA + '\TinyTufan'); Get-Process Tufan,TinyTufan -ErrorAction SilentlyContinue | Where-Object { $_.Path -and ($_.Path.StartsWith($d1, [StringComparison]::OrdinalIgnoreCase) -or $_.Path.StartsWith($d2, [StringComparison]::OrdinalIgnoreCase)) } | Stop-Process -Force" >nul 2>&1
timeout /t 1 /nobreak >nul 2>&1

echo [Tufan] Installing to "%INSTALL_DIR%"...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

if /i "%SOURCE_DIR%"=="%INSTALL_DIR%" goto verify_exe
robocopy "%SOURCE_DIR%\_internal" "%INSTALL_DIR%\_internal" /MIR /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
if errorlevel 8 (
    echo [Tufan] Failed to update _internal runtime files. Close Tufan and try again.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
copy /y "%SOURCE_DIR%\Tufan.exe" "%INSTALL_DIR%\Tufan.exe" >nul
if errorlevel 1 (
    echo [Tufan] Failed to copy Tufan.exe. Close Tufan and try again.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
if exist "%SOURCE_DIR%\rooster-sounds" (
    robocopy "%SOURCE_DIR%\rooster-sounds" "%INSTALL_DIR%\rooster-sounds" /E /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
    if errorlevel 8 (
        echo [Tufan] Failed to copy rooster-sounds into "%INSTALL_DIR%\rooster-sounds".
        if "%AUTO_YES%"=="0" pause
        exit /b 1
    )
)
if exist "%SOURCE_DIR%\extensions\tufan_reels_chrome" (
    robocopy "%SOURCE_DIR%\extensions\tufan_reels_chrome" "%INSTALL_DIR%\extensions\tufan_reels_chrome" /E /NFL /NDL /NJH /NJS /NC /NS /R:2 /W:1 >nul
    if errorlevel 8 (
        echo [Tufan] Failed to copy Reels Chrome extension into "%INSTALL_DIR%\extensions\tufan_reels_chrome".
        if "%AUTO_YES%"=="0" pause
        exit /b 1
    )
)

:verify_exe
if not exist "%INSTALL_DIR%\Tufan.exe" (
    echo [Tufan] Install verification failed: Tufan.exe missing in "%INSTALL_DIR%".
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)
echo Tufan>"%INSTALL_DIR%\.tufan_install"

if exist "%SCRIPT_DIR%\uninstall.bat" (
    if /i not "%SCRIPT_DIR%"=="%INSTALL_DIR%" (
        copy /y "%SCRIPT_DIR%\uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
    )
)

echo [Tufan] Registering Chrome Reels native messaging host...
"%INSTALL_DIR%\Tufan.exe" --register-reels-host >nul 2>&1

echo [Tufan] Creating Desktop and Start Menu shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ws=New-Object -ComObject WScript.Shell; $target=Join-Path $env:LOCALAPPDATA 'Tufan\Tufan.exe'; $wd=Join-Path $env:LOCALAPPDATA 'Tufan'; $dDir=[Environment]::GetFolderPath('Desktop'); $mDir=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'; foreach ($old in @((Join-Path $dDir 'TinyTufan.lnk'),(Join-Path $mDir 'TinyTufan.lnk'))) { if (Test-Path $old) { Remove-Item -Force $old } }; $desk=Join-Path $dDir 'Tufan.lnk'; $s1=$ws.CreateShortcut($desk); $s1.TargetPath=$target; $s1.WorkingDirectory=$wd; $s1.IconLocation=$target+',0'; $s1.Description='Tufan'; $s1.Save(); $menu=Join-Path $mDir 'Tufan.lnk'; $s2=$ws.CreateShortcut($menu); $s2.TargetPath=$target; $s2.WorkingDirectory=$wd; $s2.IconLocation=$target+',0'; $s2.Description='Tufan'; $s2.Save()"
if errorlevel 1 (
    echo [Tufan] Failed to create shortcuts.
    if "%AUTO_YES%"=="0" pause
    exit /b 1
)

echo.
echo [Tufan] Installation complete!
echo   App folder : %INSTALL_DIR%
echo   Executable : %INSTALL_DIR%\Tufan.exe
echo   Uninstall  : %INSTALL_DIR%\uninstall.bat - keeps saved data unless you choose to delete it
echo   Note       : Unsigned app - Windows SmartScreen may ask you to click More info then Run anyway.
echo.

if "%AUTO_YES%"=="1" exit /b 0
set /p "LAUNCH=Launch Tufan now? (Y/N): "
if /i "%LAUNCH%"=="Y" (
    start "" "%INSTALL_DIR%\Tufan.exe"
)
exit /b 0
