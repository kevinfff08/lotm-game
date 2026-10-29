"""地点与旅行路线的数据形状（设计第十一篇）。"""

from dataclasses import dataclass, field

from schemas.conditions import Condition


@dataclass(frozen=True, slots=True)
class Location:
    """一个城市或特殊界域。"""

    id: str
    name: str
    region: str
    description: str
    tags: tuple[str, ...] = ()
    order: int = 70
    supply: int = 70
    pollution: int = 10
    war: int = 0
    special: bool = False
    starting: bool = False


@dataclass(frozen=True, slots=True)
class Route:
    """两地之间的旅行边（默认双向）。"""

    a: str
    b: str
    mode: str
    days: int
    cost_pence: int
    requires: Condition = field(default_factory=Condition)
    war_sensitive: bool = False
