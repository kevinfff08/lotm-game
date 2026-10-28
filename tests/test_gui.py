"""窗口界面展示层的测试：页面拿到的数据可序列化，开局、行动、事件、查阅与终章都能走通。"""

import json
from pathlib import Path

from content.library import ContentLibrary
from engine.assembly import Engine
from engine.catalog import ActionId, Entry
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession
from foundation.typed_toml import TypedTomlReader
from gui.bridge import Bridge
from gui.presenter import PAGES, PATHWAY_IMAGES, WEB_ROOT, Presenter
from persistence.stores import GameStore
from schemas.character_parts import Absorbed, FormulaStage
from schemas.config import GameConfig
from schemas.config_ui import UiConfig
from schemas.stats import Attribute
from tests.fixtures import minimal_content

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "configs" / "default.toml"
UI_CONFIG = ROOT / "configs" / "ui.toml"
POINTS_EACH = 6
MAX_EVENTS = 50


def _presenter(home: Path) -> Presenter:
    config = TypedTomlReader().load_file(CONFIG, GameConfig)
    engine = Engine.build(ContentLibrary([minimal_content.build()]), config)
    ui = TypedTomlReader().load_file(UI_CONFIG, UiConfig)
    return Presenter(engine=engine, store=GameStore(home), config=ui)


def _form(**extra: object) -> dict[str, object]:
    form: dict[str, object] = {
        "name": "艾琳",
        "background": "clerk",
        "city": "tingen",
        "age": "24",
        "start": "",
        "commitment": "照顾家人",
        "pathway": "seer",
        "allocation": {a.value: POINTS_EACH for a in Attribute},
        "perks": [],
    }
    form.update(extra)
    return form


def _json(value: object) -> object:
    """页面经 JSON 收到数据；不可序列化时这里直接报错。"""
    return json.loads(json.dumps(value, ensure_ascii=False))


def _setup() -> LifeSetup:
    return LifeSetup(
        name="艾琳",
        background="clerk",
        location="tingen",
        age=24,
        allocation={a: POINTS_EACH for a in Attribute},
    )


def test_new_life_flow_actions_and_events(tmp_path: Path) -> None:
    presenter = _presenter(tmp_path)
    title = _json(presenter.title())
    assert isinstance(title, dict) and title["hasSave"] is False
    form = _json(presenter.new_life_form())
    assert isinstance(form, dict) and form["pathways"]
    start = form["defaultStart"]

    rejected = presenter.start_life(_form(name="", start=start))
    assert rejected["ok"] is False and rejected["problems"]

    started = presenter.start_life(_form(start=start))
    assert started["ok"] is True and started["intro"]
    assert presenter.store.has_save()

    state = presenter.select_entry(Entry.LIFE.value)
    options = state["options"]
    assert isinstance(options, list)
    rest = next(o for o in options if o["action"] == ActionId.REST.value)
    session = presenter.session
    assert session is not None
    day = session.run.world.day
    state = presenter.act(int(rest["index"]), 7)
    for _ in range(MAX_EVENTS):
        if state.get("phase") != "event":
            break
        event = state["event"]
        assert isinstance(event, dict)
        choices = event["choices"]
        assert isinstance(choices, list)
        pick = next(c for c in choices if c["available"])
        state = _json(presenter.choose(int(pick["index"])))  # type: ignore[assignment]
    assert session.run.world.day > day
    assert presenter.toggle_stable()["stable"] is True

    title = presenter.save_and_quit()
    assert title["hasSave"] is True and presenter.session is None
    resumed = _json(presenter.continue_life())
    assert isinstance(resumed, dict) and resumed["header"]


def test_pages_render_for_an_initiate(tmp_path: Path) -> None:
    presenter = _presenter(tmp_path)
    run = LifeFactory(presenter.engine).create(_setup())
    run.character.pathway, run.character.sequence = "seer", 9
    run.character.absorbed.append(Absorbed("seer", 9))
    run.character.formulas["f8"] = FormulaStage.UNVERIFIED
    presenter.session = GameSession(presenter.engine, run)
    for name in PAGES:
        page = _json(presenter.page(name))
        assert isinstance(page, dict) and page["title"] == name and page["blocks"]
    hint = presenter.select_entry(Entry.PATHWAY.value)["hint"]
    assert hint == ""


def test_mortal_hint_and_review_rules(tmp_path: Path) -> None:
    presenter = _presenter(tmp_path)
    presenter.session = GameSession(
        presenter.engine, LifeFactory(presenter.engine).create(_setup())
    )
    assert presenter.select_entry(Entry.PATHWAY.value)["hint"]
    assert presenter.review_rules() == []


def test_death_shows_ending_and_archives_life(tmp_path: Path) -> None:
    presenter = _presenter(tmp_path)
    run = LifeFactory(presenter.engine).create(_setup())
    run.death_cause = "伤病"
    presenter.session = GameSession(presenter.engine, run)
    result = _json(presenter.state())
    assert isinstance(result, dict) and "ending" in result
    assert len(presenter.store.archive().lives) == 1
    assert not presenter.store.has_save()
    assert presenter.session is None


def test_bridge_turns_rule_errors_into_messages(tmp_path: Path) -> None:
    bridge = Bridge(_presenter(tmp_path))
    assert bridge.state() == {"error": "当前没有进行中的人生"}
    archive = bridge.archive()
    assert isinstance(archive, dict) and archive["blocks"]
    guide = bridge.guide()
    assert isinstance(guide, dict) and guide["blocks"]


def test_every_official_pathway_has_its_image() -> None:
    engine = Engine.load()
    images = WEB_ROOT / PATHWAY_IMAGES
    for pathway in engine.content.pathways.values():
        assert (images / f"{pathway.id}.png").is_file(), pathway.id
    assert (WEB_ROOT / "index.html").is_file()


def test_every_life_starts_at_sequence_nine(tmp_path: Path) -> None:
    presenter = _presenter(tmp_path)
    missing = presenter.start_life(_form(pathway=None))
    assert missing["ok"] is False and "请选择途径" in missing["problems"]  # type: ignore[operator]
    started = presenter.start_life(_form())
    assert started["ok"] is True
    session = presenter.session
    assert session is not None
    character = session.run.character
    assert (character.pathway, character.sequence) == ("seer", 9)
    assert character.history == ["seer:9"]
