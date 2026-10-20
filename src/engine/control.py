"""失控：负荷下限、每日压力、治疗、临界崩解与救援（设计第五篇）。"""

import enum
import math

from engine.abilities import AbilityRegistry
from engine.derived import DerivedStats
from engine.dice import Dice
from engine.effects import EffectApplier
from schemas.character import CharacterState, LifeStatus
from schemas.config import GameConfig
from schemas.stats import Stat
from schemas.world_state import RunState

PERCENT = 100
ROLL_SIDES = 10000
WEAKNESS_FLAG = "虚弱"


class Relief(enum.StrEnum):
    """降低负荷的手段。"""

    REST = "安全休养"
    SELF_LIFE = "自我生活"
    THERAPY = "安抚治疗"
    SANCTUARY = "宗教庇护"


class ControlSystem:
    """管理失控负荷。"""

    def __init__(
        self,
        config: GameConfig,
        abilities: AbilityRegistry,
        derived: DerivedStats,
        effects: EffectApplier,
        dice: Dice,
    ) -> None:
        self._config = config
        self._cfg = config.control
        self._abilities = abilities
        self._derived = derived
        self._effects = effects
        self._dice = dice

    def floor(self, character: CharacterState) -> int:
        """负荷下限：污染、人性缺失与额外未消化份额造成的底线。"""
        cfg = self._cfg
        full = self._config.digestion.full
        extra = sum(
            (full - p.progress) / full
            for p in character.absorbed
            if p.extra and p.progress < full
        )
        raw = (
            cfg.floor_pollution_factor * sum(character.pollution.values())
            + cfg.floor_humanity_factor * (PERCENT - character.humanity)
            + math.ceil(cfg.floor_extra_portion * extra)
        )
        return min(cfg.floor_cap, raw)

    def daily_pressure(self, character: CharacterState, anchor_strength: int) -> int:
        """每日自然增加的负荷：位格、锚不足与各污染源。"""
        cfg = self._cfg
        rank = self._abilities.rank(character)
        pressure = cfg.daily_by_rank[rank.value]
        if character.sequence is not None:
            required = self._config.anchors.required_by_sequence[character.sequence]
            pressure += math.ceil(
                max(0, required - anchor_strength) / cfg.anchor_divisor
            )
        pressure += sum(
            math.ceil(v / cfg.pollution_divisor) for v in character.pollution.values()
        )
        return pressure

    def add(self, run: RunState, amount: int) -> None:
        """增加负荷（可为负），并应用下限与人性归零规则。"""
        character = run.character
        self._effects.change_stat(character, Stat.LOAD, amount)
        self.settle_floor(character)

    def settle_floor(self, character: CharacterState) -> None:
        """应用负荷下限；人性归零时直接完全失控。"""
        if character.humanity <= 0:
            character.load = self._cfg.maximum
            return
        character.load = max(character.load, self.floor(character))

    def relief_amount(self, kind: Relief) -> int:
        """某种手段一次可降低的负荷。"""
        return {
            Relief.REST: self._cfg.rest_relief,
            Relief.SELF_LIFE: self._cfg.self_life_relief,
            Relief.THERAPY: self._cfg.therapy_relief,
            Relief.SANCTUARY: self._cfg.sanctuary_relief,
        }[kind]

    def available(self, run: RunState, kind: Relief) -> bool:
        """该手段是否已过冷却。"""
        return run.character.cooldowns.get(f"负荷·{kind.value}", 0) <= run.world.day

    def relieve(self, run: RunState, kind: Relief) -> int:
        """使用一次手段降低负荷，返回实际降低量；冷却中则为零。"""
        if not self.available(run, kind):
            return 0
        cooldown = {
            Relief.REST: 0,
            Relief.SELF_LIFE: self._cfg.self_life_cooldown_days,
            Relief.THERAPY: self._cfg.therapy_cooldown_days,
            Relief.SANCTUARY: self._cfg.sanctuary_cooldown_days,
        }[kind]
        character = run.character
        if cooldown:
            character.cooldowns[f"负荷·{kind.value}"] = run.world.day + cooldown
        before = character.load
        self._effects.change_stat(character, Stat.LOAD, -self.relief_amount(kind))
        self.settle_floor(character)
        return before - character.load

    def collapse_check(self, run: RunState) -> bool:
        """临界状态下危险行为的崩解检查；返回是否因此完全失控。"""
        character = run.character
        if character.load < self._cfg.stage_thresholds[-2]:
            return False
        chance = (
            max(character.load - self._cfg.collapse_base, 0)
            // self._cfg.collapse_divisor
        )
        if self._dice.roll(run, "崩解", ROLL_SIDES) <= chance:
            character.load = self._cfg.maximum
            return True
        return False

    def in_crisis(self, character: CharacterState) -> bool:
        """是否已经完全失控。"""
        return character.load >= self._cfg.maximum

    def resolve_crisis(self, run: RunState) -> bool:
        """完全失控时检查一次事先登记的救援；返回是否救回。"""
        character = run.character
        credential = self._config.advancement.rescue_credential
        if credential not in character.credentials:
            character.status = LifeStatus.ENDED
            return False
        character.credentials.discard(credential)
        character.life = max(
            1,
            self._derived.life_max(character)
            * self._cfg.rescue_life_percent
            // PERCENT,
        )
        character.load = self._cfg.rescue_load
        self.settle_floor(character)
        character.flags.add(WEAKNESS_FLAG)
        character.cooldowns[WEAKNESS_FLAG] = run.world.day + self._cfg.weakness_days
        return True

    def stage_name(self, character: CharacterState) -> str:
        """当前失控阶段名称。"""
        return self._derived.control_stage_name(character)
