"""开局快照的测试：可选开局日期、人物时期随日期叠加。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.genesis import LifeFactory, LifeSetup
from engine.people import npc_at
from foundation.typed_toml import TypedTomlReader
from schemas.config import GameConfig
from schemas.factions import Npc, NpcEra
from schemas.stats import Attribute
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
LATE_START = "1358-06-01"


def _engine() -> Engine:
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    return Engine.build(ContentLibrary([minimal_content.build()]), config)


def _setup(start_date: str = "") -> LifeSetup:
    return LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation={a: 6 for a in Attribute},
        pathway="seer",
        start_date=start_date,
    )


def test_life_can_start_from_the_later_snapshot() -> None:
    engine = _engine()
    run = LifeFactory(engine).create(_setup(LATE_START))
    assert run.world.day == engine.calendar.day_of(LATE_START)
    assert run.world.origin_day == run.world.day
    born = engine.calendar.full_years(run.character.birth_day, run.world.day)
    assert born == _setup().age


def test_unknown_start_date_is_rejected() -> None:
    engine = _engine()
    assert "没有这个开局时间" in LifeFactory(engine).problems(_setup("1400-01-01"))


def test_npc_eras_apply_in_date_order() -> None:
    engine = _engine()
    calendar = engine.calendar
    npc = Npc(
        id="klein",
        name="克莱恩",
        description="占卜家",
        location="tingen",
        sequence=9,
        eras=(
            NpcEra(date_from="1350-01-01", location="backlund", sequence=5),
            NpcEra(date_from="1352-01-01", absent=True),
        ),
    )
    early = npc_at(npc, calendar.day_of("1349-06-01"), calendar)
    assert (early.location, early.sequence, early.absent) == ("tingen", 9, False)
    middle = npc_at(npc, calendar.day_of("1351-01-01"), calendar)
    assert (middle.location, middle.sequence, middle.absent) == ("backlund", 5, False)
    late = npc_at(npc, calendar.day_of(LATE_START), calendar)
    assert (late.location, late.sequence, late.absent) == ("backlund", 5, True)
    assert replace(late, absent=False).description == "占卜家"
