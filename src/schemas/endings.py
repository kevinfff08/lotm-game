"""结局、开局背景与跨局传承的数据形状（设计第十、二篇）。"""

from dataclasses import dataclass, field

from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.stats import Attribute


@dataclass(frozen=True, slots=True)
class Ending:
    """一个主结局。"""

    id: str
    name: str
    category: str
    text: str
    priority: int


@dataclass(frozen=True, slots=True)
class Background:
    """开局出身背景。"""

    id: str
    name: str
    description: str
    attributes: dict[Attribute, int]
    job: str
    relation_name: str
    relation_role: str


@dataclass(frozen=True, slots=True)
class LegacyPerk:
    """跨局传承优势。"""

    id: str
    name: str
    cost: int
    description: str
    unlock_flag: str
    effects: tuple[Effect, ...] = ()
    requires: Condition = field(default_factory=Condition)
