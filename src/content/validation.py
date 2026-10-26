"""内容校验：检查全部交叉引用、行为标签与规模约束，一次报告全部问题。"""

import datetime
from collections.abc import Iterator, Mapping

from content.library import ContentError, ContentLibrary
from schemas.behavior import BehaviorFact, RuleBranch
from schemas.conditions import Condition
from schemas.effects import Effect
from schemas.events import Event, EventCategory, Outcome
from schemas.factions import Npc
from schemas.materials import Channel, ChannelKind
from schemas.pathways import Aspect, PathwayKind
from schemas.projects import ProjectTemplate
from schemas.stats import Attribute

SEQUENCE_NUMBERS = tuple(range(9, -1, -1))
PRACTICES_PER_SEQUENCE = 3
RULES_MIN, RULES_MAX = 2, 4
TAGS_PER_GROUP_MAX = 4
TAGS_PER_FACT_MAX = 4
ATTRIBUTE_NAMES = frozenset(a.value for a in Attribute)


class ContentValidator:
    """校验一个内容库；strict 为真时要求全部途径内容完整（成品验收）。"""

    def __init__(self, strict: bool) -> None:
        self._strict = strict
        self._out: list[str] = []
        self._produced_flags: set[str] = set()
        self._produced_credentials: set[str] = set()
        self._permissions: set[str] = set()

    def check(self, library: ContentLibrary) -> None:
        """有问题时抛出 ContentError。"""
        problems = self.problems(library)
        if problems:
            raise ContentError(problems)

    def problems(self, library: ContentLibrary) -> list[str]:
        """返回全部问题描述；空列表表示通过。"""
        self._lib = library
        self._out = []
        self._produced_flags = set()
        self._produced_credentials = set()
        self._permissions = set()
        self._collect_products()
        self._check_groups()
        self._check_pathways()
        for event in library.events.values():
            self._check_event(event)
        for project in library.projects.values():
            self._check_project(project)
        self._check_economy()
        self._check_world()
        self._check_people()
        self._check_beyond()
        return self._out

    def _collect_products(self) -> None:
        for pathway in self._lib.pathways.values():
            for seq in pathway.sequences:
                for ability in seq.abilities:
                    self._permissions.update(ability.permissions)
        for effect in self._all_effects():
            self._produced_flags.update(effect.set_flags)
            self._produced_credentials.update(effect.credentials)
        for project in self._lib.projects.values():
            for stage in project.stages:
                if stage.credential:
                    self._produced_credentials.add(stage.credential)

    def _check_groups(self) -> None:
        for group in self._lib.groups.values():
            for member in group.members:
                if member not in self._lib.pathways:
                    self._fail(f"相邻组 {group.id} 引用了不存在的途径 {member}")
                elif self._lib.pathways[member].group != group.id:
                    self._fail(f"途径 {member} 不属于其所在相邻组 {group.id}")

    def _check_pathways(self) -> None:
        lib = self._lib
        for pathway in lib.pathways.values():
            where = f"途径 {pathway.id}"
            if pathway.group not in lib.groups:
                self._fail(f"{where} 的相邻组 {pathway.group} 不存在")
            throne = pathway.throne_project
            if pathway.kind is PathwayKind.STANDARD and throne is None:
                self._fail(f"{where} 是标准途径，必须有神位争夺项目")
            if throne is not None and throne not in lib.projects:
                self._fail(f"{where} 的神位争夺项目 {throne} 不存在")
            numbers = tuple(s.number for s in pathway.sequences)
            if numbers != SEQUENCE_NUMBERS:
                self._fail(f"{where} 的序列必须按九到零排列，实际为 {numbers}")
            for seq in pathway.sequences:
                self._check_sequence(pathway.id, seq.number)

    def _check_sequence(self, pathway_id: str, number: int) -> None:
        lib = self._lib
        seq = lib.sequence(pathway_id, number)
        where = f"序列 {pathway_id}-{number}（{seq.name}）"
        if seq.formula not in lib.formulas:
            self._fail(f"{where} 的配方 {seq.formula} 不存在")
        else:
            formula = lib.formulas[seq.formula]
            if (formula.pathway, formula.sequence) != (pathway_id, number):
                self._fail(f"{where} 的配方 {seq.formula} 指向了别的序列")
        if Aspect.ABILITIES in seq.unknown and seq.abilities:
            self._fail(f"{where} 声明能力原著未载，却写了能力条目")
        if Aspect.RITUAL in seq.unknown and seq.ritual is not None:
            self._fail(f"{where} 声明仪式原著未载，却写了仪式项目")
        formula_entry = lib.formulas.get(seq.formula)
        if Aspect.FORMULA in seq.unknown and formula_entry is not None:
            if formula_entry.recorded or formula_entry.auxiliary:
                self._fail(
                    f"{where} 声明配方原著未载，配方须标 recorded = false 且不写辅材"
                )
        if seq.ritual is not None and seq.ritual not in lib.projects:
            self._fail(f"{where} 的仪式项目 {seq.ritual} 不存在")
        for ability in seq.abilities:
            if ability.use_event is not None and ability.use_event not in lib.events:
                self._fail(
                    f"{where} 能力 {ability.id} 的事件 {ability.use_event} 不存在"
                )
            self._check_bonus_keys(ability.check_bonus, f"{where} 能力 {ability.id}")
        for rule in seq.rules:
            for branch in (*rule.valid, *rule.violation):
                self._check_branch(branch, f"{where} 守则 {rule.id}")
        owner = lib.pathways[pathway_id].practice_source or pathway_id
        for practice in seq.practices:
            event = lib.events.get(practice)
            if event is None:
                self._fail(f"{where} 的实践情境 {practice} 不存在")
            elif (event.category, event.pathway, event.sequence) != (
                EventCategory.PRACTICE,
                owner,
                number,
            ):
                self._fail(f"{where} 的实践情境 {practice} 类别或归属不符")
        if self._strict:
            self._check_sequence_scale(where, number, seq.practices, seq.rules)

    def _check_sequence_scale(
        self,
        where: str,
        number: int,
        practices: tuple[str, ...],
        rules: tuple[object, ...],
    ) -> None:
        if number == 0:
            return
        if len(practices) != PRACTICES_PER_SEQUENCE:
            self._fail(f"{where} 需要 {PRACTICES_PER_SEQUENCE} 个实践情境")
        if not RULES_MIN <= len(rules) <= RULES_MAX:
            self._fail(f"{where} 需要 {RULES_MIN} 至 {RULES_MAX} 条守则")

    def _check_branch(self, branch: RuleBranch, where: str) -> None:
        for group in (branch.all_tags, branch.any_tags, branch.no_tags):
            if len(group) > TAGS_PER_GROUP_MAX:
                self._fail(f"{where} 的标签组超过 {TAGS_PER_GROUP_MAX} 个")
            self._check_tags(group, where)
        if not (branch.all_tags or branch.any_tags):
            self._fail(f"{where} 有一个分支没有任何正向标签")

    def _check_tags(self, tags: tuple[str, ...], where: str) -> None:
        for tag in tags:
            if tag not in self._lib.tags:
                self._fail(f"{where} 使用了词表外的行为标签「{tag}」")

    def _check_fact(self, fact: BehaviorFact, where: str) -> None:
        if not 1 <= len(fact.tags) <= TAGS_PER_FACT_MAX:
            self._fail(f"{where} 的行为事实需要 1 至 {TAGS_PER_FACT_MAX} 个标签")
        self._check_tags(fact.tags, where)

    def _check_event(self, event: Event) -> None:
        where = f"事件 {event.id}"
        if not event.choices:
            self._fail(f"{where} 没有选项")
        if event.category is EventCategory.FORCED and not event.max_times:
            self._fail(f"{where} 是强制事件，需要以 max_times 限定次数")
        for location in event.locations:
            self._check_ref(location, self._lib.locations, f"{where} 的地点")
        if event.pathway is not None:
            self._check_ref(event.pathway, self._lib.pathways, f"{where} 的途径")
        self._check_condition(event.condition, where)
        for index, choice in enumerate(event.choices, start=1):
            at = f"{where} 选项{index}"
            self._check_condition(choice.requires, at)
            for item in choice.cost.items:
                self._check_ref(item, self._lib.materials, f"{at} 的花费物品")
            for fact in choice.facts:
                self._check_fact(fact, at)
            if choice.check is not None:
                self._check_bonus_keys(choice.check.ability_bonus, at)
            for outcome in (choice.success, choice.failure):
                if outcome is not None:
                    self._check_outcome(outcome, at)
            if choice.check is None and choice.failure is not None:
                self._fail(f"{at} 没有检定却写了失败结果")

    def _check_outcome(self, outcome: Outcome, where: str) -> None:
        for fact in outcome.facts:
            self._check_fact(fact, where)
        for effect in outcome.effects:
            self._check_effect(effect, where)
        if outcome.next_event is not None:
            self._check_ref(outcome.next_event, self._lib.events, f"{where} 的后续事件")

    def _check_project(self, project: ProjectTemplate) -> None:
        where = f"项目 {project.id}"
        if not project.stages:
            self._fail(f"{where} 没有阶段")
        self._check_condition(project.entry, where)
        for effect in (*project.success, *project.failure):
            self._check_effect(effect, where)
        for stage in project.stages:
            at = f"{where} 阶段「{stage.name}」"
            if stage.days < 0:
                self._fail(f"{at} 天数为负")
            self._check_condition(stage.start, at)
            if stage.event is not None:
                self._check_ref(stage.event, self._lib.events, f"{at} 的事件")
            for effect in (*stage.completion, *stage.failure):
                self._check_effect(effect, at)

    def _check_economy(self) -> None:
        lib = self._lib
        for material in lib.materials.values():
            where = f"材料 {material.id}"
            if material.pathway is not None:
                self._check_ref(material.pathway, lib.pathways, f"{where} 的途径")
            for channel in material.channels:
                self._check_channel(channel, where)
        for formula in lib.formulas.values():
            where = f"配方 {formula.id}"
            self._check_ref(formula.pathway, lib.pathways, f"{where} 的途径")
            for material_id in (*formula.main, *formula.auxiliary):
                self._check_ref(material_id, lib.materials, f"{where} 的材料")
            for channel in formula.channels:
                self._check_channel(channel, where)
            if formula.ritual is not None:
                self._check_ref(formula.ritual, lib.projects, f"{where} 的仪式")

    def _check_channel(self, channel: Channel, where: str) -> None:
        lib = self._lib
        if channel.kind is ChannelKind.FACTION:
            self._check_ref(channel.target, lib.factions, f"{where} 的渠道势力")
        elif channel.kind is ChannelKind.BLACK_MARKET:
            self._check_ref(channel.target, lib.locations, f"{where} 的黑市地点")
        else:
            self._check_ref(channel.target, lib.projects, f"{where} 的渠道项目")

    def _check_world(self) -> None:
        lib = self._lib
        for location in lib.locations.values():
            for job_id in location.jobs:
                self._check_ref(job_id, lib.jobs, f"地点 {location.id} 的职业")
            for residence_id in location.residences:
                self._check_ref(
                    residence_id, lib.residences, f"地点 {location.id} 的住所"
                )
        for route in lib.routes:
            for end in (route.a, route.b):
                self._check_ref(end, lib.locations, f"路线 {route.a}—{route.b} 的端点")
            self._check_condition(route.requires, f"路线 {route.a}—{route.b}")
        for job in lib.jobs.values():
            self._check_condition(job.requires, f"职业 {job.id}")
        for residence in lib.residences.values():
            self._check_condition(residence.requires, f"住所 {residence.id}")

    def _check_people(self) -> None:
        lib = self._lib
        for faction in lib.factions.values():
            where = f"势力 {faction.id}"
            for pathway in faction.pathways:
                self._check_ref(pathway, lib.pathways, f"{where} 的途径")
            for location in faction.locations:
                self._check_ref(location, lib.locations, f"{where} 的地点")
            for service in faction.services:
                if service.target is not None and not (
                    service.target in lib.formulas or service.target in lib.materials
                ):
                    self._fail(f"{where} 的服务对象 {service.target} 不存在")
            self._check_condition(faction.join, where)
            if faction.join_event is not None:
                self._check_ref(faction.join_event, lib.events, f"{where} 的入会事件")
        for npc in lib.npcs.values():
            where = f"人物 {npc.id}"
            self._check_ref(npc.location, lib.locations, f"{where} 的地点")
            if npc.pathway is not None:
                self._check_ref(npc.pathway, lib.pathways, f"{where} 的途径")
            if npc.faction is not None:
                self._check_ref(npc.faction, lib.factions, f"{where} 的势力")
            self._check_eras(npc, where)
        for background in lib.backgrounds.values():
            self._check_ref(background.job, lib.jobs, f"背景 {background.id} 的职业")
        for perk in lib.perks.values():
            for effect in perk.effects:
                self._check_effect(effect, f"传承 {perk.id}")

    def _check_beyond(self) -> None:
        lib = self._lib
        for sefirah in lib.sefirot.values():
            where = f"源质 {sefirah.id}"
            self._check_ref(sefirah.location, lib.locations, f"{where} 的所在地")
            if sefirah.group is not None:
                self._check_ref(sefirah.group, lib.groups, f"{where} 的相邻组")
            if sefirah.provider is not None:
                self._check_ref(sefirah.provider, lib.pathways, f"{where} 的恩赐体系")
            for project in (sefirah.contest_project, sefirah.ascension_project):
                if project is not None:
                    self._check_ref(project, lib.projects, f"{where} 的项目")
        for pair in lib.compatibilities:
            for side in (pair.a, pair.b):
                self._check_ref(side, lib.pathways, "兼容关系的成长路线")
        for pathway in lib.pathways.values():
            if pathway.practice_source is not None:
                self._check_ref(
                    pathway.practice_source,
                    lib.pathways,
                    f"途径 {pathway.id} 的情境来源",
                )
        for template in lib.projects.values():
            for stage in template.stages:
                target = stage.risk_target
                if (
                    target is not None
                    and target not in lib.sefirot
                    and target not in lib.pathways
                ):
                    where = f"项目 {template.id} 阶段「{stage.name}」"
                    self._fail(f"{where}的风险对象 {target} 不存在")

    def _check_condition(self, condition: Condition, where: str) -> None:
        lib = self._lib
        for boon in condition.boons:
            self._check_ref(boon, lib.pathways, f"{where} 条件的恩赐")
        for pathway in condition.pathways:
            self._check_ref(pathway, lib.pathways, f"{where} 条件的途径")
        for location in condition.locations:
            self._check_ref(location, lib.locations, f"{where} 条件的地点")
        for item in condition.items_all:
            self._check_ref(item, lib.materials, f"{where} 条件的物品")
        if condition.faction is not None:
            self._check_ref(condition.faction, lib.factions, f"{where} 条件的势力")
        if condition.npc is not None:
            self._check_ref(condition.npc, lib.npcs, f"{where} 条件的人物")
        for flag in condition.flags_all:
            if flag not in self._produced_flags:
                self._fail(f"{where} 要求的标记「{flag}」没有任何内容能设置")
        for permission in (*condition.abilities_any, *condition.abilities_all):
            if permission not in self._permissions:
                self._fail(f"{where} 要求的能力许可「{permission}」没有任何能力提供")
        for credential in condition.credentials_all:
            if credential not in self._produced_credentials:
                self._fail(f"{where} 要求的凭据「{credential}」没有任何内容能获得")
        for nested in (*condition.any_of, *condition.none_of):
            self._check_condition(nested, where)

    def _check_effect(self, effect: Effect, where: str) -> None:
        lib = self._lib
        for item in (*effect.add_items, *effect.remove_items):
            self._check_ref(item, lib.materials, f"{where} 效果的物品")
        for faction in (*effect.faction_trust, *effect.contribution):
            self._check_ref(faction, lib.factions, f"{where} 效果的势力")
        for formula in effect.knowledge:
            self._check_ref(formula, lib.formulas, f"{where} 效果的配方")
        for project in effect.unlock_projects:
            self._check_ref(project, lib.projects, f"{where} 效果的项目")
        for pathway in effect.revoke_boons:
            self._check_ref(pathway, lib.pathways, f"{where} 效果收回的恩赐")
        refs = (
            (effect.npc, lib.npcs, "人物"),
            (effect.schedule_event, lib.events, "预约事件"),
            (effect.travel_to, lib.locations, "目的地"),
            (effect.join_faction, lib.factions, "加入势力"),
            (effect.ending, lib.endings, "结局"),
        )
        for ref, table, label in refs:
            if ref is not None:
                self._check_ref(ref, table, f"{where} 效果的{label}")
        if effect.loop is not None and effect.loop.cycles <= 0:
            self._fail(f"{where} 的环需要至少循环一次")
        if effect.add_seal is not None and not effect.add_seal.id:
            self._fail(f"{where} 的封印缺少编号")

    def _check_bonus_keys(self, bonus: dict[str, int], where: str) -> None:
        for key in bonus:
            if key not in self._lib.tags and key not in ATTRIBUTE_NAMES:
                self._fail(f"{where} 的检定修正键「{key}」不是行为标签或属性")

    def _check_ref(self, ref: str, table: Mapping[str, object], label: str) -> None:
        if ref not in table:
            self._fail(f"{label} {ref} 不存在")

    def _all_effects(self) -> Iterator[Effect]:
        lib = self._lib
        for event in lib.events.values():
            for choice in event.choices:
                for outcome in (choice.success, choice.failure):
                    if outcome is not None:
                        yield from outcome.effects
        for project in lib.projects.values():
            yield from (*project.success, *project.failure)
            for stage in project.stages:
                yield from (*stage.completion, *stage.failure)
        for perk in lib.perks.values():
            yield from perk.effects
        for npc in lib.npcs.values():
            yield from npc.on_death

    def _check_eras(self, npc: Npc, where: str) -> None:
        lib = self._lib
        previous = ""
        for era in npc.eras:
            try:
                datetime.date.fromisoformat(era.date_from)
            except ValueError:
                self._fail(f"{where} 的时期日期 {era.date_from} 不是有效日期")
                continue
            if era.date_from <= previous:
                self._fail(f"{where} 的时期须按日期升序排列")
            previous = era.date_from
            if era.location is not None:
                self._check_ref(era.location, lib.locations, f"{where} 的时期地点")
            if era.pathway is not None:
                self._check_ref(era.pathway, lib.pathways, f"{where} 的时期途径")
            if era.faction is not None:
                self._check_ref(era.faction, lib.factions, f"{where} 的时期势力")

    def _fail(self, message: str) -> None:
        self._out.append(message)
