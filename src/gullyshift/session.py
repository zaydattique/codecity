"""Race modes, route following, traffic and vehicle contact."""

import math
from dataclasses import dataclass

from pygame import Vector2

from gullyshift.garage import Appearance, load_catalog
from gullyshift.physics import RADIUS, Car, Input
from gullyshift.race import Race
from gullyshift.track import Track
from gullyshift.vehicle import GRAVITY, METRES_PER_UNIT, VEHICLES, clamp

MODES = ("Circuit Race", "Drift Challenge", "Time Trial")
MODE_IDS = ("circuit", "drift", "time_trial")
DRIFT_SECONDS = 90
DIFFICULTIES = ("Casual", "Street", "Expert")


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
    avoid_lane: float = 0
    avoid_time: float = 0

    def __post_init__(self):
        # Rivals use the same selectable stability control as the player.
        self.car.assist = True

    def drive_input(self, track: Track, others: list[Car], dt: float) -> Input:
        self.decision -= dt
        speed = self.car.velocity.length()
        if speed < 18:
            self.stuck += dt
        else:
            self.stuck = 0
        if self.stuck > 1 and self.recovery <= 0:
            self.recovery = 6
            self.stuck = 0
        if self.recovery > 0:
            self.recovery -= dt
            point, _ = track.sample((self.along or 0) + 35)
            delta = point - self.car.position
            error = angle_difference(math.atan2(delta.y, delta.x), self.car.heading)
            if abs(error) < 0.65 and self.car.velocity.length() < 25:
                self.recovery = 0
                controls = Input(throttle=0.35, steer=clamp(error * 2, -1, 1))
            else:
                controls = Input(brake=True, steer=-1 if error > 0 else 1)
        else:
            if self.decision <= 0:
                self.decision = 0.05
                self.avoid_time = max(0, self.avoid_time - 0.05)
                along = track.progress(self.car.position, self.along)
                self.along = along
                lookahead = 28 + min(speed, 180) * 0.23
                point, tangent = track.sample(along + lookahead)
                side = Vector2(-tangent.y, tangent.x)
                lane = self.avoid_lane if self.avoid_time else self.lane
                forward = Vector2(math.cos(self.car.heading), math.sin(self.car.heading))
                for other in others:
                    delta = other.position - self.car.position
                    if (
                        0 < delta.dot(forward) < 65
                        and abs(delta.dot(Vector2(-forward.y, forward.x))) < 27
                    ):
                        offset = delta.dot(side)
                        lane = (
                            -min(36, track.width / 2 - 20)
                            if offset >= 0
                            else min(36, track.width / 2 - 20)
                        )
                        self.avoid_lane, self.avoid_time = lane, 1.2
                        break
                target = point + side * lane
                delta = target - self.car.position
                angle = angle_difference(math.atan2(delta.y, delta.x), self.car.heading)
                target_mps = self.pace * METRES_PER_UNIT
                for distance in (0, 15, 30, 45, 60, 85, 110, 145, 180, 220):
                    _, before = track.sample(along + distance - 8)
                    _, after = track.sample(along + distance + 8)
                    bend = abs(
                        angle_difference(
                            math.atan2(after.y, after.x), math.atan2(before.y, before.x)
                        )
                    )
                    curvature = bend / (16 * METRES_PER_UNIT)
                    corner_speed = math.sqrt(0.30 * GRAVITY / max(curvature, 0.001))
                    safe_speed = math.sqrt(corner_speed**2 + 2 * 4 * distance * METRES_PER_UNIT)
                    target_mps = min(target_mps, safe_speed)
                target_speed = target_mps / METRES_PER_UNIT
                course_error = angle_difference(
                    angle + self.car.heading, self.car.heading + self.car.slip_angle
                )
                curvature = 2 * math.sin(course_error) / max(delta.length() * METRES_PER_UNIT, 1)
                desired_yaw = speed * METRES_PER_UNIT * curvature
                steer = math.atan(self.car.vehicle.wheelbase * curvature)
                steer += 0.22 * (desired_yaw - self.car.yaw_rate) + 0.35 * self.car.slip_angle
                speed_mps = max(1, speed * METRES_PER_UNIT)
                limit = math.atan(self.car.vehicle.wheelbase * GRAVITY * 0.65 / speed_mps**2)
                steer = clamp(steer, -limit, limit)
                self.controls = Input(
                    throttle=clamp((target_speed - speed) / 25, 0, 1),
                    brake=speed > target_speed + 5,
                    brake_strength=clamp((speed - target_speed) / 35, 0.05, 0.55),
                    steer=clamp(steer / self.car.vehicle.max_steer, -1, 1),
                )
            controls = self.controls
        return controls

    def step(self, track: Track, others: list[Car], dt: float, wet=False):
        self.car.step(self.drive_input(track, others, dt), track, dt, wet)


