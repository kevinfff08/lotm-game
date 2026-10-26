"""自动游玩：用启发式策略驱动一局人生，用于批量模拟与调平（设计第一篇成品验收）。"""

from dataclasses import dataclass

from engine.catalog import ActionId, ActionOption
from engine.resolution import ChoiceView
from engine.session import GameSession, Phase
from foundation.random_source import RandomSource
from schemas.character_parts import FormulaStage
from schemas.config_simulation import PersonaConfig, SimulationConfig
from schemas.materials import FormulaKind
from schemas.stats import Stat

PERCENT = 100
VERIFIED = (FormulaStage.UNVERIFIED, FormulaStage.VERIFIED)


@dataclass(frozen=True, slots=True)
class Policy:
    """策略：意向途径与参数。"""

    target: str
    config: SimulationConfig
    persona: PersonaConfig


class AutoPlayer:
    """按策略推进一局人生直到终结或步数上限。"""

    def __init__(self, session: GameSession, policy: Policy, seed: int) -> None:
        self._session = session
        self._policy = policy
        self._random = RandomSource(seed)

    def play(self) -> int:
        """游玩并返回执行的决策步数。"""
        steps = 0
        session = self._session
        while (
            session.phase is not Phase.ENDED and steps < self._policy.config.max_steps
        ):
            steps += 1
            try:
                self._step()
            except ValueError:
                self._fallback()
        return steps

    def _step(self) -> None:
        session = self._session
        if session.phase is Phase.EVENT:
            session.choose(self._pick_choice())
        elif session.phase is Phase.MARKET:
            self._shop()
            session.finish_market()
        else:
            option, days = self._pick_action()
            session.start(option, days)

    def _fallback(self) -> None:
        session = self._session
        if session.phase is Phase.IDLE:
            rest = self._first(ActionId.REST)
            if rest is not None:
                session.start(rest, 1)
        elif session.phase is Phase.MARKET:
            session.finish_market()

    def _pick_choice(self) -> int:
        views = [v for v in self._session.choice_views() if v.available]
        if not views:
            return 0
        safe = [v for v in views if not v.lethal] or views
        event = self._session.current_event()
        weight = self._policy.persona.humanity_weight

        def score(view: ChoiceView) -> int:
            percent = view.percent if view.percent is not None else PERCENT
            if event is None or view.index >= len(event.choices):
                return percent
            choice = event.choices[view.index]
            loss = sum(
                -value
                for outcome in (choice.success, choice.failure)
                if outcome is not None
                for effect in outcome.effects
                for stat, value in effect.stats.items()
                if stat is Stat.HUMANITY and value < 0
            )
            return percent - loss * weight

        return max(safe, key=score).index

    def _pick_action(self) -> tuple[ActionOption, int]:
        session = self._session
        engine = session.engine
        character = session.run.character
        options = [o for o in session.actions() if not o.reasons]
        by_action: dict[ActionId, list[ActionOption]] = {}
        for option in options:
            by_action.setdefault(option.action, []).append(option)
        spirit_max = engine.derived.spirit_max(character)
        cfg = self._policy.persona
        shared = self._policy.config
        if character.fatigue >= cfg.rest_fatigue and ActionId.REST in by_action:
            return by_action[ActionId.REST][0], 1
        drifting = (
            character.indulgence >= cfg.self_life_indulgence
            or character.humanity < cfg.self_life_humanity
        )
        if drifting and ActionId.SELF_LIFE in by_action:
            if engine.acting.self_life_ready(session.run):
                return by_action[ActionId.SELF_LIFE][0], 1
        if character.load >= cfg.rest_load:
            for action in (ActionId.SELF_LIFE, ActionId.REST):
                if action in by_action:
                    return by_action[action][0], 1
        for option in by_action.get(ActionId.DRINK, []):
            potion = character.potions[int(option.target or 0)]
            if engine.advancement.assess(session.run, potion).total <= cfg.max_risk:
                return option, 1
        for option in by_action.get(ActionId.BREW, []):
            return option, 1
        for option in by_action.get(ActionId.GRANT, []):
            formula = engine.content.formulas[option.target or ""]
            if formula.pathway != self._policy.target:
                continue
            if engine.boons.assess(session.run, formula).total <= cfg.max_risk:
                return option, 1
        if (
            by_action.get(ActionId.CLOSURE)
            and engine.config.ascension.milestones.keys() & character.credentials
        ):
            return by_action[ActionId.CLOSURE][0], 1
        for option in by_action.get(ActionId.PROJECT, []):
            owner = engine.content.projects[option.target or ""].pathway
            if owner is None or owner == self._policy.target:
                return option, 1
        for option in by_action.get(ActionId.SERVICE, []):
            if self._wanted_service(option):
                return option, 1
        for option in by_action.get(ActionId.PROMOTE, []):
            return option, 1
        for option in by_action.get(ActionId.JOIN, []):
            return option, 1
        if self._needs_market():
            market = by_action.get(ActionId.MARKET)
            if market:
                return market[0], 1
        low = character.spirituality * PERCENT < spirit_max * shared.low_spirit_percent
        if low and ActionId.REST in by_action:
            return by_action[ActionId.REST][0], 1
        saving = self._shortfall() > character.cash
        if (saving or character.cash < shared.poor_cash) and ActionId.WORK in by_action:
            return by_action[ActionId.WORK][0], shared.work_days
        for action in (
            ActionId.PRACTICE,
            ActionId.INVESTIGATE,
            ActionId.WORK,
            ActionId.RESEARCH,
        ):
            if action in by_action:
                return by_action[action][0], 1
        return self._random.pick(options), 1

    def _wanted_service(self, option: ActionOption) -> bool:
        engine = self._session.engine
        character = self._session.run.character
        if option.detail is None or option.target is None:
            return False
        service = engine.factions.catalogue(option.target)[int(option.detail)]
        target = service.target
        if target is None:
            return False
        if target in engine.content.formulas:
            formula = engine.content.formulas[target]
            return (
                formula.pathway == self._policy.target
                and character.formulas.get(target) not in VERIFIED
            )
        return self._needs_item(target)

    def _shortfall(self) -> int:
        """买齐下一份配方所缺材料需要的现金（取兑换与黑市中的最低价）。"""
        engine = self._session.engine
        run = self._session.run
        prices: dict[str, int] = {}
        for faction_id, membership in run.character.factions.items():
            if not membership.member:
                continue
            for view in engine.factions.services(run, faction_id):
                service = engine.factions.catalogue(faction_id)[view.index]
                if service.target and self._needs_item(service.target):
                    prices[service.target] = min(
                        prices.get(service.target, view.cash), view.cash
                    )
        for offer in engine.market.offers(run):
            if not offer.is_formula and self._needs_item(offer.target):
                prices[offer.target] = min(
                    prices.get(offer.target, offer.price), offer.price
                )
        return sum(prices.values())

    def _needs_item(self, material_id: str) -> bool:
        """下一份目标配方还缺这件材料。"""
        engine = self._session.engine
        character = self._session.run.character
        next_seq = 9 if character.sequence is None else character.sequence - 1
        if next_seq < 0:
            return False
        formula = next(
            (
                f
                for f in engine.content.formulas.values()
                if f.pathway == self._policy.target and f.sequence == next_seq
            ),
            None,
        )
        if formula is None:
            return False
        needed = {**formula.main, **formula.auxiliary}.get(material_id, 0)
        return character.items.get(material_id, 0) < needed

    def _needs_market(self) -> bool:
        engine = self._session.engine
        character = self._session.run.character
        here = engine.market.offers(self._session.run)
        return any(
            self._wanted_offer(o.target, o.is_formula) and o.price <= character.cash
            for o in here
        )

    def _wanted_offer(self, target: str, is_formula: bool) -> bool:
        engine = self._session.engine
        character = self._session.run.character
        if is_formula:
            formula = engine.content.formulas[target]
            next_seq = 9 if character.sequence is None else character.sequence - 1
            return (
                formula.pathway == self._policy.target
                and formula.sequence == next_seq
                and formula.kind is FormulaKind.POTION
            )
        return self._needs_item(target)

    def _shop(self) -> None:
        session = self._session
        for offer in session.market_offers():
            if (
                self._wanted_offer(offer.target, offer.is_formula)
                and session.run.character.cash >= offer.price
            ):
                session.buy(offer)

    def _first(self, action: ActionId) -> ActionOption | None:
        return next(
            (
                o
                for o in self._session.actions()
                if o.action is action and not o.reasons
            ),
            None,
        )
