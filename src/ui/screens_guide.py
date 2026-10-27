"""说明屏幕：问号帮助与开局时的开篇说明（设计第十二篇）。"""

from typing import ClassVar

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Static

from ui.context import UiContext


class GuideScreen(Screen[None]):
    """分节的规则说明。"""

    BINDINGS: ClassVar[list[BindingType]] = [
        ("escape", "app.pop_screen", "返回"),
        ("question_mark", "app.pop_screen", "返回"),
    ]

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx

    def compose(self) -> ComposeResult:
        theme = self._ctx.theme
        lines = [theme.paint("说明", "focus"), ""]
        for section in self._ctx.config.guide.sections:
            lines.append(theme.paint(section.title, "focus"))
            lines.append(escape(section.body.strip()))
            lines.append("")
        yield VerticalScroll(Static("\n".join(lines)), classes="panel")


class IntroScreen(ModalScreen[None]):
    """新人生开始时的开篇说明。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "dismiss", "开始")]

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx

    def compose(self) -> ComposeResult:
        theme = self._ctx.theme
        with Vertical(classes="dialog"):
            yield Static(theme.paint("开篇", "focus"))
            yield VerticalScroll(
                Static(escape(self._ctx.config.guide.intro.strip())),
                classes="intro",
            )
            yield Button("开始这一生", id="begin-life", variant="primary")

    def on_button_pressed(self, message: Button.Pressed) -> None:
        self.dismiss(None)
