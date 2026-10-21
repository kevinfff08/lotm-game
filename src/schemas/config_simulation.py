"""配置：批量模拟的自动游玩策略（多种玩家风格）。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PersonaConfig:
    """一种玩家风格：愿意承担的风险与维持自我的习惯。"""

    max_risk: int
    rest_load: int
    rest_fatigue: int
    self_life_indulgence: int
    self_life_humanity: int
    humanity_weight: int


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """批量模拟参数与各玩家风格。"""

    max_steps: int
    poor_cash: int
    low_spirit_percent: int
    work_days: int
    points_each: int
    age_spread: int
    personas: dict[str, PersonaConfig]
