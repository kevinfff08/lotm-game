"""配置与状态快照的测试：配置错位或存档读坏都会静默改变游戏结果。"""

import dataclasses
from pathlib import Path

import pytest

from foundation.snapshot import SnapshotCodec
from foundation.typed_toml import TypedTomlError, TypedTomlReader
from schemas.character import CharacterState
from schemas.character_parts import Absorbed, FormulaStage, RuleKnowledge, RuleStage
from schemas.config import GameConfig
from schemas.stats import Attribute
from schemas.world_state import RunState, ScheduledEvent, WorldState

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "default.toml"
SEQUENCE_COUNT = 10


def _config() -> GameConfig:
    return TypedTomlReader().load_file(CONFIG, GameConfig)


def test_default_config_loads() -> None:
    config = _config()
    assert config.start.start_date == "1349-06-01"


def test_every_by_sequence_array_covers_ten_sequences() -> None:
    config = _config()
    for section in dataclasses.fields(config):
        part = getattr(config, section.name)
        for item in dataclasses.fields(part):
            if item.name.endswith("_by_sequence"):
                assert len(getattr(part, item.name)) == SEQUENCE_COUNT, item.name


def _run() -> RunState:
    character = CharacterState(
        name="艾琳",
        background="clerk",
        birth_day=1,
        lifespan_day=99,
        location="tingen",
        residence="lodging",
        attributes={a: 40 for a in Attribute},
        life=100,
        life_max=100,
        spirituality=100,
        cash=2400,
        humanity=80,
        pathway="fool",
        sequence=9,
        absorbed=[Absorbed(pathway="fool", sequence=9, progress=1234)],
        rules={"r1": RuleKnowledge(stage=RuleStage.GUESS, clusters=["簇"])},
        flags={"见过灰雾"},
        formulas={"f8": FormulaStage.PARTIAL},
    )
    world = WorldState(day=5, reserves={"fool:9": 59999})
    world.scheduled.append(ScheduledEvent(day=9, event="e1"))
    return RunState(seed=42, character=character, world=world)


def test_snapshot_round_trip_preserves_state() -> None:
    codec = SnapshotCodec()
    run = _run()
    restored = codec.loads(codec.dumps(run), RunState, "存档")
    assert restored == run


def test_corrupted_snapshot_is_rejected() -> None:
    codec = SnapshotCodec()
    text = codec.dumps(_run()).replace('"progress": 1234', '"progress": "很多"')
    with pytest.raises(TypedTomlError, match="progress"):
        codec.loads(text, RunState, "存档")
