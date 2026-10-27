"""界面主题：由配置生成样式表，提供带语义的上色、花饰标题与徽记卡片。"""

from rich.markup import escape

from schemas.config_ui import UiConfig
from ui.emblems import emblem, frontispiece

FLEURON = "❦"
RULE = "─"


class Theme:
    """配色、样式表与版式装饰。"""

    def __init__(self, config: UiConfig) -> None:
        self._palette = config.palette

    def css(self) -> str:
        """全局样式表：纸墨底色、细线边框、黄铜焦点，不用圆角与渐变。"""
        p = self._palette
        return f"""
Screen {{ background: {p.background}; color: {p.text}; }}
.panel {{ background: {p.panel}; border: solid {p.border}; padding: 0 1; }}
.title {{ color: {p.focus}; text-style: bold;
          content-align: center middle; width: 100%; }}
.center {{ content-align: center middle; width: 100%; }}
.muted {{ color: {p.muted}; }}
.danger {{ color: {p.danger}; }}
#header {{ height: 1; background: {p.panel}; color: {p.focus}; padding: 0 1; }}
#status {{ height: 3; background: {p.panel}; padding: 0 1;
           border-bottom: solid {p.border}; }}
#body {{ height: 1fr; }}
#entries {{ width: 22; }}
#center {{ width: 1fr; }}
#sidebar {{ width: 34; }}
#narrative {{ height: auto; max-height: 60%; padding: 0 1; }}
#choices {{ height: 1fr; }}
#lengths {{ height: 3; }}
#lengths Button {{ margin: 0 1; min-width: 10; }}
#newlife-form {{ width: 1fr; }}
#newlife-card {{ width: 36; height: auto; }}
OptionList {{ background: {p.panel}; border: solid {p.border}; }}
OptionList:focus {{ border: solid {p.focus}; }}
OptionList > .option-list--option-highlighted {{
    background: {p.border}; color: {p.text}; }}
Button {{ background: {p.panel}; color: {p.text}; border: solid {p.border};
          text-style: none; }}
Button:hover {{ background: {p.border}; }}
Button:focus {{ border: solid {p.focus}; color: {p.focus}; text-style: bold; }}
Input, Select {{ background: {p.panel}; border: solid {p.border}; }}
Input:focus, Select:focus {{ border: solid {p.focus}; }}
SelectionList {{ background: {p.panel}; border: solid {p.border}; }}
.dialog {{ width: 80%; max-width: 100; height: auto; max-height: 90%;
           background: {p.panel}; border: double {p.focus}; padding: 1 2; }}
ModalScreen {{ align: center middle; background: {p.background} 70%; }}
TitleScreen, NewLifeScreen, EndingScreen {{ align: center middle; }}
.intro {{ height: auto; max-height: 24; margin: 1 0; }}
Footer {{ background: {p.panel}; color: {p.muted}; }}
"""

    def paint(self, text: str, role: str) -> str:
        """按语义角色上色并转义：safe、warn、danger、unknown、focus、muted。"""
        color = getattr(self._palette, role)
        return f"[{color}]{escape(text)}[/]"

    def hue(self, text: str, color: str, bold: bool = False) -> str:
        """用指定色值上色（途径主题色）。"""
        style = f"bold {color}" if bold else color
        return f"[{style}]{escape(text)}[/]"

    def heading(self, text: str) -> str:
        """印刷式小标题：花饰引出的黄铜色文字。"""
        return f"[{self._palette.border}]{FLEURON}[/] {self.paint(text, 'focus')}"

    def rule(self, width: int = 28) -> str:
        """居中带花饰的分隔细线。"""
        side = RULE * max((width - 3) // 2, 1)
        return f"[{self._palette.border}]{side} {FLEURON} {side}[/]"

    def frontispiece(self) -> str:
        """标题页卷首版画。"""
        return "\n".join(self.paint(line, "muted") for line in frontispiece())

    def card(self, pathway: str, color: str, caption: list[str]) -> str:
        """徽记卡片：途径色的印章图样与其下的说明行。"""
        lines = [self.hue(line, color) for line in emblem(pathway)]
        lines.append("")
        lines += caption
        return "\n".join(lines)
