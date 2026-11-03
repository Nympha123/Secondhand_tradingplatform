@echo off
cd /d "%~dp0"
title Campus Trade - Client
python -m client.app
if errorlevel 1 (
  echo.
  echo Client failed to start. See the error message above.
  echo If PyQt6 is missing run:  pip install PyQt6
  echo Or run:  python tools\bootstrap_deps.py
  echo.
  pause
)