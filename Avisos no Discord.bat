@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Avisos da pesca no Discord
if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" discord_avisos.py %*
) else (
    py discord_avisos.py %*
)
echo.
echo Os avisos do Discord foram desligados. Se apareceu algum erro acima, tire um print e mande para o Claude.
pause
