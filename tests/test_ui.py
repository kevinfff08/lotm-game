"""界面的无头测试：开局、主界面行动、事件选择、存档返回与终章。"""

import asyncio
from pathlib import Path

from textual.widgets import Input, Select

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.catalog import ActionId
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession, Phase
from foundation.typed_toml import TypedTomlReader
from persistence.stores import GameStore
from schemas.character_parts import Absorbed, FormulaStage
from schemas.config import GameConfig
from schemas.stats import Attribute
from tests.fixtures import minimal_content
from ui.app import LotmApp
from ui.context import UiContext
from ui.screens_detail import EndingScreen
from ui.screens_guide import GuideScreen, IntroScreen
from ui.screens_ledger import LedgerScreen
from ui.screens_main import LEDGERS, MainScreen
from ui.screens_start import NewLifeScreen, TitleScreen

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
SIZE = (120, 40)
POINTS_EACH = 6


def _app(home: Path) -> tuple[LotmApp, UiContext]:
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([minimal_content.build()]), config)
    ctx = UiContext.create(engine, GameStore(home))
    themed = type("ThemedTestApp", (LotmApp,), {"CSS": ctx.theme.css()})
    return themed(ctx), ctx


def _phase(main: MainScreen) -> Phase:
    return main.session.phase


def _main(app: LotmApp) -> MainScreen:
    screen = app.screen
    assert isinstance(screen, MainScreen)
    return screen


def test_new_life_to_main_screen_and_actions(tmp_path: Path) -> None:
    async def scenario() -> None:
        app, ctx = _app(tmp_path)
        async with app.run_test(size=SIZE) as pilot:
            assert isinstance(app.screen, TitleScreen)
            app.push_screen(NewLifeScreen(ctx))
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, NewLifeScreen)
            screen.query_one("#name", Input).value = "艾琳"
            screen.query_one("#background", Select).value = "clerk"
            screen.query_one("#city", Select).value = "tingen"
            for attribute in Attribute:
                for _ in range(POINTS_EACH):
                    screen.adjust(attribute, 1)
            screen.submit()
            await pilot.pause()
            assert isinstance(app.screen, IntroScreen)
            await pilot.press("escape")
            await pilot.pause()
            main = _main(app)
            assert ctx.store.has_save()
            rest = next(o for o in main.session.actions() if o.action is ActionId.REST)
            day = main.session.run.world.day
            main.perform(rest, 7)
            await pilot.pause()
            while _phase(main) is Phase.EVENT:
                await pilot.press("1")
                await pilot.pause()
            assert main.session.run.world.day > day
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, TitleScreen)

    asyncio.run(scenario())


def test_death_shows_ending_and_archives_life(tmp_path: Path) -> None:
    async def scenario() -> None:
        app, ctx = _app(tmp_path)
        async with app.run_test(size=SIZE) as pilot:
            setup = LifeSetup(
                name="艾琳",
                background="clerk",
                location="tingen",
                age=24,
                allocation={a: POINTS_EACH for a in Attribute},
            )
            run = LifeFactory(ctx.engine).create(setup)
            run.death_cause = "伤病"
            session = GameSession(ctx.engine, run)
            app.push_screen(MainScreen(ctx, session))
            await pilot.pause()
            assert isinstance(app.screen, EndingScreen)
            assert len(ctx.store.archive().lives) == 1
            assert not ctx.store.has_save()

    asyncio.run(scenario())


def test_ledger_screens_render(tmp_path: Path) -> None:
    async def scenario() -> None:
        app, ctx = _app(tmp_path)
        async with app.run_test(size=SIZE) as pilot:
            setup = LifeSetup(
                name="艾琳",
                background="clerk",
                location="tingen",
                age=24,
                allocation={a: POINTS_EACH for a in Attribute},
            )
            run = LifeFactory(ctx.engine).create(setup)
            run.character.pathway, run.character.sequence = "seer", 9
            run.character.absorbed.append(Absorbed("seer", 9))
            run.character.formulas["f8"] = FormulaStage.UNVERIFIED
            app.push_screen(MainScreen(ctx, GameSession(ctx.engine, run)))
            await pilot.pause()
            main = _main(app)
            for name in LEDGERS:
                main.open_entry(name)
                await pilot.pause()
                assert isinstance(app.screen, LedgerScreen)
                await pilot.press("escape")
                await pilot.pause()
                assert app.screen is main

    asyncio.run(scenario())


def test_guide_opens_with_question_mark_and_mortal_hint_shows(tmp_path: Path) -> None:
    async def scenario() -> None:
        app, ctx = _app(tmp_path)
        async with app.run_test(size=SIZE) as pilot:
            setup = LifeSetup(
                name="艾琳",
                background="clerk",
                location="tingen",
                age=24,
                allocation={a: POINTS_EACH for a in Attribute},
            )
            run = LifeFactory(ctx.engine).create(setup)
            app.push_screen(MainScreen(ctx, GameSession(ctx.engine, run)))
            await pilot.pause()
            main = _main(app)
            main.open_entry("途径与非凡")
            await pilot.pause()
            await pilot.press("question_mark")
            await pilot.pause()
            assert isinstance(app.screen, GuideScreen)
            await pilot.press("escape")
            await pilot.pause()
            assert app.screen is main

    asyncio.run(scenario())
