"""历史一侧的条目：纪元与事件。日期写法同人物条目。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Era:
    """纪元；order 从早到晚排列。"""

    name: str
    order: int
    summary: str
    other_names: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Participant:
    """事件的参与者及其所起的作用。"""

    person: str
    role: str = ""


@dataclass(frozen=True, slots=True)
class Event:
    """事件。"""

    name: str
    era: str
    summary: str
    other_names: tuple[str, ...] = ()
    date: str = ""
    when: str = ""
    locations: tuple[str, ...] = ()
    people: tuple[Participant, ...] = ()
    factions: tuple[str, ...] = ()
    artifacts: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()
