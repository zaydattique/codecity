"""Cached isometric street art and lightweight dynamic sprites."""

import math
import random

import pygame
from pygame import Vector2

from gullyshift import design as d
from gullyshift.garage import Appearance, paint_shade
from gullyshift.physics import Car
from gullyshift.track import Track
from gullyshift.vehicle import damage_marks


def project(p: Vector2) -> Vector2:
    return Vector2(0.90 * p.x - 0.65 * p.y, 0.42 * p.x + 0.55 * p.y)


def points(vectors):
    return [(round(v.x), round(v.y)) for v in vectors]


def polygon(surface, color, vertices):
    pygame.draw.polygon(surface, color, points(vertices))


class Street:
    def __init__(self, track: Track, quality: int):
        self.track = track
        self.quality = quality
        corners = [project(Vector2(x, y)) for x in (-350, 2050) for y in (-350, 1850)]
        low = Vector2(min(p.x for p in corners), min(p.y for p in corners))
        high = Vector2(max(p.x for p in corners), max(p.y for p in corners))
        self.offset = -low + Vector2(0, 120)
        size = (math.ceil(high.x - low.x), math.ceil(high.y - low.y + 240))
        self.surface = pygame.Surface(size).convert()
        self.surface.fill(d.GROUND)
        self._ground()
        self._road()
        self._city()

    def point(self, p: Vector2) -> Vector2:
        return project(p) + self.offset

    def _ground(self):
        for x in range(-350, 2051, 80):
            pygame.draw.line(
                self.surface,
                (76, 77, 70),
                self.point(Vector2(x, -350)),
                self.point(Vector2(x, 1850)),
            )
        for y in range(-350, 1851, 80):
            pygame.draw.line(
                self.surface,
                (76, 77, 70),
                self.point(Vector2(-350, y)),
                self.point(Vector2(2050, y)),
            )

    def _strip(self, half_width: float, color):
        path = self.track.path
        left, right = [], []
        for i, p in enumerate(path):
            tangent = (path[(i + 1) % len(path)] - path[i - 1]).normalize()
            normal = Vector2(-tangent.y, tangent.x) * half_width
            left.append(self.point(p + normal))
            right.append(self.point(p - normal))
        for i in range(len(path)):
            j = (i + 1) % len(path)
            polygon(self.surface, color, (left[i], left[j], right[j], right[i]))

    def _road(self):
        width = self.track.width / 2
        self._strip(width + 19, (43, 45, 43))
        self._strip(width + 13, (132, 124, 106))
        self._strip(width + 5, (211, 183, 136))
        self._strip(width, d.ASPHALT)
        path = self.track.path
        travelled = 0.0
        for i, a in enumerate(path):
            b = path[(i + 1) % len(path)]
            delta = b - a
            length = delta.length()
            if not length:
                continue
            tangent = delta / length
            normal = Vector2(-tangent.y, tangent.x)
            # Sample continuous distance so markings retain their spacing at joints.
            start = math.ceil(travelled / 35) * 35
            while start < travelled + length:
                p = a + tangent * (start - travelled)
                if int(start / 35) % 2 == 0:
                    pygame.draw.line(
                        self.surface,
                        (153, 149, 133),
                        self.point(p),
                        self.point(p + tangent * 16),
                        2,
                    )
                for side in (-1, 1):
                    edge = p + normal * (width + 8) * side
                    if int(start / 35) % 2 == 0:
                        pygame.draw.line(
                            self.surface,
                            d.ORANGE,
                            self.point(edge - normal * 4),
                            self.point(edge + normal * 4),
                            3,
                        )
                start += 35
            travelled += length
        if self.quality:
            rng = random.Random(self.track.seed + 1)
            for i in range(len(path)):
                a, b = path[i], path[(i + 1) % len(path)]
                delta = b - a
                if not delta.length_squared():
                    continue
                tangent = delta.normalize()
                normal = Vector2(-tangent.y, tangent.x)
                for _ in range(round(delta.length() / 8)):
                    spot = a.lerp(b, rng.random()) + normal * rng.uniform(-width + 8, width - 8)
                    shade = rng.choice(((61, 65, 65), (47, 52, 54), (66, 68, 66)))
                    pygame.draw.line(
                        self.surface,
                        shade,
                        self.point(spot),
                        self.point(spot + tangent * rng.uniform(1, 4)),
                    )
        p = path[0]
        tangent = (path[1] - p).normalize()
        normal = Vector2(-tangent.y, tangent.x)
        for row in range(3):
            for col in range(12):
                if (row + col) % 2 == 0:
                    a = p + normal * (-width + col * self.track.width / 12) + tangent * (row * 7)
                    b = a + normal * (self.track.width / 12)
                    polygon(
                        self.surface,
                        d.WHITE,
                        (
                            self.point(a),
                            self.point(b),
                            self.point(b + tangent * 7),
                            self.point(a + tangent * 7),
                        ),
                    )

        for center, tangent in self.track.grid_slots():
            side = Vector2(-tangent.y, tangent.x)
            for sign in (-1, 1):
                edge = center + side * 13 * sign
                a, b = edge - tangent * 20, edge + tangent * 20
                pygame.draw.line(self.surface, (175, 167, 145), self.point(a), self.point(b), 2)
                pygame.draw.line(
                    self.surface, (175, 167, 145), self.point(a), self.point(a - side * 6 * sign), 2
                )

    def _city(self):
        if self.track.scenery is not None:
            from gullyshift.studio_art import image_sprite, scenery_faces

            self.buildings = []
            self.studio_images = []
            for item in sorted(self.track.scenery, key=lambda obj: obj["x"] + obj["y"]):
                pos = Vector2(item["x"], item["y"])
                if item["kind"] == "image":
                    sprite = image_sprite(item)
                    self.studio_images.append((pos, sprite))
                    self.surface.blit(sprite, sprite.get_rect(midbottom=self.point(pos)))
                else:
                    for color, vertices in scenery_faces(item):
                        polygon(
                            self.surface,
                            color,
                            [self.point(p) - Vector2(0, z) for p, z in vertices],
                        )
            return
        rng = random.Random(self.track.seed)
        buildings = []
        for x in range(-160, 1900, 145):
            for y in range(-160, 1700, 140):
                center = Vector2(x + 48, y + 42)
                _, _, distance = self.track.nearest(center)
                if distance < self.track.width / 2 + 92 or rng.random() < 0.23:
                    continue
                buildings.append(
                    (
                        x,
                        y,
                        rng.randint(63, 96),
                        rng.randint(55, 86),
                        rng.randint(65, 125)
                        if self.track.id == "ring_express"
                        else rng.randint(38, 85)
                        if self.track.id == "walled_bazaar"
                        else rng.randint(28, 72),
                        rng.randrange(3),
                    )
                )
        self.buildings = buildings
        for x, y, w, h, height, style in sorted(buildings, key=lambda v: v[0] + v[1]):
            self._building(x, y, w, h, height, style)

    def _building(self, x, y, w, h, height, style):
        base = [
            self.point(Vector2(a, b)) for a, b in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))
        ]
        up = Vector2(0, -height)
        roof = [p + up for p in base]
        front, side, top = d.CITY_PALETTES[self.track.id][style]
        polygon(self.surface, (53, 53, 48), [p + Vector2(14, 12) for p in base])
        polygon(self.surface, front, (base[1], base[2], roof[2], roof[1]))
        polygon(self.surface, side, (base[2], base[3], roof[3], roof[2]))
        polygon(self.surface, top, roof)
        pygame.draw.lines(self.surface, (63, 58, 49), True, points(roof), 2)
        if self.quality:
            for i in range(1, 5):
                t = i / 5
                a = base[2].lerp(base[3], t) + up * 0.25
                b = a + (base[3] - base[2]) * 0.10
                polygon(self.surface, (46, 57, 55), (a, b, b + up * 0.42, a + up * 0.42))
            for i in range(5):
                a = base[1].lerp(base[2], i / 5) + up * 0.52
                b = base[1].lerp(base[2], (i + 1) / 5) + up * 0.52
                lip = Vector2(4, 5)
                polygon(
                    self.surface,
                    (198, 146, 85) if i % 2 else (99, 119, 98),
                    (a, b, b + lip, a + lip),
                )
            if self.track.id == "ring_express":
                inset = [roof[0].lerp(p, 0.70) + Vector2(0, 2) for p in roof]
                pygame.draw.lines(self.surface, side, True, points(inset), 3)
            # Recessed shop arches and striped market awnings.
            edge = base[1]
            span = base[2] - base[1]
            for i in range(3):
                a = edge + span * (0.09 + i * 0.29)
                b = a + span * 0.19
                rise = up * 0.38
                polygon(
                    self.surface,
                    (42, 49, 46),
                    (
                        a,
                        b,
                        b + rise * 0.74,
                        a.lerp(b, 0.70) + rise,
                        a.lerp(b, 0.30) + rise,
                        a + rise * 0.74,
                    ),
                )
            for i in range(8):
                a = edge + span * (i / 8) + up * 0.62
                b = edge + span * ((i + 1) / 8) + up * 0.62
                lip = Vector2(5, 6)
                polygon(
                    self.surface,
                    (201, 151, 91) if i % 2 else (111, 131, 106),
                    (a, b, b + lip, a + lip),
                )
            inset = [roof[0].lerp(p, 0.70) + Vector2(0, 2) for p in roof]
            pygame.draw.lines(self.surface, (105, 95, 77), True, points(inset), 2)


