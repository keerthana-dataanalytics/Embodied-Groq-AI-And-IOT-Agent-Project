# boot.py - Universal ESP8266 & ESP32 Boot Initialization & Auto-Connect
import gc
import network
import machine
import time

try:
    import ujson as json
except ImportError:
    import json

try:
    import esp
    esp.osdebug(None)
except Exception:
    pass

gc.collect()

print("==> Initializing Microcontroller Network Interfaces...")

# 1. Hardware Pin status indication (active LOW)
p2 = machine.Pin(2, machine.Pin.OUT)
try:
    p16 = machine.Pin(16, machine.Pin.OUT)
except Exception:
    p16 = None

p2.value(1)  # OFF initially
if p16:
    p16.value(1)

def fast_blink(times=2, delay_ms=60):
    for _ in range(times):
        p2.value(0)
        if p16: p16.value(0)
        time.sleep_ms(delay_ms)
        p2.value(1)
        if p16: p16.value(1)
        time.sleep_ms(delay_ms)

# 2. Always Start Access Point (Guaranteed fallback access at 192.168.4.1)
ap = network.WLAN(network.AP_IF)
ap.active(True)
try:
    ap.config(essid="ESP8266-AI-Agent", password="password123")
except Exception:
    pass
print("==> SoftAP active: 'ESP8266-AI-Agent' (Pass: password123)")
print("==> Access Point IP:", ap.ifconfig()[0])

# 3. Start Station Interface and Auto-Connect to User Wi-Fi in background
sta = network.WLAN(network.STA_IF)
sta.active(True)

wifi_ssid = "Ke_03_"
wifi_pass = "123456789"

try:
    with open("wifi.json", "r") as f:
        cfg = json.loads(f.read())
        wifi_ssid = cfg.get("ssid", wifi_ssid)
        wifi_pass = cfg.get("password", wifi_pass)
except Exception:
    pass

try:
    print("==> Initiating connection to Wi-Fi '" + wifi_ssid + "'...")
    sta.connect(wifi_ssid, wifi_pass)
except Exception as e:
    print("==> Wi-Fi connect note:", e)

print("==> Boot sequence complete. Free RAM:", gc.mem_free())
gc.collect()
