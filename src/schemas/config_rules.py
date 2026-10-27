"""配置：晋升、检定与事件抽取（设计第七、八篇）。按序列索引的数组下标即序列数。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AdvancementConfig:
    """服药风险参数（万分点）。"""

    base_risk_by_sequence: tuple[int, ...]
    undigested_factor: int
    undigested_cap: float
    load_divisor: int
    pollution_factor: int
    auxiliary_missing: int
    auxiliary_missing_cap: int
    ritual_gap: int
    weakness_each: int
    mentor_protection: int
    site_protection: int
    high_protection: int
    protection_cap: int
    risk_min: int
    risk_max: int
    suggested_life_percent: int
    suggested_spirit_percent: int
    suggested_fatigue: int
    suggested_load: int
    success_load_divisor: int
    adjacent_early: int
    special_edge: int
    unrelated: int
    unrelated_pollution: int
    stacking: int
    stacking_pollution: int
    skip_each: int
    adjacent_from_sequence: int
    mystery_group_from_sequence: int
    potion_safe_days: int
    potion_fuse_days: int
    failed_fragment_load: int
    mentor_credential: str
    site_credential: str
    high_credential: str
    rescue_credential: str
    throne_credential_prefix: str
    special_link_credential: str


@dataclass(frozen=True, slots=True)
class CheckConfig:
    """检定公式参数。"""

    main_weight: float
    sub_weight: float
    ability_cap: int
    preparation_cap: int
    relation_cap: int
    state_floor: int
    state_ceiling: int
    base_percent: int
    min_percent: int
    max_percent: int
    critical_divisor: int
    difficulties: dict[str, int]


@dataclass(frozen=True, slots=True)
class EventConfig:
    """事件抽取参数。"""

    category_weights: dict[str, int]
    default_weight: int
    default_cooldown_days: int
    freshness_window_days: int
    freshness_factors: tuple[float, ...]
    goal_factor: float
    location_factor: float
    era_factor: float
    aggregation_same_divisor: int
    aggregation_adjacent_divisor: int
    category_modifier_cap: float
    ambient_chance_percent: int
    stalled_investigations: int
    fallback_choice: str
    fallback_outcome: str
    pause_life_percent: int
    pause_load: int
    pause_fatigue: int
