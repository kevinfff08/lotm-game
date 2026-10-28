"""势力服务的测试：以势力为兑换渠道的配方必须自动成为可兑换服务，价格按配置。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.daycycle import DayContext
from engine.genesis import LifeFactory, LifeSetup
from foundation.typed_toml import TypedTomlReader
from schemas.character_parts import FormulaStage, Membership
from schemas.config import GameConfig
from schemas.factions import Faction, FactionKind, ServiceKind
from schemas.materials import Channel, ChannelKind
from schemas.stats import Attribute
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"


def _engine() -> Engine:
    bundle = minimal_content.build()
    channel = Channel(kind=ChannelKind.FACTION, target="faction-night")
    formulas = tuple(
        replace(f, channels=(*f.channels, channel)) for f in bundle.formulas
    )
    faction = Faction(
        id="faction-night",
        name="值夜者",
        kind=FactionKind.CHURCH,
        description="黑夜女神教会的非凡者小队",
        pathways=("seer",),
        locations=("tingen",),
    )
    bundle = replace(bundle, formulas=formulas, factions=(faction,))
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    return Engine.build(ContentLibrary([bundle]), config)


def test_formula_channels_become_priced_services() -> None:
    engine = _engine()
    catalogue = engine.factions.catalogue("faction-night")
    formula_services = [s for s in catalogue if s.kind is ServiceKind.FORMULA]
    assert len(formula_services) == 9
    nine = next(s for s in formula_services if s.target == "f9")
    assert (
        nine.contribution == engine.config.factions.formula_contribution_by_sequence[9]
    )
    assert nine.rank_min == 1


def test_member_can_exchange_formula() -> None:
    engine = _engine()
    run = _run(engine)
    cfg = engine.config.factions
    run.character.factions["faction-night"] = Membership(
        trust=30,
        available=500,
        total=500,
        rank=cfg.service_rank_by_sequence[8],
        member=True,
    )
    index = next(
        i
        for i, s in enumerate(engine.factions.catalogue("faction-night"))
        if s.target == "f8"
    )
    assert not engine.factions.services(run, "faction-night")[index].reasons
    engine.factions.use(run, "faction-night", index)
    assert run.character.formulas["f8"] is FormulaStage.VERIFIED
    spent = cfg.formula_contribution_by_sequence[8]
    assert run.character.factions["faction-night"].available == 500 - spent


def _run(engine: Engine) -> RunState:
    setup = LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation={a: 6 for a in Attribute},
        pathway="seer",
    )
    return LifeFactory(engine).create(setup)


def test_promotion_requires_duty_credential_and_hostile_flag_blocks_joining() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.factions["faction-night"] = Membership(
        trust=50, available=0, total=200, rank=1, member=True
    )
    assert "尚未完成骨干的履职任务" in engine.factions.promotion_blockers(
        run, "faction-night"
    )
    run.character.credentials.add("履职：night：骨干")
    assert engine.factions.promotion_blockers(run, "faction-night") == []
    outsider = _run(engine)
    outsider.character.factions["faction-night"] = Membership(trust=50)
    outsider.character.flags.add("势务：night：敌对")
    assert "他们视你为敌" in engine.factions.join_blockers(outsider, "faction-night")


def test_members_receive_weekly_stipend_by_rank() -> None:
    engine = _engine()
    run = _run(engine)
    cfg = engine.config.factions
    run.character.factions["faction-night"] = Membership(
        trust=30, available=0, total=20, rank=1, member=True
    )
    run.world.day += cfg.stipend_days - run.world.day % cfg.stipend_days
    before = run.character.cash
    summary = engine.days.settle(run, DayContext())
    assert run.character.cash - before > cfg.stipend_by_rank[1] // 2
    assert any("薪俸" in note for note in summary.notes)
