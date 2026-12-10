@echo off
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
echo Modi: 1v1 2v2 3v3 hoops rumble dropshot snowday
set MODUS=
set MMR=
set RANG=
set DIV=
set /p MODUS=Modus: 
set /p MMR=MMR laut Tracker: 
set /p RANG=Rang, z.B. Grand Champion III (leer = gleich lassen): 
set /p DIV=Division, z.B. Division II (leer = gleich lassen): 
if not defined RANG (%PY% rl_ranks.py setze %MODUS% %MMR%) else if not defined DIV (%PY% rl_ranks.py setze %MODUS% %MMR% "%RANG%") else (%PY% rl_ranks.py setze %MODUS% %MMR% "%RANG%" "%DIV%")
pause
