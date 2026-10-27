"""配置：经济、势力、关系、锚、世界储备与传承（设计第六、七、九、十、十五篇）。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EconomyConfig:
    """交易参数。价格以金镑计，数组下标为序列数。"""

    pence_per_pound: int
    main_price_by_sequence: tuple[int, ...]
    formula_ratio: float
    auxiliary_ratio: float
    scarcity_single: float
    scarcity_few: float
    black_market_factor: float
    pollution_discount_per_ten: float
    purity_floor: float
    buyback_ratio: float
    anonymity_ratio: float
    anonymity_heat: int
    appraisal_formula_ratio: float
    appraisal_material_ratio: float
    appraisal_difficulty: int
    restock_days: int
    hunt_preparation_cost: int
    hunt_difficulty: int
    hunt_alert: int


@dataclass(frozen=True, slots=True)
class FactionConfig:
    """势力职位、贡献与热度参数。"""

    rank_trust: tuple[int, ...]
    rank_contribution: tuple[int, ...]
    join_trust: int
    task_contribution: dict[str, int]
    formula_contribution_by_sequence: tuple[int, ...]
    material_contribution_by_sequence: tuple[int, ...]
    material_cash_percent: int
    service_rank_by_sequence: tuple[int, ...]
    trust_keep: int
    trust_risk: int
    trust_minor_breach: int
    trust_betrayal: int
    heat_thresholds: tuple[int, ...]
    heat_decay: int
    heat_decay_days: int
    betrayal_heat: int
    duty_credential_format: str
    duty_from_rank: int
    hostile_flag_format: str
    sponsorship_flag_format: str
    sponsorship_contract_days: int


@dataclass(frozen=True, slots=True)
class RelationConfig:
    """人际关系参数。"""

    talk_closeness: int
    talk_cooldown_days: int
    promise_trust: int
    promise_suspicion: int
    rescue_closeness: int
    rescue_trust: int
    gift_closeness: int
    gift_cooldown_days: int
    lie_trust: int
    lie_suspicion: int
    neglect_days: int
    acquaintance: tuple[int, int, int]
    important: tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class AnchorConfig:
    """锚强度参数。"""

    people_steps: tuple[int, ...]
    strengths: tuple[int, ...]
    regions_bonus_count: int
    regions_bonus: int
    required_by_sequence: tuple[int, ...]
    stability_decay_days: int
    rank_exposure: dict[str, int]


@dataclass(frozen=True, slots=True)
class WorldConfig:
    """世界储备与传承参数。"""

    reserves_by_sequence: tuple[int, ...]
    legacy_budget: int
    legacy_max_perks: int
    legacy_work_days: int
    legacy_work_flag: str
    legacy_estate_cash: int
    legacy_estate_flag: str
    legacy_rest_categories: tuple[str, ...]
    legacy_rest_flag: str
    legacy_faction_flags: dict[str, str]
    legacy_formula_flags: dict[str, str]
    stop_min_sequence: int
    stop_min_years: int
    apotheosis_days: int
    war_closes_routes: int
    membership_slots: int
