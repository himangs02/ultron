@echo off
cd /d "%~dp0"
title Ultron - Close this window to stop access
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" host.py
) else (
    python host.py
)
pause
