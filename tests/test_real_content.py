"""真实内容的测试：全部数据都能读取，每个入口页和条目页都能生成。"""

import json
from pathlib import Path

from foundation.typed_toml import TypedTomlReader
from gui.presenter import Presenter
from schemas.config import UiConfig

UI = Path(__file__).resolve().parents[1] / "configs" / "ui.toml"


def test_every_real_page_renders() -> None:
    config = TypedTomlReader().load_file(UI, UiConfig)
    presenter = Presenter.load(config)
    for item in config.entrances:
        json.dumps(presenter.section(item.key))
    for entry in presenter._catalog.entries():
        ref = {
            "kind": entry.ref.kind.value,
            "name": entry.ref.name,
            "seq": entry.ref.sequence,
        }
        json.dumps(presenter.entry(ref))
