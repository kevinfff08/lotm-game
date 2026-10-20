"""可设种子的随机源：游戏中所有随机都经由这里，保证同种子可复现。"""

import hashlib
import random
from collections.abc import Sequence


class RandomSource:
    """带种子的随机源，可按标签派生互不干扰的子随机源。"""

    def __init__(self, seed: int) -> None:
        self._seed = seed
        self._random = random.Random(seed)

    @property
    def seed(self) -> int:
        """本随机源的种子。"""
        return self._seed

    def chance(self, probability: float) -> bool:
        """以给定概率返回 True；概率越界时按 0 或 1 处理。"""
        return self._random.random() < probability

    def integer(self, low: int, high: int) -> int:
        """返回闭区间 [low, high] 内的均匀随机整数。"""
        return self._random.randint(low, high)

    def unit(self) -> float:
        """返回 [0, 1) 内的均匀随机数。"""
        return self._random.random()

    def pick[T](self, items: Sequence[T]) -> T:
        """从非空序列中均匀取一个元素。"""
        if not items:
            raise ValueError("不能从空序列中取值")
        return self._random.choice(items)

    def weighted_pick[T](self, items: Sequence[T], weights: Sequence[float]) -> T:
        """按权重取一个元素；权重必须非负且总和为正。"""
        if len(items) != len(weights):
            raise ValueError("元素与权重数量不一致")
        if any(weight < 0 for weight in weights) or sum(weights) <= 0:
            raise ValueError("权重必须非负且总和为正")
        return self._random.choices(items, weights=weights, k=1)[0]

    def shuffled[T](self, items: Sequence[T]) -> list[T]:
        """返回打乱顺序后的新列表，不修改原序列。"""
        result = list(items)
        self._random.shuffle(result)
        return result

    def derive(self, label: str) -> RandomSource:
        """按标签派生一个独立的子随机源；同种子同标签总得到同一序列。"""
        digest = hashlib.sha256(f"{self._seed}:{label}".encode()).digest()
        return RandomSource(int.from_bytes(digest[:8], "big"))
