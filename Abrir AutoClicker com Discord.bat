@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "discord_config.json" (
    start "Avisos da pesca no Discord" /min cmd /c "Avisos no Discord.bat"
) else (
    start "Avisos da pesca no Discord" cmd /c "Avisos no Discord.bat"
)
call "Abrir AutoClicker 2.bat"
