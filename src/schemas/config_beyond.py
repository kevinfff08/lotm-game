"""配置：外神恩赐、源质融合与里程碑（设计第十、十六、十八篇）。数组下标为序列数。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BoonConfig:
    """恩赐授予、适应、印记与义务。"""

    provider_capacity: int
    capacity_cost_by_sequence: tuple[int, ...]
    mark_floor_by_sequence: tuple[int, ...]
    mark_steps: tuple[int, ...]
    adaptation_thresholds: tuple[int, ...]
    adaptation_factors: tuple[float, ...]
    other_provider_risk: int
    relation_risk: dict[str, int]
    failure_life: int
    failure_load: int
    obligation_days: int
    grace_days: int
    obligation_cash: int


@dataclass(frozen=True, slots=True)
class AscensionConfig:
    """源质融合、实体承接与里程碑。"""

    sefirah_base: int
    sefirah_pollution_factor: int
    sefirah_will_factor: int
    sefirah_humanity_line: int
    sefirah_humanity_factor: int
    sefirah_anchor_line: int
    sefirah_anchor_factor: int
    sefirah_success_load: int
    inherit_extra: int
    rescue_life_divisor: int
    apotheosis_credential: str
    milestones: dict[str, str]
