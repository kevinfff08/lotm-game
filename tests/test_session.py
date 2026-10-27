"""游戏会话的端到端测试：行动、事件打断、日结、死亡结算与存读档。"""

from dataclasses import replace
from pathlib import Path

import pytest

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.catalog import ActionId, ActionOption
from engine.codex import FORMULAS, PATHWAYS, PLACES, Awareness
from engine.daycycle import DayContext
from engine.endings import WORK_DAYS_KEY
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession, Phase
from foundation.snapshot import SnapshotCodec
from foundation.typed_toml import TypedTomlReader
from persistence.stores import GameStore
from schemas.archive import LifeRecord
from schemas.character_parts import FormulaStage, Potion
from schemas.conditions import Condition
from schemas.config import GameConfig
from schemas.events import Choice, Cost, Event, EventCategory, Outcome
from schemas.materials import Material, MaterialRole
from schemas.stats import Attribute
from schemas.world import Job
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"


def _engine() -> Engine:
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    return Engine.build(ContentLibrary([minimal_content.build()]), config)


def _setup(seed: int = 3) -> LifeSetup:
    allocation = {a: 6 for a in Attribute}
    return LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation=allocation,
        seed=seed,
    )


def _session(seed: int = 3) -> GameSession:
    engine = _engine()
    return GameSession(engine, LifeFactory(engine).create(_setup(seed)))


def _phase(session: GameSession) -> Phase:
    return session.phase


def _option(session: GameSession, action: ActionId) -> ActionOption:
    return next(o for o in session.actions() if o.action is action)


def test_new_life_applies_background_and_world_reserves() -> None:
    engine = _engine()
    run = LifeFactory(engine).create(_setup())
    assert run.character.attributes[Attribute.CHARISMA] == 40 + 6 + 4
    assert run.world.reserves["seer:9"] == engine.config.world.reserves_by_sequence[9]
    bad = LifeFactory(engine).problems(
        LifeSetup(name="", background="x", location="tingen", age=5, allocation={})
    )
    assert len(bad) >= 4


def test_seven_day_rest_advances_time() -> None:
    session = _session()
    day = session.run.world.day
    while session.run.world.day < day + 7:
        if session.phase is Phase.EVENT:
            session.choose(0)
        elif session.phase is Phase.IDLE:
            session.start(_option(session, ActionId.REST), days=7)
    assert session.phase in (Phase.IDLE, Phase.EVENT)


def test_work_pays_wage() -> None:
    session = _session()
    cash = session.run.character.cash
    session.start(_option(session, ActionId.WORK))
    while session.phase is Phase.EVENT:
        session.choose(len(session.choice_views()) - 1)
    assert session.run.character.cash == cash + 24 - 12


def test_investigation_event_interrupts_then_continues() -> None:
    session = _session()
    day = session.run.world.day
    session.start(_option(session, ActionId.INVESTIGATE))
    assert session.phase is Phase.EVENT
    event = session.current_event()
    assert event is not None and event.id == "probe"
    session.choose(1)
    assert _phase(session) is Phase.IDLE
    assert session.run.world.day == day + 1


def test_practice_is_blocked_for_mortals() -> None:
    session = _session()
    option = _option(session, ActionId.PRACTICE)
    assert option.reasons
    with pytest.raises(ValueError):
        session.start(option)


def test_fatal_drink_ends_life_with_an_ending() -> None:
    for seed in range(60):
        session = _session(seed)
        run = session.run
        run.character.load = 9000
        run.character.potions.append(Potion("f9", "seer", 9, brewed_day=run.world.day))
        session.start(_option(session, ActionId.DRINK))
        if session.phase is Phase.ENDED:
            assert run.ending is not None
            return
    raise AssertionError("高负荷服药应当有失败的种子")


def test_save_and_resume_mid_event() -> None:
    session = _session()
    session.start(_option(session, ActionId.INVESTIGATE))
    codec = SnapshotCodec()
    restored = codec.loads(codec.dumps(session.run), RunState, "存档")
    resumed = GameSession(session.engine, restored)
    assert resumed.phase is Phase.EVENT
    event = resumed.current_event()
    assert event is not None and event.id == "probe"


def test_forced_event_fires_once_within_its_date_window() -> None:
    forced = Event(
        id="tingen-smog",
        title="浓雾",
        text="街上起了雾。",
        category=EventCategory.FORCED,
        locations=("tingen",),
        condition=Condition(date_from="1349-06-03", date_to="1349-06-10"),
        max_times=1,
        choices=(Choice(text="关窗", success=Outcome(text="雾散了。")),),
    )
    bundle = minimal_content.build()
    bundle = replace(bundle, events=(*bundle.events, forced))
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([bundle]), config)
    session = GameSession(engine, LifeFactory(engine).create(_setup()))
    seen: list[int] = []
    start = session.run.world.day
    while session.run.world.day < start + 14:
        if session.phase is Phase.EVENT:
            if session.current_event() is forced:
                seen.append(session.run.world.day)
            session.choose(0)
        elif session.phase is Phase.IDLE:
            session.start(_option(session, ActionId.REST), days=7)
    assert len(seen) == 1
    assert start + 2 <= seen[0] < start + 9


