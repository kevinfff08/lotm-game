#!/bin/sh
# 诡秘人生：运行 ./play.sh 启动（macOS 也可双击 play.command）。首次运行会在本目录创建独立环境并安装依赖。
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
    echo "首次启动：正在准备运行环境……"
    PYTHON="$(command -v python3.14 || command -v python3 || true)"
    if [ -z "$PYTHON" ]; then
        echo "没有找到 Python 3.14。请先安装 Python 3.14 再运行本脚本。"
        exit 1
    fi
    "$PYTHON" -m venv .venv
fi

# 缺少窗口组件时（首次启动或从旧版本升级）安装依赖
if ! .venv/bin/python -c "import webview" 2>/dev/null; then
    echo "正在安装游戏窗口所需的组件……"
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -e .
fi

exec .venv/bin/lotm-game
