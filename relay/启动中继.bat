@echo off
title Taicang Water HA Relay
cd /d "%~dp0"

echo ============================================
echo   Taicang Water HA Relay Proxy
echo ============================================
echo.

set "NODE_CMD="
where node >nul 2>nul && set "NODE_CMD=node"

if defined NODE_CMD goto START

rem Try WorkBuddy built-in Node (any version folder)
for /d %%D in ("C:\Users\cxytt\.workbuddy\binaries\node\versions\*") do (
    if exist "%%D\node.exe" set "NODE_CMD=%%D\node.exe"
)

if defined NODE_CMD goto START

echo [ERROR] Node.js 18+ not found.
echo Install Node.js from https://nodejs.org/ then run this file again.
pause
exit /b 1

:START
echo Starting relay on port 8787...
echo HA gateway URL should be: http://<this-PC-LAN-IP>:8787
echo.
%NODE_CMD% server.js 8787
pause
