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


class PathwayKind(enum.StrEnum):
    """成长路线的种类。"""

    STANDARD = "标准途径"
    BOON = "外神恩赐"
    TALISMAN = "西大陆受箓"


class Aspect(enum.StrEnum):
    """序列条目中可能"原著未载"的方面。"""

    ABILITIES = "能力"
    FORMULA = "配方"
    RITUAL = "仪式"


class Evidence(enum.StrEnum):
    """原著依据层级：内容只收录原著有据的事实，原著未载的方面记在 unknown 中。"""

    SUPPORTED = "资料支持"


UNLIMITED_REVIVALS = -1


@dataclass(frozen=True, slots=True)
class Ability:
    """一项具名能力。

    permissions 是开放选项与行动变体所引用的许可标签；check_bonus 的键为
    行为标签或属性名；derived 的键为派生量名，值为加值（“寿命”表示寿命至少
    达到的年岁）。revivals 为原著复活能力的可用次数，UNLIMITED_REVIVALS 表示
    原著条件尚存时不限次数；revival_pool 相同的能力共用一份次数（默认各自
    独立），revival_reset 为真时，晋升获得该能力会把这份次数重置。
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
    revivals: int = 0
    revival_pool: str = ""
    revival_reset: bool = False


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
    evidence: Evidence = Evidence.SUPPORTED
    body_change: str = "无"
    ritual: str | None = None
    early_acting: tuple[str, ...] = ()
    digestion_note: str = ""
    unknown: tuple[Aspect, ...] = ()
    sources: tuple[str, ...] = ()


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
    """一条成长路线（标准途径、外神恩赐或受箓传承）。sequences 按九到零排列。

    恩赐与受箓的"序列"即对应层级；practice_source 不为空时，实践情境
    引用该标准途径的同序列情境（受箓复用标准内容）。
    """

    id: str
    name: str
    group: str
    color: str
    glyph: str
    theme: str
    playstyle: str
    sequences: tuple[Sequence, ...]
    throne_project: str | None = None
    entry_jobs: tuple[str, ...] = ()
    kind: PathwayKind = PathwayKind.STANDARD
    provider: str = ""
    components: tuple[str, ...] = ()
    practice_source: str | None = None

    def sequence(self, number: int) -> Sequence:
        """按序列数取序列条目。"""
        for item in self.sequences:
            if item.number == number:
                return item
        raise KeyError(f"{self.name} 没有序列 {number}")
