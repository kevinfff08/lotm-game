"""引擎核心的测试：日历、条件、检定与效果。错误会静默改变每一局。"""

from schemas.character_parts import Absorbed, BoonContract, FormulaStage
from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.events import Check
from schemas.stats import Attribute, Stat
from tests.fixtures.engine_kit import build_kit, new_run


def test_calendar_age_and_text() -> None:
    kit = build_kit()
    start = kit.calendar.start_day
    assert kit.calendar.text(start) == "1349年6月1日"
    assert kit.calendar.full_years(kit.calendar.add_years(start, -24), start) == 24
    assert kit.calendar.full_years(kit.calendar.add_years(start, -24) + 1, start) == 23


def test_conditions_and_missing_reasons() -> None:
    kit = build_kit()
    run = new_run(kit)
    assert kit.conditions.holds(Condition(stats_min={Stat.CASH: 2400}), run)
    assert not kit.conditions.holds(Condition(stats_min={Stat.CASH: 2401}), run)
    run.character.pathway, run.character.sequence = "seer", 9
    assert kit.conditions.holds(Condition(sequence_at_least=9), run)
    assert not kit.conditions.holds(Condition(sequence_at_most=8), run)
    either = Condition(any_of=(Condition(flags_all=("甲",)), Condition(age_min=20)))
    assert kit.conditions.holds(either, run)
    assert not kit.conditions.holds(Condition(none_of=(Condition(age_min=20),)), run)


def test_check_percent_matches_design_example() -> None:
    kit = build_kit()
    run = new_run(kit)
    run.character.attributes[Attribute.LEARNING] = 60
    run.character.attributes[Attribute.PERCEPTION] = 50
    check = Check(main=Attribute.LEARNING, sub=Attribute.PERCEPTION, difficulty=60)
    assert kit.checks.percent(check, run.character, preparation=10) == 57


def test_check_percent_is_clamped_and_roll_is_reproducible() -> None:
    kit = build_kit()
    run = new_run(kit)
    assert (
        kit.checks.percent(Check(main=Attribute.WILL, difficulty=100), run.character)
        == 5
    )
    assert (
        kit.checks.percent(Check(main=Attribute.WILL, difficulty=0), run.character)
        == 90
    )
    first = [
        kit.checks.roll(Check(main=Attribute.WILL, difficulty=40), run)
        for _ in range(5)
    ]
    again = new_run(kit)
    second = [
        kit.checks.roll(Check(main=Attribute.WILL, difficulty=40), again)
        for _ in range(5)
    ]
    assert first == second


def test_effects_clamp_and_record() -> None:
    kit = build_kit()
    run = new_run(kit)
    character = run.character
    kit.effects.apply(Effect(stats={Stat.CASH: -9999, Stat.LOAD: 20000}), run)
    assert character.cash == 0
    assert character.load == kit.config.control.maximum
    kit.effects.apply(Effect(pollution={"灰雾": 30}), run)
    kit.effects.apply(Effect(pollution={"灰雾": -30}), run)
    assert "灰雾" not in character.pollution
    kit.effects.apply(Effect(knowledge={"f8": "完整未鉴定"}), run)
    kit.effects.apply(Effect(knowledge={"f8": "残缺"}), run)
    assert character.formulas["f8"] is FormulaStage.UNVERIFIED
    kit.effects.apply(Effect(schedule_event="seer-9-p1", schedule_delay=3), run)
    assert run.world.scheduled[0].day == run.world.day + 3


def test_spirit_max_grows_with_sequence() -> None:
    kit = build_kit()
    run = new_run(kit)
    mortal = kit.derived.spirit_max(run.character)
    assert mortal == 20 + 2 * 40
    run.character.pathway, run.character.sequence = "seer", 9
    run.character.absorbed.append(Absorbed(pathway="seer", sequence=9))
    assert kit.derived.spirit_max(run.character) == mortal + 10


def test_ability_combination_and_digestion_conditions() -> None:
    kit = build_kit()
    run = new_run(kit)
    missing = kit.conditions.missing(Condition(abilities_all=("灵视", "占卜")), run)
    assert missing == ["还需要能力：占卜、灵视"]
    run.character.pathway, run.character.sequence = "seer", 9
    run.character.absorbed.append(Absorbed("seer", 9, progress=4000))
    assert kit.conditions.holds(Condition(digestion_min=4000), run)
    assert not kit.conditions.holds(Condition(digestion_min=4001), run)


def test_boon_conditions_check_active_contract_and_level() -> None:
    kit = build_kit()
    run = new_run(kit)
    needs = Condition(boons=("seer",), boon_level_at_most=8)
    assert kit.conditions.missing(needs, run) == [
        f"需要恩赐：{kit.content.pathways['seer'].name}"
    ]
    run.character.boons["seer"] = BoonContract(level=9)
    assert kit.conditions.missing(needs, run) == ["需要恩赐第8层或更高"]
    run.character.boons["seer"].level = 8
    assert kit.conditions.holds(needs, run)
    run.character.boons["seer"].status = "已收回"
    assert not kit.conditions.holds(Condition(boons=("seer",)), run)
