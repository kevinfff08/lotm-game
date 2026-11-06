"""内容读取、名称解析、链接与校验的测试：引用错了必须报出来，不能静默显示成别的条目。"""

import dataclasses

import pytest

from content.catalog import Catalog
from content.loader import ContentLoader
from content.relations import Relations
from content.validation import ContentChecker
from schemas.library import EntryRef, Kind, Library
from schemas.people import Advancement
from tests.fixtures import DATA, WEB


@pytest.fixture
def library() -> Library:
    return ContentLoader(DATA).load()


@pytest.fixture
def catalog(library: Library) -> Catalog:
    return Catalog(library)


def test_loader_reads_every_folder(library: Library) -> None:
    assert [p.name for p in library.pathways] == ["门途径", "愚者途径"]
    assert len(library.people) == 2
    assert library.maps[0].image == "world.png"
    assert library.deities[0].boons[0].name == "恩赐甲"


def test_resolve_prefers_canonical_names(catalog: Catalog) -> None:
    person = EntryRef(Kind.PERSON, "克莱恩·莫雷蒂")
    assert catalog.resolve("克莱恩·莫雷蒂") == person
    assert catalog.resolve("夏洛克·莫里亚蒂") == person
    assert catalog.resolve("占卜家") == EntryRef(Kind.SEQUENCE, "愚者途径", 9)
    assert catalog.resolve("愚者途径/序列0") == EntryRef(Kind.SEQUENCE, "愚者途径", 0)
    assert catalog.resolve("门途径/门") == EntryRef(Kind.SEQUENCE, "门途径", 0)
    assert catalog.resolve("不存在") is None
    # 别名与序列名相同时，取非序列的条目
    assert catalog.resolve("小丑") == person
    assert catalog.resolve("愚者途径/小丑") == EntryRef(Kind.SEQUENCE, "愚者途径", 8)


def test_segments_split_links(catalog: Catalog) -> None:
    parts = catalog.segments("看见[[灵界]]与[[占卜家|那份魔药]]。")
    assert [part.text for part in parts] == ["看见", "灵界", "与", "那份魔药", "。"]
    assert parts[1].target == EntryRef(Kind.LOCATION, "灵界")
    assert parts[3].target == EntryRef(Kind.SEQUENCE, "愚者途径", 9)


def test_mentions_come_from_links(catalog: Catalog) -> None:
    seer = EntryRef(Kind.SEQUENCE, "愚者途径", 9)
    assert EntryRef(Kind.PERSON, "克莱恩·莫雷蒂") in catalog.mentions(seer)
    assert EntryRef(Kind.TERM, "非凡特性") in catalog.mentions(seer)


def test_relations_index_both_sides(catalog: Catalog) -> None:
    relations = Relations(catalog)
    seer = EntryRef(Kind.SEQUENCE, "愚者途径", 9)
    assert [person.name for person, _ in relations.holders[seer]] == ["克莱恩·莫雷蒂"]
    assert len(relations.members[EntryRef(Kind.FACTION, "值夜者")]) == 1
    tingen = EntryRef(Kind.LOCATION, "廷根")
    assert [e.name for e in relations.events_of[tingen]] == ["服药"]
    assert [
        c.name for c in relations.children[EntryRef(Kind.LOCATION, "鲁恩王国")]
    ] == ["廷根"]


def test_fixture_passes_validation(catalog: Catalog) -> None:
    assert ContentChecker(catalog, WEB).problems() == []


def test_checker_reports_broken_data(library: Library) -> None:
    person = library.people[0]
    broken_person = dataclasses.replace(
        person,
        summary="见[[不存在的条目]]。Klein",
        advancements=(Advancement(pathway="不存在途径", sequence=11, date="1349-13"),),
        core=True,
        biography=(),
    )
    duplicate = dataclasses.replace(library.people[1], name="值夜者")
    broken = dataclasses.replace(library, people=(broken_person, duplicate))
    problems = "\n".join(ContentChecker(Catalog(broken), WEB).problems())
    for expected in [
        "名称重复：值夜者",
        "找不到途径“不存在途径”",
        "序列 11 超出 0 到 9",
        "日期“1349-13”",
        "核心人物缺少传记",
        "链接[[不存在的条目]]找不到条目",
        "含有英文“Klein”",
    ]:
        assert expected in problems


def test_checker_reports_sequence_order_and_images(library: Library) -> None:
    pathway = library.pathways[0]
    shuffled = dataclasses.replace(
        pathway, sequences=pathway.sequences[::-1], emblem="missing", group=""
    )
    broken = dataclasses.replace(library, pathways=(shuffled, library.pathways[1]))
    problems = "\n".join(ContentChecker(Catalog(broken), WEB).problems())
    assert "序列应依次为 9 到 0" in problems
    assert "缺少徽记图片 missing.png" in problems
    assert "徽记 door.png 没有途径使用" in problems
    assert "没有写途径组" in problems
