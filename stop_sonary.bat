@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-Sonary.ps1" -Stop
exit /b %errorlevel%
