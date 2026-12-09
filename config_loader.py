"""Resolve configuration, local timezone, and optional sync tools."""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV_FIELDS = {
    "TIMEFLOW_AW_URL": "aw_url",
    "TIMEFLOW_HOST": "host",
    "TIMEFLOW_PORT": "port",
    "TIMEFLOW_SYNC_DIRS": "sync_dirs",
    "TIMEFLOW_AW_SYNC_BIN": "aw_sync_bin",
}


def discover_sync_dirs(configured):
    candidates = configured or sorted(Path.home().glob("ActivityWatchSync*"))
    return tuple(sorted({
        path for value in candidates
        if (path := Path(value).expanduser().resolve()).is_dir()
    }))


def find_aw_sync(configured=""):
    if configured:
        return shutil.which(str(Path(configured).expanduser()))
    on_path = shutil.which("aw-sync")
    if on_path:
        return on_path
    home = Path.home()
    candidates = [
        Path("/Applications/ActivityWatch.app/Contents/Resources/aw-sync"),
        home / "Applications/ActivityWatch.app/Contents/Resources/aw-sync",
        Path("/opt/activitywatch/aw-sync"),
        Path("/opt/ActivityWatch/aw-sync"),
        Path("/usr/local/bin/aw-sync"),
        Path("/usr/bin/aw-sync"),
        home / ".local/bin/aw-sync",
        home / ".local/opt/activitywatch/aw-sync",
    ]
    for variable in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(variable):
            base = Path(os.environ[variable])
            candidates.extend((base / "ActivityWatch/aw-sync.exe",
                               base / "Programs/ActivityWatch/aw-sync.exe"))
    return next((binary for path in candidates if (binary := shutil.which(str(path)))), None)


def local_timezone(now):
    offset = int(now.utcoffset().total_seconds())
    hours, minutes = divmod(abs(offset) // 60, 60)
    utc = f"UTC{'+' if offset >= 0 else '-'}{hours:02d}:{minutes:02d}"
    name = now.tzname()
    return {
        "timezone_offset_seconds": offset,
        "timezone_name": f"{name} ({utc})" if name and name not in (utc, "UTC") else utc,
    }


def load_config(path=None):
    config = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    try:
        custom = json.loads(Path(path or ROOT / "config.json").expanduser().read_text(encoding="utf-8"))
    except FileNotFoundError:
        if path is not None:
            raise
    else:
        if not isinstance(custom, dict):
            raise ValueError("Configuration must be a JSON object")
        config.update(custom)
    for variable, field in ENV_FIELDS.items():
        if variable in os.environ:
            config[field] = os.environ[variable]
    directories = config["sync_dirs"]
    if isinstance(directories, str):
        directories = [part for part in directories.split(os.pathsep) if part]
    config["sync_dirs"] = discover_sync_dirs(directories)
    config["port"] = int(config["port"])
    config["days_window"] = int(config["days_window"])
    if not 0 <= config["port"] <= 65535 or config["days_window"] < 1:
        raise ValueError("Expected port in 0–65535 and days_window greater than zero")
    now = datetime.now().astimezone()
    config["timezone"] = now.tzinfo
    config.update(local_timezone(now))
    return config
