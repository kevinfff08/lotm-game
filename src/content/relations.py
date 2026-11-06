"""反向关系：由结构化字段推出另一侧的列表，例如某个序列的历任持有者、某个势力的成员、
某个地点发生过的事件。数据只在一侧记录，另一侧在这里统一推出。"""

from collections import defaultdict

from content.catalog import Catalog
from schemas.history import Event, Participant
from schemas.library import EntryRef, Kind
from schemas.people import Advancement, Affiliation, Person
from schemas.world import Faction, FactionRelation, Location

type Holding = tuple[Person, Advancement]
type Membership = tuple[Person, Affiliation]
type Cast = tuple[Event, Participant]


class Relations:
    """按条目引用查询反向关系；构造时一次建好全部索引。"""

    def __init__(self, catalog: Catalog) -> None:
        self._catalog = catalog
        library = catalog.library
        self.holders: dict[EntryRef, list[Holding]] = defaultdict(list)
        self.members: dict[EntryRef, list[Membership]] = defaultdict(list)
        self.related_people: dict[EntryRef, list[tuple[Person, str]]] = defaultdict(
            list
        )
        self.advanced_at: dict[EntryRef, list[Holding]] = defaultdict(list)
        self.events_of: dict[EntryRef, list[Event]] = defaultdict(list)
        self.casts: dict[EntryRef, list[Cast]] = defaultdict(list)
        self.factions_of: dict[EntryRef, list[Faction]] = defaultdict(list)
        self.faction_links: dict[EntryRef, list[tuple[Faction, FactionRelation]]] = (
            defaultdict(list)
        )
        self.children: dict[EntryRef, list[Location]] = defaultdict(list)
        self.creatures_at: dict[EntryRef, list[EntryRef]] = defaultdict(list)
        self.pathways_of: dict[EntryRef, list[EntryRef]] = defaultdict(list)
        self.groups_of: dict[EntryRef, list[EntryRef]] = defaultdict(list)
        for person in library.people:
            self._index_person(person)
        for event in library.events:
            self._index_event(event)
        for faction in library.factions:
            self._index_faction(faction)
        for location in library.locations:
            parent = self._find(location.parent, Kind.LOCATION)
            if parent is not None:
                self.children[parent].append(location)
        for creature in library.creatures:
            for name in creature.locations:
                self._add(
                    self.creatures_at,
                    name,
                    Kind.LOCATION,
                    EntryRef(Kind.CREATURE, creature.name),
                )
        for pathway in library.pathways:
            self._add(
                self.pathways_of,
                pathway.group,
                Kind.GROUP,
                EntryRef(Kind.PATHWAY, pathway.name),
            )
        for group in library.groups:
            self._add(
                self.groups_of,
                group.sefirah,
                Kind.SEFIRAH,
                EntryRef(Kind.GROUP, group.name),
            )

    def find(self, name: str, kind: Kind) -> EntryRef | None:
        """结构化字段中的名称对应的条目。"""
        return self._find(name, kind)

    def _find(self, name: str, kind: Kind) -> EntryRef | None:
        return self._catalog.resolve_kind(name, kind) if name else None

    def _add[T](
        self, index: dict[EntryRef, list[T]], name: str, kind: Kind, value: T
    ) -> None:
        ref = self._find(name, kind)
        if ref is not None:
            index[ref].append(value)

    def _index_person(self, person: Person) -> None:
        for step in person.advancements:
            pathway = self._find(step.pathway, Kind.PATHWAY)
            if pathway is not None:
                ref = EntryRef(Kind.SEQUENCE, pathway.name, step.sequence)
                self.holders[ref].append((person, step))
                self.holders[pathway].append((person, step))
            self._add(self.advanced_at, step.place, Kind.LOCATION, (person, step))
        for item in person.affiliations:
            self._add(self.members, item.faction, Kind.FACTION, (person, item))
            if self._find(item.faction, Kind.FACTION) is None:
                self._add(self.members, item.faction, Kind.LOCATION, (person, item))
        for relation in person.relations:
            self._add(
                self.related_people,
                relation.person,
                Kind.PERSON,
                (person, relation.relation),
            )

    def _index_event(self, event: Event) -> None:
        self._add(self.events_of, event.era, Kind.ERA, event)
        for name in event.locations:
            self._add(self.events_of, name, Kind.LOCATION, event)
        for name in event.factions:
            self._add(self.events_of, name, Kind.FACTION, event)
        for name in event.artifacts:
            self._add(self.events_of, name, Kind.ARTIFACT, event)
        for item in event.people:
            self._add(self.casts, item.person, Kind.PERSON, (event, item))

    def _index_faction(self, faction: Faction) -> None:
        for name in faction.locations:
            self._add(self.factions_of, name, Kind.LOCATION, faction)
        for name in faction.pathways:
            self._add(self.factions_of, name, Kind.PATHWAY, faction)
        self._add(self.factions_of, faction.deity, Kind.PERSON, faction)
        self._add(self.factions_of, faction.deity, Kind.DEITY, faction)
        for relation in faction.relations:
            self._add(
                self.faction_links, relation.faction, Kind.FACTION, (faction, relation)
            )
