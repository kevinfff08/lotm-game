"""终局裁决：按设计第十篇的顺序把一局人生归入唯一的主结局。"""

from content.library import ContentLibrary
from engine.calendar import Calendar
from schemas.endings import Ending, EndingCategory
from schemas.world_state import RunState

CAUSE_CATEGORIES = {
    "寿终": None,
    "晋升陨落": EndingCategory.ADVANCEMENT_DEATH,
    "晋升失控": EndingCategory.LOST_CONTROL,
    "彻底失控": EndingCategory.LOST_CONTROL,
    "融合失控": EndingCategory.LOST_CONTROL,
    "伤病": EndingCategory.ACCIDENT,
    "饥困": EndingCategory.ACCIDENT,
}


class EndingJudge:
    """决定主结局。"""

    def __init__(self, content: ContentLibrary, calendar: Calendar) -> None:
        self._content = content
        self._calendar = calendar

    def category(self, run: RunState) -> EndingCategory:
        """主结局分类。"""
        if run.ending is not None:
            return self._content.endings[run.ending].category
        cause = run.death_cause
        if cause == "寿终":
            if run.character.sequence is None:
                return EndingCategory.MORTAL_OLD_AGE
            return EndingCategory.BEYONDER_OLD_AGE
        mapped = CAUSE_CATEGORIES.get(cause or "")
        return mapped if mapped is not None else EndingCategory.KILLED

    def ending(self, run: RunState) -> Ending:
        """选出该分类下优先级最高的结局条目，并登记到本局。"""
        if run.ending is not None:
            return self._content.endings[run.ending]
        category = self.category(run)
        candidates = [
            e for e in self._content.endings.values() if e.category is category
        ]
        if not candidates:
            raise KeyError(f"内容中缺少结局分类：{category.value}")
        chosen = max(candidates, key=lambda e: (e.priority, e.id))
        run.ending = chosen.id
        return chosen

    def epitaph(self, run: RunState) -> str:
        """结算页的一句人生摘要。"""
        character = run.character
        age = self._calendar.full_years(character.birth_day, run.world.day)
        year = self._calendar.year(run.world.day)
        if character.pathway is None or character.sequence is None:
            peak = "凡人"
        else:
            peak = self._content.sequence(character.pathway, character.sequence).name
        return f"{character.name}，享年{age}岁，卒于{year}年。最高位格：{peak}。"
