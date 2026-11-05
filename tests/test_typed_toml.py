"""带类型 TOML 读取器的测试：任何数据不符都必须报错，不能静默放过。"""

import enum
from dataclasses import dataclass, field
from typing import Literal

import pytest

from foundation.typed_toml import TypedTomlError, TypedTomlReader


class Tier(enum.StrEnum):
    LOW = "low"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class Inner:
    name: str
    weight: float


@dataclass(frozen=True, slots=True)
class Outer:
    count: int
    flag: bool
    tier: Tier
    inners: tuple[Inner, ...]
    table: dict[str, int]
    note: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)


GOOD = """
count = 3
flag = true
tier = "high"
table = { a = 1, b = 2 }
[[inners]]
name = "x"
weight = 2
"""


def _load(text: str) -> Outer:
    return TypedTomlReader().load_text(text, Outer, "测试")


def test_good_document_converts_with_types() -> None:
    outer = _load(GOOD)
    assert outer.count == 3
    assert outer.tier is Tier.HIGH
    assert outer.inners == (Inner("x", 2.0),)
    assert isinstance(outer.inners[0].weight, float)
    assert outer.table == {"a": 1, "b": 2}
    assert outer.note is None
    assert outer.tags == ()


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        (GOOD.replace("count = 3\n", ""), "缺少字段 count"),
        (GOOD + "extra = 1\n", "未知字段"),
        (GOOD.replace("flag = true", "flag = 1"), "需要布尔值"),
        (GOOD.replace("count = 3", "count = true"), "需要整数"),
        (GOOD.replace('tier = "high"', 'tier = "mid"'), "不是 Tier 的成员"),
        (GOOD.replace("weight = 2", 'weight = "2"'), "需要数值"),
        (GOOD.replace("count = 3", "count = "), "TOML 语法错误"),
    ],
)
def test_bad_documents_are_rejected(text: str, fragment: str) -> None:
    with pytest.raises(TypedTomlError, match=fragment):
        _load(text)


def test_error_reports_location() -> None:
    with pytest.raises(TypedTomlError, match=r"inners\[0\]\.weight"):
        _load(GOOD.replace("weight = 2", 'weight = "heavy"'))


type Size = Literal["大", "小"]


@dataclass(frozen=True, slots=True)
class Aliased:
    size: Size


def test_type_alias_is_unwrapped() -> None:
    reader = TypedTomlReader()
    assert reader.load_text('size = "大"', Aliased, "t").size == "大"
    with pytest.raises(TypedTomlError):
        reader.load_text('size = "中"', Aliased, "t")
