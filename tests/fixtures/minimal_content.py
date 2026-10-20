"""构造一套最小但完整、可通过严格校验的内容；事实由构造已知。"""

from dataclasses import replace

from schemas.behavior import (
    ActingRule,
    BehaviorFact,
    BehaviorTag,
    FactResult,
    Rank,
    RuleBranch,
)
from schemas.content import ContentBundle
from schemas.events import Choice, Event, EventCategory, Outcome
from schemas.materials import Channel, ChannelKind, Formula, Material, MaterialRole
from schemas.pathways import Ability, AbilityKind, Pathway, PathwayGroup, Sequence
from schemas.projects import ProjectCategory, ProjectTemplate, Stage
from schemas.world import Job, Location

PATHWAY = "seer"
RANKS = {9: Rank.LOW, 8: Rank.LOW, 7: Rank.MID, 6: Rank.MID, 5: Rank.MID}


def _rank(number: int) -> Rank:
    if number in RANKS:
        return RANKS[number]
    return Rank.GOD if number == 0 else Rank.SAINT if number >= 3 else Rank.ANGEL


def _practice(number: int, index: int) -> Event:
    fact = BehaviorFact(tags=("占卜",), cluster=f"簇{number}-{index}")
    return Event(
        id=f"{PATHWAY}-{number}-p{index}",
        title="情境",
        text="一段情境。",
        category=EventCategory.PRACTICE,
        pathway=PATHWAY,
        sequence=number,
        choices=(Choice(text="占卜", facts=(fact,), success=Outcome(text="结果")),),
    )


def _sequence(number: int) -> Sequence:
    rule = ActingRule(
        id=f"r{number}", meaning="解释预兆", valid=(RuleBranch(all_tags=("占卜",)),)
    )
    guard = replace(
        rule,
        id=f"r{number}b",
        valid=(RuleBranch(all_tags=("占卜",), results=(FactResult.SUCCESS,)),),
        violation=(RuleBranch(all_tags=("欺骗",)),),
    )
    rules = () if number == 0 else (rule, guard)
    practices = (
        () if number == 0 else tuple(f"{PATHWAY}-{number}-p{i}" for i in (1, 2, 3))
    )
    ability = Ability(
        id=f"a{number}",
        name="灵视",
        description="看见灵体",
        kinds=(AbilityKind.CHECK_BONUS,),
    )
    return Sequence(
        number=number,
        name=f"序列{number}",
        rank=_rank(number),
        abilities=(ability,),
        rules=rules,
        practices=practices,
        formula=f"f{number}",
        loss_of_control="化为怪物",
    )


def build() -> ContentBundle:
    """返回最小内容包。"""
    sequences = tuple(_sequence(n) for n in range(9, -1, -1))
    pathway = Pathway(
        id=PATHWAY,
        name="愚者",
        group="mystery",
        color="#C4B5FD",
        glyph="◇",
        theme="雾",
        playstyle="占卜",
        sequences=sequences,
        throne_project="throne",
    )
    formulas = tuple(
        Formula(
            id=f"f{n}",
            pathway=PATHWAY,
            sequence=n,
            main={"main-ingredient": 1},
            auxiliary={},
            channels=(Channel(kind=ChannelKind.BLACK_MARKET, target="tingen"),),
        )
        for n in range(9, -1, -1)
    )
    practices = tuple(_practice(n, i) for n in range(9, 0, -1) for i in (1, 2, 3))
    return ContentBundle(
        tags=(
            BehaviorTag(name="占卜", definition="施行占卜"),
            BehaviorTag(name="欺骗", definition="提供虚假判断"),
        ),
        groups=(
            PathwayGroup(id="mystery", name="诡秘", source="源堡", members=(PATHWAY,)),
        ),
        pathways=(pathway,),
        events=practices,
        materials=(
            Material(
                id="main-ingredient",
                name="主材料",
                role=MaterialRole.MAIN,
                description="材料",
            ),
        ),
        formulas=formulas,
        locations=(
            Location(id="tingen", name="廷根", region="鲁恩", description="小城"),
        ),
        jobs=(Job(id="clerk", name="店员", daily_pay=24),),
        projects=(
            ProjectTemplate(
                id="throne",
                name="神位争夺",
                category=ProjectCategory.THRONE,
                description="争夺神位",
                stages=(Stage(name="线索", days=7),),
            ),
        ),
    )
