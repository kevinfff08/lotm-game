"""窗口界面的展示层：把会话与卷宗整理成页面直接渲染的数据（设计第十二篇）。

不依赖任何窗口库；页面通过 bridge 调用这里的方法，返回值只含可序列化的
字符串、数字、布尔、列表与字典。
"""

import base64
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from engine.assembly import Engine
from engine.catalog import ActionId, ActionOption, Entry
from engine.codex import AWARENESS_NAMES, CATEGORIES, Awareness
from engine.genesis import LifeFactory, LifeSetup
from engine.projects import ACTIVE, DISCOVERED, PAUSED, PENDING
from engine.session import GameSession, Phase, StepReport
from foundation.random_source import RandomSource
from gui.distortion import NarrativeDistorter
from persistence.stores import GameStore
from schemas.archive import LifeRecord
from schemas.character_parts import Potion, RuleStage
from schemas.config_ui import UiConfig
from schemas.pathways import Aspect, Pathway, PathwayKind
from schemas.stats import Attribute

View = dict[str, object]
Block = dict[str, object]
PENCE_PER_SHILLING = 12
UNKNOWN = "原著未载"
NO_CHANGE = "无"
RECENT_RECORDS = 30
RISK_BAND = 500
PERCENT_POINT = 100
DEFAULT_AGE = 24
SEED_BITS = 31
WEB_ROOT = Path(__file__).resolve().parent / "web"
PATHWAY_IMAGES = "assets/pathways"
# 印章文字的总宽度（按名称字数均分为字号）
SEAL_FONT = 120
PAGES = (
    "人物",
    "能力",
    "配方",
    "晋升条件",
    "线索板",
    "地图",
    "特殊因果",
    "人生记录",
    "卷宗馆",
    "说明",
)


def heading(text: str) -> Block:
    """小标题块。"""
    return {"kind": "heading", "text": text}


def line(text: str, tone: str = "text") -> Block:
    """正文行；tone 为 text、muted、safe、warn、danger、unknown、focus。"""
    return {"kind": "line", "text": text, "tone": tone}


