@echo off
title Flash ESP32 MicroPython & AI Firmware
echo ========================================================
echo ESP32 Full Firmware Flasher (MicroPython v1.22.2)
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
echo Step 1: Erasing ESP32 flash memory...
esptool --chip esp32 %PORT_PARAM% erase_flash
if errorlevel 1 (
    echo [ERROR] Flash erase failed! Please check cable connection or hold BOOT button on ESP32.
    pause
    exit /b 1
)

echo.
echo Step 2: Writing MicroPython esp32_firmware.bin at 0x1000...
esptool --chip esp32 %PORT_PARAM% --baud 460800 write_flash -z 0x1000 esp32_firmware.bin
if errorlevel 1 (
    echo [ERROR] Firmware flash failed! Retrying at 115200 baud...
    esptool --chip esp32 %PORT_PARAM% --baud 115200 write_flash -z 0x1000 esp32_firmware.bin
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
echo [SUCCESS] ESP32 is completely flashed and ready!
echo SoftAP: ESP8266-AI-Agent (Pass: password123)
echo Web URL: http://192.168.4.1
echo ========================================================
pause
