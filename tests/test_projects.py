"""项目体系的测试：可重复项目放弃后可重来，材料搜寻成功后可再做，仪式成果不重复领取。"""

from dataclasses import replace
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.genesis import LifeFactory, LifeSetup
from engine.projects import ABANDONED, DISCOVERED, SUCCEEDED, ritual_complete
from foundation.typed_toml import TypedTomlReader
from schemas.config import GameConfig
from schemas.effects import Effect
from schemas.projects import ProjectCategory, ProjectTemplate, Stage
from schemas.stats import Attribute
from schemas.world_state import RunState
from tests.fixtures import minimal_content

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
HUNT = "hunt"
RITE = "rite"
REDO = "redo"


def _engine() -> Engine:
    bundle = minimal_content.build()
    stages = (Stage(name="追踪", days=1), Stage(name="取得", days=1))
    hunt = ProjectTemplate(
        id=HUNT,
        name="狩猎",
        category=ProjectCategory.MATERIAL,
        description="猎取材料",
        stages=stages,
        repeatable=True,
    )
    rite = replace(hunt, id=RITE, name="仪式", repeatable=False)
    redo = replace(hunt, id=REDO, name="可重做仪式", category=ProjectCategory.RITUAL)
    bundle = replace(bundle, projects=(*bundle.projects, hunt, rite, redo))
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
    for project in (HUNT, RITE, REDO):
        engine.projects.discover(run, project)
    return run


def _complete(engine: Engine, run: RunState, project: str) -> None:
    for _ in range(2):
        assert not engine.projects.begin(run, project)
        engine.projects.work_day(run)


def test_abandoned_repeatable_project_restarts_from_first_stage() -> None:
    engine = _engine()
    run = _run(engine)
    assert not engine.projects.begin(run, HUNT)
    engine.projects.work_day(run)
    engine.projects.abandon(run, HUNT)
    progress = run.character.projects[HUNT]
    assert (progress.status, progress.stage) == (DISCOVERED, 0)
    assert not engine.projects.blockers(run, HUNT)


def test_succeeded_repeatable_project_can_begin_again() -> None:
    engine = _engine()
    run = _run(engine)
    _complete(engine, run, HUNT)
    assert run.character.projects[HUNT].status == SUCCEEDED
    assert not engine.projects.begin(run, HUNT)
    assert run.character.projects[HUNT].stage == 0


def test_ordinary_project_stays_closed() -> None:
    engine = _engine()
    run = _run(engine)
    engine.projects.abandon(run, RITE)
    assert run.character.projects[RITE].status == ABANDONED
    assert engine.projects.blockers(run, RITE)


def test_repeatable_ritual_is_not_redone_after_success() -> None:
    engine = _engine()
    run = _run(engine)
    _complete(engine, run, REDO)
    assert run.character.projects[REDO].status == SUCCEEDED
    assert engine.projects.blockers(run, REDO)
    engine.projects.abandon(run, RITE)


def test_ritual_with_expired_window_is_incomplete() -> None:
    engine = _engine()
    run = _run(engine)
    window = ProjectTemplate(
        id="window",
        name="时效仪式",
        category=ProjectCategory.RITUAL,
        description="契约期内服药",
        stages=(Stage(name="订约", days=1),),
        success=(Effect(credentials=("契约有效",), credential_days=3),),
    )
    progress = run.character.projects[HUNT]
    progress.status = SUCCEEDED
    assert not ritual_complete(window, progress, run.character)
    run.character.credentials.add("契约有效")
    assert ritual_complete(window, progress, run.character)
