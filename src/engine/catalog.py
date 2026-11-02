"""行动目录：全部基础行动的编号、入口、耗时与可选性（设计第十四篇）。"""

import enum
from dataclasses import dataclass

from engine.assembly import Engine
from engine.people import npc_at
from engine.projects import ACTIVE, DISCOVERED, PAUSED, SUCCEEDED
from schemas.character_parts import FormulaStage
from schemas.materials import FormulaKind
from schemas.world_state import RunState


class Entry(enum.StrEnum):
    """五个行动入口。"""

    CASES = "线索与案件"
    PATHWAY = "扮演与非凡"
    FACTIONS = "势力与身份"
    INTERLUDE = "间歇"
    TRAVEL = "旅行"


class ActionId(enum.StrEnum):
    """基础行动。"""

    INVESTIGATE = "追查异象"
    RESEARCH = "查阅文献"
    VISIT = "拜访"
    APPRAISE = "鉴定配方"
    PROJECT = "推进案件"
    ABANDON = "放弃案件"
    PRACTICE = "独自扮演"
    REVIEW = "复盘"
    BREW = "调配魔药"
    DRINK = "服用魔药"
    ABILITY = "运用能力"
    GRANT = "请求授予"
    FOCUS = "设定实践目标"
    MARKET = "黑市"
    JOIN = "加入组织"
    LEAVE = "离开组织"
    SERVICE = "组织兑换"
    PROMOTE = "申请职位"
    REST = "休整"
    SELF_LIFE = "私事与陪伴"
    CLOSURE = "结束人生叙事"
    TRAVEL = "旅行"


ENTRY_OF = {
    ActionId.INVESTIGATE: Entry.CASES,
    ActionId.RESEARCH: Entry.CASES,
    ActionId.VISIT: Entry.CASES,
    ActionId.APPRAISE: Entry.CASES,
    ActionId.PROJECT: Entry.CASES,
    ActionId.ABANDON: Entry.CASES,
    ActionId.PRACTICE: Entry.PATHWAY,
    ActionId.REVIEW: Entry.PATHWAY,
    ActionId.BREW: Entry.PATHWAY,
    ActionId.DRINK: Entry.PATHWAY,
    ActionId.ABILITY: Entry.PATHWAY,
    ActionId.GRANT: Entry.PATHWAY,
    ActionId.FOCUS: Entry.PATHWAY,
    ActionId.MARKET: Entry.FACTIONS,
    ActionId.JOIN: Entry.FACTIONS,
    ActionId.LEAVE: Entry.FACTIONS,
    ActionId.SERVICE: Entry.FACTIONS,
    ActionId.PROMOTE: Entry.FACTIONS,
    ActionId.REST: Entry.INTERLUDE,
    ActionId.SELF_LIFE: Entry.INTERLUDE,
    ActionId.CLOSURE: Entry.INTERLUDE,
    ActionId.TRAVEL: Entry.TRAVEL,
}
# 即时完成、不推进时间的行动
INSTANT = frozenset({ActionId.ABANDON, ActionId.FOCUS, ActionId.CLOSURE})
USABLE = (FormulaStage.UNVERIFIED, FormulaStage.VERIFIED)
PERCENT = 100


@dataclass(frozen=True, slots=True)
class ActionOption:
    """一个可执行（或展示缺项）的具体行动；days 为耗时，零表示即时。"""

    action: ActionId
    label: str
    target: str | None
    days: int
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
        result += self._cases(run)
        result += self._pathway(run)
        result += self._factions(run)
        result += self._interlude(run)
        result += self._travel(run)
        return result

    def duration(self, action: ActionId) -> int:
        """行动的固定耗时（日）；即时行动为零。"""
        if action in INSTANT:
            return 0
        return self._engine.config.actions.durations.get(action.value, 1)

    def rest_days(self, run: RunState) -> int:
        """休整到生命、灵性与疲劳恢复所需的日数，一至上限。"""
        engine = self._engine
        character = run.character
        rec = engine.config.recovery
        spirit_max = engine.derived.spirit_max(character)
        spirit_gain = max(spirit_max * rec.rest_spirit_percent // PERCENT, 1)
        life_gap = engine.derived.life_max(character) - character.life
        needs = (
            _ceil_div(life_gap, rec.rest_life),
            _ceil_div(spirit_max - character.spirituality, spirit_gain),
            _ceil_div(character.fatigue, rec.fatigue_rest),
        )
        return min(max(*needs, 1), engine.config.actions.rest_max_days)

    def _option(
        self,
        action: ActionId,
        label: str,
        target: str | None,
        reasons: list[str],
        days: int | None = None,
    ) -> ActionOption:
        length = self.duration(action) if days is None else days
        return ActionOption(action, label, target, length, tuple(reasons))

    def _cases(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        options = [
            self._option(ActionId.INVESTIGATE, "追查异象", None, []),
            self._option(ActionId.RESEARCH, "查阅文献", None, []),
        ]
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
                    f"鉴定配方：{name}（{cost}便士）",
                    formula_id,
                    reasons,
                )
            )
        for project_id, progress in character.projects.items():
            template = engine.content.projects[project_id]
            again = (
                progress.status == SUCCEEDED
                and engine.projects.repeats_after_success(project_id)
            )
            if progress.status not in (DISCOVERED, PAUSED, ACTIVE) and not again:
                continue
            if not engine.projects.reachable(run, project_id):
                continue
            step = template.stages[0 if again else progress.stage]
            reasons = engine.projects.blockers(run, project_id)
            left = max(step.days - (0 if again else progress.days), 1)
            options.append(
                self._option(
                    ActionId.PROJECT,
                    f"{template.name}：{step.name}",
                    project_id,
                    reasons,
                    days=left,
                )
            )
            if template.abandonable and not again:
                options.append(
                    self._option(
                        ActionId.ABANDON, f"放弃：{template.name}", project_id, []
                    )
                )
        return options

    def _pathway(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        reasons = (
            [] if engine.director.practice_available(run) else ["当前没有新的实践情境"]
        )
        options = [self._option(ActionId.PRACTICE, "独自扮演", None, reasons)]
        guesses = [rule for rule, k in character.rules.items() if k.clusters]
        options.append(
            self._option(
                ActionId.REVIEW,
                "复盘扮演心得",
                None,
                [] if guesses else ["还没有可复盘的猜想"],
            )
        )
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
        options += self._boon_options(run)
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
        if active and character.pathway is not None:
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

    def _factions(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        options = [self._option(ActionId.MARKET, "前往黑市", None, [])]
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
                            self.duration(ActionId.SERVICE),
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

    def _interlude(self, run: RunState) -> list[ActionOption]:
        engine = self._engine
        character = run.character
        options = [
            self._option(ActionId.REST, "休整", None, [], days=self.rest_days(run)),
            self._option(
                ActionId.SELF_LIFE, "私事与陪伴（与亲友相处、处理私事）", None, []
            ),
        ]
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

    def _travel(self, run: RunState) -> list[ActionOption]:
        return [
            self._option(
                ActionId.TRAVEL,
                f"前往{d.name}（{d.mode}，{d.cost}便士）",
                d.location,
                list(d.reasons),
                days=d.days,
            )
            for d in self._engine.travel.destinations(run)
        ]


def _ceil_div(amount: int, step: int) -> int:
    return -(-max(amount, 0) // step)
