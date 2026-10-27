"""事件抽取：环境事件、实践情境与行动事件的候选过滤与加权抽取（设计第八、十三篇）。"""

from content.library import ContentLibrary
from engine.abilities import AbilityRegistry
from engine.conditions import ConditionEvaluator
from engine.dice import Dice
from schemas.character_parts import BOON_ACTIVE
from schemas.config import GameConfig
from schemas.events import Event, EventCategory
from schemas.world_state import EventRecord, RunState

AMBIENT = (
    EventCategory.DAILY,
    EventCategory.OPPORTUNITY,
    EventCategory.RELATION,
    EventCategory.DANGER,
    EventCategory.PATHWAY,
    EventCategory.ERA,
)
PERCENT = 100
CONCEALMENT_KEY = "隐匿"
ANYWHERE = ""


class EventDirector:
    """挑选今天应当呈现的事件。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        conditions: ConditionEvaluator,
        abilities: AbilityRegistry,
        dice: Dice,
    ) -> None:
        self._content = content
        self._config = config
        self._cfg = config.events
        self._conditions = conditions
        self._abilities = abilities
        self._index: dict[str, dict[str, list[Event]]] = {}
        for event in content.events.values():
            key = event.action if event.action is not None else event.category.value
            places = event.locations or (ANYWHERE,)
            for place in places:
                self._index.setdefault(key, {}).setdefault(place, []).append(event)
        self._dice = dice

    def eligible(self, event: Event, run: RunState) -> bool:
        """事件此刻是否可以发生。"""
        record = run.world.events.get(event.id)
        if record is not None:
            if event.max_times and record.count >= event.max_times:
                return False
            if record.count and run.world.day - record.last_day < event.cooldown_days:
                return False
        if event.locations and run.character.location not in event.locations:
            return False
        return self._conditions.holds(event.condition, run)

    def record(self, run: RunState, event: Event) -> None:
        """记录事件出现一次。"""
        record = run.world.events.setdefault(event.id, EventRecord())
        record.count += 1
        record.last_day = run.world.day

    def due_scheduled(self, run: RunState) -> list[Event]:
        """取出今天及以前到期的预约事件（取出后从队列移除）。"""
        day = run.world.day
        due = sorted(
            (s for s in run.world.scheduled if s.day <= day),
            key=lambda s: (s.day, s.event),
        )
        run.world.scheduled = [s for s in run.world.scheduled if s.day > day]
        return [self._content.events[s.event] for s in due]

    def due_forced(self, run: RunState) -> list[Event]:
        """世界时钟：条件已成立且未用尽次数的强制事件（原著日期事件按条件窗口触发）。"""
        return sorted(self._pool(run, EventCategory.FORCED), key=lambda e: e.id)

    def ambient(self, run: RunState) -> Event | None:
        """按概率抽取一个环境事件；无合法候选时返回空。"""
        if self._dice.roll(run, "环境事件", PERCENT) > self._cfg.ambient_chance_percent:
            return None
        pools = {category: self._pool(run, category) for category in AMBIENT}
        live = [category for category in AMBIENT if pools[category]]
        if not live:
            return None
        weights = [float(self._cfg.category_weights[c.value]) for c in live]
        category = self._dice.source(run, "事件类别").weighted_pick(live, weights)
        return self._weighted(run, pools[category])

    def practice(self, run: RunState) -> Event | None:
        """从当前主要实践目标（实体序列或恩赐层）的情境中按新颖度抽取一个。"""
        candidates = [
            e for e in self._practice_pool(run) if self.eligible_practice(e, run)
        ]
        weights = [self._novelty(run, e) for e in candidates]
        if not candidates or sum(weights) <= 0:
            return None
        return self._dice.source(run, "实践情境").weighted_pick(candidates, weights)

    def practice_available(self, run: RunState) -> bool:
        """是否存在新颖度不为零的实践情境（不消耗随机数）。"""
        return any(
            self.eligible_practice(e, run) and self._novelty(run, e) > 0
            for e in self._practice_pool(run)
        )

    def _practice_pool(self, run: RunState) -> tuple[Event, ...]:
        character = run.character
        focus = character.focus
        contract = character.boons.get(focus) if focus is not None else None
        if (
            focus is not None
            and contract is not None
            and contract.status == BOON_ACTIVE
        ):
            if contract.level == 0:
                return ()
            return self._content.practices_for(focus, contract.level)
        if character.pathway is None or character.sequence in (None, 0):
            return ()
        assert character.sequence is not None
        return self._content.practices_for(character.pathway, character.sequence)

    def eligible_practice(self, event: Event, run: RunState) -> bool:
        """实践情境的条件与地点是否满足（冷却由新颖度体现）。"""
        if event.locations and run.character.location not in event.locations:
            return False
        return self._conditions.holds(event.condition, run)

    def for_action(self, run: RunState, action: str) -> Event | None:
        """抽取某基础行动当天的专属事件。"""
        candidates = [e for e in self._candidates(action, run) if self.eligible(e, run)]
        if not candidates:
            return None
        return self._weighted(run, candidates)

    def _pool(self, run: RunState, category: EventCategory) -> list[Event]:
        return [
            e
            for e in self._candidates(category.value, run)
            if e.action is None and self.eligible(e, run)
        ]

    def _candidates(self, key: str, run: RunState) -> list[Event]:
        by_place = self._index.get(key, {})
        return by_place.get(run.character.location, []) + by_place.get(ANYWHERE, [])

    def _weighted(self, run: RunState, candidates: list[Event]) -> Event | None:
        weights = [self._weight(run, e) for e in candidates]
        if sum(weights) <= 0:
            return None
        return self._dice.source(run, "事件").weighted_pick(candidates, weights)

    def _weight(self, run: RunState, event: Event) -> float:
        cfg = self._cfg
        weight = float(event.weight)
        record = run.world.events.get(event.id)
        if (
            record is not None
            and run.world.day - record.last_day < cfg.freshness_window_days
        ):
            factors = cfg.freshness_factors
            weight *= factors[min(record.count, len(factors) - 1)]
        if (
            run.character.goal is not None
            and run.character.goal in event.condition.flags_all
        ):
            weight *= cfg.goal_factor
        if event.locations and run.character.location in event.locations:
            weight *= cfg.location_factor
        if event.condition.date_from or event.condition.date_to:
            weight *= cfg.era_factor
        return weight * self._aggregation(run, event)

    def _aggregation(self, run: RunState, event: Event) -> float:
        character = run.character
        if event.pathway is None or character.pathway is None:
            return 1.0
        exposure = self.exposure(run)
        if event.pathway == character.pathway:
            return 1 + exposure / self._cfg.aggregation_same_divisor
        mine = self._content.pathways[character.pathway].group
        if self._content.pathways[event.pathway].group == mine:
            return 1 + exposure / self._cfg.aggregation_adjacent_divisor
        return 1.0

    def exposure(self, run: RunState) -> int:
        """聚合暴露：位格值减隐匿，限制在零至一百。"""
        character = run.character
        rank = self._abilities.rank(character)
        value = self._config.anchors.rank_exposure[rank.value]
        value -= self._abilities.derived(character, CONCEALMENT_KEY)
        return min(max(value, 0), PERCENT)

    def _novelty(self, run: RunState, event: Event) -> float:
        record = run.world.events.get(event.id)
        factors = self._config.digestion.novelty_factors
        window = self._config.digestion.novelty_window_days
        if record is None or run.world.day - record.last_day >= window:
            return factors[0]
        return factors[min(record.count, len(factors) - 1)]
