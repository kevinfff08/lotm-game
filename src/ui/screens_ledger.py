"""查阅屏幕：能力、配方、地图、项目与晋升条件（设计第十二篇主要屏幕）。"""

from typing import ClassVar

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Static

from engine.session import GameSession
from schemas.character_parts import Potion
from schemas.pathways import Aspect
from ui.context import UiContext

UNKNOWN = "原著未载"
RECENT_RECORDS = 30


class LedgerScreen(Screen[None]):
    """只读的文字查阅屏幕；子类给出标题与正文。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "app.pop_screen", "返回")]
    TITLE_TEXT = ""

    def __init__(self, ctx: UiContext, session: GameSession) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session

    def compose(self) -> ComposeResult:
        theme = self._ctx.theme
        body = self.lines() or [theme.paint("暂无记录", "muted")]
        text = "\n".join([theme.heading(self.TITLE_TEXT), theme.rule(), "", *body])
        yield VerticalScroll(Static(text), classes="panel")

    def lines(self) -> list[str]:
        """正文各行。"""
        raise NotImplementedError


class AbilitiesScreen(LedgerScreen):
    """能力：名称、作用、代价与持续条件。"""

    TITLE_TEXT = "能力"

    def lines(self) -> list[str]:
        engine = self._ctx.engine
        theme = self._ctx.theme
        character = self._session.run.character
        result: list[str] = []
        for ability in engine.abilities.owned(character):
            result.append(theme.paint(ability.name, "focus"))
            result.append(escape(f"  {ability.description}"))
            costs = []
            if ability.spirituality_cost:
                costs.append(f"灵性{ability.spirituality_cost}")
            if ability.cooldown_days:
                costs.append(f"冷却{ability.cooldown_days}日")
            if costs:
                result.append("  代价：" + "，".join(costs))
            if ability.limits:
                result.append(escape(f"  限制：{ability.limits}"))
            if ability.revivals:
                times = "不限" if ability.revivals < 0 else f"{ability.revivals}次"
                result.append(f"  复生：{times}")
            for stat, value in ability.derived.items():
                result.append(f"  {stat}：{value:+d}")
        for portion in character.absorbed:
            sequence = engine.content.sequence(portion.pathway, portion.sequence)
            if Aspect.ABILITIES in sequence.unknown:
                result.append(theme.paint(f"{sequence.name}：能力{UNKNOWN}", "unknown"))
        return result


class FormulasScreen(LedgerScreen):
    """配方：主材料、辅材、仪式与持有情况。"""

    TITLE_TEXT = "配方"

    def lines(self) -> list[str]:
        engine = self._ctx.engine
        theme = self._ctx.theme
        character = self._session.run.character
        content = engine.content
        result: list[str] = []
        for formula_id, stage in character.formulas.items():
            formula = content.formulas[formula_id]
            name = content.sequence(formula.pathway, formula.sequence).name
            result.append(theme.paint(f"{name}（{stage.value}）", "focus"))
            for label, parts in (("主材料", formula.main), ("辅材", formula.auxiliary)):
                if not parts:
                    result.append(f"  {label}：{UNKNOWN}")
                    continue
                for item, count in parts.items():
                    held = character.items.get(item, 0)
                    result.append(
                        f"  {label}：{content.materials[item].name} ×{count}"
                        f"（持有{held}）"
                    )
            ritual = content.sequence(formula.pathway, formula.sequence).ritual
            if ritual is not None and ritual in content.projects:
                progress = character.projects.get(ritual)
                status = progress.status if progress else "尚未发现"
                result.append(f"  仪式：{content.projects[ritual].name}（{status}）")
            elif formula.ritual:
                result.append(escape(f"  仪式：{formula.ritual}"))
            if formula.note:
                result.append(theme.paint(f"  {formula.note}", "muted"))
        return result


class MapScreen(LedgerScreen):
    """地图：当前地点、地区状态与通路。"""

    TITLE_TEXT = "地图"

    def lines(self) -> list[str]:
        engine = self._ctx.engine
        theme = self._ctx.theme
        run = self._session.run
        here = engine.content.locations[run.character.location]
        result = [
            theme.paint(f"{here.name}（{here.region}）", "focus"),
            escape(here.description),
        ]
        state = run.world.regions.get(here.region)
        if state is not None:
            result.append(
                f"秩序{state.order}  供应{state.supply}  "
                f"污染{state.pollution}  战争{state.war}"
            )
        result += ["", theme.heading("通路")]
        for destination in engine.travel.destinations(run):
            line = (
                f"  {destination.name}：{destination.mode}，{destination.days}日，"
                f"{destination.cost}便士"
            )
            if destination.reasons:
                result.append(escape(line))
                result.append(
                    theme.paint("    阻碍：" + "；".join(destination.reasons), "muted")
                )
            else:
                result.append(escape(line))
        return result


class ProjectsScreen(LedgerScreen):
    """项目：阶段、进度与当前阻碍。"""

    TITLE_TEXT = "项目"

    def lines(self) -> list[str]:
        engine = self._ctx.engine
        theme = self._ctx.theme
        run = self._session.run
        content = engine.content
        result: list[str] = []
        for project_id, progress in run.character.projects.items():
            template = content.projects[project_id]
            stage = template.stages[min(progress.stage, len(template.stages) - 1)]
            result.append(
                theme.paint(f"{template.name}（{template.category.value}）", "focus")
            )
            result.append(
                f"  状态：{progress.status}；阶段{progress.stage + 1}/"
                f"{len(template.stages)}：{stage.name}，已进行{progress.days}/{stage.days}日"
            )
            blockers = engine.projects.blockers(run, project_id)
            if blockers:
                result.append(theme.paint("  阻碍：" + "；".join(blockers), "muted"))
        return result


class CausalityScreen(LedgerScreen):
    """特殊因果：命运片段、替身、环、体内封印与记录。"""

    TITLE_TEXT = "特殊因果"

    def lines(self) -> list[str]:
        engine = self._ctx.engine
        theme = self._ctx.theme
        character = self._session.run.character
        state = character.causality
        keeper = engine.causality
        result = [
            f"命运片段：{state.fragments}/{keeper.fragment_cap(character)}",
            f"可用替身：{state.doubles}",
        ]
        loop = state.loop
        if loop is not None:
            result.append(escape(f"环：「{loop.name}」，余{loop.cycles_left}次"))
        for seal in state.seals.values():
            result.append(escape(f"封印：「{seal.name}」"))
        if state.records:
            result += ["", theme.heading("记录")]
            for record in state.records[-RECENT_RECORDS:]:
                date = engine.calendar.text(record.day)
                result.append(escape(f"  {date}［{record.kind}］{record.text}"))
        return result


class AdvancementScreen(LedgerScreen):
    """晋升：下一序列的配方、材料、仪式与此刻服药的风险构成。"""

    TITLE_TEXT = "晋升条件"

    def lines(self) -> list[str]:
        engine = self._ctx.engine
        theme = self._ctx.theme
        run = self._session.run
        character = run.character
        content = engine.content
        if character.pathway is None or character.sequence is None:
            return [theme.paint("尚未成为非凡者", "muted")]
        target = character.sequence - 1
        if target < 0:
            return [theme.paint("已在本途径的最高序列", "muted")]
        sequence = content.sequence(character.pathway, target)
        formula = content.formulas.get(sequence.formula)
        pathway = content.pathways[character.pathway]
        result = [theme.card(pathway.id, pathway.color, []), ""]
        result.append(theme.paint(f"目标：{sequence.name}（序列{target}）", "focus"))
        stage = character.formulas.get(sequence.formula)
        result.append(f"配方：{stage.value if stage else '尚未取得'}")
        if formula is not None:
            for item, count in {**formula.main, **formula.auxiliary}.items():
                held = character.items.get(item, 0)
                result.append(
                    f"  {content.materials[item].name} ×{count}（持有{held}）"
                )
        if sequence.ritual is not None and sequence.ritual in content.projects:
            progress = character.projects.get(sequence.ritual)
            status = progress.status if progress else "尚未发现"
            result.append(f"仪式：{content.projects[sequence.ritual].name}（{status}）")
        elif Aspect.RITUAL in sequence.unknown:
            result.append(f"仪式：{UNKNOWN}，按通用晋升结算")
        potion = Potion(
            formula=sequence.formula,
            pathway=character.pathway,
            sequence=target,
            brewed_day=run.world.day,
        )
        report = engine.advancement.assess(run, potion)
        result += ["", theme.heading("若此刻服下")]
        for label, value in report.lines:
            result.append(f"  {label}：{value:+d}")
        result.append(f"  失败万分点：{report.total}")
        for blocker in report.blockers:
            result.append(theme.paint(f"  阻碍：{blocker}", "danger"))
        return result
