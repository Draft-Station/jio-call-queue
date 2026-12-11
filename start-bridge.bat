@echo off
cd /d "%~dp0"
title jio-call-bridge
echo Starting the call bridge - leave this window open while you dial.
echo.
python "jio-call-bridge.py" %*
echo.
echo Bridge stopped.
pause >nul
