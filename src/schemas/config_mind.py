"""配置：扮演消化与失控（设计第四、五篇）。按序列索引的数组下标即序列数。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DigestionConfig:
    """消化量参数。"""

    full: int
    practice_base_by_sequence: tuple[int, ...]
    natural_by_sequence: tuple[int, ...]
    intensity_factors: dict[str, float]
    novelty_window_days: int
    novelty_factors: tuple[float, ...]
    distance_thresholds: tuple[int, ...]
    distance_factors: tuple[float, ...]
    daily_cap_multiplier: int
    early_acting_cap_percent: int
    description_thresholds: tuple[int, ...]
    descriptions: tuple[str, ...]
    verify_clusters: int


@dataclass(frozen=True, slots=True)
class ActingConfig:
    """违背、沉溺与人性。"""

    violation_load: int
    violation_indulgence: int
    severe_indulgence: int
    severe_humanity: int
    streak_days: int
    streak_indulgence: int
    self_life_indulgence: int
    self_life_humanity: int
    humanity_cooldown_days: int
    indulgence_cooldown_days: int
    relation_loss_humanity: int
    mourning_humanity: int


@dataclass(frozen=True, slots=True)
class ControlConfig:
    """失控负荷参数。"""

    maximum: int
    floor_cap: int
    floor_pollution_factor: int
    floor_humanity_factor: int
    floor_extra_portion: int
    daily_by_rank: dict[str, int]
    anchor_divisor: int
    pollution_divisor: int
    fright: int
    relation_loss: int
    low_spirit_percent: int
    low_spirit_load: int
    zero_spirit_load: int
    overdraft_load: int
    fatigue_load_threshold: int
    fatigue_load: int
    exposure_loads: tuple[int, ...]
    exposure_pollution: int
    stage_thresholds: tuple[int, ...]
    stage_names: tuple[str, ...]
    stage_penalties: tuple[int, ...]
    collapse_base: int
    collapse_divisor: int
    rest_relief: int
    self_life_relief: int
    self_life_cooldown_days: int
    therapy_relief: int
    therapy_cooldown_days: int
    sanctuary_relief: int
    sanctuary_cooldown_days: int
    purify_amount: int
    purify_cooldown_days: int
    digestion_relief: int
    rescue_life_percent: int
    rescue_load: int
    weakness_days: int
    death_residue: int
    madness_residue: int
