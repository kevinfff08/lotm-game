"""批量模拟：按途径与种子运行多局自动人生并汇总统计。"""

from collections import Counter
from dataclasses import dataclass, field

from engine.assembly import Engine
from engine.genesis import LifeFactory, LifeSetup
from engine.session import GameSession
from schemas.config_simulation import SimulationConfig
from schemas.stats import Attribute
from simulation.autoplayer import AutoPlayer, Policy

TOP_SEQUENCE = 10
REPORTED_SEQUENCES = (9, 8, 7, 5, 4, 2, 0)


@dataclass(slots=True)
class PathwayStats:
    """一条途径的模拟统计。"""

    lives: int = 0
    reached: Counter[int] = field(default_factory=Counter)
    endings: Counter[str] = field(default_factory=Counter)
    causes: Counter[str] = field(default_factory=Counter)
    years: int = 0
    steps: int = 0

    def share_at_least(self, sequence: int) -> float:
        """达到某序列或更高的比例。"""
        hit = sum(count for seq, count in self.reached.items() if seq <= sequence)
        return hit / self.lives if self.lives else 0.0


class BatchSimulator:
    """运行批量模拟。"""

    def __init__(
        self, engine: Engine, config: SimulationConfig, background: str, location: str
    ) -> None:
        self._engine = engine
        self._config = config
        self._background = background
        self._location = location

    def run(
        self, pathway: str, persona: str, lives: int, first_seed: int = 0
    ) -> PathwayStats:
        """以某种玩家风格模拟某意向途径的多局人生。"""
        stats = PathwayStats()
        factory = LifeFactory(self._engine)
        for seed in range(first_seed, first_seed + lives):
            setup = LifeSetup(
                name="模拟者",
                background=self._background,
                location=self._location,
                age=self._engine.config.start.age_min + seed % self._config.age_spread,
                allocation={a: self._config.points_each for a in Attribute},
                intent=pathway,
                seed=seed,
                practice=True,
            )
            session = GameSession(self._engine, factory.create(setup))
            policy = Policy(
                target=pathway,
                config=self._config,
                persona=self._config.personas[persona],
            )
            steps = AutoPlayer(session, policy, seed).play()
            run = session.run
            best = min(
                (int(e.split(":")[1]) for e in run.character.history),
                default=TOP_SEQUENCE,
            )
            stats.lives += 1
            stats.reached[best] += 1
            stats.endings[run.ending or "未终结"] += 1
            stats.causes[run.death_cause or "无"] += 1
            stats.years += self._engine.calendar.full_years(
                self._engine.calendar.start_day, run.world.day
            )
            stats.steps += steps
        return stats

    def report(self, pathway: str, persona: str, stats: PathwayStats) -> str:
        """一条途径在某种风格下的中文摘要。"""
        name = self._engine.content.pathways[pathway].name
        years = stats.years / max(stats.lives, 1)
        lines = [
            f"{name}·{persona}：{stats.lives}局，平均{years:.1f}年，"
            f"平均决策{stats.steps // max(stats.lives, 1)}步",
            "  到达比例："
            + "  ".join(
                f"序列{s}≥{stats.share_at_least(s):.0%}" for s in REPORTED_SEQUENCES
            ),
            "  死因：" + "，".join(f"{k}{v}" for k, v in stats.causes.most_common(5)),
        ]
        return "\n".join(lines)
