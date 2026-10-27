"""主界面：常驻状态、行动入口、行动或事件选项、侧栏（设计第十二篇屏幕二、三）。"""

from typing import ClassVar

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, OptionList, Static
from textual.widgets.option_list import Option

from engine.catalog import ActionId, ActionOption, Entry
from engine.session import GameSession, Phase, StepReport
from ui.context import UiContext
from ui.emblems import emblem
from ui.screens_detail import (
    ArchiveScreen,
    CharacterScreen,
    DrinkConfirmScreen,
    EndingScreen,
    LogScreen,
    MarketScreen,
    NotesScreen,
)
from ui.screens_guide import GuideScreen
from ui.screens_ledger import (
    AbilitiesScreen,
    AdvancementScreen,
    CausalityScreen,
    FormulasScreen,
    LedgerScreen,
    MapScreen,
    ProjectsScreen,
)

VIEW_CHARACTER = "人物"
LEDGERS: dict[str, type[LedgerScreen]] = {
    "能力": AbilitiesScreen,
    "配方": FormulasScreen,
    "晋升条件": AdvancementScreen,
    "项目": ProjectsScreen,
    "地图": MapScreen,
    "特殊因果": CausalityScreen,
}
VIEW_NOTES = "笔记"
VIEW_GUIDE = "说明"
VIEW_LOG = "人生记录"
VIEW_ARCHIVE = "卷宗馆"
VIEW_QUIT = "保存并返回"
PAGES = (
    VIEW_CHARACTER,
    *LEDGERS,
    VIEW_NOTES,
    VIEW_LOG,
    VIEW_ARCHIVE,
    VIEW_GUIDE,
    VIEW_QUIT,
)
PENCE_PER_SHILLING = 12


