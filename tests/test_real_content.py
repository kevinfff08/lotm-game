"""真实内容的测试：全部数据都能读取、通过校验，每个条目页都能生成。"""

import json
from pathlib import Path

from content.catalog import Catalog
from content.loader import ContentLoader
from content.validation import ContentChecker
from foundation.typed_toml import TypedTomlReader
from gui.presenter import WEB_ROOT, Presenter
from schemas.config import UiConfig

UI = Path(__file__).resolve().parents[1] / "configs" / "ui.toml"


def test_real_content_passes_validation() -> None:
    checker = ContentChecker(Catalog(ContentLoader().load()), WEB_ROOT)
    assert checker.problems() == []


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
