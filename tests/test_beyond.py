"""恩赐与序列之上的测试：授予、熟练度、越级、序列一份数、神性授予回落、收回、源质融合与里程碑结局。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.acting import SettledFact
from engine.assembly import Engine
from engine.catalog import ActionId
from engine.daycycle import DayContext
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession, Phase
from foundation.typed_toml import TypedTomlReader
from schemas.behavior import BehaviorFact, FactResult, Rank
from schemas.beyond import Sefirah
from schemas.character_parts import (
    BOON_REVOKED,
    Absorbed,
    BoonContract,
    FormulaStage,
    Potion,
)
from schemas.config import GameConfig
from schemas.effects import Effect
from schemas.materials import Formula, FormulaKind, Material, MaterialRole
from schemas.pathways import PathwayKind
from schemas.projects import ProjectCategory, ProjectTemplate, Stage, StageRisk
from schemas.stats import Attribute
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
BOON = "aeon"
PROVIDER = "宿命之环"
CONTEST = "contest-castle"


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
        contest_project=CONTEST,
    )
    contest = ProjectTemplate(
        id=CONTEST,
        name="登上灰雾",
        category=ProjectCategory.SEFIRAH,
        description="争夺源质",
        stages=(Stage(name="接触", days=1),),
    )
    bundle = replace(
        bundle,
        pathways=(seer, boon),
        events=(*bundle.events, *practices),
        materials=(*bundle.materials, offering),
        formulas=(*bundle.formulas, *grants),
        sefirot=(sefirah,),
        projects=(*bundle.projects, contest),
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
        pathway="seer",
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


def test_grant_gives_boon_without_characteristic() -> None:
    engine = _engine()
    run = _granted(engine)
    contract = run.character.boons[BOON]
    assert contract.level == 9
    assert not contract.skipped
    assert run.character.items["offering"] == 2
    assert [p.pathway for p in run.character.absorbed] == ["seer"]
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
    assert [p.pathway for p in run.character.absorbed] == ["seer"]


def test_provider_revokes_boon_by_effect() -> None:
    engine = _engine()
    run = _granted(engine)
    run.character.focus = BOON
    engine.effects.apply(Effect(revoke_boons=(BOON,)), run)
    assert run.character.boons[BOON].status == BOON_REVOKED
    assert run.character.focus is None
    assert not any(a.id.startswith(BOON) for a in engine.abilities.owned(run.character))


def test_skipped_grant_weakens_current_level() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.boons[BOON] = BoonContract(level=9, adaptation=10000, skipped=True)
    ability = engine.content.pathways[BOON].sequence(9).abilities[0].id
    expected = (
        engine.config.boons.adaptation_factors[-1] * engine.config.boons.skipped_factor
    )
    assert engine.abilities.factor(run.character, ability) == expected


def test_angel_grants_are_limited_per_pathway() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.boons[BOON] = BoonContract(level=2)
    formula = engine.content.formulas[f"{BOON}-1"]
    assert not engine.boons.assess(run, formula).blockers
    run.world.stock[f"序列一恩赐已授出：{BOON}"] = (
        engine.config.boons.angel_grants_per_pathway
    )
    assert (
        "这条途径的序列一恩赐已全部授出" in engine.boons.assess(run, formula).blockers
    )


def test_divine_grant_falls_back_when_expired() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.boons[BOON] = BoonContract(level=0, expires_day=5, previous_level=1)
    run.world.day = 3
    assert not engine.boons.daily(run)
    run.world.day = 4
    assert engine.boons.daily(run)
    contract = run.character.boons[BOON]
    assert (contract.level, contract.expires_day, contract.previous_level) == (
        1,
        0,
        None,
    )


def test_sefirah_fusion_risk_formula() -> None:
    engine = _engine()
    run = _run(engine)
    run.character.humanity = 90
    run.character.load = 0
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


def test_true_god_discovers_group_sefirah_contest() -> None:
    engine = _engine()
    prefix = engine.config.advancement.throne_credential_prefix
    for seed in range(200):
        run = _run(engine)
        run.seed = seed
        character = run.character
        character.pathway, character.sequence = "seer", 1
        full = engine.config.digestion.full
        character.absorbed.append(Absorbed("seer", 1, progress=full))
        character.credentials.add(f"{prefix}seer")
        potion = Potion(formula="f0", pathway="seer", sequence=0, brewed_day=0)
        character.potions.append(potion)
        if engine.advancement.drink(run, potion).success:
            assert CONTEST in character.projects
            return
    raise AssertionError("成神服药应当有成功的种子")


def test_integrating_before_containment_adds_order_risk() -> None:
    engine = _engine()
    run = _run(engine)
    asc = engine.config.ascension
    stage = Stage(
        name="本体融合", days=1, risk=StageRisk.SEFIRAH, risk_target="sefirah-castle"
    )
    before = engine.ascension.risk(run, stage)
    run.character.flags.add(f"{asc.component_flag_prefix}seer")
    expected = min(
        before + asc.order_risk_by_count[1], engine.config.advancement.risk_max
    )
    assert engine.ascension.risk(run, stage) == expected


def test_fused_sefirah_adds_daily_load() -> None:
    engine = _engine()
    asc = engine.config.ascension
    plain, fused = _run(engine), _run(engine)
    fused.character.flags.add(f"{asc.sefirah_flag_prefix}sefirah-castle")
    for run in (plain, fused):
        run.character.load = 3000
        engine.days.settle(run, DayContext())
    extra = -(-70 // asc.fused_will_divisor)
    assert fused.character.load - plain.character.load == extra


def test_divine_grant_records_the_divinity_milestone() -> None:
    engine = _engine()
    run = _granted(engine)
    run.character.boons[BOON].level = 1
    formula = engine.content.formulas[f"{BOON}-0"]
    for seed in range(200):
        run.seed = seed
        run.character.items["offering"] = 3
        if engine.boons.grant(run, formula).success:
            break
    assert engine.config.ascension.divine_credential in run.character.credentials


def test_high_milestones_raise_rank() -> None:
    engine = _engine()
    run = _run(engine)
    assert engine.abilities.rank(run.character) is Rank.LOW
    run.character.credentials.add("里程碑：旧日")
    assert engine.abilities.rank(run.character) is Rank.OLD_ONE
    run.character.credentials.add("里程碑：支柱")
    assert engine.abilities.rank(run.character) is Rank.PILLAR
