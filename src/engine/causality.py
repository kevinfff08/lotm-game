"""特殊因果：命运片段、替身、环、体内封印与命运重掷的结算（设计第十九篇）。"""

from schemas.causality import CausalityRecord, LoopSpec, LoopState, SealSpec, SealState
from schemas.character import CharacterState
from schemas.config import GameConfig
from schemas.effects import Effect
from schemas.stats import Stat
from schemas.world_state import RunState

KIND_FATE = "命运"
KIND_DOUBLE = "替身"
KIND_LOOP = "环"
KIND_SEAL = "封印"
KIND_NOTE = "记录"


class CausalityKeeper:
    """维护角色身上的特殊因果状态并写入记录。"""

    def __init__(self, config: GameConfig) -> None:
        self._cfg = config.causality

    def fragment_cap(self, character: CharacterState) -> int:
        """可积压的命运片段上限；越级接受恩赐时减少。"""
        skipped = any(contract.skipped for contract in character.boons.values())
        return self._cfg.fragment_cap_skipped if skipped else self._cfg.fragment_cap

    def apply(self, effect: Effect, run: RunState) -> list[str]:
        """结算效果中的特殊因果字段。"""
        notes: list[str] = []
        character = run.character
        state = character.causality
        if effect.fate_fragments:
            cap = self.fragment_cap(character)
            before = state.fragments
            state.fragments = min(max(before + effect.fate_fragments, 0), cap)
            if state.fragments != before:
                text = f"命运片段 {before} → {state.fragments}（上限{cap}）"
                notes.append(self._record(run, KIND_FATE, text))
        if effect.doubles:
            state.doubles = max(state.doubles + effect.doubles, 0)
            notes.append(self._record(run, KIND_DOUBLE, f"可用替身：{state.doubles}"))
        if effect.loop is not None:
            notes.append(self.start_loop(run, effect.loop))
        if effect.loop_reset and state.loop is not None:
            notes.append(self._reset_loop(run))
        if effect.end_loop and state.loop is not None:
            notes.append(self._close_loop(run))
        if effect.add_seal is not None:
            notes.append(self._seal(run, effect.add_seal))
        for seal_id in effect.break_seals:
            seal = state.seals.pop(seal_id, None)
            if seal is not None:
                notes.append(
                    self._record(run, KIND_SEAL, f"「{seal.name}」的封印不复存在")
                )
        if effect.causality_note:
            notes.append(self._record(run, KIND_NOTE, effect.causality_note))
        return notes

    def start_loop(self, run: RunState, spec: LoopSpec) -> str:
        """构建一个环；同一时间只维持一个，新环取代旧环。"""
        character = run.character
        snapshot = {stat: _read(character, stat) for stat in spec.resets}
        character.causality.loop = LoopState(
            name=spec.name,
            cycles_left=spec.cycles,
            snapshot=snapshot,
            started_day=run.world.day,
        )
        return self._record(
            run, KIND_LOOP, f"构建「{spec.name}」，可循环{spec.cycles}次"
        )

    def daily(self, run: RunState) -> int:
        """封印每日泄露：返回附加负荷，并结算人性侵蚀与污染。"""
        character = run.character
        load = 0
        for seal in character.causality.seals.values():
            load += seal.leak_load
            if seal.leak_humanity:
                character.humanity = max(character.humanity - seal.leak_humanity, 0)
            for source, amount in seal.pollution.items():
                character.pollution[source] = (
                    character.pollution.get(source, 0) + amount
                )
        return load

    def intercept_death(self, run: RunState, notes: list[str]) -> bool:
        """死亡时先结算替身，再结算环；成功拦截返回真。"""
        character = run.character
        state = character.causality
        if state.doubles > 0:
            state.doubles -= 1
            character.life = max(character.life, 1)
            notes.append(self._record(run, KIND_DOUBLE, "替身代你承受了这次死亡"))
            return True
        if state.loop is not None and state.loop.cycles_left > 0:
            notes.append(self._reset_loop(run))
            character.life = max(character.life, 1)
            return True
        return False

    def reroll_cost(
        self, character: CharacterState, permissions: set[str]
    ) -> int | None:
        """可用的命运重掷代价；不可用时为空。"""
        cfg = self._cfg
        if cfg.reroll_permission not in permissions:
            return None
        if character.spirituality < cfg.reroll_spirit:
            return None
        return cfg.reroll_spirit

    def _reset_loop(self, run: RunState) -> str:
        character = run.character
        loop = character.causality.loop
        assert loop is not None
        for stat, value in loop.snapshot.items():
            _write(character, stat, value)
        loop.cycles_left -= 1
        text = f"「{loop.name}」复位，余{loop.cycles_left}次"
        if loop.cycles_left <= 0:
            note = self._record(run, KIND_LOOP, text)
            return note + "；" + self._close_loop(run)
        return self._record(run, KIND_LOOP, text)

    def _close_loop(self, run: RunState) -> str:
        character = run.character
        loop = character.causality.loop
        assert loop is not None
        character.causality.loop = None
        character.flags.add(self._cfg.loop_end_flag)
        return self._record(run, KIND_LOOP, f"「{loop.name}」走向注定的命运")

    def _seal(self, run: RunState, spec: SealSpec) -> str:
        run.character.causality.seals[spec.id] = SealState(
            name=spec.name,
            leak_load=spec.leak_load,
            leak_humanity=spec.leak_humanity,
            pollution=dict(spec.pollution),
        )
        return self._record(run, KIND_SEAL, f"体内封印：「{spec.name}」")

    def _record(self, run: RunState, kind: str, text: str) -> str:
        run.character.causality.records.append(
            CausalityRecord(day=run.world.day, kind=kind, text=text)
        )
        return text


def _read(character: CharacterState, stat: Stat) -> int:
    values = {
        Stat.CASH: character.cash,
        Stat.LIFE: character.life,
        Stat.SPIRITUALITY: character.spirituality,
        Stat.FATIGUE: character.fatigue,
        Stat.LOAD: character.load,
        Stat.HUMANITY: character.humanity,
        Stat.INDULGENCE: character.indulgence,
        Stat.LIFE_MAX: character.life_max,
    }
    return values[stat]


def _write(character: CharacterState, stat: Stat, value: int) -> None:
    names = {
        Stat.CASH: "cash",
        Stat.LIFE: "life",
        Stat.SPIRITUALITY: "spirituality",
        Stat.FATIGUE: "fatigue",
        Stat.LOAD: "load",
        Stat.HUMANITY: "humanity",
        Stat.INDULGENCE: "indulgence",
        Stat.LIFE_MAX: "life_max",
    }
    setattr(character, names[stat], value)
