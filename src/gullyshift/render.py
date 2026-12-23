"""Street geometry inputs and damped camera tracking for the GL renderer."""

import math
import random

from pygame import Vector2

from gullyshift.city_scene import (
    hillside_terrain,
    make_scene,
    road_furniture,
    road_signs,
    waterside_strips,
)
from gullyshift.physics import Car
from gullyshift.track import Track


def project(p: Vector2) -> Vector2:
    return Vector2(0.90 * p.x - 0.65 * p.y, 0.42 * p.x + 0.55 * p.y)


class SceneStreet:
    """Geometry inputs and projection for mandatory GL, no SDL scene art."""

    def __init__(self, track: Track, quality: int):
        self.track = track
        self.quality = quality
        corners = [project(Vector2(x, y)) for x in (-350, 2050) for y in (-350, 1850)]
        low = Vector2(min(p.x for p in corners), min(p.y for p in corners))
        self.offset = -low + Vector2(0, 120)
        self.city_props = make_scene(track)
        self.water_strips = waterside_strips(track)
        self.furniture = road_furniture(track)
        self.terrain = hillside_terrain(track)
        self.signs = road_signs(track)
        self.buildings = []
        if not self.city_props and track.scenery is None:
            self.buildings = legacy_buildings(track)

    def point(self, p: Vector2) -> Vector2:
        return project(p) + self.offset


def legacy_buildings(track):
    """Deterministic authored Bazaar/Ring architecture, shared by geometry tools."""
    rng = random.Random(track.seed)
    buildings = []
    for x in range(-160, 1900, 145):
        for y in range(-160, 1700, 140):
            center = Vector2(x + 48, y + 42)
            _, _, distance = track.nearest(center)
            if distance < track.width / 2 + 92 or rng.random() < 0.23:
                continue
            buildings.append(
                (
                    x,
                    y,
                    rng.randint(63, 96),
                    rng.randint(55, 86),
                    rng.randint(65, 125)
                    if track.id == "ring_express"
                    else rng.randint(38, 85)
                    if track.id == "walled_bazaar"
                    else rng.randint(28, 72),
                    rng.randrange(3),
                )
            )
    return buildings


class Camera:
    MODES = {1: "Chase", 2: "Close"}

    def __init__(self, street: SceneStreet, car: Car):
        self.street = street
        self.center = street.point(car.position)
        self.heading = car.heading
        self.position = car.position.copy()
        self.mode = 2
        self.fov = 1
        self.lag = self.offset = self.spread = self.yaw_velocity = 0.0

    def cycle(self):
        self.mode = 1 if self.mode == 2 else 2

    def follow(self, car: Car, dt: float):
        target = self.street.point(car.position)
        self.position = self.position.lerp(car.position, 1 - math.exp(-10 * dt))
        self.center = self.center.lerp(target, 1 - math.exp(-7 * dt))
        delta = math.atan2(
            math.sin(car.heading - self.heading), math.cos(car.heading - self.heading)
        )
        dt = min(0.1, dt)
        decay = math.exp(-9 * dt)
        self.lag += (max(-2, min(4, car.longitudinal_accel * 0.52)) - self.lag) * (1 - decay)
        self.offset += (max(-5, min(5, car.yaw_rate * -4)) - self.offset) * (1 - decay)
        self.spread += (min(0.205, car.speed_kmh * 0.0015) - self.spread) * (1 - math.exp(-4 * dt))
        error = delta + max(-0.29, min(0.29, car.slip_angle * 0.56 + car.yaw_rate * 0.058))
        omega = 13.0
        exp = math.exp(-omega * dt)
        rate = self.yaw_velocity - omega * error
        self.heading += error + (-error + rate * dt) * exp
        self.yaw_velocity = (self.yaw_velocity - rate * omega * dt) * exp
