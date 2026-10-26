"""特殊因果的测试：命运片段上限、替身、环的复位与终点、封印泄露、命运重掷、内容格式。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.daycycle import DEATH_INJURY, DayContext
from engine.genesis import LifeFactory, LifeSetup
from foundation.typed_toml import TypedTomlReader
from schemas.causality import LoopSpec, SealSpec
from schemas.character import LifeStatus
from schemas.character_parts import Absorbed, BoonContract
from schemas.config import GameConfig
from schemas.effects import Effect
from schemas.events import Check
from schemas.stats import Attribute, Stat
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
LOOP_CYCLES = 2
SEAL_LOAD = 40


def _engine(permission: str | None = None) -> Engine:
    bundle = minimal_content.build()
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    if permission is not None:
        seer = bundle.pathways[0]
        nine = seer.sequence(9)
        ability = replace(nine.abilities[0], permissions=(permission,))
        sequences = tuple(
            replace(s, abilities=(ability,)) if s.number == 9 else s
            for s in seer.sequences
        )
        bundle = replace(bundle, pathways=(replace(seer, sequences=sequences),))
    return Engine.build(ContentLibrary([bundle]), config)


def _run(engine: Engine) -> RunState:
    setup = LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation={a: 6 for a in Attribute},
    )
    run = LifeFactory(engine).create(setup)
    run.character.pathway, run.character.sequence = "seer", 9
    run.character.absorbed.append(Absorbed("seer", 9))
    return run


def _die(engine: Engine, run: RunState) -> bool:
    run.character.life = 0
    run.character.status = LifeStatus.ENDED
    run.death_cause = "伤病"
    return engine.days.revive(run, DEATH_INJURY, [])


def test_fate_fragments_are_capped_and_reduced_when_skipping() -> None:
    engine = _engine()
    run = _run(engine)
    cfg = engine.config.causality
    engine.effects.apply(Effect(fate_fragments=cfg.fragment_cap + 2), run)
    assert run.character.causality.fragments == cfg.fragment_cap
    run.character.boons["aeon"] = BoonContract(level=9, skipped=True)
    engine.effects.apply(Effect(fate_fragments=1), run)
    assert run.character.causality.fragments == cfg.fragment_cap_skipped


def test_double_takes_the_death_before_revival() -> None:
    engine = _engine()
    run = _run(engine)
    engine.effects.apply(Effect(doubles=1), run)
    assert _die(engine, run)
    assert run.character.causality.doubles == 0
    assert not _die(engine, run)


def test_loop_restores_state_then_reaches_destined_fate() -> None:
    engine = _engine()
    run = _run(engine)
    spirit = run.character.spirituality
    loop = LoopSpec(name="命运之环", cycles=LOOP_CYCLES, resets=(Stat.SPIRITUALITY,))
    engine.effects.apply(Effect(loop=loop), run)
    for _ in range(LOOP_CYCLES):
        run.character.spirituality = 0
        assert _die(engine, run)
        assert run.character.spirituality == spirit
    assert run.character.causality.loop is None
    assert engine.config.causality.loop_end_flag in run.character.flags
    assert not _die(engine, run)


def test_seal_leaks_load_each_day_until_broken() -> None:
    engine = _engine()
    plain, sealed = _run(engine), _run(engine)
    seal = SealSpec(id="seal", name="寄居的意识", leak_load=SEAL_LOAD)
    engine.effects.apply(Effect(add_seal=seal), sealed)
    for run in (plain, sealed):
        run.character.load = 3000
        engine.days.settle(run, DayContext())
    assert sealed.character.load - plain.character.load == SEAL_LOAD
    engine.effects.apply(Effect(break_seals=("seal",)), sealed)
    assert not sealed.character.causality.seals


def test_reroll_spends_spirituality_on_failed_checks() -> None:
    engine = _engine(permission=engine_permission())
    check = Check(main=Attribute.CHARISMA, difficulty=200)
    spent = 0
    for seed in range(20):
        run = _run(engine)
        run.seed = seed
        before = run.character.spirituality
        engine.checks.roll(check, run)
        spent += before - run.character.spirituality
    assert spent > 0


def engine_permission() -> str:
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    return config.causality.reroll_permission


def test_causality_effects_load_from_toml() -> None:
    text = """
loop = { "name" = "环", "cycles" = 3, "resets" = ["生命", "灵性"] }
add_seal = { "id" = "s", "name" = "封印", "pollution" = { "原初魔女" = 1 } }
fate_fragments = 1
"""
    effect = TypedTomlReader().load_text(text, Effect, "测试")
    assert effect.loop is not None and effect.loop.resets == (
        Stat.LIFE,
        Stat.SPIRITUALITY,
    )
    assert effect.add_seal is not None and effect.add_seal.pollution == {"原初魔女": 1}
