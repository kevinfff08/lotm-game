"""内容文件的顶层形状：每个 TOML 内容文件都是一个内容包，可含任意几类条目。"""

from dataclasses import dataclass

from schemas.behavior import BehaviorTag
from schemas.beyond import Compatibility, Sefirah
from schemas.endings import Background, Ending, LegacyPerk
from schemas.events import Event
from schemas.factions import Faction, Npc
from schemas.materials import Formula, Material
from schemas.pathways import Pathway, PathwayGroup
from schemas.projects import ProjectTemplate
from schemas.world import Job, Location, Residence, Route


@dataclass(frozen=True, slots=True)
class ContentBundle:
    """一个内容文件中的全部条目；未出现的类别为空。"""

    tags: tuple[BehaviorTag, ...] = ()
    groups: tuple[PathwayGroup, ...] = ()
    pathways: tuple[Pathway, ...] = ()
    events: tuple[Event, ...] = ()
    materials: tuple[Material, ...] = ()
    formulas: tuple[Formula, ...] = ()
    locations: tuple[Location, ...] = ()
    routes: tuple[Route, ...] = ()
    jobs: tuple[Job, ...] = ()
    residences: tuple[Residence, ...] = ()
    factions: tuple[Faction, ...] = ()
    npcs: tuple[Npc, ...] = ()
    projects: tuple[ProjectTemplate, ...] = ()
    endings: tuple[Ending, ...] = ()
    backgrounds: tuple[Background, ...] = ()
    perks: tuple[LegacyPerk, ...] = ()
    compatibilities: tuple[Compatibility, ...] = ()
    sefirot: tuple[Sefirah, ...] = ()
