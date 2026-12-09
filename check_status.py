"""Inspect the local timezone, ActivityWatch buckets, and sync readiness."""

import argparse
from datetime import datetime

from config_loader import find_aw_sync, load_config
from dashboard import buckets_url, dashboard_url, discover_buckets, request_json
from sync_phones import database_files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
    except (OSError, ValueError, TypeError) as error:
        parser.error(str(error))
    print("本机时间与时区", datetime.now().astimezone().isoformat(timespec="seconds"), config["timezone_name"])
    try:
        buckets = request_json(buckets_url(config))
        devices, assignments = discover_buckets(buckets, config["device_aliases"])
        labels = {device["id"]: device["label"] for device in devices}
        windows = {key: labels[group] for key, group in assignments.items() if group in labels}
        print(f"ActivityWatch 已连接，发现 {len(windows)} 个前台应用桶。")
        for key, label in windows.items():
            print(" ", label, key, buckets[key].get("last_updated") or "无记录")
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print(f"ActivityWatch 当前不可达（{error}）。")
    if not config["sync_dirs"]:
        print("尚未发现同步目录。")
    for folder in config["sync_dirs"]:
        files = database_files(folder)
        print(f"同步目录 {folder}，发现 {len(files)} 个数据库。")
        for file in files:
            print(" ", file)
    print("aw-sync", find_aw_sync(config["aw_sync_bin"]) or "未找到")
    base = dashboard_url(config["host"], config["port"])
    for endpoint in ("/health", "/data"):
        try:
            data = request_json(base + endpoint)
        except (OSError, ValueError) as error:
            print(f"看板 {endpoint} 不可用（{error}）。")
        else:
            print(f"看板 {endpoint} 正常", data.get("now", data.get("status", "")))


if __name__ == "__main__":
    main()