def resolve_contact(a: Car, b: Car, previous_a=None, previous_b=None, dt=0):
    if a.damage.totaled or b.damage.totaled:
        return
    delta = b.position - a.position
    distance = delta.length()
    radius = RADIUS * 2
    # Sweep relative motion so two fast cars cannot pass through each other.
    if previous_a is not None and previous_b is not None:
        start = previous_b - previous_a
        travel = delta - start
        aa = travel.length_squared()
        bb = 2 * start.dot(travel)
        cc = start.length_squared() - radius**2
        disc = bb * bb - 4 * aa * cc
        if cc > 0 and aa > 1e-9 and disc >= 0:
            hit = (-bb - math.sqrt(disc)) / (2 * aa)
            if 0 <= hit <= 1:
                a.position = previous_a.lerp(a.position, hit)
                b.position = previous_b.lerp(b.position, hit)
                delta = b.position - a.position
                distance = delta.length()
    if distance >= radius:
        if distance > radius + 1e-6:
            return
    normal = delta / distance if distance > 1e-6 else Vector2(1, 0)
    inv_a, inv_b = 1 / a.vehicle.mass, 1 / b.vehicle.mass
    overlap = max(0, radius - distance) / (inv_a + inv_b)
    a.position -= normal * overlap * inv_a
    b.position += normal * overlap * inv_b
    closing = (a.velocity - b.velocity).dot(normal)
    if closing > 0:
        impulse = 1.08 * closing / (inv_a + inv_b)
        tangent = Vector2(-normal.y, normal.x)
        tangent_speed = (a.velocity - b.velocity).dot(tangent)
        friction = max(-impulse * 0.35, min(impulse * 0.35, tangent_speed / (inv_a + inv_b)))
        combined = normal * impulse + tangent * friction
        a.velocity -= combined * inv_a
        b.velocity += combined * inv_b
        a.contact(
            -normal, impulse * inv_a * METRES_PER_UNIT, abs(tangent_speed) * METRES_PER_UNIT, dt
        )
        b.contact(
            normal, impulse * inv_b * METRES_PER_UNIT, abs(tangent_speed) * METRES_PER_UNIT, dt
        )
        a.yaw_rate *= 0.8
        b.yaw_rate *= 0.8


class Session:
    def __init__(self, track: Track, player: Car, mode: str = "circuit", wet=False, difficulty=1):
        if mode not in MODE_IDS:
            raise ValueError("Invalid race mode")
        self.track, self.player, self.mode = track, player, mode
        if type(difficulty) is not int or not 0 <= difficulty < len(DIFFICULTIES):
            raise ValueError("Invalid difficulty")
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
        catalog = load_catalog()
        if mode == "circuit":
            for i, (pos, tangent) in enumerate(track.grid_slots()):
                lane, pace = ((-25, 175), (25, 165), (-25, 155))[i]
                car = Car(
                    pos,
                    math.atan2(tangent.y, tangent.x),
                    tune=catalog[i + 2].base,
                    vehicle=VEHICLES[catalog[i + 2].id],
                    appearance=Appearance(paint=i + 1, body=catalog[i + 2].body, decal=i % 3),
                )
                self.rivals.append(
                    Driver(car, lane, pace * (0.88, 1, 1.08)[difficulty], Race(track, countdown=0))
                )
        if mode in ("circuit", "drift"):
            for i, fraction in enumerate((0.18, 0.39, 0.62, 0.83)):
                pos, tangent = track.sample(track.length * fraction)
                lane = (-1 if i % 2 else 1) * 34
                car = Car(
                    pos + Vector2(-tangent.y, tangent.x) * lane,
                    math.atan2(tangent.y, tangent.x),
                    velocity=tangent * (65 + i * 4),
                    tune=catalog[i % 3].base,
                    vehicle=VEHICLES[catalog[i % 3].id],
                    appearance=Appearance(paint=(i + 2) % 4, body=catalog[i % 3].body),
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
                d.race.finished and not d.race.dnf and d.race.elapsed < self.race.elapsed
                for d in self.rivals
            )
            return
        player_progress = self.progress(self.race, self.player)
        self.rank = 1 + sum(
            d.race.finished or self.progress(d.race, d.car) > player_progress for d in self.rivals
        )

    def step(self, controls: Input, dt: float):
        if self.race.finished or self.race.countdown > 0:
            return
        active = [d for d in self.rivals if not d.race.finished] + [
            d for d in self.traffic if not d.car.damage.totaled
        ]
        previous = self.player.position.copy()
        old_positions = {id(d): d.car.position.copy() for d in active}
        self.player.step(controls, self.track, dt, self.wet)
        for driver in active:
            driver.step(
                self.track, [self.player] + [d.car for d in active if d is not driver], dt, self.wet
            )
        cars = [self.player] + [d.car for d in active]
        previous_positions = [previous] + [old_positions[id(d)] for d in active]
        for i, a in enumerate(cars):
            for j in range(i + 1, len(cars)):
                resolve_contact(a, cars[j], previous_positions[i], previous_positions[j], dt)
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
        return [d.car for d in self.rivals if not d.race.finished] + [
            d.car for d in self.traffic if not d.car.damage.totaled
        ]
