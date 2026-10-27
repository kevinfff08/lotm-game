"""详细页：卷宗馆、人物、笔记复盘、交易、服药确认、人生记录与终章。"""

from typing import ClassVar

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, OptionList, Static
from textual.widgets.option_list import Option

from engine.advancement import RiskReport
from engine.codex import AWARENESS_NAMES, CATEGORIES, Awareness
from engine.session import GameSession
from foundation.random_source import RandomSource
from schemas.archive import LifeRecord
from schemas.character_parts import RuleStage
from schemas.pathways import Aspect, PathwayKind
from ui.context import UiContext

NO_CHANGE = "无"

RISK_BAND = 500
PERCENT_POINT = 100


class ArchiveScreen(Screen[None]):
    """卷宗馆：跨局图鉴、结局与人生记录。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "app.pop_screen", "返回")]

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx

    def compose(self) -> ComposeResult:
        archive = self._ctx.store.archive()
        content = self._ctx.engine.content
        theme = self._ctx.theme
        lines = [theme.heading("卷宗馆"), ""]
        lines.append(f"已结束的人生：{len(archive.lives)}")
        for record in archive.lives[-10:]:
            tag = "（练习）" if record.practice else ""
            lines.append(f"  · {record.epitaph} {record.ending}{tag}")
        lines += ["", theme.heading("途径")]
        order = {kind: index for index, kind in enumerate(PathwayKind)}
        listed = sorted(content.pathways.values(), key=lambda p: order[p.kind])
        for pathway in listed:
            reached = [
                s
                for s in pathway.sequences
                if f"{pathway.id}:{s.number}" in archive.sequences
            ]
            names = "、".join(s.name for s in reached) or theme.paint(
                "未曾踏足", "muted"
            )
            lines.append(
                theme.hue(f"{pathway.glyph} {pathway.name}", pathway.color)
                + f"  {names}"
            )
        lines += ["", theme.heading("结局")]
        for ending in content.endings.values():
            count = archive.endings.get(ending.id, 0)
            label = ending.name if count else "？？？"
            lines.append(f"  {label} ×{count}" if count else f"  {label}")
        codex = self._ctx.engine.codex
        for category in CATEGORIES:
            entries = archive.codex.get(category, {})
            lines += ["", theme.heading(f"{category}（{len(entries)}）")]
            if not entries:
                lines.append(theme.paint("  尚无记录", "muted"))
            for key, level in sorted(entries.items()):
                name = escape(codex.name(category, key))
                lines.append(f"  {name}：{AWARENESS_NAMES[Awareness(level)]}")
        yield VerticalScroll(Static("\n".join(lines)), classes="panel")


class CharacterScreen(Screen[None]):
    """人物与能力。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "app.pop_screen", "返回")]

    def __init__(self, ctx: UiContext, session: GameSession) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session

    def compose(self) -> ComposeResult:
        yield VerticalScroll(Static(self._text()), classes="panel")

    def _text(self) -> str:
        engine = self._ctx.engine
        theme = self._ctx.theme
        run = self._session.run
        c = run.character
        age = engine.calendar.full_years(c.birth_day, run.world.day)
        lines = []
        if c.pathway is not None and c.sequence is not None:
            pathway = engine.content.pathways[c.pathway]
            sequence = engine.content.sequence(c.pathway, c.sequence).name
            caption = [theme.hue(f"{pathway.name}·{sequence}", pathway.color, True)]
            lines += [theme.card(pathway.id, pathway.color, caption), ""]
        lines += [theme.paint(f"{c.name}，{age}岁", "focus")]
        lines.append(
            "属性："
            + "  ".join(
                f"{a.value}{engine.derived.attribute(c, a)}" for a in c.attributes
            )
        )
        lines.append(f"人性 {c.humanity}   沉溺 {c.indulgence}   疲劳 {c.fatigue}")
        changes = []
        for portion in c.absorbed:
            held = engine.content.sequence(portion.pathway, portion.sequence)
            if held.body_change and held.body_change != NO_CHANGE:
                changes.append(f"  {held.name}：{held.body_change}")
        if changes:
            lines += ["", theme.heading("身体变化"), *(escape(x) for x in changes)]
        if c.history:
            names = []
            for entry in c.history:
                owner, number = entry.split(":")
                names.append(
                    engine.content.pathways[owner].name
                    + "·"
                    + engine.content.sequence(owner, int(number)).name
                )
            lines.append("途径履历：" + " → ".join(names))
        lines += ["", theme.heading("能力")]
        for ability in engine.abilities.owned(c) or []:
            lines.append(f"  {ability.name}：{ability.description}")
        for portion in c.absorbed:
            seq = engine.content.sequence(portion.pathway, portion.sequence)
            if Aspect.ABILITIES in seq.unknown:
                note = f"  {seq.name}：能力原著未载"
                lines.append(theme.paint(note, "unknown"))
        if not c.absorbed:
            lines.append(theme.paint("  尚无非凡能力", "muted"))
        lines += ["", theme.heading("恩赐")]
        for pathway_id, contract in c.boons.items():
            system = engine.content.pathways[pathway_id]
            level = engine.content.sequence(pathway_id, contract.level).name
            adapted = engine.derived.digestion_text(contract.adaptation)
            skipped = "，越级" if contract.skipped else ""
            until = (
                f"，神性授予至{engine.calendar.text(contract.expires_day)}"
                if contract.expires_day
                else ""
            )
            lines.append(
                f"  {system.name}（{system.provider}）：{level}，{contract.status}，"
                f"熟练度：{adapted}{skipped}{until}"
            )
        if not c.boons:
            lines.append(theme.paint("  没有任何外神的授予", "muted"))
        lines += ["", theme.heading("势力")]
        for faction_id, m in c.factions.items():
            faction = engine.content.factions[faction_id]
            role = faction.rank_titles[m.rank] if m.member else "非成员"
            lines.append(
                f"  {faction.name}：{role}，信任{m.trust}，可用贡献{m.available}"
            )
        lines += ["", theme.heading("人物")]
        for npc_id, r in c.relations.items():
            lines.append(
                f"  {engine.content.npcs[npc_id].name}："
                f"亲近{r.closeness} 信任{r.trust} 戒心{r.suspicion}"
            )
        lines += ["", theme.heading("随身物品")]
        for item, count in c.items.items():
            lines.append(f"  {engine.content.materials[item].name} ×{count}")
        for potion in c.potions:
            lines.append(
                "  魔药："
                + engine.content.sequence(potion.pathway, potion.sequence).name
            )
        lines += ["", theme.heading("配方")]
        for formula_id, stage in c.formulas.items():
            formula = engine.content.formulas[formula_id]
            lines.append(
                "  "
                + engine.content.sequence(formula.pathway, formula.sequence).name
                + f"：{stage.value}"
            )
        if c.clues:
            lines += [
                "",
                theme.heading("线索"),
                *(f"  {clue}" for clue in c.clues),
            ]
        return "\n".join(lines)


