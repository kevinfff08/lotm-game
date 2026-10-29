"""案件（项目）：阶段推进、成本、检定、凭据与成败（设计第十五篇）。"""

from collections.abc import Callable
from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.checks import CheckResolver
from engine.conditions import ConditionEvaluator
from engine.effects import CREDENTIAL_EXPIRY, EffectApplier
from schemas.character import CharacterState
from schemas.character_parts import ProjectProgress
from schemas.events import Cost
from schemas.projects import ProjectCategory, ProjectTemplate, Stage
from schemas.stats import Stat
from schemas.world_state import RunState

DISCOVERED = "可筹备"
ACTIVE = "进行中"
PAUSED = "暂停"
PENDING = "待裁决"
SUCCEEDED = "成功"
FAILED = "失败"
ABANDONED = "已放弃"


@dataclass(slots=True)
class ProjectDay:
    """项目推进一天的结果。"""

    notes: list[str] = field(default_factory=list)
    event: str | None = None


class ProjectRunner:
    """推进玩家的主动项目。"""

    def __init__(
        self,
        content: ContentLibrary,
        conditions: ConditionEvaluator,
        checks: CheckResolver,
        effects: EffectApplier,
    ) -> None:
        self._content = content
        self._risk: Callable[[RunState, Stage], tuple[bool, tuple[str, ...]]] | None = (
            None
        )
        self._conditions = conditions
        self._checks = checks
        self._effects = effects

    def attach_risk(
        self, resolver: Callable[[RunState, Stage], tuple[bool, tuple[str, ...]]]
    ) -> None:
        """接入阶段专属风险的裁决方（源质融合、承接、容纳、授予）。"""
        self._risk = resolver

    def stage(self, run: RunState, project_id: str) -> Stage:
        """项目当前阶段。"""
        progress = run.character.projects[project_id]
        return self._content.projects[project_id].stages[progress.stage]

    def reachable(self, run: RunState, project_id: str) -> bool:
        """案件的进入条件此刻是否成立（途径、位格、地点等）；不成立的不列入可着手。"""
        return self._conditions.holds(self._content.projects[project_id].entry, run)

    def blockers(self, run: RunState, project_id: str) -> list[str]:
        """开始或继续当前阶段前的缺项。"""
        template = self._content.projects[project_id]
        progress = run.character.projects.get(project_id)
        if progress is None:
            return ["尚未发现这个案件"]
        if progress.status in (SUCCEEDED, FAILED, ABANDONED) and not (
            self.can_repeat(project_id)
            and (progress.status != SUCCEEDED or self.repeats_after_success(project_id))
        ):
            return [f"案件已{progress.status}"]
        reasons = self._conditions.missing(template.entry, run)
        stage = template.stages[progress.stage]
        reasons += self._conditions.missing(stage.start, run)
        if progress.status != ACTIVE:
            reasons += self._affordability(run, stage.upfront)
        return reasons

    def begin(self, run: RunState, project_id: str) -> list[str]:
        """开始或恢复项目的当前阶段；成功则成为主动项目。"""
        reasons = self.blockers(run, project_id)
        if reasons:
            return reasons
        progress = run.character.projects[project_id]
        if progress.status == SUCCEEDED:
            self._restart(progress)
        stage = self.stage(run, project_id)
        if progress.status != ACTIVE:
            self._pay(run, stage.upfront)
            if progress.status != PAUSED:
                progress.days = 0
        progress.status = ACTIVE
        run.character.active_project = project_id
        return []

    def work_day(self, run: RunState) -> ProjectDay:
        """主动项目推进一天；阶段末尾返回阶段事件或直接裁决。"""
        result = ProjectDay()
        project_id = run.character.active_project
        if project_id is None:
            return result
        progress = run.character.projects[project_id]
        stage = self.stage(run, project_id)
        if not self._conditions.holds(stage.start, run) or self._affordability(
            run, stage.daily
        ):
            self._pause(run, progress, stage, result, "条件中断，案件暂停")
            return result
        self._pay(run, stage.daily)
        progress.days += 1
        if progress.days < stage.days:
            return result
        if stage.event is not None:
            progress.status = PENDING
            result.event = stage.event
            return result
        result.notes += self.conclude(run, project_id)
        return result

    def conclude(self, run: RunState, project_id: str) -> list[str]:
        """裁决当前阶段：末尾成本、检定、成果、进入下一阶段或结束。"""
        template = self._content.projects[project_id]
        progress = run.character.projects[project_id]
        stage = template.stages[progress.stage]
        if self._affordability(run, stage.final):
            progress.status = PAUSED
            run.character.active_project = None
            return ["无法支付阶段末尾的费用，案件暂停"]
        self._pay(run, stage.final)
        success = True
        notes: list[str] = []
        if stage.risk is not None and self._risk is not None:
            success, risk_notes = self._risk(run, stage)
            notes += list(risk_notes)
        elif stage.check is not None:
            success = self._checks.roll(stage.check, run).success
        if not success:
            for effect in stage.failure:
                notes += self._effects.apply(effect, run)
            progress.attempts += 1
            progress.days = 0
            progress.status = PAUSED
            run.character.active_project = None
            return [f"阶段「{stage.name}」失败", *notes]
        for effect in stage.completion:
            notes += self._effects.apply(effect, run)
        if stage.credential:
            run.character.credentials.add(stage.credential)
            if stage.credential_days:
                expiry = f"{CREDENTIAL_EXPIRY}{stage.credential}"
                run.character.cooldowns[expiry] = run.world.day + stage.credential_days
        progress.days = 0
        if progress.stage + 1 < len(template.stages):
            progress.stage += 1
            progress.status = DISCOVERED
            run.character.active_project = None
            return [f"阶段「{stage.name}」完成", *notes]
        return [*notes, *self._finish(run, template, progress)]

    def abandon(self, run: RunState, project_id: str) -> list[str]:
        """放弃案件：结束后续阶段，已发生的结果保留；可重复的案件回到可着手。"""
        template = self._content.projects[project_id]
        progress = run.character.projects[project_id]
        if not template.abandonable:
            raise ValueError("这个案件不能放弃")
        if run.character.active_project == project_id:
            run.character.active_project = None
        if self.can_repeat(project_id):
            self._restart(progress)
        else:
            progress.status = ABANDONED
        return [f"你放下了「{template.name}」"]

    def can_repeat(self, project_id: str) -> bool:
        """项目在放弃或失败后能否重新开始。"""
        return self._content.projects[project_id].repeatable

    def repeats_after_success(self, project_id: str) -> bool:
        """项目成功后能否再次进行：只有材料搜寻会再次需要，仪式等成果不重复领取。"""
        template = self._content.projects[project_id]
        return template.repeatable and template.category is ProjectCategory.MATERIAL

    def _finish(
        self, run: RunState, template: ProjectTemplate, progress: ProjectProgress
    ) -> list[str]:
        notes = [f"案件「{template.name}」了结"]
        for effect in template.success:
            notes += self._effects.apply(effect, run)
        progress.status = SUCCEEDED
        run.character.active_project = None
        return notes

    def _pause(
        self,
        run: RunState,
        progress: ProjectProgress,
        stage: Stage,
        result: ProjectDay,
        note: str,
    ) -> None:
        if stage.uninterruptible:
            progress.status = FAILED
            for effect in stage.failure:
                result.notes += self._effects.apply(effect, run)
            result.notes.append("不可中断的仪式被打断，案件失败")
            project_id = run.character.active_project
            if project_id is not None and self.can_repeat(project_id):
                self._restart(progress)
        else:
            progress.status = PAUSED
            result.notes.append(note)
        run.character.active_project = None

    @staticmethod
    def _restart(progress: ProjectProgress) -> None:
        """可重复项目回到可筹备状态，从第一阶段重新开始。"""
        progress.status = DISCOVERED
        progress.stage = 0
        progress.days = 0

    def _affordability(self, run: RunState, cost: Cost) -> list[str]:
        character = run.character
        reasons: list[str] = []
        if cost.cash > character.cash:
            reasons.append(f"需要{cost.cash}便士")
        if cost.spirituality > character.spirituality:
            reasons.append("灵性不足")
        for item, count in cost.items.items():
            if character.items.get(item, 0) < count:
                reasons.append(f"缺少{self._content.materials[item].name}×{count}")
        return reasons

    def _pay(self, run: RunState, cost: Cost) -> None:
        character = run.character
        self._effects.change_stat(character, Stat.CASH, -cost.cash)
        self._effects.change_stat(character, Stat.SPIRITUALITY, -cost.spirituality)
        self._effects.change_stat(character, Stat.LIFE, -cost.life)
        for item, count in cost.items.items():
            character.items[item] -= count
            if character.items[item] <= 0:
                del character.items[item]


def timed_credentials(template: ProjectTemplate) -> set[str]:
    """项目发放的带期限凭据：阶段凭据及阶段完成、项目成功效果中设了期限的凭据。"""
    timed = {
        s.credential for s in template.stages if s.credential and s.credential_days
    }
    effects = [*template.success, *(e for s in template.stages for e in s.completion)]
    for effect in effects:
        if effect.credential_days:
            timed.update(effect.credentials)
    return timed


def ritual_complete(
    template: ProjectTemplate,
    progress: ProjectProgress | None,
    character: CharacterState,
) -> bool:
    """仪式项目已经成功，且它发放的带期限凭据仍然有效（例如“契约期内服药”）。"""
    if progress is None or progress.status != SUCCEEDED:
        return False
    return timed_credentials(template) <= character.credentials
