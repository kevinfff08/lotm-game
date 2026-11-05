"""内容读取：把 src/content/data 下的全部 TOML 文件读成内容库。

pathways/ 下每个文件写一条途径，world/ 下写途径组、源质、外神、纪元与地图，
其余子目录的文件可以混写人物、势力、地点、事件、物品、生物与术语。
"""

from pathlib import Path

from foundation.typed_toml import TypedTomlReader
from schemas.files import EntryFile, PathwayFile, WorldFile
from schemas.library import Library

DATA_ROOT = Path(__file__).resolve().parent / "data"
PATHWAY_DIR = "pathways"
WORLD_DIR = "world"


class ContentLoader:
    """按目录读取数据文件；文件按路径排序，读取结果与文件系统顺序无关。"""

    def __init__(self, root: Path = DATA_ROOT) -> None:
        self._root = root
        self._reader = TypedTomlReader()

    def load(self) -> Library:
        """读取全部文件；任何字段不符都会抛出 TypedTomlError。"""
        pathway_files = [
            self._reader.load_file(path, PathwayFile)
            for path in self._files(PATHWAY_DIR)
        ]
        world_files = [
            self._reader.load_file(path, WorldFile) for path in self._files(WORLD_DIR)
        ]
        entry_files = [
            self._reader.load_file(path, EntryFile)
            for path in sorted(self._root.rglob("*.toml"))
            if path.relative_to(self._root).parts[0] not in (PATHWAY_DIR, WORLD_DIR)
        ]
        return Library(
            pathways=tuple(file.pathway for file in pathway_files),
            groups=tuple(item for file in world_files for item in file.groups),
            sefirot=tuple(item for file in world_files for item in file.sefirot),
            deities=tuple(item for file in world_files for item in file.deities),
            eras=tuple(item for file in world_files for item in file.eras),
            maps=tuple(item for file in world_files for item in file.maps),
            people=tuple(item for file in entry_files for item in file.people),
            factions=tuple(item for file in entry_files for item in file.factions),
            locations=tuple(item for file in entry_files for item in file.locations),
            events=tuple(item for file in entry_files for item in file.events),
            artifacts=tuple(item for file in entry_files for item in file.artifacts),
            creatures=tuple(item for file in entry_files for item in file.creatures),
            terms=tuple(item for file in entry_files for item in file.terms),
        )

    def _files(self, folder: str) -> list[Path]:
        return sorted((self._root / folder).glob("*.toml"))
