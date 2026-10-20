"""势力服务的测试：以势力为兑换渠道的配方必须自动成为可兑换服务，价格按配置。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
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
    run.character.factions["faction-night"] = Membership(
        trust=30, available=50, total=50, rank=1, member=True
    )
    index = next(
        i
        for i, s in enumerate(engine.factions.catalogue("faction-night"))
        if s.target == "f9"
    )
    engine.factions.use(run, "faction-night", index)
    assert run.character.formulas["f9"] is FormulaStage.VERIFIED
    assert run.character.factions["faction-night"].available == 50 - 10


def _run(engine: Engine) -> RunState:
    setup = LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation={a: 6 for a in Attribute},
    )
    return LifeFactory(engine).create(setup)
