"""能力登记：角色实际吸收的特性决定其拥有的能力与派生修正。"""

from content.library import ContentLibrary
from schemas.behavior import Rank
from schemas.character import CharacterState
from schemas.pathways import Ability


class AbilityRegistry:
    """查询角色拥有的能力、许可、检定修正、派生加值与保护值。"""

    def __init__(self, content: ContentLibrary) -> None:
        self._content = content

    def owned(self, character: CharacterState) -> list[Ability]:
        """按实际吸收的特性列出能力；同一能力只计一次。"""
        seen: dict[str, Ability] = {}
        for portion in character.absorbed:
            pathway = self._content.pathways.get(portion.pathway)
            if pathway is None:
                continue
            for ability in pathway.sequence(portion.sequence).abilities:
                seen.setdefault(ability.id, ability)
        return list(seen.values())

    def permissions(self, character: CharacterState) -> set[str]:
        """角色拥有的全部能力许可标签。"""
        return {tag for ability in self.owned(character) for tag in ability.permissions}

    def check_bonus(self, character: CharacterState, keys: set[str]) -> int:
        """对给定行为标签或属性名的检定修正总和（未截断）。"""
        return sum(
            value
            for ability in self.owned(character)
            for key, value in ability.check_bonus.items()
            if key in keys
        )

    def derived(self, character: CharacterState, quantity: str) -> int:
        """某派生量的能力加值总和；同一能力只计一次。"""
        return sum(
            ability.derived.get(quantity, 0) for ability in self.owned(character)
        )

    def protection(self, character: CharacterState) -> int:
        """能力提供的最高晋升保护值（同类取最高）。"""
        return max((ability.protection for ability in self.owned(character)), default=0)

    def rank(self, character: CharacterState) -> Rank:
        """角色当前位格。"""
        if character.pathway is None or character.sequence is None:
            return Rank.MORTAL
        return self._content.sequence(character.pathway, character.sequence).rank
