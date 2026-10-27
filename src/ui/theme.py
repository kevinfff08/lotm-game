"""界面主题：由配置生成样式表，并提供带语义的上色方法。"""

from rich.markup import escape

from schemas.config_ui import UiConfig


class Theme:
    """配色与样式表。"""

    def __init__(self, config: UiConfig) -> None:
        self._palette = config.palette

    def css(self) -> str:
        """全局样式表。"""
        p = self._palette
        return f"""
Screen {{ background: {p.background}; color: {p.text}; }}
.panel {{ background: {p.panel}; border: round {p.border}; padding: 0 1; }}
.title {{ color: {p.focus}; text-style: bold;
          content-align: center middle; width: 100%; }}
.muted {{ color: {p.muted}; }}
.danger {{ color: {p.danger}; }}
#header {{ height: 1; background: {p.panel}; color: {p.focus}; padding: 0 1; }}
#status {{ height: 3; background: {p.panel}; padding: 0 1; }}
#body {{ height: 1fr; }}
#entries {{ width: 22; }}
#center {{ width: 1fr; }}
#sidebar {{ width: 34; }}
#narrative {{ height: auto; max-height: 60%; padding: 0 1; }}
#choices {{ height: 1fr; }}
#lengths {{ height: 3; }}
#lengths Button {{ margin: 0 1; min-width: 10; }}
OptionList {{ background: {p.panel}; border: round {p.border}; }}
OptionList:focus {{ border: round {p.focus}; }}
Button {{ background: {p.panel}; color: {p.text}; border: tall {p.border}; }}
Button:focus {{ border: tall {p.focus}; color: {p.focus}; }}
Input, Select {{ background: {p.panel}; border: tall {p.border}; }}
Input:focus, Select:focus {{ border: tall {p.focus}; }}
.dialog {{ width: 80%; max-width: 100; height: auto; max-height: 90%;
           background: {p.panel}; border: thick {p.focus}; padding: 1 2; }}
ModalScreen {{ align: center middle; background: {p.background} 70%; }}
.intro {{ height: auto; max-height: 24; margin: 1 0; }}
"""

    def paint(self, text: str, role: str) -> str:
        """按语义角色上色并转义：safe、warn、danger、unknown、focus、muted。"""
        color = getattr(self._palette, role)
        return f"[{color}]{escape(text)}[/]"

    def hue(self, text: str, color: str, bold: bool = False) -> str:
        """用指定色值上色（途径主题色）。"""
        style = f"bold {color}" if bold else color
        return f"[{style}]{escape(text)}[/]"
