@echo off
title Autostart einrichten
cd /d "%~dp0"
rem Python ohne Fenster suchen (pyw oder pythonw)
set EXE=
pyw -c "1" >nul 2>nul && for /f "delims=" %%i in ('where pyw 2^>nul') do if not defined EXE set "EXE=%%i"
if not defined EXE for /f "delims=" %%i in ('where pythonw 2^>nul') do if not defined EXE set "EXE=%%i"
if not defined EXE (
  echo Python wurde nicht gefunden. Bitte zuerst Python installieren, siehe ANLEITUNG.txt.
  pause
  exit /b 1
)
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\zKeven MMR-Leser.lnk"
set "SKRIPT=%~dp0rl_mmr_leser.py"
set "ORT=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath=$env:EXE; $s.Arguments='\"'+$env:SKRIPT+'\" --still'; $s.WorkingDirectory=$env:ORT; $s.Description='zKeven MMR-Leser'; $s.Save()"
if not exist "%LNK%" (
  echo Autostart konnte nicht eingerichtet werden.
  pause
  exit /b 1
)
start "" "%EXE%" "%SKRIPT%" --still
echo.
echo Fertig. Der MMR-Leser startet ab jetzt automatisch mit Windows
echo und laeuft unsichtbar im Hintergrund. Er laeuft auch jetzt schon.
echo Was er macht, steht in protokoll.txt in diesem Ordner.
echo.
pause
