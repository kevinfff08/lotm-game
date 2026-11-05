"""入口页：途径、人物、势力、地图、历史、物品与生物、术语七个分区的列表数据。"""

from collections import defaultdict

from content.catalog import Catalog
from content.relations import Relations
from gui.rich import Json, RichText
from schemas.history import Event
from schemas.library import EntryRef, Kind
from schemas.people import Person

UNDATED = "9999"


class SectionBuilder:
    """生成各入口页的数据。"""

    def __init__(self, catalog: Catalog, relations: Relations, rich: RichText) -> None:
        self._catalog = catalog
        self._rel = relations
        self._rich = rich
        self._builders = {
            "pathways": self._pathways,
            "people": self._people,
            "factions": self._factions,
            "map": self._map,
            "history": self._history,
            "things": self._things,
            "terms": self._terms,
        }

    def keys(self) -> tuple[str, ...]:
        """全部分区。"""
        return tuple(self._builders)

    def count(self, key: str) -> int:
        """分区内的条目数，显示在首页。"""
        library = self._catalog.library
        counts = {
            "pathways": len(library.pathways) + len(library.deities),
            "people": len(library.people),
            "factions": len(library.factions),
            "map": len(library.locations),
            "history": len(library.events),
            "things": len(library.artifacts) + len(library.creatures),
            "terms": len(library.terms),
        }
        return counts[key]

    def build(self, key: str) -> Json:
        """分区数据；未知分区抛出 ValueError。"""
        if key not in self._builders:
            raise ValueError(f"没有这个入口：{key}")
        return self._builders[key]()

    def _card(self, ref: EntryRef, note: str = "") -> Json:
        entry = self._catalog.get(ref)
        return {
            "ref": self._rich.ref(ref),
            "title": entry.title,
            "summary": self._rich.segments(entry.summary),
            "note": note,
        }

    def _pathways(self) -> Json:
        library = self._catalog.library
        groups = sorted(library.groups, key=lambda group: group.order)
        return {
            "groups": [
                {
                    **self._card(EntryRef(Kind.GROUP, group.name)),
                    "sefirah": self._rich.name(group.sefirah, Kind.SEFIRAH),
                    "pathways": [
                        {
                            **self._card(ref),
                            "emblem": next(
                                p.emblem for p in library.pathways if p.name == ref.name
                            ),
                        }
                        for ref in self._rel.pathways_of[
                            EntryRef(Kind.GROUP, group.name)
                        ]
                    ],
                }
                for group in groups
            ],
            "sefirot": [
                self._card(EntryRef(Kind.SEFIRAH, s.name)) for s in library.sefirot
            ],
            "deities": [
                self._card(EntryRef(Kind.DEITY, d.name)) for d in library.deities
            ],
        }

    def _people(self) -> Json:
        library = self._catalog.library
        return {
            "items": [self._person(person) for person in library.people],
            "books": ["诡秘之主", "宿命之环"],
            "pathways": [pathway.name for pathway in library.pathways],
            "factions": sorted(
                {
                    item.faction
                    for person in library.people
                    for item in person.affiliations
                }
            ),
        }

    def _person(self, person: Person) -> Json:
        highest = min(person.advancements, key=lambda step: step.sequence, default=None)
        pathways = list(dict.fromkeys(step.pathway for step in person.advancements))
        note = f"{highest.pathway}·序列{highest.sequence}" if highest else ""
        return {
            **self._card(EntryRef(Kind.PERSON, person.name), note),
            "books": list(person.books),
            "core": person.core,
            "pathways": pathways,
            "factions": list(
                dict.fromkeys(item.faction for item in person.affiliations)
            ),
        }

    def _factions(self) -> Json:
        grouped: dict[str, list[Json]] = defaultdict(list)
        for faction in self._catalog.library.factions:
            grouped[faction.kind].append(
                self._card(EntryRef(Kind.FACTION, faction.name))
            )
        return {
            "kinds": [{"kind": kind, "items": items} for kind, items in grouped.items()]
        }

    def _map(self) -> Json:
        library = self._catalog.library
        pins: list[Json] = []
        for location in library.locations:
            ref = EntryRef(Kind.LOCATION, location.name)
            for pin in location.pins:
                pins.append(
                    {
                        **self._card(ref, location.kind),
                        "map": pin.map,
                        "x": pin.x,
                        "y": pin.y,
                        "events": [
                            {
                                **self._card(EntryRef(Kind.EVENT, e.name)),
                                "year": _year(e),
                            }
                            for e in self._rel.events_of[ref]
                        ],
                        "factions": [
                            self._card(EntryRef(Kind.FACTION, f.name))
                            for f in self._rel.factions_of[ref]
                        ],
                    }
                )
        return {
            "maps": [
                {
                    "name": item.name,
                    "image": item.image,
                    "width": item.width,
                    "height": item.height,
                    "credit": item.credit,
                    "summary": item.summary,
                }
                for item in library.maps
            ],
            "pins": pins,
            "tree": [
                self._tree(loc.name) for loc in library.locations if not loc.parent
            ],
        }

    def _tree(self, name: str) -> Json:
        ref = EntryRef(Kind.LOCATION, name)
        return {
            **self._card(ref),
            "children": [self._tree(child.name) for child in self._rel.children[ref]],
        }

    def _history(self) -> Json:
        library = self._catalog.library
        return {
            "eras": [
                {
                    **self._card(EntryRef(Kind.ERA, era.name)),
                    "events": [
                        {
                            **self._card(
                                EntryRef(Kind.EVENT, event.name),
                                self._rich.when(event.date, event.when),
                            ),
                            "year": _year(event),
                        }
                        for event in sorted(
                            self._rel.events_of[EntryRef(Kind.ERA, era.name)],
                            key=lambda e: e.date or UNDATED,
                        )
                    ],
                }
                for era in sorted(library.eras, key=lambda era: era.order)
            ]
        }

    def _things(self) -> Json:
        library = self._catalog.library
        kinds: dict[str, list[Json]] = defaultdict(list)
        for artifact in library.artifacts:
            kinds[artifact.kind].append(
                self._card(EntryRef(Kind.ARTIFACT, artifact.name), artifact.grade)
            )
        formulas = [
            {
                **self._card(EntryRef(Kind.PATHWAY, pathway.name)),
                "rows": [
                    {
                        "ref": self._rich.ref(
                            EntryRef(Kind.SEQUENCE, pathway.name, sequence.number)
                        ),
                        "number": sequence.number,
                        "title": sequence.name or "未知",
                        "main": [
                            self._rich.segments(item) for item in sequence.potion.main
                        ],
                        "auxiliary": [
                            self._rich.segments(item)
                            for item in sequence.potion.auxiliary
                        ],
                    }
                    for sequence in pathway.sequences
                ],
            }
            for pathway in library.pathways
        ]
        return {
            "artifacts": [
                {"kind": kind, "items": items} for kind, items in kinds.items()
            ],
            "creatures": [
                self._card(EntryRef(Kind.CREATURE, c.name), c.kind)
                for c in library.creatures
            ],
            "formulas": formulas,
        }

    def _terms(self) -> Json:
        return {
            "items": [
                self._card(EntryRef(Kind.TERM, t.name))
                for t in self._catalog.library.terms
            ]
        }


def _year(event: Event) -> int | None:
    return int(event.date[:4]) if event.date else None
