@echo off
title Autostart einrichten
cd /d "%~dp0"
rem Python suchen: zuerst die Orte des Python-Installers, dann py und python
set "PY="
set "PYW="
if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PY=%LOCALAPPDATA%\Python\bin\python.exe"
if exist "%LOCALAPPDATA%\Python\bin\pythonw.exe" set "PYW=%LOCALAPPDATA%\Python\bin\pythonw.exe"
for /d %%d in ("%LOCALAPPDATA%\Python\pythoncore-*") do (
  if not defined PY if exist "%%d\python.exe" set "PY=%%d\python.exe"
  if not defined PYW if exist "%%d\pythonw.exe" set "PYW=%%d\pythonw.exe"
)
for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
  if not defined PY if exist "%%d\python.exe" set "PY=%%d\python.exe"
  if not defined PYW if exist "%%d\pythonw.exe" set "PYW=%%d\pythonw.exe"
)
if not defined PY py -c "1" >nul 2>nul && set "PY=py"
if not defined PY python -c "1" >nul 2>nul && set "PY=python"
if not defined PYW if "%PY%"=="py" set "PYW=pyw"
if not defined PYW if "%PY%"=="python" set "PYW=pythonw"
if not defined PY (
  echo Python wurde nicht gefunden.
  echo Bitte Python von python.org installieren und danach in cmd "py install default" eingeben.
  echo.
  echo Zur Fehlersuche:
  py -c "print('py geht')"
  pause
  exit /b 1
)
rem Fuer den Autostart: Python ohne Fenster (pythonw), sonst mit Fenster
set "EXE=%PYW%"
if "%PYW%"=="pyw" for /f "delims=" %%i in ('where pyw 2^>nul') do if not defined EXE2 set "EXE2=%%i"
if "%PYW%"=="pythonw" for /f "delims=" %%i in ('where pythonw 2^>nul') do if not defined EXE2 set "EXE2=%%i"
if defined EXE2 set "EXE=%EXE2%"
if not defined EXE set "EXE=%PY%"
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\zKeven MMR-Leser.lnk"
set "SKRIPT=%~dp0rl_mmr_leser.py"
set "ORT=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath=$env:EXE; $s.Arguments='\"'+$env:SKRIPT+'\" --still'; $s.WorkingDirectory=$env:ORT; $s.WindowStyle=7; $s.Description='zKeven MMR-Leser'; $s.Save()"
if not exist "%LNK%" (
  echo Autostart konnte nicht eingerichtet werden.
  pause
  exit /b 1
)
start "" /min "%EXE%" "%SKRIPT%" --still
echo.
echo Fertig. Der MMR-Leser startet ab jetzt automatisch mit Windows
echo und laeuft unsichtbar im Hintergrund. Er laeuft auch jetzt schon.
echo Was er macht, steht in protokoll.txt in diesem Ordner.
echo.
pause
