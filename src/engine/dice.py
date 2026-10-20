"""骰子：从一局的种子与抽取计数派生随机源，读档后结果不变。"""

from foundation.random_source import RandomSource
from schemas.world_state import RunState


class Dice:
    """为一局人生提供可复现的随机源。"""

    def source(self, run: RunState, label: str) -> RandomSource:
        """取一个新的随机源并推进本局抽取计数。"""
        run.rng_draws += 1
        return RandomSource(run.seed).derive(f"{run.world.day}:{run.rng_draws}:{label}")

    def roll(self, run: RunState, label: str, sides: int) -> int:
        """掷一个一至 sides 的骰子。"""
        return self.source(run, label).integer(1, sides)
