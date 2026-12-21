"""Bounded, deterministic tyre marks and drift smoke."""

import random
from collections import deque
from dataclasses import dataclass

from pygame import Vector2

from gullyshift.physics import Car


@dataclass
class Puff:
    position: Vector2
    velocity: Vector2
    age: float = 0


class Effects:
    def __init__(self, quality: int):
        self.quality = quality
        self.random = random.Random(214)
        self.marks = deque(maxlen=360 if quality else 100)
        self.puffs: list[Puff] = []
        self.clock = 0.0
        self.shake = 0.0
        self.debris: list[Puff] = []
        self.last_hit = 0.0

    def step(self, car: Car, dt: float):
        self.last_hit = max(0, self.last_hit - dt)
        if car.impact_event > 1.5 and self.last_hit == 0:
            self.last_hit = 0.25
            self.shake = min(0.3, car.impact_event / 45)
            for _ in range(min(22, round(car.impact_event * 2)) if self.quality else 5):
                direction = Vector2(1, 0).rotate(self.random.uniform(0, 360))
                self.debris.append(
                    Puff(car.position.copy(), direction * self.random.uniform(25, 90))
                )
            self.debris = self.debris[-60:]
        for piece in self.debris:
            piece.age += dt
            piece.position += piece.velocity * dt
        self.debris = [piece for piece in self.debris if piece.age < 0.42]
        self.clock += dt
        self.shake = max(0, self.shake - dt)
        for puff in self.puffs:
            puff.age += dt
            puff.position += puff.velocity * dt
        self.puffs = [p for p in self.puffs if p.age < 0.7]
        if car.sliding and self.clock >= 0.04:
            self.clock = 0
            side = Vector2(-car.velocity.y, car.velocity.x)
            if side.length_squared():
                side = side.normalize()
            rear = car.position - Vector2(1, 0).rotate_rad(car.heading) * 15
            for sign in (-1, 1):
                self.marks.append((rear + side * sign * 8, car.heading))
            if self.quality and len(self.puffs) < 48:
                velocity = -car.velocity * 0.08 + Vector2(
                    self.random.uniform(-8, 8), self.random.uniform(-8, 8)
                )
                self.puffs.append(Puff(rear.copy(), velocity))
