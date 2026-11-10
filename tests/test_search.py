"""搜索测试：名称、别名、化名、简介、正文各档的先后，以及正文命中时摘出的文字。"""

import pytest

from content.catalog import Catalog
from content.loader import ContentLoader
from content.search import SearchIndex
from schemas.library import EntryRef, Kind
from tests.fixtures import DATA

KLEIN = EntryRef(Kind.PERSON, "克莱恩·莫雷蒂")


@pytest.fixture
def catalog() -> Catalog:
    return Catalog(ContentLoader(DATA).load())


def test_exact_names_and_aliases_come_first(catalog: Catalog) -> None:
    hits = SearchIndex(catalog, 10).find("值夜者")
    assert hits[0].ref == EntryRef(Kind.FACTION, "值夜者")
    assert hits[0].excerpt == ""
    assert SearchIndex(catalog, 10).find(" 夏洛克·莫里亚蒂 ")[0].ref == KLEIN


def test_identities_are_searchable(catalog: Catalog) -> None:
    # “格尔曼·斯帕罗”只写在身份与化名里，没有写进别名
    assert [hit.ref for hit in SearchIndex(catalog, 10).find("格尔曼")] == [KLEIN]


def test_summary_is_matched_as_the_reader_sees_it(catalog: Catalog) -> None:
    # 简介原文是“服下[[占卜家]]魔药的人。”，链接记号不应挡住跨链接的搜索词
    assert KLEIN in [hit.ref for hit in SearchIndex(catalog, 10).find("占卜家魔药")]


def test_body_hits_come_last_with_an_excerpt(catalog: Catalog) -> None:
    hits = SearchIndex(catalog, 10).find("值夜者")
    body = [hit for hit in hits if hit.excerpt]
    assert body and hits[-len(body) :] == tuple(body)
    klein = next(hit for hit in hits if hit.ref == KLEIN)
    assert klein.excerpt == "加入值夜者。"
    assert SearchIndex(catalog, 1).find("值夜")[-1].excerpt == "……入值夜者……"


def test_blank_and_unknown_words_find_nothing(catalog: Catalog) -> None:
    index = SearchIndex(catalog, 10)
    assert index.find("   ") == ()
    assert index.find("查无此词") == ()
