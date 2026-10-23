"""存续的测试：原著能力延长寿命，原著复活能力按次数复生，失控与寿终不复生。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.abilities import REVIVAL_USED
from engine.assembly import Engine
from engine.catalog import ActionId
from engine.daycycle import DEATH_INJURY, DayContext
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession, Phase
from foundation.typed_toml import TypedTomlReader
from schemas.character import LifeStatus
from schemas.character_parts import Absorbed, Potion
from schemas.config import GameConfig
from schemas.effects import Effect
from schemas.projects import ProjectCategory, ProjectTemplate, Stage
from schemas.stats import Attribute
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
LONG_LIFE = 300
REVIVALS = 2


def _engine(revivals: int = REVIVALS) -> Engine:
    bundle = minimal_content.build()
    seer = bundle.pathways[0]
    nine = seer.sequence(9)
    ability = replace(nine.abilities[0], derived={"寿命": LONG_LIFE}, revivals=revivals)
    sequences = tuple(
        replace(s, abilities=(ability,)) if s.number == 9 else s for s in seer.sequences
    )
    bundle = replace(bundle, pathways=(replace(seer, sequences=sequences),))
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    return Engine.build(ContentLibrary([bundle]), config)


def _run(engine: Engine, beyonder: bool = True) -> RunState:
    setup = LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation={a: 6 for a in Attribute},
    )
    run = LifeFactory(engine).create(setup)
    if beyonder:
        run.character.pathway, run.character.sequence = "seer", 9
        run.character.absorbed.append(Absorbed("seer", 9))
    return run


def test_ability_extends_lifespan_to_stated_age() -> None:
    engine = _engine()
    run = _run(engine)
    birth = run.character.birth_day
    expected = engine.calendar.add_years(birth, LONG_LIFE)
    assert engine.days.lifespan_day(run.character) == expected
    mortal = _run(engine, beyonder=False)
    assert engine.days.lifespan_day(mortal.character) == mortal.character.lifespan_day


def test_revival_is_limited_by_count() -> None:
    engine = _engine()
    run = _run(engine)
    for _ in range(REVIVALS):
        run.character.life = 0
        assert engine.days.revive(run, DEATH_INJURY, [])
        assert run.character.life > 0
    run.character.life = 0
    assert not engine.days.revive(run, DEATH_INJURY, [])


def test_loss_of_control_and_old_age_are_not_revived() -> None:
    engine = _engine()
    run = _run(engine)
    for cause in ("彻底失控", "寿终"):
        run.death_cause = cause
        assert not engine.days.revive(run, DEATH_INJURY, [])


def test_detached_stage_pauses_personal_days_and_lifespan() -> None:
    bundle = minimal_content.build()
    seal = ProjectTemplate(
        id="seal",
        name="封存",
        category=ProjectCategory.RITUAL,
        description="与现实隔绝",
        stages=(Stage(name="隔绝", days=3, detached=True),),
    )
    bundle = replace(bundle, projects=(*bundle.projects, seal))
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([bundle]), config)
    run = _run(engine)
    run.character.cash = 0
    before = engine.days.lifespan_day(run.character)
    engine.projects.discover(run, "seal")
    assert not engine.projects.begin(run, "seal")
    life = run.character.life
    engine.days.settle(run, DayContext())
    assert run.character.life == life
    assert engine.days.lifespan_day(run.character) == before + 1


def test_revivals_are_counted_per_pool() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.cooldowns[f"{REVIVAL_USED}a9"] = REVIVALS
    run.character.life = 0
    assert not engine.days.revive(run, DEATH_INJURY, [])


def test_history_revivals_reset_on_advancement() -> None:
    bundle = minimal_content.build()
    seer = bundle.pathways[0]
    eight = seer.sequence(8)
    reset = replace(
        eight.abilities[0],
        revivals=REVIVALS,
        revival_pool="历史复活",
        revival_reset=True,
    )
    sequences = tuple(
        replace(s, abilities=(reset,)) if s.number == 8 else s for s in seer.sequences
    )
    bundle = replace(bundle, pathways=(replace(seer, sequences=sequences),))
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([bundle]), config)
    for seed in range(50):
        run = _run(engine)
        run.seed = seed
        run.character.cooldowns[f"{REVIVAL_USED}历史复活"] = REVIVALS
        potion = Potion(
            formula="f8", pathway="seer", sequence=8, brewed_day=run.world.day
        )
        run.character.potions.append(potion)
        if engine.advancement.drink(run, potion).success:
            assert f"{REVIVAL_USED}历史复活" not in run.character.cooldowns
            return
    raise AssertionError("低序列服药应当有成功的种子")


def test_saints_do_not_die_of_old_age() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.sequence = 4
    run.world.day = engine.days.lifespan_day(run.character) + 1
    engine.days.settle(run, DayContext())
    assert run.death_cause is None
    run.character.sequence = 9
    engine.days.settle(run, DayContext())
    assert "寿命衰竭" in run.character.cooldowns


def test_ending_effect_ends_life_without_revival() -> None:
    engine = _engine()
    session = GameSession(engine, _run(engine))
    run = session.run
    engine.effects.apply(Effect(ending="replaced"), run)
    assert run.character.status is LifeStatus.ENDED
    option = next(o for o in session.actions() if o.action is ActionId.REST)
    session.start(option)
    while session.phase is Phase.EVENT:
        session.choose(0)
    assert session.phase is Phase.ENDED
    assert run.ending == "replaced"
