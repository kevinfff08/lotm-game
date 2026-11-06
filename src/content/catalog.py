"""条目目录：给每个条目编号，按名称与别名查找，解析正文链接并统计反向提及。

正文用 [[名称]] 或 [[名称|显示文字]] 链接其他条目。名称先按正式名称查找，再按别名查找；
序列还可以写成“途径名/序列名”或“途径名/序列9”来消除歧义。
"""

import re
from collections import defaultdict
from collections.abc import Iterable

from schemas.history import Era, Event
from schemas.library import Entry, EntryRef, Kind, Library, Payload, Segment
from schemas.pathways import OuterDeity, Pathway, PathwayGroup, Sefirah, Sequence
from schemas.people import Person
from schemas.things import Artifact, Creature, Term
from schemas.world import Faction, Location

LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]+))?\]\]")


class Catalog:
    """全部条目的目录；构造后只读。"""

    def __init__(self, library: Library) -> None:
        self.library = library
        self._entries: dict[EntryRef, Entry] = {}
        self._primary: dict[str, list[EntryRef]] = defaultdict(list)
        self._alias: dict[str, list[EntryRef]] = defaultdict(list)
        for entry in _entries(library):
            self._entries[entry.ref] = entry
            # 序列名只作别名：同名的人物、地点等正式条目优先
            names = self._alias if entry.ref.kind is Kind.SEQUENCE else self._primary
            names[entry.title].append(entry.ref)
            for name in entry.other_names:
                self._alias[name].append(entry.ref)
        for pathway in library.pathways:
            for sequence in pathway.sequences:
                ref = EntryRef(Kind.SEQUENCE, pathway.name, sequence.number)
                self._primary[f"{pathway.name}/序列{sequence.number}"].append(ref)
                for name in (sequence.name, *sequence.other_names):
                    if name:
                        self._primary[f"{pathway.name}/{name}"].append(ref)
        self._mentions: dict[EntryRef, set[EntryRef]] = defaultdict(set)
        for entry in self._entries.values():
            for text in self.prose(entry.ref):
                for target, _label in self.links(text):
                    resolved = self.resolve(target)
                    if resolved is not None and resolved != entry.ref:
                        self._mentions[resolved].add(entry.ref)

    def entries(self) -> tuple[Entry, ...]:
        """全部条目，按数据文件中的顺序。"""
        return tuple(self._entries.values())

    def get(self, ref: EntryRef) -> Entry:
        """按引用取条目；不存在时抛出 KeyError。"""
        return self._entries[ref]

    def has(self, ref: EntryRef) -> bool:
        """引用是否存在。"""
        return ref in self._entries

    def candidates(self, name: str) -> tuple[EntryRef, ...]:
        """名称可能指向的全部条目：正式名称优先，没有时再看别名；
        别名同时指向序列与其他条目时（如“愚者”既是序列名又是人物的称号），取其他条目。"""
        found = list(
            dict.fromkeys(self._primary.get(name) or self._alias.get(name) or [])
        )
        others = [ref for ref in found if ref.kind is not Kind.SEQUENCE]
        if len(found) > 1 and others:
            found = others
        return tuple(found)

    def resolve(self, name: str) -> EntryRef | None:
        """名称唯一对应的条目；找不到或有歧义时返回 None。"""
        found = self.candidates(name)
        return found[0] if len(found) == 1 else None

    def resolve_kind(self, name: str, kind: Kind) -> EntryRef | None:
        """按指定类别查找名称（结构化字段用）；同类别中唯一时返回。"""
        found = [ref for ref in self.candidates(name) if ref.kind is kind]
        if not found:
            found = [ref for ref in self._alias.get(name, []) if ref.kind is kind]
        unique = list(dict.fromkeys(found))
        return unique[0] if len(unique) == 1 else None

    def links(self, text: str) -> list[tuple[str, str]]:
        """正文中的全部链接：(目标名称, 显示文字)。"""
        return [
            (match.group(1).strip(), (match.group(2) or match.group(1)).strip())
            for match in LINK.finditer(text)
        ]

    def segments(self, text: str) -> tuple[Segment, ...]:
        """把正文切成文字段与链接段；无法解析的链接按普通文字显示。"""
        parts: list[Segment] = []
        cursor = 0
        for match in LINK.finditer(text):
            if match.start() > cursor:
                parts.append(Segment(text[cursor : match.start()]))
            label = (match.group(2) or match.group(1)).strip()
            parts.append(Segment(label, self.resolve(match.group(1).strip())))
            cursor = match.end()
        if cursor < len(text):
            parts.append(Segment(text[cursor:]))
        return tuple(parts)

    def mentions(self, ref: EntryRef) -> tuple[EntryRef, ...]:
        """正文中链接到 ref 的条目。"""
        return tuple(sorted(self._mentions.get(ref, ())))

    def prose(self, ref: EntryRef) -> tuple[str, ...]:
        """条目中所有可以写链接的文字字段。"""
        return tuple(text for text in _prose(self._entries[ref].payload) if text)


def _entries(library: Library) -> Iterable[Entry]:
    for pathway in library.pathways:
        yield _entry(Kind.PATHWAY, pathway.name, pathway, pathway.other_names)
        for sequence in pathway.sequences:
            yield Entry(
                EntryRef(Kind.SEQUENCE, pathway.name, sequence.number),
                sequence.name or f"序列{sequence.number}",
                sequence.other_names,
                sequence.summary,
                sequence,
            )
    for group in library.groups:
        yield _entry(Kind.GROUP, group.name, group, group.other_names)
    simple: list[tuple[Kind, Iterable[Payload]]] = [
        (Kind.SEFIRAH, library.sefirot),
        (Kind.DEITY, library.deities),
        (Kind.PERSON, library.people),
        (Kind.FACTION, library.factions),
        (Kind.LOCATION, library.locations),
        (Kind.ERA, library.eras),
        (Kind.EVENT, library.events),
        (Kind.ARTIFACT, library.artifacts),
        (Kind.CREATURE, library.creatures),
        (Kind.TERM, library.terms),
    ]
    for kind, items in simple:
        for item in items:
            assert not isinstance(item, Sequence)
            yield _entry(kind, item.name, item, item.other_names)


def _entry(kind: Kind, name: str, payload: Payload, aliases: tuple[str, ...]) -> Entry:
    summary = "" if isinstance(payload, Sequence) else payload.summary
    return Entry(EntryRef(kind, name), name, aliases, summary, payload)


def _prose(payload: Payload) -> list[str]:
    match payload:
        case Sequence():
            return [
                payload.summary,
                payload.ritual,
                payload.acting,
                payload.text,
                payload.potion.text,
                *payload.potion.main,
                *payload.potion.auxiliary,
                *(ability.text for ability in payload.abilities),
            ]
        case Person():
            return [
                payload.summary,
                payload.status,
                payload.text,
                *(item.text for item in payload.identities),
                *(item.text for item in payload.advancements),
                *(section.text for section in payload.biography),
            ]
        case OuterDeity():
            return [payload.summary, payload.text, *(b.text for b in payload.boons)]
        case (
            Pathway()
            | PathwayGroup()
            | Sefirah()
            | Faction()
            | Location()
            | Era()
            | Event()
            | Artifact()
            | Creature()
            | Term()
        ):
            return [payload.summary, payload.text]
