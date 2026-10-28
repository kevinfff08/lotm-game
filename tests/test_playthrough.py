"""真实内容的完整人生界面测试：经窗口展示层从开局玩到终章，并登记卷宗。

决策借用自动玩家的选择，但每一步都经展示层执行；只验证流程能走完，不评判数值。
"""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from engine.assembly import Engine
from engine.session import Phase
from foundation.typed_toml import TypedTomlReader
from gui.presenter import Presenter, View
from persistence.stores import GameStore
from schemas.config_simulation import SimulationConfig
from schemas.config_ui import UiConfig
from schemas.stats import Attribute
from simulation.autoplayer import AutoPlayer, Policy

ROOT = Path(__file__).resolve().parent.parent
SIMULATION = ROOT / "configs" / "simulation.toml"
UI_CONFIG = ROOT / "configs" / "ui.toml"
MAX_STEPS = 6000
POINTS_EACH = 6
LIVES = 2


def _play(presenter: Presenter, index: int) -> bool:
    engine = presenter.engine
    config = replace(
        TypedTomlReader().load_file(SIMULATION, SimulationConfig), max_steps=MAX_STEPS
    )
    pathways = list(engine.content.pathways)
    starts = [x.id for x in engine.content.locations.values() if x.starting]
    backgrounds = list(engine.content.backgrounds)
    dates = engine.config.start.start_dates
    started = presenter.start_life(
        {
            "name": f"旅人{index}",
            "background": backgrounds[index % len(backgrounds)],
            "city": starts[index % len(starts)],
            "pathway": pathways[index % len(pathways)],
            "start": dates[index % len(dates)],
            "age": "24",
            "allocation": {a.value: POINTS_EACH for a in Attribute},
        }
    )
    assert started["ok"] is True
    session = presenter.session
    assert session is not None
    personas = list(config.personas.values())
    policy = Policy(
        target=pathways[index % len(pathways)],
        config=config,
        persona=personas[index % len(personas)],
    )
    brain = AutoPlayer(session, policy, index)
    for _ in range(MAX_STEPS):
        view: View
        if session.phase is Phase.EVENT:
            view = presenter.choose(brain._pick_choice())
        elif session.phase is Phase.MARKET:
            view = presenter.finish_market()
        else:
            option, days = brain._pick_action()
            presenter.entry = option.entry
            index_in_entry = presenter._entry_options().index(option)
            view = presenter.act(index_in_entry, days)
            if "confirm" in view:
                view = presenter.confirm_drink(index_in_entry)
            elif "review" in view:
                view = presenter._after(session.start(option, days))
        json.dumps(view, ensure_ascii=False)
        if "ending" in view:
            return True
    return False


@pytest.mark.slow
def test_full_lives_through_the_interface(tmp_path: Path) -> None:
    ui = TypedTomlReader().load_file(UI_CONFIG, UiConfig)
    presenter = Presenter(engine=Engine.load(), store=GameStore(tmp_path), config=ui)
    for index in range(LIVES):
        assert _play(presenter, index)
    assert len(presenter.store.archive().lives) == LIVES
