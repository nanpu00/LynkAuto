#!/bin/bash
# 构建 macOS 桌面应用（.app）与分发压缩包；需在 macOS 上使用带 Tk 的 Python 3.11。
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(uname -s)" != "Darwin" ]; then
  echo "build_macos.sh 仅支持 macOS" >&2
  exit 1
fi

python="${PYTHON:-.venv/bin/python}"
if ! command -v "$python" >/dev/null 2>&1 && [ ! -x "$python" ]; then
  echo "未找到 Python：$python。请先按 README.md 创建虚拟环境。" >&2
  exit 1
fi
if ! "$python" -c 'import tkinter, certifi, PyInstaller' 2>/dev/null; then
  echo "缺少构建依赖（tkinter / certifi / PyInstaller）。请执行：uv pip install pyinstaller certifi" >&2
  exit 1
fi

icons=_build/App.iconset
rm -rf "$icons" _build/App.icns
mkdir -p "$icons"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" assets/app.png --out "$icons/icon_${size}x${size}.png" >/dev/null
  sips -z "$((size*2))" "$((size*2))" assets/app.png --out "$icons/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$icons" -o _build/App.icns

"$python" -m PyInstaller --noconfirm --clean --exclude-module lynkauto.platforms.windows --windowed --onedir \
  --name LynkAuto --osx-bundle-identifier local.lynkauto.app \
  --add-data "$PWD/assets:assets" --icon "$PWD/_build/App.icns" --distpath _build/dist --workpath _build/work \
  --specpath _build "$PWD/app_main.py"

# 分发用压缩包：保留 .app 结构、符号链接与可执行权限
arch="$(uname -m)"
zip_path="_build/dist/LynkAuto-macOS-${arch}.zip"
rm -f "$zip_path"
ditto -c -k --norsrc --noextattr --keepParent _build/dist/LynkAuto.app "$zip_path"
echo "构建完成：_build/dist/LynkAuto.app"
echo "分发压缩包：$zip_path"
