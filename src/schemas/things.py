"""物品、生物与术语条目。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Artifact:
    """封印物、神奇物品等；grade 写编号或等级，如“0-08”。"""

    name: str
    kind: str
    summary: str
    other_names: tuple[str, ...] = ()
    grade: str = ""
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Creature:
    """非凡生物；正文写明哪些部位是哪种魔药的材料。"""

    name: str
    kind: str
    summary: str
    other_names: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Term:
    """术语。"""

    name: str
    summary: str
    other_names: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()
