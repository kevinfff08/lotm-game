"""能力登记：角色实际吸收的特性决定其拥有的能力与派生修正。"""

from content.library import ContentLibrary
from schemas.behavior import Rank
from schemas.character import CharacterState
from schemas.character_parts import BOON_ACTIVE
from schemas.config import GameConfig
from schemas.pathways import UNLIMITED_REVIVALS, Ability

REVIVAL_USED = "复生已用："


class AbilityRegistry:
    """查询角色拥有的能力、许可、检定修正、派生加值与保护值。"""

    def __init__(self, content: ContentLibrary, config: GameConfig) -> None:
        self._content = content
        self._boons = config.boons
        self._rank_credentials = config.ascension.rank_credentials

    def owned(self, character: CharacterState) -> list[Ability]:
        """按实际吸收的特性列出能力；同一能力只计一次。"""
        seen: dict[str, Ability] = {}
        for portion in character.absorbed:
            pathway = self._content.pathways.get(portion.pathway)
            if pathway is None:
                continue
            for ability in pathway.sequence(portion.sequence).abilities:
                seen.setdefault(ability.id, ability)
        for pathway_id, contract in character.boons.items():
            if (
                contract.status != BOON_ACTIVE
                or pathway_id not in self._content.pathways
            ):
                continue
            for seq in self._content.pathways[pathway_id].sequences:
                if seq.number >= contract.level:
                    for ability in seq.abilities:
                        seen.setdefault(ability.id, ability)
        return list(seen.values())

    def factor(self, character: CharacterState, ability_id: str) -> float:
        """恩赐当前层能力按熟练度折减，越级接受再打折；实体特性与已越过的层为全额。"""
        for pathway_id, contract in character.boons.items():
            if (
                contract.status != BOON_ACTIVE
                or pathway_id not in self._content.pathways
            ):
                continue
            current = self._content.pathways[pathway_id].sequence(contract.level)
            if any(a.id == ability_id for a in current.abilities):
                tier = sum(
                    1
                    for t in self._boons.adaptation_thresholds
                    if contract.adaptation >= t
                )
                factor = self._boons.adaptation_factors[tier]
                return (
                    factor * self._boons.skipped_factor if contract.skipped else factor
                )
        return 1.0

    def permissions(self, character: CharacterState) -> set[str]:
        """角色拥有的全部能力许可标签。"""
        return {tag for ability in self.owned(character) for tag in ability.permissions}

    def check_bonus(self, character: CharacterState, keys: set[str]) -> int:
        """对给定行为标签或属性名的检定修正总和（未截断）。"""
        return sum(
            int(value * self.factor(character, ability.id))
            for ability in self.owned(character)
            for key, value in ability.check_bonus.items()
            if key in keys
        )

    def derived(self, character: CharacterState, quantity: str) -> int:
        """某派生量的能力加值总和；同一能力只计一次。"""
        return sum(
            ability.derived.get(quantity, 0) for ability in self.owned(character)
        )

    def highest(self, character: CharacterState, quantity: str) -> int:
        """某派生量在已有能力中的最高值（用于“至少达到”的量，如寿命）。"""
        return max(
            (ability.derived.get(quantity, 0) for ability in self.owned(character)),
            default=0,
        )

    def revival(
        self, character: CharacterState, used: dict[str, int]
    ) -> tuple[Ability, str] | None:
        """尚有可用次数的原著复活能力及其复活池；used 记录各复活池已用次数。"""
        pools: dict[str, list[Ability]] = {}
        for ability in self.owned(character):
            if ability.revivals != 0:
                pools.setdefault(revival_pool(ability), []).append(ability)
        for pool, members in pools.items():
            limits = [a.revivals for a in members]
            if UNLIMITED_REVIVALS in limits or used.get(pool, 0) < max(limits):
                return members[0], pool
        return None

    def protection(self, character: CharacterState) -> int:
        """能力提供的最高晋升保护值（同类取最高）。"""
        return max((ability.protection for ability in self.owned(character)), default=0)

    def rank(self, character: CharacterState) -> Rank:
        """角色当前位格：实体序列、生效恩赐与高位里程碑中最高者（第七篇）。"""
        ranks = [Rank.MORTAL]
        if character.pathway is not None and character.sequence is not None:
            ranks.append(
                self._content.sequence(character.pathway, character.sequence).rank
            )
        for pathway_id, contract in character.boons.items():
            if contract.status == BOON_ACTIVE and pathway_id in self._content.pathways:
                ranks.append(self._content.sequence(pathway_id, contract.level).rank)
        for credential, rank in self._rank_credentials.items():
            if credential in character.credentials:
                ranks.append(Rank(rank))
        order = list(Rank)
        return max(ranks, key=order.index)


def revival_pool(ability: Ability) -> str:
    """能力所属的复活池；未指定时各自独立。"""
    return ability.revival_pool or ability.id
