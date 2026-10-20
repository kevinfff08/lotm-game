"""内容格式的测试：样例 TOML 必须能被严格解析为数据结构，字段写错必须报错。"""

import pytest

from foundation.typed_toml import TypedTomlError, TypedTomlReader
from schemas.behavior import Position
from schemas.events import Event, EventCategory
from schemas.stats import Attribute, Stat

PRACTICE = """
id = "fool-9-p1"
title = "雨夜的咨询者"
text = "一位妇人攥着丈夫的旧怀表，问他是否还活着。"
category = "实践"
pathway = "fool"
sequence = 9

[[choices]]
text = "以怀表为媒介占卜，只说出你看见的预兆"
check = { main = "意志", sub = "察觉", difficulty = 40 }
facts = [{ tags = ["占卜", "解释预兆"], cluster = "咨询失踪", contexts = ["媒介合格"] }]
[choices.cost]
spirituality = 5
[choices.success]
text = "怀表指向码头。她第一次哭出声。"
effects = [{ stats = { "现金" = 24 } }]
[choices.failure]
text = "灵摆乱转。你只能告诉她：你看不清。"

[[choices]]
text = "直接告诉她：他还活着"
facts = [{ tags = ["欺骗"], cluster = "咨询失踪", position = "主导" }]
[choices.success]
text = "她付了钱，满怀希望地离开。"
effects = [{ stats = { "现金" = 36 } }]
"""


def test_practice_scenario_parses() -> None:
    event = TypedTomlReader().load_text(PRACTICE, Event, "样例")
    assert event.category is EventCategory.PRACTICE
    first = event.choices[0]
    assert first.check is not None and first.check.main is Attribute.WILL
    assert first.facts[0].tags == ("占卜", "解释预兆")
    assert first.cost.spirituality == 5
    assert event.choices[1].facts[0].position is Position.LEADER
    assert event.choices[1].success.effects[0].stats == {Stat.CASH: 36}


def test_misspelled_field_is_rejected() -> None:
    with pytest.raises(TypedTomlError, match="未知字段"):
        TypedTomlReader().load_text(
            PRACTICE.replace("difficulty = 40", "difficuly = 40"), Event, "样例"
        )


def test_unknown_position_is_rejected() -> None:
    with pytest.raises(TypedTomlError, match="Position"):
        TypedTomlReader().load_text(
            PRACTICE.replace('position = "主导"', 'position = "围观"'), Event, "样例"
        )
