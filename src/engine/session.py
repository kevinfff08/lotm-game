"""游戏会话：界面唯一的入口。管理"选行动→逐日推进→事件选择→日结"的状态机。"""

import enum
from dataclasses import dataclass, field

from engine.assembly import Engine
from engine.catalog import ActionCatalog, ActionId, ActionOption
from engine.control import Relief
from engine.daycycle import DEATH_INJURY, DayContext
from engine.endings import WORK_DAYS_KEY
from engine.market import Offer
from engine.resolution import ChoiceOutcome, ChoiceView
from schemas.character import LifeStatus
from schemas.character_parts import FormulaStage
from schemas.endings import EndingCategory
from schemas.events import Check, Event
from schemas.stats import Attribute, Stat
from schemas.world_state import LogEntry, RunState

PERCENT = 100
AMBIENT_ALLOWED = frozenset(
    {
        ActionId.WORK,
        ActionId.REST,
        ActionId.SELF_LIFE,
        ActionId.TRAIN,
        ActionId.INVESTIGATE,
    }
)


class Phase(enum.StrEnum):
    """会话所处阶段。"""

    IDLE = "等待行动"
    EVENT = "等待选择"
    MARKET = "交易中"
    ENDED = "人生终结"


@dataclass(slots=True)
class Plan:
    """进行中的行动计划。"""

    action: ActionId
    target: str | None
    days_left: int
    detail: str | None = None
    context: DayContext = field(default_factory=DayContext)


@dataclass(slots=True)
class StepReport:
    """一次操作后的反馈。"""

    notes: list[str] = field(default_factory=list)
    outcome: ChoiceOutcome | None = None