class NotesScreen(ModalScreen[str | None]):
    """私人笔记：守则猜想与复盘。返回"守则编号::所选解释"。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "返回")]

    def __init__(self, ctx: UiContext, session: GameSession) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session
        self._rule: str | None = None

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(self._ctx.theme.heading("私人笔记"))
            yield Static("选择一条猜想复盘（耗时一日）", classes="muted")
            yield OptionList(*self._rule_options(), id="notes")

    def _rule_options(self) -> list[Option]:
        engine = self._ctx.engine
        c = self._session.run.character
        options: list[Option] = []
        if c.pathway is None or c.sequence is None:
            return [Option("你还不是非凡者", disabled=True)]
        for index, rule in enumerate(
            engine.content.sequence(c.pathway, c.sequence).rules, start=1
        ):
            known = c.rules.get(rule.id)
            if known is None or known.stage is RuleStage.UNKNOWN:
                options.append(Option(f"守则{index}：尚无线索", disabled=True))
                continue
            text = (
                rule.meaning
                if known.stage is RuleStage.VERIFIED
                else (rule.hint or "一种模糊的感觉")
            )
            label = f"[{known.stage.value}] {text}（证据{len(known.clusters)}）"
            options.append(
                Option(label, id=rule.id, disabled=known.stage is RuleStage.VERIFIED)
            )
        return options

    def on_option_list_option_selected(
        self, message: OptionList.OptionSelected
    ) -> None:
        option_id = message.option.id
        if option_id is None:
            return
        if self._rule is None:
            self._rule = option_id
            self._show_explanations(option_id)
        else:
            self.dismiss(f"{self._rule}::{message.option.prompt}")

    def _show_explanations(self, rule_id: str) -> None:
        engine = self._ctx.engine
        c = self._session.run.character
        assert c.pathway is not None and c.sequence is not None
        rule = next(
            r
            for r in engine.content.sequence(c.pathway, c.sequence).rules
            if r.id == rule_id
        )
        source = RandomSource(self._session.run.seed).derive(rule_id)
        texts = source.shuffled([rule.meaning, *rule.guess_options])
        menu = self.query_one("#notes", OptionList)
        menu.clear_options()
        menu.add_options([Option(text, id=f"e{i}") for i, text in enumerate(texts)])

    def action_cancel(self) -> None:
        self.dismiss(None)


class MarketScreen(ModalScreen[None]):
    """黑市：购买与出售。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "close", "结束交易")]

    def __init__(self, ctx: UiContext, session: GameSession) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static("黑市", classes="title")
            yield Static("", id="market-cash")
            yield OptionList(id="market")
            yield Static("", id="market-note", classes="muted")
            yield Button("结束交易", id="close")

    def on_mount(self) -> None:
        self._refresh()

    def _refresh(self) -> None:
        run = self._session.run
        engine = self._ctx.engine
        self.query_one("#market-cash", Static).update(f"现金：{run.character.cash}便士")
        menu = self.query_one("#market", OptionList)
        menu.clear_options()
        for i, offer in enumerate(self._session.market_offers()):
            menu.add_option(
                Option(f"买入 {offer.name}  {offer.price}便士", id=f"buy{i}")
            )
        for item in run.character.items:
            material = engine.content.materials[item]
            if material.tradable:
                menu.add_option(Option(f"卖出 {material.name}", id=f"sell:{item}"))
        if not menu.option_count:
            menu.add_option(Option("今天没有可做的交易", disabled=True))

    def on_option_list_option_selected(
        self, message: OptionList.OptionSelected
    ) -> None:
        option_id = message.option.id or ""
        if option_id.startswith("buy"):
            offer = self._session.market_offers()[int(option_id[3:])]
            notes = self._session.buy(offer)
        else:
            notes = self._session.sell(option_id.split(":", 1)[1])
        self.query_one("#market-note", Static).update("；".join(notes))
        self._refresh()

    def on_button_pressed(self, message: Button.Pressed) -> None:
        self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class DrinkConfirmScreen(ModalScreen[bool]):
    """服药最终确认：默认焦点在"返回检查"。"""

    def __init__(self, ctx: UiContext, title: str, report: RiskReport) -> None:
        super().__init__()
        self._ctx = ctx
        self._title = title
        self._report = report

    def compose(self) -> ComposeResult:
        theme = self._ctx.theme
        report = self._report
        lines = [theme.heading(self._title), ""]
        for blocker in report.blockers:
            lines.append(theme.paint(f"[无法服用] {blocker}", "danger"))
        for label, value in report.lines:
            role, effect = ("safe", "减轻风险") if value < 0 else ("warn", "加重风险")
            lines.append(theme.paint(f"· {label}（{effect}）", role))
        low = max(report.total - RISK_BAND, 0) // PERCENT_POINT
        high = (report.total + RISK_BAND) // PERCENT_POINT
        lines += [
            "",
            theme.paint(f"你估计失败的可能约在百分之{low}至{high}之间。", "danger"),
        ]
        lines.append("服用后不能撤销。")
        with Vertical(classes="dialog"):
            yield Static("\n".join(lines))
            with Horizontal():
                yield Button("返回检查", id="back")
                yield Button(
                    "服下", id="drink", variant="error", disabled=bool(report.blockers)
                )

    def on_mount(self) -> None:
        self.query_one("#back", Button).focus()

    def on_button_pressed(self, message: Button.Pressed) -> None:
        self.dismiss(message.button.id == "drink")


