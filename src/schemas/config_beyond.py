"""配置：外神恩赐、源质融合与里程碑（设计第十、十六、十八篇）。数组下标为序列数。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BoonConfig:
    """恩赐授予、运用熟练度、人格趋同、越级削弱与序列零短暂授予。"""

    mark_steps: tuple[int, ...]
    adaptation_thresholds: tuple[int, ...]
    adaptation_factors: tuple[float, ...]
    skipped_factor: float
    angel_grants_per_pathway: int
    divine_grant_days: int
    relation_risk: dict[str, int]
    failure_life: int
    failure_load: int


@dataclass(frozen=True, slots=True)
class CausalityConfig:
    """特殊因果：命运片段上限、命运重掷与环的终点标记（设计第十九篇）。"""

    fragment_cap: int
    fragment_cap_skipped: int
    reroll_permission: str
    reroll_spirit: int
    loop_end_flag: str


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
    sefirah_contact_sequence: int
    sefirah_flag_prefix: str
    component_flag_prefix: str
    order_risk_by_count: tuple[int, ...]
    fused_will_divisor: int
    inherit_extra: int
    rescue_life_divisor: int
    apotheosis_credential: str
    divine_credential: str
    rank_credentials: dict[str, str]
    milestones: dict[str, str]