@dataclass(slots=True)
class Presenter:
    """一次运行中的界面状态：当前会话、入口与最近的叙述。"""

    engine: Engine
    store: GameStore
    config: UiConfig
    session: GameSession | None = None
    entry: Entry = Entry.CASES
    last: list[str] = field(default_factory=list)
    stable_text: bool = False
    _distorter: NarrativeDistorter | None = None

    @property
    def distorter(self) -> NarrativeDistorter:
        """叙述异化器。"""
        if self._distorter is None:
            self._distorter = NarrativeDistorter(self.config)
        return self._distorter

    # ── 标题与开局 ─────────────────────────────────────────────

    def title(self) -> View:
        """标题页。"""
        cfg = self.config
        return {
            "title": cfg.title,
            "subtitle": cfg.subtitle,
            "tagline": cfg.tagline,
            "disclaimer": cfg.disclaimer,
            "hasSave": self.store.has_save(),
            "palette": self.palette(),
            "emblems": [
                self.pathway_image(p.id)
                for p in self._ordered_pathways()
                if p.kind is PathwayKind.STANDARD
            ],
        }

    def palette(self) -> dict[str, str]:
        """基础配色，供页面设置样式变量。"""
        p = self.config.palette
        return {
            name: getattr(p, name)
            for name in (
                "background",
                "panel",
                "text",
                "muted",
                "border",
                "focus",
                "safe",
                "warn",
                "danger",
                "unknown",
                "disabled",
            )
        }

    def new_life_form(self) -> View:
        """开局设定页的全部选项。"""
        content = self.engine.content
        start = self.engine.config.start
        world = self.engine.config.world
        archive = self.store.archive()
        perks = [
            {
                "id": perk.id,
                "name": perk.name,
                "cost": perk.cost,
                "description": perk.description,
            }
            for perk_id in sorted(archive.perks)
            if (perk := content.perks.get(perk_id)) is not None
        ]
        return {
            "starts": [
                {"value": d, "label": _date_label(d)} for d in start.start_dates
            ],
            "defaultStart": start.start_date,
            "backgrounds": [
                {"value": b.id, "label": b.name, "description": b.description}
                for b in content.backgrounds.values()
            ],
            "cities": [
                {"value": x.id, "label": x.name, "description": x.description}
                for x in content.locations.values()
                if x.starting
            ],
            "pathways": [self.pathway_card(p.id) for p in self._ordered_pathways()],
            "attributes": [a.value for a in Attribute],
            "attributeBase": start.attribute_base,
            "attributePoints": start.attribute_points,
            "attributeBonusMax": start.attribute_bonus_max,
            "defaultAge": DEFAULT_AGE,
            "ageMin": start.age_min,
            "ageMax": start.age_max,
            "perks": perks,
            "legacyBudget": world.legacy_budget,
            "legacyMax": world.legacy_max_perks,
            "attributeNote": (
                f"六项属性：各自从{start.attribute_base}起，共有{start.attribute_points}点"
                f"可以追加，单项最多{start.attribute_bonus_max}点；须全部分完才能开始。"
                "体魄关乎伤病，身手关乎动作，学识关乎知识与鉴定，察觉关乎发现，"
                "交涉关乎与人打交道，意志关乎抵御侵蚀。"
            ),
        }

    def pathway_card(self, pathway_id: str) -> View:
        """途径卡片：名称、序列九、主题、玩法、配色与图像。"""
        pathway = self.engine.content.pathways[pathway_id]
        return {
            "id": pathway.id,
            "name": pathway.name,
            "kind": pathway.kind.value,
            "first": pathway.sequence(9).name,
            "theme": pathway.theme,
            "playstyle": pathway.playstyle,
            "color": pathway.color,
            "image": self.pathway_image(pathway.id),
        }

    def pathway_image(self, pathway_id: str) -> str:
        """途径图像地址：有官方图用官方图，否则用写有名称的印章。"""
        path = WEB_ROOT / PATHWAY_IMAGES / f"{pathway_id}.png"
        if path.is_file():
            return f"{PATHWAY_IMAGES}/{pathway_id}.png"
        pathway = self.engine.content.pathways[pathway_id]
        return seal_svg(pathway.name, pathway.color)

    def start_life(self, form: dict[str, object]) -> View:
        """校验并开始新人生；有问题时返回问题列表。"""
        allocation = form.get("allocation")
        points = (
            {Attribute(k): int(str(v)) for k, v in allocation.items()}
            if isinstance(allocation, dict)
            else {}
        )
        perks = form.get("perks")
        age = str(form.get("age", ""))
        pathway = form.get("pathway")
        setup = LifeSetup(
            name=str(form.get("name", "")),
            background=str(form.get("background", "")),
            location=str(form.get("city", "")),
            age=int(age) if age.isdigit() else 0,
            allocation=points,
            pathway=str(pathway) if pathway else "",
            commitment=str(form.get("commitment", "")),
            perks=tuple(str(p) for p in perks) if isinstance(perks, list) else (),
            seed=secrets.randbits(SEED_BITS),
            start_date=str(form.get("start", "")),
        )
        factory = LifeFactory(self.engine)
        problems = factory.problems(setup)
        if problems:
            return {"ok": False, "problems": problems}
        self.session = GameSession(self.engine, factory.create(setup))
        self.entry = Entry.CASES
        self.last = []
        self.store.save(self.session.run)
        return {"ok": True, "intro": self.config.guide.intro.strip()}

    def continue_life(self) -> View:
        """读取存档继续人生。"""
        self.session = GameSession(self.engine, self.store.load())
        self.entry = Entry.CASES
        self.last = []
        return self.state()

    def save_and_quit(self) -> View:
        """保存并回到标题。"""
        if self.session is not None and self.session.phase is not Phase.ENDED:
            self.store.save(self.session.run)
        self.session = None
        return self.title()

    # ── 主界面 ─────────────────────────────────────────────────

    def _live(self) -> GameSession:
        if self.session is None:
            raise ValueError("当前没有进行中的人生")
        return self.session

    def state(self) -> View:
        """主界面的全部数据。"""
        session = self._live()
        if session.phase is Phase.ENDED:
            return {"ending": self.ending(list(self.last))}
        return {
            "phase": {
                Phase.IDLE: "idle",
                Phase.EVENT: "event",
                Phase.MARKET: "market",
            }.get(session.phase, "idle"),
            "header": self._header(),
            "status": self._status(),
            "sidebar": self._sidebar(),
            "entries": [e.value for e in Entry],
            "pages": list(PAGES),
            "entry": self.entry.value,
            "stable": self.stable_text,
            "event": self._event(),
            "options": self._options(),
            "notes": self._narrative(self.last),
        }

    def select_entry(self, entry: str) -> View:
        """切换行动入口。"""
        self.entry = Entry(entry)
        return self.state()

    def toggle_stable(self) -> View:
        """稳定文本模式：失控时不扭曲叙述。"""
        self.stable_text = not self.stable_text
        return self.state()

    def _header(self) -> View:
        engine = self.engine
        run = self._live().run
        c = run.character
        place = engine.content.locations[c.location].name
        age = engine.calendar.full_years(c.birth_day, run.world.day)
        if c.pathway is not None and c.sequence is not None:
            pathway = engine.content.pathways[c.pathway]
            sequence = engine.content.sequence(c.pathway, c.sequence).name
            identity = f"{pathway.name}·{sequence}（序列{c.sequence}）"
            color = pathway.color
        else:
            identity = engine.endings.peak(c)
            boon = engine.content.pathways.get(c.focus or "")
            color = boon.color if boon is not None else ""
        return {
            "date": engine.calendar.text(run.world.day),
            "place": place,
            "age": age,
            "identity": identity,
            "color": color,
        }

    def _status(self) -> View:
        engine = self.engine
        c = self._live().run.character
        pending = [p for p in c.absorbed if p.progress < engine.config.digestion.full]
        boons = []
        for pathway_id, contract in engine.boons.active(c).items():
            pathway = engine.content.pathways[pathway_id]
            level = engine.content.sequence(pathway_id, contract.level).name
            boons.append(
                {
                    "name": f"{pathway.name}·{level}",
                    "adapted": engine.derived.digestion_text(contract.adaptation),
                    "color": pathway.color,
                    "focus": c.focus == pathway_id,
                }
            )
        return {
            "life": c.life,
            "lifeMax": engine.derived.life_max(c),
            "spirit": c.spirituality,
            "spiritMax": engine.derived.spirit_max(c),
            "fatigue": c.fatigue,
            "humanity": c.humanity,
            "heat": c.heat.get(engine.content.locations[c.location].region, 0),
            "stage": engine.derived.control_stage_name(c),
            "stageLevel": engine.derived.control_stage(c),
            "digestion": (
                engine.derived.digestion_text(pending[-1].progress) if pending else ""
            ),
            "boons": boons,
        }

    def _sidebar(self) -> View:
        engine = self.engine
        run = self._live().run
        c = run.character
        goal = ""
        if c.goal:
            goal = (
                engine.content.pathways[c.goal].name
                if c.goal in engine.content.pathways
                else c.goal
            )
        return {
            "pathway": self.pathway_card(c.pathway) if c.pathway else None,
            "goal": goal,
            "potions": [
                engine.content.sequence(p.pathway, p.sequence).name for p in c.potions
            ],
            "recent": [e.text for e in run.log[-self.config.log_lines :]],
        }

    def _money(self, pence_total: int) -> str:
        pounds, rest = divmod(pence_total, self.engine.config.economy.pence_per_pound)
        shillings, pence = divmod(rest, PENCE_PER_SHILLING)
        return f"£{pounds} {shillings}s {pence}d"

    def _narrative(self, lines: list[str]) -> list[str]:
        if not lines:
            return []
        run = self._live().run
        stage = self.engine.derived.control_stage(run.character)
        seed = run.world.day + run.seed
        text = self.distorter.apply("\n".join(lines), stage, seed, self.stable_text)
        return text.split("\n")

    def _event(self) -> View | None:
        session = self._live()
        event = session.current_event()
        if event is None:
            return None
        run = session.run
        stage = self.engine.derived.control_stage(run.character)
        seed = run.world.day + run.seed
        return {
            "title": event.title,
            "text": self.distorter.apply(event.text, stage, seed, self.stable_text),
            "choices": [
                {
                    "index": view.index,
                    "text": view.text,
                    "available": view.available,
                    "reasons": list(view.reasons),
                    "cost": view.cost,
                    "percent": view.percent,
                    "risk": view.risk,
                    "lethal": view.lethal,
                }
                for view in session.choice_views()
            ],
        }

    def _entry_options(self) -> list[ActionOption]:
        return [o for o in self._live().actions() if o.entry is self.entry]

    def _options(self) -> list[View]:
        return [
            {
                "index": index,
                "label": option.label,
                "reasons": list(option.reasons),
                "days": option.days,
                "action": option.action.value,
            }
            for index, option in enumerate(self._entry_options())
        ]

    def act(self, index: int) -> View:
        """执行当前入口的第 index 个行动；服药与复盘先返回确认或选择。"""
        session = self._live()
        options = self._entry_options()
        if not 0 <= index < len(options):
            raise ValueError("没有这个行动")
        option = options[index]
        if option.reasons:
            self.last = ["无法进行：" + "；".join(option.reasons)]
            return self.state()
        if option.action is ActionId.DRINK and option.target is not None:
            return {"confirm": self._drink_report(int(option.target), index)}
        if option.action is ActionId.REVIEW:
            return {"review": self.review_rules()}
        return self._after(session.start(option))

    def confirm_drink(self, index: int) -> View:
        """确认服药。"""
        option = self._entry_options()[index]
        return self._after(self._live().start(option))

    def _drink_report(self, potion_index: int, option_index: int) -> View:
        engine = self.engine
        run = self._live().run
        potion = run.character.potions[potion_index]
        report = engine.advancement.assess(run, potion)
        name = engine.content.sequence(potion.pathway, potion.sequence).name
        low = max(report.total - RISK_BAND, 0) // PERCENT_POINT
        high = (report.total + RISK_BAND) // PERCENT_POINT
        return {
            "title": f"服用{name}魔药",
            "image": self.pathway_image(potion.pathway),
            "blockers": list(report.blockers),
            "factors": [
                {"label": label, "lowers": value < 0} for label, value in report.lines
            ],
            "estimate": f"你估计失败的可能约在百分之{low}至{high}之间。",
            "option": option_index,
        }

    def choose(self, index: int) -> View:
        """为当前事件做出选择。"""
        return self._after(self._live().choose(index))

    def _after(self, report: StepReport) -> View:
        notes = list(report.notes)
        if report.outcome is not None:
            outcome = report.outcome
            notes = [outcome.text, *outcome.notes, *notes]
            if outcome.acting.echo:
                notes.append(f"回响：{outcome.acting.echo}")
        self.last = notes or self.last
        session = self._live()
        if session.phase is Phase.ENDED:
            return {"ending": self.ending(notes)}
        self.store.save(session.run)
        return self.state()

    # ── 笔记复盘 ───────────────────────────────────────────────

    def review_rules(self) -> list[View]:
        """可复盘的守则猜想。"""
        engine = self.engine
        c = self._live().run.character
        if c.pathway is None or c.sequence is None:
            return []
        rules: list[View] = []
        for number, rule in enumerate(
            engine.content.sequence(c.pathway, c.sequence).rules, start=1
        ):
            known = c.rules.get(rule.id)
            if known is None or known.stage is RuleStage.UNKNOWN:
                rules.append({"id": "", "label": f"守则{number}：尚无线索"})
                continue
            text = (
                rule.meaning
                if known.stage is RuleStage.VERIFIED
                else (rule.hint or "一种模糊的感觉")
            )
            evidence = len(known.clusters)
            rules.append(
                {
                    "id": "" if known.stage is RuleStage.VERIFIED else rule.id,
                    "label": f"［{known.stage.value}］{text}（证据{evidence}）",
                }
            )
        return rules

    def review_explanations(self, rule_id: str) -> list[str]:
        """一条守则的候选解释（顺序固定于本局）。"""
        engine = self.engine
        run = self._live().run
        c = run.character
        if c.pathway is None or c.sequence is None:
            return []
        rule = next(
            r
            for r in engine.content.sequence(c.pathway, c.sequence).rules
            if r.id == rule_id
        )
        source = RandomSource(run.seed).derive(rule_id)
        return [str(t) for t in source.shuffled([rule.meaning, *rule.guess_options])]

    def review(self, rule_id: str, guess: str) -> View:
        """以选定的解释复盘一条守则（耗时一日）。"""
        session = self._live()
        option = next(o for o in session.actions() if o.action is ActionId.REVIEW)
        return self._after(session.start(option, f"{rule_id}::{guess}"))

    # ── 黑市 ───────────────────────────────────────────────────

    def market(self) -> View:
        """黑市报价与可出售物。"""
        session = self._live()
        content = self.engine.content
        c = session.run.character
        return {
            "cash": c.cash,
            "offers": [
                {"index": i, "name": o.name, "price": o.price, "formula": o.is_formula}
                for i, o in enumerate(session.market_offers())
            ],
            "sellable": [
                {"id": item, "name": content.materials[item].name, "count": count}
                for item, count in c.items.items()
                if content.materials[item].tradable
            ],
            "notes": list(self.last),
        }

    def buy(self, index: int) -> View:
        """购买一条报价。"""
        session = self._live()
        self.last = session.buy(session.market_offers()[index])
        return self.market()

    def sell(self, material_id: str) -> View:
        """卖出一件物品。"""
        self.last = self._live().sell(material_id)
        return self.market()

    def finish_market(self) -> View:
        """结束交易并完成这一天。"""
        return self._after(self._live().finish_market())

    # ── 终章 ───────────────────────────────────────────────────

    def ending(self, notes: list[str]) -> View:
        """结算终章：登记卷宗、清除存档。"""
        engine = self.engine
        run = self._live().run
        ending = engine.endings.ending(run)
        epitaph = engine.endings.epitaph(run)
        unlocked = {
            p.id
            for p in engine.content.perks.values()
            if p.unlock_flag in run.character.flags
        }
        c = run.character
        peak = engine.endings.peak(c)
        record = LifeRecord(c.name, ending.name, epitaph, peak, run.practice_run)
        self.store.record_life(run, record, unlocked, engine.codex.collect(run))
        self.store.clear_save()
        view: View = {
            "name": ending.name,
            "text": ending.text,
            "epitaph": epitaph,
            "notes": notes[-5:],
            "unlocked": [engine.content.perks[p].name for p in sorted(unlocked)],
            "pathway": self.pathway_card(c.pathway) if c.pathway else None,
        }
        self.session = None
        return view

    # ── 查阅页 ─────────────────────────────────────────────────

    def page(self, name: str) -> View:
        """一个查阅页：标题与内容块。"""
        builders = {
            "人物": self._character,
            "能力": self._abilities,
            "配方": self._formulas,
            "晋升条件": self._advancement,
            "线索板": self._board,
            "地图": self._map,
            "特殊因果": self._causality,
            "人生记录": self._log,
            "卷宗馆": self._archive,
            "说明": self._guide,
        }
        if name not in builders:
            raise ValueError("没有这个页面")
        blocks = builders[name]()
        return {"title": name, "blocks": blocks or [line("暂无记录", "muted")]}

    def _card_block(self, pathway_id: str, caption: str = "") -> Block:
        card = self.pathway_card(pathway_id)
        return {"kind": "card", "card": card, "caption": caption}

    def _character(self) -> list[Block]:
        engine = self.engine
        run = self._live().run
        c = run.character
        blocks: list[Block] = []
        if c.pathway is not None and c.sequence is not None:
            sequence = engine.content.sequence(c.pathway, c.sequence).name
            blocks.append(self._card_block(c.pathway, sequence))
        age = engine.calendar.full_years(c.birth_day, run.world.day)
        blocks.append(line(f"{c.name}，{age}岁", "focus"))
        blocks.append(
            line(
                "　".join(
                    f"{a.value} {engine.derived.attribute(c, a)}" for a in c.attributes
                )
            )
        )
        blocks.append(line(f"人性 {c.humanity}　沉溺 {c.indulgence}　疲劳 {c.fatigue}"))
        blocks.append(line(f"现金 {self._money(c.cash)}"))
        if c.history:
            names = []
            for entry in c.history:
                owner, number = entry.split(":")
                names.append(
                    engine.content.pathways[owner].name
                    + "·"
                    + engine.content.sequence(owner, int(number)).name
                )
            blocks.append(line("途径履历：" + " → ".join(names)))
        changes = []
        for portion in c.absorbed:
            held = engine.content.sequence(portion.pathway, portion.sequence)
            if held.body_change and held.body_change != NO_CHANGE:
                changes.append(line(f"{held.name}：{held.body_change}"))
        if changes:
            blocks += [heading("身体变化"), *changes]
        blocks.append(heading("恩赐"))
        for pathway_id, contract in c.boons.items():
            system = engine.content.pathways[pathway_id]
            level = engine.content.sequence(pathway_id, contract.level).name
            adapted = engine.derived.digestion_text(contract.adaptation)
            blocks.append(
                line(
                    f"{system.name}（{system.provider}）：{level}，"
                    f"{contract.status}，熟练度：{adapted}"
                )
            )
        if not c.boons:
            blocks.append(line("没有任何外神的授予", "muted"))
        blocks.append(heading("势力"))
        for faction_id, m in c.factions.items():
            faction = engine.content.factions[faction_id]
            role = faction.rank_titles[m.rank] if m.member else "非成员"
            blocks.append(
                line(f"{faction.name}：{role}，信任{m.trust}，可用贡献{m.available}")
            )
        blocks.append(heading("人物"))
        for npc_id, r in c.relations.items():
            blocks.append(
                line(
                    f"{engine.content.npcs[npc_id].name}："
                    f"亲近{r.closeness}　信任{r.trust}　戒心{r.suspicion}"
                )
            )
        blocks.append(heading("随身物品"))
        for item, count in c.items.items():
            blocks.append(line(f"{engine.content.materials[item].name} ×{count}"))
        for potion in c.potions:
            name = engine.content.sequence(potion.pathway, potion.sequence).name
            blocks.append(line(f"魔药：{name}"))
        if c.clues:
            blocks += [heading("线索"), *(line(clue) for clue in c.clues)]
        return blocks

    def _abilities(self) -> list[Block]:
        engine = self.engine
        c = self._live().run.character
        blocks: list[Block] = []
        for ability in engine.abilities.owned(c):
            blocks.append(heading(ability.name))
            blocks.append(line(ability.description))
            costs = []
            if ability.spirituality_cost:
                costs.append(f"灵性{ability.spirituality_cost}")
            if ability.cooldown_days:
                costs.append(f"冷却{ability.cooldown_days}日")
            if costs:
                blocks.append(line("代价：" + "，".join(costs), "muted"))
            if ability.limits:
                blocks.append(line(f"限制：{ability.limits}", "muted"))
            if ability.revivals:
                times = "不限" if ability.revivals < 0 else f"{ability.revivals}次"
                blocks.append(line(f"复生：{times}", "muted"))
        for portion in c.absorbed:
            sequence = engine.content.sequence(portion.pathway, portion.sequence)
            if Aspect.ABILITIES in sequence.unknown:
                blocks.append(line(f"{sequence.name}：能力{UNKNOWN}", "unknown"))
        return blocks

    def _formulas(self) -> list[Block]:
        content = self.engine.content
        c = self._live().run.character
        blocks: list[Block] = []
        for formula_id, stage in c.formulas.items():
            formula = content.formulas[formula_id]
            sequence = content.sequence(formula.pathway, formula.sequence)
            blocks.append(heading(f"{sequence.name}（{stage.value}）"))
            for label, parts in (("主材料", formula.main), ("辅材", formula.auxiliary)):
                if not parts:
                    blocks.append(line(f"{label}：{UNKNOWN}", "unknown"))
                for item, count in parts.items():
                    held = c.items.get(item, 0)
                    tone = "safe" if held >= count else "text"
                    blocks.append(
                        line(
                            f"{label}：{content.materials[item].name} ×{count}"
                            f"（持有{held}）",
                            tone,
                        )
                    )
            if sequence.ritual is not None and sequence.ritual in content.projects:
                progress = c.projects.get(sequence.ritual)
                status = progress.status if progress else "尚未发现"
                blocks.append(
                    line(f"仪式：{content.projects[sequence.ritual].name}（{status}）")
                )
            if formula.note:
                blocks.append(line(formula.note, "muted"))
        return blocks

    def _advancement(self) -> list[Block]:
        engine = self.engine
        content = engine.content
        run = self._live().run
        c = run.character
        if c.pathway is None or c.sequence is None:
            return [line("尚未成为非凡者", "muted")]
        target = c.sequence - 1
        if target < 0:
            return [line("已在本途径的最高序列", "muted")]
        sequence = content.sequence(c.pathway, target)
        blocks: list[Block] = [self._card_block(c.pathway)]
        blocks.append(heading(f"目标：{sequence.name}（序列{target}）"))
        stage = c.formulas.get(sequence.formula)
        blocks.append(line(f"配方：{stage.value if stage else '尚未取得'}"))
        formula = content.formulas.get(sequence.formula)
        if formula is not None:
            for item, count in {**formula.main, **formula.auxiliary}.items():
                held = c.items.get(item, 0)
                blocks.append(
                    line(
                        f"{content.materials[item].name} ×{count}（持有{held}）",
                        "safe" if held >= count else "text",
                    )
                )
        if sequence.ritual is not None and sequence.ritual in content.projects:
            progress = c.projects.get(sequence.ritual)
            status = progress.status if progress else "尚未发现"
            blocks.append(
                line(f"仪式：{content.projects[sequence.ritual].name}（{status}）")
            )
        elif Aspect.RITUAL in sequence.unknown:
            blocks.append(line(f"仪式：{UNKNOWN}，按通用晋升结算", "unknown"))
        potion = Potion(
            formula=sequence.formula,
            pathway=c.pathway,
            sequence=target,
            brewed_day=run.world.day,
        )
        report = engine.advancement.assess(run, potion)
        blocks.append(heading("若此刻服下"))
        for label, value in report.lines:
            blocks.append(line(f"{label}：{value:+d}", "safe" if value < 0 else "warn"))
        blocks.append(line(f"失败万分点：{report.total}", "danger"))
        for blocker in report.blockers:
            blocks.append(line(f"阻碍：{blocker}", "danger"))
        return blocks

    def _board(self) -> list[Block]:
        """线索板：进行中、可着手与已结的案件，线索与配方（设计第十五篇）。"""
        engine = self.engine
        run = self._live().run
        c = run.character
        groups: dict[str, list[Block]] = {"进行中": [], "可着手": [], "已结": []}
        out_of_reach = 0
        for project_id, progress in c.projects.items():
            template = engine.content.projects[project_id]
            stage = template.stages[min(progress.stage, len(template.stages) - 1)]
            between_stages = progress.status == DISCOVERED and progress.stage > 0
            if (
                project_id == c.active_project
                or progress.status in (ACTIVE, PENDING)
                or between_stages
            ):
                group = "进行中"
            elif progress.status in (DISCOVERED, PAUSED):
                if not engine.projects.reachable(run, project_id):
                    out_of_reach += 1
                    continue
                group = "可着手"
            else:
                group = "已结"
            blocks = groups[group]
            blocks.append(
                line(f"{template.name}（{template.category.value}）", "focus")
            )
            if group == "已结":
                blocks.append(line(f"结果：{progress.status}", "muted"))
                continue
            blocks.append(
                line(
                    f"阶段{progress.stage + 1}/{len(template.stages)}：{stage.name}，"
                    f"已进行{progress.days}/{stage.days}日"
                )
            )
            if stage.text:
                blocks.append(line(stage.text, "muted"))
            blockers = engine.projects.blockers(run, project_id)
            if blockers:
                blocks.append(line("阻碍：" + "；".join(blockers), "warn"))
        result: list[Block] = []
        for title, blocks in groups.items():
            result.append(heading(f"{title}的案件"))
            result += blocks or [line("暂无", "muted")]
            if title == "可着手" and out_of_reach:
                result.append(
                    line(f"另有{out_of_reach}桩线索，眼下的位格或处境还够不着", "muted")
                )
        result.append(heading("线索"))
        result += [line(clue) for clue in c.clues] or [line("暂无", "muted")]
        result.append(heading("配方"))
        formulas = []
        for formula_id, stage_known in c.formulas.items():
            formula = engine.content.formulas[formula_id]
            name = engine.content.sequence(formula.pathway, formula.sequence).name
            formulas.append(line(f"{name}：{stage_known.value}"))
        result += formulas or [line("暂无", "muted")]
        return result

    def _map(self) -> list[Block]:
        engine = self.engine
        run = self._live().run
        here = engine.content.locations[run.character.location]
        blocks: list[Block] = [heading(f"{here.name}（{here.region}）")]
        blocks.append(line(here.description))
        state = run.world.regions.get(here.region)
        if state is not None:
            blocks.append(
                line(
                    f"秩序{state.order}　供应{state.supply}　"
                    f"污染{state.pollution}　战争{state.war}",
                    "muted",
                )
            )
        blocks.append(heading("通路"))
        for d in engine.travel.destinations(run):
            text = f"{d.name}：{d.mode}，{d.days}日，{d.cost}便士"
            blocks.append(line(text))
            if d.reasons:
                blocks.append(line("阻碍：" + "；".join(d.reasons), "muted"))
        return blocks

    def _causality(self) -> list[Block]:
        engine = self.engine
        c = self._live().run.character
        state = c.causality
        blocks: list[Block] = [
            line(f"命运片段：{state.fragments}/{engine.causality.fragment_cap(c)}"),
            line(f"可用替身：{state.doubles}"),
        ]
        if state.loop is not None:
            blocks.append(
                line(f"环：「{state.loop.name}」，余{state.loop.cycles_left}次")
            )
        for seal in state.seals.values():
            blocks.append(line(f"封印：「{seal.name}」"))
        if state.records:
            blocks.append(heading("记录"))
            for record in state.records[-RECENT_RECORDS:]:
                date = engine.calendar.text(record.day)
                blocks.append(line(f"{date}［{record.kind}］{record.text}"))
        return blocks

    def _log(self) -> list[Block]:
        calendar = self.engine.calendar
        return [line(f"{calendar.text(e.day)}　{e.text}") for e in self._live().run.log]

    def _archive(self) -> list[Block]:
        return self.archive_blocks()

    def archive_blocks(self) -> list[Block]:
        """卷宗馆：人生记录、到达过的序列、结局与图鉴。"""
        content = self.engine.content
        archive = self.store.archive()
        blocks: list[Block] = [line(f"已结束的人生：{len(archive.lives)}")]
        for record in archive.lives[-10:]:
            tag = "（练习）" if record.practice else ""
            blocks.append(line(f"{record.epitaph}　{record.ending}{tag}", "muted"))
        blocks.append(heading("途径"))
        for pathway in self._ordered_pathways():
            reached = [
                s.name
                for s in pathway.sequences
                if f"{pathway.id}:{s.number}" in archive.sequences
            ]
            blocks.append(
                {
                    "kind": "pathway",
                    "card": self.pathway_card(pathway.id),
                    "text": "、".join(reached) or "未曾踏足",
                }
            )
        blocks.append(heading("结局"))
        for ending in content.endings.values():
            count = archive.endings.get(ending.id, 0)
            text = f"{ending.name} ×{count}" if count else "？？？"
            blocks.append(line(text, "text" if count else "muted"))
        for category in CATEGORIES:
            entries = archive.codex.get(category, {})
            blocks.append(heading(f"{category}（{len(entries)}）"))
            if not entries:
                blocks.append(line("尚无记录", "muted"))
            for key, level in sorted(entries.items()):
                name = self.engine.codex.name(category, key)
                blocks.append(line(f"{name}：{AWARENESS_NAMES[Awareness(level)]}"))
        return blocks

    def _guide(self) -> list[Block]:
        return self.guide_blocks()

    def guide_blocks(self) -> list[Block]:
        """分节说明。"""
        blocks: list[Block] = []
        for section in self.config.guide.sections:
            blocks.append(heading(section.title))
            blocks += [line(text) for text in section.body.strip().split("\n")]
        return blocks

    def _ordered_pathways(self) -> list[Pathway]:
        order = {kind: index for index, kind in enumerate(PathwayKind)}
        return sorted(
            self.engine.content.pathways.values(), key=lambda p: order[p.kind]
        )


def seal_svg(name: str, color: str) -> str:
    """没有官方图像时的印章：双圈内写路线名称，返回 SVG 数据地址。"""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<g fill="none" stroke="{color}"><circle cx="50" cy="50" r="46" '
        'stroke-width="2"/><circle cx="50" cy="50" r="40" stroke-width="0.8" '
        'stroke-dasharray="1.5 2.5"/></g>'
        f'<text x="50" y="50" fill="{color}" font-size="{SEAL_FONT // len(name)}" '
        'text-anchor="middle" dominant-baseline="central" '
        f'font-family="serif">{name}</text></svg>'
    )
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _date_label(iso: str) -> str:
    year, month, day = (int(part) for part in iso.split("-"))
    return f"{year}年{month}月{day}日"
