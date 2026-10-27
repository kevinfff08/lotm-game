@echo off
rem 诡秘人生：双击启动。首次运行会在本目录创建独立环境并安装依赖。
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo 首次启动：正在准备运行环境……
    py -3.14 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo 没有找到 Python 3.14。请先从 https://www.python.org/downloads/ 安装 Python 3.14，再双击本文件。
        pause
        exit /b 1
    )
)

rem 缺少窗口组件时（首次启动或从旧版本升级）安装依赖
".venv\Scripts\python.exe" -c "import webview" 2>nul
if errorlevel 1 (
    echo 正在安装游戏窗口所需的组件……
    ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -e .
    if errorlevel 1 (
        echo 依赖安装失败，请检查网络后重试。
        pause
        exit /b 1
    )
)

start "" ".venv\Scripts\pythonw.exe" -m gui.app
endlocal
