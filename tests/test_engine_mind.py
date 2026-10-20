"""扮演、失控与晋升的测试：公式错了会让每一局的晋升节奏静默失真。"""

from engine.acting import ECHO_CLEAR, ECHO_CONFLICT, ECHO_FAINT, SettledFact
from schemas.behavior import BehaviorFact, FactResult, Intensity
from schemas.character_parts import Absorbed, Potion
from schemas.world_state import RunState
from tests.fixtures.engine_kit import Kit, build_kit, new_run


def _seer(kit: Kit, sequence: int, progress: int = 0) -> RunState:
    run = new_run(kit)
    run.character.pathway, run.character.sequence = "seer", sequence
    full = kit.config.digestion.full
    for number in range(9, sequence - 1, -1):
        done = full if number > sequence else progress
        run.character.absorbed.append(Absorbed("seer", number, done))
    return run


def _fact(
    tags: tuple[str, ...], cluster: str = "甲", result: FactResult = FactResult.SUCCESS
) -> SettledFact:
    return SettledFact(BehaviorFact(tags=tags, cluster=cluster), result)


def test_practice_gain_novelty_and_daily_cap() -> None:
    kit = build_kit()
    run = _seer(kit, 9)
    first = kit.acting.settle(run, [_fact(("占卜",))])
    assert (first.gained, first.echo) == (180, ECHO_CLEAR)
    second = kit.acting.settle(run, [_fact(("占卜",))])
    assert (second.gained, second.echo) == (45, ECHO_FAINT)
    big = SettledFact(
        BehaviorFact(tags=("占卜",), cluster="乙", intensity=Intensity.BREAKTHROUGH),
        FactResult.SUCCESS,
    )
    third = kit.acting.settle(run, [big])
    assert third.gained == 180 * 4 - 180 - 45
    assert run.character.absorbed[0].progress == 180 * 4


def test_violation_cancels_practice_and_adds_load() -> None:
    kit = build_kit()
    run = _seer(kit, 9)
    report = kit.acting.settle(run, [_fact(("占卜",)), _fact(("欺骗",), "丙")])
    assert report.echo == ECHO_CONFLICT
    assert report.gained == 0
    assert run.character.load == kit.config.acting.violation_load


def test_completion_relieves_load_once() -> None:
    kit = build_kit()
    run = _seer(kit, 9, progress=kit.config.digestion.full - 10)
    run.character.load = 1000
    report = kit.acting.settle(run, [_fact(("占卜",))])
    assert report.completed
    assert run.character.load == 1000 - kit.config.control.digestion_relief


def test_control_floor_from_humanity_and_pollution() -> None:
    kit = build_kit()
    run = new_run(kit)
    run.character.pollution["灰雾"] = 30
    assert kit.control.floor(run.character) == 10 * (100 - 80) + 20 * 30
    run.character.humanity = 0
    kit.control.settle_floor(run.character)
    assert kit.control.in_crisis(run.character)


def test_advancement_risk_matches_design_example() -> None:
    kit = build_kit()
    full = kit.config.digestion.full
    run = _seer(kit, 8, progress=full)
    run.character.load = 600
    run.character.credentials.update({"导师护持", "安全仪式场所"})
    potion = Potion(formula="f7", pathway="seer", sequence=7, brewed_day=run.world.day)
    assert kit.advancement.assess(run, potion).total == 400
    run.character.absorbed[-1].progress = full * 8 // 10
    assert kit.advancement.assess(run, potion).total == 1200


def test_sequence_zero_is_blocked_without_vacant_throne() -> None:
    kit = build_kit()
    run = _seer(kit, 1, progress=kit.config.digestion.full)
    potion = Potion(formula="f0", pathway="seer", sequence=0, brewed_day=run.world.day)
    outcome = kit.advancement.drink(run, potion)
    assert not outcome.success and outcome.notes
    assert run.character.sequence == 1


def test_drink_outcomes_keep_state_consistent() -> None:
    kit = build_kit()
    for seed in range(40):
        run = new_run(kit, seed=seed)
        potion = Potion(
            formula="f9", pathway="seer", sequence=9, brewed_day=run.world.day
        )
        run.character.potions.append(potion)
        outcome = kit.advancement.drink(run, potion)
        assert not run.character.potions
        if outcome.success:
            assert run.character.sequence == 9
            assert run.character.absorbed[0].pathway == "seer"
        else:
            assert outcome.died and run.character.sequence is None
