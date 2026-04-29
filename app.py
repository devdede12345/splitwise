import os
import sys
import socket
import subprocess
import threading
import time
import webbrowser
from collections import deque
from datetime import datetime

import psutil
from flask import Flask, jsonify, render_template

try:
    import win32api
except ImportError:
    win32api = None

try:
    import webview
except ImportError:
    webview = None


def resource_path(*parts):
    """Return absolute path to a bundled resource (works both dev and PyInstaller)."""
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, *parts)


app = Flask(
    __name__,
    template_folder=resource_path("templates"),
    static_folder=resource_path("static"),
)

HOST = "127.0.0.1"
PORT = 8765

CREATE_NO_WINDOW = 0x08000000

STARTED_AT = time.time()
_wifi_cache = {"name": "Unknown", "ts": 0}
WIFI_CACHE_SEC = 30
_bat_prev = {"percent": None, "ts": None}
LAST_NET = psutil.net_io_counters()
LAST_NET_TIME = time.time()
HISTORY_SIZE = 60
HISTORY = {
    "cpu": deque([0] * HISTORY_SIZE, maxlen=HISTORY_SIZE),
    "memory": deque([0] * HISTORY_SIZE, maxlen=HISTORY_SIZE),
    "disk": deque([0] * HISTORY_SIZE, maxlen=HISTORY_SIZE),
    "networkDown": deque([0] * HISTORY_SIZE, maxlen=HISTORY_SIZE),
    "networkUp": deque([0] * HISTORY_SIZE, maxlen=HISTORY_SIZE),
}


def bytes_to_gb(value):
    return round(value / (1024 ** 3), 1)


def bytes_to_mb(value):
    return round(value / (1024 ** 2), 1)


