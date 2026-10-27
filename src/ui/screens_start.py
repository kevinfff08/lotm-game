"""标题与开局屏幕（设计第十二篇屏幕一）。"""

import secrets
from typing import ClassVar

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Button,
    Input,
    Label,
    OptionList,
    Select,
    SelectionList,
    Static,
)
from textual.widgets.option_list import Option

from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession
from schemas.stats import Attribute
from ui.context import UiContext
from ui.screens_detail import ArchiveScreen
from ui.screens_guide import IntroScreen
from ui.screens_main import MainScreen

TITLE_NEW = "new"
TITLE_CONTINUE = "continue"
TITLE_ARCHIVE = "archive"
TITLE_QUIT = "quit"
DEFAULT_AGE = 24
SEED_BITS = 31


def _date_label(iso: str) -> str:
    year, month, day = (int(part) for part in iso.split("-"))
    return f"开局：{year}年{month}月{day}日"


class TitleScreen(Screen[None]):
    """标题屏幕。"""

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx

    def compose(self) -> ComposeResult:
        cfg = self._ctx.config
        theme = self._ctx.theme
        with Vertical(classes="dialog"):
            yield Static(theme.frontispiece(), classes="center")
            yield Static(cfg.title, classes="title")
            yield Static(cfg.subtitle, classes="title muted")
            yield Static(theme.rule(40), classes="center")
            options = [Option("开始人生", id=TITLE_NEW)]
            if self._ctx.store.has_save():
                options.append(Option("继续人生", id=TITLE_CONTINUE))
            options += [
                Option("卷宗馆", id=TITLE_ARCHIVE),
                Option("离开", id=TITLE_QUIT),
            ]
            yield OptionList(*options, id="title-menu")
            yield Static(cfg.tagline, classes="muted")
            yield Static(cfg.disclaimer, classes="muted")

    def on_screen_resume(self) -> None:
        self.refresh(recompose=True)

    def on_option_list_option_selected(
        self, message: OptionList.OptionSelected
    ) -> None:
        choice = message.option.id
        if choice == TITLE_NEW:
            self.app.push_screen(NewLifeScreen(self._ctx))
        elif choice == TITLE_CONTINUE:
            session = GameSession(self._ctx.engine, self._ctx.store.load())
            self.app.push_screen(MainScreen(self._ctx, session))
        elif choice == TITLE_ARCHIVE:
            self.app.push_screen(ArchiveScreen(self._ctx))
        else:
            self.app.exit()


