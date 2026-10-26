"""内容条目使用的条件（设计第八、十五篇）：只读取确定的状态与认识。"""

from dataclasses import dataclass, field

from schemas.stats import Attribute, Stat


@dataclass(frozen=True, slots=True)
class Condition:
    """一组必须全部满足的限制；any_of 至少一项成立，none_of 全部不成立。

    未填写的字段不构成限制。序列数越小位格越高：sequence_at_most 表示
    "当前序列数不大于该值"，即至少达到这一高度。digestion_min 读取当前序列
    特性的消化进度（零至一万）。
    """

    stats_min: dict[Stat, int] = field(default_factory=dict)
    stats_max: dict[Stat, int] = field(default_factory=dict)
    attributes_min: dict[Attribute, int] = field(default_factory=dict)
    beyonder: bool | None = None
    pathways: tuple[str, ...] = ()
    sequence_at_most: int | None = None
    sequence_at_least: int | None = None
    locations: tuple[str, ...] = ()
    regions: tuple[str, ...] = ()
    flags_all: tuple[str, ...] = ()
    flags_none: tuple[str, ...] = ()
    items_all: tuple[str, ...] = ()
    abilities_any: tuple[str, ...] = ()
    abilities_all: tuple[str, ...] = ()
    digestion_min: int | None = None
    credentials_all: tuple[str, ...] = ()
    faction: str | None = None
    faction_rank_min: int | None = None
    faction_trust_min: int | None = None
    npc: str | None = None
    npc_closeness_min: int | None = None
    npc_trust_min: int | None = None
    date_from: str | None = None
    date_to: str | None = None
    heat_max: int | None = None
    boons: tuple[str, ...] = ()
    boon_level_at_most: int | None = None
    age_min: int | None = None
    fate_fragments_min: int | None = None
    doubles_min: int | None = None
    seals_any: tuple[str, ...] = ()
    seals_none: tuple[str, ...] = ()
    loop_active: bool | None = None
    any_of: tuple[Condition, ...] = ()
    none_of: tuple[Condition, ...] = ()
