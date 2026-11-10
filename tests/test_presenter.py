"""展示层测试：每个入口页与条目页都能生成，并且能被窗口接口序列化。"""

import dataclasses
import json
from pathlib import Path

import pytest

from content.catalog import Catalog
from content.loader import ContentLoader
from foundation.typed_toml import TypedTomlReader
from gui.bridge import Bridge
from gui.presenter import Presenter
from schemas.config import UiConfig
from tests.fixtures import DATA

UI = Path(__file__).resolve().parents[1] / "configs" / "ui.toml"


@pytest.fixture
def presenter() -> Presenter:
    config = TypedTomlReader().load_file(UI, UiConfig)
    return Presenter.load(config, ContentLoader(DATA))


def test_home_lists_every_entrance(presenter: Presenter) -> None:
    home = presenter.home()
    keys = [item["key"] for item in home["entrances"]]  # type: ignore[index]
    assert keys == [
        "pathways",
        "people",
        "factions",
        "map",
        "history",
        "things",
        "terms",
    ]


def test_every_section_and_entry_renders(presenter: Presenter) -> None:
    for item in presenter.home()["entrances"]:  # type: ignore[union-attr]
        json.dumps(presenter.section(item["key"]))  # type: ignore[index]
    for entry in presenter._catalog.entries():
        ref = {
            "kind": entry.ref.kind.value,
            "name": entry.ref.name,
            "seq": entry.ref.sequence,
        }
        page = presenter.entry(ref)
        json.dumps(page)
        assert page["title"]


def test_sequence_opens_pathway_page(presenter: Presenter) -> None:
    page = presenter.entry({"kind": "序列", "name": "愚者途径", "seq": 9})
    assert page["kind"] == "途径"
    assert page["anchor"] == 9
    text = json.dumps(page, ensure_ascii=False)
    assert "克莱恩·莫雷蒂" in text
    assert "拉瓦章鱼" in text


def test_person_page_shows_reverse_relations(presenter: Presenter) -> None:
    page = presenter.entry({"kind": "人物", "name": "邓恩·史密斯", "seq": -1})
    text = json.dumps(page, ensure_ascii=False)
    assert "克莱恩·莫雷蒂记为" in text


def test_group_without_sefirah_shows_no_sefirah_row(presenter: Presenter) -> None:
    library = presenter._catalog.library
    bare = dataclasses.replace(library.groups[0], name="无源质组", sefirah="")
    widened = dataclasses.replace(library, groups=(*library.groups, bare))
    config = TypedTomlReader().load_file(UI, UiConfig)
    page = Presenter(Catalog(widened), config).entry(
        {"kind": "途径组", "name": "无源质组", "seq": -1}
    )
    labels = [
        row["label"]
        for block in page["blocks"]  # type: ignore[union-attr]
        if block["type"] == "facts"
        for row in block["rows"]
    ]
    assert "源质" not in labels
    section = Presenter(Catalog(widened), config).section("pathways")
    groups = {item["title"]: item for item in section["groups"]}  # type: ignore[union-attr]
    assert groups["无源质组"]["sefirah"] == []
    assert groups["源堡组"]["sefirah"]


def test_search_ranks_exact_names_first(presenter: Presenter) -> None:
    items = presenter.search("占卜家")["items"]
    assert items[0]["title"] == "愚者途径·序列9 占卜家"  # type: ignore[index]
    assert presenter.search("  ")["items"] == []


def test_bridge_wraps_errors(presenter: Presenter) -> None:
    bridge = Bridge(presenter)
    assert "error" in bridge.entry({"kind": "人物", "name": "无此人", "seq": -1})  # type: ignore[operator]
    assert "error" in bridge.section("nowhere")  # type: ignore[operator]
