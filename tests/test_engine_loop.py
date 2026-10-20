"""事件抽取、选项结算与日结的测试。"""

import pytest

from engine.daycycle import DayContext
from schemas.character import LifeStatus
from schemas.character_parts import Absorbed, Potion
from schemas.effects import Effect
from tests.fixtures.engine_kit import build_kit, new_run


def test_ambient_event_respects_cooldown_and_location() -> None:
    kit = build_kit()
    run = new_run(kit)
    rain = kit.content.events["tingen-rain"]
    assert kit.director.eligible(rain, run)
    kit.director.record(run, rain)
    assert not kit.director.eligible(rain, run)
    run.world.day += rain.cooldown_days
    assert kit.director.eligible(rain, run)
    run.character.location = "elsewhere"
    assert not kit.director.eligible(rain, run)


def test_action_and_practice_events_are_drawn() -> None:
    kit = build_kit()
    run = new_run(kit)
    assert kit.director.for_action(run, "定向调查") is not None
    assert kit.director.practice(run) is None
    run.character.pathway, run.character.sequence = "seer", 9
    picked = kit.director.practice(run)
    assert picked is not None and picked.sequence == 9


def test_choice_pays_cost_and_blocks_when_poor() -> None:
    kit = build_kit()
    run = new_run(kit)
    probe = kit.content.events["probe"]
    views = kit.resolver.views(probe, run)
    assert views[0].available and views[0].percent is not None
    outcome = kit.resolver.resolve(probe, 0, run)
    assert run.character.cash == 2400 - 100
    assert outcome.success is not None
    run.character.cash = 50
    assert not kit.resolver.views(probe, run)[0].available
    with pytest.raises(ValueError, match="现金不足"):
        kit.resolver.resolve(probe, 0, run)


def test_day_settlement_pays_living_and_recovers() -> None:
    kit = build_kit()
    run = new_run(kit)
    run.character.spirituality = 0
    day = run.world.day
    kit.days.settle(run, DayContext(rested=True))
    assert run.world.day == day + 1
    assert run.character.cash == 2400 - 12
    assert run.character.spirituality == kit.derived.spirit_max(run.character) // 2


def test_starving_and_effect_death_end_the_life() -> None:
    kit = build_kit()
    run = new_run(kit)
    run.character.cash = 0
    kit.days.settle(run, DayContext())
    assert run.character.life == 100 - kit.config.living.starving_life_loss
    kit.effects.apply(Effect(death="坠河"), run)
    summary = kit.days.settle(run, DayContext())
    assert summary.ended and run.character.status is LifeStatus.ENDED
    assert run.death_cause == "坠河"


def test_unused_potion_fuses_and_digestion_flows_naturally() -> None:
    kit = build_kit()
    run = new_run(kit)
    run.character.pathway, run.character.sequence = "seer", 9
    run.character.absorbed.append(Absorbed("seer", 9))
    run.character.potions.append(Potion("f8", "seer", 8, brewed_day=run.world.day))
    for _ in range(kit.config.advancement.potion_fuse_days):
        kit.days.settle(run, DayContext(rested=True))
    assert not run.character.potions
    natural = kit.config.digestion.natural_by_sequence[9]
    assert (
        run.character.absorbed[0].progress
        == natural * kit.config.advancement.potion_fuse_days
    )


def test_lifespan_exhaustion_ends_in_old_age() -> None:
    kit = build_kit()
    run = new_run(kit)
    run.character.lifespan_day = run.world.day
    for _ in range(kit.config.living.exhaustion_days + 1):
        if kit.days.settle(run, DayContext(rested=True)).ended:
            break
    assert run.death_cause == "寿终"


def test_credentials_expire_and_can_be_revoked() -> None:
    kit = build_kit()
    run = new_run(kit)
    kit.effects.apply(Effect(credentials=("天象窗口",), credential_days=2), run)
    kit.effects.apply(Effect(credentials=("长期盟约",)), run)
    for _ in range(2):
        kit.days.settle(run, DayContext(rested=True))
    assert "天象窗口" not in run.character.credentials
    assert "长期盟约" in run.character.credentials
    kit.effects.apply(Effect(revoke_credentials=("长期盟约",)), run)
    assert "长期盟约" not in run.character.credentials
