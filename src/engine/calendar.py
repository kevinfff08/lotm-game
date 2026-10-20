"""游戏日历：世界日序号与公历日期互换，计算年龄。"""

import datetime


class Calendar:
    """以公历序数作为世界日序号的日历。"""

    def __init__(self, start_date: str) -> None:
        self._start = datetime.date.fromisoformat(start_date).toordinal()

    @property
    def start_day(self) -> int:
        """开局日的日序号。"""
        return self._start

    def day_of(self, iso: str) -> int:
        """ISO 日期文本转日序号。"""
        return datetime.date.fromisoformat(iso).toordinal()

    def text(self, day: int) -> str:
        """日序号转中文日期，例如"1349年6月1日"。"""
        date = datetime.date.fromordinal(day)
        return f"{date.year}年{date.month}月{date.day}日"

    def year(self, day: int) -> int:
        """日序号所在年份。"""
        return datetime.date.fromordinal(day).year

    def full_years(self, earlier: int, later: int) -> int:
        """两个日序号之间经过的整年数。"""
        start = datetime.date.fromordinal(earlier)
        end = datetime.date.fromordinal(later)
        years = end.year - start.year
        if (end.month, end.day) < (start.month, start.day):
            years -= 1
        return max(years, 0)

    def add_years(self, day: int, years: int) -> int:
        """日序号加若干年（二月二十九日落到二月二十八日）。"""
        date = datetime.date.fromordinal(day)
        try:
            moved = date.replace(year=date.year + years)
        except ValueError:
            moved = date.replace(year=date.year + years, day=date.day - 1)
        return moved.toordinal()
