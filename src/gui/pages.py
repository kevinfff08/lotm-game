"""条目页：按条目类别把数据与反向关系整理成页面的区块列表。

区块类型：text 正文、facts 要点、table 表格、sequences 序列阶梯、ladder 晋升阶梯、
minimap 小地图、links 链接列表、group 分组。带标题的区块在页面上是一个小节；
group 把几个区块收在同一个小节标题下，组内区块的标题降一级显示。
空字段在页面上显示为“未知”。
"""

from collections import defaultdict

from content.catalog import Catalog
from content.relations import Relations
from gui.rich import Json, RichText, Segments
from schemas.history import Era, Event
from schemas.library import Entry, EntryRef, Kind
from schemas.pathways import OuterDeity, Pathway, PathwayGroup, Sefirah, Sequence
from schemas.people import Person
from schemas.things import Artifact, Creature, Term
from schemas.world import Faction, Location

UNKNOWN = "未知"


class PageBuilder:
    """生成条目页的数据。"""

    def __init__(self, catalog: Catalog, relations: Relations, rich: RichText) -> None:
        self._catalog = catalog
        self._rel = relations
        self._rich = rich

    def build(self, ref: EntryRef) -> Json:
        """条目页；序列条目打开所属途径页，并给出要定位的序列。"""
        anchor = ref.sequence if ref.kind is Kind.SEQUENCE else -1
        if ref.kind is Kind.SEQUENCE:
            ref = EntryRef(Kind.PATHWAY, ref.name)
        entry = self._catalog.get(ref)
        page: Json = {
            "ref": self._rich.ref(ref),
            "kind": ref.kind.value,
            "title": entry.title,
            "other_names": list(entry.other_names),
            "summary": self._rich.segments(entry.summary),
            "anchor": anchor,
            "blocks": [block for block in self._blocks(entry) if block],
        }
        if isinstance(entry.payload, Pathway):
            page["emblem"] = entry.payload.emblem
        return page

    def _blocks(self, entry: Entry) -> list[Json]:
        payload = entry.payload
        match payload:
            case Pathway():
                blocks = self._pathway(payload)
            case Person():
                blocks = self._person(entry.ref, payload)
            case Faction():
                blocks = self._faction(entry.ref, payload)
            case Location():
                blocks = self._location(entry.ref, payload)
            case Event():
                blocks = self._event(payload)
            case Era():
                blocks = [self._text("", payload.text), self._event_table(entry.ref)]
            case PathwayGroup():
                blocks = self._group(entry.ref, payload)
            case Sefirah():
                blocks = [
                    self._text("", payload.text),
                    self._ref_list("对应的途径组", self._rel.groups_of[entry.ref]),
                ]
            case OuterDeity():
                blocks = [self._text("", payload.text), self._boons(payload)]
            case Artifact():
                blocks = [
                    self._facts(
                        [("类别", payload.kind), ("编号与等级", payload.grade)]
                    ),
                    self._text("", payload.text),
                    self._event_table(entry.ref),
                ]
            case Creature():
                blocks = [
                    self._facts([("类别", payload.kind)]),
                    self._names("栖息地", payload.locations, Kind.LOCATION),
                    self._text("", payload.text),
                ]
            case Term() | Sequence():
                blocks = [self._text("", payload.text)]
        sources = getattr(payload, "sources", ())
        return [*blocks, self._mentions(entry.ref), self._sources(sources)]

    # ── 通用区块 ─────────────────────────────────────────────

    def _text(self, title: str, text: str, unknown: bool = False) -> Json:
        if not text.strip():
            if not unknown:
                return {}
            return {"type": "text", "title": title, "paras": [[{"t": UNKNOWN}]]}
        return {"type": "text", "title": title, "paras": self._rich.paragraphs(text)}

    def _facts(self, rows: list[tuple[str, str]], linked: bool = False) -> Json:
        values = [
            {
                "label": label,
                "value": self._rich.segments(value) if linked else [{"t": value}],
            }
            for label, value in rows
            if value
        ]
        return {"type": "facts", "rows": values} if values else {}

    def _fact_segments(self, rows: list[tuple[str, Segments]]) -> Json:
        values = [{"label": label, "value": value} for label, value in rows if value]
        return {"type": "facts", "rows": values} if values else {}

    def _table(
        self, title: str, columns: list[str], rows: list[list[Segments]]
    ) -> Json:
        if not rows:
            return {}
        # 整列都没写的列不显示；其余没写的格子显示“未知”
        keep = [i for i in range(len(columns)) if any(row[i] for row in rows)]
        return {
            "type": "table",
            "title": title,
            "columns": [columns[i] for i in keep],
            "rows": [[row[i] or [{"t": UNKNOWN}] for i in keep] for row in rows],
        }

    def _grouped(self, title: str, blocks: list[Json]) -> Json:
        filled = [block for block in blocks if block]
        return {"type": "group", "title": title, "blocks": filled} if filled else {}

    def _ref_list(self, title: str, refs: list[EntryRef]) -> Json:
        if not refs:
            return {}
        return {
            "type": "links",
            "title": title,
            "items": [self._rich.link(ref) for ref in refs],
        }

    def _names(self, title: str, names: tuple[str, ...], kind: Kind) -> Json:
        if not names:
            return {}
        return {
            "type": "links",
            "title": title,
            "items": [self._rich.name(n, kind) for n in names],
        }

    def _mentions(self, ref: EntryRef) -> Json:
        grouped: dict[Kind, list[EntryRef]] = defaultdict(list)
        for source in self._catalog.mentions(ref):
            grouped[source.kind].append(source)
        items = [
            self._rich.link(source) for kind in Kind for source in grouped.get(kind, [])
        ]
        return (
            {"type": "links", "title": "提及本条目的条目", "items": items}
            if items
            else {}
        )

    def _sources(self, sources: tuple[str, ...]) -> Json:
        if not sources:
            return {}
        return {"type": "sources", "title": "出处", "items": list(sources)}

    def _plain(self, text: str) -> Segments:
        return [{"t": text}] if text else []

    # ── 途径 ─────────────────────────────────────────────────

    def _pathway(self, pathway: Pathway) -> list[Json]:
        group = self._rel.find(pathway.group, Kind.GROUP)
        sefirah: Segments = []
        if group is not None:
            payload = self._catalog.get(group).payload
            if isinstance(payload, PathwayGroup) and payload.sefirah:
                sefirah = self._rich.name(payload.sefirah, Kind.SEFIRAH)
        factions = self._rel.factions_of[EntryRef(Kind.PATHWAY, pathway.name)]
        siblings = [
            ref
            for ref in (self._rel.pathways_of[group] if group else [])
            if ref.name != pathway.name
        ]
        return [
            self._fact_segments(
                [
                    ("途径组", self._rich.name(pathway.group, Kind.GROUP)),
                    ("源质", sefirah),
                    (
                        "相邻途径",
                        self._join([self._rich.link(ref) for ref in siblings]),
                    ),
                    (
                        "掌握该途径的势力",
                        self._join(
                            [self._rich.name(f.name, Kind.FACTION) for f in factions]
                        ),
                    ),
                ]
            ),
            self._text("", pathway.text),
            {
                "type": "sequences",
                "items": [self._sequence(pathway, item) for item in pathway.sequences],
            },
        ]

    def _sequence(self, pathway: Pathway, sequence: Sequence) -> Json:
        ref = EntryRef(Kind.SEQUENCE, pathway.name, sequence.number)
        abilities: list[Json] = [
            {
                "type": "text",
                "title": ability.name,
                "paras": self._rich.paragraphs(ability.text),
            }
            for ability in sequence.abilities
        ]
        potion = sequence.potion
        holders = [
            [
                self._rich.name(person.name, Kind.PERSON),
                self._plain(self._rich.when(step.date, step.when)),
                self._rich.name(step.place, Kind.LOCATION),
            ]
            for person, step in self._rel.holders[ref]
            if step.sequence == sequence.number
        ]
        return {
            "number": sequence.number,
            "title": sequence.name or UNKNOWN,
            "other_names": list(sequence.other_names),
            "ref": self._rich.ref(ref),
            "summary": self._rich.segments(sequence.summary),
            "blocks": [
                block
                for block in [
                    self._grouped("能力", abilities)
                    or self._text("能力", "", unknown=True),
                    self._grouped(
                        "魔药配方",
                        [
                            self._potion_block(potion.main, "主材料"),
                            self._potion_block(potion.auxiliary, "辅助材料"),
                            self._text("配方说明", potion.text),
                        ],
                    )
                    or self._text("魔药配方", "", unknown=True),
                    self._text(
                        "晋升仪式", sequence.ritual, unknown=sequence.number <= 4
                    ),
                    self._text("扮演法则", sequence.acting, unknown=True),
                    self._text("其他", sequence.text),
                    self._table("历任持有者", ["人物", "时间", "地点"], holders),
                ]
                if block
            ],
        }

    def _potion_block(self, items: tuple[str, ...], title: str) -> Json:
        if not items:
            return {}
        return {
            "type": "links",
            "title": title,
            "items": [self._rich.segments(i) for i in items],
        }

    def _group(self, ref: EntryRef, group: PathwayGroup) -> list[Json]:
        return [
            self._fact_segments(
                [("源质", self._rich.name(group.sefirah, Kind.SEFIRAH))]
            ),
            self._ref_list("包含的途径", self._rel.pathways_of[ref]),
            self._text("", group.text),
        ]

    def _boons(self, deity: OuterDeity) -> Json:
        blocks: list[Json] = [
            {
                "type": "text",
                "title": boon.name,
                "paras": self._rich.paragraphs(boon.text),
            }
            for boon in deity.boons
        ]
        # 原著没有写到恩赐的外神，按规则显示“未知”
        return self._grouped("恩赐", blocks) or self._text("恩赐", "", unknown=True)

    # ── 人物 ─────────────────────────────────────────────────

    def _person(self, ref: EntryRef, person: Person) -> list[Json]:
        steps = person.advancements
        ladder: Json = {
            "type": "ladder",
            "title": "晋升历程",
            "steps": [
                {
                    "seq": step.sequence,
                    "label": self._sequence_link(step.pathway, step.sequence),
                    "when": self._rich.when(step.date, step.when),
                    "place": self._rich.name(step.place, Kind.LOCATION),
                    "event": self._rich.name(step.event, Kind.EVENT),
                    "text": self._rich.segments(step.text),
                }
                for step in steps
            ],
        }
        relations = [
            [self._rich.name(item.person, Kind.PERSON), self._plain(item.relation)]
            for item in person.relations
        ]
        relations += [
            [
                self._rich.name(other.name, Kind.PERSON),
                self._plain(f"（{other.name}记为）{label}"),
            ]
            for other, label in self._rel.related_people[ref]
            if all(item.person != other.name for item in person.relations)
        ]
        casts = [
            [
                self._rich.name(event.name, Kind.EVENT),
                self._plain(self._rich.when(event.date, event.when)),
                self._plain(item.role),
            ]
            for event, item in self._rel.casts[ref]
        ]
        return [
            self._fact_segments(
                [
                    ("出场作品", self._plain("、".join(person.books))),
                    ("现状", self._rich.segments(person.status)),
                ]
            ),
            ladder if steps else {},
            self._table(
                "身份与化名",
                ["身份", "说明"],
                [
                    [self._plain(i.name), self._rich.segments(i.text)]
                    for i in person.identities
                ],
            ),
            self._table(
                "所属势力",
                ["势力", "身份", "时期"],
                [
                    [
                        self._faction_name(item.faction),
                        self._plain(item.role),
                        self._plain(item.period),
                    ]
                    for item in person.affiliations
                ],
            ),
            self._table("人物关系", ["人物", "关系"], relations),
            self._text("", person.text),
            self._grouped(
                "经历",
                [
                    self._text(section.title, section.text)
                    for section in person.biography
                ],
            ),
            self._table("参与的事件", ["事件", "时间", "作用"], casts),
        ]

    def _faction_name(self, name: str) -> Segments:
        if self._rel.find(name, Kind.FACTION) is None:
            return self._rich.name(name, Kind.LOCATION)
        return self._rich.name(name, Kind.FACTION)

    def _sequence_link(self, pathway: str, number: int) -> Segments:
        ref = self._rel.find(pathway, Kind.PATHWAY)
        if ref is None:
            return [{"t": f"{pathway}·序列{number}"}]
        target = EntryRef(Kind.SEQUENCE, ref.name, number)
        if not self._catalog.has(target):
            return [{"t": f"{pathway}·序列{number}"}]
        return self._rich.link(target)

    # ── 势力与地点 ───────────────────────────────────────────

    def _faction(self, ref: EntryRef, faction: Faction) -> list[Json]:
        relations = [
            [self._rich.name(item.faction, Kind.FACTION), self._plain(item.relation)]
            for item in faction.relations
        ]
        relations += [
            [self._rich.name(other.name, Kind.FACTION), self._plain(item.relation)]
            for other, item in self._rel.faction_links[ref]
            if all(own.faction != other.name for own in faction.relations)
        ]
        deity = self._rich.name(faction.deity, Kind.PERSON)
        if self._rel.find(faction.deity, Kind.DEITY):
            deity = self._rich.name(faction.deity, Kind.DEITY)
        return [
            self._fact_segments(
                [
                    ("类别", self._plain(faction.kind)),
                    ("信仰", deity if faction.deity else []),
                    (
                        "途径",
                        self._join(
                            [self._rich.name(n, Kind.PATHWAY) for n in faction.pathways]
                        ),
                    ),
                    (
                        "据点",
                        self._join(
                            [
                                self._rich.name(n, Kind.LOCATION)
                                for n in faction.locations
                            ]
                        ),
                    ),
                ]
            ),
            self._text("", faction.text),
            self._table(
                "成员",
                ["人物", "身份", "时期"],
                [
                    [
                        self._rich.name(person.name, Kind.PERSON),
                        self._plain(item.role),
                        self._plain(item.period),
                    ]
                    for person, item in self._rel.members[ref]
                ],
            ),
            self._table("与其他势力的关系", ["势力", "关系"], relations),
            self._event_table(ref),
        ]

    def _location(self, ref: EntryRef, location: Location) -> list[Json]:
        chain: list[Segments] = []
        parent = self._rel.find(location.parent, Kind.LOCATION)
        seen: set[EntryRef] = set()
        while parent is not None and parent not in seen:
            seen.add(parent)
            chain.insert(0, self._rich.link(parent))
            payload = self._catalog.get(parent).payload
            parent = (
                self._rel.find(payload.parent, Kind.LOCATION)
                if isinstance(payload, Location)
                else None
            )
        maps = {item.name: item for item in self._catalog.library.maps}
        minimaps = [
            {
                "type": "minimap",
                "map": {
                    "name": pin.map,
                    "image": maps[pin.map].image,
                    "credit": maps[pin.map].credit,
                },
                "x": pin.x,
                "y": pin.y,
            }
            for pin in location.pins
            if pin.map in maps
        ]
        visits = [
            [
                self._rich.name(person.name, Kind.PERSON),
                self._sequence_link(step.pathway, step.sequence),
                self._plain(self._rich.when(step.date, step.when)),
            ]
            for person, step in self._rel.advanced_at[ref]
        ]
        return [
            self._fact_segments(
                [
                    ("类别", self._plain(location.kind)),
                    ("所属", self._join(chain, " › ")),
                ]
            ),
            *minimaps,
            self._text("", location.text),
            self._ref_list(
                "下属地点",
                [EntryRef(Kind.LOCATION, c.name) for c in self._rel.children[ref]],
            ),
            self._ref_list(
                "在此的势力",
                [EntryRef(Kind.FACTION, f.name) for f in self._rel.factions_of[ref]],
            ),
            self._table(
                "所属人物",
                ["人物", "身份", "时期"],
                [
                    [
                        self._rich.name(person.name, Kind.PERSON),
                        self._plain(item.role),
                        self._plain(item.period),
                    ]
                    for person, item in self._rel.members[ref]
                ],
            ),
            self._event_table(ref),
            self._table("在此晋升", ["人物", "序列", "时间"], visits),
            self._ref_list("栖息于此的生物", self._rel.creatures_at[ref]),
        ]

    # ── 事件 ─────────────────────────────────────────────────

    def _event(self, event: Event) -> list[Json]:
        return [
            self._fact_segments(
                [
                    ("纪元", self._rich.name(event.era, Kind.ERA)),
                    ("时间", self._plain(self._rich.when(event.date, event.when))),
                    (
                        "地点",
                        self._join(
                            [self._rich.name(n, Kind.LOCATION) for n in event.locations]
                        ),
                    ),
                    (
                        "势力",
                        self._join(
                            [self._rich.name(n, Kind.FACTION) for n in event.factions]
                        ),
                    ),
                    (
                        "物品",
                        self._join(
                            [self._rich.name(n, Kind.ARTIFACT) for n in event.artifacts]
                        ),
                    ),
                ]
            ),
            self._table(
                "参与者",
                ["人物", "作用"],
                [
                    [self._rich.name(item.person, Kind.PERSON), self._plain(item.role)]
                    for item in event.people
                ],
            ),
            self._text("", event.text),
        ]

    def _event_table(self, ref: EntryRef) -> Json:
        events = self._rel.events_of[ref]
        return self._table(
            "相关事件",
            ["事件", "时间", "简介"],
            [
                [
                    self._rich.name(event.name, Kind.EVENT),
                    self._plain(self._rich.when(event.date, event.when)),
                    self._rich.segments(event.summary),
                ]
                for event in events
            ],
        )

    def _join(self, parts: list[Segments], separator: str = "、") -> Segments:
        joined: Segments = []
        for index, part in enumerate(parts):
            if index:
                joined.append({"t": separator})
            joined += part
        return joined
