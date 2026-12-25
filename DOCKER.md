# Docker 部署

支持运行 Linux 容器的 Docker Engine 和 Compose v2 或更高版本。适用于 x86_64 和 ARM64 服务器，无需在宿主机安装 Python 或配置 cron。每个实例只管理一个账号，不开放网络端口。

## 准备

在包含 compose.yaml 的目录操作。源码部署运行 `docker compose build`。使用离线包时，按 `uname -m` 选择 x86_64 对应的 amd64 包或 aarch64 对应的 arm64 包，解压后进入目录，运行 `docker load -i image.tar` 即可跳过构建。签到、分享和推送仍需联网。

默认容器使用 UID/GID 1000。以下适用于常规 Docker，使用 rootless Docker 时需按宿主机用户映射调整目录所有权。已有 .env 请保留并合并所需变量。

```sh
cp -n docker.env.example .env
mkdir -p data
chmod 700 data
# 使用普通用户部署时，将 .env 中的 LYNK_UID 和 LYNK_GID 分别改为 id -u 和 id -g 的结果。
# 使用 root 部署且保留默认 UID/GID 时，执行 chown 1000:1000 data。
docker compose run --rm lynkauto --selftest
```

## 首次绑定

将自己的授权密钥文件放到 `data/secrets.json`，格式见 secrets.example.json。将桌面端导出的会话临时放到 `data/import.json`。这两个文件都应归容器用户所有，权限设为 600。以 root 部署时，先运行 `chown 1000:1000 data/*.json`。导入会联网验证，成功后删除临时副本。

```sh
chmod 600 data/secrets.json data/import.json
docker compose run --rm lynkauto --import-session /data/import.json && rm data/import.json
docker compose run --rm lynkauto --status
docker compose up -d
docker compose logs --tail=50 -f
```

已有 Linux 数据的用户可先停用原有 crontab，备份数据，再将原目录中的 secrets.json、session.json、config.json、state.json 复制到 data 并调整属主和权限，无需再次导入。不要将同一账号同时交给多个调度器。不要公开 data 目录或将其放入镜像。

## 配置与维护

- 修改 .env 后执行 `docker compose up -d`。默认按 Asia/Shanghai 每天 09:00 签到、09:20 分享。SIGN_TIME 和 SHARE_TIME 支持 24 小时制 HH:MM 或 off，至少启用一项。同一分钟先签到再分享。
- 容器在计划分钟内启动也会执行，停机错过的时间不自动补跑。每项任务每天最多自动尝试一次，执行前写入 data/schedule-history.json，失败或中断后请手动补做。手动命令不改变自动计划，避免在定时任务执行期间运行。
- 数据目录由 LYNK_HOST_DATA 指定，默认 ./data，容器内为 /data。请只挂载专用目录，Compose 使用 SELinux 私有标签 Z。推送设置沿用 data/config.json，日志在 data/app.log。定时服务不使用 config.json 的桌面计划时间。
- 停止并移除容器用 `docker compose down`，挂载数据保留。源码更新用 `docker compose up -d --build`。离线更新先加载新版镜像，再执行 `docker compose up -d --force-recreate`。

```sh
docker compose run --rm lynkauto --status
docker compose run --rm lynkauto --run sign
docker compose run --rm lynkauto --run share
docker compose run --rm lynkauto --run all
```
