@echo off
cd /d "%~dp0"
title Campus Trade - Server
python -m server.main
if errorlevel 1 (
  echo.
  echo Server failed to start. See the error message above.
  echo Common causes: port 8888 already in use, or Python not installed.
  echo.
  pause
)