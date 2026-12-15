@echo off
title Autostart entfernen
cd /d "%~dp0"
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\zKeven MMR-Leser.lnk" >nul 2>nul
set PY=python
py -c "1" >nul 2>nul && set PY=py
%PY% rl_mmr_leser.py --stoppen
echo Autostart entfernt.
pause
