@echo off
chcp 65001 >nul
title AstrBot - bot framework
set "PY=%~dp0runtime\pythons\cpython-3.12.16-windows-x86_64-none\python.exe"
set "TMP=%~dp0runtime\tmp"
set "TEMP=%~dp0runtime\tmp"
set PYTHONIOENCODING=utf-8
if not exist "%PY%" goto :nopy
if not exist "%~dp0AstrBot\main.py" goto :nomain
cd /d "%~dp0AstrBot"
echo [AstrBot] starting...
echo [AstrBot] WebUI: http://127.0.0.1:6185
echo [AstrBot] OneBot reverse WS listening on ws://127.0.0.1:6199/ws
echo.
"%PY%" main.py
echo.
echo [AstrBot] process exited.
pause
goto :eof

:nopy
echo [ERROR] python not found: %PY%
pause
goto :eof

:nomain
echo [ERROR] cannot find %~dp0AstrBot\main.py
pause
goto :eof