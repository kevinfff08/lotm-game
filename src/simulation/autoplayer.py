"""自动游玩：用启发式策略驱动一局人生，用于批量模拟与调平（设计第一篇成品验收）。"""

from dataclasses import dataclass

from engine.catalog import ActionId, ActionOption
from engine.session import GameSession, Phase
from foundation.random_source import RandomSource
from schemas.character_parts import FormulaStage
from schemas.config_simulation import SimulationConfig
from schemas.materials import FormulaKind

PERCENT = 100
VERIFIED = (FormulaStage.UNVERIFIED, FormulaStage.VERIFIED)


@dataclass(frozen=True, slots=True)
class Policy:
    """策略：意向途径与参数。"""

    target: str
    config: SimulationConfig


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
        return max(
            safe, key=lambda v: v.percent if v.percent is not None else PERCENT
        ).index

    def _pick_action(self) -> tuple[ActionOption, int]:
        session = self._session
        engine = session.engine
        character = session.run.character
        options = [o for o in session.actions() if not o.reasons]
        by_action: dict[ActionId, list[ActionOption]] = {}
        for option in options:
            by_action.setdefault(option.action, []).append(option)
        spirit_max = engine.derived.spirit_max(character)
        cfg = self._policy.config
        if character.fatigue >= cfg.rest_fatigue and ActionId.REST in by_action:
            return by_action[ActionId.REST][0], 1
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
            if engine.boons.assess(session.run, formula).total <= cfg.max_risk:
                return option, 1
        if (
            by_action.get(ActionId.CLOSURE)
            and engine.config.ascension.milestones.keys() & character.credentials
        ):
            return by_action[ActionId.CLOSURE][0], 1
        for option in by_action.get(ActionId.PROJECT, []):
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
        low = character.spirituality * PERCENT < spirit_max * cfg.low_spirit_percent
        if low and ActionId.REST in by_action:
            return by_action[ActionId.REST][0], 1
        if character.cash < cfg.poor_cash and ActionId.WORK in by_action:
            return by_action[ActionId.WORK][0], cfg.work_days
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
        material = engine.content.materials[target]
        return (
            material.pathway == self._policy.target
            and character.items.get(target, 0) == 0
        )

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
        material = engine.content.materials[target]
        return (
            material.pathway == self._policy.target
            and character.items.get(target, 0) == 0
        )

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
