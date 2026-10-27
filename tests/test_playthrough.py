"""真实内容的完整人生界面测试：从开局屏幕玩到终章屏幕，并登记卷宗。

决策借用自动玩家的选择，但每一步都经界面执行；只验证流程能走完，不评判数值。
"""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from textual.widgets import Input, Select

from engine.assembly import Engine
from engine.session import Phase
from foundation.typed_toml import TypedTomlReader
from persistence.stores import GameStore
from schemas.config_simulation import SimulationConfig
from schemas.stats import Attribute
from simulation.autoplayer import AutoPlayer, Policy
from ui.app import LotmApp
from ui.context import UiContext
from ui.screens_detail import EndingScreen
from ui.screens_guide import IntroScreen
from ui.screens_main import MainScreen
from ui.screens_start import NewLifeScreen

ROOT = Path(__file__).resolve().parent.parent
SIMULATION = ROOT / "configs" / "simulation.toml"
MAX_STEPS = 6000
POINTS_EACH = 6
LIVES = 2
DIGIT_KEYS = 9


async def _play(app: LotmApp, ctx: UiContext, pilot: object, index: int) -> bool:
    engine = ctx.engine
    config = replace(
        TypedTomlReader().load_file(SIMULATION, SimulationConfig), max_steps=MAX_STEPS
    )
    pathways = list(engine.content.pathways)
    starts = [x.id for x in engine.content.locations.values() if x.starting]
    app.push_screen(NewLifeScreen(ctx))
    await pilot.pause()  # type: ignore[attr-defined]
    screen = app.screen
    assert isinstance(screen, NewLifeScreen)
    screen.query_one("#name", Input).value = f"旅人{index}"
    backgrounds = list(engine.content.backgrounds)
    screen.query_one("#background", Select).value = backgrounds[
        index % len(backgrounds)
    ]
    screen.query_one("#city", Select).value = starts[index % len(starts)]
    screen.query_one("#intent", Select).value = pathways[index % len(pathways)]
    dates = engine.config.start.start_dates
    screen.query_one("#start", Select).value = dates[index % len(dates)]
    for attribute in Attribute:
        for _ in range(POINTS_EACH):
            screen.adjust(attribute, 1)
    screen.submit()
    await pilot.pause()  # type: ignore[attr-defined]
    assert isinstance(app.screen, IntroScreen)
    await pilot.press("escape")  # type: ignore[attr-defined]
    await pilot.pause()  # type: ignore[attr-defined]
    main = app.screen
    assert isinstance(main, MainScreen)
    session = main.session
    personas = list(config.personas.values())
    policy = Policy(
        target=pathways[index % len(pathways)],
        config=config,
        persona=personas[index % len(personas)],
    )
    brain = AutoPlayer(session, policy, index)
    for _ in range(MAX_STEPS):
        if isinstance(app.screen, EndingScreen):
            return True
        if session.phase is Phase.EVENT:
            choice = brain._pick_choice()
            if choice < DIGIT_KEYS:
                await pilot.press(str(choice + 1))  # type: ignore[attr-defined]
            else:
                session.choose(choice)
        elif session.phase is Phase.IDLE:
            option, days = brain._pick_action()
            main.perform(option, days)
        elif session.phase is Phase.MARKET:
            await pilot.press("escape")  # type: ignore[attr-defined]
        await pilot.pause()  # type: ignore[attr-defined]
    return isinstance(app.screen, EndingScreen)


@pytest.mark.slow
def test_full_lives_through_the_interface(tmp_path: Path) -> None:
    async def scenario() -> None:
        engine = Engine.load()
        ctx = UiContext.create(engine, GameStore(tmp_path))
        themed = type("PlayApp", (LotmApp,), {"CSS": ctx.theme.css()})
        app = themed(ctx)
        async with app.run_test(size=(140, 48)) as pilot:
            for index in range(LIVES):
                assert await _play(app, ctx, pilot, index)
                await pilot.click("#title")
                await pilot.pause()
        assert len(ctx.store.archive().lives) == LIVES

    asyncio.run(scenario())
