"""恩赐与序列之上的测试：授予、适应、印记、撤权、源质融合风险与里程碑结局。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.acting import SettledFact
from engine.assembly import Engine
from engine.catalog import ActionId
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession, Phase
from foundation.typed_toml import TypedTomlReader
from schemas.behavior import BehaviorFact, FactResult
from schemas.beyond import Sefirah
from schemas.character_parts import FormulaStage
from schemas.config import GameConfig
from schemas.materials import Formula, FormulaKind, Material, MaterialRole
from schemas.pathways import PathwayKind
from schemas.projects import Stage, StageRisk
from schemas.stats import Attribute
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
BOON = "aeon"
PROVIDER = "宿命之环"


def _engine() -> Engine:
    bundle = minimal_content.build()
    seer = bundle.pathways[0]
    boon = replace(
        seer,
        id=BOON,
        name="永劫者",
        kind=PathwayKind.BOON,
        provider=PROVIDER,
        throne_project="throne",
        sequences=tuple(
            replace(
                s,
                formula=f"{BOON}-{s.number}",
                practices=tuple(p.replace("seer", BOON) for p in s.practices),
                abilities=tuple(replace(a, id=f"{BOON}-{a.id}") for a in s.abilities),
                rules=tuple(replace(r, id=f"{BOON}-{r.id}") for r in s.rules),
            )
            for s in seer.sequences
        ),
    )
    practices = tuple(
        replace(e, id=e.id.replace("seer", BOON), pathway=BOON)
        for e in bundle.events
        if e.pathway == "seer"
    )
    offering = Material(
        id="offering", name="祭品", role=MaterialRole.ORDINARY, description="供奉"
    )
    grants = tuple(
        Formula(
            id=f"{BOON}-{n}",
            pathway=BOON,
            sequence=n,
            main={"offering": 1},
            auxiliary={},
            channels=(),
            kind=FormulaKind.GRANT,
        )
        for n in range(9, -1, -1)
    )
    sefirah = Sefirah(
        id="sefirah-castle",
        name="源堡",
        old_one="诡秘之主",
        description="灰雾之上",
        location="tingen",
        holder="天尊遗留",
        will=70,
        group="mystery",
    )
    bundle = replace(
        bundle,
        pathways=(seer, boon),
        events=(*bundle.events, *practices),
        materials=(*bundle.materials, offering),
        formulas=(*bundle.formulas, *grants),
        sefirot=(sefirah,),
    )
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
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
    run.character.items["offering"] = 3
    return run


def _granted(engine: Engine) -> RunState:
    for seed in range(50):
        run = _run(engine)
        run.seed = seed
        if engine.boons.grant(run, engine.content.formulas[f"{BOON}-9"]).success:
            return run
    raise AssertionError("低风险授予应当有成功的种子")


def test_grant_creates_contract_and_mark_floor() -> None:
    engine = _engine()
    run = _granted(engine)
    contract = run.character.boons[BOON]
    assert contract.level == 9
    assert run.character.items["offering"] == 2
    assert (
        run.character.pollution[PROVIDER]
        == engine.config.boons.mark_floor_by_sequence[9]
    )
    abilities = {a.id for a in engine.abilities.owned(run.character)}
    assert f"{BOON}-a9" in abilities


def test_focused_practice_adapts_instead_of_digesting() -> None:
    engine = _engine()
    run = _granted(engine)
    run.character.focus = BOON
    fact = SettledFact(BehaviorFact(tags=("占卜",), cluster="甲"), FactResult.SUCCESS)
    report = engine.acting.settle(run, [fact])
    assert report.gained == 180
    assert run.character.boons[BOON].adaptation == 180
    assert not run.character.absorbed


def test_missed_obligation_revokes_after_grace() -> None:
    engine = _engine()
    run = _granted(engine)
    contract = run.character.boons[BOON]
    run.world.day = contract.obligation_day + engine.config.boons.grace_days + 1
    engine.boons.daily(run)
    assert contract.status == "已撤回"
    assert not any(a.id.startswith(BOON) for a in engine.abilities.owned(run.character))
    assert PROVIDER in run.character.pollution


def test_sefirah_fusion_risk_formula() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.humanity = 90
    stage = Stage(
        name="本体融合", days=1, risk=StageRisk.SEFIRAH, risk_target="sefirah-castle"
    )
    asc = engine.config.ascension
    expected = (
        asc.sefirah_base + 70 * asc.sefirah_will_factor + 90 * asc.sefirah_anchor_factor
    )
    assert engine.ascension.risk(run, stage) == min(
        expected, engine.config.advancement.risk_max
    )


def test_closure_with_apotheosis_milestone_ends_as_god() -> None:
    engine = _engine()
    session = GameSession(engine, _run(engine))
    session.run.character.credentials.add(engine.config.ascension.apotheosis_credential)
    option = next(o for o in session.actions() if o.action is ActionId.CLOSURE)
    assert not option.reasons
    session.start(option)
    assert session.phase is Phase.ENDED
    assert session.run.ending is not None
    assert engine.content.endings[session.run.ending].category.value == "成神"


def test_grant_action_offered_when_procedure_known() -> None:
    engine = _engine()
    session = GameSession(engine, _run(engine))
    session.run.character.formulas[f"{BOON}-9"] = FormulaStage.VERIFIED
    grants = [o for o in session.actions() if o.action is ActionId.GRANT]
    assert grants and not grants[0].reasons
