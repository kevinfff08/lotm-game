"""界面配置：configs/ui.toml 的形状。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Entrance:
    """首页的一个入口；key 对应展示层的分区，minor 的入口以小链接显示。"""

    key: str
    title: str
    summary: str
    minor: bool = False


@dataclass(frozen=True, slots=True)
class UiConfig:
    """窗口标题、首页文字、入口与配色。"""

    title: str
    subtitle: str
    disclaimer: str
    entrances: tuple[Entrance, ...]
    palette: dict[str, str]
    search_limit: int
    window_width: int
    window_height: int
    window_min_width: int
    window_min_height: int
