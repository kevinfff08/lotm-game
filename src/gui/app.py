"""桌面窗口入口：用系统自带的网页引擎在独立窗口中显示百科。

Windows 使用 WebView2，macOS 使用 WebKit；不经过浏览器，也不开网络端口。
"""

from pathlib import Path

from foundation.typed_toml import TypedTomlReader
from gui.bridge import Bridge
from gui.presenter import WEB_ROOT, Presenter
from schemas.config import UiConfig

UI_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "ui.toml"


def main() -> None:
    """打开百科窗口。"""
    # 只在真正打开窗口时需要，测试与工具脚本不加载窗口库
    import webview

    config = TypedTomlReader().load_file(UI_CONFIG, UiConfig)
    bridge = Bridge(Presenter.load(config))
    webview.create_window(
        config.title,
        url=str(WEB_ROOT / "index.html"),
        js_api=bridge,
        width=config.window_width,
        height=config.window_height,
        min_size=(config.window_min_width, config.window_min_height),
        background_color=config.palette["background"],
    )
    webview.start()


if __name__ == "__main__":
    main()
