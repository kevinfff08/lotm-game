"""桌面窗口入口：用系统自带的网页引擎在独立窗口中显示游戏。

Windows 使用 WebView2，macOS 使用 WebKit；不经过浏览器，也不开网络端口。
"""

from pathlib import Path

from engine.assembly import Engine
from foundation.typed_toml import TypedTomlReader
from gui.bridge import Bridge
from gui.presenter import WEB_ROOT, Presenter
from persistence.stores import GameStore
from schemas.config_ui import UiConfig

UI_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "ui.toml"
WINDOW_TITLE = "诡秘人生"
WINDOW_SIZE = (1280, 820)
WINDOW_MIN = (1024, 680)


def build_presenter(store: GameStore | None = None) -> Presenter:
    """装配展示层：引擎、存档与界面配置。"""
    config = TypedTomlReader().load_file(UI_CONFIG, UiConfig)
    return Presenter(engine=Engine.load(), store=store or GameStore(), config=config)


def main() -> None:
    """打开游戏窗口。"""
    # 只在真正打开窗口时需要，测试与工具脚本不加载窗口库
    import webview

    bridge = Bridge(build_presenter())
    webview.create_window(
        WINDOW_TITLE,
        url=str(WEB_ROOT / "index.html"),
        js_api=bridge,
        width=WINDOW_SIZE[0],
        height=WINDOW_SIZE[1],
        min_size=WINDOW_MIN,
        background_color="#15120F",
    )
    webview.start()


if __name__ == "__main__":
    main()
