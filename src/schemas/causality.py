"""特殊因果的内容规格与运行时记录（设计第十九篇）。"""

from dataclasses import dataclass, field

from schemas.stats import Stat


@dataclass(frozen=True, slots=True)
class LoopSpec:
    """构建一个环：循环次数与每次复位的状态量。"""

    name: str
    cycles: int
    resets: tuple[Stat, ...] = (Stat.LIFE, Stat.SPIRITUALITY)


@dataclass(frozen=True, slots=True)
class SealSpec:
    """体内封印或寄居意识：被封印者、每日泄露的负荷、人性侵蚀与污染。"""

    id: str
    name: str
    leak_load: int = 0
    leak_humanity: int = 0
    pollution: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class LoopState:
    """正在维持的环。"""

    name: str
    cycles_left: int
    snapshot: dict[Stat, int] = field(default_factory=dict)
    started_day: int = 0


@dataclass(slots=True)
class SealState:
    """体内存在的封印或寄居意识。"""

    name: str
    leak_load: int = 0
    leak_humanity: int = 0
    pollution: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class CausalityRecord:
    """一条特殊因果记录：发生日、类别与说明。"""

    day: int
    kind: str
    text: str


@dataclass(slots=True)
class CausalityState:
    """角色身上的特殊因果：命运片段、替身、环、封印与记录。"""

    fragments: int = 0
    doubles: int = 0
    loop: LoopState | None = None
    seals: dict[str, SealState] = field(default_factory=dict)
    records: list[CausalityRecord] = field(default_factory=list)