class LogScreen(Screen[None]):
    """人生记录。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "app.pop_screen", "返回")]

    def __init__(self, ctx: UiContext, session: GameSession) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session

    def compose(self) -> ComposeResult:
        calendar = self._ctx.engine.calendar
        theme = self._ctx.theme
        lines = [theme.heading("人生记录"), theme.rule(), ""]
        lines += [
            f"{calendar.text(e.day)}  {escape(e.text)}" for e in self._session.run.log
        ]
        yield VerticalScroll(Static("\n".join(lines)), classes="panel")


class EndingScreen(Screen[None]):
    """人生终章：登记卷宗并返回标题。"""

    def __init__(self, ctx: UiContext, session: GameSession, notes: list[str]) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session
        self._notes = notes

    def compose(self) -> ComposeResult:
        engine = self._ctx.engine
        run = self._session.run
        ending = engine.endings.ending(run)
        epitaph = engine.endings.epitaph(run)
        unlocked = {
            p.id
            for p in engine.content.perks.values()
            if p.unlock_flag in run.character.flags
        }
        peak = "凡人"
        if run.character.pathway and run.character.sequence is not None:
            peak = engine.content.sequence(
                run.character.pathway, run.character.sequence
            ).name
        record = LifeRecord(
            run.character.name, ending.name, epitaph, peak, run.practice_run
        )
        self._ctx.store.record_life(run, record, unlocked, engine.codex.collect(run))
        self._ctx.store.clear_save()
        theme = self._ctx.theme
        lines = []
        character = run.character
        if character.pathway is not None:
            pathway = engine.content.pathways[character.pathway]
            lines += [theme.card(pathway.id, pathway.color, []), ""]
        lines += [
            theme.paint(f"人生终章：{ending.name}", "focus"),
            theme.rule(40),
            "",
            escape(ending.text),
            "",
            escape(epitaph),
        ]
        lines += ["", *self._notes[-5:]]
        if unlocked:
            names = "、".join(engine.content.perks[p].name for p in unlocked)
            lines += ["", theme.paint(f"新的传承资格：{names}", "safe")]
        with Vertical(classes="dialog"):
            yield Static("\n".join(lines))
            yield Button("回到卷宗馆之外", id="title")

    def on_button_pressed(self, message: Button.Pressed) -> None:
        self.app.pop_screen()