def test_untradable_items_cannot_be_sold() -> None:
    bundle = minimal_content.build()
    unique = Material(
        id="unique",
        name="唯一性",
        role=MaterialRole.MAIN,
        description="不可交易",
        tradable=False,
    )
    bundle = replace(bundle, materials=(*bundle.materials, unique))
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([bundle]), config)
    run = LifeFactory(engine).create(_setup())
    run.character.items["unique"] = 1
    cash = run.character.cash
    engine.market.sell(run, "unique")
    assert run.character.items["unique"] == 1
    assert run.character.cash == cash


def test_ending_grants_legacy_unlock_flags() -> None:
    engine = _engine()
    run = LifeFactory(engine).create(_setup())
    world = engine.config.world
    run.character.training[WORK_DAYS_KEY] = world.legacy_work_days
    run.character.cash = world.legacy_estate_cash
    engine.endings.ending(run)
    assert world.legacy_work_flag in run.character.flags
    assert world.legacy_estate_flag in run.character.flags
    assert world.legacy_rest_flag not in run.character.flags


def test_work_counts_days_toward_legacy() -> None:
    session = _session()
    option = _option(session, ActionId.WORK)
    session.start(option)
    while session.phase is Phase.EVENT:
        session.choose(0)
    assert session.run.character.training.get(WORK_DAYS_KEY, 0) >= 1


def test_event_without_affordable_choice_offers_fallback() -> None:
    engine = _engine()
    run = LifeFactory(engine).create(_setup())
    run.character.cash = 0
    event = Event(
        id="toll",
        title="收费",
        text="要过去得先付钱。",
        category=EventCategory.DAILY,
        choices=(
            Choice(text="付钱", cost=Cost(cash=100), success=Outcome(text="过去了。")),
        ),
    )
    views = engine.resolver.views(event, run)
    assert not views[0].available
    fallback = views[-1]
    assert fallback.available and fallback.index == len(event.choices)
    outcome = engine.resolver.resolve(event, fallback.index, run)
    assert outcome.text == engine.config.events.fallback_outcome


def test_codex_collects_and_archive_keeps_highest_awareness(tmp_path: Path) -> None:
    engine = _engine()
    run = LifeFactory(engine).create(_setup())
    run.character.formulas["f9"] = FormulaStage.HEARD
    run.character.history.append("seer:9")
    engine.days.settle(run, DayContext())
    codex = engine.codex.collect(run)
    assert codex[PLACES]["tingen"] == Awareness.WITNESSED
    assert codex[PATHWAYS]["seer:9"] == Awareness.UNDERSTOOD
    assert codex[FORMULAS]["f9"] == Awareness.HEARD
    store = GameStore(tmp_path)
    record = LifeRecord("艾琳", "灯下的余生", "一生", "凡人")
    store.record_life(run, record, set(), codex)
    run.character.formulas["f9"] = FormulaStage.VERIFIED
    store.record_life(run, record, set(), {FORMULAS: {"f9": Awareness.HEARD}})
    assert store.archive().codex[FORMULAS]["f9"] == Awareness.HEARD
    store.record_life(run, record, set(), engine.codex.collect(run))
    assert store.archive().codex[FORMULAS]["f9"] == Awareness.UNDERSTOOD


def test_long_plan_pauses_when_life_falls_below_half() -> None:
    session = _session()
    run = session.run
    run.character.life = run.character.life_max // 2 + 1
    run.character.cash = 0
    day = run.world.day
    session.start(_option(session, ActionId.REST), days=30)
    while session.phase is Phase.EVENT:
        session.choose(0)
    assert session.phase is Phase.IDLE
    assert run.world.day - day < 30
    assert any("计划暂停" in entry.text for entry in run.log) or (
        run.character.life * 2 < run.character.life_max
    )


def test_changing_job_takes_effect_immediately() -> None:
    bundle = minimal_content.build()
    porter = Job(id="porter", name="搬运工", daily_pay=20)
    town = replace(bundle.locations[0], jobs=(*bundle.locations[0].jobs, "porter"))
    bundle = replace(
        bundle, jobs=(*bundle.jobs, porter), locations=(town, *bundle.locations[1:])
    )
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([bundle]), config)
    session = GameSession(engine, LifeFactory(engine).create(_setup()))
    option = next(
        o
        for o in session.actions()
        if o.action is ActionId.CHANGE_JOB and o.target == "porter"
    )
    session.start(option)
    assert session.run.character.job == "porter"
