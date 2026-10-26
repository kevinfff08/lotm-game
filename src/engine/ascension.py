"""序列之上的专属风险裁决：源质融合、实体承接与唯一性容纳（设计第十六、十八篇）。"""

from dataclasses import dataclass

from content.library import ContentLibrary
from engine.anchors import AnchorCalculator
from engine.boons import BoonSystem
from engine.control import ControlSystem
from engine.derived import DerivedStats
from engine.dice import Dice
from schemas.beyond import Sefirah
from schemas.character import CharacterState, LifeStatus
from schemas.config import GameConfig
from schemas.projects import Stage, StageRisk
from schemas.world_state import RunState

ROLL_SIDES = 10000
INHERIT_SEQUENCE = 1
UNIQUENESS_SEQUENCE = 0
DEATH_BY_FUSION = "融合失控"


@dataclass(frozen=True, slots=True)
class RiskVerdict:
    """一次专属风险裁决。"""

    success: bool
    risk: int
    notes: tuple[str, ...]


class AscensionJudge:
    """计算并裁决阶段末尾的专属风险。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        derived: DerivedStats,
        control: ControlSystem,
        anchors: AnchorCalculator,
        boons: BoonSystem,
        dice: Dice,
    ) -> None:
        self._boons = boons
        self._content = content
        self._config = config
        self._derived = derived
        self._control = control
        self._anchors = anchors
        self._dice = dice

    def risk(self, run: RunState, stage: Stage) -> int:
        """阶段风险（万分点）。"""
        adv = self._config.advancement
        asc = self._config.ascension
        character = run.character
        if stage.risk is StageRisk.SEFIRAH:
            sefirah = self._content.sefirot.get(stage.risk_target or "")
            will = sefirah.will if sefirah is not None else 0
            order = self._order_risk(character, sefirah)
            anchor = self._anchors.strength(character)
            raw = (
                asc.sefirah_base
                + character.load // adv.load_divisor
                + sum(character.pollution.values()) * asc.sefirah_pollution_factor
                + will * asc.sefirah_will_factor
                + max(0, asc.sefirah_humanity_line - character.humanity)
                * asc.sefirah_humanity_factor
                + max(0, asc.sefirah_anchor_line - anchor) * asc.sefirah_anchor_factor
                + order
            )
        elif stage.risk is StageRisk.INHERIT:
            raw = (
                adv.base_risk_by_sequence[INHERIT_SEQUENCE]
                + asc.inherit_extra
                + character.load // adv.load_divisor
                + sum(character.pollution.values()) * adv.pollution_factor
            )
        else:
            raw = (
                adv.base_risk_by_sequence[UNIQUENESS_SEQUENCE]
                + character.load // adv.load_divisor
                + sum(character.pollution.values()) * adv.pollution_factor
            )
        raw -= self._protection(run)
        return min(max(raw, adv.risk_min), adv.risk_max)

    def resolve(self, run: RunState, stage: Stage) -> RiskVerdict:
        """掷一次专属风险；失败时按救援或失控结算。恩赐授予交给恩赐系统。"""
        if stage.risk is StageRisk.GRANT and stage.risk_target is not None:
            level = self._boons.target_level(run.character, stage.risk_target)
            formula = self._content.formulas.get(f"{stage.risk_target}-{level}")
            if formula is None:
                return RiskVerdict(False, 0, ("没有可用的授权规程",))
            outcome = self._boons.grant(run, formula)
            return RiskVerdict(outcome.success, 0, tuple(outcome.notes))
        risk = self.risk(run, stage)
        character = run.character
        if self._dice.roll(run, f"专属风险：{stage.name}", ROLL_SIDES) > risk:
            if stage.risk is StageRisk.SEFIRAH:
                self._control.add(run, self._config.ascension.sefirah_success_load)
            return RiskVerdict(True, risk, ("你承住了它",))
        rescue = self._config.advancement.rescue_credential
        if rescue in character.credentials:
            character.load = self._config.control.maximum
            self._control.resolve_crisis(run)
            return RiskVerdict(False, risk, ("保护者把你从崩解边缘拉了回来",))
        character.load = self._config.control.maximum
        character.status = LifeStatus.ENDED
        run.death_cause = DEATH_BY_FUSION
        return RiskVerdict(False, risk, ("你没能保住自己",))

    def _order_risk(self, character: CharacterState, sefirah: Sefirah | None) -> int:
        """先整合组内相邻途径、后容纳源质本体的顺序风险（设计第十六篇）。"""
        asc = self._config.ascension
        if sefirah is None or sefirah.group is None:
            return 0
        if f"{asc.sefirah_flag_prefix}{sefirah.id}" in character.flags:
            return 0
        members = self._content.groups[sefirah.group].members
        done = sum(
            1 for m in members if f"{asc.component_flag_prefix}{m}" in character.flags
        )
        table = asc.order_risk_by_count
        return table[min(done, len(table) - 1)]

    def _protection(self, run: RunState) -> int:
        adv = self._config.advancement
        total = sum(
            value
            for credential, value in (
                (adv.mentor_credential, adv.mentor_protection),
                (adv.site_credential, adv.site_protection),
                (adv.high_credential, adv.high_protection),
            )
            if credential in run.character.credentials
        )
        return min(total, adv.protection_cap)
