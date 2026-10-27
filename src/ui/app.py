"""终端应用入口。"""

from textual.app import App

from engine.assembly import Engine
from persistence.stores import GameStore
from ui.context import UiContext
from ui.screens_start import TitleScreen


class LotmApp(App[None]):
    """诡秘人生。"""

    TITLE = "诡秘人生"
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx

    def on_mount(self) -> None:
        self.push_screen(TitleScreen(self._ctx))


def main() -> None:
    """启动游戏。"""
    ctx = UiContext.create(Engine.load(), GameStore())
    themed = type("ThemedLotmApp", (LotmApp,), {"CSS": ctx.theme.css()})
    themed(ctx).run()
