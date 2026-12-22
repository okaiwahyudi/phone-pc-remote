@echo off
title OKAI Remote
cd /d "%~dp0"
python server.py %*
pause
