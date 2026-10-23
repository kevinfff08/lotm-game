"""势力、服务与具名人物的数据形状（设计第九篇）。"""

import enum
from dataclasses import dataclass, field

from schemas.conditions import Condition
from schemas.effects import Effect


class FactionKind(enum.StrEnum):
    """势力类型。"""

    CHURCH = "教会"
    STATE = "官方"
    SECRET = "秘密组织"
    FAMILY = "家族"
    NETWORK = "网络"
    OUTER = "外神信徒"


class ServiceKind(enum.StrEnum):
    """势力可兑换或提供的服务。"""

    FORMULA = "配方兑换"
    MATERIAL = "材料申请"
    HEALING = "安抚治疗"
    SANCTUARY = "宗教庇护"
    PURIFICATION = "净化"
    APPRAISAL = "鉴定"
    LOAN = "借款"
    TRAINING = "训练"


@dataclass(frozen=True, slots=True)
class Service:
    """一项可兑换的服务；target 为配方或材料编号（服务类可为空）。"""

    kind: ServiceKind
    contribution: int
    cash: int
    rank_min: int = 0
    target: str | None = None
    stock: int = 0


@dataclass(frozen=True, slots=True)
class Faction:
    """一个势力。"""

    id: str
    name: str
    kind: FactionKind
    description: str
    pathways: tuple[str, ...]
    locations: tuple[str, ...]
    services: tuple[Service, ...] = ()
    join: Condition = field(default_factory=Condition)
    join_event: str | None = None
    rank_titles: tuple[str, ...] = (
        "外围联系人",
        "正式成员",
        "骨干",
        "地区核心",
        "决策层",
    )
    enemies: tuple[str, ...] = ()
    joinable: bool = True


@dataclass(frozen=True, slots=True)
class NpcEra:
    """人物自某日起的原著状态；留空的字段沿用此前状态。"""

    date_from: str
    location: str | None = None
    description: str | None = None
    pathway: str | None = None
    sequence: int | None = None
    faction: str | None = None
    absent: bool = False


@dataclass(frozen=True, slots=True)
class Npc:
    """一名具名人物；原著人物 canon 为真。eras 按日期升序记录其后的状态变化。"""

    id: str
    name: str
    description: str
    location: str
    pathway: str | None = None
    sequence: int | None = None
    faction: str | None = None
    canon: bool = False
    closeness: int = 0
    trust: int = 20
    request: str | None = None
    on_death: tuple[Effect, ...] = ()
    absent: bool = False
    eras: tuple[NpcEra, ...] = ()
