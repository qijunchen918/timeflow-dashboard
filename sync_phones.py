"""Pull changed ActivityWatch databases from local sync directories."""

import json
import logging
import os
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile

from config_loader import find_aw_sync, load_config

LOG = logging.getLogger(__name__)


def database_files(folder):
    folder = Path(folder)
    preferred = set(folder.glob("*/*/test.db"))
    others = (set(folder.glob("*.db")) | set(folder.glob("*/*.db"))
              | set(folder.glob("*/*/*.db"))) - preferred
    return [path for path in sorted(preferred) + sorted(others) if path.is_file()]


def checkpoint_path():
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"])
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "timeflow-dashboard/received-files.json"


def write_checkpoint(path, fingerprints):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as pending:
        temporary = Path(pending.name)
        try:
            json.dump(fingerprints, pending)
        except Exception:
            pending.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def sync_phones(config=None, checkpoint=None):
    config = load_config() if config is None else config
    folders = config["sync_dirs"]
    if not folders:
        return 0
    checkpoint = Path(checkpoint) if checkpoint is not None else checkpoint_path()
    try:
        current = {}
        for folder in folders:
            for path in database_files(folder):
                try:
                    info = path.stat()
                except FileNotFoundError:
                    continue
                current[str(path)] = [info.st_ino, info.st_size, info.st_mtime_ns]
        if not current:
            return 0
        try:
            previous = json.loads(checkpoint.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            previous = {}
        if current == previous:
            return 0

        binary = find_aw_sync(config.get("aw_sync_bin", ""))
        if not binary:
            LOG.warning("aw-sync was not found. Install it or set aw_sync_bin in the configuration.")
            return 1
        proxies = {"http_proxy", "https_proxy", "all_proxy", "no_proxy"}
        env = {key: value for key, value in os.environ.items() if key.lower() not in proxies}
        env["NO_PROXY"] = "127.0.0.1,localhost"
        failed = False
        for folder in folders:
            result = subprocess.run(
                [binary, "--sync-dir", str(folder), "sync", "--mode", "pull"],
                env=env, timeout=120,
            )
            if result.returncode:
                LOG.warning("aw-sync pull exited with status %s for %s", result.returncode, folder)
                failed = True
        if failed:
            return 1
        write_checkpoint(checkpoint, current)
        return 0
    except (OSError, subprocess.TimeoutExpired) as error:
        LOG.warning("Phone sync failed: %s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(sync_phones())
