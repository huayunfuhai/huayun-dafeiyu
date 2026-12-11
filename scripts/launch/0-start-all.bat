@echo off
chcp 65001 >nul
title QQ Bot Launcher
setlocal
echo ============================================================
echo   Starting QQ bot stack
echo     1/3 GPT-SoVITS  voice engine  http://127.0.0.1:9880
echo     2/3 SnowLuma    QQ protocol   http://127.0.0.1:5099
echo     3/3 AstrBot     framework     http://127.0.0.1:6185
echo ============================================================
echo   QQ must be logged in as the bot account before chatting.
echo.
echo   This script now WAITS for each port instead of guessing:
echo   GPT-SoVITS needs about 75-105 s before 9880 answers, and
echo   AstrBot started too early used to fail silently.
echo.
if not exist "%~dp0start-snowluma.bat" goto :nofile
if not exist "%~dp0start-astrbot.bat" goto :nofile

if exist "%~dp0start-gpt-sovits-ja.bat" goto :voice
echo [1/3] start-gpt-sovits-ja.bat not found - skipping voice (text only).
goto :snow

:voice
echo [1/3] GPT-SoVITS ... (leave this window open while the bot runs)
start "GPT-SoVITS" "%~dp0start-gpt-sovits-ja.bat"
call :wait_port 9880 200 "GPT-SoVITS"
if errorlevel 1 echo   [WARN] 9880 not ready after 200 s - replies will fall back to text.

:snow
echo [2/3] SnowLuma ...
start "SnowLuma" "%~dp0start-snowluma.bat"
call :wait_port 3000 150 "SnowLuma"
if errorlevel 1 (
    echo   [ERROR] SnowLuma 3000 never opened - AstrBot needs it. Aborting.
    pause
    goto :eof
)

echo [3/3] AstrBot ...
start "AstrBot" "%~dp0start-astrbot.bat"
call :wait_port 6185 240 "AstrBot"
if errorlevel 1 (
    echo   [ERROR] AstrBot 6185 never opened - check its window for the traceback.
    pause
    goto :eof
)
echo   AstrBot WebUI is up: http://127.0.0.1:6185
echo.
echo All three services are running. Close their windows to stop them.
echo   - want the bot without voice? run start-snowluma.bat + start-astrbot.bat
goto :eof

:wait_port
rem %1 port, %2 timeout seconds, %3 label. errorlevel 0 when the port opens.
set "_PORT=%1"
set /a "_LEFT=%2"
set "_NAME=%~3"
echo   waiting for %_NAME% on 127.0.0.1:%_PORT% ...
:wait_loop
netstat -an | find ":%_PORT% " | find "LISTEN" >nul 2>&1
if not errorlevel 1 (
    echo   %_NAME% ready
    exit /b 0
)
if "%_LEFT%"=="0" exit /b 1
set /a "_LEFT-=1"
timeout /t 1 /nobreak >nul 2>&1 || ping -n 2 127.0.0.1 >nul
goto :wait_loop

:nofile
echo [ERROR] start-snowluma.bat / start-astrbot.bat not found next to this file.
pause
goto :eof
