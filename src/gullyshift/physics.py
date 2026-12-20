"""Fixed-step driving model in world coordinates."""

import math
from dataclasses import dataclass, field

from pygame import Vector2

from gullyshift.garage import Appearance, Handling
from gullyshift.track import Track

STEP = 1 / 120


@dataclass(frozen=True)
class Input:
    throttle: float = 0
    steer: float = 0
    brake: bool = False
    handbrake: bool = False
    nitro: bool = False
    rear: bool = False


@dataclass
class Car:
    position: Vector2
    heading: float
    velocity: Vector2 = field(default_factory=Vector2)
    sliding: bool = False
    reverse_hold: float = 0
    nitro: float = 100
    boosting: bool = False
    nitro_locked: bool = False
    impact: float = 0
    tune: Handling = field(default_factory=Handling)
    appearance: Appearance = field(default_factory=Appearance)

    @classmethod
    def at_start(
        cls, track: Track, tune: Handling | None = None, appearance: Appearance | None = None
    ) -> "Car":
        direction = (track.path[1] - track.path[0]).normalize()
        return cls(
            track.path[0].copy(),
            math.atan2(direction.y, direction.x),
            tune=tune or Handling(),
            appearance=appearance or Appearance(),
        )

    def step(self, controls: Input, track: Track, dt: float = STEP, wet: bool = False) -> None:
        forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        speed = self.velocity.dot(forward)
        steering = max(-1, min(1, controls.steer))
        turn = min(abs(speed) / 65, 1) * (self.tune.handling * (1.37 if controls.handbrake else 1))
        self.heading += steering * turn * dt * (1 if speed >= 0 else -1)
        forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        side = Vector2(-forward.y, forward.x)
        longitudinal = self.velocity.dot(forward)
        lateral = self.velocity.dot(side)
        throttle = max(0, min(1, controls.throttle))
        # Holding the brake at a stop engages reverse after a short delay.
        if controls.brake and abs(longitudinal) < 5 and not throttle:
            self.reverse_hold += dt
        elif not (controls.brake and longitudinal < 0 and self.reverse_hold >= 0.3):
            self.reverse_hold = 0
        self.boosting = bool(
            controls.nitro
            and throttle
            and longitudinal >= 30
            and self.nitro > 0
            and not self.nitro_locked
            and not controls.brake
        )
        if controls.brake:
            if longitudinal > 0:
                longitudinal = max(0, longitudinal - self.tune.braking * (0.78 if wet else 1) * dt)
            elif self.reverse_hold >= 0.3:
                longitudinal = max(-115, longitudinal - 145 * dt)
        elif throttle:
            if longitudinal < 0:
                longitudinal = min(0, longitudinal + self.tune.braking * (0.78 if wet else 1) * dt)
            else:
                longitudinal += (
                    throttle * (self.tune.acceleration + (320 if self.boosting else 0)) * dt
                )
        longitudinal *= math.exp(-0.38 * dt)
        longitudinal = max(-115, min(self.tune.top_speed * 1.35, longitudinal))
        if not self.boosting and longitudinal > self.tune.top_speed:
            longitudinal = max(self.tune.top_speed, longitudinal - 500 * dt)
        grip = self.tune.grip * (1.8 / 8.5) if controls.handbrake else self.tune.grip
        lateral *= math.exp(-grip * (0.68 if wet else 1) * dt)
        self.velocity = forward * longitudinal + side * lateral
        self.position += self.velocity * dt
        center, _, distance = track.nearest(self.position)
        limit = track.width / 2 - 12
        self.impact = 0
        if distance > limit:
            normal = (self.position - center).normalize()
            self.position = center + normal * limit
            outward = self.velocity.dot(normal)
            if outward > 0:
                self.impact = outward
                self.velocity -= normal * outward * 1.35
            self.velocity *= 0.78
        for item in track.scenery or ():
            dimensions = {"barrier": (32, 5), "wall": (38, 7), "market": (32, 25), "lamp": (3, 3)}
            if item["kind"] not in dimensions:
                continue
            half_width, half_depth = dimensions[item["kind"]]
            center = Vector2(item["x"], item["y"])
            axis = Vector2(1, 0).rotate(90 * item["rotation"])
            normal = Vector2(-axis.y, axis.x)
            relative = self.position - center
            closest = center + axis * max(-half_width, min(half_width, relative.dot(axis)))
            closest += normal * max(-half_depth, min(half_depth, relative.dot(normal)))
            delta = self.position - closest
            if delta.length_squared() < 12**2:
                outward = delta.normalize() if delta.length_squared() else normal
                self.position = closest + outward * 12
                speed_out = self.velocity.dot(outward)
                if speed_out < 0:
                    self.impact = max(self.impact, -speed_out)
                    self.velocity -= outward * speed_out * 1.35
                    self.velocity *= 0.78
        self.sliding = abs(lateral) > 22 and self.velocity.length() > 55
        if self.boosting:
            self.nitro = max(0, self.nitro - 32 * dt)
            if self.nitro == 0:
                self.nitro_locked = True
        else:
            self.nitro = min(100, self.nitro + (16 if self.sliding else 4) * dt)
            if self.nitro >= 20:
                self.nitro_locked = False

    @property
    def speed_kmh(self) -> int:
        return round(self.velocity.length() * 0.64)

    @property
    def reversing(self) -> bool:
        return self.velocity.dot(Vector2(math.cos(self.heading), math.sin(self.heading))) < -2
