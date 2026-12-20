"""Low-cost screen weather, with deterministic rain and cached night lighting."""

import random

import pygame
from pygame import Vector2


class Weather:
    def __init__(self, quality=1):
        self.quality = quality
        self.clock = 0.0
        self.night = pygame.Surface((1280, 720))
        self.night.fill((132, 150, 178))
        self.lights = pygame.Surface((1280, 720), pygame.SRCALPHA)
        rng = random.Random(420)
        self.drops = [
            (rng.randrange(1280), rng.randrange(720), rng.uniform(0.7, 1.3)) for _ in range(110)
        ]

    def step(self, dt):
        self.clock = (self.clock + dt) % 120

    def draw(self, target, lighting, rain, camera, car):
        if lighting:
            target.blit(self.night, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            self.lights.fill((0, 0, 0, 0))
            if camera.mode:
                points = [(608, 610), (672, 610), (845, 310), (435, 310)]
            else:
                origin = camera.street.point(car.position) - camera.center + Vector2(640, 420)
                ahead = camera.street.point(
                    car.position + Vector2(1, 0).rotate_rad(car.heading) * 125
                )
                ahead -= camera.street.point(car.position)
                side = Vector2(-ahead.y, ahead.x)
                points = [
                    origin - side * 0.08,
                    origin + side * 0.08,
                    origin + ahead + side * 0.36,
                    origin + ahead - side * 0.36,
                ]
            pygame.draw.polygon(self.lights, (240, 194, 112, 38), points)
            target.blit(self.lights, (0, 0))
        if rain:
            count = 110 if self.quality else 35
            color = (138, 151, 157) if lighting else (115, 130, 135)
            for x, y, speed in self.drops[:count]:
                px = (x - self.clock * 165 * speed) % 1280
                py = (y + self.clock * 420 * speed) % 720
                pygame.draw.line(target, color, (px, py), (px - 5, py + 13), 1)
