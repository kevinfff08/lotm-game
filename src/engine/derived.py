"""派生数值：灵性上限、阶数、有效属性与失控阶段（设计第二、五篇）。"""

from engine.abilities import AbilityRegistry
from schemas.character import CharacterState
from schemas.config import GameConfig
from schemas.stats import Attribute

SPIRIT_MAX_KEY = "灵性上限"
LIFE_MAX_KEY = "生命上限"
CONCEALMENT_KEY = "隐匿"
TIER_TOP = 10


class DerivedStats:
    """由基础状态与能力计算的派生量。"""

    def __init__(self, config: GameConfig, abilities: AbilityRegistry) -> None:
        self._config = config
        self._abilities = abilities

    def tier(self, character: CharacterState) -> int:
        """阶数：凡人零，非凡者为十减序列数。"""
        if character.sequence is None:
            return 0
        return TIER_TOP - character.sequence

    def attribute(self, character: CharacterState, attribute: Attribute) -> int:
        """有效属性：基础值加能力修正，限制在属性范围内。"""
        start = self._config.start
        value = character.attributes[attribute] + self._abilities.derived(
            character, attribute.value
        )
        return min(max(value, start.attribute_min), start.attribute_max)

    def spirit_max(self, character: CharacterState) -> int:
        """灵性上限＝基数＋二倍有效意志＋十倍阶数＋能力加值，有总上限。"""
        rec = self._config.recovery
        value = (
            rec.spirit_base
            + rec.spirit_per_will * self.attribute(character, Attribute.WILL)
            + rec.spirit_per_tier * self.tier(character)
            + self._abilities.derived(character, SPIRIT_MAX_KEY)
        )
        return min(value, rec.spirit_cap)

    def life_max(self, character: CharacterState) -> int:
        """生命上限：记录值加能力加值，有总上限。"""
        value = character.life_max + self._abilities.derived(character, LIFE_MAX_KEY)
        return min(max(value, 1), self._config.survival.life_max_cap)

    def control_stage(self, character: CharacterState) -> int:
        """失控阶段序号：零为稳定，阈值数组长度为完全失控。"""
        return sum(
            1
            for threshold in self._config.control.stage_thresholds
            if character.load >= threshold
        )

    def control_stage_name(self, character: CharacterState) -> str:
        """失控阶段名称。"""
        return self._config.control.stage_names[self.control_stage(character)]

    def mental_penalty(self, character: CharacterState) -> int:
        """失控阶段对精神类检定的修正。"""
        penalties = self._config.control.stage_penalties
        stage = min(self.control_stage(character), len(penalties) - 1)
        return penalties[stage]

    def fatigue_penalty(self, character: CharacterState) -> int:
        """疲劳对非精神类检定的修正。"""
        rec = self._config.recovery
        if character.fatigue >= rec.fatigue_major_threshold:
            return rec.fatigue_major_penalty
        if character.fatigue >= rec.fatigue_minor_threshold:
            return rec.fatigue_minor_penalty
        return 0

    def digestion_text(self, progress: int) -> str:
        """消化进度的描述文字。"""
        dig = self._config.digestion
        index = sum(
            1 for threshold in dig.description_thresholds if progress >= threshold
        )
        return dig.descriptions[index]
