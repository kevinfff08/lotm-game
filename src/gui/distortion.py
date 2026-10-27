"""失控异化：只改变叙述层文字，绝不改动数字、选项、费用与日期（设计第五、十二篇）。"""

from foundation.random_source import RandomSource
from schemas.config_ui import UiConfig

STAGE_ECHO = 1
STAGE_EROSION = 2
STAGE_RIFT = 3
STAGE_CRITICAL = 4
PERCENT = 100


class NarrativeDistorter:
    """按失控阶段异化一段叙述文字。"""

    def __init__(self, config: UiConfig) -> None:
        self._cfg = config.distortion

    def apply(self, text: str, stage: int, seed: int, stable: bool) -> str:
        """返回异化后的叙述；稳定文本模式或稳定阶段原样返回。"""
        if stable or stage < STAGE_ECHO or not text:
            return text
        source = RandomSource(seed)
        result = self._echo(text, source)
        if stage >= STAGE_EROSION:
            result = self._erode(result, source)
        if stage >= STAGE_RIFT:
            result += "\n" + source.pick(self._cfg.hallucinations)
        return result

    def _echo(self, text: str, source: RandomSource) -> str:
        letters = [
            i for i, ch in enumerate(text) if not ch.isdigit() and not ch.isspace()
        ]
        if not letters:
            return text
        index = source.pick(letters)
        return text[: index + 1] + text[index] + text[index + 1 :]

    def _erode(self, text: str, source: RandomSource) -> str:
        chars = list(text)
        candidates = [
            i for i, ch in enumerate(chars) if not ch.isdigit() and not ch.isspace()
        ]
        count = len(candidates) * self._cfg.erosion_percent // PERCENT
        for index in source.shuffled(candidates)[:count]:
            chars[index] = chars[index] + source.pick(self._cfg.glitch_marks)
        return "".join(chars)
