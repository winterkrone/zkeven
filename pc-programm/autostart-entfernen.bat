@echo off
title Autostart entfernen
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
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\zKeven MMR-Leser.lnk" >nul 2>nul
"%PY%" rl_mmr_leser.py --stoppen
echo Autostart entfernt.
pause
