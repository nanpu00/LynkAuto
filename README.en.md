# LynkAuto

[简体中文](README.md) · **English** · [MIT](LICENSE)

LynkAuto is an unofficial desktop, Android and command-line assistant for Lynk & Co owners. Track daily check-ins, view your streak and reward balances, and schedule check-in and sharing tasks separately. A Linux server can run both tasks while your computer is off and send the results to your phone.

![macOS dashboard showing the check-in calendar, task results, schedule and notifications](docs/screenshots/dashboard.png)

*The desktop interface is in Chinese. Both screenshots show the macOS app with simulated account details and activity.*

| Platform | Interface | Scheduler |
| --- | --- | --- |
| [Android](android/README.md) | Native app | JobScheduler |
| macOS | Desktop and CLI | LaunchAgents |
| Windows | Desktop and CLI | Task Scheduler |
| [Docker](DOCKER.md) | Linux containers on x86_64 or ARM64 | Built-in daily scheduler |
| Linux | CLI | User crontab |

## Try it offline

From the project directory, run the following commands with Python 3.9 or later. The self-test uses test data and does not sign in or perform account actions.

```sh
python3 app_main.py --selftest
python3 -m unittest
```

## Before going online

The repository and new builds do not include signing secrets. Run `python3 app_main.py --data-dir` to locate the application data directory. Copy [secrets.example.json](secrets.example.json) there as `secrets.json` and fill in authorized values for `CA_SECRET` and `NATIVE_SECRET`. Do this on each machine before running online tasks.

| Platform | Default data directory |
| --- | --- |
| macOS | `~/Library/Application Support/LynkAuto/` |
| Windows | `%LOCALAPPDATA%\LynkAuto\` |
| Linux | `~/.local/share/LynkAuto/` or `$XDG_DATA_HOME/LynkAuto/` |

Set `LYNK_DATA_DIR` to override the default. Account sessions, signing secrets and notification credentials are stored in plain text. Restrict access to the account running the app. Keep exports, logs and private configuration out of version control.

## Desktop setup

Use Python 3.11 with Tk. Run `python3 app_main.py` on macOS or `python app_main.py` on Windows. To build a desktop package, install PyInstaller and certifi in a virtual environment named `.venv` and run `./build_macos.sh` on macOS. On Windows, run `.\build.ps1` in PowerShell. See the [Windows guide in Chinese](README-Windows.md) for packaging options.

![Account setup window with a manual session import option](docs/screenshots/setup.png)

Choose **手动导入会话文件** to import your own session where available. The desktop helper also offers local WeChat account detection. On macOS this reads the WeChat web cache and may require Full Disk Access. On Windows it reads local mini-program process memory. Only use these features with your own account and on a trusted device.

The dashboard shows today's results and monthly activity. Select **补操作** to retry a task, or **保存并应用** to apply the schedule. Desktop schedules run in your signed-in user session. Enable scheduling on only one machine per account.

To move your account to Linux, choose **导出会话** on the desktop or run the following command. Transfer the file privately and remove temporary copies after import.

```sh
python3 app_main.py --export-session ~/session.json
```

A token alone cannot renew a session. If renewal fails, sign in again and import a fresh session.

## Linux deployment

Build the archive with `python3 build_linux.py`. Copy `_build/dist/LynkAuto.pyz` to a permanent directory on the server. Python 3.9+ and system CA certificates are sufficient. No desktop, Tk or third-party Python packages are required.

Use the same Linux account for setup and scheduled tasks. Configure `secrets.json` in the directory reported below before importing the session.

```sh
python3 LynkAuto.pyz --data-dir
python3 LynkAuto.pyz --selftest
python3 LynkAuto.pyz --import-session ~/session.json
python3 LynkAuto.pyz --status
```

To perform live actions, use `--run sign` for check-in, `--run share` for sharing or `--run all` for both in sequence.

### Daily schedule

```sh
python3 LynkAuto.pyz --cron 09:00 09:20
crontab -e
```

The first command prints two entries. Paste them into your crontab, preserve any existing jobs and make sure cron is running. Times use the server's time zone. Regenerate the entries if you move the archive.

### Notifications

On desktop, use **推送通知**. On Linux, add the following section to `config.json` in the data directory. Preserve other settings and set file permissions to 600.

```json
{
  "push": {
    "enabled": true,
    "type": "pushplus",
    "target": "YOUR_PUSHPLUS_TOKEN"
  }
}
```

Supported providers include PushPlus (`pushplus`), WeCom (`wecom`), DingTalk (`dingtalk`), Feishu (`feishu`), ServerChan (`serverchan`), Bark (`bark`) and custom webhooks (`custom`). Notifications may include account details, balances and sharing links. Verify delivery with the receiving service.

Check `app.log` in the data directory if a task fails. Exit code 0 indicates task success, 1 indicates failure and 2 indicates invalid arguments or a missing account. Task success does not guarantee notification delivery.

## Source layout

`app_main.py` launches the CLI or desktop UI. The shared API in `lynkauto/core.py` exposes modules from `lynkauto/services/`. The desktop entry point in `lynkauto/gui.py` assembles views and widgets from `lynkauto/ui/`. Desktop OS adapters live in `lynkauto/platforms/`. The Android build copies the shared core into its Python sources. Run `python3 -m unittest` for the suite in `tests/` and `python3 -m unittest android.test_mobile` for Android.

## License

[MIT License](LICENSE) © 2026 nanpu. This project is independent of Lynk & Co and WeChat. Use only your own account and authorized keys, and follow the applicable service terms.
