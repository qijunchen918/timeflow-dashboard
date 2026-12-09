"""Check ActivityWatch and launch the local dashboard."""

import argparse
import webbrowser

from config_loader import load_config
from dashboard import buckets_url, request_json, run_server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config")
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
    except (OSError, ValueError, TypeError) as error:
        parser.error(str(error))
    if args.host is not None:
        config["host"] = args.host
    if args.port is not None:
        if not 0 <= args.port <= 65535:
            parser.error("--port must be in 0–65535")
        config["port"] = args.port
    try:
        buckets = request_json(buckets_url(config))
        print(f"ActivityWatch 已连接，发现 {len(buckets)} 个桶。", flush=True)
        available = True
    except (OSError, ValueError, TypeError) as error:
        print(f"ActivityWatch 当前不可达（{error}）。请启动 ActivityWatch 后刷新看板。", flush=True)
        available = False
    if args.check_only:
        return 0 if available else 1
    try:
        open_browser = config["open_browser"] and not args.no_browser
        run_server(config, on_ready=webbrowser.open if open_browser else None)
    except OSError as error:
        print(f"看板启动失败（{error}）。", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
