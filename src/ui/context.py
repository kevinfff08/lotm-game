"""界面共享上下文：引擎、配置、主题与存储。"""

from dataclasses import dataclass
from pathlib import Path

from engine.assembly import Engine
from foundation.typed_toml import TypedTomlReader
from persistence.stores import GameStore
from schemas.config_ui import UiConfig
from ui.distortion import NarrativeDistorter
from ui.theme import Theme

UI_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "ui.toml"


@dataclass(slots=True)
class UiContext:
    """各屏幕共享的对象。"""

    engine: Engine
    config: UiConfig
    theme: Theme
    distorter: NarrativeDistorter
    store: GameStore
    stable_text: bool = False

    @classmethod
    def create(cls, engine: Engine, store: GameStore) -> UiContext:
        """读取界面配置并装配上下文。"""
        config = TypedTomlReader().load_file(UI_CONFIG, UiConfig)
        return cls(
            engine=engine,
            config=config,
            theme=Theme(config),
            distorter=NarrativeDistorter(config),
            store=store,
        )
