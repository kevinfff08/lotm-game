"""配方、材料与非凡物品的数据形状（设计第六篇）。"""

import enum
from dataclasses import dataclass, field


class MaterialRole(enum.StrEnum):
    """材料在配方中的作用。"""

    MAIN = "主材料"
    AUXILIARY = "辅助材料"
    ORDINARY = "普通物品"


class FormulaKind(enum.StrEnum):
    """晋升条目的种类：魔药配方或恩赐授权规程。"""

    POTION = "魔药配方"
    GRANT = "授权规程"


class ChannelKind(enum.StrEnum):
    """材料与配方的五类来源渠道。"""

    FACTION = "组织兑换"
    BLACK_MARKET = "黑市交易"
    HUNT = "狩猎项目"
    RUINS = "遗迹项目"
    RECOVERY = "死亡回收"


@dataclass(frozen=True, slots=True)
class Channel:
    """一个具体来源渠道：组织、地点或项目。"""

    kind: ChannelKind
    target: str


@dataclass(frozen=True, slots=True)
class Material:
    """一种材料或物品。主材料带有特性组成（途径与序列）。"""

    id: str
    name: str
    role: MaterialRole
    description: str
    price_pence: int = 0
    shelf_life_days: int = 0
    pathway: str | None = None
    sequence: int | None = None
    pollution: dict[str, int] = field(default_factory=dict)
    channels: tuple[Channel, ...] = ()
    tradable: bool = True


@dataclass(frozen=True, slots=True)
class Formula:
    """一份晋升配方：目标序列、主材料、辅材与仪式引用。"""

    id: str
    pathway: str
    sequence: int
    main: dict[str, int]
    auxiliary: dict[str, int]
    channels: tuple[Channel, ...]
    ritual: str | None = None
    note: str = ""
    lethal_failure: bool = False
    kind: FormulaKind = FormulaKind.POTION
    recorded: bool = True
