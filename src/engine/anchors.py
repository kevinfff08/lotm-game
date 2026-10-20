"""锚强度：由真实锚群的有效人数换算（设计第七篇）。"""

from schemas.character import CharacterState
from schemas.config import GameConfig

PERCENT = 100


class AnchorCalculator:
    """计算有效锚强度。"""

    def __init__(self, config: GameConfig) -> None:
        self._cfg = config.anchors

    def strength(self, character: CharacterState) -> int:
        """有效锚强度，零至一百。"""
        cfg = self._cfg
        people = sum(
            group.people * group.stability // PERCENT for group in character.anchors
        )
        value = 0
        for step, strength in zip(cfg.people_steps, cfg.strengths, strict=True):
            if people >= step:
                value = strength
        regions = {group.region for group in character.anchors if group.people > 0}
        if value and len(regions) >= cfg.regions_bonus_count:
            value += cfg.regions_bonus
        return min(value, PERCENT)

    def decay(self, character: CharacterState) -> None:
        """锚群稳定度的周期性自然衰减。"""
        for group in character.anchors:
            group.stability = max(group.stability - 1, 0)

    @property
    def decay_days(self) -> int:
        """自然衰减的周期天数。"""
        return self._cfg.stability_decay_days
