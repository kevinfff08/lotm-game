"""序列之上：源质、兼容关系（设计第十六、十七、十八篇）。"""

import enum
from dataclasses import dataclass


class Relation(enum.StrEnum):
    """两条成长路线之间的关系。"""

    ADJACENT = "资料支持相邻"
    COMPATIBLE = "资料支持兼容"
    CONFLICT = "具体能力冲突"
    REPELLED = "已证实排斥"
    UNKNOWN = "资料不足"


@dataclass(frozen=True, slots=True)
class Compatibility:
    """一对成长路线的关系（对称）；未登记的成对默认资料不足。"""

    a: str
    b: str
    relation: Relation
    note: str = ""
    conflicting_abilities: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Sefirah:
    """一个源质或外部源质资源包。group 为对应相邻组（外部包为空）。"""

    id: str
    name: str
    old_one: str
    description: str
    location: str
    holder: str
    will: int
    group: str | None = None
    provider: str | None = None
    sealed: bool = True
    contest_project: str | None = None
    ascension_project: str | None = None
