"""真实内容的入门路径测试：凡人经黑夜教会成为不眠者（原著克莱恩的途径入口）。

只用正常行动：选择提升黑夜教会信任与贡献的选项、加入组织、兑换配方与材料、
调配并服药。断言多局中有人在一年内走通，用于防止入口渠道被内容改动意外切断。
"""

from collections import defaultdict

import pytest

from engine.assembly import Engine
from engine.catalog import ActionId, ActionOption
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession, Phase
from schemas.character_parts import FormulaStage
from schemas.stats import Attribute

FACTION = "faction-evernight"
PATHWAY = "darkness"
LIMIT_DAYS = 365
SEEDS = 6
FATIGUE_REST = 60
LIFE_REST_PERCENT = 60
INVESTIGATE_CASH = 200
WANTED_CONTRIBUTION = 40
PERCENT = 100
COMPLETE = (FormulaStage.UNVERIFIED, FormulaStage.VERIFIED)


def _choice_score(session: GameSession, index: int) -> tuple[int, int]:
    event = session.current_event()
    if event is None or index >= len(event.choices):
        return (-1, 0)
    choice = event.choices[index]
    score = sum(
        effect.faction_trust.get(FACTION, 0) + effect.contribution.get(FACTION, 0)
        for effect in choice.success.effects
    )
    return (score - (PERCENT * PERCENT if choice.lethal else 0), 0)


def _play(engine: Engine, seed: int) -> bool:
    content = engine.content
    sequence = content.sequence(PATHWAY, 9)
    formula = content.formulas[sequence.formula]
    wanted = {
        sequence.name,
        *(content.materials[m].name for m in (*formula.main, *formula.auxiliary)),
    }
    run = LifeFactory(engine).create(
        LifeSetup(
            name="入门者",
            background="bg-clerk",
            location="tingen",
            age=24,
            allocation={a: 6 for a in Attribute},
            intent=PATHWAY,
            seed=seed,
        )
    )
    session = GameSession(engine, run)
    character = run.character
    first = run.world.day
    while run.world.day - first < LIMIT_DAYS and session.phase is not Phase.ENDED:
        if character.sequence is not None:
            return True
        if session.phase is Phase.EVENT:
            views = [v for v in session.choice_views() if v.available]
            best = max(
                views, key=lambda v: (_choice_score(session, v.index), v.percent or 0)
            )
            session.choose(best.index)
            continue
        if session.phase is Phase.MARKET:
            session.finish_market()
            continue
        by: dict[ActionId, list[ActionOption]] = defaultdict(list)
        for option in session.actions():
            if not option.reasons:
                by[option.action].append(option)
        life_low = (
            character.life * PERCENT
            < engine.derived.life_max(character) * LIFE_REST_PERCENT
        )
        held = {content.materials[k].name for k in character.items}
        stage = character.formulas.get(formula.id)
        services = [
            o
            for o in by[ActionId.SERVICE]
            if o.target == FACTION
            and any(n in o.label and n not in held for n in wanted)
            and not ("配方兑换" in o.label and stage in COMPLETE)
        ]
        joins = [o for o in by[ActionId.JOIN] if o.target == FACTION]
        membership = character.factions.get(FACTION)
        needs_more = membership is None or membership.available < WANTED_CONTRIBUTION
        if (character.fatigue >= FATIGUE_REST or life_low) and by[ActionId.REST]:
            pick = by[ActionId.REST][0]
        elif by[ActionId.DRINK]:
            pick = by[ActionId.DRINK][0]
        elif by[ActionId.BREW]:
            pick = by[ActionId.BREW][0]
        elif joins:
            pick = joins[0]
        elif services:
            pick = services[0]
        elif (
            needs_more
            and character.cash > INVESTIGATE_CASH
            and by[ActionId.INVESTIGATE]
        ):
            pick = by[ActionId.INVESTIGATE][0]
        elif by[ActionId.WORK]:
            pick = by[ActionId.WORK][0]
        else:
            pick = by[ActionId.REST][0]
        session.start(pick, 1)
    return character.sequence is not None


@pytest.mark.slow
def test_mortal_can_become_sleepless_through_the_evernight_church() -> None:
    engine = Engine.load()
    reached = sum(_play(engine, seed) for seed in range(SEEDS))
    assert reached >= 1
