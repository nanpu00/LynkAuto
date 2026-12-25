# LynkAuto · 领克自动助手

**简体中文** · [English](README.en.md) · [MIT](LICENSE)

LynkAuto 是一款非官方的领克车主工具。你可以在电脑或 Android 手机上查看签到日历、连续签到天数、积分和能量体，也可以把每日签到和分享任务交给 Linux 服务器执行，通过微信等渠道接收结果。

![macOS 主界面，展示今日任务、签到日历、定时设置和推送选项](docs/screenshots/dashboard.png)

*截图来自 macOS 桌面版，账号、签到记录和积分均为演示数据。*

## 选择运行方式

| 平台 | 适用场景 | 定时方式 |
| --- | --- | --- |
| [Android](android/README.md) | 在手机上导入会话、查看日历和执行任务 | Android JobScheduler |
| [macOS](#macos-桌面) | 在桌面查看进度、补做任务、导出会话 | LaunchAgent |
| [Windows](README-Windows.md) | 使用桌面界面管理账号和推送 | Windows 任务计划程序 |
| [Docker](DOCKER.md) | 服务器、NAS，支持 x86_64 和 ARM64 | 容器内每日定时 |
| [Linux](#linux-命令行) | 在服务器上运行，无需图形界面 | 用户 crontab |

如果只想验证源码，在项目根目录执行 `python3 app_main.py --selftest`。离线自检无需账号或密钥，也不会执行签到或分享。

## 暮色仪表

桌面端点「今日概览」查看签到与分享状态，点「签到日历」放大月历，点「设置」管理账号、定时任务和推送。macOS 可用 Command + 1、2、3 切换页面，Windows 使用 Ctrl + 1、2、3。首页的计划开关直接应用已保存的时间。

仪表中间是连续签到总天数。进度弧以 14 天为一圈，第 15 天重新起算，天数继续累计。月历中绿色标记已签到日期，虚线圈标记漏签日期。Android 首页展示近七天，完整月历在底部「日历」中。

[查看 Android 版演示截图](docs/screenshots/android-demo.png)

## 联网前的准备

此源码版本及其新构建的安装包不含签名密钥。联网使用前，请将 [secrets.example.json](secrets.example.json) 复制到应用数据目录并命名为 secrets.json，填写获授权的 CA_SECRET 和 NATIVE_SECRET。请勿公开密钥、会话、推送配置或旧版构建产物。离线自检无需密钥。

可用 `python3 app_main.py --data-dir` 查看目录。若指定了 `LYNK_DATA_DIR`，请将密钥文件放在该目录，并限制为仅运行账号可读写。更新服务器程序前请先配置密钥。

## 准备账号

![连接领克账号窗口，提供一键读取和手动导入会话文件两个入口](docs/screenshots/setup.png)

macOS 桌面版支持一键读取：在 Mac 微信中打开并登录「领克」小程序后，点击引导窗的「一键读取凭据」即可。工具会只读扫描微信 WebView 的本地缓存（`~/Library/Containers/com.tencent.xinWeChat/Data/Documents/app_data/radium/web/profiles/webview_*/Cache/Cache_Data`），提取领克 `code2Session` 登录响应中的 token / refreshToken，不读取进程内存、不抓包、不需要密码。

**首次使用需授权**：macOS 会拒绝普通应用读取其他应用的容器数据。请在引导窗提示权限不足时点「打开系统设置授权」，在「系统设置 → 隐私与安全性 → 完全磁盘访问权限」中点击「+」添加 `/Applications/LynkAuto.app`（或把应用图标拖入列表）并打开开关，然后**退出并重新打开应用**（授权后当前进程可能仍被系统拒绝）。若缓存中没有可用登录态，重新进入小程序的「我的」页刷新登录后再试。

也可以手动导入自己已有的会话文件：原 Windows 助手的数据目录为 `%LOCALAPPDATA%\LynkAuto`，可从中复制 `session.json`；macOS 引导窗底部「手动导入会话文件」或命令行 `--import-session` 均可导入。Linux 命令行无微信环境，需导入会话文件。不提供短信或扫码登录，没有会话时可以运行离线自检。

支持原文件的 `uaa_token`、`uaa_refresh_token`、`uaa_device_id`、`uaa_expire_at` 等字段，也兼容 `token`、`refreshToken`、`deviceId`、`expireAt`。只有 token 时无法自动续期。仅提供 refreshToken 时须同时提供 deviceId 或 accountId。验证通过后才替换本地账号，并清空旧账号状态缓存。

会话和推送密钥以明文保存在本机。请保护好原文件和备份，勿提交到仓库。不要在多台设备上同时为同一账号启用定时任务。

## 导出与迁移会话

- 界面：进入「设置」后点「导出会话」，确认敏感信息提示后选择保存位置（默认文件名 `LynkAuto-session-YYYYMMDD.json`）。
- 命令行：`python app_main.py --export-session ~/Desktop/session.json`；省略路径或使用 `-` 时输出 JSON 到标准输出；打包后的应用同理。
- 导出前若 token 即将过期会先尝试续期；导出文件与 `--import-session` 兼容，权限为 600。文件包含明文登录凭据，请妥善保管、不要分享。
- 迁移：另一台 Mac 用引导窗底部「手动导入会话文件」或 `--import-session FILE`；Windows 版将导出的 JSON 覆盖到 `%LOCALAPPDATA%\LynkAuto\session.json` 后启动即可。

## macOS 桌面

1. 将 `_build/dist/LynkAuto.app` 复制到「应用程序」后双击；也可分发 `_build/dist/LynkAuto-macOS-arm64.zip`。当前构建面向 Apple 芯片，本地签名，未做 Apple 公证。其他架构建议在目标 Mac 上重新构建。
   若应用经 AirDrop、浏览器或聊天工具传输后被系统拦截（提示「无法验证开发者」），在「系统设置 → 隐私与安全性」中点击「仍要打开」，或执行 `xattr -dr com.apple.quarantine /Applications/LynkAuto.app` 后重开。请勿在压缩包内直接运行，也不要用 `sudo` 启动。
2. 在 Mac 微信中打开并登录「领克」小程序，停留在「我的」页面；首次启动的引导窗中点击「一键读取凭据」，工具会验证登录态并保存账号。之后可以查看日历、手动签到和分享、配置通知，或通过「切换账号」重新读取。读取失败时可点底部「手动导入会话文件」导入 `session.json`。
3. 定时任务默认关闭。勾选启用，设置两个不同的时间，点击「保存并应用」。用户登录期间即使关闭窗口也能运行。移动应用后请重新保存，卸载前请先取消勾选并保存。

任务位于 `~/Library/LaunchAgents/local.lynkauto.{sign,share}.plist`，按 Mac 本地时间执行。数据保存在 `~/Library/Application Support/LynkAuto/`。

macOS 不读取微信进程内存（系统 SIP / Hardened Runtime 拒绝跨进程读取），改为读取微信 WebView 本地缓存中的领克 `code2Session` 登录响应：字段与 Windows 版从内存读取的 auth JSON 一致（token、refreshToken、expireAt、refreshExpireAt），后续签到、分享、续期、推送、定时逻辑相同。缓存里的 token 过期时会自动用 refreshToken 续期；refreshToken 也超过 30 天有效期时，需要重新打开微信里的领克小程序登录一次。

### 排错

- 定时任务提示注册失败：确认应用已放在固定位置（如「应用程序」）而非压缩包/下载目录；重新点击「保存并应用」。可用 `launchctl print gui/$(id -u)/local.lynkauto.sign` 查看任务是否已加载，日志见 `~/Library/Application Support/LynkAuto/app.log`。
- 一键读取提示权限不足 `无法读取微信缓存…完全磁盘访问权限`：这是 macOS 的 TCC 限制（从访达启动的应用默认不能读取微信容器）。点击引导窗的「打开系统设置授权」，在「系统设置 → 隐私与安全性 → 完全磁盘访问权限」中点击「+」添加 `/Applications/LynkAuto.app`（或把应用拖入列表）并打开开关，然后退出并重新打开应用。若用终端启动且终端已获完全磁盘访问权限则无需额外授权。注意：覆盖安装新构建后，系统会按应用签名校验授权，可能需要在同一列表中把 LynkAuto 开关关闭再打开（或移除后重新添加）。
- 一键读取提示未找到登录态：确认 Mac 微信已登录并打开过「领克」小程序，停留在「我的」页刷新一次后再点「一键读取凭据」；日志 `~/Library/Application Support/LynkAuto/app.log` 会记录读取失败原因。
- 一键读取提示登录态已过期：缓存里的 refreshToken 已超过 30 天有效期，请在微信中重新打开领克小程序并登录一次，再点「一键读取凭据」。
- 导入会话失败：确认 JSON 包含 `uaa_token` 或 `uaa_refresh_token`；仅含 refreshToken 时还需 `uaa_device_id` 或 `account_id`。会话过期需先在微信小程序重新登录并重新导出。
- 手动运行一次后台任务验证：`/Applications/LynkAuto.app/Contents/MacOS/LynkAuto --run sign`。
- 命令行一键绑定（与引导窗「一键读取凭据」等价）：`/Applications/LynkAuto.app/Contents/MacOS/LynkAuto --setup-wechat`。

### 从源码运行或构建

在项目目录使用带 Tk 的 Python 3.11。以下命令使用 uv。

```sh
uv venv --python 3.11 .venv
uv pip install pyinstaller certifi
.venv/bin/python app_main.py
./build_macos.sh
```

## Linux 命令行

将 `_build/dist/LynkAuto.pyz` 单独复制到服务器的固定目录，使用 Python 3.9+ 和系统 CA 证书，无需安装 Tk 或第三方 Python 包。也可以在源码目录将下列命令中的 `LynkAuto.pyz` 换为 `app_main.py`。

```sh
python3 LynkAuto.pyz --help
python3 LynkAuto.pyz --selftest
python3 LynkAuto.pyz --import-session /path/to/session.json
python3 LynkAuto.pyz --status
python3 LynkAuto.pyz --run sign
python3 LynkAuto.pyz --run share
python3 LynkAuto.pyz --run all
python3 LynkAuto.pyz --data-dir
```

`--run all` 依次执行签到、分享。退出码 0 表示成功，1 表示执行失败，2 表示参数有误或尚未绑定。推送失败会记入日志，任务退出码只反映签到与分享结果。

### 每日定时

```sh
python3 LynkAuto.pyz --cron 09:00 09:20
crontab -e
```

第一条命令仅生成两行配置。用同一用户将输出粘贴到第二条命令打开的编辑器中，保留原有任务。确认 cron 服务运行，时间按服务器时区解释。建议错开两个任务。修改程序位置后重新生成，关闭定时则删除这两行。

Linux 默认数据目录为 `$XDG_DATA_HOME/LynkAuto`，未设置时使用 `~/.local/share/LynkAuto`。各端均可用 `LYNK_DATA_DIR` 指定目录。目录下包含 `secrets.json`、`session.json`、`state.json`、`config.json` 和 `app.log`。

### 推送

Mac 在界面中设置。Linux 可在数据目录新建 `config.json`，已有文件只需更新其中的 `push` 字段。设置文件权限为 600。

```json
{"push": {"enabled": true, "type": "wecom", "target": "替换为自己的地址"}}
```

类型按下表顺序为 `wecom`、`dingtalk`、`feishu`、`pushplus`、`serverchan`、`bark`、`custom`。启用后，后台任务会向所选服务发送结果及账号信息。

| 渠道 | 填写内容 |
| --- | --- |
| 企业微信机器人 | 群机器人 Webhook 地址 `https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=...` |
| 钉钉机器人 | 机器人 Webhook 地址 `https://oapi.dingtalk.com/robot/send?access_token=...` |
| 飞书机器人 | 机器人 Webhook 地址 `https://open.feishu.cn/open-apis/bot/v2/hook/...` |
| PushPlus | PushPlus Token |
| Server酱 | SendKey |
| Bark | Bark Key（或完整地址 `https://api.day.app/你的Key`） |
| 自定义 Webhook | 任意接收 `POST {"title","text","content"}` 的地址 |

推送内容包含：签到/分享结果、分享链接、账号名、连续签到天数、积分、能量体、日期。

## 源码目录

从仓库根目录运行 `python3 app_main.py`。三个平台的构建脚本保留在根目录。

- `lynkauto/core.py` 保留各端共用的调用接口。业务实现位于 `lynkauto/services/`，按存储、请求、会话、查询、任务、通知等职责拆分。
- `lynkauto/gui.py` 负责桌面启动和主线程调度。`lynkauto/ui/` 包含主题、控件、布局、首页、日历、设置、交互动作和账号引导，图片与图标位于 `assets/`。
- `lynkauto/schedule.py` 处理 macOS 和 Linux 定时任务，系统任务注册入口位于 `lynkauto/services/scheduling.py`。
- `lynkauto/platforms/` 存放 macOS 和 Windows 专用代码。
- `android/` 包含原生客户端，Gradle 的 `syncCore` 任务在构建时复制共享核心。
- `tests/` 包含核心和桌面测试。另用 `python3 -m unittest android.test_mobile` 运行移动端测试。

## 构建 Linux 文件与运行离线测试

```sh
python3 build_linux.py
python3 -m unittest -v
python3 app_main.py --selftest
```

离线测试不验证真实账号或线上 API 可用性。

## 许可证

[MIT License](LICENSE) © 2026 nanpu。项目与领克及微信无官方关联。请仅使用自己的账号和获授权的密钥，并遵守相关服务的使用条款。
