@echo off
setlocal EnableExtensions EnableDelayedExpansion
title NOVA Uninstaller

echo ==================================================
echo   NOVA Uninstaller
echo ==================================================
echo.
echo This will permanently remove NOVA from this device:
echo   - "%~dp0NOVA.exe"
echo   - "%APPDATA%\NOVA" (history and settings)
echo   - "%LOCALAPPDATA%\NOVA"
echo   - "%TEMP%\NOVA" and NOVA temporary runtime caches
echo   - Windows per-user NOVA registry entries
echo.

if /I "%~1"=="/silent" goto :do_uninstall

set /p "CONFIRM=Remove NOVA and all its data? [Y/N]: "
if /I not "%CONFIRM%"=="Y" (
    echo.
    echo Uninstall cancelled.
    pause
    exit /b 0
)

:do_uninstall
echo.
echo [1/5] Stopping NOVA if running...
powershell -NoProfile -Command "Stop-Process -Name 'NOVA' -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 600" >nul 2>&1

echo [2/5] Removing permanent app data...
if exist "%APPDATA%\NOVA" rmdir /s /q "%APPDATA%\NOVA"
if exist "%LOCALAPPDATA%\NOVA" rmdir /s /q "%LOCALAPPDATA%\NOVA"

echo [3/5] Removing temporary files and caches...
if exist "%TEMP%\NOVA" rmdir /s /q "%TEMP%\NOVA"
for /d %%D in ("%TEMP%\_MEI*") do (
    if exist "%%~fD\PySide6" (
        if exist "%%~fD\libmpv-2.dll" rmdir /s /q "%%~fD" >nul 2>&1
        if exist "%%~fD\mpv-2.dll" rmdir /s /q "%%~fD" >nul 2>&1
    )
)

echo [4/5] Cleaning Windows user registry entries...
reg delete "HKCU\Software\NOVA" /f >nul 2>&1
reg delete "HKCU\Software\Classes\Applications\NOVA.exe" /f >nul 2>&1

if exist "%USERPROFILE%\Pictures\NOVA" (
    if /I "%~1"=="/silent" (
        rmdir /s /q "%USERPROFILE%\Pictures\NOVA" >nul 2>&1
    ) else (
        echo.
        set /p "DEL_SHOTS=Also delete saved screenshots in %USERPROFILE%\Pictures\NOVA? [Y/N]: "
        if /I "!DEL_SHOTS!"=="Y" rmdir /s /q "%USERPROFILE%\Pictures\NOVA" >nul 2>&1
    )
)

echo [5/5] Removing NOVA.exe and uninstaller...
if exist "%~dp0NOVA.exe" del /f /q "%~dp0NOVA.exe" >nul 2>&1

echo.
echo NOVA has been completely removed from your device.
if /I not "%~1"=="/silent" powershell -NoProfile -Command "Start-Sleep -Seconds 2" >nul 2>&1

set "NOVA_SELF=%~f0"
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 1; Remove-Item -LiteralPath $env:NOVA_SELF -Force -ErrorAction SilentlyContinue" >nul 2>&1
exit /b 0
