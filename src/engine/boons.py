"""外神恩赐：授予风险与结算、提供者容量、印记底线、周期义务与撤权（设计第十八篇）。"""

from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.abilities import AbilityRegistry
from engine.advancement import RiskReport
from engine.control import ControlSystem
from engine.derived import DerivedStats
from engine.dice import Dice
from engine.effects import EffectApplier
from schemas.beyond import Relation
from schemas.character import CharacterState
from schemas.character_parts import BoonContract
from schemas.config import GameConfig
from schemas.materials import Formula, FormulaKind
from schemas.pathways import PathwayKind
from schemas.stats import Stat
from schemas.world_state import RunState

ACTIVE = "生效"
REVOKED = "已撤回"
ROLL_SIDES = 10000
FIRST_LEVEL = 9
PROJECT_SUCCESS = "成功"
CAPACITY_KEY = "恩赐占用："


@dataclass(slots=True)
class GrantOutcome:
    """一次授予的结果。"""

    success: bool
    notes: list[str] = field(default_factory=list)


class BoonSystem:
    """处理恩赐契约。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        abilities: AbilityRegistry,
        derived: DerivedStats,
        effects: EffectApplier,
        control: ControlSystem,
        dice: Dice,
    ) -> None:
        self._content = content
        self._config = config
        self._cfg = config.boons
        self._abilities = abilities
        self._derived = derived
        self._effects = effects
        self._control = control
        self._dice = dice

    def active(self, character: CharacterState) -> dict[str, BoonContract]:
        """仍然生效的契约。"""
        return {k: c for k, c in character.boons.items() if c.status == ACTIVE}

    def target_level(self, character: CharacterState, pathway_id: str) -> int:
        """下一次请求授予的层级。"""
        contract = character.boons.get(pathway_id)
        if contract is None or contract.status != ACTIVE:
            return FIRST_LEVEL
        return contract.level - 1

    def assess(self, run: RunState, formula: Formula) -> RiskReport:
        """一份授权规程的风险构成与阻碍。"""
        character = run.character
        cfg = self._cfg
        adv = self._config.advancement
        report = RiskReport(pathway=formula.pathway, sequence=formula.sequence)
        pathway = self._content.pathways[formula.pathway]
        if (
            formula.kind is not FormulaKind.GRANT
            or pathway.kind is PathwayKind.STANDARD
        ):
            report.blockers.append("这不是一份授权规程")
            return report
        target = self.target_level(character, formula.pathway)
        if formula.sequence > target:
            report.blockers.append("你已经拥有这一层授权")
        report.lines.append(("基础风险", adv.base_risk_by_sequence[formula.sequence]))
        if formula.sequence < target:
            report.lines.append(("跳阶", adv.skip_each * (target - formula.sequence)))
        contract = character.boons.get(formula.pathway)
        if contract is not None and contract.status == ACTIVE:
            full = self._config.digestion.full
            unadapted = (full - contract.adaptation) / full
            if unadapted:
                report.lines.append(("未适应", int(adv.undigested_factor * unadapted)))
        if character.load:
            report.lines.append(("失控负荷", character.load // adv.load_divisor))
        polluted = sum(character.pollution.values())
        if polluted:
            report.lines.append(("污染", polluted * adv.pollution_factor))
        relation = self._relation_risk(character, formula.pathway)
        if relation:
            report.lines.append(("兼容附加", relation))
        others = len([k for k in self.active(character) if k != formula.pathway])
        if others:
            report.lines.append(("其他提供者", others * cfg.other_provider_risk))
        if formula.ritual is not None:
            progress = character.projects.get(formula.ritual)
            if progress is None or progress.status != PROJECT_SUCCESS:
                report.lines.append(("程序未完成", adv.ritual_gap))
        for item, count in formula.main.items():
            if character.items.get(item, 0) < count:
                report.blockers.append(
                    f"缺少祭品：{self._content.materials[item].name}"
                )
        if self._capacity_left(run, formula.pathway) < self._cost(formula.sequence):
            report.blockers.append("提供者已无力再授予这一层")
        raw = sum(value for _, value in report.lines)
        report.total = min(max(raw, adv.risk_min), adv.risk_max)
        return report

    def grant(self, run: RunState, formula: Formula) -> GrantOutcome:
        """请求授予并结算；阻碍存在时不消耗祭品。"""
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
            return GrantOutcome(False, ["新的力量没能在你身上稳定下来"])
        previous = character.boons.get(formula.pathway)
        old_cost = (
            self._cost(previous.level) if previous and previous.status == ACTIVE else 0
        )
        key = f"{CAPACITY_KEY}{formula.pathway}"
        run.world.stock[key] = (
            run.world.stock.get(key, 0) + self._cost(formula.sequence) - old_cost
        )
        character.boons[formula.pathway] = BoonContract(
            level=formula.sequence,
            obligation_day=run.world.day + self._cfg.obligation_days,
        )
        base = self._config.advancement.base_risk_by_sequence[formula.sequence]
        self._control.add(run, base // self._config.advancement.success_load_divisor)
        self.apply_mark_floor(character)
        name = self._content.sequence(formula.pathway, formula.sequence).name
        return GrantOutcome(True, [f"你得到了授予：{name}"])

    def fulfil(self, run: RunState, pathway_id: str) -> list[str]:
        """履行一次周期义务。"""
        character = run.character
        contract = character.boons[pathway_id]
        if character.cash < self._cfg.obligation_cash:
            return ["你备不齐这次供奉"]
        self._effects.change_stat(character, Stat.CASH, -self._cfg.obligation_cash)
        contract.obligation_day = run.world.day + self._cfg.obligation_days
        return ["你履行了对提供者的义务"]

    def daily(self, run: RunState) -> list[str]:
        """日终：印记底线与逾期撤权。"""
        notes: list[str] = []
        character = run.character
        for pathway_id, contract in self.active(character).items():
            if run.world.day > contract.obligation_day + self._cfg.grace_days:
                self.revoke(run, pathway_id)
                notes.append("你没有履行义务，授予被撤回了")
        self.apply_mark_floor(character)
        return notes

    def revoke(self, run: RunState, pathway_id: str) -> None:
        """撤回授予：能力消失、容量释放，印记保留。"""
        contract = run.character.boons[pathway_id]
        key = f"{CAPACITY_KEY}{pathway_id}"
        run.world.stock[key] = max(
            run.world.stock.get(key, 0) - self._cost(contract.level), 0
        )
        contract.status = REVOKED
        if run.character.focus == pathway_id:
            run.character.focus = None

    def apply_mark_floor(self, character: CharacterState) -> None:
        """持续授权的印记强度不低于该层底线。"""
        for pathway_id, contract in self.active(character).items():
            source = self._provider(pathway_id)
            floor = self._cfg.mark_floor_by_sequence[contract.level]
            if character.pollution.get(source, 0) < floor:
                character.pollution[source] = floor

    def _provider(self, pathway_id: str) -> str:
        pathway = self._content.pathways[pathway_id]
        return pathway.provider or pathway.name

    def _cost(self, level: int) -> int:
        return self._cfg.capacity_cost_by_sequence[level]

    def _capacity_left(self, run: RunState, pathway_id: str) -> int:
        used = run.world.stock.get(f"{CAPACITY_KEY}{pathway_id}", 0)
        return self._cfg.provider_capacity - used

    def _relation_risk(self, character: CharacterState, pathway_id: str) -> int:
        held = {p.pathway for p in character.absorbed} | set(self.active(character))
        held.discard(pathway_id)
        risks = [
            self._cfg.relation_risk[self._relation(pathway_id, other).value]
            for other in held
        ]
        return max(risks, default=0)

    def _relation(self, a: str, b: str) -> Relation:
        for pair in self._content.compatibilities:
            if {pair.a, pair.b} == {a, b}:
                return pair.relation
        return Relation.UNKNOWN
