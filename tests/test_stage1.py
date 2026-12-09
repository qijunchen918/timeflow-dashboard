import http.client
import io
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

import config_loader
import dashboard
import sync_phones

ROOT = Path(__file__).resolve().parents[1]


def test_config(**overrides):
    return {**json.loads((ROOT / "config.example.json").read_text(encoding="utf-8")), **overrides}


class ConfigurationTests(unittest.TestCase):
    def test_file_environment_and_discovery(self):
        with TemporaryDirectory(dir=ROOT / "tests") as temporary:
            home = Path(temporary)
            first, second = (home / f"ActivityWatchSync-{label}" for label in ("a", "b"))
            first.mkdir()
            second.mkdir()
            (home / "ActivityWatchSync-file").touch()
            custom = home / "test.json"
            custom.write_text('{"port": 8123, "host": "localhost", "days_window": 14}', encoding="utf-8")
            with patch.dict(os.environ, {"TIMEFLOW_PORT": "8124"}, clear=True):
                with patch.object(Path, "home", return_value=home):
                    config = config_loader.load_config(custom)
                self.assertEqual(config["sync_dirs"], (first, second))
                self.assertEqual(config["port"], 8124)
                self.assertEqual(config["host"], "localhost")
                self.assertEqual(config["days_window"], 14)
                self.assertEqual(config["timezone_offset_seconds"], int(datetime.now().astimezone().utcoffset().total_seconds()))
                os.environ["TIMEFLOW_SYNC_DIRS"] = os.pathsep.join(map(str, (second, second)))
                self.assertEqual(config_loader.load_config(custom)["sync_dirs"], (second,))


class CollectionTests(unittest.TestCase):
    def collect(self, specification, **config):
        buckets = {key: {"type": kind} for key, (kind, _) in specification.items()}
        stamp = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")

        def upstream(url):
            path = urlsplit(url).path.removeprefix("/api/0/buckets/")
            if not path:
                return buckets
            bucket = unquote(path.removesuffix("/events"))
            _, data = specification[bucket]
            return [{"timestamp": stamp, "duration": 60, "data": data}]

        with patch("dashboard.request_json", side_effect=upstream):
            return dashboard.collect(test_config(**config))

    def test_dynamic_devices_and_aliases(self):
        data = self.collect({
            "window-local": ("currentwindow", {"app": "Editor"}),
            "window-synced-from-pixel_9": ("currentwindow", {"app": "Maps"}),
            "second-window-synced-from-pixel_9": ("currentwindow", {"app": "Camera"}),
            "window-synced-from-xiaomi-15": ("currentwindow", {"app": "Notes"}),
            "window-synced-from-galaxy-s24": ("currentwindow", {"app": "Music"}),
        }, device_aliases={"desktop": "Workstation", "pixel_9": "Travel phone", "xiaomi_15": "Other phone"})
        devices = {device["id"]: device for device in data["meta"]["devices"]}
        self.assertEqual(set(devices), {"desktop", "pixel_9", "xiaomi_15", "galaxy_s24"})
        self.assertEqual(devices["desktop"]["label"], "Workstation")
        self.assertEqual(devices["pixel_9"]["label"], "Travel phone")
        self.assertEqual(devices["xiaomi_15"]["label"], "Other phone")
        self.assertEqual(devices["galaxy_s24"]["label"], "Galaxy S24")
        self.assertEqual(devices["galaxy_s24"]["kind"], "mobile")
        self.assertEqual(len({device["color"] for device in devices.values()}), len(devices))
        self.assertEqual({row[2] for row in data["groups"]["pixel_9"]}, {"Maps", "Camera"})

    def test_desktop_only_without_afk_keeps_activity(self):
        data = self.collect({"window-local": ("currentwindow", {"app": "Editor"})})
        self.assertEqual([d["id"] for d in data["meta"]["devices"]], ["desktop"])
        self.assertEqual(data["groups"]["afk"], [])
        self.assertEqual(data["groups"]["desktop"][0][2], "Editor")

    def test_mobile_only_with_reserved_id(self):
        data = self.collect({"window-synced-from-all": ("currentwindow", {"app": "Maps"})})
        self.assertEqual([d["id"] for d in data["meta"]["devices"]], ["all_2"])
        self.assertNotIn("desktop", data["groups"])

    def test_multiple_browsers_and_local_afk(self):
        browsers = ("chrome", "firefox", "edge", "brave", "safari")
        specification = {f"aw-watcher-web-{name}": ("web.tab.current", {"url": f"https://{name}.example/path"})
                         for name in browsers}
        specification.update({
            "afk-local": ("afkstatus", {"status": "not-afk"}),
            "afk-synced-from-pixel_9": ("afkstatus", {"status": "afk"}),
            "web-synced-from-pixel_9": ("web.tab.current", {"url": "https://ignored.example/"}),
        })
        groups = self.collect(specification)["groups"]
        self.assertEqual({row[2] for row in groups["web"]}, {f"{browser}.example" for browser in browsers})
        self.assertEqual([row[2] for row in groups["afk"]], ["not-afk"])


class SyncTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=ROOT / "tests")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.checkpoint = self.directory / "cache" / "received-files.json"

    def test_no_directories_or_databases(self):
        with patch("sync_phones.find_aw_sync") as locate:
            for dirs in ([], [self.directory]):
                self.assertEqual(sync_phones.sync_phones({"sync_dirs": dirs}, self.checkpoint), 0)
            locate.assert_not_called()
        self.assertFalse(self.checkpoint.exists())

    def test_changed_files_pull_and_unchanged_files_skip(self):
        first, second = self.directory / "first", self.directory / "second"
        preferred, alternative = first / "peer/session/test.db", second / "peer/received.db"
        for db in (preferred, alternative):
            db.parent.mkdir(parents=True)
            db.write_bytes(b"database")
        (first / "root.db").write_bytes(b"database")
        self.assertEqual(sync_phones.database_files(first), [preferred, first / "root.db"])
        config = {"sync_dirs": [first, second]}
        binary = "aw-sync"
        proxies = {"HTTP_PROXY": "test", "https_proxy": "test", "All_Proxy": "test", "no_proxy": "test"}
        with patch.dict(os.environ, proxies), patch("sync_phones.find_aw_sync", return_value=binary):
            with patch("sync_phones.subprocess.run", return_value=SimpleNamespace(returncode=0)) as run:
                self.assertEqual(sync_phones.sync_phones(config, self.checkpoint), 0)
                self.assertEqual([call.args[0] for call in run.call_args_list],
                                 [[binary, "--sync-dir", str(folder), "sync", "--mode", "pull"]
                                  for folder in (first, second)])
                env = run.call_args.kwargs["env"]
                self.assertEqual(env["NO_PROXY"], "127.0.0.1,localhost")
                self.assertTrue(proxies.keys().isdisjoint(env))
                self.assertIn(str(preferred), json.loads(self.checkpoint.read_text(encoding="utf-8")))
                run.reset_mock()
                self.assertEqual(sync_phones.sync_phones(config, self.checkpoint), 0)
                run.assert_not_called()
                alternative.write_bytes(b"changed database")
                self.assertEqual(sync_phones.sync_phones(config, self.checkpoint), 0)
                self.assertEqual(run.call_count, 2)

    def test_failure_leaves_checkpoint_available_for_retry(self):
        (self.directory / "received.db").write_bytes(b"database")
        config = {"sync_dirs": [self.directory]}
        with self.assertLogs("sync_phones", level="WARNING"):
            with patch("sync_phones.find_aw_sync", return_value=None):
                self.assertNotEqual(sync_phones.sync_phones(config, self.checkpoint), 0)
            with patch("sync_phones.find_aw_sync", return_value="aw-sync"):
                with patch("sync_phones.subprocess.run", return_value=SimpleNamespace(returncode=2)):
                    self.assertNotEqual(sync_phones.sync_phones(config, self.checkpoint), 0)
        self.assertFalse(self.checkpoint.exists())


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.server = SimpleNamespace(config=test_config(), snapshot=None, refresh_lock=Lock())

    def request(self, method, path):
        # Exercise HTTP parsing, dispatch and response serialization without binding a port.
        incoming = io.BytesIO(f"{method} {path} HTTP/1.0\r\nHost: localhost\r\n\r\n".encode())
        outgoing = io.BytesIO()
        transport = SimpleNamespace(makefile=lambda *args: incoming, sendall=outgoing.write)
        dashboard.DashboardHandler(transport, ("127.0.0.1", 0), self.server)
        wire = outgoing.getvalue()
        response = http.client.HTTPResponse(SimpleNamespace(makefile=lambda *args: io.BytesIO(wire)))
        response.begin()
        return response.status, response.getheader("Content-Type"), response.read()

    def test_all_routes_and_refresh_snapshot(self):
        data = {"now": "2026-01-01T00:00:00+00:00", "meta": {"devices": []}, "groups": {}}
        status, kind, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", kind)
        self.assertEqual(body, dashboard.PAGE.read_bytes())
        status, kind, body = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"status": "ok"})
        self.assertEqual(self.request("GET", "/snapshot")[0], 204)
        with patch("dashboard.collect", return_value=data), patch("dashboard.sync_phones", return_value=0) as sync:
            self.assertEqual(json.loads(self.request("GET", "/data")[2]), data)
            sync.assert_not_called()
            self.assertEqual(self.request("GET", "/snapshot")[0], 204)
            status, _, body = self.request("POST", "/refresh")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), data)
            self.assertEqual(self.request("GET", "/snapshot"), (status, "application/json; charset=utf-8", body))
            sync.assert_called_once_with(self.server.config)
        self.assertEqual(self.request("GET", "/missing")[0], 404)

    def test_unavailable_data_and_failed_sync_status(self):
        with patch("dashboard.collect", side_effect=OSError("offline")):
            self.assertEqual(self.request("GET", "/data")[0], 503)
            self.assertEqual(self.request("GET", "/health")[0], 200)
        with patch("dashboard.collect", return_value={}), patch("dashboard.sync_phones", return_value=1):
            status, _, body = self.request("POST", "/refresh")
            self.assertEqual(status, 200)
            self.assertTrue(json.loads(body)["phone_import_failed"])


class RedactionTests(unittest.TestCase):
    def test_repository_files_are_sanitized(self):
        fragments = [
            ("qj", "un"), ("ace_", "5_pro"), ("ace_", "2_pro"), ("Ace ", "5 Pro"),
            ("Ace ", "2 Pro"), ("ActivityWatchSync-", "Ace2Pro"), ("/Us", "ers/"),
        ]
        forbidden = ["".join(parts).lower().encode() for parts in fragments]
        generated = {".git", "__pycache__", ".pytest_cache", ".venv"}
        for folder, directories, names in os.walk(ROOT):
            directories[:] = sorted(set(directories) - generated)
            for name in sorted(names):
                path = Path(folder) / name
                if path.suffix == ".pyc" or name == ".DS_Store":
                    continue
                relative = path.relative_to(ROOT)
                with self.subTest(file=relative):
                    contents = str(relative).lower().encode() + b"\n" + path.read_bytes().lower()
                    self.assertFalse(any(token in contents for token in forbidden), "Found a private identifier")
