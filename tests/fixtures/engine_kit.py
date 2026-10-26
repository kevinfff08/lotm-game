"""引擎测试夹具：最小内容、默认配置与一局新的人生。"""

from dataclasses import dataclass
from pathlib import Path

from content.library import ContentLibrary
from engine.abilities import AbilityRegistry
from engine.acting import ActingEvaluator
from engine.advancement import AdvancementSystem
from engine.anchors import AnchorCalculator
from engine.calendar import Calendar
from engine.checks import CheckResolver
from engine.conditions import ConditionEvaluator
from engine.control import ControlSystem
from engine.daycycle import DaySettler
from engine.derived import DerivedStats
from engine.dice import Dice
from engine.effects import EffectApplier
from engine.events import EventDirector
from engine.resolution import ChoiceResolver
from foundation.typed_toml import TypedTomlReader
from schemas.character import CharacterState
from schemas.config import GameConfig
from schemas.stats import Attribute
from schemas.world_state import RunState, WorldState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "default.toml"


@dataclass
class Kit:
    """一组已装配的引擎组件。"""

    content: ContentLibrary
    config: GameConfig
    calendar: Calendar
    abilities: AbilityRegistry
    derived: DerivedStats
    conditions: ConditionEvaluator
    effects: EffectApplier
    checks: CheckResolver
    dice: Dice
    acting: ActingEvaluator
    control: ControlSystem
    advancement: AdvancementSystem
    director: EventDirector
    resolver: ChoiceResolver
    days: DaySettler


def build_kit() -> Kit:
    """装配引擎组件。"""
    content = ContentLibrary([minimal_content.build()])
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    calendar = Calendar(config.start.start_date)
    abilities = AbilityRegistry(content, config)
    derived = DerivedStats(config, abilities)
    dice = Dice()
    effects = EffectApplier(content, config, derived)
    acting = ActingEvaluator(content, config, effects)
    control = ControlSystem(config, abilities, derived, effects, dice)
    conditions = ConditionEvaluator(content, calendar, abilities, derived)
    checks = CheckResolver(config, abilities, derived, dice)
    return Kit(
        content=content,
        config=config,
        calendar=calendar,
        abilities=abilities,
        derived=derived,
        conditions=conditions,
        effects=effects,
        checks=checks,
        dice=dice,
        acting=acting,
        control=control,
        advancement=AdvancementSystem(
            content, config, abilities, derived, acting, control, dice
        ),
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
            AnchorCalculator(config),
            abilities,
        ),
    )


def new_run(kit: Kit, seed: int = 7) -> RunState:
    """一名二十四岁、全部属性四十的凡人。"""
    start = kit.calendar.start_day
    character = CharacterState(
        name="艾琳",
        background="clerk",
        birth_day=kit.calendar.add_years(start, -24),
        lifespan_day=kit.calendar.add_years(start, 56),
        location="tingen",
        residence="lodging",
        attributes={a: 40 for a in Attribute},
        life=100,
        life_max=100,
        spirituality=100,
        cash=2400,
        humanity=80,
    )
    return RunState(seed=seed, character=character, world=WorldState(day=start))
