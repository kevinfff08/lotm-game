"""内容库与校验器的测试：坏数据必须被发现，好数据必须通过。"""

from dataclasses import replace

import pytest

from content.library import ContentError, ContentLibrary
from content.validation import ContentValidator
from schemas.behavior import BehaviorFact
from schemas.conditions import Condition
from schemas.content import ContentBundle
from schemas.effects import Effect
from schemas.events import Check, Choice, Event, EventCategory, Outcome
from schemas.pathways import Aspect
from schemas.stats import Attribute
from tests.fixtures import minimal_content


def _problems(bundle: ContentBundle) -> list[str]:
    library = ContentLibrary([bundle])
    return ContentValidator(strict=True).problems(library)


def _extra_event(**changes: object) -> Event:
    base = Event(
        id="extra",
        title="额外",
        text="正文",
        category=EventCategory.DAILY,
        choices=(Choice(text="选", success=Outcome(text="果")),),
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def test_minimal_content_is_valid() -> None:
    assert _problems(minimal_content.build()) == []


def test_duplicate_id_is_rejected() -> None:
    bundle = minimal_content.build()
    doubled = replace(bundle, materials=bundle.materials * 2)
    with pytest.raises(ContentError, match="材料编号重复"):
        ContentLibrary([doubled])


def test_unknown_tag_in_fact_is_reported() -> None:
    bundle = minimal_content.build()
    choice = Choice(
        text="选",
        facts=(BehaviorFact(tags=("飞翔",), cluster="x"),),
        success=Outcome(text="果"),
    )
    bad = replace(bundle, events=(*bundle.events, _extra_event(choices=(choice,))))
    assert any("词表外的行为标签「飞翔」" in p for p in _problems(bad))


def test_missing_references_are_reported() -> None:
    bundle = minimal_content.build()
    effect = Effect(add_items={"不存在的物品": 1}, travel_to="nowhere")
    choice = Choice(
        text="选", success=Outcome(text="果", effects=(effect,), next_event="ghost")
    )
    bad = replace(bundle, events=(*bundle.events, _extra_event(choices=(choice,))))
    problems = _problems(bad)
    assert any("不存在的物品" in p for p in problems)
    assert any("nowhere" in p for p in problems)
    assert any("ghost" in p for p in problems)


def test_unreachable_flag_is_reported() -> None:
    bundle = minimal_content.build()
    event = _extra_event(condition=Condition(flags_all=("从未设置",)))
    bad = replace(bundle, events=(*bundle.events, event))
    assert any("标记「从未设置」没有任何内容能设置" in p for p in _problems(bad))


def test_sequence_order_and_scale_are_checked() -> None:
    bundle = minimal_content.build()
    pathway = bundle.pathways[0]
    shuffled = replace(pathway, sequences=pathway.sequences[::-1])
    assert any(
        "九到零排列" in p for p in _problems(replace(bundle, pathways=(shuffled,)))
    )
    seq9 = replace(pathway.sequences[0], practices=pathway.sequences[0].practices[:2])
    short = replace(pathway, sequences=(seq9, *pathway.sequences[1:]))
    assert any("个实践情境" in p for p in _problems(replace(bundle, pathways=(short,))))


def test_unknown_aspects_must_be_left_empty() -> None:
    bundle = minimal_content.build()
    pathway = bundle.pathways[0]
    seq9 = replace(pathway.sequences[0], unknown=(Aspect.ABILITIES, Aspect.FORMULA))
    patched = replace(pathway, sequences=(seq9, *pathway.sequences[1:]))
    problems = _problems(replace(bundle, pathways=(patched,)))
    assert any("能力原著未载，却写了能力条目" in p for p in problems)
    assert any("recorded = false" in p for p in problems)
    seq9_clean = replace(seq9, abilities=())
    formulas = tuple(
        replace(f, recorded=False) if f.id == "f9" else f for f in bundle.formulas
    )
    clean = replace(pathway, sequences=(seq9_clean, *pathway.sequences[1:]))
    assert _problems(replace(bundle, pathways=(clean,), formulas=formulas)) == []


def test_check_ability_bonus_keys_are_permissions() -> None:
    bundle = minimal_content.build()
    check = Check(
        main=Attribute.LEARNING, difficulty=40, ability_bonus={"无此许可": 10}
    )
    choice = Choice(text="选", success=Outcome(text="果"), check=check)
    event = _extra_event(choices=(choice,))
    problems = _problems(replace(bundle, events=(*bundle.events, event)))
    assert any("能力加成「无此许可」不是任何能力的许可" in p for p in problems)
