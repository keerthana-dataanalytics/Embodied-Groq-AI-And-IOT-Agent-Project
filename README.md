# 🤖 Aether-IoT • Embodied Groq AI Agent for ESP8266 & ESP32

An autonomous Agentic IoT Node built with **MicroPython**, **Groq Cloud AI** (`openai/gpt-oss-20b`), and physical hardware actuation (LED, Wi-Fi telemetry, voice interaction). Fully compatible with **Windows, Linux, and macOS**.

---

## 📁 Package Contents

| File | Purpose |
| :--- | :--- |
| `1_install_requirements.bat` | Windows 1-click dependency installer (`pyserial`, `esptool`) |
| `2_run_bridge_server.bat` | Windows 1-click launcher for the local bridge server on port `5000` |
| `3_upload_code_to_board.bat`| Windows 1-click script to upload `boot.py`, `main.py`, and `index.html` |
| `flash_esp8266_firmware.bat` | Windows 1-click full flasher for NodeMCU ESP8266 |
| `flash_esp32_firmware.bat` | Windows 1-click full flasher for NodeMCU-32S / ESP32 |
| `bridge_server.py` | Cross-platform bridge server connecting Web UI, Groq AI, and microcontroller |
| `flash_files.py` | Cross-platform MicroPython Raw REPL file uploader with chunk flow control |
| `index.html` | Responsive glassmorphism web dashboard with voice STT/TTS and hardware engine |
| `boot.py` | Boot script initializing SoftAP (`ESP8266-AI-Agent`) and auto-connecting to Wi-Fi |
| `main.py` | Standalone server with Captive Portal DNS, REST API, and GPIO actuator |
| `firmware.bin` | Official MicroPython v1.22.2 firmware binary for ESP8266 (4MB) |
| `esp32_firmware.bin` | Official MicroPython v1.22.2 firmware binary for ESP32 (4MB) |
| `requirements.txt` | Python dependencies (`pyserial`, `esptool`) |
| `WINDOWS_GUIDE.md` | Complete step-by-step guide and troubleshooting for Windows users |

---

## 🚀 Quick Start on Windows

1. Double-click **`1_install_requirements.bat`** (installs `pyserial` and `esptool`).
2. Plug your board into any USB port.
3. If flashing fresh firmware:
   * Double-click **`flash_esp8266_firmware.bat`** (for ESP8266) OR **`flash_esp32_firmware.bat`** (for ESP32).
4. Double-click **`2_run_bridge_server.bat`** to start the web dashboard!
   * Access on PC: [`http://localhost:5000`](http://localhost:5000)
   * Access on Mobile/Tablet: `http://<YOUR_PC_IP>:5000`

See [**`WINDOWS_GUIDE.md`**](file:///home/adhithan/esp8266-groq-ai/WINDOWS_GUIDE.md) for full instructions and driver links.

---

## 🐧 Quick Start on Linux / macOS

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the bridge server
python3 bridge_server.py

# 3. Upload code to board
python3 flash_files.py
```

---

## 🔌 Standalone Mode (USB Charger / Power Bank)

You can unplug the board from the PC and plug it into any USB charger:
1. Connect phone to Wi-Fi: **`ESP8266-AI-Agent`** (password: `password123`).
2. Open browser to **`http://192.168.4.1`**.
3. Voice commands and hardware controls work directly!
