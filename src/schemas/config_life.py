"""配置：开局、生存资源与恢复（设计第二篇）。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StartConfig:
    """开局参数。"""

    start_date: str
    start_dates: tuple[str, ...]
    age_min: int
    age_max: int
    attribute_base: int
    attribute_points: int
    attribute_bonus_max: int
    attribute_min: int
    attribute_max: int
    cash: int
    life: int
    humanity: int
    lifespan_min_years: int
    lifespan_max_years: int


@dataclass(frozen=True, slots=True)
class LivingConfig:
    """生活、衰老与训练。"""

    daily_living_cost: int
    starving_life_loss: int
    starving_fatigue: int
    aging_start_years: int
    aging_step_years: int
    aging_life_max_loss: int
    aging_life_max_floor: int
    exhaustion_days: int
    ageless_from_sequence: int
    revival_life_percent: int
    revival_load: int
    revival_exempt_causes: tuple[str, ...]
    mortal_training_cap: int
    beyonder_training_cap: int
    training_days_per_point: int
    training_block_load: int
    training_block_life: int
    training_cost_public: int
    training_cost_mentor: int
    life_max_cap: int


@dataclass(frozen=True, slots=True)
class RecoveryConfig:
    """睡眠、休养与疲劳。"""

    sleep_spirit_percent: int
    rest_spirit_percent: int
    rest_life: int
    fatigue_daily: int
    fatigue_danger: int
    fatigue_rest: int
    fatigue_max: int
    fatigue_minor_threshold: int
    fatigue_major_threshold: int
    fatigue_minor_penalty: int
    fatigue_major_penalty: int
    spirit_base: int
    spirit_per_will: int
    spirit_per_tier: int
    spirit_cap: int
    overdraft_life_per_point: int
