"""途径一侧的条目：途径与序列、相邻途径组、源质、外神。

正文字段可以用 [[名称]] 或 [[名称|显示文字]] 链接其他条目；
空字符串和空列表表示原著未写，界面显示为“未知”。
"""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Ability:
    """序列的一项能力。"""

    name: str
    text: str


@dataclass(frozen=True, slots=True)
class Potion:
    """魔药配方：主材料、辅助材料与补充说明。"""

    main: tuple[str, ...] = ()
    auxiliary: tuple[str, ...] = ()
    text: str = ""


@dataclass(frozen=True, slots=True)
class Sequence:
    """途径中的一个序列；number 为 9 到 0。"""

    number: int
    name: str
    other_names: tuple[str, ...] = ()
    summary: str = ""
    abilities: tuple[Ability, ...] = ()
    potion: Potion = field(default_factory=Potion)
    ritual: str = ""
    acting: str = ""
    text: str = ""


@dataclass(frozen=True, slots=True)
class Pathway:
    """一条神之途径。emblem 是 web/assets/pathways 下的徽记文件名（不含扩展名）。"""

    name: str
    emblem: str
    group: str
    summary: str
    sequences: tuple[Sequence, ...]
    other_names: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PathwayGroup:
    """相邻途径组；order 决定在途径总览中的排列顺序。"""

    name: str
    order: int
    summary: str
    sefirah: str = ""
    other_names: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Sefirah:
    """源质。"""

    name: str
    summary: str
    other_names: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Boon:
    """外神给予信徒的一种恩赐或力量。"""

    name: str
    text: str


@dataclass(frozen=True, slots=True)
class OuterDeity:
    """外神，以及原著写到的恩赐。"""

    name: str
    summary: str
    other_names: tuple[str, ...] = ()
    boons: tuple[Boon, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()