class NewLifeScreen(Screen[None]):
    """新人生设定。"""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "app.pop_screen", "返回")]

    def __init__(self, ctx: UiContext) -> None:
        super().__init__()
        self._ctx = ctx
        self._points = {a: 0 for a in Attribute}

    def compose(self) -> ComposeResult:
        content = self._ctx.engine.content
        cfg = self._ctx.engine.config.start
        with Horizontal(classes="dialog"):
            with VerticalScroll(id="newlife-form"):
                yield Static("新人生", classes="title")
                yield Input(placeholder="姓名", id="name")
                yield Select(
                    [(_date_label(d), d) for d in cfg.start_dates],
                    value=cfg.start_date,
                    allow_blank=False,
                    id="start",
                )
                yield Input(value=str(DEFAULT_AGE), placeholder="年龄", id="age")
                yield Select(
                    [
                        (b.name + "：" + b.description, b.id)
                        for b in content.backgrounds.values()
                    ],
                    prompt="出身",
                    id="background",
                )
                yield Select(
                    [(x.name, x.id) for x in content.locations.values() if x.starting],
                    prompt="城市",
                    id="city",
                )
                yield Select(
                    [
                        (f"{p.name}（{p.sequence(9).name}）：{p.theme}", p.id)
                        for p in content.pathways.values()
                    ],
                    prompt="意向途径（可不选）",
                    id="intent",
                )
                yield Input(placeholder="生活承诺，例如：照顾家人", id="commitment")
                unlocked = [
                    content.perks[p]
                    for p in sorted(self._ctx.store.archive().perks)
                    if p in content.perks
                ]
                if unlocked:
                    world = self._ctx.engine.config.world
                    yield Static(
                        f"传承优势：预算{world.legacy_budget}点，"
                        f"最多{world.legacy_max_perks}项"
                    )
                    yield SelectionList[str](
                        *[
                            (
                                f"{perk.name}（{perk.cost}点）：{perk.description}",
                                perk.id,
                            )
                            for perk in unlocked
                        ],
                        id="perks",
                    )
                yield Static(
                    f"六项属性：各自从{cfg.attribute_base}起，共有{cfg.attribute_points}点"
                    f"可以追加，单项最多{cfg.attribute_bonus_max}点；须全部分完才能开始。"
                    "体魄关乎伤病，身手关乎动作，学识关乎知识与鉴定，察觉关乎发现，"
                    "交涉关乎与人打交道，意志关乎抵御侵蚀。",
                    classes="muted",
                )
                yield Button("平均分配", id="spread")
                for attribute in Attribute:
                    with Horizontal(classes="attr-row"):
                        yield Button("－", id=f"minus-{attribute.name}")
                        yield Label(
                            self._attr_text(attribute), id=f"label-{attribute.name}"
                        )
                        yield Button("＋", id=f"plus-{attribute.name}")
                yield Static("", id="problems", classes="danger")
                yield Button("核对出身与开始", id="begin", variant="primary")
            yield Static(self._card(None), id="newlife-card", classes="panel")

    def on_select_changed(self, message: Select.Changed) -> None:
        if message.select.id == "intent":
            value = message.value
            card = self.query_one("#newlife-card", Static)
            card.update(self._card(value if isinstance(value, str) else None))

    def _card(self, pathway_id: str | None) -> str:
        theme = self._ctx.theme
        content = self._ctx.engine.content
        pathway = content.pathways.get(pathway_id or "")
        if pathway is None:
            return "\n".join(
                [
                    theme.heading("意向途径"),
                    "",
                    theme.paint("尚未选定。", "muted"),
                    theme.paint("意向只决定你最初留意的方向，", "muted"),
                    theme.paint("真正踏上哪条路，要看这一生的际遇。", "muted"),
                ]
            )
        first = pathway.sequence(9).name
        caption = [
            theme.hue(f"{pathway.name}·序列九 {first}", pathway.color, bold=True),
            "",
            escape(pathway.theme),
            "",
            theme.paint(pathway.playstyle, "muted"),
        ]
        return theme.card(pathway.id, pathway.color, caption)

    def on_button_pressed(self, message: Button.Pressed) -> None:
        button = message.button.id or ""
        if button == "begin":
            self.submit()
            return
        if button == "spread":
            self.spread()
            return
        sign, name = button.split("-", 1)
        self.adjust(Attribute[name], 1 if sign == "plus" else -1)

    def adjust(self, attribute: Attribute, delta: int) -> None:
        """增减一项属性的追加点数（受剩余点数与单项上限约束）。"""
        cfg = self._ctx.engine.config.start
        spent = sum(self._points.values())
        if delta > 0 and spent < cfg.attribute_points:
            self._points[attribute] = min(
                self._points[attribute] + 1, cfg.attribute_bonus_max
            )
        elif delta < 0:
            self._points[attribute] = max(self._points[attribute] - 1, 0)
        label = self.query_one(f"#label-{attribute.name}", Label)
        label.update(self._attr_text(attribute))

    def spread(self) -> None:
        """把追加点数平均分到六项属性。"""
        cfg = self._ctx.engine.config.start
        share, extra = divmod(cfg.attribute_points, len(Attribute))
        for index, attribute in enumerate(Attribute):
            self._points[attribute] = share + (1 if index < extra else 0)
            label = self.query_one(f"#label-{attribute.name}", Label)
            label.update(self._attr_text(attribute))

    def _attr_text(self, attribute: Attribute) -> str:
        cfg = self._ctx.engine.config.start
        left = cfg.attribute_points - sum(self._points.values())
        value = cfg.attribute_base + self._points[attribute]
        return f"{attribute.value} {value}（剩余{left}）"

    def submit(self) -> None:
        """校验并开始人生；有问题时显示在页面上。"""
        intent = self.query_one("#intent", Select).value
        background = self.query_one("#background", Select).value
        city = self.query_one("#city", Select).value
        age_text = self.query_one("#age", Input).value
        start = self.query_one("#start", Select).value
        chosen = self.query(SelectionList)
        perks = tuple(chosen.first().selected) if chosen else ()
        setup = LifeSetup(
            name=self.query_one("#name", Input).value,
            background=background if isinstance(background, str) else "",
            location=city if isinstance(city, str) else "",
            age=int(age_text) if age_text.isdigit() else 0,
            allocation=dict(self._points),
            intent=intent if isinstance(intent, str) else None,
            commitment=self.query_one("#commitment", Input).value,
            seed=secrets.randbits(SEED_BITS),
            start_date=start if isinstance(start, str) else "",
            perks=perks,
        )
        factory = LifeFactory(self._ctx.engine)
        problems = factory.problems(setup)
        if problems:
            self.query_one("#problems", Static).update("；".join(problems))
            return
        session = GameSession(self._ctx.engine, factory.create(setup))
        self._ctx.store.save(session.run)
        self.app.switch_screen(MainScreen(self._ctx, session))
        self.app.push_screen(IntroScreen(self._ctx))
