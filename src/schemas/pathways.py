"""途径、序列与能力的数据形状（设计第三篇）。"""

import enum
from dataclasses import dataclass, field

from schemas.behavior import ActingRule, Rank


class AbilityKind(enum.StrEnum):
    """能力的五类有限语义。"""

    UNLOCK_ACTION = "解锁行动"
    CHECK_BONUS = "检定修正"
    OPEN_OPTION = "开放选项"
    DERIVED = "改写派生量"
    PROTECTION = "提供保护"


class Evidence(enum.StrEnum):
    """原著依据层级。"""

    SUPPORTED = "资料支持"
    PENDING = "待核"
    ORIGINAL = "原创游戏化"


@dataclass(frozen=True, slots=True)
class Ability:
    """一项具名能力。

    permissions 是开放选项与行动变体所引用的许可标签；check_bonus 的键为
    行为标签或属性名；derived 的键为派生量名，值为加值。
    """

    id: str
    name: str
    description: str
    kinds: tuple[AbilityKind, ...]
    permissions: tuple[str, ...] = ()
    check_bonus: dict[str, int] = field(default_factory=dict)
    derived: dict[str, int] = field(default_factory=dict)
    protection: int = 0
    use_event: str | None = None
    spirituality_cost: int = 0
    cooldown_days: int = 0
    limits: str = ""


@dataclass(frozen=True, slots=True)
class Sequence:
    """一个序列条目。"""

    number: int
    name: str
    rank: Rank
    abilities: tuple[Ability, ...]
    rules: tuple[ActingRule, ...]
    practices: tuple[str, ...]
    formula: str
    loss_of_control: str
    aliases: tuple[str, ...] = ()
    evidence: Evidence = Evidence.PENDING
    body_change: str = "无"
    ritual: str | None = None
    early_acting: tuple[str, ...] = ()
    digestion_note: str = ""


@dataclass(frozen=True, slots=True)
class PathwayGroup:
    """相邻途径组与对应源质。"""

    id: str
    name: str
    source: str
    members: tuple[str, ...]
    description: str = ""
    transfer_from_sequence: int | None = None
    special_links: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Pathway:
    """一条标准途径。sequences 按序列九到零排列。"""

    id: str
    name: str
    group: str
    color: str
    glyph: str
    theme: str
    playstyle: str
    sequences: tuple[Sequence, ...]
    throne_project: str
    entry_jobs: tuple[str, ...] = ()

    def sequence(self, number: int) -> Sequence:
        """按序列数取序列条目。"""
        for item in self.sequences:
            if item.number == number:
                return item
        raise KeyError(f"{self.name} 没有序列 {number}")
