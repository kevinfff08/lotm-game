"""日结：每天的生活、恢复、消化、失控、衰老与期限结算，并推进一天（设计第八篇）。"""

import math
from dataclasses import dataclass, field

from content.library import ContentLibrary
from engine.abilities import REVIVAL_USED, AbilityRegistry
from engine.acting import ActingEvaluator
from engine.anchors import AnchorCalculator
from engine.calendar import Calendar
from engine.causality import CausalityKeeper
from engine.control import WEAKNESS_FLAG, ControlSystem, Relief
from engine.derived import DerivedStats
from engine.effects import CREDENTIAL_EXPIRY, LIVING_COVERED, EffectApplier
from schemas.character import CharacterState, LifeStatus
from schemas.character_parts import BOON_ACTIVE
from schemas.config import GameConfig
from schemas.stats import Stat
from schemas.world_state import RunState

PERCENT = 100
AGING_KEY = "衰老步数"
EXHAUSTION_KEY = "寿命衰竭"
LOAN_FLAG = "借款违约"
DEATH_OLD_AGE = "寿终"
DEATH_INJURY = "伤病"
DEATH_MADNESS = "彻底失控"
APOTHEOSIS_KEY = "成神稳定"
LIFESPAN_KEY = "寿命"
DETACHED_KEY = "脱离现实日数"


@dataclass(slots=True)
class DayContext:
    """当天行动的性质。"""

    rested: bool = False
    danger: bool = False
    relief: Relief | None = None
    injury_cause: str = DEATH_INJURY


@dataclass(slots=True)
class DaySummary:
    """一天的结算摘要。"""

    notes: list[str] = field(default_factory=list)
    ended: bool = False


