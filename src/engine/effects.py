"""效果结算：把内容声明的效果应用到一局人生，并返回可读的变化说明。"""

from content.library import ContentLibrary
from engine.causality import CausalityKeeper
from engine.derived import DerivedStats
from schemas.character import CharacterState, LifeStatus
from schemas.character_parts import (
    BOON_ACTIVE,
    BOON_REVOKED,
    AnchorGroup,
    FormulaStage,
    Membership,
    ProjectProgress,
    Relation,
)
from schemas.config import GameConfig
from schemas.effects import Effect
from schemas.stats import Attribute, RegionKey, Stat
from schemas.world_state import RegionState, RunState, ScheduledEvent

PERCENT_MAX = 100
FORMULA_ORDER = (
    FormulaStage.HEARD,
    FormulaStage.PARTIAL,
    FormulaStage.UNVERIFIED,
    FormulaStage.VERIFIED,
)
PROJECT_DISCOVERED = "可筹备"
ANCHOR_START_STABILITY = 60
MEMBER_RANK = 1
LIVING_COVERED = "食宿供给"
CREDENTIAL_EXPIRY = "凭据到期："
REGION_FIELDS = {
    RegionKey.ORDER: "order",
    RegionKey.SUPPLY: "supply",
    RegionKey.POLLUTION: "pollution",
    RegionKey.WAR: "war",
}


