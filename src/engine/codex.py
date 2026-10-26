"""图鉴：从一局人生的实际经历整理各类条目与认识层级（设计第十篇）。"""

import enum

from content.library import ContentLibrary
from schemas.character_parts import FormulaStage
from schemas.config import GameConfig
from schemas.world_state import RunState


class Awareness(enum.IntEnum):
    """图鉴认识层级：听闻、见证、理解。"""

    HEARD = 1
    WITNESSED = 2
    UNDERSTOOD = 3


AWARENESS_NAMES = {
    Awareness.HEARD: "听闻",
    Awareness.WITNESSED: "见证",
    Awareness.UNDERSTOOD: "理解",
}

PATHWAYS = "途径与序列"
PEOPLE = "人物"
FACTIONS = "组织"
PLACES = "地点"
FORMULAS = "配方与材料"
BOONS = "恩赐与受箓"
SEFIROT = "源质与旧日"
REALMS = "特殊因果"
CATEGORIES = (PATHWAYS, PEOPLE, FACTIONS, PLACES, FORMULAS, BOONS, SEFIROT, REALMS)

UNDERSTOOD_FORMULA = (FormulaStage.VERIFIED,)


class CodexCollector:
    """把一局人生的实际接触整理成图鉴条目：类别 → 条目 id → 认识层级。"""

    def __init__(self, content: ContentLibrary, config: GameConfig) -> None:
        self._content = content
        self._asc = config.ascension

    def collect(self, run: RunState) -> dict[str, dict[str, int]]:
        """本局的图鉴条目。"""
        content = self._content
        character = run.character
        codex: dict[str, dict[str, int]] = {c: {} for c in CATEGORIES}

        def note(category: str, key: str, level: Awareness) -> None:
            current = codex[category].get(key, 0)
            codex[category][key] = max(current, int(level))

        for entry in character.history:
            note(PATHWAYS, entry, Awareness.UNDERSTOOD)
        for formula_id, stage in character.formulas.items():
            formula = content.formulas.get(formula_id)
            if formula is None:
                continue
            level = (
                Awareness.UNDERSTOOD if stage in UNDERSTOOD_FORMULA else Awareness.HEARD
            )
            note(FORMULAS, formula_id, level)
            note(PATHWAYS, f"{formula.pathway}:{formula.sequence}", Awareness.HEARD)
        for item in character.items:
            if item in content.materials:
                note(FORMULAS, item, Awareness.WITNESSED)
        for npc in character.relations:
            note(PEOPLE, npc, Awareness.WITNESSED)
        for faction_id, membership in character.factions.items():
            level = Awareness.UNDERSTOOD if membership.member else Awareness.WITNESSED
            note(FACTIONS, faction_id, level)
        for place in character.visited | {character.location}:
            location = content.locations.get(place)
            if location is None:
                continue
            note(PLACES, place, Awareness.WITNESSED)
            if location.special:
                note(REALMS, place, Awareness.WITNESSED)
        for record in character.causality.records:
            note(REALMS, record.kind, Awareness.WITNESSED)
        for boon in character.boons:
            note(BOONS, boon, Awareness.UNDERSTOOD)
        for sefirah in content.sefirot.values():
            if f"{self._asc.sefirah_flag_prefix}{sefirah.id}" in character.flags:
                note(SEFIROT, sefirah.id, Awareness.UNDERSTOOD)
            elif sefirah.contest_project in character.projects:
                note(SEFIROT, sefirah.id, Awareness.HEARD)
        return {category: entries for category, entries in codex.items() if entries}

    def name(self, category: str, key: str) -> str:
        """条目的显示名称。"""
        content = self._content
        if category == PATHWAYS:
            pathway, number = key.split(":")
            item = content.pathways.get(pathway)
            if item is None:
                return key
            return f"{item.name}·{content.sequence(pathway, int(number)).name}"
        tables: dict[str, dict[str, object]] = {
            PEOPLE: dict(content.npcs),
            FACTIONS: dict(content.factions),
            PLACES: dict(content.locations),
            REALMS: dict(content.locations),
            BOONS: dict(content.pathways),
            SEFIROT: dict(content.sefirot),
        }
        if category == FORMULAS:
            if key in content.formulas:
                formula = content.formulas[key]
                sequence = content.sequence(formula.pathway, formula.sequence)
                return f"{sequence.name}配方"
            entry: object = content.materials.get(key)
        else:
            entry = tables.get(category, {}).get(key)
        return str(getattr(entry, "name", key))
