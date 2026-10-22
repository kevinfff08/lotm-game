"""存续的测试：原著能力延长寿命，原著复活能力按次数复生，失控与寿终不复生。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.daycycle import DEATH_INJURY
from engine.genesis import LifeFactory, LifeSetup
from foundation.typed_toml import TypedTomlReader
from schemas.character_parts import Absorbed
from schemas.config import GameConfig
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
