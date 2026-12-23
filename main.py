# main.py - Unified Hardware Actuator & Web/Serial Server
import gc
gc.collect()

import machine
import network
import socket
import select
import json
import time
import sys
import os
import esp_srv

gc.collect()

p2 = machine.Pin(2, machine.Pin.OUT)
try:
    p16 = machine.Pin(16, machine.Pin.OUT)
except Exception:
    p16 = None

led_state = False
p2.value(1)
if p16:
    p16.value(1)

def set_led(on):
    global led_state
    led_state = on
    val = 0 if on else 1
    p2.value(val)
    if p16:
        p16.value(val)

def blink_led(times=3, delay_ms=100):
    global led_state
    for _ in range(times):
        p2.value(0)
        if p16:
            p16.value(0)
        time.sleep_ms(delay_ms)
        p2.value(1)
        if p16:
            p16.value(1)
        time.sleep_ms(delay_ms)
    val = 0 if led_state else 1
    p2.value(val)
    if p16:
        p16.value(val)

sta = network.WLAN(network.STA_IF)
ap = network.WLAN(network.AP_IF)

def get_status_dict():
    gc.collect()
    sta_connected = sta.isconnected()
    ip_addr = sta.ifconfig()[0] if sta_connected else ap.ifconfig()[0]
    rssi = None
    ssid = None
    if sta_connected:
        try:
            rssi = sta.status('rssi')
        except Exception:
            pass
        for key in ('ssid', 'essid'):
            try:
                val = sta.config(key)
                if isinstance(val, bytes):
                    val = val.decode('utf-8', 'ignore')
                if val:
                    ssid = val
                    break
            except Exception:
                pass
        if not ssid:
            try:
                with open('wifi.json', 'r') as f:
                    ssid = json.loads(f.read()).get('ssid')
            except Exception:
                pass
    return {
        "led": 1 if led_state else 0,
        "free_ram": gc.mem_free(),
        "uptime": time.ticks_ms() // 1000,
        "ip": ip_addr,
        "ap_ip": ap.ifconfig()[0],
        "sta_ip": sta.ifconfig()[0] if sta_connected else None,
        "connected_wifi": sta_connected,
        "sta_status": sta.status(),
        "rssi": rssi,
        "ssid": ssid,
        "device": "ESP Microcontroller"
    }

def handle_serial_cmd(cmd):
    if cmd in ['CMD:LED:1', 'CMD:LED:ON']:
        set_led(True)
        print("RESP:" + json.dumps(get_status_dict()))
    elif cmd in ['CMD:LED:0', 'CMD:LED:OFF']:
        set_led(False)
        print("RESP:" + json.dumps(get_status_dict()))
    elif cmd == 'CMD:LED:TOGGLE':
        set_led(not led_state)
        print("RESP:" + json.dumps(get_status_dict()))
    elif cmd.startswith('CMD:BLINK'):
        count = 3
        try:
            if ':' in cmd[9:]:
                count = int(cmd.split(':')[-1])
        except Exception:
            pass
        blink_led(count)
        print("RESP:" + json.dumps(get_status_dict()))
    elif cmd == 'CMD:STATUS':
        print("RESP:" + json.dumps(get_status_dict()))
    elif cmd == 'CMD:SCAN':
        res = esp_srv.scan_wifi_networks(sta)
        for net in res.get('networks', []):
            print("NET:" + json.dumps(net))
        print("RESP:" + json.dumps(res))
    elif cmd.startswith('CMD:CONNECT:'):
        parts = cmd[12:].split(':', 1)
        target_ssid = parts[0]
        target_pass = parts[1] if len(parts) > 1 else ""
        try:
            sta.disconnect()
            time.sleep_ms(50)
        except Exception:
            pass
        sta.connect(target_ssid, target_pass)
        esp_srv.save_wifi_config(target_ssid, target_pass)
        print("RESP:" + json.dumps({"status": "connecting", "ssid": target_ssid}))

