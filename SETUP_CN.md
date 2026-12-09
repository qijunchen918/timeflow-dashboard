# 国内三步部署清单

准备一台 macOS、Windows 或 Linux 电脑和 Python 3.9+。支持安卓采集，也可以只看电脑记录。Windows 可用 `py -3` 替换下文的 `python3`。[项目首页与克隆命令](README.md)

## 第 1 步 · 电脑安装 ActivityWatch

1. **macOS** 按 Apple Silicon 或 Intel 选对应的 `.dmg`，把应用拖到「应用程序」后打开。收到权限提示时，到「系统设置 → 隐私与安全性 → 辅助功能」允许 ActivityWatch 或系统提示的窗口采集组件，再重启 ActivityWatch。
2. **Windows** 下载官方安装程序，安装后从开始菜单启动。**Linux** 按官方说明选发行包。国内直连 GitHub Releases 较慢时，可通过自己信任的网络加速下载官方 Release 资产，有发布校验和时核对。需要安卓同步时，选含 `aw-sync` 的电脑端发行版，并按官方指引使用 `aw-server-rust`。[官方安装说明](https://docs.activitywatch.net/en/latest/getting-started.html) · [桌面 Releases](https://github.com/ActivityWatch/activitywatch/releases) · [官方同步说明](https://docs.activitywatch.net/en/latest/syncing.html)
3. 从上游链接安装 Chrome、Edge 或 Firefox 的官方 `aw-watcher-web` 扩展。浏览网页几分钟后，在 `http://127.0.0.1:5600/` 的 Activity 页面确认有窗口和网站记录。[官方浏览器扩展指南](https://docs.activitywatch.net/en/latest/getting-started.html)

## 第 2 步 · 安卓采集与文件同步（二选一）

1. **安装采集器。** 在 F-Droid 客户端按清华镜像帮助添加镜像仓库（[清华 F-Droid 镜像](https://mirrors.tuna.tsinghua.edu.cn/fdroid/) 的软件仓库路径为 `https://mirrors.tuna.tsinghua.edu.cn/fdroid/repo`），刷新后搜索 ActivityWatch。也可下载 ActivityWatch Android 官方 GitHub Releases 的原版 APK。F-Droid 构建与 GitHub APK 的签名可能不同，已有安装时优先沿用原渠道更新。[清华镜像设置](https://mirrors.tuna.tsinghua.edu.cn/help/fdroid/) · [F-Droid 软件页](https://f-droid.org/packages/net.activitywatch.android/) · [安卓官方 Releases](https://github.com/ActivityWatch/aw-android/releases)
2. **开启采集和同步输出。** 在安卓「设置 → 特殊应用权限 → 使用情况访问权限」授权 ActivityWatch。在 ActivityWatch 0.14+ 的设置里启用同步，选一个同步工具能读取的共享文件夹，例如 `ActivityWatchSync`。等待一次同步生成数据库，保留整个目录结构。[官方同步说明](https://docs.activitywatch.net/en/latest/syncing.html)
3. **选择一种方式把整个文件夹同步到电脑。**
   - **A · 同局域网或同热点直连。** 安卓装 Syncthing-Fork，电脑装 Syncthing，配对后共享手机的同步输出目录。设备可互访时可在局域网直连，无需外网。跨网可叠加 Tailscale，并在 Syncthing 里使用对端的 Tailscale 地址。[Syncthing-Fork](https://github.com/researchxxl/syncthing-android) · [Syncthing](https://syncthing.net/) · [Tailscale](https://tailscale.com/)
   - **B · 跨 5G 自动同步。** 用 FolderSync 将手机目录定时上传到坚果云 WebDAV，并在电脑端把它完整同步到本地；或者用微力同步（Verysync）在手机和电脑间配对同一目录。按需允许移动数据同步。使用坚果云时，活动数据库会经过云服务，确认接受后再启用。[FolderSync WebDAV 支持](https://foldersync.io/docs/help/supportedservices/) · [坚果云](https://www.jianguoyun.com/) · [微力同步](https://www.verysync.com/)

看板的手机导入只要求电脑本地有完整的 ActivityWatch 同步目录和可用的 `aw-sync`，文件传输工具任选。默认自动扫描 `~/ActivityWatchSync*`，例如 `~/ActivityWatchSync-Phone`。如有多台手机，给各手机的电脑端接收目录起不同的名字。云盘中的文件需下载到本地。

## 第 3 步 · 安卓保活与启动

在小米、OPPO、一加、vivo、华为手机上，对 **ActivityWatch 和同步工具** 各检查这四项。菜单名因系统版本而异，可在设置中搜索关键词。

1. 电池设置中取消应用省电限制或电池优化。
2. 在应用启动管理中允许自启动和后台运行。
3. 在最近任务页给应用加锁。
4. 如果系统提供应用冻结、深度休眠或后台冻结功能，为这两个应用关闭。

在仓库根目录执行。

```sh
python3 check_status.py
python3 start.py
```

启动前自检中，ActivityWatch 应能连接。接入手机时，还应看到同步目录里的数据库和 `aw-sync`。启动前看板接口不可用属于正常现象。启动后打开 `http://127.0.0.1:8765/`，点击「刷新」导入手机数据，在另一终端再次自检，确认 `/health` 和 `/data` 正常且页面有预期记录。

## 常见问题速查

- **开了全局代理后，本地接口或同步异常。** 检查代理是否误开全局模式，配置绕过 `127.0.0.1`、`localhost` 和需要直连的局域网地址，再检查本地 ActivityWatch 与同步端的连接状态。
- **要换端口、接收目录或设备显示名。** 参照 [config.example.json](config.example.json) 在仓库根目录创建 `config.json`，例如填写以下字段。重启看板使配置生效。

  ```json
  {
    "port": 8766,
    "sync_dirs": ["~/ActivityWatchSync-Phone"],
    "device_aliases": {"desktop": "电脑", "phone": "安卓手机"}
  }
  ```

  `phone` 是示例。手机别名的键可用导入桶名中 `-synced-from-` 后面的设备后缀。端口改为 `8766` 后，访问相应的本地端口。
- **没有安卓手机。** 跳过第 2 步和保活设置，直接启动。桌面记录可独立使用。
- **同步目录里有文件但看不到手机。** 确认收到的是手机同步功能生成的数据库，电脑端能找到 `aw-sync`，然后点「刷新」。如仍缺数据，可检查 ActivityWatch 本地是否已有对应的 `-synced-from-` 数据桶。
