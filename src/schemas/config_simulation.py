"""配置：批量模拟的自动游玩策略。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """自动游玩策略参数。"""

    max_risk: int
    max_steps: int
    rest_load: int
    rest_fatigue: int
    poor_cash: int
    low_spirit_percent: int
    work_days: int
    points_each: int
    age_spread: int
    self_life_indulgence: int
    self_life_humanity: int
    humanity_weight: int
