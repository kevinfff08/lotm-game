"""运行数据的存放：存档与跨局卷宗，位于 LOTM_GAME_HOME（默认用户目录下）。"""

import json
import os
from pathlib import Path

from foundation.snapshot import SnapshotCodec
from schemas.archive import ArchiveState, LifeRecord
from schemas.world_state import RunState

HOME_ENV = "LOTM_GAME_HOME"
DEFAULT_HOME = Path.home() / ".lotm_game"
SAVE_FILE = "current_life.json"
ARCHIVE_FILE = "archive.json"
# 玩法改版后删除的角色字段（谋生、住所、借款、训练与寿命）；读旧存档时丢弃
RETIRED_CHARACTER_FIELDS = ("lifespan_day", "residence", "job", "loan", "training")


class GameStore:
    """读写当前人生存档与跨局卷宗。"""

    def __init__(self, home: Path | None = None) -> None:
        configured = os.environ.get(HOME_ENV)
        self._home = home or (Path(configured) if configured else DEFAULT_HOME)
        self._codec = SnapshotCodec()

    @property
    def home(self) -> Path:
        """运行数据目录。"""
        return self._home

    def has_save(self) -> bool:
        """是否有可继续的人生。"""
        return (self._home / SAVE_FILE).is_file()

    def save(self, run: RunState) -> None:
        """保存当前人生（先写临时文件再替换，避免半截存档）。"""
        self._write(SAVE_FILE, self._codec.dumps(run))

    def load(self) -> RunState:
        """读取当前人生。"""
        data = json.loads((self._home / SAVE_FILE).read_text(encoding="utf-8"))
        character = data.get("character", {})
        for name in RETIRED_CHARACTER_FIELDS:
            character.pop(name, None)
        return self._codec.loads(json.dumps(data), RunState, SAVE_FILE)

    def clear_save(self) -> None:
        """人生结束后删除可继续的存档。"""
        (self._home / SAVE_FILE).unlink(missing_ok=True)

    def archive(self) -> ArchiveState:
        """读取跨局卷宗；不存在时为空卷宗。"""
        path = self._home / ARCHIVE_FILE
        if not path.is_file():
            return ArchiveState()
        return self._codec.loads(
            path.read_text(encoding="utf-8"), ArchiveState, ARCHIVE_FILE
        )

    def record_life(
        self,
        run: RunState,
        record: LifeRecord,
        perks: set[str],
        codex: dict[str, dict[str, int]] | None = None,
    ) -> ArchiveState:
        """把结束的人生并入卷宗；练习人生不解锁新的传承资格。"""
        archive = self.archive()
        archive.lives.append(record)
        archive.endings[record.ending] = archive.endings.get(record.ending, 0) + 1
        archive.sequences.update(run.character.history)
        archive.pathways_heard.update(
            entry.split(":")[0] for entry in run.character.history
        )
        if not run.practice_run:
            archive.perks.update(perks)
        for category, entries in (codex or {}).items():
            known = archive.codex.setdefault(category, {})
            for key, level in entries.items():
                known[key] = max(known.get(key, 0), level)
        self._write(ARCHIVE_FILE, self._codec.dumps(archive))
        return archive

    def _write(self, name: str, text: str) -> None:
        self._home.mkdir(parents=True, exist_ok=True)
        target = self._home / name
        temp = target.with_suffix(".tmp")
        temp.write_text(text, encoding="utf-8")
        temp.replace(target)
