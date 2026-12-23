@echo off
title Aether Groq AI Bridge Server
echo ========================================================
echo Starting Aether Groq AI Local Bridge Server
echo ========================================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python from https://www.python.org/
    pause
    exit /b 1
)

python bridge_server.py
if errorlevel 1 (
    echo.
    echo Server terminated with an error.
    pause
)
