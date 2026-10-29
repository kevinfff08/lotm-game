"""配置：开局、存续、恢复与行动耗时（设计第二、十四篇）。"""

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


@dataclass(frozen=True, slots=True)
class SurvivalConfig:
    """生命上限与复生。"""

    revival_life_percent: int
    revival_load: int
    revival_exempt_causes: tuple[str, ...]
    life_max_cap: int


@dataclass(frozen=True, slots=True)
class RecoveryConfig:
    """自然恢复、休整与疲劳。"""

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


@dataclass(frozen=True, slots=True)
class ActionConfig:
    """行动耗时（第十四篇）：未列出的行动默认一日；休整按恢复所需日数，至多上限。"""

    durations: dict[str, int]
    rest_max_days: int
    embedded_practice_percent: int