class GameSession:
    """一局人生的交互入口。"""

    def __init__(self, engine: Engine, run: RunState) -> None:
        self._engine = engine
        self._run = run
        self._catalog = ActionCatalog(engine)
        self._plan: Plan | None = None
        self._queue: list[str] = []
        self._day_open = False
        ended = run.character.status is LifeStatus.ENDED or run.death_cause is not None
        self._phase = Phase.ENDED if ended else Phase.IDLE
        if run.pending_event is not None and not ended:
            self._queue.append(run.pending_event)
            self._phase = Phase.EVENT

    @property
    def run(self) -> RunState:
        """当前人生状态（只读使用）。"""
        return self._run

    @property
    def phase(self) -> Phase:
        """当前阶段。"""
        return self._phase

    @property
    def engine(self) -> Engine:
        """引擎组件（供界面查询派生信息）。"""
        return self._engine

    def actions(self) -> list[ActionOption]:
        """当前全部行动选项。"""
        if self._phase is not Phase.IDLE:
            return []
        return self._catalog.options(self._run)

    def current_event(self) -> Event | None:
        """等待选择的事件。"""
        if self._phase is not Phase.EVENT or not self._queue:
            return None
        return self._engine.content.events[self._queue[0]]

    def choice_views(self) -> list[ChoiceView]:
        """当前事件的选项。"""
        event = self.current_event()
        return [] if event is None else self._engine.resolver.views(event, self._run)

    def start(
        self, option: ActionOption, days: int = 1, detail: str | None = None
    ) -> StepReport:
        """开始一个行动计划并推进到需要玩家决定为止。"""
        if self._phase is not Phase.IDLE:
            raise ValueError("现在不能开始新的行动")
        if option.reasons:
            raise ValueError("；".join(option.reasons))
        if days not in option.lengths:
            raise ValueError("这个行动不能连续进行这么多天")
        detail = detail if detail is not None else option.detail
        report = StepReport()
        immediate = self._immediate(option, detail, report)
        if immediate:
            return report
        self._plan = Plan(
            option.action, option.target, self._plan_days(option, days), detail=detail
        )
        self._advance(report)
        return report

    def choose(self, index: int) -> StepReport:
        """为当前事件做出选择。"""
        event = self.current_event()
        if event is None:
            raise ValueError("没有等待选择的事件")
        report = StepReport()
        outcome = self._engine.resolver.resolve(event, index, self._run)
        self._engine.director.record(self._run, event)
        report.outcome = outcome
        self._log(f"{event.title}：{outcome.text}")
        self._queue.pop(0)
        if outcome.next_event is not None:
            self._queue.insert(0, outcome.next_event)
        self._run.pending_event = self._queue[0] if self._queue else None
        if self._plan is not None and self._plan.action is ActionId.PROJECT:
            if not self._queue and self._run.character.active_project is not None:
                pid = self._run.character.active_project
                report.notes += self._engine.projects.conclude(self._run, pid)
        if self._check_end(report):
            return report
        self._phase = Phase.EVENT if self._queue else Phase.IDLE
        if self._phase is Phase.IDLE:
            self._advance(report)
        return report

    def finish_market(self) -> StepReport:
        """结束当天的交易并完成这一天。"""
        if self._phase is not Phase.MARKET:
            raise ValueError("你不在交易中")
        self._phase = Phase.IDLE
        report = StepReport()
        self._advance(report)
        return report

    def market_offers(self) -> list[Offer]:
        """交易中可买的报价。"""
        if self._phase is not Phase.MARKET:
            return []
        return self._engine.market.offers(self._run)

    def buy(self, offer: Offer) -> list[str]:
        """交易中购买一条报价。"""
        if self._phase is not Phase.MARKET:
            raise ValueError("你不在交易中")
        notes = self._engine.market.buy(self._run, offer)
        self._log("；".join(notes))
        return notes

    def sell(self, material_id: str) -> list[str]:
        """交易中卖出一件物品。"""
        if self._phase is not Phase.MARKET:
            raise ValueError("你不在交易中")
        return self._engine.market.sell(self._run, material_id)

    def set_goal(self, goal: str | None) -> None:
        """固定一个近期目标（不耗时）。"""
        self._run.character.goal = goal

    def _plan_days(self, option: ActionOption, days: int) -> int:
        if option.action is ActionId.TRAVEL and option.target is not None:
            for destination in self._engine.travel.destinations(self._run):
                if destination.location == option.target:
                    self._run.character.cash -= destination.cost
                    return destination.days
        return days

    def _immediate(
        self, option: ActionOption, detail: str | None, report: StepReport
    ) -> bool:
        """处理不需要逐日推进、或需先校验参数的行动；返回是否已完成。"""
        engine = self._engine
        run = self._run
        action = option.action
        if action is ActionId.PROJECT and option.target is not None:
            reasons = engine.projects.begin(run, option.target)
            if reasons:
                raise ValueError("；".join(reasons))
            stage = engine.projects.stage(run, option.target)
            self._plan = Plan(action, option.target, max(stage.days, 1))
            self._advance(report)
            return True
        if action is ActionId.CHANGE_JOB and option.target is not None:
            job = engine.content.jobs[option.target]
            run.character.job = job.id
            report.notes.append(f"你开始以{job.name}为业")
            self._log(f"改做{job.name}")
            return True
        if action is ActionId.FOCUS:
            run.character.focus = option.target
            report.notes.append("你调整了修习的重心")
            return True
        if action is ActionId.CLOSURE:
            ending = engine.endings
            run.ending = self._stopped_ending()
            run.character.status = LifeStatus.ENDED
            report.notes.append(ending.epitaph(run))
            self._phase = Phase.ENDED
            return True
        if action is ActionId.REVIEW:
            if detail is None or "::" not in detail:
                raise ValueError("复盘需要选择一条猜想与一种解释")
            rule_id, guess = detail.split("::", 1)
            rule = self._rule(rule_id)
            report.notes.append(engine.acting.review(run, rule_id, guess == rule))
        return False

    def _advance(self, report: StepReport) -> None:
        """推进计划直到需要选择、计划结束或人生终结。"""
        while self._plan is not None and self._phase is Phase.IDLE:
            if not self._day_open:
                self._open_day(report)
                if self._phase is not Phase.IDLE:
                    return
            self._close_day(report)

    def _open_day(self, report: StepReport) -> None:
        engine = self._engine
        run = self._run
        plan = self._plan
        assert plan is not None
        self._day_open = True
        plan.context = DayContext()
        for event in engine.director.due_scheduled(run):
            self._queue.append(event.id)
        for event in engine.director.due_forced(run):
            if event.id not in self._queue:
                self._queue.append(event.id)
        notes, event_id = self._act(plan)
        report.notes += notes
        if event_id is not None:
            self._queue.append(event_id)
        if plan.action in AMBIENT_ALLOWED and not self._queue:
            ambient = engine.director.ambient(run)
            if ambient is not None:
                self._queue.append(ambient.id)
        if self._phase is Phase.MARKET:
            return
        if self._queue:
            self._phase = Phase.EVENT
            run.pending_event = self._queue[0]

    def _close_day(self, report: StepReport) -> None:
        engine = self._engine
        run = self._run
        plan = self._plan
        assert plan is not None
        report.notes += engine.boons.daily(run)
        alarms = self._alarms()
        tainted = sum(run.character.pollution.values())
        summary = engine.days.settle(run, plan.context)
        report.notes += summary.notes
        self._day_open = False
        plan.days_left -= 1
        fresh = self._alarms() - alarms
        if sum(run.character.pollution.values()) > tainted:
            fresh.add("污染加深")
        if fresh and plan.days_left > 0:
            plan.days_left = 0
            report.notes.append("计划暂停：" + "、".join(sorted(fresh)))
        if plan.action is ActionId.TRAVEL and plan.days_left <= 0 and plan.target:
            run.character.location = plan.target
            name = engine.content.locations[plan.target].name
            report.notes.append(f"你抵达了{name}")
            self._log(f"抵达{name}")
        if plan.action is ActionId.PROJECT and run.character.active_project is None:
            plan.days_left = 0
        if plan.days_left <= 0:
            self._plan = None
        self._check_end(report)

    def _alarms(self) -> set[str]:
        """需要玩家亲自决定的状况（第八篇自动暂停条件）。"""
        engine = self._engine
        character = self._run.character
        events = engine.config.events
        alarms: set[str] = set()
        life_max = engine.derived.life_max(character)
        if character.life * PERCENT < life_max * events.pause_life_percent:
            alarms.add("生命不足一半")
        if character.load >= events.pause_load:
            alarms.add("失控负荷升高")
        if character.fatigue >= events.pause_fatigue:
            alarms.add("过度疲劳")
        if character.cash < engine.config.living.daily_living_cost:
            alarms.add("现金不足以维持生活")
        alarms.update(f"新的污染：{source}" for source in character.pollution)
        return alarms

    def _act(self, plan: Plan) -> tuple[list[str], str | None]:
        """执行行动当天的专属内容，返回说明与需要呈现的事件。"""
        engine = self._engine
        run = self._run
        character = run.character
        action = plan.action
        notes: list[str] = []
        if action is ActionId.WORK and character.job is not None:
            pay = engine.content.jobs[character.job].daily_pay
            engine.effects.change_stat(character, Stat.CASH, pay)
            character.training[WORK_DAYS_KEY] = (
                character.training.get(WORK_DAYS_KEY, 0) + 1
            )
            notes.append(f"工钱{pay}便士")
            event = engine.director.for_action(run, action.value)
            return notes, event.id if event else None
        if action is ActionId.REST:
            residence = engine.content.residences.get(character.residence)
            plan.context.rested = True
            if residence is not None and residence.safe:
                plan.context.relief = Relief.REST
            return notes, None
        if action is ActionId.SELF_LIFE:
            notes += engine.acting.self_life(run)
            plan.context.relief = Relief.SELF_LIFE
            return notes, None
        if action is ActionId.TRAIN and plan.target is not None:
            notes += self._train(Attribute(plan.target))
            return notes, None
        if action in (ActionId.INVESTIGATE, ActionId.RESEARCH, ActionId.VISIT):
            event = engine.director.for_action(run, action.value)
            if event is None:
                notes.append("今天没有新的发现")
            return notes, event.id if event else None
        if action is ActionId.PRACTICE:
            event = engine.director.practice(run)
            if event is None:
                notes.append("今天没有遇到合适的实践机会")
            return notes, event.id if event else None
        if action is ActionId.MARKET:
            self._phase = Phase.MARKET
            return notes, None
        if action is ActionId.TRAVEL:
            plan.context.danger = True
            event = engine.director.for_action(run, action.value)
            return notes, event.id if event else None
        if action is ActionId.PROJECT:
            day = engine.projects.work_day(run)
            return day.notes, day.event
        if action is ActionId.APPRAISE and plan.target is not None:
            return self._appraise(plan.target), None
        return self._single(plan)

    def _appraise(self, formula_id: str) -> list[str]:
        """鉴定一份完整未鉴定的配方：付费并进行学识检定（第六篇）。"""
        engine = self._engine
        run = self._run
        character = run.character
        cost = engine.market.appraisal_cost(formula_id)
        engine.effects.change_stat(character, Stat.CASH, -cost)
        difficulty = engine.config.economy.appraisal_difficulty
        result = engine.checks.roll(
            Check(main=Attribute.LEARNING, difficulty=difficulty), run
        )
        formula = engine.content.formulas[formula_id]
        name = engine.content.sequence(formula.pathway, formula.sequence).name
        if result.success:
            character.formulas[formula_id] = FormulaStage.VERIFIED
            return [f"{name}配方经核对无误，可以据此调配"]
        return [f"{name}配方仍缺可靠的佐证，鉴定没有结论"]

    def _single(self, plan: Plan) -> tuple[list[str], str | None]:
        engine = self._engine
        run = self._run
        target = plan.target
        action = plan.action
        if action is ActionId.JOIN and target is not None:
            faction = engine.content.factions[target]
            if faction.join_event is not None:
                return [], faction.join_event
            return engine.factions.join(run, target), None
        if action is ActionId.LEAVE and target is not None:
            return engine.factions.leave(run, target, secretly=False), None
        if (
            action is ActionId.SERVICE
            and target is not None
            and plan.detail is not None
        ):
            return engine.factions.use(run, target, int(plan.detail)), None
        if action is ActionId.PROMOTE and target is not None:
            return engine.factions.promote(run, target), None
        if action is ActionId.BREW and target is not None:
            potion = engine.market.brew(run, target)
            name = engine.content.sequence(potion.pathway, potion.sequence).name
            return [f"你调配出了一瓶{name}魔药"], None
        if action is ActionId.DRINK and target is not None:
            potion = run.character.potions[int(target)]
            outcome = engine.advancement.drink(run, potion)
            for note in outcome.notes:
                self._log(note)
            return outcome.notes, None
        if action is ActionId.GRANT and target is not None:
            granted = engine.boons.grant(run, engine.content.formulas[target])
            if granted.success:
                run.character.focus = engine.content.formulas[target].pathway
            for note in granted.notes:
                self._log(note)
            return granted.notes, None
        if action is ActionId.ABILITY and target is not None:
            return self._use_ability(target)
        return [], None

    def _use_ability(self, ability_id: str) -> tuple[list[str], str | None]:
        engine = self._engine
        run = self._run
        ability = next(
            a for a in engine.abilities.owned(run.character) if a.id == ability_id
        )
        engine.effects.change_stat(
            run.character, Stat.SPIRITUALITY, -ability.spirituality_cost
        )
        if ability.cooldown_days:
            run.character.cooldowns[f"能力：{ability.id}"] = (
                run.world.day + ability.cooldown_days
            )
        return [f"你运用了{ability.name}"], ability.use_event

    def _train(self, attribute: Attribute) -> list[str]:
        engine = self._engine
        character = self._run.character
        living = engine.config.living
        if character.cash < living.training_cost_public:
            return ["付不起训练场的费用"]
        if (
            character.load >= living.training_block_load
            or character.life < living.training_block_life
        ):
            return ["你的状态无法专心训练"]
        character.cash -= living.training_cost_public
        key = f"训练：{attribute.value}"
        character.training[key] = character.training.get(key, 0) + 1
        if character.training[key] >= living.training_days_per_point:
            character.training[key] = 0
            character.attributes[attribute] += 1
            return [f"{attribute.value}提升了"]
        return []

    def _rule(self, rule_id: str) -> str:
        character = self._run.character
        if character.pathway is None or character.sequence is None:
            raise ValueError("你还不是非凡者")
        for rule in self._engine.content.sequence(
            character.pathway, character.sequence
        ).rules:
            if rule.id == rule_id:
                return rule.meaning
        raise ValueError("这条守则不属于当前序列")

    def _stopped_ending(self) -> str:
        category = EndingCategory.STOPPED
        milestones = self._engine.config.ascension.milestones
        reached = [
            EndingCategory(milestones[c])
            for c in milestones
            if c in self._run.character.credentials
        ]
        if reached:
            order = list(EndingCategory)
            category = max(reached, key=order.index)
        endings = [
            e for e in self._engine.content.endings.values() if e.category is category
        ]
        if not endings:
            raise ValueError("内容缺少自愿止步结局")
        return max(endings, key=lambda e: (e.priority, e.id)).id

    def _check_end(self, report: StepReport) -> bool:
        run = self._run
        if run.character.status is not LifeStatus.ENDED and run.death_cause is None:
            return False
        if run.character.status is not LifeStatus.ENDED and self._engine.days.revive(
            run, DEATH_INJURY, report.notes
        ):
            return False
        run.character.status = LifeStatus.ENDED
        ending = self._engine.endings.ending(run)
        report.notes.append(f"【{ending.name}】{ending.text}")
        report.notes.append(self._engine.endings.epitaph(run))
        self._phase = Phase.ENDED
        self._plan = None
        self._queue.clear()
        run.pending_event = None
        return True

    def _log(self, text: str) -> None:
        self._run.log.append(LogEntry(day=self._run.world.day, text=text))
