"""组合根：把内容与配置装配成一整套引擎组件。"""

from dataclasses import dataclass
from pathlib import Path

from content.library import ContentLibrary
from engine.abilities import AbilityRegistry
from engine.acting import ActingEvaluator
from engine.advancement import AdvancementSystem
from engine.anchors import AnchorCalculator
from engine.ascension import AscensionJudge
from engine.boons import BoonSystem
from engine.calendar import Calendar
from engine.causality import CausalityKeeper
from engine.checks import CheckResolver
from engine.codex import CodexCollector
from engine.conditions import ConditionEvaluator
from engine.control import ControlSystem
from engine.daycycle import DaySettler
from engine.derived import DerivedStats
from engine.dice import Dice
from engine.effects import EffectApplier
from engine.endings import EndingJudge
from engine.events import EventDirector
from engine.factions import FactionDesk
from engine.market import Market
from engine.projects import ProjectRunner
from engine.resolution import ChoiceResolver
from engine.travel import TravelPlanner
from foundation.typed_toml import TypedTomlReader
from schemas.config import GameConfig
from schemas.projects import Stage
from schemas.world_state import RunState

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "default.toml"


@dataclass(frozen=True, slots=True)
class Engine:
    """全部引擎组件。"""

    content: ContentLibrary
    config: GameConfig
    calendar: Calendar
    dice: Dice
    abilities: AbilityRegistry
    derived: DerivedStats
    conditions: ConditionEvaluator
    effects: EffectApplier
    checks: CheckResolver
    acting: ActingEvaluator
    control: ControlSystem
    advancement: AdvancementSystem
    anchors: AnchorCalculator
    director: EventDirector
    resolver: ChoiceResolver
    days: DaySettler
    projects: ProjectRunner
    market: Market
    factions: FactionDesk
    travel: TravelPlanner
    endings: EndingJudge
    codex: CodexCollector
    causality: CausalityKeeper
    boons: BoonSystem
    ascension: AscensionJudge

    @classmethod
    def build(cls, content: ContentLibrary, config: GameConfig) -> Engine:
        """装配引擎。"""
        calendar = Calendar(config.start.start_date)
        dice = Dice()
        abilities = AbilityRegistry(content, config)
        derived = DerivedStats(config, abilities)
        conditions = ConditionEvaluator(content, calendar, abilities, derived)
        effects = EffectApplier(content, config, derived)
        checks = CheckResolver(config, abilities, derived, dice)
        acting = ActingEvaluator(content, config, effects)
        control = ControlSystem(config, abilities, derived, effects, dice)
        anchors = AnchorCalculator(config)
        market = Market(content, config, effects)
        boons = BoonSystem(content, config, effects, control, dice)
        ascension = AscensionJudge(
            content, config, derived, control, anchors, boons, dice
        )
        projects = ProjectRunner(content, conditions, checks, effects)
        projects.attach_risk(lambda run, stage: _verdict(ascension, run, stage))
        return cls(
            content=content,
            config=config,
            calendar=calendar,
            dice=dice,
            abilities=abilities,
            derived=derived,
            conditions=conditions,
            effects=effects,
            checks=checks,
            acting=acting,
            control=control,
            advancement=AdvancementSystem(
                content, config, abilities, derived, acting, control, dice
            ),
            anchors=anchors,
            director=EventDirector(content, config, conditions, abilities, dice),
            resolver=ChoiceResolver(
                content, conditions, checks, effects, acting, control, config
            ),
            days=DaySettler(
                content,
                config,
                calendar,
                derived,
                effects,
                acting,
                control,
                anchors,
                abilities,
            ),
            projects=projects,
            market=market,
            factions=FactionDesk(content, config, conditions, effects, control, market),
            travel=TravelPlanner(content, config, conditions),
            endings=EndingJudge(content, calendar, config),
            codex=CodexCollector(content, config),
            causality=CausalityKeeper(config),
            boons=boons,
            ascension=ascension,
        )

    @classmethod
    def load(cls, config_path: Path = DEFAULT_CONFIG) -> Engine:
        """从默认内容目录与配置文件装配。"""
        config = TypedTomlReader().load_file(config_path, GameConfig)
        return cls.build(ContentLibrary.load(), config)


def _verdict(
    judge: AscensionJudge, run: RunState, stage: Stage
) -> tuple[bool, tuple[str, ...]]:
    verdict = judge.resolve(run, stage)
    return verdict.success, verdict.notes
