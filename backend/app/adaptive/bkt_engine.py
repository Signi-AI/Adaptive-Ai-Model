"""Bayesian Knowledge Tracing (BKT). Pure Python, offline, deterministic."""
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional


@dataclass(frozen=True)
class BKTParams:
    p_init: float = 0.20    # knows the skill before any practice
    p_learn: float = 0.15   # learns it after one opportunity
    p_slip: float = 0.10    # knows it but answers wrong
    p_guess: float = 0.20   # does not know it but answers right
    p_forget: float = 0.0   # 0 = classic BKT

    def __post_init__(self):
        for name, value in vars(self).items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        # Higher values would make a correct answer count against the student.
        if self.p_slip >= 0.5 or self.p_guess >= 0.5:
            raise ValueError("p_slip and p_guess must be below 0.5")


# Starting values only; calibrate them with real answer data.
DIFFICULTY_PARAMS: Mapping[str, BKTParams] = {
    "easy": BKTParams(p_slip=0.08, p_guess=0.30),
    "medium": BKTParams(),
    "hard": BKTParams(p_slip=0.18, p_guess=0.10),
}


class BKTEngine:
    def __init__(self, params: Optional[Mapping[str, BKTParams]] = None):
        self.params = dict(params or DIFFICULTY_PARAMS)

    def initial(self) -> float:
        return self.params["medium"].p_init

    def predict_correct(self, p_known: float, difficulty: str = "medium") -> float:
        p = self.params[difficulty]
        return p_known * (1 - p.p_slip) + (1 - p_known) * p.p_guess

    def update(self, p_known: float, correct: bool, difficulty: str = "medium") -> float:
        """Return P(known) after observing one answer."""
        if not 0.0 <= p_known <= 1.0:
            raise ValueError("p_known must be between 0 and 1")
        p = self.params[difficulty]
        if correct:
            known = p_known * (1 - p.p_slip)
            unknown = (1 - p_known) * p.p_guess
        else:
            known = p_known * p.p_slip
            unknown = (1 - p_known) * (1 - p.p_guess)
        total = known + unknown
        posterior = known / total if total else p_known
        result = posterior * (1 - p.p_forget) + (1 - posterior) * p.p_learn
        # Never reach total certainty, so later evidence can still move it.
        return min(0.999, max(0.001, result))

    def replay(self, answers: Iterable[tuple]) -> float:
        """Rebuild P(known) from (correct, difficulty) pairs, oldest first."""
        p_known = self.initial()
        for correct, difficulty in answers:
            p_known = self.update(p_known, correct, difficulty)
        return p_known

    @staticmethod
    def mastery_percent(p_known: float) -> float:
        return round(p_known * 100, 1)

    @staticmethod
    def next_difficulty(p_known: float) -> str:
        if p_known < 0.40:
            return "easy"
        return "medium" if p_known < 0.75 else "hard"