"""Turns a student's answer history into per-topic insights."""
from dataclasses import dataclass
from datetime import datetime
from statistics import mean, median
from typing import Iterable, Optional


@dataclass(frozen=True)
class Attempt:
    topic_id: str
    correct: bool
    difficulty: str
    timestamp: datetime
    response_seconds: Optional[float] = None


@dataclass(frozen=True)
class TopicReport:
    topic_id: str
    attempts: int
    accuracy: float              # 0-1
    recent_accuracy: float       # last `window` attempts
    trend: str                   # improving | declining | steady | insufficient_data
    wrong_streak: int
    median_seconds: Optional[float]
    flags: tuple


class PerformanceAnalyzer:
    def __init__(self, window: int = 5, fast_seconds: float = 3.0):
        if window < 1:
            raise ValueError("window must be at least 1")
        self.window = window
        self.fast_seconds = fast_seconds

    def analyze(self, attempts: Iterable[Attempt]) -> list:
        """One report per topic, weakest recent accuracy first."""
        topics = {}
        for a in sorted(attempts, key=lambda a: a.timestamp):
            topics.setdefault(a.topic_id, []).append(a)
        reports = [self._report(t, items) for t, items in topics.items()]
        return sorted(reports, key=lambda r: (r.recent_accuracy, -r.wrong_streak, r.topic_id))

    def _report(self, topic_id: str, items: list) -> TopicReport:
        results = [a.correct for a in items]
        recent = items[-self.window:]
        streak = 0
        for correct in reversed(results):
            if correct:
                break
            streak += 1
        times = [a.response_seconds for a in items if a.response_seconds is not None]
        recent_accuracy = mean(a.correct for a in recent)
        flags = []
        if streak >= 3:
            flags.append("struggling")
        if len(items) >= 3 and recent_accuracy < 0.5:
            flags.append("needs_review")
        rushed = sum(
            not a.correct and a.response_seconds is not None
            and a.response_seconds < self.fast_seconds for a in recent)
        if rushed >= 2:
            flags.append("possible_guessing")
        return TopicReport(
            topic_id, len(items), mean(results), recent_accuracy,
            self._trend(results), streak,
            median(times) if times else None, tuple(flags))

    def _trend(self, results: list) -> str:
        if len(results) < 6:
            return "insufficient_data"
        half = min(self.window, len(results) // 2)
        change = mean(results[-half:]) - mean(results[-2 * half:-half])
        if change > 0.15:
            return "improving"
        return "declining" if change < -0.15 else "steady"