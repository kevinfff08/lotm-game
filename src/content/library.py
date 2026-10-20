"""内容库：加载全部内容文件，合并为按编号索引的只读库。"""

from collections.abc import Callable, Iterable
from pathlib import Path

from foundation.typed_toml import TypedTomlReader
from schemas.behavior import BehaviorTag
from schemas.beyond import Compatibility, Sefirah
from schemas.content import ContentBundle
from schemas.endings import Background, Ending, LegacyPerk
from schemas.events import Event
from schemas.factions import Faction, Npc
from schemas.materials import Formula, Material
from schemas.pathways import Pathway, PathwayGroup, Sequence
from schemas.projects import ProjectTemplate
from schemas.world import Job, Location, Residence, Route

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"


class ContentError(ValueError):
    """内容数据不合法；problems 列出全部问题。"""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("内容数据有误：\n" + "\n".join(f"- {p}" for p in problems))
        self.problems = problems


class ContentLibrary:
    """合并后的全部内容，按编号索引。"""

    def __init__(self, bundles: Iterable[ContentBundle]) -> None:
        problems: list[str] = []
        merged = list(bundles)
        self.tags: dict[str, BehaviorTag] = _index(
            (t for b in merged for t in b.tags), lambda t: t.name, "行为标签", problems
        )
        self.groups: dict[str, PathwayGroup] = _index(
            (g for b in merged for g in b.groups), lambda g: g.id, "相邻组", problems
        )
        self.pathways: dict[str, Pathway] = _index(
            (p for b in merged for p in b.pathways), lambda p: p.id, "途径", problems
        )
        self.events: dict[str, Event] = _index(
            (e for b in merged for e in b.events), lambda e: e.id, "事件", problems
        )
        self.materials: dict[str, Material] = _index(
            (m for b in merged for m in b.materials), lambda m: m.id, "材料", problems
        )
        self.formulas: dict[str, Formula] = _index(
            (f for b in merged for f in b.formulas), lambda f: f.id, "配方", problems
        )
        self.locations: dict[str, Location] = _index(
            (x for b in merged for x in b.locations), lambda x: x.id, "地点", problems
        )
        self.routes: tuple[Route, ...] = tuple(r for b in merged for r in b.routes)
        self.jobs: dict[str, Job] = _index(
            (j for b in merged for j in b.jobs), lambda j: j.id, "职业", problems
        )
        self.residences: dict[str, Residence] = _index(
            (r for b in merged for r in b.residences), lambda r: r.id, "住所", problems
        )
        self.factions: dict[str, Faction] = _index(
            (f for b in merged for f in b.factions), lambda f: f.id, "势力", problems
        )
        self.npcs: dict[str, Npc] = _index(
            (n for b in merged for n in b.npcs), lambda n: n.id, "人物", problems
        )
        self.projects: dict[str, ProjectTemplate] = _index(
            (p for b in merged for p in b.projects), lambda p: p.id, "项目", problems
        )
        self.endings: dict[str, Ending] = _index(
            (e for b in merged for e in b.endings), lambda e: e.id, "结局", problems
        )
        self.backgrounds: dict[str, Background] = _index(
            (x for b in merged for x in b.backgrounds), lambda x: x.id, "背景", problems
        )
        self.perks: dict[str, LegacyPerk] = _index(
            (x for b in merged for x in b.perks), lambda x: x.id, "传承", problems
        )
        self.compatibilities: tuple[Compatibility, ...] = tuple(
            c for b in merged for c in b.compatibilities
        )
        self.sefirot: dict[str, Sefirah] = _index(
            (x for b in merged for x in b.sefirot), lambda x: x.id, "源质", problems
        )
        if problems:
            raise ContentError(problems)

    @classmethod
    def load(cls, directory: Path = DEFAULT_DATA_DIR) -> ContentLibrary:
        """读取目录下（含子目录）全部 .toml 内容文件。"""
        reader = TypedTomlReader()
        paths = sorted(directory.rglob("*.toml"))
        return cls(reader.load_file(path, ContentBundle) for path in paths)

    def sequence(self, pathway: str, number: int) -> Sequence:
        """取某途径的某个序列条目。"""
        return self.pathways[pathway].sequence(number)

    def practices_for(self, pathway: str, number: int) -> tuple[Event, ...]:
        """取某序列的全部实践情境。"""
        return tuple(self.events[i] for i in self.sequence(pathway, number).practices)


def _index[T](
    items: Iterable[T],
    key: Callable[[T], str],
    label: str,
    problems: list[str],
) -> dict[str, T]:
    result: dict[str, T] = {}
    for item in items:
        name = key(item)
        if name in result:
            problems.append(f"{label}编号重复：{name}")
        result[name] = item
    return result