def draw_car(
    surface,
    center: Vector2,
    heading: float,
    scale: float = 1.0,
    appearance: Appearance | None = None,
    damage=None,
):
    """Draw an original low-poly coupe in projected coordinates."""
    appearance = appearance or Appearance()
    paint = appearance.color
    length, width, height = ((1, 1, 1), (0.88, 1.03, 1.18), (1.12, 0.96, 0.92))[appearance.body]
    f = Vector2(math.cos(heading), math.sin(heading))
    side = Vector2(-f.y, f.x)

    def v(x, y, z=0):
        return (
            center
            + project((f * x * length + side * y * width) * scale)
            + Vector2(0, -z * height * scale)
        )

    def shape(color, coords):
        polygon(surface, color, [v(*p) for p in coords])

    shape((27, 29, 28), [(-23, -13), (23, -13), (25, 13), (-23, 13)])
    for x in (-14, 13):
        for y in (-11, 11):
            shape(
                (22, 24, 25),
                [(x - 5, y - 2, 0), (x + 5, y - 2, 0), (x + 5, y - 2, 7), (x - 5, y - 2, 7)],
            )
            shape(
                (22, 24, 25),
                [(x - 5, y + 2, 0), (x + 5, y + 2, 0), (x + 5, y + 2, 7), (x - 5, y + 2, 7)],
            )
            shape(
                (116, 119, 112),
                [
                    (x - 2, y + 2.2, 2),
                    (x + 2, y + 2.2, 2),
                    (x + 2, y + 2.2, 5),
                    (x - 2, y + 2.2, 5),
                ],
            )
    shape(paint_shade(paint, 0.62), [(-22, -10, 4), (22, -10, 4), (20, -10, 10), (-20, -10, 10)])
    shape(paint_shade(paint, 0.73), [(-22, 10, 4), (22, 10, 4), (20, 10, 10), (-20, 10, 10)])
    shape(paint_shade(paint, 0.8), [(22, -10, 4), (22, 10, 4), (20, 10, 10), (20, -10, 10)])
    shape(paint_shade(paint, 1), [(-20, -10, 10), (20, -10, 10), (20, 10, 10), (-20, 10, 10)])
    roof_back = (-10, -16, -7)[appearance.body]
    roof_front = (0, -1, -2)[appearance.body]
    shape(
        paint_shade(paint, 0.82),
        [(-18, -8, 10), (4, -8, 10), (roof_front, -7, 17), (roof_back, -7, 17)],
    )
    shape(
        paint_shade(paint, 0.87),
        [(-18, 8, 10), (4, 8, 10), (roof_front, 7, 17), (roof_back, 7, 17)],
    )
    shape((48, 67, 70), [(4, -8, 10), (4, 8, 10), (roof_front, 7, 17), (roof_front, -7, 17)])
    shape(
        paint_shade(paint, 1.16),
        [(roof_back, -7, 17), (roof_front, -7, 17), (roof_front, 7, 17), (roof_back, 7, 17)],
    )
    near = 1 if project(side).y >= 0 else -1
    for sign in (near,):
        shape(
            (65, 82, 81),
            [
                (roof_back + 1, sign * 8.1, 11),
                (3, sign * 8.1, 11),
                (roof_front, sign * 7.1, 16),
                (roof_back + 1, sign * 7.1, 16),
            ],
        )
        shape(
            paint_shade(paint, 0.65),
            [
                (roof_back + 2, sign * 8.1, 11),
                (roof_back + 3, sign * 8.1, 11),
                (roof_back + 3, sign * 7.1, 16),
                (roof_back + 2, sign * 7.1, 16),
            ],
        )
    shape((249, 207, 140), [(20, -8, 7), (20, -3, 7), (20, -3, 9), (20, -8, 9)])
    shape((249, 207, 140), [(20, 3, 7), (20, 8, 7), (20, 8, 9), (20, 3, 9)])
    shape((56, 51, 44), [(-22, -10, 12), (-19, -10, 12), (-19, 10, 12), (-22, 10, 12)])
    if appearance.decal == 1:
        for y in (-4, 2):
            for start, end, z in (
                (5, 19, 10.3),
                (-19, roof_back - 1, 10.3),
                (roof_back, roof_front, 17.3),
            ):
                if start < end:
                    shape(
                        (236, 226, 196),
                        [(start, y, z), (end, y, z), (end, y + 2, z), (start, y + 2, z)],
                    )
    elif appearance.decal == 2:
        for y in (-10.1, 10.1):
            shape((236, 226, 196), [(-17, y, 5), (2, y, 5), (10, y, 9), (-9, y, 9)])
    for sign in (near,):
        y = sign * 10.15
        shape(paint_shade(paint, 0.48), [(-20, y, 4), (17, y, 4), (16, y, 5), (-19, y, 5)])
        shape(paint_shade(paint, 0.55), [(-11, y, 6), (-9, y, 6), (-9, y, 10), (-11, y, 10)])
        shape((52, 57, 53), [(-7, y, 8), (-3, y, 8), (-3, y, 8.8), (-7, y, 8.8)])
        shape(
            paint_shade(paint, 1.15),
            [
                (5, sign * 8, 10.1),
                (18, sign * 8, 10.1),
                (18, sign * 7.4, 10.1),
                (5, sign * 7.4, 10.1),
            ],
        )
    shape((42, 46, 43), [(22, -5, 5), (22, 5, 5), (22, 5, 7), (22, -5, 7)])
    for axle in (-14, 13):
        for radius, color in ((1.0, (24, 27, 27)), (0.52, (137, 142, 132))):
            rim = []
            for i in range(16):
                angle = math.tau * i / 16
                rim.append(
                    v(
                        axle + math.cos(angle) * 5 * radius,
                        near * 10.4,
                        4 + math.sin(angle) * 5 * radius,
                    )
                )
            polygon(surface, color, rim)
        if appearance.wheels == 0:
            for i in range(5):
                angle = math.tau * i / 5
                pygame.draw.line(
                    surface,
                    (190, 187, 168),
                    v(axle, near * 10.6, 4),
                    v(axle + math.cos(angle) * 3, near * 10.6, 4 + math.sin(angle) * 3),
                    max(1, round(scale * 0.35)),
                )
        elif appearance.wheels == 2:
            for i in range(8):
                angle = math.tau * i / 8
                pygame.draw.circle(
                    surface,
                    (55, 60, 58),
                    v(axle + math.cos(angle) * 3, near * 10.6, 4 + math.sin(angle) * 3),
                    max(1, round(scale * 0.5)),
                )

    for color, coords in damage_marks(damage):
        shape(color, coords)


