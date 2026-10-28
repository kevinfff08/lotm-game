"""新人生：按开局设定创建角色与世界（设计第二、十一篇）。"""

from dataclasses import dataclass

from engine.assembly import Engine
from schemas.character import CharacterState
from schemas.pathways import PathwayKind
from schemas.stats import Attribute
from schemas.world_state import LogEntry, RegionState, RunState, WorldState


@dataclass(frozen=True, slots=True)
class LifeSetup:
    """玩家在开局界面做出的选择。"""

    name: str
    background: str
    location: str
    age: int
    allocation: dict[Attribute, int]
    pathway: str | None = None
    commitment: str = ""
    perks: tuple[str, ...] = ()
    seed: int = 0
    practice: bool = False
    start_date: str = ""


class LifeFactory:
    """校验开局设定并创建一局人生。"""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def problems(self, setup: LifeSetup) -> list[str]:
        """开局设定的问题；空列表表示可以开始。"""
        content = self._engine.content
        start = self._engine.config.start
        world = self._engine.config.world
        problems: list[str] = []
        if not setup.name.strip():
            problems.append("请填写姓名")
        if setup.background not in content.backgrounds:
            problems.append("出身不存在")
        location = content.locations.get(setup.location)
        if location is None or not location.starting:
            problems.append("这座城市不能作为起点")
        if setup.start_date and setup.start_date not in start.start_dates:
            problems.append("没有这个开局时间")
        if not start.age_min <= setup.age <= start.age_max:
            problems.append(f"年龄须在{start.age_min}至{start.age_max}岁之间")
        if sum(setup.allocation.values()) != start.attribute_points:
            problems.append(f"属性点须恰好分配{start.attribute_points}点")
        if any(
            v < 0 or v > start.attribute_bonus_max for v in setup.allocation.values()
        ):
            problems.append(f"单项最多追加{start.attribute_bonus_max}点")
        if setup.pathway is not None and setup.pathway not in content.pathways:
            problems.append("途径不存在")
        cost = sum(content.perks[p].cost for p in setup.perks if p in content.perks)
        if any(p not in content.perks for p in setup.perks):
            problems.append("传承优势不存在")
        if cost > world.legacy_budget or len(setup.perks) > world.legacy_max_perks:
            problems.append("超出传承预算")
        return problems

    def create(self, setup: LifeSetup) -> RunState:
        """创建一局人生；设定有问题时抛出 ValueError。"""
        problems = self.problems(setup)
        if problems:
            raise ValueError("；".join(problems))
        engine = self._engine
        content, config, calendar = engine.content, engine.config, engine.calendar
        start = calendar.day_of(setup.start_date or config.start.start_date)
        background = content.backgrounds[setup.background]
        attributes = {
            a: config.start.attribute_base
            + setup.allocation.get(a, 0)
            + background.attributes.get(a, 0)
            for a in Attribute
        }
        location = content.locations[setup.location]
        residence = location.residences[0] if location.residences else ""
        birth = calendar.add_years(start, -setup.age)
        world = WorldState(day=start, origin_day=start)
        run = RunState(
            seed=setup.seed,
            character=CharacterState(
                name=setup.name.strip(),
                background=background.id,
                birth_day=birth,
                lifespan_day=birth,
                location=location.id,
                residence=residence,
                attributes=attributes,
                life=config.start.life,
                life_max=config.start.life,
                spirituality=0,
                cash=config.start.cash,
                humanity=config.start.humanity,
                job=background.job,
                commitment=setup.commitment,
            ),
            world=world,
            practice_run=setup.practice,
        )
        source = engine.dice.source(run, "寿命")
        years = source.integer(
            config.start.lifespan_min_years, config.start.lifespan_max_years
        )
        run.character.lifespan_day = calendar.add_years(birth, years)
        run.character.spirituality = engine.derived.spirit_max(run.character)
        run.character.goal = setup.pathway
        self._seed_world(run)
        for perk in setup.perks:
            for effect in content.perks[perk].effects:
                engine.effects.apply(effect, run)
        # 开局即非凡者：标准途径为刚服下序列九魔药，外神体系为刚接受第一层恩赐
        notes: list[str] = []
        if setup.pathway is not None:
            if content.pathways[setup.pathway].kind is PathwayKind.BOON:
                notes = engine.boons.initiate(run, setup.pathway)
            else:
                notes = engine.advancement.initiate(run, setup.pathway)
            run.character.spirituality = engine.derived.spirit_max(run.character)
        run.log.append(
            LogEntry(
                day=start, text=f"{calendar.text(start)}，你在{location.name}醒来。"
            )
        )
        run.log += [LogEntry(day=start, text=note) for note in notes]
        return run

    def _seed_world(self, run: RunState) -> None:
        engine = self._engine
        reserves = engine.config.world.reserves_by_sequence
        for pathway in engine.content.pathways:
            for sequence, count in enumerate(reserves):
                if count:
                    run.world.reserves[engine.market.reserve_key(pathway, sequence)] = (
                        count
                    )
        for location in engine.content.locations.values():
            run.world.regions.setdefault(
                location.region,
                RegionState(
                    order=location.order,
                    supply=location.supply,
                    pollution=location.pollution,
                    war=location.war,
                ),
            )
