"""项目与阶段的数据形状（设计第十五篇）。"""

import enum
from dataclasses import dataclass, field

from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.events import Check, Cost


class StageRisk(enum.StrEnum):
    """阶段末尾需要用专属风险公式裁决的类型（不再另掷检定）。"""

    GRANT = "恩赐授予"
    SEFIRAH = "源质融合"
    INHERIT = "实体承接"
    UNIQUENESS = "唯一性容纳"


class ProjectCategory(enum.StrEnum):
    """项目类别。"""

    MATERIAL = "材料搜寻"
    RITUAL = "晋升仪式"
    ANCHOR = "锚群建立"
    THRONE = "神位争夺"
    TRAINING = "职业进修"
    SLUMBER = "长眠"
    CLOSURE = "人生收束"
    STORY = "事件链"
    SEFIRAH = "源质争夺"
    OLD_ONE = "旧日晋升"
    PILLAR = "支柱"
    BOON = "恩赐终局"
    BRIDGE = "实体桥接"
    TALISMAN = "受箓"
    REALM = "隐秘界域"


@dataclass(frozen=True, slots=True)
class Stage:
    """项目的一个阶段。

    detached 表示本阶段角色脱离现实（长眠、封存、与现实隔绝）：进行期间个人
    食宿、疲劳、每日压力、衰老与寿命暂停，世界时间照常推进（设计第十五篇）。
    """

    name: str
    days: int
    text: str = ""
    start: Condition = field(default_factory=Condition)
    upfront: Cost = field(default_factory=Cost)
    daily: Cost = field(default_factory=Cost)
    final: Cost = field(default_factory=Cost)
    event: str | None = None
    check: Check | None = None
    completion: tuple[Effect, ...] = ()
    failure: tuple[Effect, ...] = ()
    credential: str | None = None
    credential_days: int = 0
    uninterruptible: bool = False
    risk: StageRisk | None = None
    risk_target: str | None = None
    detached: bool = False


@dataclass(frozen=True, slots=True)
class ProjectTemplate:
    """一个项目条目。"""

    id: str
    name: str
    category: ProjectCategory
    description: str
    stages: tuple[Stage, ...]
    entry: Condition = field(default_factory=Condition)
    success: tuple[Effect, ...] = ()
    failure: tuple[Effect, ...] = ()
    abandonable: bool = True
    repeatable: bool = False
    pathway: str | None = None
