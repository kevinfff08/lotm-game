"""游戏配置的总入口：所有可调参数都从 configs/ 经此类型加载。"""

from dataclasses import dataclass

from schemas.config_beyond import AscensionConfig, BoonConfig, CausalityConfig
from schemas.config_life import (
    ActionConfig,
    RecoveryConfig,
    StartConfig,
    SurvivalConfig,
)
from schemas.config_mind import ActingConfig, ControlConfig, DigestionConfig
from schemas.config_rules import AdvancementConfig, CheckConfig, EventConfig
from schemas.config_society import (
    AnchorConfig,
    EconomyConfig,
    FactionConfig,
    RelationConfig,
    WorldConfig,
)


@dataclass(frozen=True, slots=True)
class GameConfig:
    """全部配置分节。"""

    start: StartConfig
    survival: SurvivalConfig
    recovery: RecoveryConfig
    actions: ActionConfig
    digestion: DigestionConfig
    acting: ActingConfig
    control: ControlConfig
    advancement: AdvancementConfig
    checks: CheckConfig
    events: EventConfig
    economy: EconomyConfig
    factions: FactionConfig
    relations: RelationConfig
    anchors: AnchorConfig
    world: WorldConfig
    boons: BoonConfig
    ascension: AscensionConfig
    causality: CausalityConfig
