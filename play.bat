@echo off
rem 诡秘人生：双击启动。首次运行会在本目录创建独立环境并安装依赖。
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\lotm-game.exe" (
    echo 首次启动：正在准备运行环境……
    py -3.14 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo 没有找到 Python 3.14。请先从 https://www.python.org/downloads/ 安装 Python 3.14，再双击本文件。
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -e .
    if errorlevel 1 (
        echo 依赖安装失败，请检查网络后重试。
        pause
        exit /b 1
    )
)

".venv\Scripts\lotm-game.exe"
endlocal
