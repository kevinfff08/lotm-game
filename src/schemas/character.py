"""角色的运行时状态（设计第二篇）。日期一律以"世界日序号"整数记录。"""

import enum
from dataclasses import dataclass, field

from schemas.causality import CausalityState
from schemas.character_parts import (
    Absorbed,
    AnchorGroup,
    BoonContract,
    FormulaStage,
    Loan,
    Membership,
    Potion,
    ProjectProgress,
    Relation,
    RuleKnowledge,
)
from schemas.stats import Attribute


class LifeStatus(enum.StrEnum):
    """存续状态。"""

    ALIVE = "存活"
    RESCUE = "待救援"
    ENDED = "终局"


@dataclass(slots=True)
class CharacterState:
    """玩家角色的全部状态。"""

    name: str
    background: str
    birth_day: int
    lifespan_day: int
    location: str
    residence: str
    attributes: dict[Attribute, int]
    life: int
    life_max: int
    spirituality: int
    cash: int
    humanity: int
    job: str | None = None
    fatigue: int = 0
    load: int = 0
    indulgence: int = 0
    status: LifeStatus = LifeStatus.ALIVE
    pathway: str | None = None
    sequence: int | None = None
    history: list[str] = field(default_factory=list)
    absorbed: list[Absorbed] = field(default_factory=list)
    rules: dict[str, RuleKnowledge] = field(default_factory=dict)
    early_acting: list[str] = field(default_factory=list)
    pollution: dict[str, int] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)
    credentials: set[str] = field(default_factory=set)
    clues: list[str] = field(default_factory=list)
    items: dict[str, int] = field(default_factory=dict)
    item_days: dict[str, int] = field(default_factory=dict)
    potions: list[Potion] = field(default_factory=list)
    formulas: dict[str, FormulaStage] = field(default_factory=dict)
    factions: dict[str, Membership] = field(default_factory=dict)
    relations: dict[str, Relation] = field(default_factory=dict)
    heat: dict[str, int] = field(default_factory=dict)
    projects: dict[str, ProjectProgress] = field(default_factory=dict)
    active_project: str | None = None
    loan: Loan | None = None
    anchors: list[AnchorGroup] = field(default_factory=list)
    cooldowns: dict[str, int] = field(default_factory=dict)
    training: dict[str, int] = field(default_factory=dict)
    goal: str | None = None
    practice_day: int = 0
    practice_gain: int = 0
    practice_streak: int = 0
    boons: dict[str, BoonContract] = field(default_factory=dict)
    focus: str | None = None
    commitment: str = ""
    relation_npc: str | None = None
    visited: set[str] = field(default_factory=set)
    causality: CausalityState = field(default_factory=CausalityState)
