"""Race modes, route following, traffic and vehicle contact."""

import math
from dataclasses import dataclass

from pygame import Vector2

from gullyshift.garage import Appearance, Handling
from gullyshift.physics import Car, Input
from gullyshift.race import Race
from gullyshift.track import Track

MODES = ("Circuit Race", "Drift Challenge", "Time Trial")
MODE_IDS = ("circuit", "drift", "time_trial")
DRIFT_SECONDS = 90


def angle_difference(a: float, b: float) -> float:
    return (a - b + math.pi) % math.tau - math.pi


@dataclass
class Driver:
    car: Car
    lane: float
    pace: float
    race: Race | None = None
    controls: Input = Input()
    decision: float = 0
    stuck: float = 0
    recovery: float = 0
    along: float | None = None

    def drive_input(self, track: Track, others: list[Car], dt: float) -> Input:
        self.decision -= dt
        speed = self.car.velocity.length()
        if speed < 18:
            self.stuck += dt
        else:
            self.stuck = 0
        if self.stuck > 2 and self.recovery <= 0:
            self.recovery = 1.25
            self.stuck = 0
        if self.recovery > 0:
            self.recovery -= dt
            controls = Input(brake=True, steer=-1 if self.lane >= 0 else 1)
        else:
            if self.decision <= 0:
                self.decision = 0.05
                along = track.progress(self.car.position, self.along)
                self.along = along
                lookahead = 40 + min(speed, 240) * 0.25
                point, tangent = track.sample(along + lookahead)
                side = Vector2(-tangent.y, tangent.x)
                lane = self.lane
                forward = Vector2(math.cos(self.car.heading), math.sin(self.car.heading))
                for other in others:
                    delta = other.position - self.car.position
                    if (
                        0 < delta.dot(forward) < 65
                        and abs(delta.dot(Vector2(-forward.y, forward.x))) < 22
                    ):
                        lane = -30 if self.lane >= 0 else 30
                        break
                target = point + side * lane
                delta = target - self.car.position
                angle = angle_difference(math.atan2(delta.y, delta.x), self.car.heading)
                _, before = track.sample(along + 20)
                _, after = track.sample(along + 100)
                bend = (
                    abs(
                        angle_difference(
                            math.atan2(after.y, after.x), math.atan2(before.y, before.x)
                        )
                    )
                    / 80
                )
                corner_speed = math.sqrt(1.0 / max(bend, 0.00001)) * 10
                target_speed = min(self.pace, max(75, corner_speed))
                self.controls = Input(
                    throttle=float(speed < target_speed),
                    brake=speed > target_speed + 18,
                    steer=max(-1, min(1, angle * 2.8)),
                )
            controls = self.controls
        return controls

    def step(self, track: Track, others: list[Car], dt: float, wet=False):
        self.car.step(self.drive_input(track, others, dt), track, dt, wet)


def resolve_contact(a: Car, b: Car):
    delta = b.position - a.position
    distance = delta.length()
    radius = 34
    if distance >= radius:
        return
    normal = delta / distance if distance > 1e-6 else Vector2(1, 0)
    overlap = (radius - distance) / 2
    a.position -= normal * overlap
    b.position += normal * overlap
    closing = (a.velocity - b.velocity).dot(normal)
    if closing > 0:
        impulse = normal * closing * 0.65
        a.velocity -= impulse
        b.velocity += impulse
        a.impact = max(a.impact, closing)
        b.impact = max(b.impact, closing)


class Session:
    def __init__(self, track: Track, player: Car, mode: str = "circuit", wet=False):
        if mode not in MODE_IDS:
            raise ValueError("Invalid race mode")
        self.track, self.player, self.mode = track, player, mode
        self.wet = wet
        self.race = Race(
            track,
            target_laps=3 if mode == "circuit" else 1 if mode == "time_trial" else None,
            time_limit=DRIFT_SECONDS if mode == "drift" else None,
        )
        self.rivals = []
        self.traffic = []
        self.rank = 1
        self.rank_timer = 0.0
        if mode == "circuit":
            for i, (pos, tangent) in enumerate(track.grid_slots()):
                lane, pace = ((-25, 175), (25, 165), (-25, 155))[i]
                car = Car(
                    pos,
                    math.atan2(tangent.y, tangent.x),
                    tune=Handling(acceleration=235 + i * 5, handling=1.38, grip=8),
                    appearance=Appearance(paint=i + 1, body=(i + 1) % 3, decal=i % 3),
                )
                self.rivals.append(Driver(car, lane, pace, Race(track, countdown=0)))
        if mode in ("circuit", "drift"):
            for i, fraction in enumerate((0.18, 0.39, 0.62, 0.83)):
                pos, tangent = track.sample(track.length * fraction)
                lane = (-1 if i % 2 else 1) * 34
                car = Car(
                    pos + Vector2(-tangent.y, tangent.x) * lane,
                    math.atan2(tangent.y, tangent.x),
                    velocity=tangent * (65 + i * 4),
                    appearance=Appearance(paint=(i + 2) % 4),
                )
                self.traffic.append(Driver(car, lane, 65 + i * 4))

    def progress(self, race: Race, car: Car) -> float:
        segment = (race.next_gate - 1) % len(race.gates)
        if self.track.gate_indices:
            indices = self.track.gate_indices
            start = self.track.distances[indices[segment]]
            end = self.track.distances[indices[(segment + 1) % len(indices)]]
            span = (end - start) % self.track.length
        else:
            span = self.track.length / len(race.gates)
            start = segment * span
        if self.track.gate_indices:
            along = self.track.progress(
                car.position, (start + span / 2) % self.track.length, span / 2 + 40
            )
        else:
            along = self.track.progress(car.position)
        offset = (along - start) % self.track.length
        if offset > self.track.length / 2:
            offset = 0
        return race.completed * self.track.length + start + min(span, offset)

    def update_rank(self):
        if self.mode != "circuit":
            self.rank = 1
            return
        if self.race.finished:
            self.rank = 1 + sum(
                d.race.finished and d.race.elapsed < self.race.elapsed for d in self.rivals
            )
            return
        player_progress = self.progress(self.race, self.player)
        self.rank = 1 + sum(
            d.race.finished or self.progress(d.race, d.car) > player_progress for d in self.rivals
        )

    def step(self, controls: Input, dt: float):
        if self.race.finished or self.race.countdown > 0:
            return
        active = [d for d in self.rivals if not d.race.finished] + self.traffic
        previous = self.player.position.copy()
        old_positions = {id(d): d.car.position.copy() for d in active}
        self.player.step(controls, self.track, dt, self.wet)
        for driver in active:
            driver.step(
                self.track, [self.player] + [d.car for d in active if d is not driver], dt, self.wet
            )
        cars = [self.player] + [d.car for d in active]
        for i, a in enumerate(cars):
            for b in cars[i + 1 :]:
                resolve_contact(a, b)
        self.race.step(previous, self.player, dt)
        for driver in self.rivals:
            if id(driver) in old_positions:
                driver.race.step(old_positions[id(driver)], driver.car, dt)
        self.rank_timer -= dt
        if self.rank_timer <= 0 or self.race.finished:
            self.update_rank()
            self.rank_timer = 0.25

    @property
    def vehicles(self) -> list[Car]:
        return [d.car for d in self.rivals if not d.race.finished] + [d.car for d in self.traffic]
