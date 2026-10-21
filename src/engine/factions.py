"""势力事务：加入、离开、职位晋升与服务兑换（设计第九篇）。"""

from dataclasses import dataclass

from content.library import ContentLibrary
from engine.conditions import ConditionEvaluator
from engine.control import ControlSystem, Relief
from engine.effects import CREDENTIAL_EXPIRY, EffectApplier
from engine.market import Market
from schemas.character_parts import FormulaStage, Membership
from schemas.config import GameConfig
from schemas.factions import Faction, Service, ServiceKind
from schemas.materials import Channel, ChannelKind, MaterialRole
from schemas.stats import Stat
from schemas.world_state import RunState

PERCENT = 100
SAINT_RANK = 3
ANGEL_RANK = 4
SAINT_SEQUENCE = 4
ANGEL_SEQUENCE = 2
FACTION_PREFIX = "faction-"
FIRST_SEQUENCE = 9


@dataclass(frozen=True, slots=True)
class ServiceView:
    """一项服务的呈现。"""

    index: int
    label: str
    contribution: int
    cash: int
    reasons: tuple[str, ...]


class FactionDesk:
    """处理与势力有关的行动。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        conditions: ConditionEvaluator,
        effects: EffectApplier,
        control: ControlSystem,
        market: Market,
    ) -> None:
        self._content = content
        self._config = config
        self._conditions = conditions
        self._effects = effects
        self._control = control
        self._market = market
        self._catalogues: dict[str, list[Service]] = {}

    def join_blockers(self, run: RunState, faction_id: str) -> list[str]:
        """加入势力的缺项。"""
        faction = self._content.factions[faction_id]
        membership = run.character.factions.get(faction_id, Membership())
        reasons: list[str] = []
        if not faction.joinable:
            reasons.append("这个势力不接受申请")
        if membership.member:
            reasons.append("你已是成员")
        if membership.hostile or self._hostile_flag(run, faction_id):
            reasons.append("他们视你为敌")
        if membership.trust < self._config.factions.join_trust:
            reasons.append(f"信任需达到{self._config.factions.join_trust}")
        slots = self._config.world.membership_slots
        if len([m for m in run.character.factions.values() if m.member]) >= slots:
            reasons.append("成员身份已满")
        return reasons + self._conditions.missing(faction.join, run)

    def join(self, run: RunState, faction_id: str) -> list[str]:
        """直接加入（没有入会事件的势力）。"""
        reasons = self.join_blockers(run, faction_id)
        if reasons:
            return reasons
        membership = run.character.factions.setdefault(faction_id, Membership())
        membership.member = True
        membership.rank = max(membership.rank, 1)
        return [f"你加入了{self._content.factions[faction_id].name}"]

    def leave(self, run: RunState, faction_id: str, secretly: bool) -> list[str]:
        """离开势力：公开离职或秘密叛逃。"""
        membership = run.character.factions[faction_id]
        membership.member = False
        membership.rank = 0
        cfg = self._config.factions
        membership.trust += cfg.trust_betrayal // 2 if secretly else -cfg.trust_keep
        if secretly:
            membership.hostile = True
        return [f"你离开了{self._content.factions[faction_id].name}"]

    def promotion_blockers(self, run: RunState, faction_id: str) -> list[str]:
        """申请下一级职位的缺项。"""
        cfg = self._config.factions
        membership = run.character.factions.get(faction_id, Membership())
        nxt = membership.rank + 1
        if not membership.member:
            return ["你不是成员"]
        if nxt >= len(cfg.rank_trust):
            return ["已是最高职位"]
        reasons: list[str] = []
        if membership.trust < cfg.rank_trust[nxt]:
            reasons.append(f"信任需达到{cfg.rank_trust[nxt]}")
        if membership.total < cfg.rank_contribution[nxt]:
            reasons.append(f"累计贡献需达到{cfg.rank_contribution[nxt]}")
        if nxt >= cfg.duty_from_rank:
            title = self._content.factions[faction_id].rank_titles[nxt]
            credential = cfg.duty_credential_format.format(
                short=_short(faction_id), title=title
            )
            if credential not in run.character.credentials:
                reasons.append(f"尚未完成{title}的履职任务")
        sequence = run.character.sequence
        if nxt >= SAINT_RANK and (sequence is None or sequence > SAINT_SEQUENCE):
            reasons.append("需要圣者位格")
        if nxt >= ANGEL_RANK and (sequence is None or sequence > ANGEL_SEQUENCE):
            reasons.append("需要天使位格")
        return reasons

    def promote(self, run: RunState, faction_id: str) -> list[str]:
        """晋升职位。"""
        reasons = self.promotion_blockers(run, faction_id)
        if reasons:
            return reasons
        membership = run.character.factions[faction_id]
        membership.rank += 1
        title = self._content.factions[faction_id].rank_titles[membership.rank]
        return [f"你被任命为{title}"]

    def services(self, run: RunState, faction_id: str) -> list[ServiceView]:
        """可兑换的服务及缺项。"""
        faction = self._content.factions[faction_id]
        return [
            ServiceView(
                index,
                self._label(service),
                *self._price(run, service),
                tuple(self._service_blockers(run, faction, service)),
            )
            for index, service in enumerate(self.catalogue(faction_id))
        ]

    def catalogue(self, faction_id: str) -> list[Service]:
        """势力的全部服务：条目自带服务，加上以该势力为兑换渠道的配方与材料。"""
        cached = self._catalogues.get(faction_id)
        if cached is not None:
            return cached
        faction = self._content.factions[faction_id]
        cfg = self._config.factions
        result = list(faction.services)
        for formula in self._content.formulas.values():
            if self._exchanges(formula.channels, faction_id) and formula.sequence > 0:
                result.append(
                    Service(
                        kind=ServiceKind.FORMULA,
                        contribution=cfg.formula_contribution_by_sequence[
                            formula.sequence
                        ],
                        cash=0,
                        rank_min=cfg.service_rank_by_sequence[formula.sequence],
                        target=formula.id,
                    )
                )
        for material in self._content.materials.values():
            if self._exchanges(material.channels, faction_id):
                sequence = (
                    material.sequence
                    if material.sequence is not None
                    else FIRST_SEQUENCE
                )
                main = material.role is MaterialRole.MAIN
                price = (
                    self._market.price(material) * cfg.material_cash_percent // PERCENT
                )
                contribution = cfg.material_contribution_by_sequence[sequence]
                result.append(
                    Service(
                        kind=ServiceKind.MATERIAL,
                        contribution=contribution if main else 0,
                        cash=price if main else material.price_pence,
                        rank_min=cfg.service_rank_by_sequence[sequence],
                        target=material.id,
                    )
                )
        self._catalogues[faction_id] = result
        return result

    def use(self, run: RunState, faction_id: str, index: int) -> list[str]:
        """兑换一项服务。"""
        faction = self._content.factions[faction_id]
        service = self.catalogue(faction_id)[index]
        reasons = self._service_blockers(run, faction, service)
        if reasons:
            return reasons
        contribution, cash = self._price(run, service)
        if self._sponsored(run, service):
            self._record_sponsorship(run, faction_id)
        membership = run.character.factions[faction_id]
        membership.available -= contribution
        self._effects.change_stat(run.character, Stat.CASH, -cash)
        return self._deliver(run, service)

    def _deliver(self, run: RunState, service: Service) -> list[str]:
        character = run.character
        kind = service.kind
        if kind is ServiceKind.FORMULA and service.target is not None:
            character.formulas[service.target] = FormulaStage.VERIFIED
            return ["你得到了一份可信的配方"]
        if kind is ServiceKind.MATERIAL and service.target is not None:
            material = self._content.materials[service.target]
            self._market.take_from_reserve(run, material)
            character.items[material.id] = character.items.get(material.id, 0) + 1
            character.item_days[material.id] = run.world.day
            return [f"你领到了{material.name}"]
        if kind is ServiceKind.HEALING:
            relieved = self._control.relieve(run, Relief.THERAPY)
            return [f"心理治疗缓解了你的状态（{relieved}）"]
        if kind is ServiceKind.SANCTUARY:
            relieved = self._control.relieve(run, Relief.SANCTUARY)
            return [f"你在庇护中安定下来（{relieved}）"]
        if kind is ServiceKind.PURIFICATION and character.pollution:
            source = max(character.pollution, key=lambda s: character.pollution[s])
            self._effects.change_pollution(
                character, source, -self._config.control.purify_amount
            )
            return [f"污染「{source}」减轻了"]
        if kind is ServiceKind.APPRAISAL:
            for formula, stage in character.formulas.items():
                if stage is FormulaStage.UNVERIFIED:
                    character.formulas[formula] = FormulaStage.VERIFIED
            return ["他们替你核对了手中的配方"]
        if kind is ServiceKind.TRAINING:
            character.credentials.add(self._config.advancement.mentor_credential)
            return ["一位导师答应在你晋升时护持"]
        return ["没有可处理的对象"]

    def _service_blockers(
        self, run: RunState, faction: Faction, service: Service
    ) -> list[str]:
        membership = run.character.factions.get(faction.id, Membership())
        contribution, cash = self._price(run, service)
        reasons: list[str] = []
        if not membership.member:
            reasons.append("只对成员开放")
        if membership.rank < service.rank_min:
            reasons.append(f"需要职位{service.rank_min}级")
        if membership.available < contribution:
            reasons.append(f"可用贡献需{contribution}")
        if run.character.cash < cash:
            reasons.append(f"需要{cash}便士")
        if service.kind is ServiceKind.MATERIAL and service.target is not None:
            material = self._content.materials[service.target]
            if material.pathway and material.sequence is not None:
                key = self._market.reserve_key(material.pathway, material.sequence)
                if run.world.reserves.get(key, 1) <= 0:
                    reasons.append("库存已经告罄")
        if service.kind is ServiceKind.FORMULA and service.target is not None:
            if run.character.formulas.get(service.target) is FormulaStage.VERIFIED:
                reasons.append("你已经有这份配方")
        return reasons

    def _hostile_flag(self, run: RunState, faction_id: str) -> bool:
        flag = self._config.factions.hostile_flag_format.format(
            short=_short(faction_id)
        )
        return flag in run.character.flags

    def _exchanges(self, channels: tuple[Channel, ...], faction_id: str) -> bool:
        return any(
            c.kind is ChannelKind.FACTION and c.target == faction_id for c in channels
        )

    def _price(self, run: RunState, service: Service) -> tuple[int, int]:
        if self._sponsored(run, service):
            return 0, 0
        return service.contribution, service.cash

    def _sponsored(self, run: RunState, service: Service) -> bool:
        """凡人成员第一次申请序列九主材料由组织垫付（设计第九篇）。"""
        if service.kind is not ServiceKind.MATERIAL or service.target is None:
            return False
        material = self._content.materials[service.target]
        if (
            material.role is not MaterialRole.MAIN
            or material.sequence != FIRST_SEQUENCE
        ):
            return False
        character = run.character
        if character.sequence is not None:
            return False
        fmt = self._config.factions.sponsorship_flag_format
        return not any(
            fmt.format(short=_short(f)) in character.flags for f in character.factions
        )

    def _record_sponsorship(self, run: RunState, faction_id: str) -> None:
        cfg = self._config.factions
        flag = cfg.sponsorship_flag_format.format(short=_short(faction_id))
        character = run.character
        character.flags.add(flag)
        contract = f"{flag}：服务契约"
        character.credentials.add(contract)
        character.cooldowns[f"{CREDENTIAL_EXPIRY}{contract}"] = (
            run.world.day + cfg.sponsorship_contract_days
        )

    def _label(self, service: Service) -> str:
        if service.target is None:
            return service.kind.value
        if service.target in self._content.formulas:
            formula = self._content.formulas[service.target]
            name = self._content.sequence(formula.pathway, formula.sequence).name
            return f"{service.kind.value}：{name}"
        return f"{service.kind.value}：{self._content.materials[service.target].name}"


def _short(faction_id: str) -> str:
    return faction_id.removeprefix(FACTION_PREFIX)