class DaySettler:
    """执行日结。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        calendar: Calendar,
        derived: DerivedStats,
        effects: EffectApplier,
        acting: ActingEvaluator,
        control: ControlSystem,
        anchors: AnchorCalculator,
        abilities: AbilityRegistry,
    ) -> None:
        self._abilities = abilities
        self._content = content
        self._config = config
        self._calendar = calendar
        self._derived = derived
        self._effects = effects
        self._acting = acting
        self._control = control
        self._anchors = anchors
        self._causality = CausalityKeeper(config)

    def settle(self, run: RunState, context: DayContext) -> DaySummary:
        """结算今天并推进到明天。"""
        summary = DaySummary()
        character = run.character
        character.visited.add(character.location)
        if self.detached(character):
            character.cooldowns[DETACHED_KEY] = (
                character.cooldowns.get(DETACHED_KEY, 0) + 1
            )
        else:
            fed = self._living(run, summary)
            self._recover(character, context, fed)
            gained = self._acting.natural(run)
            if gained:
                summary.notes.append("魔药在体内缓慢沉淀")
            self._pressure(run, context)
            self._aging(run, summary)
        self._periodic(run, summary)
        self._potions(run, summary)
        self._judge(run, context, summary)
        run.world.day += 1
        return summary

    def _living(self, run: RunState, summary: DaySummary) -> bool:
        character = run.character
        living = self._config.living
        if character.cooldowns.get(LIVING_COVERED, 0) > run.world.day:
            return True
        residence = self._content.residences.get(character.residence)
        cost = (
            residence.daily_cost if residence is not None else living.daily_living_cost
        )
        if character.cash >= cost:
            character.cash -= cost
            return True
        self._effects.change_stat(character, Stat.LIFE, -living.starving_life_loss)
        self._effects.change_stat(character, Stat.FATIGUE, living.starving_fatigue)
        summary.notes.append("你付不起今天的食宿")
        return False

    def _recover(
        self, character: CharacterState, context: DayContext, fed: bool
    ) -> None:
        rec = self._config.recovery
        if character.life <= 0:
            return
        spirit_max = self._derived.spirit_max(character)
        if context.rested and fed:
            self._effects.change_stat(character, Stat.FATIGUE, -rec.fatigue_rest)
            self._effects.change_stat(character, Stat.LIFE, rec.rest_life)
            gain = spirit_max * rec.rest_spirit_percent // PERCENT
        else:
            daily = rec.fatigue_danger if context.danger else rec.fatigue_daily
            self._effects.change_stat(character, Stat.FATIGUE, daily)
            gain = spirit_max * rec.sleep_spirit_percent // PERCENT
        self._effects.change_stat(character, Stat.SPIRITUALITY, gain)

    def _pressure(self, run: RunState, context: DayContext) -> None:
        character = run.character
        cfg = self._config.control
        load = self._control.daily_pressure(
            character, self._anchors.strength(character)
        )
        spirit_max = self._derived.spirit_max(character)
        if character.spirituality * PERCENT < spirit_max * cfg.low_spirit_percent:
            load += cfg.low_spirit_load
            if character.spirituality == 0:
                load += cfg.zero_spirit_load
        if character.fatigue >= cfg.fatigue_load_threshold:
            load += cfg.fatigue_load
        load += self._fused_load(character)
        load += self._causality.daily(run)
        self._effects.change_stat(character, Stat.LOAD, load)
        if context.relief is not None:
            self._control.relieve(run, context.relief)
        self._control.settle_floor(character)

    def _fused_load(self, character: CharacterState) -> int:
        """已融合源质每日附加负荷：每个本体的残留意志÷配置数，向上取整。"""
        asc = self._config.ascension
        return sum(
            math.ceil(sefirah.will / asc.fused_will_divisor)
            for sefirah in self._content.sefirot.values()
            if f"{asc.sefirah_flag_prefix}{sefirah.id}" in character.flags
        )

    def _aging(self, run: RunState, summary: DaySummary) -> None:
        character = run.character
        living = self._config.living
        age = self._calendar.full_years(character.birth_day, run.world.day)
        if age >= living.aging_start_years and character.sequence is None:
            steps = (age - living.aging_start_years) // living.aging_step_years + 1
            done = character.training.get(AGING_KEY, 0)
            if steps > done:
                character.training[AGING_KEY] = steps
                floor = living.aging_life_max_floor
                character.life_max = max(
                    character.life_max - living.aging_life_max_loss, floor
                )
                character.life = min(character.life, self._derived.life_max(character))
                summary.notes.append("你感到岁月压在了身上")
        if self.ageless(character):
            if character.cooldowns.pop(EXHAUSTION_KEY, None) is not None:
                summary.notes.append("新的位格止住了身体的衰竭")
            return
        if (
            run.world.day >= self.lifespan_day(character)
            and EXHAUSTION_KEY not in character.cooldowns
        ):
            character.cooldowns[EXHAUSTION_KEY] = run.world.day + living.exhaustion_days
            summary.notes.append("你的身体正走向最后的衰竭")

    def ageless(self, character: CharacterState) -> bool:
        """圣者及以上（实体序列或生效恩赐）不再按凡人寿命老死（设计第二篇）。"""
        line = self._config.living.ageless_from_sequence
        if character.sequence is not None and character.sequence <= line:
            return True
        return any(
            c.status == BOON_ACTIVE and c.level <= line
            for c in character.boons.values()
        )

    def lifespan_day(self, character: CharacterState) -> int:
        """实际寿终日：出生时的寿命与能力赋予的寿命（至少达到的年岁）取较晚者，
        再顺延脱离现实的日数。"""
        years = self._abilities.highest(character, LIFESPAN_KEY)
        extended = self._calendar.add_years(character.birth_day, years) if years else 0
        detached = character.cooldowns.get(DETACHED_KEY, 0)
        return max(character.lifespan_day, extended) + detached

    def detached(self, character: CharacterState) -> bool:
        """角色今天是否处在脱离现实的项目阶段中。"""
        project_id = character.active_project
        if project_id is None:
            return False
        progress = character.projects.get(project_id)
        if progress is None:
            return False
        stages = self._content.projects[project_id].stages
        return progress.stage < len(stages) and stages[progress.stage].detached

    def _periodic(self, run: RunState, summary: DaySummary) -> None:
        character = run.character
        day = run.world.day
        factions = self._config.factions
        if day % factions.heat_decay_days == 0:
            for region, heat in list(character.heat.items()):
                character.heat[region] = max(heat - factions.heat_decay, 0)
        relations = self._config.relations
        if day % relations.neglect_days == 0:
            for relation in character.relations.values():
                if day - relation.last_contact_day >= relations.neglect_days:
                    relation.closeness -= (relation.closeness > 0) - (
                        relation.closeness < 0
                    )
        if day % self._anchors.decay_days == 0:
            self._anchors.decay(character)
        if (
            WEAKNESS_FLAG in character.flags
            and character.cooldowns.get(WEAKNESS_FLAG, 0) <= day
        ):
            character.flags.discard(WEAKNESS_FLAG)
        if day % factions.stipend_days == 0:
            self._stipends(run, summary)
        self._apotheosis(run, summary)
        self._expire_credentials(run, summary)
        loan = character.loan
        if loan is not None and day > loan.due_day and LOAN_FLAG not in character.flags:
            character.flags.add(LOAN_FLAG)
            summary.notes.append("借款已经逾期")

    def _stipends(self, run: RunState, summary: DaySummary) -> None:
        """正式成员按职位领取组织薪俸；敌对或已离开的组织不发放。"""
        character = run.character
        stipends = self._config.factions.stipend_by_rank
        for faction_id, membership in character.factions.items():
            if not membership.member or membership.hostile:
                continue
            pay = stipends[min(membership.rank, len(stipends) - 1)]
            if pay <= 0:
                continue
            character.cash += pay
            name = self._content.factions[faction_id].name
            summary.notes.append(f"{name}发放薪俸{pay}便士")

    def _expire_credentials(self, run: RunState, summary: DaySummary) -> None:
        character = run.character
        for key, due in list(character.cooldowns.items()):
            if key.startswith(CREDENTIAL_EXPIRY) and due <= run.world.day + 1:
                credential = key.removeprefix(CREDENTIAL_EXPIRY)
                del character.cooldowns[key]
                if credential in character.credentials:
                    character.credentials.discard(credential)
                    summary.notes.append(f"「{credential}」已经失效")

    def _apotheosis(self, run: RunState, summary: DaySummary) -> None:
        character = run.character
        credential = self._config.ascension.apotheosis_credential
        if character.sequence != 0 or credential in character.credentials:
            return
        day = run.world.day
        due = character.cooldowns.setdefault(
            APOTHEOSIS_KEY, day + self._config.world.apotheosis_days
        )
        if day >= due and character.humanity > 0:
            character.credentials.add(credential)
            summary.notes.append("神性与自我的拉扯平息下来：你在神座上站稳了")

    def revive(self, run: RunState, injury_cause: str, notes: list[str]) -> bool:
        """伤病或事件致死时，按原著复活能力复生；失控、寿终与晋升致死不在其列。"""
        character = run.character
        living = self._config.living
        cause = run.death_cause or injury_cause
        if cause in living.revival_exempt_causes:
            return False
        if self._causality.intercept_death(run, notes):
            character.status = LifeStatus.ALIVE
            run.death_cause = None
            return True
        used = {
            key.removeprefix(REVIVAL_USED): count
            for key, count in character.cooldowns.items()
            if key.startswith(REVIVAL_USED)
        }
        found = self._abilities.revival(character, used)
        if found is None:
            return False
        ability, pool = found
        key = f"{REVIVAL_USED}{pool}"
        character.cooldowns[key] = character.cooldowns.get(key, 0) + 1
        life_max = self._derived.life_max(character)
        character.life = max(life_max * living.revival_life_percent // PERCENT, 1)
        character.status = LifeStatus.ALIVE
        run.death_cause = None
        self._control.add(run, living.revival_load)
        notes.append(f"你借“{ability.name}”从死亡中归来")
        return True

    def _potions(self, run: RunState, summary: DaySummary) -> None:
        fuse = self._config.advancement.potion_fuse_days
        character = run.character
        kept = []
        for potion in character.potions:
            if run.world.day + 1 - potion.brewed_day >= fuse:
                summary.notes.append("一瓶未服用的魔药与容器融合，失去了药性")
            else:
                kept.append(potion)
        character.potions = kept

    def _judge(self, run: RunState, context: DayContext, summary: DaySummary) -> None:
        character = run.character
        if run.death_cause is not None or character.life <= 0:
            self.revive(run, context.injury_cause, summary.notes)
        if run.death_cause is not None:
            character.status = LifeStatus.ENDED
        if character.status is LifeStatus.ENDED:
            summary.ended = True
            return
        if self._control.in_crisis(character) and not self._control.resolve_crisis(run):
            run.death_cause = run.death_cause or DEATH_MADNESS
        elif character.life <= 0:
            character.status = LifeStatus.ENDED
            run.death_cause = run.death_cause or context.injury_cause
        elif (
            character.cooldowns.get(EXHAUSTION_KEY, run.world.day + 1) <= run.world.day
        ):
            character.status = LifeStatus.ENDED
            run.death_cause = run.death_cause or DEATH_OLD_AGE
        summary.ended = character.status is LifeStatus.ENDED
