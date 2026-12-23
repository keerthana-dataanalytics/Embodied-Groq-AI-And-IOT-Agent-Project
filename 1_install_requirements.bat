@echo off
title Aether IoT - Install Python Dependencies
echo ========================================================
echo Installing Required Python Libraries (pyserial, esptool)
echo ========================================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found in your system PATH!
    echo Please install Python 3.9+ from https://www.python.org/
    echo Make sure to check the box "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo Found Python:
python --version
echo.
echo Installing requirements from requirements.txt...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to install dependencies. Please check your internet connection.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo [SUCCESS] All dependencies installed successfully!
echo ========================================================
echo.
pause
