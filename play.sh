#!/bin/sh
# 诡秘人生：在终端运行 ./play.sh 启动。首次运行会在本目录创建独立环境并安装依赖。
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/lotm-game" ]; then
    echo "首次启动：正在准备运行环境……"
    PYTHON="$(command -v python3.14 || command -v python3 || true)"
    if [ -z "$PYTHON" ]; then
        echo "没有找到 Python 3.14。请先安装 Python 3.14 再运行本脚本。"
        exit 1
    fi
    "$PYTHON" -m venv .venv
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -e .
fi

exec .venv/bin/lotm-game