def draw_gate(target, street: Street, gate, offset: Vector2):
    side = Vector2(-gate.direction.y, gate.direction.x) * gate.half_width
    a = street.point(gate.center - side) - offset
    b = street.point(gate.center + side) - offset
    pygame.draw.line(target, d.ORANGE, a, b, 3)
    for p in (a, b):
        pygame.draw.line(target, d.CHARCOAL, p, p + Vector2(0, -19), 5)
        pygame.draw.line(target, d.ORANGE, p + Vector2(0, -13), p + Vector2(0, -19), 4)


class Camera:
    MODES = ("Isometric", "Chase", "Close")

    def __init__(self, street: Street, car: Car):
        from gullyshift.perspective import Perspective

        self.street = street
        self.center = street.point(car.position)
        self.heading = car.heading
        self.position = car.position.copy()
        self.mode = 2
        self.fov = 1
        self.perspective = Perspective(street)

    def cycle(self):
        self.mode = 1 if self.mode == 2 else 2

    def follow(self, car: Car, dt: float):
        target = self.street.point(car.position)
        self.position = self.position.lerp(car.position, 1 - math.exp(-10 * dt))
        self.center = self.center.lerp(target, 1 - math.exp(-7 * dt))
        delta = math.atan2(
            math.sin(car.heading - self.heading), math.cos(car.heading - self.heading)
        )
        self.heading += delta * (1 - math.exp(-8 * dt))

    def render(
        self, target: pygame.Surface, car: Car, gate=None, rear=False, effects=None, vehicles=()
    ):
        if self.mode or rear:
            self.perspective.render(
                target,
                car,
                self.heading,
                self.mode,
                rear,
                gate,
                effects,
                vehicles,
                self.position,
                self.fov,
            )
            return
        # SDL clips the cached world to the target surface.
        x, y = round(self.center.x - 640), round(self.center.y - 420)
        if effects and effects.shake:
            x += round(math.sin(effects.shake * 170) * effects.shake * 18)
            y += round(math.cos(effects.shake * 130) * effects.shake * 12)
        target.fill(d.GROUND)
        target.blit(self.street.surface, (-x, -y))
        if effects:
            for pos, heading in effects.marks:
                a = self.street.point(pos) - Vector2(x, y)
                b = self.street.point(pos - Vector2(1, 0).rotate_rad(heading) * 6) - Vector2(x, y)
                if -15 < a.x < 1295 and -15 < a.y < 735:
                    pygame.draw.line(target, (40, 44, 44), a, b, 2)
        if gate is not None:
            draw_gate(target, self.street, gate, Vector2(x, y))
        for other in sorted(vehicles, key=lambda item: self.street.point(item.position).y):
            draw_car(
                target,
                self.street.point(other.position) - Vector2(x, y),
                other.heading,
                1.35,
                other.appearance,
                other.damage,
            )
        draw_car(
            target,
            self.street.point(car.position) - Vector2(x, y),
            car.heading,
            1.35,
            car.appearance,
            car.damage,
        )
        if effects:
            for puff in effects.puffs:
                p = self.street.point(puff.position) - Vector2(x, y) - Vector2(0, puff.age * 12)
                if -12 < p.x < 1292 and -12 < p.y < 732:
                    pygame.draw.circle(target, (122, 124, 116), p, max(1, round(2 + puff.age * 9)))