def handle_http(cl, ap_ip, html_size):
    cl.settimeout(3.0)
    req = cl.recv(1024)
    if not req:
        return
    parts = req.decode('utf-8', 'ignore').split('\r\n')[0].split()
    if len(parts) < 2:
        return
    method, full_path = parts[0], parts[1]
    base_path = full_path.split('?')[0]
    params = esp_srv.parse_query_params(full_path)

    if base_path in ['/generate_204', '/gen_204', '/hotspot-detect.html', '/ncsi.txt', '/connecttest.txt']:
        esp_srv.send_redirect(cl, ap_ip)
    elif base_path == '/api/status':
        esp_srv.send_json(cl, get_status_dict())
    elif base_path == '/api/led':
        sp = params.get('state', '').lower()
        if sp in ['1', 'on', 'true']:
            set_led(True)
        elif sp in ['0', 'off', 'false']:
            set_led(False)
        elif sp == 'toggle':
            set_led(not led_state)
        esp_srv.send_json(cl, get_status_dict())
    elif base_path == '/api/blink':
        blink_led(int(params.get('count', '3')))
        esp_srv.send_json(cl, get_status_dict())
    elif base_path == '/api/scan':
        esp_srv.send_json(cl, esp_srv.scan_wifi_networks(sta))
    elif base_path == '/api/connect':
        target_ssid = esp_srv.unquote(params.get('ssid', ''))
        target_pass = esp_srv.unquote(params.get('password', ''))
        if target_ssid:
            try:
                sta.disconnect()
                time.sleep_ms(50)
            except Exception:
                pass
            sta.connect(target_ssid, target_pass)
            esp_srv.save_wifi_config(target_ssid, target_pass)
            esp_srv.send_json(cl, {"status": "connecting", "ssid": target_ssid})
        else:
            esp_srv.send_json(cl, {"error": "Missing ssid"})
    elif base_path == '/api/speedtest':
        st = get_status_dict()
        st["mode"] = "esp_local"
        esp_srv.send_json(cl, st)
    elif base_path == '/api/speed_down':
        esp_srv.handle_speed_down(cl, params)
    elif base_path == '/api/speed_up':
        esp_srv.handle_speed_up(cl, method, req)
    elif base_path in ['/', '/index.html']:
        hdr = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {}\r\nConnection: close\r\n\r\n".format(html_size)
        cl.sendall(hdr.encode())
        try:
            with open('index.html', 'rb') as f:
                while True:
                    chunk = f.read(512)
                    if not chunk:
                        break
                    cl.sendall(chunk)
        except Exception as fe:
            print("Error reading index.html:", fe)
    else:
        esp_srv.send_redirect(cl, ap_ip)

def start_server():
    gc.collect()
    try:
        html_size = os.stat('index.html')[6]
    except Exception:
        html_size = 0

    dns_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dns_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    dns_sock.bind(('0.0.0.0', 53))
    dns_sock.setblocking(False)

    http_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    http_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    http_sock.bind(('0.0.0.0', 80))
    http_sock.listen(4)
    http_sock.setblocking(False)

    try:
        import select as uselect
    except ImportError:
        import uselect
    poll_serial = uselect.poll()
    poll_serial.register(sys.stdin, uselect.POLLIN)

    ap_ip = ap.ifconfig()[0]
    print("==> Ready! Listening on USB Serial and HTTP :80...")

    while True:
        try:
            if poll_serial.poll(0):
                cmd_line = sys.stdin.readline()
                if cmd_line:
                    handle_serial_cmd(cmd_line.strip())

            rlist, _, _ = select.select([dns_sock, http_sock], [], [], 0.05)
            for s in rlist:
                if s is dns_sock:
                    try:
                        data, addr = dns_sock.recvfrom(512)
                        resp = esp_srv.build_dns_response(data, ap_ip)
                        if resp:
                            dns_sock.sendto(resp, addr)
                    except Exception:
                        pass
                elif s is http_sock:
                    cl = None
                    try:
                        cl, _ = http_sock.accept()
                        handle_http(cl, ap_ip, html_size)
                    except Exception:
                        pass
                    if cl:
                        try:
                            cl.close()
                        except Exception:
                            pass
            gc.collect()
        except Exception:
            gc.collect()

blink_led(2, 80)
start_server()
