# 领克自动助手（LynkAuto.exe）

此源码版本及其新构建的安装包不含签名密钥。联网使用前，请将 secrets.example.json 复制到应用数据目录并命名为 secrets.json，填写获授权的 CA_SECRET 和 NATIVE_SECRET。请勿公开密钥、会话、推送配置或旧版构建产物。离线自检无需密钥。

单文件桌面应用（Windows x64）：**内嵌 Python 运行时与 tkinter 全部依赖**，支持 Windows 10/11，无需安装 Python、无需浏览器、无需抓包工具。

每天自动完成：**签到（+1 能量体）** 和 **分享热爱任务（+2 能量体）**，并把结果推送到手机。

> 2026-12-21 实测跑通：签到成功、分享热爱任务完成（任务 10 状态 1）、原生渠道 203760416 + KeyVault SIGN_IN 动态签名、Token 每日自动续期（30 天保活）、Windows 计划任务后台执行（LastTaskResult=0）。

---

## 1. 界面说明

从 LynkCoDaily 升级时，请先在旧版关闭定时任务，再在新版保存计划。新版默认目录不存在时会沿用旧目录，可用 `LynkAuto.exe --data-dir` 确认。

- **顶部状态卡**：今日签到 / 今日分享，状态分 **成功（绿）/ 未执行（灰）/ 失败（红）**；右侧「补操作」按钮立即补做，**成功后按钮自动置灰显示「已完成」**。分享成功且有链接时会出现「复制链接」按钮。
- **签到日历**：按月展示，已签到日期为黄绿色实心圆 + ✓，**今天为红色圆圈**（今天若已签到则是绿色实心 + 外圈红环）；可点 ‹ › 切换月份，每月实时查询服务器签到记录。
- **定时任务**：签到、分享各自独立设置时间（时:分 下拉），「保存并应用」后自动注册/更新 Windows 计划任务；下方绿色提示显示生效状态。
- **推送通知**：启用开关 + 渠道下拉 + 目标地址 + 测试推送 + 保存。
- **右侧账号栏**（从上到下）：账号名称（头像/UID）、连续签到天数、积分、能量体、「切换账号」按钮。

## 2. 首次使用（一键式引导）

1. 双击 `LynkAuto.exe`。
2. 首次启动会自动弹出引导窗：按提示在**电脑微信**里打开「领克」小程序并登录，停留在「我的」页面。
3. 点击 **「一键读取凭据」**（约 10~60 秒，只读扫描本机微信小程序进程内存，无需抓包/密码）。
4. 读取成功后自动完成：验证登录态 → 保存凭据 → 获取账号信息 → 续期 30 天 → **自动注册每日定时任务（默认签到 09:00 / 分享 09:20）** → 回到主界面显示今日状态与日历。

**切换账号**：点击右侧「切换账号」，在微信里换成另一个领克账号的小程序并登录，再点「一键读取凭据」即可；定时任务与推送配置保留。

凭据保存在 `%LOCALAPPDATA%\LynkAuto\session.json`（仅本机，不上传）。

## 3. 定时任务（Windows 计划任务）

保存定时设置或首次绑定后，应用会注册两个每日任务：

| 任务名 | 触发 | 执行命令 |
| --- | --- | --- |
| `LynkAuto_Sign` | 每天「签到时间」 | `LynkAuto.exe --run sign` |
| `LynkAuto_Share` | 每天「分享时间」 | `LynkAuto.exe --run share` |

- 以后台静默方式运行（仅当前用户登录时，不存密码、不弹窗），每次执行结果写入 `%LOCALAPPDATA%\LynkAuto\app.log`。
- 每天早上第一次执行会顺带续期 Token（有效期顺延 30 天），所以只要保持每天运行，就不需要再打开微信。
- 关闭「启用每日定时」并保存会卸载这两个任务。
- 查看/手动触发：`Start-ScheduledTask -TaskName LynkAuto_Sign`，`Get-ScheduledTask -TaskName "LynkAuto*"`。

