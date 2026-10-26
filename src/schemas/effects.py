"""内容条目使用的效果：对世界与角色状态的有限、明确的改变。"""

from dataclasses import dataclass, field

from schemas.causality import LoopSpec, SealSpec
from schemas.stats import Attribute, RegionKey, Stat


@dataclass(frozen=True, slots=True)
class Effect:
    """一组按字段顺序结算的改变；未填写的字段不产生改变。

    stats 的键为状态名（现金、生命、灵性、疲劳、失控负荷、人性、沉溺等），
    值为增减量；资源不足时由结算方先阻止支付，不在此截零。
    """

    stats: dict[Stat, int] = field(default_factory=dict)
    attributes: dict[Attribute, int] = field(default_factory=dict)
    set_flags: tuple[str, ...] = ()
    clear_flags: tuple[str, ...] = ()
    add_items: dict[str, int] = field(default_factory=dict)
    remove_items: dict[str, int] = field(default_factory=dict)
    pollution: dict[str, int] = field(default_factory=dict)
    faction_trust: dict[str, int] = field(default_factory=dict)
    contribution: dict[str, int] = field(default_factory=dict)
    npc: str | None = None
    closeness: int = 0
    trust: int = 0
    suspicion: int = 0
    heat: int = 0
    region_state: dict[RegionKey, int] = field(default_factory=dict)
    knowledge: dict[str, str] = field(default_factory=dict)
    clues: tuple[str, ...] = ()
    credentials: tuple[str, ...] = ()
    credential_days: int = 0
    revoke_credentials: tuple[str, ...] = ()
    revoke_boons: tuple[str, ...] = ()
    unlock_projects: tuple[str, ...] = ()
    schedule_event: str | None = None
    schedule_delay: int = 0
    travel_to: str | None = None
    join_faction: str | None = None
    anchor_people: int = 0
    living_covered_days: int = 0
    death: str | None = None
    ending: str | None = None
    fate_fragments: int = 0
    doubles: int = 0
    loop: LoopSpec | None = None
    loop_reset: bool = False
    end_loop: bool = False
    add_seal: SealSpec | None = None
    break_seals: tuple[str, ...] = ()
    causality_note: str = ""
