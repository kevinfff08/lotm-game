"""跨局卷宗：图鉴、结局与传承资格（设计第十篇）。"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class LifeRecord:
    """一段已结束人生的摘要。"""

    name: str
    ending: str
    epitaph: str
    peak: str
    practice: bool = False


@dataclass(slots=True)
class ArchiveState:
    """跨局保存的全部认知。sequences 的元素为"途径:序列"。"""

    lives: list[LifeRecord] = field(default_factory=list)
    endings: dict[str, int] = field(default_factory=dict)
    sequences: set[str] = field(default_factory=set)
    pathways_heard: set[str] = field(default_factory=set)
    perks: set[str] = field(default_factory=set)
    codex: dict[str, dict[str, int]] = field(default_factory=dict)
