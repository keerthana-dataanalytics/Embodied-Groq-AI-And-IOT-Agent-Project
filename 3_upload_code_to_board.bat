@echo off
title Aether IoT - Upload Python Code to Board
echo ========================================================
echo Uploading boot.py, main.py, and index.html to MicroPython
echo ========================================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH!
    pause
    exit /b 1
)

python flash_files.py
if errorlevel 1 (
    echo.
    echo [ERROR] Upload failed. Please check the COM port and USB connection.
    pause
    exit /b 1
)

echo.
pause
