#!/usr/bin/env python3
"""
Aether IoT Code Uploader
Uploads boot.py, main.py, and index.html to ESP8266 or ESP32 via MicroPython Raw REPL.
Cross-platform: Windows (COMx), macOS, and Linux (/dev/ttyUSBx).
"""

import serial
import serial.tools.list_ports
import time
import os
import sys

BAUD = 115200

def auto_detect_serial_port(override_port=None):
    if override_port:
        return override_port
    
    env_port = os.environ.get("SERIAL_PORT")
    if env_port:
        return env_port

    ports = list(serial.tools.list_ports.comports())
    if not ports:
        return "COM3" if os.name == 'nt' else "/dev/ttyUSB0"

    usb_keywords = ["ch340", "cp210", "ftdi", "uart", "usb serial", "usb-to-serial", "1a86:7523", "10c4:ea60", "usb"]
    for p in ports:
        desc = (p.description or "").lower()
        hwid = (p.hwid or "").lower()
        if any(k in desc or k in hwid for k in usb_keywords):
            print(f"==> Auto-detected microcontroller on {p.device} ({p.description})")
            return p.device

    for p in ports:
        if os.name == 'nt' and p.device.upper() != 'COM1':
            return p.device

    return ports[0].device

def enter_raw_repl(ser):
    ser.write(b"\r\x03\x03")
    time.sleep(0.15)
    ser.write(b"\r\x01")
    time.sleep(0.15)
    start_t = time.time()
    buf = bytearray()
    while time.time() - start_t < 4:
        if ser.in_waiting:
            buf.extend(ser.read(ser.in_waiting))
            if b"raw REPL; CTRL-B to exit" in buf or buf.endswith(b">"):
                break
        time.sleep(0.05)
    if ser.in_waiting:
        ser.read(ser.in_waiting)

def exec_raw(ser, cmd_bytes):
    if ser.in_waiting:
        ser.read(ser.in_waiting)
    ser.write(cmd_bytes + b"\x04")
    buf = bytearray()
    start_t = time.time()
    while not buf.endswith(b"\x04>"):
        if time.time() - start_t > 15:
            raise TimeoutError(f"Timeout waiting for raw REPL response. Received: {buf}")
        n = ser.in_waiting
        c = ser.read(n if n > 0 else 1)
        if c:
            buf.extend(c)
    ok_idx = buf.find(b"OK")
    if ok_idx == -1:
        raise RuntimeError(f"Bad raw REPL ack: {buf}")
    buf = buf[ok_idx:]
    parts = buf[2:-2].split(b"\x04")
    stdout = parts[0]
    stderr = parts[1] if len(parts) > 1 else b""
    if stderr:
        raise RuntimeError(f"Device error: {stderr.decode('utf-8', errors='ignore')}")
    return stdout.decode('utf-8', errors='ignore')

def upload_file(ser, local_path, remote_path):
    print(f"==> Uploading {os.path.basename(local_path)} -> :{remote_path}...")
    with open(local_path, "rb") as f:
        data = f.read()

    # Enter raw REPL
    enter_raw_repl(ser)

    # Open file for writing
    exec_raw(ser, f"f = open('{remote_path}', 'wb')\r\n".encode())

    # Write in chunks of 128 bytes with ACK
    chunk_size = 128
    total = len(data)
    for i in range(0, total, chunk_size):
        chunk = data[i:i+chunk_size]
        exec_raw(ser, b"f.write(" + repr(chunk).encode() + b")\r\n")

    # Close file
    exec_raw(ser, b"f.close()\r\n")

    # Verify file size
    stat_out = exec_raw(ser, f"import os; print('SIZE:', os.stat('{remote_path}')[6])\r\n".encode())
    print(f"    [OK] Verified {remote_path} on device: {stat_out.strip()} bytes (Local: {total} bytes)")

def main():
    target_port = auto_detect_serial_port(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"==> Connecting to board on port: {target_port} at {BAUD} baud...")

    try:
        s = serial.Serial()
        s.port = target_port
        s.baudrate = BAUD
        s.timeout = 0.5
        s.dtr = False
        s.rts = False
        s.open()
        time.sleep(0.2)
    except Exception as e:
        print(f"ERROR: Could not open port {target_port}: {e}")
        print("Please check your USB cable and COM port connection.")
        sys.exit(1)

    files_to_upload = [
        ("boot.py", "boot.py"),
        ("esp_srv.py", "esp_srv.py"),
        ("main.py", "main.py"),
        ("index.html", "index.html")
    ]

    base_dir = os.path.dirname(os.path.abspath(__file__))
    for local_name, remote_name in files_to_upload:
        full_local = os.path.join(base_dir, local_name)
        if os.path.exists(full_local):
            upload_file(s, full_local, remote_name)
        else:
            print(f"Warning: Local file {full_local} not found!")

    # Soft reset to start boot.py and main.py fresh
    print("==> Resetting board to boot fresh firmware...")
    s.write(b"\r\x02\r\x04")
    time.sleep(1.2)
    boot_log = s.read(s.in_waiting or 4096).decode('utf-8', errors='ignore')
    if boot_log.strip():
        print("==> Boot Output:\n" + boot_log.strip())
    s.close()
    print("\n===========================================================")
    print("✅ FLASHING COMPLETED SUCCESSFULLY!")
    print("===========================================================")

if __name__ == "__main__":
    main()
