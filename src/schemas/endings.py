"""结局、开局背景与跨局传承的数据形状（设计第十、二篇）。"""

import enum
from dataclasses import dataclass, field

from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.stats import Attribute


class EndingCategory(enum.StrEnum):
    """主结局分类（设计第十篇）。"""

    MORTAL_OLD_AGE = "凡人终老"
    BEYONDER_OLD_AGE = "非凡终老"
    ACCIDENT = "意外与疾病"
    KILLED = "被杀与牺牲"
    ADVANCEMENT_DEATH = "晋升陨落"
    LOST_CONTROL = "彻底失控"
    REPLACED = "被寄生／替代"
    STOPPED = "自愿止步"
    SEALED = "长久封印"
    APOCALYPSE = "末日未归"
    SURVIVED = "渡过灾变"
    APOTHEOSIS = "成神"
    BOON_DIVINITY = "受赐神性"
    BOON_RELEASED = "解除恩赐"
    WARDEN = "守界合道"
    OLD_ONE = "旧日"
    PILLAR = "稳定支柱"
    IRREVERSIBLE = "不可逆聚合"
    COSMIC_END = "万物终结"


@dataclass(frozen=True, slots=True)
class Ending:
    """一个主结局。"""

    id: str
    name: str
    category: EndingCategory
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
