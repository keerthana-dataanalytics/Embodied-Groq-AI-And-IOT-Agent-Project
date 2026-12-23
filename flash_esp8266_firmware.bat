@echo off
title Flash ESP8266 MicroPython & AI Firmware
echo ========================================================
echo ESP8266 Full Firmware Flasher (MicroPython v1.22.2)
echo ========================================================
echo.
set /p COMPORT="Enter COM port (e.g. COM3) [press Enter for auto-detect]: "

if "%COMPORT%"=="" (
    echo Auto-detecting COM port...
    set PORT_PARAM=
) else (
    set PORT_PARAM=--port %COMPORT%
)

echo.
echo Step 1: Erasing ESP8266 flash memory...
esptool --chip esp8266 %PORT_PARAM% erase_flash
if errorlevel 1 (
    echo [ERROR] Flash erase failed! Please check cable connection or hold FLASH button while plugging in.
    pause
    exit /b 1
)

echo.
echo Step 2: Writing MicroPython firmware.bin at 0x00000...
esptool --chip esp8266 %PORT_PARAM% --baud 460800 write_flash --flash_mode dio 0x00000 firmware.bin
if errorlevel 1 (
    echo [ERROR] Firmware flash failed! Retrying at lower baud 115200...
    esptool --chip esp8266 %PORT_PARAM% --baud 115200 write_flash --flash_mode dio 0x00000 firmware.bin
    if errorlevel 1 (
        echo [FATAL] Flash write failed.
        pause
        exit /b 1
    )
)

echo.
echo Step 3: Waiting 3 seconds for board to initialize...
timeout /t 3 /nobreak >nul

echo.
echo Step 4: Uploading boot.py, main.py, and index.html...
python flash_files.py %COMPORT%
if errorlevel 1 (
    echo [WARNING] Code upload had an issue. You can re-run '3_upload_code_to_board.bat'.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo [SUCCESS] ESP8266 is completely flashed and ready!
echo SoftAP: ESP8266-AI-Agent (Pass: password123)
echo Web URL: http://192.168.4.1
echo ========================================================
pause
