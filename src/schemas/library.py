"""内容库与条目引用：读取完成的全部条目，以及指向某个条目的引用。"""

from dataclasses import dataclass
from enum import StrEnum

from schemas.history import Era, Event
from schemas.pathways import OuterDeity, Pathway, PathwayGroup, Sefirah, Sequence
from schemas.people import Person
from schemas.things import Artifact, Creature, Term
from schemas.world import Faction, Location, WorldMap


class Kind(StrEnum):
    """条目类别；值即界面上显示的类别名。"""

    PATHWAY = "途径"
    SEQUENCE = "序列"
    GROUP = "途径组"
    SEFIRAH = "源质"
    DEITY = "外神"
    PERSON = "人物"
    FACTION = "势力"
    LOCATION = "地点"
    ERA = "纪元"
    EVENT = "事件"
    ARTIFACT = "物品"
    CREATURE = "生物"
    TERM = "术语"


@dataclass(frozen=True, slots=True, order=True)
class EntryRef:
    """指向一个条目；序列条目的 name 为途径名，sequence 为序列号，其余为 -1。"""

    kind: Kind
    name: str
    sequence: int = -1


type Payload = (
    Pathway
    | Sequence
    | PathwayGroup
    | Sefirah
    | OuterDeity
    | Person
    | Faction
    | Location
    | Era
    | Event
    | Artifact
    | Creature
    | Term
)


@dataclass(frozen=True, slots=True)
class Entry:
    """目录中的一个条目：引用、显示名、别名、一句话简介与原始数据。"""

    ref: EntryRef
    title: str
    other_names: tuple[str, ...]
    summary: str
    payload: Payload


@dataclass(frozen=True, slots=True)
class Segment:
    """正文的一段：普通文字，或指向某个条目的链接（target 非空）。"""

    text: str
    target: EntryRef | None = None


@dataclass(frozen=True, slots=True)
class SearchHit:
    """一条搜索结果；只在正文里命中时，excerpt 是提到搜索词的那段文字，否则为空。"""

    ref: EntryRef
    excerpt: str = ""


@dataclass(frozen=True, slots=True)
class Library:
    """全部条目。"""

    pathways: tuple[Pathway, ...]
    groups: tuple[PathwayGroup, ...]
    sefirot: tuple[Sefirah, ...]
    deities: tuple[OuterDeity, ...]
    people: tuple[Person, ...]
    factions: tuple[Faction, ...]
    locations: tuple[Location, ...]
    maps: tuple[WorldMap, ...]
    eras: tuple[Era, ...]
    events: tuple[Event, ...]
    artifacts: tuple[Artifact, ...]
    creatures: tuple[Creature, ...]
    terms: tuple[Term, ...]
