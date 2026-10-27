"""行动目录：全部基础行动的编号、入口、可连续天数与可选性（设计第十四篇）。"""

import enum
from dataclasses import dataclass

from engine.assembly import Engine
from engine.people import npc_at
from engine.projects import ACTIVE, DISCOVERED, PAUSED, SUCCEEDED
from schemas.character_parts import FormulaStage
from schemas.materials import FormulaKind
from schemas.stats import Attribute
from schemas.world_state import RunState


class Entry(enum.StrEnum):
    """六个行动入口。"""

    LIFE = "生活"
    INVESTIGATE = "调查"
    SOCIAL = "社交与交易"
    PATHWAY = "途径与非凡"
    TRAVEL = "旅行"
    GOALS = "长期目标"


class ActionId(enum.StrEnum):
    """基础行动。"""

    WORK = "谋生"
    REST = "安全休养"
    SELF_LIFE = "自我生活"
    TRAIN = "属性训练"
    INVESTIGATE = "定向调查"
    RESEARCH = "阅读研究"
    REVIEW = "复盘"
    APPRAISE = "鉴定"
    CHANGE_JOB = "更换工作"
    VISIT = "拜访交涉"
    MARKET = "买卖交换"
    JOIN = "加入组织"
    LEAVE = "离开组织"
    SERVICE = "组织兑换"
    PROMOTE = "申请职位"
    PRACTICE = "途径实践"
    BREW = "调配魔药"
    DRINK = "服用魔药"
    ABILITY = "运用能力"
    GRANT = "请求授予"
    FOCUS = "设定实践目标"
    TRAVEL = "普通旅行"
    PROJECT = "项目推进"
    CLOSURE = "结束人生叙事"


ENTRY_OF = {
    ActionId.WORK: Entry.LIFE,
    ActionId.REST: Entry.LIFE,
    ActionId.SELF_LIFE: Entry.LIFE,
    ActionId.TRAIN: Entry.LIFE,
    ActionId.CHANGE_JOB: Entry.LIFE,
    ActionId.INVESTIGATE: Entry.INVESTIGATE,
    ActionId.RESEARCH: Entry.INVESTIGATE,
    ActionId.REVIEW: Entry.INVESTIGATE,
    ActionId.APPRAISE: Entry.INVESTIGATE,
    ActionId.VISIT: Entry.SOCIAL,
    ActionId.MARKET: Entry.SOCIAL,
    ActionId.JOIN: Entry.SOCIAL,
    ActionId.LEAVE: Entry.SOCIAL,
    ActionId.SERVICE: Entry.SOCIAL,
    ActionId.PROMOTE: Entry.SOCIAL,
    ActionId.PRACTICE: Entry.PATHWAY,
    ActionId.BREW: Entry.PATHWAY,
    ActionId.DRINK: Entry.PATHWAY,
    ActionId.ABILITY: Entry.PATHWAY,
    ActionId.GRANT: Entry.PATHWAY,
    ActionId.FOCUS: Entry.PATHWAY,
    ActionId.TRAVEL: Entry.TRAVEL,
    ActionId.PROJECT: Entry.GOALS,
    ActionId.CLOSURE: Entry.GOALS,
}
REPEATABLE = frozenset(
    {
        ActionId.WORK,
        ActionId.REST,
        ActionId.SELF_LIFE,
        ActionId.TRAIN,
        ActionId.INVESTIGATE,
        ActionId.RESEARCH,
        ActionId.VISIT,
        ActionId.PRACTICE,
    }
)
PLAN_LENGTHS = (1, 7, 30)
USABLE = (FormulaStage.UNVERIFIED, FormulaStage.VERIFIED)


@dataclass(frozen=True, slots=True)
class ActionOption:
    """一个可执行（或展示缺项）的具体行动。"""

    action: ActionId
    label: str
    target: str | None
    lengths: tuple[int, ...]
    reasons: tuple[str, ...]
    detail: str | None = None

    @property
    def entry(self) -> Entry:
        """所属入口。"""
        return ENTRY_OF[self.action]


