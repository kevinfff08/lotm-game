"""事件、选项、检定与结果的数据形状（设计第八、十三篇）。"""

import enum
from dataclasses import dataclass, field

from schemas.behavior import BehaviorFact
from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.stats import Attribute

# 有专属事件池的基础行动（设计第十四篇）；事件的 action 只能取这些值
EVENT_ACTIONS = ("追查异象", "查阅文献", "拜访", "旅行", "运用能力")


class EventCategory(enum.StrEnum):
    """事件类别：六类环境事件与非随机事件。"""

    DAILY = "日常"
    OPPORTUNITY = "机遇"
    RELATION = "关系"
    DANGER = "危险"
    PATHWAY = "途径"
    ERA = "时代"
    FORCED = "强制"
    CHAIN = "链"
    PRACTICE = "实践"
    ACTION = "行动"


@dataclass(frozen=True, slots=True)
class Check:
    """一次随机检定：主属性七成、副属性三成，加能力修正后对比难度。"""

    main: Attribute
    difficulty: int
    sub: Attribute | None = None
    ability_bonus: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Cost:
    """选项的已知花费。"""

    cash: int = 0
    spirituality: int = 0
    life: int = 0
    items: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Outcome:
    """一个结果分支：叙述、效果、结果才成立的行为事实与后续事件。"""

    text: str
    effects: tuple[Effect, ...] = ()
    facts: tuple[BehaviorFact, ...] = ()
    next_event: str | None = None


@dataclass(frozen=True, slots=True)
class Choice:
    """事件中的一个选项。"""

    text: str
    success: Outcome
    requires: Condition = field(default_factory=Condition)
    cost: Cost = field(default_factory=Cost)
    check: Check | None = None
    failure: Outcome | None = None
    facts: tuple[BehaviorFact, ...] = ()
    risk: str = ""
    lethal: bool = False


@dataclass(frozen=True, slots=True)
class Event:
    """一个事件条目。

    实践情境带途径与序列归属；action 不为空的事件由对应基础行动（追查异象、
    查阅文献、拜访、旅行、运用能力）在执行当天抽取。
    """

    id: str
    title: str
    text: str
    category: EventCategory
    choices: tuple[Choice, ...]
    condition: Condition = field(default_factory=Condition)
    locations: tuple[str, ...] = ()
    weight: int = 10
    cooldown_days: int = 14
    max_times: int = 0
    pathway: str | None = None
    sequence: int | None = None
    action: str | None = None
