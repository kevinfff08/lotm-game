"""外神恩赐：祈祷授予、越级、序列一份数、短暂的序列零授予与收回（设计第十八篇）。"""

from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.advancement import RiskReport
from engine.control import ControlSystem
from engine.dice import Dice
from engine.effects import EffectApplier
from engine.projects import ritual_complete
from schemas.beyond import Relation
from schemas.character import CharacterState
from schemas.character_parts import BOON_ACTIVE, BOON_REVOKED, BoonContract
from schemas.config import GameConfig
from schemas.materials import Formula, FormulaKind
from schemas.pathways import PathwayKind
from schemas.stats import Stat
from schemas.world_state import RunState

ROLL_SIDES = 10000
FIRST_LEVEL = 9
ANGEL_LEVEL = 1
DIVINE_LEVEL = 0
ANGEL_GRANTS_KEY = "序列一恩赐已授出："


@dataclass(slots=True)
class GrantOutcome:
    """一次授予的结果。"""

    success: bool
    notes: list[str] = field(default_factory=list)


class BoonSystem:
    """处理恩赐的授予、短暂神性授予的回落与收回。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        effects: EffectApplier,
        control: ControlSystem,
        dice: Dice,
    ) -> None:
        self._content = content
        self._config = config
        self._cfg = config.boons
        self._effects = effects
        self._control = control
        self._dice = dice

    def active(self, character: CharacterState) -> dict[str, BoonContract]:
        """仍然生效的恩赐。"""
        return {k: c for k, c in character.boons.items() if c.status == BOON_ACTIVE}

    def target_level(self, character: CharacterState, pathway_id: str) -> int:
        """下一次请求授予的层级。"""
        contract = character.boons.get(pathway_id)
        if contract is None or contract.status != BOON_ACTIVE:
            return FIRST_LEVEL
        return contract.level - 1

    def assess(self, run: RunState, formula: Formula) -> RiskReport:
        """一次祈祷授予的风险构成与阻碍。"""
        character = run.character
        adv = self._config.advancement
        report = RiskReport(pathway=formula.pathway, sequence=formula.sequence)
        pathway = self._content.pathways[formula.pathway]
        if (
            formula.kind is not FormulaKind.GRANT
            or pathway.kind is PathwayKind.STANDARD
        ):
            report.blockers.append("这不是一份恩赐祈祷")
            return report
        target = self.target_level(character, formula.pathway)
        if formula.sequence > target:
            report.blockers.append("你已经拥有这一层恩赐")
        if formula.sequence == ANGEL_LEVEL and (
            self._angel_grants(run, formula.pathway)
            >= self._cfg.angel_grants_per_pathway
        ):
            report.blockers.append("这条途径的序列一恩赐已全部授出")
        report.lines.append(("基础风险", adv.base_risk_by_sequence[formula.sequence]))
        if formula.sequence < target:
            report.lines.append(("越级", adv.skip_each * (target - formula.sequence)))
        contract = character.boons.get(formula.pathway)
        if contract is not None and contract.status == BOON_ACTIVE:
            full = self._config.digestion.full
            unpracticed = (full - contract.adaptation) / full
            if unpracticed:
                report.lines.append(
                    ("运用尚浅", int(adv.undigested_factor * unpracticed))
                )
        if character.load:
            report.lines.append(("失控负荷", character.load // adv.load_divisor))
        polluted = sum(character.pollution.values())
        if polluted:
            report.lines.append(("污染", polluted * adv.pollution_factor))
        relation = self._relation_risk(character, formula.pathway)
        if relation:
            report.lines.append(("力量冲突", relation))
        if formula.ritual is not None:
            template = self._content.projects[formula.ritual]
            progress = character.projects.get(formula.ritual)
            if not ritual_complete(template, progress, character):
                report.lines.append(("仪式未完成", adv.ritual_gap))
        for item, count in formula.main.items():
            if character.items.get(item, 0) < count:
                report.blockers.append(
                    f"缺少祭品：{self._content.materials[item].name}"
                )
        raw = sum(value for _, value in report.lines)
        report.total = min(max(raw, adv.risk_min), adv.risk_max)
        return report

    def grant(self, run: RunState, formula: Formula) -> GrantOutcome:
        """祈祷并结算授予；阻碍存在时不消耗祭品。"""
        report = self.assess(run, formula)
        if report.blockers:
            return GrantOutcome(False, list(report.blockers))
        character = run.character
        for item, count in formula.main.items():
            character.items[item] -= count
            if character.items[item] <= 0:
                del character.items[item]
        if self._dice.roll(run, "恩赐授予", ROLL_SIDES) <= report.total:
            self._effects.change_stat(character, Stat.LIFE, -self._cfg.failure_life)
            self._control.add(run, self._cfg.failure_load)
            return GrantOutcome(False, ["赐予的力量没能在你身上稳定下来"])
        previous = self.active(character).get(formula.pathway)
        contract = BoonContract(
            level=formula.sequence,
            skipped=formula.sequence < self.target_level(character, formula.pathway),
        )
        if formula.sequence == DIVINE_LEVEL:
            contract.expires_day = run.world.day + self._cfg.divine_grant_days
            character.credentials.add(self._config.ascension.divine_credential)
            contract.previous_level = previous.level if previous is not None else None
        if formula.sequence == ANGEL_LEVEL:
            key = f"{ANGEL_GRANTS_KEY}{formula.pathway}"
            run.world.stock[key] = run.world.stock.get(key, 0) + 1
        character.boons[formula.pathway] = contract
        base = self._config.advancement.base_risk_by_sequence[formula.sequence]
        self._control.add(run, base // self._config.advancement.success_load_divisor)
        name = self._content.sequence(formula.pathway, formula.sequence).name
        return GrantOutcome(True, [f"你得到了恩赐：{name}"])

    def initiate(self, run: RunState, pathway_id: str) -> list[str]:
        """开局：角色刚接受所选体系的第一层恩赐。"""
        character = run.character
        character.boons[pathway_id] = BoonContract(level=FIRST_LEVEL)
        character.focus = pathway_id
        base = self._config.advancement.base_risk_by_sequence[FIRST_LEVEL]
        self._control.add(run, base // self._config.advancement.success_load_divisor)
        name = self._content.sequence(pathway_id, FIRST_LEVEL).name
        return [f"你得到了恩赐：{name}"]

    def daily(self, run: RunState) -> list[str]:
        """日终：短暂的序列零授予到期，回落到原有层级。"""
        notes: list[str] = []
        for pathway_id, contract in self.active(run.character).items():
            if not contract.expires_day or run.world.day + 1 < contract.expires_day:
                continue
            if contract.previous_level is None:
                contract.status = BOON_REVOKED
            else:
                contract.level = contract.previous_level
                contract.expires_day = 0
                contract.previous_level = None
            notes.append(f"{self._content.pathways[pathway_id].name}的神性授予结束了")
        return notes

    def _angel_grants(self, run: RunState, pathway_id: str) -> int:
        return run.world.stock.get(f"{ANGEL_GRANTS_KEY}{pathway_id}", 0)

    def _relation_risk(self, character: CharacterState, pathway_id: str) -> int:
        held = {p.pathway for p in character.absorbed} | set(self.active(character))
        held.discard(pathway_id)
        risks = [
            self._cfg.relation_risk[self._relation(pathway_id, o).value] for o in held
        ]
        return max(risks, default=0)

    def _relation(self, a: str, b: str) -> Relation:
        for pair in self._content.compatibilities:
            if {pair.a, pair.b} == {a, b}:
                return pair.relation
        return Relation.UNKNOWN