class ActionCatalog:
    """列出当前可选的行动。"""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def options(self, run: RunState) -> list[ActionOption]:
        """全部行动选项（含不可选者及原因）。"""
        result: list[ActionOption] = []
        result += self._life(run)
        result += self._investigate(run)
        result += self._social(run)
        result += self._pathway(run)
        result += self._travel(run)
        result += self._goals(run)
        return result

    def _option(
        self, action: ActionId, label: str, target: str | None, reasons: list[str]
    ) -> ActionOption:
        lengths = PLAN_LENGTHS if action in REPEATABLE else PLAN_LENGTHS[:1]
        return ActionOption(action, label, target, lengths, tuple(reasons))

    def _life(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        location = engine.content.locations[character.location]
        job = engine.content.jobs.get(character.job or "")
        work_reasons = []
        if job is None or job.id not in location.jobs:
            work_reasons.append("这里没有你能做的工作")
        elif not engine.conditions.holds(job.requires, run):
            work_reasons += engine.conditions.missing(job.requires, run)
        label = f"谋生（{job.name}，日薪{job.daily_pay}便士）" if job else "谋生"
        residence = engine.content.residences.get(character.residence)
        rest_label = (
            "安全休养" if residence and residence.safe else "休养（住处并不安全）"
        )
        options = [
            self._option(ActionId.WORK, label, job.id if job else None, work_reasons),
            self._option(ActionId.REST, rest_label, None, []),
            self._option(
                ActionId.SELF_LIFE, "自我生活（与亲友相处、处理私事）", None, []
            ),
        ]
        cap = (
            engine.config.living.mortal_training_cap
            if character.sequence is None
            else engine.config.living.beyonder_training_cap
        )
        for job_id in location.jobs:
            other = engine.content.jobs[job_id]
            if other.id == character.job:
                continue
            options.append(
                self._option(
                    ActionId.CHANGE_JOB,
                    f"另谋职业：{other.name}（日薪{other.daily_pay}便士）",
                    other.id,
                    engine.conditions.missing(other.requires, run),
                )
            )
        for attribute in Attribute:
            reasons = [] if character.attributes[attribute] < cap else ["已达训练上限"]
            options.append(
                self._option(
                    ActionId.TRAIN, f"训练{attribute.value}", attribute.value, reasons
                )
            )
        return options

    def _investigate(self, run: RunState) -> list[ActionOption]:
        character = run.character
        options = [
            self._option(ActionId.INVESTIGATE, "定向调查", None, []),
            self._option(ActionId.RESEARCH, "阅读研究", None, []),
        ]
        engine = self._engine
        for formula_id, stage in character.formulas.items():
            if stage is not FormulaStage.UNVERIFIED:
                continue
            formula = engine.content.formulas[formula_id]
            name = engine.content.sequence(formula.pathway, formula.sequence).name
            cost = engine.market.appraisal_cost(formula_id)
            reasons = [] if character.cash >= cost else [f"需要{cost}便士"]
            options.append(
                self._option(
                    ActionId.APPRAISE,
                    f"鉴定配方：{name}（{cost}便士，一日）",
                    formula_id,
                    reasons,
                )
            )
        guesses = [rule for rule, k in character.rules.items() if k.clusters]
        options.append(
            self._option(
                ActionId.REVIEW,
                "复盘扮演心得",
                None,
                [] if guesses else ["还没有可复盘的猜想"],
            )
        )
        return options

    def _social(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        options = [self._option(ActionId.MARKET, "前往黑市", None, [])]
        for listed in engine.content.npcs.values():
            npc = npc_at(listed, run.world.day, engine.calendar)
            if (
                not npc.absent
                and npc.location == character.location
                and npc.id in character.relations
            ):
                options.append(
                    self._option(ActionId.VISIT, f"拜访{npc.name}", npc.id, [])
                )
        for faction in engine.content.factions.values():
            if character.location not in faction.locations:
                continue
            membership = character.factions.get(faction.id)
            if membership is not None and membership.member:
                for view in engine.factions.services(run, faction.id):
                    label = f"{faction.name}：{view.label}"
                    if view.contribution or view.cash:
                        label += f"（贡献{view.contribution}，{view.cash}便士）"
                    options.append(
                        ActionOption(
                            ActionId.SERVICE,
                            label,
                            faction.id,
                            PLAN_LENGTHS[:1],
                            view.reasons,
                            str(view.index),
                        )
                    )
                reasons = engine.factions.promotion_blockers(run, faction.id)
                options.append(
                    self._option(
                        ActionId.PROMOTE,
                        f"{faction.name}：申请职位",
                        faction.id,
                        reasons,
                    )
                )
                options.append(
                    self._option(
                        ActionId.LEAVE, f"{faction.name}：离开", faction.id, []
                    )
                )
            elif faction.joinable:
                reasons = engine.factions.join_blockers(run, faction.id)
                options.append(
                    self._option(
                        ActionId.JOIN, f"加入{faction.name}", faction.id, reasons
                    )
                )
        return options

    def _pathway(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        reasons = (
            [] if engine.director.practice_available(run) else ["当前没有新的实践情境"]
        )
        if character.sequence is None:
            reasons = ["你还不是非凡者"]
        options = [self._option(ActionId.PRACTICE, "途径实践", None, reasons)]
        options += self._boon_options(run)
        for formula_id in character.formulas:
            formula = engine.content.formulas[formula_id]
            if formula.kind is FormulaKind.GRANT:
                continue
            blockers = engine.market.brew_blockers(run, formula_id)
            unrecorded = "" if formula.recorded else "（原著未载配方，仅需非凡特性）"
            name = engine.content.sequence(formula.pathway, formula.sequence).name
            options.append(
                self._option(
                    ActionId.BREW, f"调配：{name}{unrecorded}", formula_id, blockers
                )
            )
        for index, potion in enumerate(character.potions):
            name = engine.content.sequence(potion.pathway, potion.sequence).name
            options.append(
                self._option(ActionId.DRINK, f"服用：{name}魔药", str(index), [])
            )
        for ability in engine.abilities.owned(character):
            if ability.use_event is None:
                continue
            ready = character.cooldowns.get(f"能力：{ability.id}", 0) <= run.world.day
            reasons = [] if ready else ["能力尚在冷却"]
            if character.spirituality < ability.spirituality_cost:
                reasons.append("灵性不足")
            options.append(
                self._option(ActionId.ABILITY, ability.name, ability.id, reasons)
            )
        return options

    def _boon_options(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        options: list[ActionOption] = []
        for formula_id, stage in character.formulas.items():
            formula = engine.content.formulas[formula_id]
            if formula.kind is not FormulaKind.GRANT or stage not in USABLE:
                continue
            report = engine.boons.assess(run, formula)
            name = engine.content.sequence(formula.pathway, formula.sequence).name
            options.append(
                self._option(
                    ActionId.GRANT, f"请求授予：{name}", formula_id, report.blockers
                )
            )
        active = engine.boons.active(character)
        if active:
            current = character.focus
            label = "实践目标：体内魔药" + ("（当前）" if current is None else "")
            options.append(self._option(ActionId.FOCUS, label, None, []))
            for pathway_id in active:
                pathway = engine.content.pathways[pathway_id]
                mark = "（当前）" if current == pathway_id else ""
                options.append(
                    self._option(
                        ActionId.FOCUS,
                        f"实践目标：{pathway.name}{mark}",
                        pathway_id,
                        [],
                    )
                )
        return options

    def _travel(self, run: RunState) -> list[ActionOption]:
        return [
            self._option(
                ActionId.TRAVEL,
                f"前往{d.name}（{d.mode}，{d.days}日，{d.cost}便士）",
                d.location,
                list(d.reasons),
            )
            for d in self._engine.travel.destinations(run)
        ]

    def _goals(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        options: list[ActionOption] = []
        for project_id, progress in character.projects.items():
            template = engine.content.projects[project_id]
            again = (
                progress.status == SUCCEEDED
                and engine.projects.repeats_after_success(project_id)
            )
            if progress.status not in (DISCOVERED, PAUSED, ACTIVE) and not again:
                continue
            stage = template.stages[0 if again else progress.stage]
            reasons = engine.projects.blockers(run, project_id)
            label = f"{template.name}：{stage.name}（{stage.days}日）"
            options.append(self._option(ActionId.PROJECT, label, project_id, reasons))
        world = engine.config.world
        origin = run.world.origin_day or engine.calendar.start_day
        lived = engine.calendar.full_years(origin, run.world.day)
        milestones = set(engine.config.ascension.milestones) & character.credentials
        high = bool(milestones) or (
            character.sequence is not None
            and character.sequence <= world.stop_min_sequence
        )
        reasons = (
            []
            if high or lived >= world.stop_min_years
            else [
                f"需要序列{world.stop_min_sequence}以上，或已度过{world.stop_min_years}年"
            ]
        )
        options.append(
            self._option(ActionId.CLOSURE, "结束人生叙事（自愿止步）", None, reasons)
        )
        return options
