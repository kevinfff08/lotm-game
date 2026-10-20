"""内容检查入口：加载内容目录并返回全部问题（供脚本与测试使用）。"""

from pathlib import Path

from content.library import DEFAULT_DATA_DIR, ContentError, ContentLibrary
from content.validation import ContentValidator
from foundation.typed_toml import TypedTomlError


class ContentChecker:
    """加载并校验内容目录。"""

    def __init__(self, strict: bool) -> None:
        self._validator = ContentValidator(strict=strict)

    def problems(self, directory: Path = DEFAULT_DATA_DIR) -> list[str]:
        """全部问题；格式错误时只报告格式问题。"""
        try:
            library = ContentLibrary.load(directory)
        except TypedTomlError as error:
            return [f"格式错误：{error}"]
        except ContentError as error:
            return error.problems
        return self._validator.problems(library)

    def summary(self, directory: Path = DEFAULT_DATA_DIR) -> str:
        """内容规模摘要。"""
        library = ContentLibrary.load(directory)
        practices = sum(
            len(seq.practices) for p in library.pathways.values() for seq in p.sequences
        )
        return (
            f"途径 {len(library.pathways)}，事件 {len(library.events)}，"
            f"实践情境引用 {practices}，项目 {len(library.projects)}，"
            f"材料 {len(library.materials)}，配方 {len(library.formulas)}，"
            f"势力 {len(library.factions)}，人物 {len(library.npcs)}，"
            f"地点 {len(library.locations)}"
        )