class EffectApplier:
    """应用效果；越界值截到边界。资源能否支付由调用方先行检查。"""

    def __init__(
        self, content: ContentLibrary, config: GameConfig, derived: DerivedStats
    ) -> None:
        self._content = content
        self._config = config
        self._derived = derived
        self._causality = CausalityKeeper(config)

    def apply(self, effect: Effect, run: RunState) -> list[str]:
        """应用一组效果，返回变化说明。"""
        notes: list[str] = []
        character = run.character
        for stat, delta in effect.stats.items():
            self.change_stat(character, stat, delta)
            if delta:
                notes.append(f"{stat.value}{delta:+d}")
        for attribute, delta in effect.attributes.items():
            self._change_attribute(character, attribute, delta)
            notes.append(f"{attribute.value}{delta:+d}")
        character.flags.update(effect.set_flags)
        character.flags.difference_update(effect.clear_flags)
        notes.extend(self._items(effect, character))
        for source, delta in effect.pollution.items():
            self.change_pollution(character, source, delta)
            notes.append(f"污染「{source}」{delta:+d}")
        notes.extend(self._society(effect, run))
        notes.extend(self._knowledge(effect, run))
        notes.extend(self._world(effect, run))
        notes.extend(self._causality.apply(effect, run))
        return notes

    def change_stat(self, character: CharacterState, stat: Stat, delta: int) -> None:
        """增减一个状态量并截到其范围。"""
        control = self._config.control.maximum
        if stat is Stat.CASH:
            character.cash = max(character.cash + delta, 0)
        elif stat is Stat.LIFE:
            limit = self._derived.life_max(character)
            character.life = _clamp(character.life + delta, 0, limit)
        elif stat is Stat.SPIRITUALITY:
            limit = self._derived.spirit_max(character)
            character.spirituality = _clamp(character.spirituality + delta, 0, limit)
        elif stat is Stat.FATIGUE:
            limit = self._config.recovery.fatigue_max
            character.fatigue = _clamp(character.fatigue + delta, 0, limit)
        elif stat is Stat.LOAD:
            character.load = _clamp(character.load + delta, 0, control)
        elif stat is Stat.HUMANITY:
            character.humanity = _clamp(character.humanity + delta, 0, PERCENT_MAX)
        elif stat is Stat.INDULGENCE:
            character.indulgence = _clamp(character.indulgence + delta, 0, PERCENT_MAX)
        else:
            cap = self._config.living.life_max_cap
            character.life_max = _clamp(character.life_max + delta, 1, cap)
            character.life = min(character.life, self._derived.life_max(character))

    def change_pollution(
        self, character: CharacterState, source: str, delta: int
    ) -> None:
        """增减一个污染源强度；降到零即删除该来源。"""
        value = _clamp(character.pollution.get(source, 0) + delta, 0, PERCENT_MAX)
        if value == 0:
            character.pollution.pop(source, None)
        else:
            character.pollution[source] = value

    def _change_attribute(
        self, character: CharacterState, attribute: Attribute, delta: int
    ) -> None:
        start = self._config.start
        character.attributes[attribute] = _clamp(
            character.attributes[attribute] + delta,
            start.attribute_min,
            start.attribute_max,
        )

    def _items(self, effect: Effect, character: CharacterState) -> list[str]:
        notes: list[str] = []
        for item, count in effect.add_items.items():
            character.items[item] = character.items.get(item, 0) + count
            notes.append(f"获得 {self._content.materials[item].name}×{count}")
        for item, count in effect.remove_items.items():
            left = character.items.get(item, 0) - count
            if left > 0:
                character.items[item] = left
            else:
                character.items.pop(item, None)
            notes.append(f"失去 {self._content.materials[item].name}×{count}")
        return notes

    def _society(self, effect: Effect, run: RunState) -> list[str]:
        notes: list[str] = []
        character = run.character
        for faction, delta in effect.faction_trust.items():
            member = character.factions.setdefault(faction, Membership())
            member.trust = _clamp(member.trust + delta, -PERCENT_MAX, PERCENT_MAX)
            notes.append(f"{self._content.factions[faction].name}信任{delta:+d}")
        for faction, delta in effect.contribution.items():
            member = character.factions.setdefault(faction, Membership())
            member.available = max(member.available + delta, 0)
            member.total += max(delta, 0)
            notes.append(f"{self._content.factions[faction].name}贡献{delta:+d}")
        slots = self._config.world.membership_slots
        members = len([m for m in character.factions.values() if m.member])
        current = character.factions.get(effect.join_faction or "")
        already = current is not None and current.member
        if effect.join_faction is not None and members >= slots and not already:
            notes.append("你的成员身份已满，没能加入")
        elif effect.join_faction is not None:
            member = character.factions.setdefault(effect.join_faction, Membership())
            member.member = True
            member.rank = max(member.rank, MEMBER_RANK)
            notes.append(f"加入{self._content.factions[effect.join_faction].name}")
        if effect.npc is not None:
            notes.extend(self._relation(effect, run))
        if effect.heat:
            region = self._content.locations[character.location].region
            heat = _clamp(character.heat.get(region, 0) + effect.heat, 0, PERCENT_MAX)
            character.heat[region] = heat
            notes.append(f"通缉热度{effect.heat:+d}")
        if effect.anchor_people:
            region = self._content.locations[character.location].region
            character.anchors.append(
                AnchorGroup(region, effect.anchor_people, ANCHOR_START_STABILITY)
            )
            notes.append(f"新的锚群：{effect.anchor_people}人")
        return notes

    def _relation(self, effect: Effect, run: RunState) -> list[str]:
        assert effect.npc is not None
        closeness, trust, suspicion = self._config.relations.acquaintance
        relation = run.character.relations.setdefault(
            effect.npc, Relation(closeness=closeness, trust=trust, suspicion=suspicion)
        )
        relation.closeness = _clamp(
            relation.closeness + effect.closeness, -PERCENT_MAX, PERCENT_MAX
        )
        relation.trust = _clamp(relation.trust + effect.trust, 0, PERCENT_MAX)
        relation.suspicion = _clamp(
            relation.suspicion + effect.suspicion, 0, PERCENT_MAX
        )
        relation.last_contact_day = run.world.day
        name = self._content.npcs[effect.npc].name
        changes = [
            f"{label}{value:+d}"
            for label, value in (
                ("亲近", effect.closeness),
                ("信任", effect.trust),
                ("戒心", effect.suspicion),
            )
            if value
        ]
        return [f"{name}：{'，'.join(changes)}"] if changes else [f"与{name}有了交集"]

    def _knowledge(self, effect: Effect, run: RunState) -> list[str]:
        character = run.character
        day = run.world.day
        notes: list[str] = []
        for formula, stage_text in effect.knowledge.items():
            stage = FormulaStage(stage_text)
            current = character.formulas.get(formula)
            if current is None or _formula_rank(stage) > _formula_rank(current):
                character.formulas[formula] = stage
                notes.append(f"配方认知：{stage.value}")
        for clue in effect.clues:
            if clue not in character.clues:
                character.clues.append(clue)
                notes.append(f"新线索：{clue}")
        character.credentials.update(effect.credentials)
        if effect.credential_days:
            for credential in effect.credentials:
                expiry = f"{CREDENTIAL_EXPIRY}{credential}"
                character.cooldowns[expiry] = day + effect.credential_days
        for credential in effect.revoke_credentials:
            if credential in character.credentials:
                character.credentials.discard(credential)
                notes.append(f"失去凭据：{credential}")
        for project in effect.unlock_projects:
            if project not in character.projects:
                character.projects[project] = ProjectProgress(status=PROJECT_DISCOVERED)
                notes.append(f"发现项目：{self._content.projects[project].name}")
        return notes

    def _world(self, effect: Effect, run: RunState) -> list[str]:
        notes: list[str] = []
        if effect.region_state:
            region = self._content.locations[run.character.location].region
            state = run.world.regions.setdefault(region, RegionState())
            for key, delta in effect.region_state.items():
                current = getattr(state, REGION_FIELDS[key])
                setattr(
                    state, REGION_FIELDS[key], _clamp(current + delta, 0, PERCENT_MAX)
                )
        if effect.schedule_event is not None:
            day = run.world.day + effect.schedule_delay
            run.world.scheduled.append(
                ScheduledEvent(day=day, event=effect.schedule_event)
            )
        if effect.living_covered_days:
            run.character.cooldowns[LIVING_COVERED] = (
                run.world.day + effect.living_covered_days
            )
            notes.append(f"接下来{effect.living_covered_days}日的食宿有了着落")
        for pathway_id in effect.revoke_boons:
            contract = run.character.boons.get(pathway_id)
            if contract is None or contract.status != BOON_ACTIVE:
                continue
            contract.status = BOON_REVOKED
            if run.character.focus == pathway_id:
                run.character.focus = None
            notes.append(f"{self._content.pathways[pathway_id].provider}收回了恩赐")
        if effect.travel_to is not None:
            run.character.location = effect.travel_to
            notes.append(f"来到{self._content.locations[effect.travel_to].name}")
        if effect.death is not None and run.death_cause is None:
            run.death_cause = effect.death
        if effect.ending is not None and run.ending is None:
            run.ending = effect.ending
            run.character.status = LifeStatus.ENDED
        return notes


def _formula_rank(stage: FormulaStage) -> int:
    return FORMULA_ORDER.index(stage) if stage in FORMULA_ORDER else -1


def _clamp(value: int, low: int, high: int) -> int:
    return min(max(value, low), high)