class MainScreen(Screen[None]):
    """一局人生的主界面。"""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("1", "pick(0)", "选项一", show=False),
        Binding("2", "pick(1)", "选项二", show=False),
        Binding("3", "pick(2)", "选项三", show=False),
        Binding("4", "pick(3)", "选项四", show=False),
        Binding("s", "toggle_stable", "稳定文本"),
        Binding("question_mark", "guide", "说明"),
        Binding("escape", "save_quit", "保存并返回"),
    ]

    def __init__(self, ctx: UiContext, session: GameSession) -> None:
        super().__init__()
        self._ctx = ctx
        self._session = session
        self._entry = Entry.LIFE
        self._options: list[ActionOption] = []
        self._selected: ActionOption | None = None
        self._last: list[str] = []

    @property
    def session(self) -> GameSession:
        """本界面驱动的会话。"""
        return self._session

    def perform(self, option: ActionOption, days: int) -> None:
        """执行一个行动选项（与点击按钮相同）。"""
        self._start(option, days)

    def compose(self) -> ComposeResult:
        yield Static("", id="header")
        yield Static("", id="status")
        with Horizontal(id="body"):
            entries = [Option(e.value, id=e.value) for e in Entry]
            entries += [Option(p, id=p) for p in PAGES]
            yield OptionList(*entries, id="entries")
            with Vertical(id="center"):
                yield Static("", id="narrative", classes="panel")
                yield OptionList(id="choices")
                with Horizontal(id="lengths"):
                    yield Button("进行 1 日", id="len-1")
                    yield Button("连续 7 日", id="len-7")
                    yield Button("连续 30 日", id="len-30")
            yield Static("", id="sidebar", classes="panel")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh()
        self._after_step(StepReport())

    def on_option_list_option_selected(
        self, message: OptionList.OptionSelected
    ) -> None:
        if message.option_list.id == "entries":
            self.open_entry(message.option.id or "")
        elif message.option_list.id == "choices":
            self._pick(message.option_index)

    def on_option_list_option_highlighted(
        self, message: OptionList.OptionHighlighted
    ) -> None:
        if message.option_list.id == "choices" and self._session.phase is Phase.IDLE:
            index = message.option_index
            self._selected = (
                self._options[index] if index < len(self._options) else None
            )
            self._show_lengths()

    def on_button_pressed(self, message: Button.Pressed) -> None:
        button = message.button.id or ""
        if button.startswith("len-") and self._selected is not None:
            self._start(self._selected, int(button[4:]))

    def action_pick(self, index: int) -> None:
        if self._session.phase is Phase.EVENT:
            self._pick(index)

    def action_guide(self) -> None:
        self.app.push_screen(GuideScreen(self._ctx))

    def action_toggle_stable(self) -> None:
        self._ctx.stable_text = not self._ctx.stable_text
        self._refresh()

    def action_save_quit(self) -> None:
        self._ctx.store.save(self._session.run)
        self.app.pop_screen()

    def open_entry(self, entry: str) -> None:
        """打开左侧入口（行动类别或查阅页面）。"""
        if entry == VIEW_CHARACTER:
            self.app.push_screen(CharacterScreen(self._ctx, self._session))
        elif entry in LEDGERS:
            self.app.push_screen(LEDGERS[entry](self._ctx, self._session))
        elif entry == VIEW_NOTES:
            self.app.push_screen(NotesScreen(self._ctx, self._session), self._review)
        elif entry == VIEW_LOG:
            self.app.push_screen(LogScreen(self._ctx, self._session))
        elif entry == VIEW_ARCHIVE:
            self.app.push_screen(ArchiveScreen(self._ctx))
        elif entry == VIEW_GUIDE:
            self.action_guide()
        elif entry == VIEW_QUIT:
            self.action_save_quit()
        else:
            self._entry = Entry(entry)
            self._refresh()
            self.query_one("#choices", OptionList).focus()

    def _review(self, detail: str | None) -> None:
        if detail is None or self._session.phase is not Phase.IDLE:
            return
        option = next(o for o in self._session.actions() if o.action is ActionId.REVIEW)
        self._run(lambda: self._session.start(option, 1, detail))

    def _pick(self, index: int) -> None:
        if self._session.phase is Phase.EVENT:
            views = self._session.choice_views()
            if index < len(views) and views[index].available:
                self._run(lambda: self._session.choose(index))
            return
        if self._session.phase is Phase.IDLE and index < len(self._options):
            self._start(self._options[index], 1)

    def _start(self, option: ActionOption, days: int) -> None:
        if option.reasons:
            self._last = ["无法进行：" + "；".join(option.reasons)]
            self._refresh()
            return
        if option.action is ActionId.REVIEW:
            self.app.push_screen(NotesScreen(self._ctx, self._session), self._review)
            return
        if option.action is ActionId.DRINK and option.target is not None:
            potion = self._session.run.character.potions[int(option.target)]
            report = self._ctx.engine.advancement.assess(self._session.run, potion)
            name = self._ctx.engine.content.sequence(
                potion.pathway, potion.sequence
            ).name
            self.app.push_screen(
                DrinkConfirmScreen(self._ctx, f"服用{name}魔药", report),
                lambda ok: (
                    self._run(lambda: self._session.start(option, 1)) if ok else None
                ),
            )
            return
        if days not in option.lengths:
            days = option.lengths[0]
        self._run(lambda: self._session.start(option, days))

    def _run(self, step: object) -> None:
        assert callable(step)
        try:
            report = step()
        except ValueError as error:
            self._last = [str(error)]
            self._refresh()
            return
        assert isinstance(report, StepReport)
        self._after_step(report)

    def _after_step(self, report: StepReport) -> None:
        notes = list(report.notes)
        if report.outcome is not None:
            outcome = report.outcome
            notes = [outcome.text, *outcome.notes, *notes]
            if outcome.acting.echo:
                notes.append(f"[回响] {outcome.acting.echo}")
        self._last = notes or self._last
        session = self._session
        if session.phase is Phase.ENDED:
            self.app.switch_screen(EndingScreen(self._ctx, session, notes))
            return
        self._ctx.store.save(session.run)
        if session.phase is Phase.MARKET:
            self.app.push_screen(MarketScreen(self._ctx, session), self._market_done)
        self._refresh()

    def _market_done(self, _: None) -> None:
        self._after_step(self._session.finish_market())

    def _refresh(self) -> None:
        self._render_status()
        self._render_center()
        self._render_sidebar()

    def _render_status(self) -> None:
        engine = self._ctx.engine
        theme = self._ctx.theme
        run = self._session.run
        c = run.character
        place = engine.content.locations[c.location].name
        age = engine.calendar.full_years(c.birth_day, run.world.day)
        identity = "凡人"
        if c.pathway is not None and c.sequence is not None:
            pathway = engine.content.pathways[c.pathway]
            seq = engine.content.sequence(c.pathway, c.sequence).name
            identity = theme.hue(
                f"{pathway.glyph} {seq}·序列{c.sequence}", pathway.color, bold=True
            )
        header = (
            f"{engine.calendar.text(run.world.day)} · {place} · {age}岁 · {identity}"
        )
        self.query_one("#header", Static).update(header)
        stage = engine.derived.control_stage_name(c)
        role = "safe" if engine.derived.control_stage(c) == 0 else "danger"
        digestion = ""
        pending = [p for p in c.absorbed if p.progress < engine.config.digestion.full]
        if pending:
            digestion = "  消化：" + engine.derived.digestion_text(pending[-1].progress)
        life_max = engine.derived.life_max(c)
        spirit_max = engine.derived.spirit_max(c)
        line1 = (
            f"生命 {c.life}/{life_max}   "
            f"灵性 {c.spirituality}/{spirit_max}   疲劳 {c.fatigue}"
        )
        line2 = f"失控：{theme.paint(stage, role)}{digestion}"
        boons = []
        for pathway_id, contract in engine.boons.active(c).items():
            pathway = engine.content.pathways[pathway_id]
            level = engine.content.sequence(pathway_id, contract.level).name
            adapted = engine.derived.digestion_text(contract.adaptation)
            focus = "◆" if c.focus == pathway_id else ""
            label = f"{focus}{pathway.name}·{level}（{adapted}）"
            boons.append(theme.hue(label, pathway.color))
        line3 = ("恩赐：" + "  ".join(boons)) if boons else ""
        self.query_one("#status", Static).update(f"{line1}\n{line2}\n{line3}")

    def _render_center(self) -> None:
        engine = self._ctx.engine
        theme = self._ctx.theme
        session = self._session
        narrative = self.query_one("#narrative", Static)
        menu = self.query_one("#choices", OptionList)
        menu.clear_options()
        stage = engine.derived.control_stage(session.run.character)
        seed = session.run.world.day + session.run.seed
        event = session.current_event()
        lengths = self.query_one("#lengths", Horizontal)
        if event is not None:
            lengths.display = False
            text = self._ctx.distorter.apply(
                event.text, stage, seed, self._ctx.stable_text
            )
            narrative.update(f"{theme.paint(event.title, 'focus')}\n{text}")
            for view in session.choice_views():
                label = f"{view.index + 1}  {view.text}"
                extras = [view.cost] if view.cost else []
                if view.percent is not None:
                    extras.append(f"成功约{view.percent}%")
                if view.risk:
                    extras.append(view.risk)
                if view.lethal:
                    extras.append("[可能致命]")
                if extras:
                    label += "  〔" + "，".join(extras) + "〕"
                if not view.available:
                    label += "  （" + "；".join(view.reasons) + "）"
                menu.add_option(Option(label, disabled=not view.available))
            return
        lengths.display = True
        recent = self._ctx.distorter.apply(
            "\n".join(self._last), stage, seed, self._ctx.stable_text
        )
        heading = theme.heading(self._entry.value)
        if self._entry is Entry.PATHWAY and session.run.character.sequence is None:
            hint = escape(self._ctx.config.guide.mortal_hint.strip())
            recent = f"{theme.paint(hint, 'muted')}\n\n{recent}" if recent else hint
        narrative.update(f"{heading}\n{recent}")
        self._options = [o for o in session.actions() if o.entry is self._entry]
        for option in self._options:
            label = option.label
            if option.reasons:
                label += "  （" + "；".join(option.reasons) + "）"
            menu.add_option(Option(label))
        if not self._options:
            menu.add_option(Option("这里暂时没有可做的事", disabled=True))
        self._selected = self._options[0] if self._options else None
        self._show_lengths()

    def _show_lengths(self) -> None:
        option = self._selected
        for days in (1, 7, 30):
            button = self.query_one(f"#len-{days}", Button)
            button.disabled = (
                option is None or days not in option.lengths or bool(option.reasons)
            )

    def _render_sidebar(self) -> None:
        engine = self._ctx.engine
        theme = self._ctx.theme
        run = self._session.run
        c = run.character
        pounds, rest = divmod(c.cash, engine.config.economy.pence_per_pound)
        shillings, pence = divmod(rest, PENCE_PER_SHILLING)
        lines = []
        if c.pathway is not None:
            pathway = engine.content.pathways[c.pathway]
            lines += [
                theme.hue(row, pathway.color) for row in emblem(pathway.id, 16, 8)
            ]
            lines.append("")
        lines += [theme.heading("现金"), f"£{pounds} {shillings}s {pence}d", ""]
        if c.goal:
            goal = (
                engine.content.pathways[c.goal].name
                if c.goal in engine.content.pathways
                else c.goal
            )
            lines += [theme.heading("近期目标"), goal, ""]
        if c.potions:
            lines.append(theme.paint("未服用的魔药", "warn"))
            lines += [
                engine.content.sequence(p.pathway, p.sequence).name for p in c.potions
            ]
            lines.append("")
        lines.append(theme.heading("最近"))
        lines += [f"· {entry.text}" for entry in run.log[-self._ctx.config.log_lines :]]
        self.query_one("#sidebar", Static).update("\n".join(lines))
