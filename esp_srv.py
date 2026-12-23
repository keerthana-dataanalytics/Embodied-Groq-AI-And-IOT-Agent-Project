import gc
import json
import time

def save_wifi_config(ssid, password):
    try:
        with open('wifi.json', 'w') as f:
            f.write(json.dumps({'ssid': ssid, 'password': password}))
    except Exception:
        pass

def unquote(s):
    if not s:
        return ""
    s = s.replace('+', ' ')
    if '%' not in s:
        return s
    parts = s.split('%')
    res = [parts[0]]
    for p in parts[1:]:
        if len(p) >= 2:
            try:
                res.append(chr(int(p[:2], 16)) + p[2:])
            except Exception:
                res.append('%' + p)
        else:
            res.append('%' + p)
    return ''.join(res)

def scan_wifi_networks(sta):
    try:
        if not sta.active():
            sta.active(True)
        results = []
        for n in sta.scan():
            ssid = n[0].decode('utf-8', 'ignore')
            if ssid:
                results.append({"ssid": ssid, "channel": n[2], "rssi": n[3], "auth": n[4]})
        return {"networks": results[:10]}
    except Exception as e:
        return {"networks": [], "error": str(e)}

def parse_query_params(path):
    params = {}
    if '?' in path:
        for pair in path.split('?', 1)[1].split('&'):
            if '=' in pair:
                k, v = pair.split('=', 1)
                params[k] = v
    return params

def build_dns_response(data, target_ip="192.168.4.1"):
    try:
        idx = 12
        parts = []
        while idx < len(data) and data[idx] != 0:
            l = data[idx]
            idx += 1
            parts.append(data[idx:idx+l].decode('utf-8', 'ignore'))
            idx += l
        domain = ".".join(parts).lower()
        if 'groq' in domain or 'openai' in domain or 'cloudflare' in domain:
            return None
        ip_parts = [int(p) for p in target_ip.split('.')]
        idx += 5
        return data[:2] + b'\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00' + data[12:idx] + b'\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04' + bytes(ip_parts)
    except Exception:
        return None

def send_json(cl, obj):
    data = json.dumps(obj)
    hdr = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nAccess-Control-Allow-Origin: *\r\nContent-Length: {}\r\nConnection: close\r\n\r\n".format(len(data))
    cl.sendall(hdr.encode() + data.encode())

def send_redirect(cl, ap_ip):
    cl.sendall(("HTTP/1.1 302 Found\r\nLocation: http://{}/\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".format(ap_ip)).encode())

def handle_speed_down(cl, params):
    try:
        total = int(params.get('bytes', '65536'))
    except Exception:
        total = 65536
    total = max(512, min(total, 262144))
    hdr = "HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nAccess-Control-Allow-Origin: *\r\nCache-Control: no-store\r\nContent-Length: {}\r\nConnection: close\r\n\r\n".format(total)
    cl.sendall(hdr.encode())
    chunk = b'A' * 512
    sent = 0
    while sent < total:
        rem = total - sent
        cl.sendall(chunk if rem >= 512 else chunk[:rem])
        sent += 512 if rem >= 512 else rem

def handle_speed_up(cl, method, req):
    if method == 'OPTIONS':
        cl.sendall(b"HTTP/1.1 200 OK\r\nAccess-Control-Allow-Origin: *\r\nAccess-Control-Allow-Methods: POST, OPTIONS\r\nAccess-Control-Allow-Headers: Content-Type\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        return
    t0 = time.ticks_ms()
    hdr_end = req.find(b'\r\n\r\n')
    recvd = len(req) - (hdr_end + 4) if hdr_end != -1 else 0
    clen = 0
    for hline in req.decode('utf-8', 'ignore').split('\r\n'):
        if hline.lower().startswith('content-length:'):
            try:
                clen = int(hline.split(':', 1)[1].strip())
            except Exception:
                pass
            break
    while recvd < clen:
        part = cl.recv(1024)
        if not part:
            break
        recvd += len(part)
    send_json(cl, {"received_bytes": recvd, "elapsed_ms": time.ticks_diff(time.ticks_ms(), t0)})
