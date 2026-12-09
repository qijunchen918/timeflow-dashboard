简体中文 | [English](README_EN.md)

# TimeFlow Dashboard · 跨端时间流伴侣看板

## 🤖 AI 托管一键配置（把链接发给你的 AI 即可）

复制下面这段话，填入当前仓库地址，发给 Claude Code、Cursor、Antigravity、Codex、OpenClaw 或其他 AI 助手。能访问本机终端的助手可以代跑检查，纯聊天助手可以逐步引导你操作。

```text
请帮我在本机配置 TimeFlow Dashboard。仓库地址：<当前仓库地址>
请先阅读仓库的 ai-integration/SKILL.md 和 SETUP_CN.md。
按工作流 A 探测系统、Python、ActivityWatch 和同步目录，补齐缺失项。
如需生成或修改 config.json，先给我看变更并征求确认，再启动并验证 /health、/data 和看板。
配置完成后，按工作流 B 接好每周复盘入口，优先使用看板复制的脱敏摘要。
```

[Agent Skill](ai-integration/SKILL.md) · [国内三步部署清单](SETUP_CN.md)

## 四个核心功能

TimeFlow Dashboard 是**非官方 ActivityWatch 本地跨端伴侣看板**，把电脑与安卓手机的活动记录汇总成可复盘的时间线。

1. **零第三方运行依赖、100% 本地看板**。纯 Python 3.9+ 标准库加单个 HTML 页面，无需 pip 安装或上传数据。真实采集需另装 ActivityWatch，安卓导入另需 `aw-sync`。选用云同步或外部 AI 分享时，数据会按你的操作离开本机。
2. **跨设备区间并集去重**。电脑和多台手机同时亮屏时，重叠时间只算一次。网站时长与电脑前台浏览器的使用区间对齐。
3. **用于调整习惯的注意力指标**。看摸手机次数、不到 1 分钟的短看占比、用电脑时被手机打断的 App Top 5，以及白天零屏幕恢复空档。
4. **导出 3:4 极简绿战报，复制摘要给 AI**。可下载 PNG 并用隐私开关隐藏应用名称，也可一键复制脱敏摘要做「反一刀切」复盘。分享前预览内容。

## 在线免安装体验

GitHub Pages 启用后，站点首页会跳转到 `dashboard.html?demo=1`。也可下载 [dashboard.html](dashboard.html)，用浏览器打开并在地址末尾追加 `?demo=1`，直接浏览 30 天内置示例数据。演示无需后端、ActivityWatch 或账号。[静态入口页](index.html)

## 快速启动（30 秒命令）

装好并启动 ActivityWatch，确认本机有 Python 3.9 或更新版本。将 `<仓库地址>` 换成当前仓库的克隆地址。在 Windows 上也可用 `py -3` 代替 `python3`。

```sh
git clone "<仓库地址>" timeflow-dashboard
cd timeflow-dashboard
python3 start.py
# 服务保持运行，在另一个终端进入同一目录后执行
python3 check_status.py
```

浏览器打开 `http://127.0.0.1:8765/`。先仅看电脑记录也可以，安卓同步可按部署清单稍后接入。[国内三步部署清单](SETUP_CN.md)

### 配置项

默认直接读取 [config.example.json](config.example.json)。需要覆盖时，在仓库根目录创建 `config.json`，只写要改的字段。该文件已加入 Git 忽略规则。

| 字段 | 默认值与用途 |
| --- | --- |
| `aw_url` | `http://127.0.0.1:5600`，ActivityWatch 本地地址。 |
| `host` | `127.0.0.1`，看板监听地址。保留环回地址可限制访问范围。 |
| `port` | `8765`，看板端口。 |
| `days_window` | `32`，后端从本机当天零点向前读取的天数，包含当天截至当前的记录。 |
| `sync_dirs` | `[]`，自动扫描家目录下的 `~/ActivityWatchSync*`。非空列表指定电脑本地同步目录。 |
| `aw_sync_bin` | 空字符串，自动寻找 `aw-sync`。也可填写其本地可执行文件路径。 |
| `device_aliases` | `{}`，设备标识到显示名的映射。电脑键为 `desktop`。手机键可用导入桶名中 `-synced-from-` 后的设备后缀。 |
| `open_browser` | `true`，启动后自动打开浏览器。 |

`start.py` 支持 `--config`、`--host`、`--port`、`--no-browser`、`--check-only`。其中 `--check-only` 只验证 ActivityWatch API。`check_status.py` 支持 `--config`，可检查本机时区、数据桶、同步目录、`aw-sync` 和看板接口。临时用 `--port` 改端口时，自检进程可用相同端口的 `TIMEFLOW_PORT` 对齐。

## 平台支持边界

电脑端专注 **macOS / Windows / Linux**，手机端专注 **Android**。暂不原生支持 iPhone 自动抓取屏幕使用明细。Apple 的 `DeviceActivity` 报告扩展受沙盒约束，敏感活动数据无法通过该扩展传出。[Apple DeviceActivityReport 文档](https://developer.apple.com/documentation/deviceactivity/deviceactivityreport)

## 开源许可与致谢

本项目是非官方 ActivityWatch 本地跨端伴侣看板。仓库仅包含 TimeFlow 自研代码与文档，采用 MIT License，不打包或分发任何第三方软件安装包。[MIT License](LICENSE)

感谢 ActivityWatch（MPL-2.0）提供活动采集与本地数据接口，也感谢 Syncthing-Fork（MPL-2.0）提供安卓文件同步方案。[ActivityWatch](https://github.com/ActivityWatch/activitywatch) · [Syncthing-Fork](https://github.com/researchxxl/syncthing-android)
