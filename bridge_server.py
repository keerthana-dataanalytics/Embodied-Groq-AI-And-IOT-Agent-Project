#!/usr/bin/env python3
"""
Aether-8266 & ESP32 Local Bridge Server & Groq Agent Host
Cross-platform: Windows, macOS, and Linux compatible.
Connects local web UI and Groq AI directly to the physical ESP microcontroller via USB Serial on port 5000.
"""

import http.server
import http.client
import socketserver
import urllib.request
import urllib.parse
import threading
import concurrent.futures
import serial
import serial.tools.list_ports
import socket
import json
import time
import sys
import os
import re

def _load_dotenv():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except Exception:
        pass

_load_dotenv()
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = "openai/gpt-oss-20b"
PORT = 5000
BAUD_RATE = 115200

# Global state
led_state = False
start_time = time.time()
serial_lock = threading.Lock()
discovery_lock = threading.Lock()
ser = None
active_serial_port = None
serial_responsive = True
last_serial_probe = 0.0
esp_http_base = os.environ.get("ESP_HOST")
last_discovery_time = 0.0
ESP_CACHE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".esp_host_cache")

def get_local_ip():
    """Dynamically determine local network IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def auto_detect_serial_port(override_port=None):
    """Auto-detects the USB-to-Serial port across Windows (COMx) and Linux/macOS."""
    if override_port:
        return override_port
    
    env_port = os.environ.get("SERIAL_PORT")
    if env_port:
        return env_port

    ports = list(serial.tools.list_ports.comports())
    if not ports:
        return "COM3" if os.name == 'nt' else "/dev/ttyUSB0"

    # Search for known USB-to-Serial chips (CH340, CP210x, FTDI)
    usb_keywords = ["ch340", "cp210", "ftdi", "uart", "usb serial", "usb-to-serial", "1a86:7523", "10c4:ea60", "usb"]
    for p in ports:
        desc = (p.description or "").lower()
        hwid = (p.hwid or "").lower()
        if any(k in desc or k in hwid for k in usb_keywords):
            print(f"==> Detected hardware device on {p.device}: {p.description}")
            return p.device

    # On Windows, ignore default empty COM1 if another COM exists
    for p in ports:
        if os.name == 'nt' and p.device.upper() != 'COM1':
            return p.device

    return ports[0].device

def init_serial(port_name=None):
    global ser, led_state, active_serial_port
    target_port = port_name or active_serial_port or auto_detect_serial_port()
    active_serial_port = target_port

    try:
        ser = serial.Serial()
        ser.port = target_port
        ser.baudrate = BAUD_RATE
        ser.timeout = 0.2
        # Prevent auto-reset line pulling on CP2102/CH340
        ser.dtr = False
        ser.rts = False
        ser.open()
        time.sleep(0.1)
        ser.write(b"\r\nCMD:STATUS\r\n")
        time.sleep(0.1)
        print(f"==> Serial connection to {target_port} established!")
        return True
    except Exception as e:
        print(f"==> Warning: Could not open {target_port}: {e}")
        ser = None
        return False

def save_esp_host_cache(base_url):
    global esp_http_base
    if not base_url:
        return
    esp_http_base = base_url.rstrip("/")
    try:
        with open(ESP_CACHE_PATH, "w", encoding="utf-8") as f:
            f.write(esp_http_base)
    except Exception:
        pass

def load_esp_host_cache():
    if esp_http_base:
        return esp_http_base.rstrip("/")
    try:
        if os.path.exists(ESP_CACHE_PATH):
            with open(ESP_CACHE_PATH, "r", encoding="utf-8") as f:
                val = f.read().strip()
                if val.startswith("http"):
                    return val.rstrip("/")
    except Exception:
        pass
    return None

def probe_esp_url(base_url, timeout=0.45):
    try:
        with urllib.request.urlopen(f"{base_url}/api/status", timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
            if isinstance(d, dict) and "free_ram" in d and "ap_ip" in d:
                return base_url
    except Exception:
        pass
    return None

def discover_esp_http(force=False):
    global esp_http_base, last_discovery_time
    with discovery_lock:
        now = time.time()
        if not force and (now - last_discovery_time) < 20.0:
            return esp_http_base
        last_discovery_time = now

        cached = load_esp_host_cache()
        if cached and probe_esp_url(cached, timeout=0.6):
            esp_http_base = cached
            return esp_http_base

        if probe_esp_url("http://192.168.4.1", timeout=0.5):
            save_esp_host_cache("http://192.168.4.1")
            return esp_http_base

        local_ip = get_local_ip()
        parts = local_ip.split(".")
        if len(parts) == 4 and local_ip != "127.0.0.1":
            prefix = ".".join(parts[:3])
            candidates = [f"http://{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" != local_ip]
            with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
                for found in ex.map(lambda u: probe_esp_url(u, 0.35), candidates):
                    if found:
                        save_esp_host_cache(found)
                        print(f"==> Discovered ESP microcontroller over Wi-Fi at {found}")
                        return esp_http_base
        return None

def esp_http_request(path, timeout=3.0):
    global esp_http_base
    if not esp_http_base:
        discover_esp_http()
    if not esp_http_base:
        return None
    try:
        with urllib.request.urlopen(f"{esp_http_base}{path}", timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        # Cached IP may have changed; retry discovery once
        old = esp_http_base
        esp_http_base = None
        if discover_esp_http(force=True) and esp_http_base != old:
            try:
                with urllib.request.urlopen(f"{esp_http_base}{path}", timeout=timeout) as r:
                    return json.loads(r.read().decode("utf-8"))
            except Exception:
                pass
        return None

def execute_on_esp(command, timeout=0.5):
    global ser, led_state, serial_responsive, last_serial_probe
    now = time.time()
    # Skip slow serial wait when serial is unresponsive and Wi-Fi link is active, re-probing every 10s
    if not serial_responsive and esp_http_base and (now - last_serial_probe) < 10.0:
        return None

    if command.startswith("CMD:SCAN"):
        timeout = 5.0
    elif command.startswith("CMD:BLINK"):
        timeout = 2.5

    with serial_lock:
        if not ser or not ser.is_open:
            if not init_serial():
                serial_responsive = False
                last_serial_probe = time.time()
                return None
        try:
            # Drain any stale incoming bytes before sending
            if ser.in_waiting:
                ser.read(ser.in_waiting)

            ser.write((command + "\n").encode('utf-8'))
            ser.flush()

            start_t = time.time()
            accumulated = []

            while time.time() - start_t < timeout:
                if ser.in_waiting:
                    chunk = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
                    accumulated.append(chunk)
                    full_text = "".join(accumulated)
                    if "RESP:" in full_text:
                        time.sleep(0.03)
                        if ser.in_waiting:
                            accumulated.append(ser.read(ser.in_waiting).decode('utf-8', errors='ignore'))
                        break
                time.sleep(0.03)

            out = "".join(accumulated)
            has_resp = False
            for line in out.splitlines():
                if line.startswith("RESP:"):
                    has_resp = True
                    try:
                        d = json.loads(line[5:])
                        if 'led' in d:
                            led_state = (d['led'] == 1)
                        if d.get('sta_ip'):
                            save_esp_host_cache(f"http://{d['sta_ip']}")
                    except Exception:
                        pass
            serial_responsive = has_resp
            last_serial_probe = time.time()
            return out if has_resp else None
        except Exception as e:
            print("Serial error:", e)
            try:
                ser.close()
            except Exception:
                pass
            ser = None
            serial_responsive = False
            last_serial_probe = time.time()
            return None

def set_led(on):
    global led_state
    cmd = "CMD:LED:1" if on else "CMD:LED:0"
    res = execute_on_esp(cmd)
    if res is None:
        res = esp_http_request(f"/api/led?state={'on' if on else 'off'}")
    led_state = on
    return res

def toggle_led():
    res = execute_on_esp("CMD:LED:TOGGLE")
    if res is None:
        res = esp_http_request("/api/led?state=toggle")
    return res

def blink_led(count=3):
    res = execute_on_esp(f"CMD:BLINK:{count}")
    if res is None:
        res = esp_http_request(f"/api/blink?count={count}", timeout=max(3.0, count * 0.5 + 1.5))
    return res

def classify_rssi(rssi):
    if rssi is None:
        return None
    if rssi >= -50:
        return "Excellent"
    if rssi >= -65:
        return "Good"
    if rssi >= -75:
        return "Fair"
    return "Weak"

def get_telemetry(existing_res=None):
    global led_state
    res = existing_res if existing_res is not None else execute_on_esp("CMD:STATUS")
    transport = "USB Serial"
    parsed_dict = None

    if isinstance(res, dict):
        parsed_dict = res
        transport = f"Wi-Fi {esp_http_base}"
    elif isinstance(res, str):
        for line in res.splitlines():
            if line.startswith("RESP:"):
                try:
                    parsed_dict = json.loads(line[5:])
                    break
                except Exception:
                    pass

    if parsed_dict is None and existing_res is None:
        http_d = esp_http_request("/api/status", timeout=1.5)
        if isinstance(http_d, dict):
            parsed_dict = http_d
            transport = f"Wi-Fi {esp_http_base}"

    free_ram = 29000
    uptime = int(time.time() - start_time)
    sta_connected = False
    sta_ip = None
    ap_ip = "192.168.4.1"
    rssi = None
    ssid = None
    hardware_connected = False
    device_name = "ESP Microcontroller (Not Responding)"

    if isinstance(parsed_dict, dict):
        hardware_connected = True
        free_ram = parsed_dict.get('free_ram', free_ram)
        uptime = parsed_dict.get('uptime', uptime)
        if 'led' in parsed_dict:
            led_state = (parsed_dict['led'] == 1)
        if 'connected_wifi' in parsed_dict:
            sta_connected = parsed_dict['connected_wifi']
        if parsed_dict.get('sta_ip'):
            sta_ip = parsed_dict['sta_ip']
        if parsed_dict.get('ap_ip'):
            ap_ip = parsed_dict['ap_ip']
        if 'rssi' in parsed_dict:
            rssi = parsed_dict['rssi']
        if 'ssid' in parsed_dict:
            ssid = parsed_dict['ssid']
        base_dev = parsed_dict.get('device') or 'ESP Microcontroller'
        device_name = f"{base_dev} ({transport})"

    return {
        "led": 1 if led_state else 0,
        "free_ram": free_ram,
        "uptime": uptime,
        "ip": get_local_ip(),
        "ap_ip": ap_ip,
        "sta_ip": sta_ip,
        "connected_wifi": sta_connected,
        "hardware_connected": hardware_connected,
        "rssi": rssi,
        "signal_quality": classify_rssi(rssi),
        "ssid": ssid,
        "serial_port": active_serial_port,
        "esp_host": esp_http_base,
        "device": device_name
    }

def measure_wifi_speed():
    """Measure internet Wi-Fi ping, download, and upload speeds plus ESP signal strength."""
    t_esp0 = time.perf_counter()
    telemetry = get_telemetry()
    esp_ping_ms = round((time.perf_counter() - t_esp0) * 1000, 1)

    result = {
        "mode": "internet",
        "source": "Cloudflare Speed Test + ESP Telemetry",
        "ping_ms": None,
        "download_mbps": None,
        "upload_mbps": None,
        "esp_ping_ms": esp_ping_ms,
        "rssi": telemetry.get("rssi"),
        "signal_quality": telemetry.get("signal_quality"),
        "ssid": telemetry.get("ssid"),
        "connected_wifi": telemetry.get("connected_wifi"),
        "sta_ip": telemetry.get("sta_ip"),
        "timestamp": int(time.time())
    }

    conn = None
    try:
        conn = http.client.HTTPSConnection("speed.cloudflare.com", timeout=15)
        headers = {"User-Agent": "Mozilla/5.0 Aether-IoT/1.0"}

        # Warmup TLS connection
        conn.request("GET", "/__down?bytes=0", headers=headers)
        conn.getresponse().read()

        # 1. Ping (median of 3 HTTP keep-alive round-trips)
        pings = []
        for _ in range(3):
            t0 = time.perf_counter()
            conn.request("GET", "/__down?bytes=0", headers=headers)
            conn.getresponse().read()
            pings.append((time.perf_counter() - t0) * 1000.0)
        pings.sort()
        result["ping_ms"] = round(pings[1], 1)

        # 2. Download speed (up to 5 MB, capped at 5s)
        t_dl_start = time.perf_counter()
        conn.request("GET", "/__down?bytes=5000000", headers=headers)
        resp = conn.getresponse()
        dl_bytes = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            dl_bytes += len(chunk)
            if time.perf_counter() - t_dl_start > 5.0:
                break
        dl_elapsed = max(time.perf_counter() - t_dl_start, 0.001)
        dl_mbps = (dl_bytes * 8.0) / (dl_elapsed * 1_000_000.0)
        result["download_mbps"] = round(dl_mbps, 2)

        # Re-open fresh connection in case download closed early
        conn.close()
        conn = http.client.HTTPSConnection("speed.cloudflare.com", timeout=15)

        # 3. Upload speed (adaptive payload: 2 MB or 512 KB for slower connections)
        up_size = 2_000_000 if dl_mbps >= 5.0 else 512_000
        payload = b"0" * up_size
        up_headers = {
            "User-Agent": "Mozilla/5.0 Aether-IoT/1.0",
            "Content-Type": "application/octet-stream"
        }
        t_ul_start = time.perf_counter()
        conn.request("POST", "/__up", body=payload, headers=up_headers)
        conn.getresponse().read()
        ul_elapsed = max(time.perf_counter() - t_ul_start, 0.001)
        result["upload_mbps"] = round((up_size * 8.0) / (ul_elapsed * 1_000_000.0), 2)

    except Exception as e:
        result["offline"] = True
        result["error"] = str(e)
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    return result

class AgentHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Concise logging
        if "/api/status" not in (args[0] if args else ""):
            super().log_message(format, *args)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()

    def send_json(self, obj, status=200):
        data = json.dumps(obj).encode('utf-8')
        try:
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        if path == '/favicon.ico':
            try:
                self.send_response(204)
                self.end_headers()
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass

        elif path in ['/', '/index.html']:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            index_path = os.path.join(base_dir, 'index.html')
            try:
                with open(index_path, 'rb') as f:
                    content = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(f"Error loading index.html: {e}".encode())

        elif path == '/api/status':
            self.send_json(get_telemetry())

        elif path == '/api/led':
            state_val = params.get('state', [''])[0].lower()
            res = None
            if state_val in ['1', 'on', 'true']:
                res = set_led(True)
            elif state_val in ['0', 'off', 'false']:
                res = set_led(False)
            elif state_val == 'toggle':
                res = toggle_led()
            self.send_json(get_telemetry(res))

        elif path == '/api/blink':
            count = int(params.get('count', ['3'])[0])
            res = blink_led(count)
            self.send_json(get_telemetry(res))

        elif path == '/api/scan':
            scan_out = execute_on_esp("CMD:SCAN")
            nets = []
            if scan_out:
                for line in scan_out.splitlines():
                    if line.startswith("NET:"):
                        try:
                            nets.append(json.loads(line[4:]))
                        except Exception:
                            pass
            else:
                http_scan = esp_http_request("/api/scan", timeout=6.0)
                if isinstance(http_scan, dict):
                    nets = http_scan.get("networks", [])
            self.send_json({"networks": nets})

        elif path == '/api/connect':
            ssid_list = params.get('ssid', [''])
            pass_list = params.get('password', [''])
            target_ssid = ssid_list[0] if ssid_list else ''
            target_pass = pass_list[0] if pass_list else ''

            if target_ssid:
                res = execute_on_esp(f"CMD:CONNECT:{target_ssid}:{target_pass}")
                if res is None:
                    q = urllib.parse.urlencode({"ssid": target_ssid, "password": target_pass})
                    esp_http_request(f"/api/connect?{q}", timeout=3.0)
                self.send_json({"status": "connecting", "ssid": target_ssid})
            else:
                self.send_json({"error": "Missing ssid"})

        elif path == '/api/speedtest':
            self.send_json(measure_wifi_speed())

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/api/chat':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                req_data = json.loads(body)
            except:
                req_data = {}

            messages = req_data.get('messages', [])
            api_key = (req_data.get('apiKey') or '').strip() or GROQ_API_KEY
            model = req_data.get('model', GROQ_MODEL)

            groq_req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps({
                    "model": model,
                    "messages": messages
                }).encode('utf-8'),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 Aether-IoT/1.0"
                }
            )

            try:
                with urllib.request.urlopen(groq_req, timeout=15) as resp:
                    groq_res = json.loads(resp.read().decode('utf-8'))
                    reply = groq_res['choices'][0]['message']['content']

                    # Robust regex tool detector
                    tool_match = re.search(r'\{[\s\S]*?"tool"\s*:\s*"([^"]+)"[\s\S]*?\}', reply)
                    if tool_match:
                        try:
                            tool_json = json.loads(tool_match.group(0))
                            t_name = tool_json.get('tool')
                            if t_name == 'set_led':
                                set_led(tool_json.get('state') == 'on')
                            elif t_name == 'blink_led':
                                threading.Thread(target=blink_led, args=(tool_json.get('count', 3),)).start()
                        except Exception as te:
                            print("Tool exec error:", te)

                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    self.wfile.write(json.dumps(groq_res).encode('utf-8'))

            except urllib.error.HTTPError as e:
                err_body = e.read().decode('utf-8')
                print("Groq HTTP Error:", e.code, err_body)
                self.send_response(e.code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(err_body.encode('utf-8'))
            except Exception as e:
                print("Groq Connection Error:", e)
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({"error": {"message": str(e)}}).encode('utf-8'))

        else:
            self.send_response(404)
            self.end_headers()

def run_server(custom_port=None):
    target_port = auto_detect_serial_port(custom_port)
    init_serial(target_port)
    local_ip = get_local_ip()

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    socketserver.ThreadingTCPServer.daemon_threads = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", PORT), AgentHandler) as httpd:
        print(f"")
        print(f"===========================================================")
        print(f"🚀 AETHER GROQ AI BRIDGE SERVER RUNNING!")
        print(f"===========================================================")
        print(f"💻 On this PC:       http://localhost:{PORT}")
        print(f"📱 On Mobile/Tablet: http://{local_ip}:{PORT}")
        print(f"⚡ Hardware Port:    {target_port} (Microcontroller Live)")
        print(f"🤖 Groq Model:       {GROQ_MODEL} (Authenticated)")
        print(f"===========================================================")
        print(f"Press Ctrl+C to stop the server anytime.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server gracefully...")

if __name__ == '__main__':
    arg_port = sys.argv[1] if len(sys.argv) > 1 else None
    run_server(arg_port)
