"""Serve the dashboard and collect ActivityWatch events without a system proxy."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import ProxyHandler, build_opener

from config_loader import load_config, local_timezone
from sync_phones import sync_phones

PAGE = Path(__file__).with_name("dashboard.html")
SYNC_MARKER = "-synced-from-"
MOBILE_COLORS = ("#5865b3", "#ba622c", "#348c91", "#906098", "#946f22", "#4378a0")


def request_json(url):
    with build_opener(ProxyHandler({})).open(url, timeout=8) as response:
        return json.load(response)


def buckets_url(config):
    return config["aw_url"].rstrip("/") + "/api/0/buckets/"


def discover_buckets(buckets, aliases):
    devices, assignments = [], {}
    mobile_ids = {}
    used_ids = {"desktop", "afk", "web", "all"}
    for key, bucket in sorted(buckets.items()):
        kind = bucket.get("type")
        _, marker, suffix = key.partition(SYNC_MARKER)
        if kind == "currentwindow":
            if not marker:
                assignments[key] = "desktop"
                continue
            if suffix not in mobile_ids:
                base = re.sub(r"[^a-z0-9]+", "_", suffix.lower()).strip("_") or "device"
                device_id = base
                index = 2
                while device_id in used_ids:
                    device_id = f"{base}_{index}"
                    index += 1
                used_ids.add(device_id)
                mobile_ids[suffix] = device_id
                label = re.sub(r"[_-]+", " ", suffix).strip() or "Mobile device"
                if label.islower():
                    label = label.title()
                devices.append({
                    "id": device_id,
                    "label": aliases.get(suffix) or aliases.get(device_id) or label,
                    "kind": "mobile",
                    "color": MOBILE_COLORS[len(devices) % len(MOBILE_COLORS)],
                })
            assignments[key] = mobile_ids[suffix]
        elif not marker and kind in {"afkstatus", "web.tab.current"}:
            assignments[key] = "afk" if kind == "afkstatus" else "web"

    if "desktop" in assignments.values():
        devices.insert(0, {
            "id": "desktop", "label": aliases.get("desktop") or "Desktop",
            "kind": "desktop", "color": "#147458",
        })
    return devices, assignments


def event_rows(events, group, start, now):
    for event in events:
        data = event["data"]
        if group == "web":
            try:
                url = urlsplit(data.get("url") or "")
                name = url.hostname if url.scheme in {"http", "https"} else None
            except ValueError:
                continue
        else:
            name = data.get("status" if group == "afk" else "app")
        if not isinstance(name, str) or not name.strip() or event["duration"] <= 0:
            continue
        timestamp = event["timestamp"]
        if timestamp.endswith("Z"):
            timestamp = timestamp[:-1] + "+00:00"
        stamp = datetime.fromisoformat(timestamp).timestamp()
        left, right = max(stamp, start), min(stamp + event["duration"], now)
        if right > left:
            yield [left, right, name]


def collect(config=None):
    config = load_config() if config is None else config
    now = datetime.now().astimezone()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=config["days_window"])
    base = buckets_url(config)
    params = urlencode({"start": start.isoformat(), "end": now.isoformat(), "limit": -1})
    devices, assignments = discover_buckets(request_json(base), config.get("device_aliases", {}))
    groups = {device["id"]: [] for device in devices}
    groups.update(afk=[], web=[])

    def read_bucket(item):
        key, group = item
        events = request_json(base + quote(key, safe="") + "/events?" + params)
        return group, list(event_rows(events, group, start.timestamp(), now.timestamp()))

    with ThreadPoolExecutor(max_workers=6) as workers:
        for group, rows in workers.map(read_bucket, assignments.items()):
            groups[group].extend(rows)
    for rows in groups.values():
        rows.sort()
    return {"now": now.isoformat(), "meta": {**local_timezone(now), "devices": devices}, "groups": groups}


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send_body(200, "text/html", PAGE.read_bytes())
        elif path == "/health":
            self.send_body(200, "application/json", b'{"status": "ok"}')
        elif path == "/data":
            self.send_data()
        elif path == "/snapshot":
            snapshot = self.server.snapshot
            self.send_body(204 if snapshot is None else 200, "application/json", snapshot or b"")
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/refresh":
            self.send_error(404)
            return
        with self.server.refresh_lock:
            failed = sync_phones(self.server.config) != 0
            self.send_data(import_failed=failed, cache_snapshot=True)

    def send_data(self, import_failed=False, cache_snapshot=False):
        try:
            data = collect(self.server.config)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            self.log_error("ActivityWatch data unavailable: %s", error)
            self.send_body(503, "application/json", b'{"error":"ActivityWatch data unavailable"}')
            return
        if import_failed:
            data["phone_import_failed"] = True
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if cache_snapshot:
            self.server.snapshot = body
        self.send_body(200, "application/json", body)

    def send_body(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if body:
            self.wfile.write(body)


def dashboard_url(host, port):
    if host in ("", "0.0.0.0"):
        host = "127.0.0.1"
    elif host == "::":
        host = "::1"
    if ":" in host:
        host = f"[{host}]"
    return f"http://{host}:{port}"


def create_server(config):
    import socket

    class DashboardServer(ThreadingHTTPServer):
        address_family = socket.AF_INET6 if ":" in config["host"] else socket.AF_INET

    server = DashboardServer((config["host"], config["port"]), DashboardHandler)
    server.config = config
    server.snapshot = None
    server.refresh_lock = Lock()
    return server


def run_server(config, *, on_ready=None):
    try:
        with create_server(config) as server:
            url = dashboard_url(config["host"], server.server_port)
            print(f"TimeFlow Dashboard · {url}", flush=True)
            if on_ready:
                on_ready(url)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nTimeFlow Dashboard 已停止。", flush=True)


if __name__ == "__main__":
    run_server(load_config())
