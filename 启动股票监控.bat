@echo off
chcp 65001 >nul
title 股票动向监控系统
cd /d "%~dp0"

echo ==================================================
echo   股票动向监控系统
echo ==================================================
echo.
echo  正在启动...
echo.

python app.py

if errorlevel 1 (
    echo.
    echo [错误] 启动失败！请检查Python是否已安装。
    echo.
    pause
)
