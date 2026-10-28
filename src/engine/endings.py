"""终局裁决：按设计第十篇的顺序把一局人生归入唯一的主结局。"""

from content.library import ContentLibrary
from engine.calendar import Calendar
from schemas.character import CharacterState
from schemas.character_parts import FormulaStage
from schemas.config import GameConfig
from schemas.endings import Ending, EndingCategory
from schemas.world_state import RunState

WORK_DAYS_KEY = "累计工作日"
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

    def __init__(
        self, content: ContentLibrary, calendar: Calendar, config: GameConfig
    ) -> None:
        self._content = content
        self._calendar = calendar
        self._world = config.world

    def category(self, run: RunState) -> EndingCategory:
        """主结局分类。"""
        if run.ending is not None:
            return self._content.endings[run.ending].category
        cause = run.death_cause
        if cause == "寿终":
            return EndingCategory.BEYONDER_OLD_AGE
        mapped = CAUSE_CATEGORIES.get(cause or "")
        return mapped if mapped is not None else EndingCategory.KILLED

    def ending(self, run: RunState) -> Ending:
        """选出该分类下优先级最高的结局条目，并登记到本局。"""
        if run.ending is not None:
            chosen = self._content.endings[run.ending]
            self._grant_legacy(run, chosen)
            return chosen
        category = self.category(run)
        candidates = [
            e for e in self._content.endings.values() if e.category is category
        ]
        if not candidates:
            raise KeyError(f"内容中缺少结局分类：{category.value}")
        chosen = max(candidates, key=lambda e: (e.priority, e.id))
        run.ending = chosen.id
        self._grant_legacy(run, chosen)
        return chosen

    def _grant_legacy(self, run: RunState, ending: Ending) -> None:
        """按第十篇的跨局条件登记本局取得的传承资格标记。"""
        world = self._world
        character = run.character
        if character.training.get(WORK_DAYS_KEY, 0) >= world.legacy_work_days:
            character.flags.add(world.legacy_work_flag)
        if character.cash >= world.legacy_estate_cash:
            character.flags.add(world.legacy_estate_flag)
        if ending.category.value in world.legacy_rest_categories:
            character.flags.add(world.legacy_rest_flag)
        for formula, flag in world.legacy_formula_flags.items():
            if character.formulas.get(formula) is FormulaStage.VERIFIED:
                character.flags.add(flag)
        for faction, flag in world.legacy_faction_flags.items():
            membership = character.factions.get(faction)
            if membership is not None and membership.member:
                character.flags.add(flag)

    def epitaph(self, run: RunState) -> str:
        """结算页的一句人生摘要。"""
        character = run.character
        age = self._calendar.full_years(character.birth_day, run.world.day)
        year = self._calendar.year(run.world.day)
        return (
            f"{character.name}，享年{age}岁，卒于{year}年。"
            f"最高位格：{self.peak(character)}。"
        )

    def peak(self, character: CharacterState) -> str:
        """当前最高的力量名称：实体序列优先，否则为层级最高的恩赐。"""
        if character.pathway is not None and character.sequence is not None:
            return self._content.sequence(character.pathway, character.sequence).name
        if character.boons:
            pathway, contract = min(
                character.boons.items(), key=lambda item: item[1].level
            )
            return self._content.sequence(pathway, contract.level).name
        return "失去力量"
