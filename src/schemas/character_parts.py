"""角色状态的组成部分：特性份额、守则认识、魔药、势力、关系、借款、锚群、项目进度。"""

import enum
from dataclasses import dataclass, field

BOON_ACTIVE = "生效"
BOON_REVOKED = "已收回"


class RuleStage(enum.StrEnum):
    """守则认识阶段。"""

    UNKNOWN = "未知"
    GUESS = "猜想"
    VERIFIED = "已验证"


class FormulaStage(enum.StrEnum):
    """配方认知阶段。"""

    HEARD = "已知"
    PARTIAL = "残缺"
    UNVERIFIED = "完整未鉴定"
    VERIFIED = "已验证"
    FALSIFIED = "已证伪"


@dataclass(slots=True)
class BoonContract:
    """从一个外神恩赐体系（或受箓传承）得到的恩赐。

    adaptation 为当前层运用熟练度；skipped 表示越级接受；
    序列零的短暂授予在 expires_day 回落到 previous_level（为空则恩赐结束）。
    """

    level: int
    adaptation: int = 0
    status: str = BOON_ACTIVE
    marks_given: int = 0
    skipped: bool = False
    expires_day: int = 0
    previous_level: int | None = None


@dataclass(slots=True)
class Absorbed:
    """体内一份已吸收的特性及其消化进度（零至一万）。"""

    pathway: str
    sequence: int
    progress: int = 0
    extra: bool = False
    acquired_day: int = 0


@dataclass(slots=True)
class RuleKnowledge:
    """对一条守则的认识。"""

    stage: RuleStage = RuleStage.UNKNOWN
    clusters: list[str] = field(default_factory=list)
    reviewed: bool = False
    conflicts: int = 0


@dataclass(slots=True)
class Potion:
    """一瓶已调配的魔药：真实组成可能与配方声称不同。"""

    formula: str
    pathway: str
    sequence: int
    brewed_day: int
    missing_auxiliary: int = 0
    pollution: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class Membership:
    """与一个势力的关系与成员身份。"""

    trust: int = 0
    available: int = 0
    total: int = 0
    rank: int = 0
    member: bool = False
    hostile: bool = False


@dataclass(slots=True)
class Relation:
    """与一名人物的关系。"""

    closeness: int = 0
    trust: int = 20
    suspicion: int = 0
    last_contact_day: int = 0
    important: bool = False


@dataclass(slots=True)
class Loan:
    """唯一一笔借款。"""

    creditor: str
    principal: int
    due_day: int


@dataclass(slots=True)
class AnchorGroup:
    """一个锚群。"""

    region: str
    people: int
    stability: int


@dataclass(slots=True)
class ProjectProgress:
    """一个已发现项目的进度。"""

    status: str
    stage: int = 0
    days: int = 0
    attempts: int = 0
