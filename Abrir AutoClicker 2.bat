@echo off
chcp 65001 >nul
cd /d "%~dp0"
title AutoClicker 2
if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" autoclicker_v2.py
) else (
    py autoclicker_v2.py
)
if errorlevel 1 (
    echo.
    echo O AutoClicker fechou com erro. Tire um print desta janela e mande para o Claude.
    pause
)
