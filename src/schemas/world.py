"""地点、旅行路线、职业与住所的数据形状（设计第十一、二篇）。"""

from dataclasses import dataclass, field

from schemas.conditions import Condition


@dataclass(frozen=True, slots=True)
class Job:
    """一种掩护职业：非凡者在公开身份下的普通工作与收入。"""

    id: str
    name: str
    daily_pay: int
    requires: Condition = field(default_factory=Condition)
    credential: str | None = None
    facts_cluster: str = ""


@dataclass(frozen=True, slots=True)
class Residence:
    """一种住所：决定日常生活费与能否安全休养。"""

    id: str
    name: str
    move_in_cost: int
    daily_cost: int
    safe: bool
    requires: Condition = field(default_factory=Condition)


@dataclass(frozen=True, slots=True)
class Location:
    """一个城市或特殊界域。"""

    id: str
    name: str
    region: str
    description: str
    jobs: tuple[str, ...] = ()
    residences: tuple[str, ...] = ()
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