def format_duration(seconds):
    if seconds is None or seconds < 0:
        return "Unknown"
    minutes = int(seconds // 60)
    hours = minutes // 60
    minutes = minutes % 60
    if hours:
        return f"{hours}h{minutes:02d}m"
    return f"{minutes}m"


def _estimate_battery_watts():
    """Estimate discharge power from battery % drop over time."""
    battery = psutil.sensors_battery()
    if not battery:
        return None, battery

    now = time.time()
    pct = battery.percent
    watts = None

    if (
        _bat_prev["percent"] is not None
        and _bat_prev["ts"] is not None
        and not battery.power_plugged
    ):
        dt = now - _bat_prev["ts"]
        dp = _bat_prev["percent"] - pct
        if dt > 0 and dp > 0:
            try:
                mem = psutil.virtual_memory()
                total_gb = mem.total / (1024 ** 3)
                if total_gb > 24:
                    wh_capacity = 99.6
                elif total_gb > 12:
                    wh_capacity = 72.0
                else:
                    wh_capacity = 52.0
            except Exception:
                wh_capacity = 60.0
            energy_used_wh = (dp / 100.0) * wh_capacity
            watts = round(energy_used_wh / (dt / 3600.0), 1)

    _bat_prev["percent"] = pct
    _bat_prev["ts"] = now
    return watts, battery


def get_battery():
    watts, battery = _estimate_battery_watts()
    if not battery:
        return {
            "available": False,
            "percent": None,
            "plugged": None,
            "secsLeft": None,
            "eta": "Unavailable",
            "status": "No battery",
            "powerWatts": None,
        }

    if battery.power_plugged:
        status = "Charging / Plugged"
    else:
        status = "Discharging"

    return {
        "available": True,
        "percent": round(battery.percent),
        "plugged": battery.power_plugged,
        "secsLeft": battery.secsleft if battery.secsleft > 0 else None,
        "eta": format_duration(battery.secsleft if battery.secsleft > 0 else None),
        "status": status,
        "powerWatts": watts,
    }


def get_temperatures():
    temps = {}
    try:
        sensor_data = psutil.sensors_temperatures(fahrenheit=False)
    except (AttributeError, OSError):
        sensor_data = {}

    for name, entries in sensor_data.items():
        if entries:
            current = entries[0].current
            if current is not None:
                temps[name] = round(current, 1)
    return temps


def get_fans():
    try:
        fans = psutil.sensors_fans()
    except (AttributeError, OSError):
        fans = {}

    values = []
    for entries in fans.values():
        for entry in entries:
            if entry.current is not None:
                values.append(entry.current)
    return values


def get_primary_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def get_wifi_name():
    now = time.time()
    if now - _wifi_cache["ts"] < WIFI_CACHE_SEC:
        return _wifi_cache["name"]

    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        output = subprocess.check_output(
            ["netsh", "wlan", "show", "interfaces"],
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=2,
            startupinfo=si,
            creationflags=CREATE_NO_WINDOW,
        )
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        _wifi_cache["ts"] = now
        return _wifi_cache["name"]

    for line in output.splitlines():
        text = line.strip()
        if text.startswith("SSID") and "BSSID" not in text and ":" in text:
            _wifi_cache["name"] = text.split(":", 1)[1].strip() or "Unknown"
            break

    _wifi_cache["ts"] = now
    return _wifi_cache["name"]


def get_display_info():
    if win32api is None:
        return {"resolution": "Unknown", "refreshRate": "Unknown"}

    try:
        settings = win32api.EnumDisplaySettings(None, -1)
        return {
            "resolution": f"{settings.PelsWidth}x{settings.PelsHeight}",
            "refreshRate": f"{settings.DisplayFrequency}Hz",
        }
    except Exception:
        return {"resolution": "Unknown", "refreshRate": "Unknown"}


def get_metrics():
    global LAST_NET, LAST_NET_TIME

    cpu = psutil.cpu_percent(interval=0.2)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")
    net_now = psutil.net_io_counters()
    now = time.time()
    elapsed = max(now - LAST_NET_TIME, 0.001)
    down_per_sec = (net_now.bytes_recv - LAST_NET.bytes_recv) / elapsed
    up_per_sec = (net_now.bytes_sent - LAST_NET.bytes_sent) / elapsed
    LAST_NET = net_now
    LAST_NET_TIME = now

    down_mbps = bytes_to_mb(down_per_sec)
    up_mbps = bytes_to_mb(up_per_sec)

    HISTORY["cpu"].append(round(cpu, 1))
    HISTORY["memory"].append(round(memory.percent, 1))
    HISTORY["disk"].append(round(disk.percent, 1))
    HISTORY["networkDown"].append(down_mbps)
    HISTORY["networkUp"].append(up_mbps)

    boot_time = datetime.fromtimestamp(psutil.boot_time())
    uptime_seconds = int(time.time() - psutil.boot_time())
    fans = get_fans()
    temps = get_temperatures()

    return {
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "uptime": format_duration(uptime_seconds),
        "startedFor": format_duration(time.time() - STARTED_AT),
        "cpu": {
            "percent": round(cpu, 1),
            "countLogical": psutil.cpu_count(logical=True),
            "countPhysical": psutil.cpu_count(logical=False),
            "frequencyMHz": round(psutil.cpu_freq().current) if psutil.cpu_freq() else None,
        },
        "memory": {
            "percent": round(memory.percent, 1),
            "usedGb": bytes_to_gb(memory.used),
            "totalGb": bytes_to_gb(memory.total),
            "availableGb": bytes_to_gb(memory.available),
        },
        "disk": {
            "percent": round(disk.percent, 1),
            "usedGb": bytes_to_gb(disk.used),
            "totalGb": bytes_to_gb(disk.total),
            "freeGb": bytes_to_gb(disk.free),
        },
        "network": {
            "wifi": get_wifi_name(),
            "ip": get_primary_ip(),
            "downMbps": down_mbps,
            "upMbps": up_mbps,
            "bytesSentGb": bytes_to_gb(net_now.bytes_sent),
            "bytesRecvGb": bytes_to_gb(net_now.bytes_recv),
        },
        "battery": get_battery(),
        "display": get_display_info(),
        "sensors": {
            "temperatures": temps,
            "fansRpm": fans,
        },
        "system": {
            "hostname": socket.gethostname(),
            "bootTime": boot_time.strftime("%Y-%m-%d %H:%M:%S"),
        },
        "history": {key: list(value) for key, value in HISTORY.items()},
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/metrics")
def metrics():
    return jsonify(get_metrics())


def start_server():
    """Run Flask in a background thread."""
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    psutil.cpu_percent(interval=None)

    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()
    time.sleep(0.6)

    url = f"http://{HOST}:{PORT}"

    if webview is not None:
        webview.create_window(
            "Windows Panel",
            url,
            width=1300,
            height=820,
            min_size=(900, 600),
            background_color="#1f2030",
        )
        webview.start()
    else:
        webbrowser.open(url)
        print(f"Panel running at {url}  (press Ctrl+C to stop)")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
