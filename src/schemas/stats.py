"""角色数值的名称：六项基础属性与可增减的状态量。"""

import enum


class Attribute(enum.StrEnum):
    """六项基础属性。"""

    PHYSIQUE = "体魄"
    AGILITY = "身手"
    LEARNING = "学识"
    PERCEPTION = "察觉"
    CHARISMA = "交涉"
    WILL = "意志"


class Stat(enum.StrEnum):
    """内容条目可以读取或增减的状态量。"""

    CASH = "现金"
    LIFE = "生命"
    SPIRITUALITY = "灵性"
    FATIGUE = "疲劳"
    LOAD = "失控负荷"
    HUMANITY = "人性"
    INDULGENCE = "沉溺"
    LIFE_MAX = "生命上限"


class RegionKey(enum.StrEnum):
    """地区状态的四项指标。"""

    ORDER = "秩序"
    SUPPLY = "供应"
    POLLUTION = "污染"
    WAR = "战争"
