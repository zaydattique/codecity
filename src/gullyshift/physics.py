"""Fixed-step driving model in world coordinates."""

import math
from dataclasses import dataclass, field

from pygame import Vector2

from gullyshift.track import Track

STEP = 1 / 120


@dataclass(frozen=True)
class Input:
    throttle: float = 0
    steer: float = 0
    brake: bool = False
    handbrake: bool = False


@dataclass
class Car:
    position: Vector2
    heading: float
    velocity: Vector2 = field(default_factory=Vector2)
    sliding: bool = False

    @classmethod
    def at_start(cls, track: Track) -> "Car":
        direction = (track.path[1] - track.path[0]).normalize()
        return cls(track.path[0].copy(), math.atan2(direction.y, direction.x))

    def step(self, controls: Input, track: Track, dt: float = STEP) -> None:
        forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        speed = self.velocity.dot(forward)
        steering = max(-1, min(1, controls.steer))
        turn = min(abs(speed) / 65, 1) * (1.85 if controls.handbrake else 1.35)
        self.heading += steering * turn * dt * (1 if speed >= 0 else -1)
        forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        side = Vector2(-forward.y, forward.x)
        longitudinal = self.velocity.dot(forward)
        lateral = self.velocity.dot(side)
        throttle = max(0, min(1, controls.throttle))
        longitudinal += throttle * 245 * dt
        if controls.brake:
            longitudinal = max(0, longitudinal - 360 * dt) if longitudinal >= 0 else 0
        longitudinal *= math.exp(-0.38 * dt)
        longitudinal = max(0, min(460, longitudinal))
        grip = 1.8 if controls.handbrake else 8.5
        lateral *= math.exp(-grip * dt)
        self.velocity = forward * longitudinal + side * lateral
        self.position += self.velocity * dt
        center, _, distance = track.nearest(self.position)
        limit = track.width / 2 - 12
        if distance > limit:
            normal = (self.position - center).normalize()
            self.position = center + normal * limit
            outward = self.velocity.dot(normal)
            if outward > 0:
                self.velocity -= normal * outward * 1.35
            self.velocity *= 0.78
        self.sliding = abs(lateral) > 22 and self.velocity.length() > 55

    @property
    def speed_kmh(self) -> int:
        return round(self.velocity.length() * 0.64)
