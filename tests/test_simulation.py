"""批量模拟的测试：自动游玩不能卡死，并能走通"买配方→买材料→调配→服药"的入门路线。"""

from dataclasses import replace
from pathlib import Path

import pytest

from content.library import ContentLibrary
from engine.assembly import Engine
from foundation.typed_toml import TypedTomlReader
from schemas.config import GameConfig
from schemas.config_simulation import SimulationConfig
from schemas.materials import Channel, ChannelKind
from simulation.batch import BatchSimulator
from tests.fixtures import minimal_content

ROOT = Path(__file__).resolve().parent.parent
FAST_STEPS = 400
CHEAP_POUNDS = 2


def _simulator(max_steps: int) -> BatchSimulator:
    bundle = minimal_content.build()
    market = Channel(kind=ChannelKind.BLACK_MARKET, target="tingen")
    material = replace(
        bundle.materials[0], pathway="seer", sequence=9, channels=(market,)
    )
    bundle = replace(bundle, materials=(material,))
    config = TypedTomlReader().load_file(ROOT / "configs" / "default.toml", GameConfig)
    cheap = replace(config.economy, main_price_by_sequence=(0,) * 9 + (CHEAP_POUNDS,))
    config = replace(config, economy=cheap)
    engine = Engine.build(ContentLibrary([bundle]), config)
    sim = TypedTomlReader().load_file(
        ROOT / "configs" / "simulation.toml", SimulationConfig
    )
    return BatchSimulator(engine, replace(sim, max_steps=max_steps), "clerk", "tingen")


def test_autoplayer_reaches_first_sequence_without_getting_stuck() -> None:
    simulator = _simulator(FAST_STEPS)
    stats = simulator.run("seer", "普通", lives=4)
    assert stats.lives == 4
    assert stats.share_at_least(9) > 0
    assert "愚者" in simulator.report("seer", "普通", stats)


@pytest.mark.slow
def test_long_lives_finish_or_hit_step_limit() -> None:
    simulator = _simulator(20000)
    stats = simulator.run("seer", "冒进", lives=20)
    assert sum(stats.endings.values()) == 20
