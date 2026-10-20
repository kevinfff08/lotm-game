"""项目与阶段的数据形状（设计第十五篇）。"""

import enum
from dataclasses import dataclass, field

from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.events import Check, Cost


class ProjectCategory(enum.StrEnum):
    """项目类别。"""

    MATERIAL = "材料搜寻"
    RITUAL = "晋升仪式"
    ANCHOR = "锚群建立"
    THRONE = "神位争夺"
    TRAINING = "职业进修"
    SLUMBER = "长眠"
    CLOSURE = "人生收束"
    STORY = "事件链"


@dataclass(frozen=True, slots=True)
class Stage:
    """项目的一个阶段。"""

    name: str
    days: int
    text: str = ""
    start: Condition = field(default_factory=Condition)
    upfront: Cost = field(default_factory=Cost)
    daily: Cost = field(default_factory=Cost)
    final: Cost = field(default_factory=Cost)
    event: str | None = None
    check: Check | None = None
    completion: tuple[Effect, ...] = ()
    failure: tuple[Effect, ...] = ()
    credential: str | None = None
    uninterruptible: bool = False


@dataclass(frozen=True, slots=True)
class ProjectTemplate:
    """一个项目条目。"""

    id: str
    name: str
    category: ProjectCategory
    description: str
    stages: tuple[Stage, ...]
    entry: Condition = field(default_factory=Condition)
    success: tuple[Effect, ...] = ()
    failure: tuple[Effect, ...] = ()
    abandonable: bool = True
    repeatable: bool = False
    pathway: str | None = None
