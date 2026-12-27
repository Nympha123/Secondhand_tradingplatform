@echo off
cd /d "%~dp0"
title CampusTrade Local Launcher

if not exist "dist\CampusTradeServer\CampusTradeServer.exe" (
  echo [ERROR] dist\CampusTradeServer\CampusTradeServer.exe not found. Build it first or restore the local dist folder.
  pause
  exit /b 1
)
if not exist "dist\CampusTrade\CampusTrade.exe" (
  echo [ERROR] dist\CampusTrade\CampusTrade.exe not found. Build it first or restore the local dist folder.
  pause
  exit /b 1
)

echo Starting LOCAL server (TCP 8888 for desktop, HTTP 8765 for web)...
start "CampusTrade Local Server" "dist\CampusTradeServer\CampusTradeServer.exe"
timeout /t 3 /nobreak >nul

echo Starting LOCAL desktop client...
start "" "dist\CampusTrade\CampusTrade.exe"
echo Opening LOCAL web page (http://127.0.0.1:8765/) ...
start "" "http://127.0.0.1:8765/"

echo.
echo Local mode is ready. It works without CloudBase / internet.
echo Local data is stored in dist\CampusTradeServer\data\trade.db
echo Demo accounts: alice / bob / carol   password: 123456
echo Close this window when you no longer need the reminder.
pause
