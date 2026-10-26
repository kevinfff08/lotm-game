"""检定：得分、成功率与掷骰（设计第八篇）。"""

from dataclasses import dataclass

from engine.abilities import AbilityRegistry
from engine.causality import CausalityKeeper
from engine.derived import DerivedStats
from engine.dice import Dice
from schemas.character import CharacterState
from schemas.config import GameConfig
from schemas.events import Check
from schemas.stats import Attribute
from schemas.world_state import RunState

MENTAL = frozenset({Attribute.LEARNING, Attribute.PERCEPTION, Attribute.WILL})
ROLL_SIDES = 10000
PERCENT = 100


@dataclass(frozen=True, slots=True)
class CheckResult:
    """一次检定的结果。"""

    success: bool
    percent: int
    critical: bool
    disaster: bool


class CheckResolver:
    """计算成功率并掷骰。"""

    def __init__(
        self,
        config: GameConfig,
        abilities: AbilityRegistry,
        derived: DerivedStats,
        dice: Dice,
    ) -> None:
        self._config = config.checks
        self._causality = CausalityKeeper(config)
        self._abilities = abilities
        self._derived = derived
        self._dice = dice

    def percent(
        self,
        check: Check,
        character: CharacterState,
        tags: tuple[str, ...] = (),
        preparation: int = 0,
        relation: int = 0,
    ) -> int:
        """成功率百分比。"""
        cfg = self._config
        main = self._derived.attribute(character, check.main)
        if check.sub is None:
            score = float(main)
        else:
            sub = self._derived.attribute(character, check.sub)
            score = main * cfg.main_weight + sub * cfg.sub_weight
        permissions = self._abilities.permissions(character)
        keys = {*tags, check.main.value} | ({check.sub.value} if check.sub else set())
        ability = self._abilities.check_bonus(character, keys) + sum(
            value for key, value in check.ability_bonus.items() if key in permissions
        )
        score += _clamp(ability, -cfg.ability_cap, cfg.ability_cap)
        score += _clamp(preparation, 0, cfg.preparation_cap)
        score += _clamp(relation, -cfg.relation_cap, cfg.relation_cap)
        state = (
            self._derived.mental_penalty(character)
            if check.main in MENTAL
            else self._derived.fatigue_penalty(character)
        )
        score += _clamp(state, cfg.state_floor, cfg.state_ceiling)
        raw = cfg.base_percent + int(score) - check.difficulty
        return _clamp(raw, cfg.min_percent, cfg.max_percent)

    def roll(
        self,
        check: Check,
        run: RunState,
        tags: tuple[str, ...] = (),
        preparation: int = 0,
        relation: int = 0,
    ) -> CheckResult:
        """掷一次检定。"""
        percent = self.percent(check, run.character, tags, preparation, relation)
        threshold = percent * PERCENT
        value = self._dice.roll(run, "检定", ROLL_SIDES)
        success = value <= threshold
        if not success:
            permissions = self._abilities.permissions(run.character)
            cost = self._causality.reroll_cost(run.character, permissions)
            if cost is not None:
                run.character.spirituality -= cost
                value = self._dice.roll(run, "命运重掷", ROLL_SIDES)
                success = value <= threshold
        critical = success and value <= threshold // self._config.critical_divisor
        disaster_line = (
            threshold
            + (ROLL_SIDES - threshold)
            * (self._config.critical_divisor - 1)
            // self._config.critical_divisor
        )
        return CheckResult(
            success, percent, critical, not success and value > disaster_line
        )


def _clamp(value: int, low: int, high: int) -> int:
    return min(max(value, low), high)
