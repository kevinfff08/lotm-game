"""选项结算：可选性、花费、检定、效果、行为事实与后续事件（设计第八、十三篇）。"""

from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.acting import ActingEvaluator, ActingReport, SettledFact
from engine.checks import CheckResolver
from engine.conditions import ConditionEvaluator
from engine.control import ControlSystem
from engine.effects import EffectApplier
from schemas.behavior import FactResult
from schemas.config import GameConfig
from schemas.events import Choice, Cost, Event, Outcome
from schemas.stats import Stat
from schemas.world_state import RunState

FAILURE_TEXT = "事情没有如你所愿。"


@dataclass(frozen=True, slots=True)
class ChoiceView:
    """呈现给玩家的一个选项。"""

    index: int
    text: str
    available: bool
    reasons: tuple[str, ...]
    cost: str
    percent: int | None
    risk: str
    lethal: bool


@dataclass(slots=True)
class ChoiceOutcome:
    """一个选项的结算结果。"""

    text: str
    success: bool | None
    notes: list[str] = field(default_factory=list)
    acting: ActingReport = field(default_factory=ActingReport)
    next_event: str | None = None
    collapsed: bool = False


class ChoiceResolver:
    """结算事件选项。"""

    def __init__(
        self,
        content: ContentLibrary,
        conditions: ConditionEvaluator,
        checks: CheckResolver,
        effects: EffectApplier,
        acting: ActingEvaluator,
        control: ControlSystem,
        config: GameConfig,
    ) -> None:
        self._content = content
        self._conditions = conditions
        self._checks = checks
        self._effects = effects
        self._acting = acting
        self._control = control
        self._events = config.events

    def views(self, event: Event, run: RunState) -> list[ChoiceView]:
        """全部选项及其可选性、花费与成功率。"""
        result: list[ChoiceView] = []
        for index, choice in enumerate(event.choices):
            reasons = self._blockers(choice, run)
            percent = None
            if choice.check is not None:
                tags = tuple(tag for fact in choice.facts for tag in fact.tags)
                percent = self._checks.percent(choice.check, run.character, tags)
            result.append(
                ChoiceView(
                    index=index,
                    text=choice.text,
                    available=not reasons,
                    reasons=tuple(reasons),
                    cost=self.cost_text(choice.cost),
                    percent=percent,
                    risk=choice.risk,
                    lethal=choice.lethal,
                )
            )
        if not any(view.available for view in result):
            result.append(
                ChoiceView(
                    index=len(event.choices),
                    text=self._events.fallback_choice,
                    available=True,
                    reasons=(),
                    cost="",
                    percent=None,
                    risk="",
                    lethal=False,
                )
            )
        return result

    def resolve(self, event: Event, index: int, run: RunState) -> ChoiceOutcome:
        """结算一个选项；不可选时抛出 ValueError。"""
        if index == len(event.choices):
            if any(not self._blockers(c, run) for c in event.choices):
                raise ValueError("仍有可选的选项")
            return ChoiceOutcome(text=self._events.fallback_outcome, success=None)
        choice = event.choices[index]
        blockers = self._blockers(choice, run)
        if blockers:
            raise ValueError("；".join(blockers))
        self._pay(choice.cost, run)
        success: bool | None = None
        outcome: Outcome = choice.success
        if choice.check is not None:
            tags = tuple(tag for fact in choice.facts for tag in fact.tags)
            rolled = self._checks.roll(choice.check, run, tags)
            success = rolled.success
            if not success:
                outcome = choice.failure or Outcome(text=FAILURE_TEXT)
        result = (
            FactResult.NEUTRAL
            if success is None
            else (FactResult.SUCCESS if success else FactResult.FAILURE)
        )
        notes: list[str] = []
        for effect in outcome.effects:
            notes.extend(self._effects.apply(effect, run))
        facts = [SettledFact(f, result) for f in (*choice.facts, *outcome.facts)]
        report = self._acting.settle(run, facts)
        self._control.settle_floor(run.character)
        collapsed = bool(
            choice.requires.abilities_any
        ) and self._control.collapse_check(run)
        return ChoiceOutcome(
            text=outcome.text,
            success=success,
            notes=notes + report.notes,
            acting=report,
            next_event=outcome.next_event,
            collapsed=collapsed,
        )

    def cost_text(self, cost: Cost) -> str:
        """花费的中文描述；无花费为空串。"""
        parts: list[str] = []
        if cost.cash:
            parts.append(f"{cost.cash}便士")
        if cost.spirituality:
            parts.append(f"灵性{cost.spirituality}")
        if cost.life:
            parts.append(f"生命{cost.life}")
        for item, count in cost.items.items():
            parts.append(f"{self._content.materials[item].name}×{count}")
        return "、".join(parts)

    def _blockers(self, choice: Choice, run: RunState) -> list[str]:
        reasons = self._conditions.missing(choice.requires, run)
        character = run.character
        cost = choice.cost
        if cost.cash > character.cash:
            reasons.append("现金不足")
        if cost.spirituality > character.spirituality:
            reasons.append("灵性不足")
        if cost.life and cost.life >= character.life:
            reasons.append("生命不足以承受")
        for item, count in cost.items.items():
            if character.items.get(item, 0) < count:
                reasons.append(f"缺少{self._content.materials[item].name}")
        return reasons

    def _pay(self, cost: Cost, run: RunState) -> None:
        character = run.character
        self._effects.change_stat(character, Stat.CASH, -cost.cash)
        self._effects.change_stat(character, Stat.SPIRITUALITY, -cost.spirituality)
        self._effects.change_stat(character, Stat.LIFE, -cost.life)
        for item, count in cost.items.items():
            character.items[item] -= count
            if character.items[item] <= 0:
                del character.items[item]
