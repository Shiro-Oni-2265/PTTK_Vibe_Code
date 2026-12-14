@echo off
cd /d "%~dp0backend"
.venv\Scripts\python.exe -m scripts.demo %*
if errorlevel 1 pause
