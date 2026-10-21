"""扮演与消化：用行为事实判定守则，计算消化、违背、沉溺与人性（设计第四、十三篇）。"""

import math
from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.effects import EffectApplier
from schemas.behavior import ActingRule, BehaviorFact, FactResult, RuleBranch
from schemas.character import CharacterState
from schemas.character_parts import BOON_ACTIVE, Absorbed, RuleKnowledge, RuleStage
from schemas.config import GameConfig
from schemas.stats import Stat
from schemas.world_state import RunState

ECHO_CLEAR = "清晰"
ECHO_FAINT = "微弱"
ECHO_NONE = "无变化"
ECHO_CONFLICT = "冲突"
COOLDOWN_HUMANITY = "自我生活·人性"
COOLDOWN_INDULGENCE = "自我生活·沉溺"
PERCENT = 100


@dataclass(frozen=True, slots=True)
class SettledFact:
    """一份已确定结果的行为事实。"""

    fact: BehaviorFact
    result: FactResult


@dataclass(slots=True)
class ActingReport:
    """一次实践结算的反馈。"""

    echo: str = ECHO_NONE
    gained: int = 0
    violations: int = 0
    completed: bool = False
    notes: list[str] = field(default_factory=list)


class ActingEvaluator:
    """依据当前序列守则结算行为事实。"""

    def __init__(
        self, content: ContentLibrary, config: GameConfig, effects: EffectApplier
    ) -> None:
        self._content = content
        self._digestion = config.digestion
        self._acting = config.acting
        self._control = config.control
        self._boons = config.boons
        self._effects = effects

    def settle(self, run: RunState, facts: list[SettledFact]) -> ActingReport:
        """结算同一行动产生的全部行为事实。"""
        report = ActingReport()
        character = run.character
        boon = self.focused_boon(character)
        if not facts:
            return report
        if boon is not None:
            level = character.boons[boon].level
            rules = self._content.sequence(boon, level).rules
        elif character.pathway is not None and character.sequence is not None:
            rules = self._content.sequence(character.pathway, character.sequence).rules
        else:
            return report
        valid_hits: list[tuple[ActingRule, SettledFact]] = []
        violated = False
        for settled in facts:
            for rule in rules:
                if any(_matches(b, settled) for b in rule.violation):
                    violated = True
                elif any(_matches(b, settled) for b in rule.valid):
                    valid_hits.append((rule, settled))
            self._note_early_acting(character, settled)
        if violated:
            self._violate(run, report)
            return report
        if valid_hits:
            self._practice(run, valid_hits, report)
        return report

    def focused_boon(self, character: CharacterState) -> str | None:
        """当前主要实践目标若为生效中的恩赐契约，返回其体系编号。"""
        focus = character.focus
        if focus is None or focus not in character.boons:
            return None
        if character.boons[focus].status != BOON_ACTIVE:
            return None
        return focus

    def natural(self, run: RunState) -> int:
        """日终自然消化：只作用于一份符合条件的未完成份额。"""
        portion = self._target_portion(run.character, natural=True)
        if portion is None:
            return 0
        gain = self._digestion.natural_by_sequence[portion.sequence]
        self._advance(run, portion, gain, ActingReport())
        return gain

    def self_life(self, run: RunState) -> list[str]:
        """一天有效的自我生活：降低沉溺、恢复人性（各有冷却）。"""
        character = run.character
        day = run.world.day
        notes: list[str] = []
        character.practice_streak = 0
        if character.cooldowns.get(COOLDOWN_INDULGENCE, 0) <= day:
            self._effects.change_stat(
                character, Stat.INDULGENCE, -self._acting.self_life_indulgence
            )
            character.cooldowns[COOLDOWN_INDULGENCE] = (
                day + self._acting.indulgence_cooldown_days
            )
            notes.append("你记起了自己是谁")
        if character.cooldowns.get(COOLDOWN_HUMANITY, 0) <= day:
            self._effects.change_stat(
                character, Stat.HUMANITY, self._acting.self_life_humanity
            )
            character.cooldowns[COOLDOWN_HUMANITY] = (
                day + self._acting.humanity_cooldown_days
            )
            notes.append("人性回温")
        return notes

    def self_life_ready(self, run: RunState) -> bool:
        """自我生活的沉溺或人性收益是否已过冷却。"""
        day = run.world.day
        cooldowns = run.character.cooldowns
        return (
            cooldowns.get(COOLDOWN_INDULGENCE, 0) <= day
            or cooldowns.get(COOLDOWN_HUMANITY, 0) <= day
        )

    def review(self, run: RunState, rule_id: str, correct: bool) -> str:
        """复盘一条守则猜想：吻合则记为一次复盘，满足证据簇数后验证。"""
        knowledge = run.character.rules.setdefault(rule_id, RuleKnowledge())
        if not correct:
            knowledge.conflicts += 1
            return "解释与事实冲突"
        knowledge.reviewed = True
        if len(knowledge.clusters) >= self._digestion.verify_clusters:
            knowledge.stage = RuleStage.VERIFIED
            return "守则已验证"
        knowledge.stage = max(knowledge.stage, RuleStage.GUESS, key=_stage_rank)
        return "解释吻合，仍需更多不同的证据"

    def early_acting_bonus(self, character: CharacterState, sequence: int) -> int:
        """晋升成功时兑现的提前扮演消化量（有上限，只用一次）。"""
        base = self._digestion.practice_base_by_sequence[sequence]
        cap = self._digestion.full * self._digestion.early_acting_cap_percent // PERCENT
        bonus = min(len(character.early_acting) * base, cap)
        character.early_acting.clear()
        return bonus

    def _practice(
        self,
        run: RunState,
        hits: list[tuple[ActingRule, SettledFact]],
        report: ActingReport,
    ) -> None:
        character = run.character
        boon = self.focused_boon(character)
        portion = None if boon else self._target_portion(character, natural=False)
        best = max(
            hits,
            key=lambda hit: self._digestion.intensity_factors[hit[1].fact.intensity],
        )
        rule, settled = best
        self._learn(character, rule, settled.fact.cluster)
        if boon is not None:
            base = self._digestion.practice_base_by_sequence[
                character.boons[boon].level
            ]
        elif portion is not None:
            base = self._digestion.practice_base_by_sequence[portion.sequence]
        else:
            report.echo = ECHO_NONE
            return
        novelty = self._novelty(run, settled.fact.cluster)
        gain = math.floor(
            base
            * self._digestion.intensity_factors[settled.fact.intensity]
            * novelty
            * self._distance(character)
        )
        if character.practice_day != run.world.day:
            character.practice_day = run.world.day
            character.practice_gain = 0
            character.practice_streak += 1
            if character.practice_streak % self._acting.streak_days == 0:
                self._effects.change_stat(
                    character, Stat.INDULGENCE, self._acting.streak_indulgence
                )
        room = base * self._digestion.daily_cap_multiplier - character.practice_gain
        gain = max(min(gain, room), 0)
        character.practice_gain += gain
        if boon is not None:
            self._adapt(character, boon, gain, report)
        elif portion is not None:
            self._advance(run, portion, gain, report)
        report.gained += gain
        report.echo = (
            ECHO_CLEAR if gain >= base else ECHO_FAINT if gain > 0 else ECHO_NONE
        )

    def _advance(
        self, run: RunState, portion: Absorbed, gain: int, report: ActingReport
    ) -> None:
        before = portion.progress
        portion.progress = min(portion.progress + gain, self._digestion.full)
        if before < self._digestion.full <= portion.progress:
            self._effects.change_stat(
                run.character, Stat.LOAD, -self._control.digestion_relief
            )
            report.completed = True
            report.notes.append("消化完成：力量与你之间的隔膜消失了")

    def _adapt(
        self, character: CharacterState, boon: str, gain: int, report: ActingReport
    ) -> None:
        contract = character.boons[boon]
        full = self._digestion.full
        before = contract.adaptation
        contract.adaptation = min(before + gain, full)
        crossed = sum(
            1 for s in self._boons.mark_steps if before < s <= contract.adaptation
        )
        if crossed:
            pathway = self._content.pathways[boon]
            self._effects.change_pollution(
                character, pathway.provider or pathway.name, crossed
            )
            contract.marks_given += crossed
            report.notes.append("提供者的印记更深了一些")
        if before < full <= contract.adaptation:
            report.completed = True
            report.notes.append("适应完成：这一层授予已完全属于你的运用")

    def _violate(self, run: RunState, report: ActingReport) -> None:
        character = run.character
        self._effects.change_stat(character, Stat.LOAD, self._acting.violation_load)
        self._effects.change_stat(
            character, Stat.INDULGENCE, self._acting.violation_indulgence
        )
        report.echo = ECHO_CONFLICT
        report.violations += 1
        report.notes.append("体内的力量与你的行为相互冲撞")

    def _learn(self, character: CharacterState, rule: ActingRule, cluster: str) -> None:
        knowledge = character.rules.setdefault(rule.id, RuleKnowledge())
        if knowledge.stage is RuleStage.UNKNOWN:
            knowledge.stage = RuleStage.GUESS
        if cluster not in knowledge.clusters:
            knowledge.clusters.append(cluster)
        if (
            knowledge.reviewed
            and len(knowledge.clusters) >= self._digestion.verify_clusters
        ):
            knowledge.stage = RuleStage.VERIFIED

    def _novelty(self, run: RunState, cluster: str) -> float:
        day = run.world.day
        window = self._digestion.novelty_window_days
        uses = [d for d in run.world.clusters.get(cluster, []) if day - d < window]
        factors = self._digestion.novelty_factors
        factor = factors[min(len(uses), len(factors) - 1)]
        run.world.clusters[cluster] = [*uses, day]
        return factor

    def _distance(self, character: CharacterState) -> float:
        dig = self._digestion
        index = sum(1 for t in dig.distance_thresholds if character.indulgence >= t)
        return dig.distance_factors[index]

    def _target_portion(
        self, character: CharacterState, natural: bool
    ) -> Absorbed | None:
        candidates = [
            p
            for p in character.absorbed
            if p.progress < self._digestion.full
            and (not natural or self._digestion.natural_by_sequence[p.sequence] > 0)
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda p: (p.sequence, p.acquired_day))

    def _note_early_acting(
        self, character: CharacterState, settled: SettledFact
    ) -> None:
        if character.pathway is None or character.sequence in (None, 0):
            return
        assert character.sequence is not None
        upcoming = self._content.sequence(character.pathway, character.sequence - 1)
        allowed = set(upcoming.early_acting)
        cluster = settled.fact.cluster
        if allowed & set(settled.fact.tags) and cluster not in character.early_acting:
            character.early_acting.append(cluster)


def _matches(branch: RuleBranch, settled: SettledFact) -> bool:
    tags = set(settled.fact.tags)
    fact = settled.fact
    return (
        set(branch.all_tags) <= tags
        and (not branch.any_tags or bool(tags & set(branch.any_tags)))
        and not tags & set(branch.no_tags)
        and (not branch.positions or fact.position in branch.positions)
        and (not branch.results or settled.result in branch.results)
        and set(branch.contexts) <= set(fact.contexts)
    )


def _stage_rank(stage: RuleStage) -> int:
    return (RuleStage.UNKNOWN, RuleStage.GUESS, RuleStage.VERIFIED).index(stage)
