"""具名人物随时间的原著状态（设计第十一篇两个快照与时间线）。"""

from dataclasses import replace

from engine.calendar import Calendar
from schemas.factions import Npc


def npc_at(npc: Npc, day: int, calendar: Calendar) -> Npc:
    """人物在某日的状态：依次叠加已经开始的时期。"""
    current = npc
    for era in npc.eras:
        if calendar.day_of(era.date_from) > day:
            break
        current = replace(
            current,
            location=era.location or current.location,
            description=era.description or current.description,
            pathway=era.pathway or current.pathway,
            sequence=era.sequence if era.sequence is not None else current.sequence,
            faction=era.faction or current.faction,
            absent=era.absent,
        )
    return current
