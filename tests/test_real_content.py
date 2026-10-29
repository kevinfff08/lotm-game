"""真实内容的测试：内容必须可加载、可开局、可被自动游玩而不崩溃；成品须严格校验零问题。"""

from dataclasses import replace
from pathlib import Path

import pytest

from content.checker import ContentChecker
from engine.acting import SettledFact, _matches
from engine.assembly import Engine
from engine.catalog import ActionId
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession
from foundation.typed_toml import TypedTomlReader
from schemas.behavior import FactResult
from schemas.config_simulation import SimulationConfig
from schemas.effects import Effect
from schemas.stats import Attribute
from simulation.autoplayer import AutoPlayer, Policy

ROOT = Path(__file__).resolve().parent.parent
SMOKE_STEPS = 300
SMOKE_PATHWAYS = 3


def _engine() -> Engine:
    return Engine.load()


def test_real_content_loads_and_every_start_is_playable() -> None:
    engine = _engine()
    factory = LifeFactory(engine)
    starts = [loc for loc in engine.content.locations.values() if loc.starting]
    assert starts and engine.content.backgrounds
    pathways = list(engine.content.pathways)
    for index, background in enumerate(engine.content.backgrounds):
        for location in starts:
            setup = LifeSetup(
                name="试炼者",
                background=background,
                location=location.id,
                age=engine.config.start.age_min,
                allocation={a: 6 for a in Attribute},
                pathway=pathways[index % len(pathways)],
            )
            assert factory.problems(setup) == []
            session = GameSession(engine, factory.create(setup))
            assert session.actions()


def test_autoplayer_survives_real_content() -> None:
    engine = _engine()
    config = TypedTomlReader().load_file(
        ROOT / "configs" / "simulation.toml", SimulationConfig
    )
    config = replace(config, max_steps=SMOKE_STEPS)
    persona = next(iter(config.personas.values()))
    background = next(iter(engine.content.backgrounds))
    location = next(loc.id for loc in engine.content.locations.values() if loc.starting)
    for seed, pathway in enumerate(list(engine.content.pathways)[:SMOKE_PATHWAYS]):
        setup = LifeSetup(
            name="试炼者",
            background=background,
            location=location,
            age=engine.config.start.age_min,
            allocation={a: 6 for a in Attribute},
            pathway=pathway,
            seed=seed,
        )
        session = GameSession(engine, LifeFactory(engine).create(setup))
        assert (
            AutoPlayer(
                session,
                Policy(target=pathway, config=config, persona=persona),
                seed,
            ).play()
            > 0
        )


@pytest.mark.slow
def test_finished_content_passes_strict_validation() -> None:
    assert ContentChecker(strict=True).problems() == []


def test_event_actions_name_real_actions() -> None:
    engine = _engine()
    actions = {a.value for a in ActionId}
    wrong = {
        e.id: e.action
        for e in engine.content.events.values()
        if e.action is not None and e.action not in actions
    }
    assert not wrong


def test_practice_choices_without_check_can_still_match_their_rules() -> None:
    """无检定的选项结果为中性：若其行为事实只能在成功或失败时命中守则，就永远命中不了。"""
    engine = _engine()
    content = engine.content
    blocked = []
    for pathway in content.pathways.values():
        for sequence in pathway.sequences:
            branches = [
                b for rule in sequence.rules for b in (*rule.valid, *rule.violation)
            ]
            for event_id in sequence.practices:
                for choice in content.events[event_id].choices:
                    if choice.check is not None:
                        continue
                    for fact in choice.facts:
                        for branch in branches:
                            if not branch.results:
                                continue
                            hit = any(
                                _matches(branch, SettledFact(fact, r))
                                for r in branch.results
                            )
                            neutral = SettledFact(fact, FactResult.NEUTRAL)
                            if hit and not _matches(branch, neutral):
                                blocked.append(f"{event_id}：{choice.text}")
    assert not blocked


def test_every_ordinary_city_has_a_case_lead_wired_to_a_full_case() -> None:
    content = _engine().content
    for location in (x for x in content.locations.values() if not x.special):
        leads = [
            e
            for e in content.events.values()
            if e.action in (ActionId.INVESTIGATE.value, None)
            and location.id in e.locations
        ]
        cases = {
            project
            for event in leads
            for choice in event.choices
            for outcome in (choice.success, choice.failure)
            if outcome is not None
            for effect in outcome.effects
            for project in effect.unlock_projects
            if content.projects[project].category.value in ("事件链", "隐秘界域")
        }
        assert cases, location.id
        for project in cases:
            template = content.projects[project]
            assert template.stages, project
            if template.category.value == "事件链":
                assert all(s.event in content.events for s in template.stages)


def test_cases_out_of_reach_are_not_offered() -> None:
    engine = _engine()
    setup = LifeSetup(
        name="艾琳",
        background="bg-clerk",
        location="trier",
        age=24,
        allocation={a: 6 for a in Attribute},
        pathway="sun",
    )
    session = GameSession(engine, LifeFactory(engine).create(setup))
    engine.effects.apply(
        Effect(unlock_projects=("white-tower-1-ritual", "case-trier-choir")),
        session.run,
    )
    offered = {o.target for o in session.actions() if o.action is ActionId.PROJECT}
    assert "case-trier-choir" in offered
    assert "white-tower-1-ritual" not in offered
