"""晋升：服药风险评估、途径转换判定与一次服药的结算（设计第七篇）。"""

from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.abilities import REVIVAL_USED, AbilityRegistry, revival_pool
from engine.acting import ActingEvaluator
from engine.control import ControlSystem
from engine.derived import DerivedStats
from engine.dice import Dice
from engine.projects import DISCOVERED, ritual_complete
from schemas.character import CharacterState, LifeStatus
from schemas.character_parts import Absorbed, FormulaStage, Potion, ProjectProgress
from schemas.config import GameConfig
from schemas.world_state import RunState

PERCENT = 100
ROLL_SIDES = 10000
CONFLICT_SOURCE = "途径冲突"
MORTAL_TARGET = 9
DEATH_BY_POTION = "晋升陨落"
DEATH_BY_MADNESS = "晋升失控"


@dataclass(slots=True)
class RiskReport:
    """服药前展示的风险构成。"""

    pathway: str
    sequence: int
    lines: list[tuple[str, int]] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    pollution: int = 0
    total: int = 0


@dataclass(slots=True)
class AdvanceOutcome:
    """一次服药的结果。"""

    success: bool
    rescued: bool = False
    died: bool = False
    roll: int = 0
    notes: list[str] = field(default_factory=list)


class AdvancementSystem:
    """评估并结算服药。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        abilities: AbilityRegistry,
        derived: DerivedStats,
        acting: ActingEvaluator,
        control: ControlSystem,
        dice: Dice,
    ) -> None:
        self._content = content
        self._config = config
        self._cfg = config.advancement
        self._abilities = abilities
        self._derived = derived
        self._acting = acting
        self._control = control
        self._dice = dice

    def assess(self, run: RunState, potion: Potion) -> RiskReport:
        """计算一瓶魔药的风险构成与不可绕过的阻碍。"""
        character = run.character
        cfg = self._cfg
        report = RiskReport(pathway=potion.pathway, sequence=potion.sequence)
        report.lines.append(("基础风险", cfg.base_risk_by_sequence[potion.sequence]))
        self._transfer(character, potion, report)
        self._readiness(run, potion, report)
        self._weakness(character, report)
        protection = self._protection(character)
        if protection:
            report.lines.append(("保护", -protection))
        raw = sum(value for _, value in report.lines)
        report.total = min(max(raw, cfg.risk_min), cfg.risk_max)
        return report

    def drink(self, run: RunState, potion: Potion) -> AdvanceOutcome:
        """服下魔药；阻碍存在时不消耗药液。"""
        report = self.assess(run, potion)
        if report.blockers:
            return AdvanceOutcome(success=False, notes=list(report.blockers))
        run.character.potions.remove(potion)
        roll = self._dice.roll(run, "服药", ROLL_SIDES)
        if roll <= report.total:
            return self._fail(run, potion, roll)
        return self._succeed(run, potion, report, roll)

    def initiate(self, run: RunState, pathway: str) -> list[str]:
        """开局：角色刚服下所选途径的序列九魔药并已稳定下来。"""
        sequence = self._content.sequence(pathway, MORTAL_TARGET)
        potion = Potion(
            formula=sequence.formula,
            pathway=pathway,
            sequence=MORTAL_TARGET,
            brewed_day=run.world.day,
        )
        run.character.formulas[sequence.formula] = FormulaStage.VERIFIED
        report = RiskReport(pathway=pathway, sequence=MORTAL_TARGET)
        return self._succeed(run, potion, report, roll=0).notes

    def _transfer(
        self, character: CharacterState, potion: Potion, report: RiskReport
    ) -> None:
        cfg = self._cfg
        target = potion.sequence
        if character.pathway is None or character.sequence is None:
            if target < MORTAL_TARGET:
                report.lines.append(("跳阶", cfg.skip_each * (MORTAL_TARGET - target)))
            return
        current = character.sequence
        if potion.pathway == character.pathway:
            if target >= current:
                report.blockers.append("这份魔药不会让你晋升")
            elif target < current - 1:
                report.lines.append(("跳阶", cfg.skip_each * (current - 1 - target)))
            return
        if target == current:
            report.lines.append(("同阶叠加另一途径", cfg.stacking))
            report.pollution = cfg.stacking_pollution
            return
        if target > current:
            report.blockers.append("这份魔药低于你的序列")
            return
        if target < current - 1:
            report.lines.append(("跳阶", cfg.skip_each * (current - 1 - target)))
        self._group_transfer(character, potion, report)

    def _group_transfer(
        self, character: CharacterState, potion: Potion, report: RiskReport
    ) -> None:
        assert character.pathway is not None
        cfg = self._cfg
        mine = self._content.groups[self._content.pathways[character.pathway].group]
        theirs = self._content.pathways[potion.pathway].group
        if theirs == mine.id:
            threshold = mine.transfer_from_sequence or cfg.adjacent_from_sequence
            if potion.sequence > threshold:
                report.lines.append(("过早换途径", cfg.adjacent_early))
            return
        linked = (
            theirs in mine.special_links
            and potion.sequence <= cfg.adjacent_from_sequence
        )
        if linked and cfg.special_link_credential in character.credentials:
            report.lines.append(("特殊相邻转换", cfg.special_edge))
            return
        report.lines.append(("不相邻的强行混合", cfg.unrelated))
        report.pollution = cfg.unrelated_pollution

    def _readiness(self, run: RunState, potion: Potion, report: RiskReport) -> None:
        character = run.character
        cfg = self._cfg
        full = self._config.digestion.full
        undigested = sum(
            (full - p.progress) / full for p in character.absorbed if p.progress < full
        )
        if undigested:
            capped = min(undigested, cfg.undigested_cap)
            report.lines.append(("未消化", int(cfg.undigested_factor * capped)))
        if character.load:
            report.lines.append(("失控负荷", character.load // cfg.load_divisor))
        polluted = sum(character.pollution.values()) + sum(potion.pollution.values())
        if polluted:
            report.lines.append(("污染", polluted * cfg.pollution_factor))
        missing = min(potion.missing_auxiliary, cfg.auxiliary_missing_cap)
        if missing:
            report.lines.append(("缺辅材", missing * cfg.auxiliary_missing))
        sequence = self._content.sequence(potion.pathway, potion.sequence)
        ritual = sequence.ritual
        if ritual is not None:
            template = self._content.projects[ritual]
            if not ritual_complete(template, character.projects.get(ritual), character):
                report.lines.append(("仪式未完成", cfg.ritual_gap))
        if potion.sequence == 0:
            credential = f"{cfg.throne_credential_prefix}{potion.pathway}"
            if credential not in character.credentials:
                report.blockers.append("神位仍被占据，或成神所需的资源不在你手中")

    def _weakness(self, character: CharacterState, report: RiskReport) -> None:
        cfg = self._cfg
        weak = 0
        if (
            character.life * PERCENT
            < self._derived.life_max(character) * cfg.suggested_life_percent
        ):
            weak += cfg.weakness_each
        spirit_line = self._derived.spirit_max(character) * cfg.suggested_spirit_percent
        if character.spirituality * PERCENT < spirit_line:
            weak += cfg.weakness_each
        if character.fatigue >= cfg.suggested_fatigue:
            weak += cfg.weakness_each
        if weak:
            report.lines.append(("身心虚弱", weak))

    def _protection(self, character: CharacterState) -> int:
        cfg = self._cfg
        total = 0
        for credential, value in (
            (cfg.mentor_credential, cfg.mentor_protection),
            (cfg.site_credential, cfg.site_protection),
            (cfg.high_credential, cfg.high_protection),
        ):
            if credential in character.credentials:
                total += value
        total = max(total, self._abilities.protection(character))
        return min(total, cfg.protection_cap)

    def _succeed(
        self, run: RunState, potion: Potion, report: RiskReport, roll: int
    ) -> AdvanceOutcome:
        character = run.character
        bonus = self._acting.early_acting_bonus(character, potion.sequence)
        character.absorbed.append(
            Absorbed(
                pathway=potion.pathway,
                sequence=potion.sequence,
                progress=bonus,
                acquired_day=run.world.day,
            )
        )
        character.pathway = potion.pathway
        character.sequence = potion.sequence
        character.history.append(f"{potion.pathway}:{potion.sequence}")
        for ability in self._content.sequence(
            potion.pathway, potion.sequence
        ).abilities:
            if ability.revival_reset:
                character.cooldowns.pop(f"{REVIVAL_USED}{revival_pool(ability)}", None)
        for source, value in potion.pollution.items():
            character.pollution[source] = character.pollution.get(source, 0) + value
        if report.pollution:
            character.pollution[CONFLICT_SOURCE] = (
                character.pollution.get(CONFLICT_SOURCE, 0) + report.pollution
            )
        base = self._cfg.base_risk_by_sequence[potion.sequence]
        self._control.add(run, base // self._cfg.success_load_divisor)
        character.spirituality = min(
            character.spirituality, self._derived.spirit_max(character)
        )
        name = self._content.sequence(potion.pathway, potion.sequence).name
        notes = [f"你成为了序列{potion.sequence}：{name}"]
        if potion.sequence <= self._config.ascension.sefirah_contact_sequence:
            notes += self._open_sefirot(character, potion.pathway)
        if bonus:
            notes.append("过去的经历让你更快理解了这份力量")
        return AdvanceOutcome(success=True, roll=roll, notes=notes)

    def _open_sefirot(self, character: CharacterState, pathway: str) -> list[str]:
        """真神得知本组源质的所在，登记其争夺项目（设计第十六篇）。"""
        group = self._content.pathways[pathway].group
        notes: list[str] = []
        for sefirah in self._content.sefirot.values():
            project = sefirah.contest_project
            if (
                sefirah.group != group
                or project is None
                or project in character.projects
            ):
                continue
            character.projects[project] = ProjectProgress(status=DISCOVERED)
            notes.append(f"发现项目：{self._content.projects[project].name}")
        return notes

    def _fail(self, run: RunState, potion: Potion, roll: int) -> AdvanceOutcome:
        character = run.character
        formula = self._content.formulas.get(potion.formula)
        if self._cfg.rescue_credential in character.credentials:
            character.load = self._config.control.maximum
            self._control.resolve_crisis(run)
            return AdvanceOutcome(
                success=False,
                rescued=True,
                roll=roll,
                notes=["你被及时剥离了失控的特性"],
            )
        if formula is not None and formula.lethal_failure:
            character.life = 0
            character.status = LifeStatus.ENDED
            run.death_cause = DEATH_BY_POTION
            return AdvanceOutcome(
                success=False, died=True, roll=roll, notes=["药性先一步吞没了你"]
            )
        character.load = self._config.control.maximum
        character.status = LifeStatus.ENDED
        run.death_cause = DEATH_BY_MADNESS
        return AdvanceOutcome(
            success=False, died=True, roll=roll, notes=["你失去了控制"]
        )
