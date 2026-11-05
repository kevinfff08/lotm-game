"""人物条目：身份、晋升历程、所属势力、人物关系与传记。

日期字段 date 的写法为 YYYY、YYYY-MM 或 YYYY-MM-DD，原著写到哪一级就记到哪一级；
when 是给读者看的时间说明（如“1350年夏”“第四纪元末”），二者至少写一个，都空表示未知。
"""

from dataclasses import dataclass
from typing import Literal

type Book = Literal["诡秘之主", "宿命之环"]


@dataclass(frozen=True, slots=True)
class Identity:
    """人物用过的身份或化名。"""

    name: str
    text: str = ""


@dataclass(frozen=True, slots=True)
class Advancement:
    """一次服食魔药或晋升；pathway 为途径条目名称，sequence 为 9 到 0。"""

    pathway: str
    sequence: int
    date: str = ""
    when: str = ""
    place: str = ""
    event: str = ""
    text: str = ""


@dataclass(frozen=True, slots=True)
class Affiliation:
    """在某个势力中的身份；period 写起止时间说明。"""

    faction: str
    role: str = ""
    period: str = ""


@dataclass(frozen=True, slots=True)
class Relation:
    """与另一个人物的关系。"""

    person: str
    relation: str


@dataclass(frozen=True, slots=True)
class Section:
    """传记中的一节。"""

    title: str
    text: str


@dataclass(frozen=True, slots=True)
class Person:
    """人物；core 为核心人物，写有详细传记。"""

    name: str
    books: tuple[Book, ...]
    summary: str
    other_names: tuple[str, ...] = ()
    core: bool = False
    status: str = ""
    identities: tuple[Identity, ...] = ()
    advancements: tuple[Advancement, ...] = ()
    affiliations: tuple[Affiliation, ...] = ()
    relations: tuple[Relation, ...] = ()
    biography: tuple[Section, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()