## 4. 推送通知

支持 7 种渠道（启用后，每日定时任务执行完成会推送；界面上的「测试推送」可立即验证）：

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

## 5. 支持其他电脑 / 其他账号

- **其他电脑**：先按文首说明配置密钥，再把 `LynkAuto.exe` 复制过去双击。首次使用走第 2 节的一键引导即可（需该电脑装有微信 PC 并登录领克小程序；无管理员权限也可用，计划任务按当前用户注册）。
- **其他账号**：用「切换账号」重新读取即可；所有数据按账号自动刷新。
- **数据位置**：`%LOCALAPPDATA%\LynkAuto\`（`session.json` 凭据、`config.json` 定时与推送配置、`state.json` 当日状态与日历缓存、`app.log` 运行日志）。卸载即删该目录。
- 注意：领克同一账号在官方 App 重新登录可能顶掉当前会话；若界面顶部出现「登录态已失效」横幅或每日日志报登录失效，点「切换账号 / 重新读取凭据」（先打开微信里的领克小程序让它自动重登）即可恢复。若微信小程序退出登录，内存里不再有登录态，也需重新登录后再读取。

## 6. 命令行与源码

```text
LynkAuto.exe                  启动桌面界面
LynkAuto.exe --run sign       后台签到（计划任务调用）
LynkAuto.exe --run share      后台分享（计划任务调用）
LynkAuto.exe --run all        后台同时签到 + 分享
LynkAuto.exe --selftest       离线校验签名算法向量
```

| 文件 | 说明 |
| --- | --- |
| `LynkAuto.exe` | 成品单文件应用（约 11 MB，内含 Python 3.13 + tkinter + 全部逻辑） |
| `app_main.py` | 入口：界面 / `--run` / `--selftest` |
| `lynk_auto.py` | 核心：H5/原生双渠道签名、KeyVault 动态签名、签到、分享、日历、账号统计、续期、微信内存读取、推送、计划任务 |
| `lynk_gui.py` | tkinter 深色主题桌面界面 |
| `assets/app.ico` | 应用图标 |
| `build.ps1` | 一键重新打包脚本（需要带 tkinter 的 Python 3 + PyInstaller） |
| `LynkCoExporter-windows-x64.exe` / `*.lynkbind` | 旧云端方案遗留文件，新应用不再需要，保留未动 |

重新打包：`powershell -ExecutionPolicy Bypass -File .\build.ps1`（默认使用 `%LOCALAPPDATA%\Programs\Python\Python313\python.exe`，可用 `-PythonPath` 指定其他带 tkinter 的 Python 3）。

## 7. 排错

| 现象 | 处理 |
| --- | --- |
| 一键读取提示「未检测到微信 PC 小程序进程」 | 先打开微信 PC 并进入领克小程序，保持窗口打开后重试 |
| 读取提示「未找到登录态 / 登录态验证失败」 | 在小程序里退出后重新登录，进入「我的」页刷一下再读取 |
| 顶部横幅「登录态已失效」 | 点横幅里的「重新读取凭据」，或右侧「切换账号」按引导重读 |
| 签到/分享失败 | 点击对应卡片「补操作」重试；若提示风控/校验，稍后再试（工具已做签约幂等与 40002 密钥轮转重试） |
| 计划任务提示注册失败 | 确认不是被安全软件拦截；重新点「保存并应用」；日志见 `%LOCALAPPDATA%\LynkAuto\app.log` |
| 测试推送失败 | 检查 Webhook 地址/Key 是否正确、渠道是否选对、电脑网络能否访问对应服务 |
| 定时到点没执行 | 任务计划程序里查看 `LynkAuto_Sign` / `LynkAuto_Share` 的「上次运行结果」，确认 exe 未被移动或删除（移动后需重新「保存并应用」） |

安全提醒：`%LOCALAPPDATA%\LynkAuto\session.json` 含明文登录凭据，请勿外传；本工具只读本机数据，不会上传任何凭据。
