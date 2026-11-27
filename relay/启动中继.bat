@echo off
chcp 65001 >nul
title 太仓水务 HA 中继代理
cd /d "%~dp0"

echo ============================================
echo   太仓水务 Home Assistant 中继代理
echo ============================================
echo.

where node >nul 2>nul
if %errorlevel%==0 (
    set NODE_CMD=node
) else (
    echo [提示] 系统 PATH 中未找到 node，尝试 WorkBuddy 内置 Node...
    if exist "C:\Users\cxytt\.workbuddy\binaries\node\versions\22.22.2-6\node.exe" (
        set NODE_CMD="C:\Users\cxytt\.workbuddy\binaries\node\versions\22.22.2-6\node.exe"
    ) else (
        echo [错误] 未找到 Node.js。请先安装 Node.js 18 或更高版本：
        echo         https://nodejs.org/
        echo         安装完成后重新双击本文件。
        pause
        exit /b 1
    )
)

echo 正在启动中继代理，端口 8787...
echo 本机局域网 IP 见下方，HA 集成里网关地址填 http://该IP:8787
echo.
%NODE_CMD% server.js 8787
pause
