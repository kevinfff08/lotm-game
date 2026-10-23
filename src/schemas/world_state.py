"""世界与一局人生的运行时状态（设计第六、八、十一篇）。"""

from dataclasses import dataclass, field

from schemas.character import CharacterState


@dataclass(slots=True)
class RegionState:
    """一个地区的秩序、供应、污染与战争压力（零至一百）。"""

    order: int = 70
    supply: int = 70
    pollution: int = 10
    war: int = 0


@dataclass(slots=True)
class EventRecord:
    """一个事件的出现记录。"""

    count: int = 0
    last_day: int = 0


@dataclass(slots=True)
class ScheduledEvent:
    """预约在某日日初发生的事件。"""

    day: int
    event: str


@dataclass(slots=True)
class LogEntry:
    """人生记录中的一条。"""

    day: int
    text: str
    kind: str = "记录"


@dataclass(slots=True)
class WorldState:
    """世界状态。reserves 的键为"途径:序列"，holders 记录高阶具名持有。"""

    day: int
    origin_day: int = 0
    reserves: dict[str, int] = field(default_factory=dict)
    holders: dict[str, list[str]] = field(default_factory=dict)
    regions: dict[str, RegionState] = field(default_factory=dict)
    npcs_dead: set[str] = field(default_factory=set)
    events: dict[str, EventRecord] = field(default_factory=dict)
    clusters: dict[str, list[int]] = field(default_factory=dict)
    scheduled: list[ScheduledEvent] = field(default_factory=list)
    stock: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class RunState:
    """一局人生：种子、角色、世界与记录。"""

    seed: int
    character: CharacterState
    world: WorldState
    log: list[LogEntry] = field(default_factory=list)
    pending_event: str | None = None
    ending: str | None = None
    death_cause: str | None = None
    practice_run: bool = False
    rng_draws: int = 0
