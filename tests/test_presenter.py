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
from schemas.people import Affiliation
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


def test_sequence_sections_are_grouped(presenter: Presenter) -> None:
    page = presenter.entry({"kind": "途径", "name": "愚者途径", "seq": -1})
    ladder = next(b for b in page["blocks"] if b["type"] == "sequences")  # type: ignore[union-attr]
    blocks = {item["number"]: item["blocks"] for item in ladder["items"]}
    assert [b["title"] for b in blocks[9]] == [
        "能力",
        "魔药配方",
        "扮演法则",
        "历任持有者",
    ]
    potion = blocks[9][1]
    assert potion["type"] == "group"
    assert [b["title"] for b in potion["blocks"]] == ["主材料", "辅助材料"]
    # 什么都没写的序列：能力、配方、扮演法则各有一个显示“未知”的小节
    assert [(b["type"], b["title"]) for b in blocks[8]] == [
        ("text", "能力"),
        ("text", "魔药配方"),
        ("text", "扮演法则"),
        ("table", "历任持有者"),
    ]


def test_tables_drop_empty_columns_and_mark_unknown_cells(
    presenter: Presenter,
) -> None:
    library = presenter._catalog.library
    klein, dunn = library.people[0], library.people[1]
    people = (
        dataclasses.replace(klein, affiliations=(Affiliation("值夜者", role="队员"),)),
        dataclasses.replace(dunn, affiliations=(Affiliation("值夜者"),)),
    )
    config = TypedTomlReader().load_file(UI, UiConfig)
    changed = Presenter(Catalog(dataclasses.replace(library, people=people)), config)
    page = changed.entry({"kind": "势力", "name": "值夜者", "seq": -1})
    members = next(b for b in page["blocks"] if b.get("title") == "成员")  # type: ignore[union-attr]
    # “时期”整列没写，不显示；邓恩没写身份，显示“未知”
    assert members["columns"] == ["人物", "身份"]
    roles = [row[1][0]["t"] for row in members["rows"]]
    assert sorted(roles) == ["未知", "队员"]


def test_biography_sits_under_one_heading(presenter: Presenter) -> None:
    page = presenter.entry({"kind": "人物", "name": "克莱恩·莫雷蒂", "seq": -1})
    story = next(b for b in page["blocks"] if b.get("title") == "经历")  # type: ignore[union-attr]
    assert story["type"] == "group"
    assert [b["title"] for b in story["blocks"]] == ["廷根"]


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
    assert presenter.search("  ") == {"query": "  ", "total": 0, "items": []}


def test_search_reports_total_beyond_the_limit(presenter: Presenter) -> None:
    config = dataclasses.replace(
        TypedTomlReader().load_file(UI, UiConfig), search_limit=1
    )
    result = Presenter(presenter._catalog, config).search("途径")
    assert len(result["items"]) == 1  # type: ignore[arg-type]
    assert result["total"] > 1  # type: ignore[operator]


def test_bridge_wraps_errors(presenter: Presenter) -> None:
    bridge = Bridge(presenter)
    assert "error" in bridge.entry({"kind": "人物", "name": "无此人", "seq": -1})  # type: ignore[operator]
    assert "error" in bridge.section("nowhere")  # type: ignore[operator]


def test_deity_without_boons_shows_unknown(presenter: Presenter) -> None:
    library = presenter._catalog.library
    bare = dataclasses.replace(library.deities[0], boons=())
    config = TypedTomlReader().load_file(UI, UiConfig)
    changed = Presenter(Catalog(dataclasses.replace(library, deities=(bare,))), config)
    page = changed.entry({"kind": "外神", "name": bare.name, "seq": -1})
    boons = next(b for b in page["blocks"] if b.get("title") == "恩赐")  # type: ignore[union-attr]
    assert boons["paras"] == [[{"t": "未知"}]]
