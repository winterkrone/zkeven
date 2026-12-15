@echo off
title RL MMR-Leser
cd /d "%~dp0"
set PY=python
py -c "1" >nul 2>nul && set PY=py
%PY% rl_mmr_leser.py
pause
