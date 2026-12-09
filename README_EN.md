[简体中文](README.md) | English

# TimeFlow Dashboard · A cross-device activity companion

## 🤖 AI-assisted setup with a single prompt

Replace the placeholder with this repository's URL and send the prompt to Claude Code, Cursor, Antigravity, Codex, OpenClaw, or another AI assistant. An assistant with local terminal access can run the checks for you. A chat-only assistant can walk you through them.

```text
Help me set up TimeFlow Dashboard on this machine. Repository URL: <repository URL>
Read ai-integration/SKILL.md and SETUP_CN.md first.
Follow Workflow A to check my OS, Python, ActivityWatch, and local sync folders.
Show me any proposed config.json changes and get my approval before writing them.
Start the service and verify /health, /data, and the dashboard.
Then use Workflow B to set up a weekly review based on the redacted dashboard summary.
```

[Agent Skill](ai-integration/SKILL.md) · [Three-step setup guide in Chinese](SETUP_CN.md)

## Four core features

TimeFlow Dashboard is an **unofficial local companion to ActivityWatch** that brings desktop and Android activity together in a single timeline.

1. **Zero third-party runtime dependencies, fully local processing.** The dashboard uses the Python 3.9+ standard library and a single HTML file. No pip install or upload is required. Install ActivityWatch separately for live capture and use `aw-sync` for Android imports. Optional cloud sync and sharing with an external AI service can transfer data off your device.
2. **Deduplicated time across devices.** Overlapping activity on your computer and phones counts once. Website time is aligned with the corresponding foreground browser activity.
3. **Attention metrics for changing habits.** Track phone pickups, the share of checks under one minute, the five phone apps most often associated with interruptions during desktop use, and daytime breaks with no recorded screen activity.
4. **Export a minimalist green 3:4 report or copy an AI-ready summary.** Download a PNG with an option to hide app names, or copy a redacted summary for a review that takes context into account. Preview the content before sharing.

## Try it without installing anything

Once GitHub Pages is enabled, the site homepage redirects to `dashboard.html?demo=1`. You can also download [dashboard.html](dashboard.html), open it in a browser, and append `?demo=1` to its address for 30 days of built-in sample data. The demo needs no backend, ActivityWatch installation, or account. [Static entry page](index.html)

## Quick start in 30 seconds

Install and launch ActivityWatch, then check that you have Python 3.9 or newer. Replace `<repository URL>` with this repository's clone URL. On Windows you can use `py -3` in place of `python3`.

```sh
git clone "<repository URL>" timeflow-dashboard
cd timeflow-dashboard
python3 start.py
# Keep the server running and run this from the same folder in another terminal.
python3 check_status.py
```

Open `http://127.0.0.1:8765/`. You can start with desktop data and add Android sync later. [Three-step setup guide in Chinese](SETUP_CN.md)

### Configuration

Defaults come from [config.example.json](config.example.json). To override them, create a `config.json` in the repository root containing only the fields you want to change. Git ignores this file.

| Field | Default and purpose |
| --- | --- |
| `aw_url` | `http://127.0.0.1:5600`, the local ActivityWatch address. |
| `host` | `127.0.0.1`, the dashboard bind address. Keep the loopback address for local-only access. |
| `port` | `8765`, the dashboard port. |
| `days_window` | `32`, the number of days to look back from today's local midnight. Today's records are included too. |
| `sync_dirs` | `[]`, automatically discovers `~/ActivityWatchSync*`. Supply a nonempty list to use specific local folders. |
| `aw_sync_bin` | Empty string, automatically locates `aw-sync`. You can also supply the path to the executable. |
| `device_aliases` | `{}`, maps device identifiers to display names. Use `desktop` for the computer or the suffix after `-synced-from-` in an imported bucket name for a phone. |
| `open_browser` | `true`, opens the dashboard in your browser on startup. |

`start.py` accepts `--config`, `--host`, `--port`, `--no-browser`, and `--check-only`. The last flag checks only the ActivityWatch API. `check_status.py` accepts `--config` and reports the local time zone, data buckets, sync folders, `aw-sync`, and dashboard endpoints. If you temporarily override the port with `--port`, set the same `TIMEFLOW_PORT` for the status check.

## Supported platforms

The dashboard focuses on **macOS / Windows / Linux** desktops and **Android** phones. Native automatic collection of detailed iPhone screen activity is currently unsupported. Apple's `DeviceActivity` report extension runs in a sandbox that prevents it from exporting sensitive activity data. [Apple DeviceActivityReport documentation](https://developer.apple.com/documentation/deviceactivity/deviceactivityreport)

## License and acknowledgments

TimeFlow Dashboard is an unofficial local companion to ActivityWatch. This repository contains only original TimeFlow code and documentation under the MIT License. It does not bundle or distribute third-party installers. [MIT License](LICENSE)

Thanks to ActivityWatch (MPL-2.0) for local activity capture and its data API, and to Syncthing-Fork (MPL-2.0) for Android file sync. [ActivityWatch](https://github.com/ActivityWatch/activitywatch) · [Syncthing-Fork](https://github.com/researchxxl/syncthing-android)
