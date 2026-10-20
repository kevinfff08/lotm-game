"""旅行：可达路线、费用与日数（设计第十一篇）。"""

from dataclasses import dataclass

from content.library import ContentLibrary
from engine.conditions import ConditionEvaluator
from schemas.config import GameConfig
from schemas.world import Route
from schemas.world_state import RunState


@dataclass(frozen=True, slots=True)
class Destination:
    """一条从当前位置出发的路线。"""

    location: str
    name: str
    days: int
    cost: int
    mode: str
    reasons: tuple[str, ...]


class TravelPlanner:
    """列出可走的路线。"""

    def __init__(
        self,
        content: ContentLibrary,
        config: GameConfig,
        conditions: ConditionEvaluator,
    ) -> None:
        self._content = content
        self._war_closes = config.world.war_closes_routes
        self._conditions = conditions

    def destinations(self, run: RunState) -> list[Destination]:
        """当前位置出发的全部路线及缺项。"""
        here = run.character.location
        result: list[Destination] = []
        for route in self._content.routes:
            if here not in (route.a, route.b):
                continue
            other = route.b if route.a == here else route.a
            result.append(
                Destination(
                    location=other,
                    name=self._content.locations[other].name,
                    days=route.days,
                    cost=route.cost_pence,
                    mode=route.mode,
                    reasons=tuple(self._blockers(run, route)),
                )
            )
        return result

    def _blockers(self, run: RunState, route: Route) -> list[str]:
        reasons = self._conditions.missing(route.requires, run)
        if run.character.cash < route.cost_pence:
            reasons.append(f"需要{route.cost_pence}便士")
        if route.war_sensitive:
            region = self._content.locations[run.character.location].region
            state = run.world.regions.get(region)
            if state is not None and state.war > self._war_closes:
                reasons.append("战争封锁了这条路")
        return reasons
