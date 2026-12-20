"""Circuit timing, checkpoint order and drift chains."""

from dataclasses import dataclass, field

from pygame import Vector2

from gullyshift.physics import Car
from gullyshift.track import Track, make_gates

COUNTDOWN = 3.0
LAPS = 3


@dataclass
class DriftScore:
    banked: int = 0
    chain: float = 0
    duration: float = 0
    grace: float = 0
    multiplier: int = 1

    def step(self, sliding: bool, speed: float, dt: float, impact: float = 0):
        if impact > 35:
            self.clear_chain()
        elif sliding:
            self.duration += dt
            self.multiplier = min(5, 1 + int(self.duration / 1.5))
            self.chain += speed * dt * 0.65
            self.grace = 0.8
        elif self.grace > 0:
            self.grace = max(0, self.grace - dt)
            if self.grace == 0:
                self.banked += int(self.chain * self.multiplier)
                self.clear_chain()

    def clear_chain(self):
        self.chain = 0
        self.duration = 0
        self.grace = 0
        self.multiplier = 1

    @property
    def total(self) -> int:
        return self.banked + int(self.chain * self.multiplier)

    def finish(self):
        self.banked = self.total
        self.clear_chain()


@dataclass
class Race:
    track: Track
    countdown: float = COUNTDOWN
    target_laps: int | None = LAPS
    time_limit: float | None = None
    elapsed: float = 0
    lap_elapsed: float = 0
    completed: int = 0
    next_gate: int = 1
    finished: bool = False
    lap_times: list[float] = field(default_factory=list)
    drift: DriftScore = field(default_factory=DriftScore)

    def __post_init__(self):
        self.gates = make_gates(self.track)

    def step(self, previous: Vector2, car: Car, dt: float):
        if self.finished or self.countdown > 0:
            return
        self.elapsed += dt
        self.lap_elapsed += dt
        self.drift.step(car.sliding, car.velocity.length(), dt, car.impact)
        if self.time_limit is not None and self.elapsed >= self.time_limit:
            self.finished = True
            self.drift.finish()
            return
        if self.gates[self.next_gate].crossed(previous, car.position):
            if self.next_gate == 0:
                self.completed += 1
                self.lap_times.append(self.lap_elapsed)
                self.lap_elapsed = 0
                if self.target_laps is not None and self.completed >= self.target_laps:
                    self.finished = True
                    self.drift.finish()
            self.next_gate = (self.next_gate + 1) % len(self.gates)

    @property
    def lap(self) -> int:
        return min(self.completed + 1, self.target_laps) if self.target_laps else self.completed + 1


def format_time(seconds: float) -> str:
    centis = max(0, int(seconds * 100))
    return f"{centis // 6000:02}:{centis // 100 % 60:02}.{centis % 100:02}"
