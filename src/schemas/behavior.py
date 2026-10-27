"""行为事实与扮演守则的数据形状（设计第四、十三篇）。"""

import enum
from dataclasses import dataclass, field


class Position(enum.StrEnum):
    """行动者在行为中的位置。"""

    OBSERVER = "旁观"
    PARTICIPANT = "参与"
    LEADER = "主导"


class FactResult(enum.StrEnum):
    """行为事实的结果。"""

    PENDING = "未定"
    SUCCESS = "成功"
    FAILURE = "失败"
    NEUTRAL = "中性"


class Scale(enum.StrEnum):
    """行为影响的规模。"""

    PERSONAL = "个人"
    GROUP = "小群体"
    REGION = "地区"
    CROSS_REGION = "跨地区"


class Intensity(enum.StrEnum):
    """实践强度档：一般、复杂、人生突破。"""

    NORMAL = "一般"
    COMPLEX = "复杂"
    BREAKTHROUGH = "突破"


class Rank(enum.StrEnum):
    """位格层级。"""

    MORTAL = "凡人"
    LOW = "低序列"
    MID = "中序列"
    SAINT = "圣者"
    ANGEL = "天使"
    GOD = "真神"
    OLD_ONE = "旧日"
    PILLAR = "支柱"


@dataclass(frozen=True, slots=True)
class BehaviorTag:
    """共享行为词表中的一个标签。"""

    name: str
    definition: str


@dataclass(frozen=True, slots=True)
class BehaviorFact:
    """选项或结果声明的一份行为事实；结果字段在结算时确定。"""

    tags: tuple[str, ...]
    cluster: str
    position: Position = Position.PARTICIPANT
    scale: Scale = Scale.PERSONAL
    intensity: Intensity = Intensity.NORMAL
    contexts: tuple[str, ...] = ()
    target_rank: Rank | None = None


@dataclass(frozen=True, slots=True)
class RuleBranch:
    """守则的一个匹配分支；分支内全部限制都满足才命中。"""

    all_tags: tuple[str, ...] = ()
    any_tags: tuple[str, ...] = ()
    no_tags: tuple[str, ...] = ()
    positions: tuple[Position, ...] = ()
    results: tuple[FactResult, ...] = ()
    contexts: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ActingRule:
    """一条隐藏的扮演守则。"""

    id: str
    meaning: str
    valid: tuple[RuleBranch, ...]
    violation: tuple[RuleBranch, ...] = ()
    hint: str = ""
    guess_options: tuple[str, ...] = field(default_factory=tuple)
