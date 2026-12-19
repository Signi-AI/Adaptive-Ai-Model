"""Prerequisite-aware learning path: weakest ready topic first."""
import heapq
from dataclasses import dataclass
from typing import Mapping, Optional, Sequence


@dataclass(frozen=True)
class PathStep:
    topic_id: str
    mastery: float           # 0-100
    ready: bool              # all prerequisites already mastered
    blocked_by: tuple


class LearningPathEngine:
    def __init__(self, prerequisites: Mapping[str, Sequence[str]], goal: float = 80.0):
        """prerequisites maps every topic id to the ids it depends on."""
        self.graph = {t: tuple(dict.fromkeys(p)) for t, p in prerequisites.items()}
        self.goal = goal
        unknown = {p for ps in self.graph.values() for p in ps} - self.graph.keys()
        if unknown:
            raise ValueError(f"Unknown prerequisite topics: {sorted(unknown)}")
        self._order({t: 0.0 for t in self.graph}, set(self.graph))  # cycle check

    def build(self, mastery: Mapping[str, float], target: Optional[str] = None) -> list:
        """Topics still below goal. Missing mastery counts as 0."""
        scope = set(self.graph) if target is None else self._ancestors(target, mastery)
        todo = {t for t in scope if mastery.get(t, 0.0) < self.goal}
        steps = []
        for topic in self._order(mastery, todo):
            blocked = tuple(p for p in self.graph[topic] if mastery.get(p, 0.0) < self.goal)
            steps.append(PathStep(topic, mastery.get(topic, 0.0), not blocked, blocked))
        return steps

    def recommend(self, mastery: Mapping[str, float]) -> Optional[str]:
        steps = self.build(mastery)
        return steps[0].topic_id if steps else None

    def _ancestors(self, target: str, mastery: Mapping[str, float]) -> set:
        """Target plus the unmastered prerequisites leading to it."""
        if target not in self.graph:
            raise KeyError(target)
        seen, stack = set(), [target]
        while stack:
            topic = stack.pop()
            if topic not in seen:
                seen.add(topic)
                stack.extend(p for p in self.graph[topic] if mastery.get(p, 0.0) < self.goal)
        return seen

    def _order(self, mastery: Mapping[str, float], todo: set) -> list:
        waiting = {t: sum(p in todo for p in self.graph[t]) for t in todo}
        heap = [(mastery.get(t, 0.0), t) for t, n in waiting.items() if n == 0]
        heapq.heapify(heap)
        order = []
        while heap:
            _, topic = heapq.heappop(heap)
            order.append(topic)
            for other in todo:
                if topic in self.graph[other]:
                    waiting[other] -= 1
                    if waiting[other] == 0:
                        heapq.heappush(heap, (mastery.get(other, 0.0), other))
        if len(order) != len(todo):
            raise ValueError("Prerequisite graph contains a cycle")
        return order