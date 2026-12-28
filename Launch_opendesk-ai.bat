@echo off
title OpenDesk AI
start "" /B python "%~dp0app.py"
timeout /t 2 /nobreak >nul
start msedge --app=http://127.0.0.1:8201 --window-size=1400,880
