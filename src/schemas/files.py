"""数据文件的形状：每个 TOML 文件对应其中一种，内容库按目录选择。"""

from dataclasses import dataclass

from schemas.history import Era, Event
from schemas.pathways import OuterDeity, Pathway, PathwayGroup, Sefirah
from schemas.people import Person
from schemas.things import Artifact, Creature, Term
from schemas.world import Faction, Location, WorldMap


@dataclass(frozen=True, slots=True)
class PathwayFile:
    """pathways/ 下每个文件写一条途径。"""

    pathway: Pathway


@dataclass(frozen=True, slots=True)
class WorldFile:
    """world/ 下的文件：途径组、源质、外神、纪元、地图。"""

    groups: tuple[PathwayGroup, ...] = ()
    sefirot: tuple[Sefirah, ...] = ()
    deities: tuple[OuterDeity, ...] = ()
    eras: tuple[Era, ...] = ()
    maps: tuple[WorldMap, ...] = ()


@dataclass(frozen=True, slots=True)
class EntryFile:
    """其余目录下的文件：可以混写人物、势力、地点、事件、物品、生物与术语。"""

    people: tuple[Person, ...] = ()
    factions: tuple[Faction, ...] = ()
    locations: tuple[Location, ...] = ()
    events: tuple[Event, ...] = ()
    artifacts: tuple[Artifact, ...] = ()
    creatures: tuple[Creature, ...] = ()
    terms: tuple[Term, ...] = ()
