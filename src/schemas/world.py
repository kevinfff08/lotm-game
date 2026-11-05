"""世界一侧的条目：势力、地点与地图。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FactionRelation:
    """与另一个势力的关系，如敌对、同盟、隶属、前身。"""

    faction: str
    relation: str


@dataclass(frozen=True, slots=True)
class Faction:
    """势力：教会、隐秘组织、家族、国家等。"""

    name: str
    kind: str
    summary: str
    other_names: tuple[str, ...] = ()
    deity: str = ""
    pathways: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    relations: tuple[FactionRelation, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MapPin:
    """地点在某张地图上的位置；x、y 为占图片宽高的比例，左上角为原点。"""

    map: str
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class Location:
    """地点；parent 为上级地点，非地理的界域没有地图位置。"""

    name: str
    kind: str
    summary: str
    other_names: tuple[str, ...] = ()
    parent: str = ""
    pins: tuple[MapPin, ...] = ()
    text: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class WorldMap:
    """一张地图；image 为 web/assets/maps 下的文件名，credit 写明作者与出处。"""

    name: str
    image: str
    width: int
    height: int
    credit: str
    summary: str = ""
