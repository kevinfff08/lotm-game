"""内容校验：一次列出全部问题——重名、指向不存在条目的引用、有歧义的链接、
日期写法、序列编号、途径组、缺失或多余的图片、正文中的英文。"""

import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from content.catalog import Catalog
from schemas.library import Kind
from schemas.people import Person

LATIN = re.compile(r"[A-Za-z]{2,}")
DATE = re.compile(r"^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$")
SEQUENCE_NUMBERS = list(range(9, -1, -1))
EMBLEM_DIR = "assets/pathways"
MAP_DIR = "assets/maps"


class ContentChecker:
    """对目录做全部检查；web_root 是界面页面所在目录，用于核对图片。"""

    def __init__(self, catalog: Catalog, web_root: Path) -> None:
        self._catalog = catalog
        self._web = web_root

    def problems(self) -> list[str]:
        """全部问题的说明，没有问题时为空列表。"""
        found: list[str] = []
        found += self._duplicates()
        found += self._pathways()
        found += self._people()
        found += self._world()
        found += self._history()
        found += self._links()
        found += self._images()
        found += self._latin()
        return found

    def summary(self) -> str:
        """各类条目的数量。"""
        counts = Counter(entry.ref.kind for entry in self._catalog.entries())
        return "，".join(f"{kind.value} {counts[kind]}" for kind in Kind)

    def _duplicates(self) -> list[str]:
        # 重名条目在目录中会互相覆盖，所以直接数内容库里的名称
        library = self._catalog.library
        groups: list[Iterable[str]] = [
            (item.name for item in library.pathways),
            (item.name for item in library.groups),
            (item.name for item in library.sefirot),
            (item.name for item in library.deities),
            (item.name for item in library.people),
            (item.name for item in library.factions),
            (item.name for item in library.locations),
            (item.name for item in library.eras),
            (item.name for item in library.events),
            (item.name for item in library.artifacts),
            (item.name for item in library.creatures),
            (item.name for item in library.terms),
        ]
        titles = Counter(name for names in groups for name in names)
        return [f"名称重复：{name}" for name, count in titles.items() if count > 1]

    def _ref(self, where: str, name: str, *kinds: Kind) -> list[str]:
        if not name:
            return []
        if any(self._catalog.resolve_kind(name, kind) for kind in kinds):
            return []
        wanted = "或".join(kind.value for kind in kinds)
        return [f"{where}：找不到{wanted}“{name}”"]

    def _date(self, where: str, date: str) -> list[str]:
        if date and not DATE.match(date):
            return [f"{where}：日期“{date}”应写作 YYYY、YYYY-MM 或 YYYY-MM-DD"]
        return []

    def _pathways(self) -> list[str]:
        found: list[str] = []
        library = self._catalog.library
        for pathway in library.pathways:
            where = f"途径“{pathway.name}”"
            numbers = [sequence.number for sequence in pathway.sequences]
            if numbers != SEQUENCE_NUMBERS:
                found.append(f"{where}：序列应依次为 9 到 0，实际为 {numbers}")
            emblem = self._web / EMBLEM_DIR / f"{pathway.emblem}.png"
            if not emblem.exists():
                found.append(f"{where}：缺少徽记图片 {emblem.name}")
            if not pathway.group:
                found.append(f"{where}：没有写途径组")
            found += self._ref(where, pathway.group, Kind.GROUP)
        for group in library.groups:
            found += self._ref(f"途径组“{group.name}”", group.sefirah, Kind.SEFIRAH)
        return found

    def _people(self) -> list[str]:
        found: list[str] = []
        for person in self._catalog.library.people:
            found += self._person(person)
        return found

    def _person(self, person: Person) -> list[str]:
        where = f"人物“{person.name}”"
        found: list[str] = []
        if not person.books:
            found.append(f"{where}：没有写出场作品")
        if person.core and not person.biography:
            found.append(f"{where}：核心人物缺少传记")
        for step in person.advancements:
            found += self._ref(where, step.pathway, Kind.PATHWAY)
            if step.sequence not in SEQUENCE_NUMBERS:
                found.append(f"{where}：序列 {step.sequence} 超出 0 到 9")
            found += self._date(where, step.date)
            found += self._ref(where, step.place, Kind.LOCATION)
            found += self._ref(where, step.event, Kind.EVENT)
        for item in person.affiliations:
            # 所属势力也可以是城邦或国家（地点条目）
            found += self._ref(where, item.faction, Kind.FACTION, Kind.LOCATION)
        for relation in person.relations:
            found += self._ref(where, relation.person, Kind.PERSON)
        return found

    def _world(self) -> list[str]:
        found: list[str] = []
        library = self._catalog.library
        for faction in library.factions:
            where = f"势力“{faction.name}”"
            found += self._ref(where, faction.deity, Kind.PERSON, Kind.DEITY)
            found += self._refs(where, faction.pathways, Kind.PATHWAY)
            found += self._refs(where, faction.locations, Kind.LOCATION)
            found += self._refs(
                where, (item.faction for item in faction.relations), Kind.FACTION
            )
        maps = {item.name for item in library.maps}
        parents = {item.name: item.parent for item in library.locations}
        for location in library.locations:
            where = f"地点“{location.name}”"
            found += self._ref(where, location.parent, Kind.LOCATION)
            if _cycles(location.name, parents):
                found.append(f"{where}：上级地点形成循环")
            for pin in location.pins:
                if pin.map not in maps:
                    found.append(f"{where}：找不到地图“{pin.map}”")
                if not (0 <= pin.x <= 1 and 0 <= pin.y <= 1):
                    found.append(f"{where}：地图坐标应在 0 到 1 之间")
        for creature in library.creatures:
            found += self._refs(
                f"生物“{creature.name}”", creature.locations, Kind.LOCATION
            )
        return found

    def _history(self) -> list[str]:
        found: list[str] = []
        for event in self._catalog.library.events:
            where = f"事件“{event.name}”"
            found += self._ref(where, event.era, Kind.ERA)
            found += self._date(where, event.date)
            found += self._refs(where, event.locations, Kind.LOCATION)
            found += self._refs(
                where, (item.person for item in event.people), Kind.PERSON
            )
            found += self._refs(where, event.factions, Kind.FACTION)
            found += self._refs(where, event.artifacts, Kind.ARTIFACT)
        return found

    def _refs(self, where: str, names: Iterable[str], kind: Kind) -> list[str]:
        return [problem for name in names for problem in self._ref(where, name, kind)]

    def _links(self) -> list[str]:
        found: list[str] = []
        for entry in self._catalog.entries():
            for text in self._catalog.prose(entry.ref):
                for target, _label in self._catalog.links(text):
                    options = self._catalog.candidates(target)
                    where = f"{entry.ref.kind.value}“{entry.title}”"
                    if not options:
                        found.append(f"{where}：链接[[{target}]]找不到条目")
                    elif len(options) > 1:
                        found.append(f"{where}：链接[[{target}]]有歧义")
        return found

    def _latin(self) -> list[str]:
        found: list[str] = []
        for entry in self._catalog.entries():
            texts = [entry.title, *entry.other_names, *self._catalog.prose(entry.ref)]
            sources = getattr(entry.payload, "sources", ())
            for text in [*texts, *sources]:
                match = LATIN.search(text)
                if match:
                    where = f"{entry.ref.kind.value}“{entry.title}”"
                    found.append(f"{where}：含有英文“{match.group(0)}”")
                    break
        return found

    def _images(self) -> list[str]:
        found: list[str] = []
        library = self._catalog.library
        emblems = {pathway.emblem for pathway in library.pathways}
        for path in sorted((self._web / EMBLEM_DIR).glob("*.png")):
            if path.stem not in emblems:
                found.append(f"徽记 {path.name} 没有途径使用")
        images = {item.image for item in library.maps}
        for name in sorted(images):
            if not (self._web / MAP_DIR / name).exists():
                found.append(f"缺少地图图片 {name}")
        map_dir = self._web / MAP_DIR
        if map_dir.exists():
            for path in sorted(map_dir.iterdir()):
                if path.name not in images:
                    found.append(f"地图图片 {path.name} 没有地图使用")
        return found


def _cycles(start: str, parents: dict[str, str]) -> bool:
    seen = {start}
    current = parents.get(start, "")
    while current:
        if current in seen:
            return True
        seen.add(current)
        current = parents.get(current, "")
    return False
