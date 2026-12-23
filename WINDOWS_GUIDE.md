# 🪟 Windows Quick Start & Troubleshooting Guide

This package is pre-configured for complete compatibility with **Windows 10 and Windows 11**.

---

## ⚡ 1. Prerequisites on Windows

### A. Install Python
1. Download Python 3.10+ from the official website: [python.org/downloads](https://www.python.org/downloads/)
2. Run the installer and **MANDATORY**: check the box **"Add Python to PATH"** at the bottom of the installer window before clicking Install.

### B. USB Drivers (If COM port doesn't appear in Device Manager)
When you plug the board into Windows, open **Device Manager** &rarr; **Ports (COM & LPT)**:
* **NodeMCU ESP8266 (CH340 chip):**
  * If it shows *USB2.0-Serial* with a yellow triangle, download and install the [CH341SER Windows Driver](https://www.wch-ic.com/downloads/CH341SER_EXE.html).
* **ESP32 / NodeMCU-32S (CP2102 chip):**
  * If needed, download and install the [Silicon Labs CP210x VCP Windows Driver](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers).

---

## 🚀 2. Easy One-Click Setup (Batch Files)

Everything can be operated by double-clicking the provided `.bat` scripts:

| Script | Purpose |
| :--- | :--- |
| **`1_install_requirements.bat`** | Installs `pyserial` and `esptool` using `pip`. Run this once first! |
| **`2_run_bridge_server.bat`** | Starts the local AI Bridge Server on port `5000`. Auto-detects your COM port! |
| **`3_upload_code_to_board.bat`** | Uploads `boot.py`, `main.py`, and `index.html` to an existing MicroPython board. |
| **`flash_esp8266_firmware.bat`** | Erases ESP8266, writes `firmware.bin` (MicroPython v1.22.2), and uploads code. |
| **`flash_esp32_firmware.bat`** | Erases ESP32, writes `esp32_firmware.bin` (MicroPython v1.22.2), and uploads code. |

---

## 🌐 3. Using the AI Dashboard

### PC Bridge Mode (Connected via USB)
1. Double-click `2_run_bridge_server.bat`.
2. Open your browser to:
   * On this Windows PC: **[`http://localhost:5000`](http://localhost:5000)**
   * On your Phone / Tablet (same Wi-Fi): **`http://<YOUR_PC_IP>:5000`**
3. Talk with voice or type commands ("turn on LED", "blink 5 times", "what is your status").

### Standalone Mode (USB Charger / Power Bank)
1. Unplug the board from the PC and plug it into any 5V USB charger.
2. **Access Method 1 (Direct SoftAP):**
   * Connect your phone/laptop to the Wi-Fi network: **`ESP8266-AI-Agent`**
   * Password: **`password123`**
   * Open: **[`http://192.168.4.1`](http://192.168.4.1)**
3. **Access Method 2 (Home Wi-Fi / Hotspot):**
   * The board will automatically connect to Wi-Fi / hotspot `Ke_03_` (password `123456789`).
   * *Note:* Ensure your phone hotspot is set to **2.4 GHz band** (*"Maximize Compatibility"* on iPhone or *"2.4 GHz band"* on Android).

---

## 🔧 4. Manual Command Line (PowerShell / CMD)

If you prefer using the command prompt:
```cmd
REM 1. Install dependencies
python -m pip install -r requirements.txt

REM 2. Run the bridge server (auto-detects COM port, or specify COM3)
python bridge_server.py
python bridge_server.py COM3

REM 3. Upload scripts to board
python flash_files.py
python flash_files.py COM3
```
