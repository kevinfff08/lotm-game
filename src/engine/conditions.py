"""条件判定：判断一个条件是否成立，并列出未满足的项。"""

from collections.abc import Iterator

from content.library import ContentLibrary
from engine.abilities import AbilityRegistry
from engine.calendar import Calendar
from engine.derived import DerivedStats
from schemas.character import CharacterState
from schemas.character_parts import BOON_ACTIVE
from schemas.conditions import Condition
from schemas.stats import Attribute, Stat
from schemas.world_state import RunState


class ConditionEvaluator:
    """对一局人生的当前状态判定条件。"""

    def __init__(
        self,
        content: ContentLibrary,
        calendar: Calendar,
        abilities: AbilityRegistry,
        derived: DerivedStats,
    ) -> None:
        self._content = content
        self._calendar = calendar
        self._abilities = abilities
        self._derived = derived

    def holds(self, condition: Condition, run: RunState) -> bool:
        """条件是否全部成立。"""
        return next(self._failures(condition, run), None) is None

    def missing(self, condition: Condition, run: RunState) -> list[str]:
        """全部未满足项的中文说明。"""
        return list(self._failures(condition, run))

    def stat(self, character: CharacterState, stat: Stat) -> int:
        """读取一个状态量的当前值。"""
        values = {
            Stat.CASH: character.cash,
            Stat.LIFE: character.life,
            Stat.SPIRITUALITY: character.spirituality,
            Stat.FATIGUE: character.fatigue,
            Stat.LOAD: character.load,
            Stat.HUMANITY: character.humanity,
            Stat.INDULGENCE: character.indulgence,
            Stat.LIFE_MAX: self._derived.life_max(character),
        }
        return values[stat]

    def region_of(self, run: RunState) -> str:
        """角色所在地区。"""
        return self._content.locations[run.character.location].region

    def _failures(self, condition: Condition, run: RunState) -> Iterator[str]:
        yield from self._stat_failures(condition, run.character)
        yield from self._identity_failures(condition, run)
        yield from self._possession_failures(condition, run.character)
        yield from self._social_failures(condition, run)
        yield from self._time_failures(condition, run)
        if condition.any_of and not any(self.holds(c, run) for c in condition.any_of):
            yield "以下条件至少满足一项：" + "；".join(
                "、".join(self.missing(c, run)) for c in condition.any_of
            )
        for forbidden in condition.none_of:
            if self.holds(forbidden, run):
                yield "存在禁止的情形"

    def _stat_failures(
        self, condition: Condition, character: CharacterState
    ) -> Iterator[str]:
        for stat, low in condition.stats_min.items():
            if self.stat(character, stat) < low:
                yield f"{stat.value}至少{low}"
        for stat, high in condition.stats_max.items():
            if self.stat(character, stat) > high:
                yield f"{stat.value}至多{high}"
        for attribute, low in condition.attributes_min.items():
            if self._derived.attribute(character, Attribute(attribute)) < low:
                yield f"{attribute.value}至少{low}"

    def _boon_failures(
        self, condition: Condition, character: CharacterState
    ) -> Iterator[str]:
        """恩赐条件：持有所列体系之一的生效恩赐；层级至少达到给定层（数字越小越高）。"""
        active = {
            k: c.level for k, c in character.boons.items() if c.status == BOON_ACTIVE
        }
        held = (
            {k: v for k, v in active.items() if k in condition.boons}
            if condition.boons
            else active
        )
        if condition.boons and not held:
            names = "、".join(self._content.pathways[b].name for b in condition.boons)
            yield f"需要恩赐：{names}"
            return
        if condition.boon_level_at_most is not None and not any(
            level <= condition.boon_level_at_most for level in held.values()
        ):
            yield f"需要恩赐第{condition.boon_level_at_most}层或更高"

    def _identity_failures(self, condition: Condition, run: RunState) -> Iterator[str]:
        character = run.character
        if condition.pathways and character.pathway not in condition.pathways:
            names = "、".join(
                self._content.pathways[p].name for p in condition.pathways
            )
            yield f"需要途径：{names}"
        seq = character.sequence
        if condition.sequence_at_most is not None and (
            seq is None or seq > condition.sequence_at_most
        ):
            yield f"需要序列{condition.sequence_at_most}或更高"
        if condition.sequence_at_least is not None and (
            seq is not None and seq < condition.sequence_at_least
        ):
            yield f"序列不能高于{condition.sequence_at_least}"
        yield from self._boon_failures(condition, character)
        if condition.locations and character.location not in condition.locations:
            names = "、".join(
                self._content.locations[x].name for x in condition.locations
            )
            yield f"需要身处：{names}"
        if condition.regions and self.region_of(run) not in condition.regions:
            yield f"需要身处地区：{'、'.join(condition.regions)}"
        if condition.abilities_any and not (
            self._abilities.permissions(character) & set(condition.abilities_any)
        ):
            yield f"需要能力：{'、'.join(condition.abilities_any)}"
        lacking = set(condition.abilities_all) - self._abilities.permissions(character)
        if lacking:
            yield f"还需要能力：{'、'.join(sorted(lacking))}"
        if condition.digestion_min is not None and (
            self._current_digestion(character) < condition.digestion_min
        ):
            yield "当前魔药尚未消化到所需程度"
        state = character.causality
        if (
            condition.fate_fragments_min is not None
            and state.fragments < condition.fate_fragments_min
        ):
            yield f"需要积压{condition.fate_fragments_min}个命运片段"
        if condition.doubles_min is not None and state.doubles < condition.doubles_min:
            yield f"需要{condition.doubles_min}个可用替身"
        if condition.seals_any and not set(condition.seals_any) & set(state.seals):
            yield "体内没有相应的封印"
        if set(condition.seals_none) & set(state.seals):
            yield "体内的封印不允许这样做"
        if condition.loop_active is not None and (
            (state.loop is not None) != condition.loop_active
        ):
            yield "需要正在维持一个环" if condition.loop_active else "已经在维持一个环"

    @staticmethod
    def _current_digestion(character: CharacterState) -> int:
        """当前序列特性的消化进度；凡人或没有对应份额时为零。"""
        return max(
            (
                portion.progress
                for portion in character.absorbed
                if portion.pathway == character.pathway
                and portion.sequence == character.sequence
            ),
            default=0,
        )

    def _possession_failures(
        self, condition: Condition, character: CharacterState
    ) -> Iterator[str]:
        for flag in condition.flags_all:
            if flag not in character.flags:
                yield f"尚未：{flag}"
        for flag in condition.flags_none:
            if flag in character.flags:
                yield f"已经：{flag}"
        for item in condition.items_all:
            if character.items.get(item, 0) <= 0:
                yield f"需要持有：{self._content.materials[item].name}"
        for credential in condition.credentials_all:
            if credential not in character.credentials:
                yield f"需要凭据：{credential}"

    def _social_failures(self, condition: Condition, run: RunState) -> Iterator[str]:
        character = run.character
        if condition.faction is not None:
            name = self._content.factions[condition.faction].name
            membership = character.factions.get(condition.faction)
            if condition.faction_rank_min is not None and (
                membership is None
                or not membership.member
                or membership.rank < condition.faction_rank_min
            ):
                yield f"需要{name}职位{condition.faction_rank_min}级"
            trust = membership.trust if membership else 0
            if (
                condition.faction_trust_min is not None
                and trust < condition.faction_trust_min
            ):
                yield f"需要{name}信任{condition.faction_trust_min}"
        if condition.npc is not None:
            name = self._content.npcs[condition.npc].name
            relation = character.relations.get(condition.npc)
            if condition.npc in run.world.npcs_dead:
                yield f"{name}已不在人世"
            closeness = relation.closeness if relation else 0
            trust = relation.trust if relation else 0
            if (
                condition.npc_closeness_min is not None
                and closeness < condition.npc_closeness_min
            ):
                yield f"需要与{name}更亲近"
            if condition.npc_trust_min is not None and trust < condition.npc_trust_min:
                yield f"需要{name}更信任你"
        if condition.heat_max is not None:
            heat = character.heat.get(self.region_of(run), 0)
            if heat > condition.heat_max:
                yield "当地通缉热度过高"

    def _time_failures(self, condition: Condition, run: RunState) -> Iterator[str]:
        day = run.world.day
        if condition.date_from is not None and day < self._calendar.day_of(
            condition.date_from
        ):
            yield f"{condition.date_from}之后才会发生"
        if condition.date_to is not None and day > self._calendar.day_of(
            condition.date_to
        ):
            yield f"{condition.date_to}之前才可进行"
        if condition.age_min is not None:
            age = self._calendar.full_years(run.character.birth_day, day)
            if age < condition.age_min:
                yield f"年龄至少{condition.age_min}岁"
