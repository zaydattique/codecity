"""Original alpha-cut foliage drawings, masonry bays and roadside construction."""

import math
import random
from array import array
from functools import lru_cache

import pygame
from pygame import Vector2


@lru_cache(maxsize=9)
def botanical(kind, variant):
    rng = random.Random(9813 + variant)
    surface = pygame.Surface((256, 256), pygame.SRCALPHA)
    draw = pygame.draw

    def branch(p, angle, length, depth):
        v = Vector2(length, 0).rotate(angle)
        q = p + v
        draw.line(surface, (76, 59, 43), p, q, max(1, depth * depth // 2))
        if depth:
            for a in (-32, 6, 39):
                branch(
                    q - v * rng.random() * 0.24,
                    angle + a + rng.uniform(-16, 16),
                    length * rng.uniform(0.53, 0.86),
                    depth - 1,
                )
        else:
            for _ in range(36):
                x, y = q + Vector2(rng.gauss(0, 10), rng.gauss(0, 9))
                v = rng.uniform(0.65, 1.36) * max(0.55, 1 - y / 320)
                draw.ellipse(
                    surface,
                    (int(92 * v), int(141 * v), int(49 * v)),
                    (x, y, rng.randrange(3, 9), rng.randrange(2, 6)),
                )

    if kind == "broadleaf":
        branch(Vector2(128, 256), -90, 78, 4)
        for a in (-129, -55, -97):
            branch(Vector2(128, 181), a, 52, 3)
    else:
        palm = kind == "palm"
        draw.polygon(surface, (105, 79, 53), [(121, 256), (137, 256), (132, 55), (124, 55)])
        for i in range(15, 240 if not palm else 105, 5):
            draw.line(surface, (65, 55, 40), (122, 270 - i), (133, 267 - i), 2)
        for i in range(14 if palm else 62):
            sign = 1 if i % 2 else -1
            y = 58 if palm else rng.uniform(12, 202)
            length = rng.uniform(60, 120) if palm else (y * 0.39 + 6) * rng.uniform(0.58, 1.21)
            tilt = rng.uniform(-0.7, 0.02) if palm else rng.uniform(-0.14, 0.29)
            for j in range(35):
                u = j / 35
                x = 128 + sign * length * u
                z = y + length * (tilt * u + (0.98 if palm else 0.10) * u * u)
                scale = (1 - u * 0.77) * rng.uniform(10, 30)
                g = rng.randrange(58, 137) if palm else rng.randrange(46, 114)
                draw.line(
                    surface,
                    (int(g * 0.53), g, int(g * (0.48 if palm else 0.69))),
                    (x, z),
                    (x + sign * scale * 0.53, z + scale),
                    3,
                )
    return surface


class Planting:
    """One cached crossed mesh per species with a compact per-instance stream."""

    def __init__(self, ctx, program, mesh, instances):
        self.transforms = instances
        self.count = len(mesh.indices)
        self.last_visibility = None
        self.buffer = ctx.buffer(reserve=len(instances) * 16, dynamic=True)
        self.vertices = ctx.buffer(mesh.vertices)
        self.indices = ctx.buffer(mesh.indices)
        self.vao = ctx.vertex_array(
            program,
            [
                (self.vertices, "3f 3f 3f 2f 1f", "p", "n", "color", "uv", "kind"),
                (self.buffer, "4f /i", "instance"),
            ],
            self.indices,
        )

    def draw(self, eye, heading, quality, shadow=False):
        key = (tuple(eye), tuple(heading), shadow)
        if key == self.last_visibility:
            if self.visible:
                self.vao.render(instances=self.visible, vertices=self.count)
            return
        self.last_visibility = key
        visible = array("f")
        limit = 610 if shadow else 1680
        for x, y, h, a in self.transforms:
            rel = Vector2(x, y) - eye
            depth = rel.dot(heading)
            if rel.length_squared() > limit**2:
                continue
            if not shadow and (depth < -h or abs(rel.cross(heading)) > max(0, depth) * 1.8 + h):
                continue
            visible.extend((x, y, h, a))
        self.visible = len(visible) // 4
        if visible:
            self.buffer.orphan()
            self.buffer.write(visible)
            self.vao.render(instances=len(visible) // 4, vertices=self.count)

    def release(self):
        for item in (self.vao, self.vertices, self.indices, self.buffer):
            item.release()


def streetscape(mesh, atlas, track, theme, mesh_type):
    rng = random.Random(694 + track.seed)
    trees = []
    city = track.theme or track.id
    sea = city == "karachi_seafront"
    hill = city == "murree_hill"
    garden = city == "canal_ring"
    half = track.width * 0.5
    kind = theme.trees
    tree = mesh_type()
    for i in range(3):
        a = math.pi * i / 3
        q = Vector2(math.cos(a), math.sin(a)) * (0.38 if hill else 0.52)
        tree.face(
            [(*-q, 0), (*q, 0), (*q, 1), (*-q, 1)],
            (255, 255, 255),
            10,
            atlas.add(botanical(kind, i)),
        )
    for i in range(0, int(track.length), 32 if hill else 53):
        p, f = track.sample(i)
        s = Vector2(-f.y, f.x)
        for sign in (-1, 1):
            if sea and sign == 1 and i % 2:
                continue
            c = p + s * sign * rng.uniform(half + 19, half + 34)
            if track.nearest(c)[2] < half + 12:
                continue
            height = (
                rng.uniform(63, 115)
                if garden
                else rng.uniform(63, 90)
                if sea
                else rng.uniform(81, 141)
            )
            if hill:
                height *= 0.85 + 0.16 * math.sin(i * 0.043)
                c += f * (8 * math.cos(i * 0.14))
            trees.append((*c, height, rng.random() * math.pi))
            if hill or garden and sign < 0:
                for _j in range(2):
                    c = p + s * sign * (half + rng.uniform(72, 220)) + f * rng.uniform(-24, 24)
                    if track.nearest(c)[2] > half + 38:
                        trees.append((*c, height * 1.4, rng.random() * math.pi))
            if not sea and not hill:
                q = p + s * sign * (half + 18)
                for z, spread, col in ((0.64, 5, (51, 79, 32)), (4.4, 4, (78, 112, 42))):
                    mesh.plane(
                        (
                            q - f * 24 - s * spread,
                            q + f * 24 - s * spread,
                            q + f * 24 + s * spread,
                            q - f * 24 + s * spread,
                        ),
                        col,
                        z,
                    )
    for dist in range(0, int(track.length), 96):
        p, f = track.sample(dist)
        s = Vector2(-f.y, f.x)
        if theme.water or hill:
            for j in range(4):
                a, u = track.sample(dist + j * 24)
                b, v = track.sample(dist + (j + 1) * 24)
                a += Vector2(-u.y, u.x) * (half + 16)
                b += Vector2(-v.y, v.x) * (half + 16)
                for z, h in ((0.6, 3.5), (6, 1), (9, 1)):
                    mesh.face(
                        [(*a, z), (*b, z), (*b, z + h), (*a, z + h)],
                        (170, 162, 140) if not hill else (122, 132, 130),
                    )
                mesh.box(a.x - 1, a.y - 1, 0, 2, 2, 10, (133, 129, 112))
        if dist % 192 == 0:
            q = p - s * (half - 6)
            mesh.plane(
                [q - f * 5 - s, q + f * 5 - s, q + f * 5 + s, q - f * 5 + s], (43, 43, 41), 0.52
            )
            for j in range(-4, 5):
                a = q + f * j
                mesh.plane(
                    (a - s, a + s, a + s + f * 0.28, a - s + f * 0.28), (128, 119, 102), 0.56
                )
        if hill and rng.random() < 0.68:
            continue
        if not garden and not sea and not hill and rng.random() < 0.42:
            continue
        center = p - s * (half + rng.uniform(60, 90))
        if track.nearest(center)[2] < half + 49:
            continue
        facade(mesh, center, f, s, city, rng)
    if trees:
        mesh.plants = (tree, trees)


def facade(mesh, center, f, s, city, rng):
    """Oriented bays. Street side is +Y. Open balconies stand proud of glass."""
    heritage = city == "canal_ring"
    hill = city == "murree_hill"
    port = city == "karachi_seafront"
    floors = rng.choice((1, 2) if heritage or hill else (2, 3, 4, 5, 7) if port else (2, 3, 4))
    bays = rng.choice((3, 4, 5))
    width = 78 / bays
    wall = (
        rng.choice(((158, 70, 46), (184, 95, 60), (152, 78, 49)))
        if heritage
        else rng.choice(((194, 179, 147), (194, 191, 181), (147, 167, 166)))
    )
    stone = (219, 189, 138) if heritage else (205, 209, 205)
    glass = (37, 61, 71)

    def pt(x, y, z):
        return (*(center + f * x + s * y), z)

    def slab(x, y, z, w, d, h, c, mat=0):
        a, b, e, g = [pt(x + u, y + v, z) for u, v in ((0, 0), (0, d), (w, d), (w, 0))]
        p, q, r, t = [(u, v, z + h) for u, v, _ in (a, b, e, g)]
        for face in ((a, b, q, p), (b, e, r, q), (e, g, t, r), (g, a, p, t), (p, q, r, t)):
            mesh.face(face, c, mat)

    def panel(x, y, z, w, h, c, m):
        mesh.face(
            (pt(x, y, z), pt(x + w, y, z), pt(x + w, y, z + h), pt(x, y, z + h)),
            c,
            m,
            ((x, z), (x + w, z), (x + w, z + h), (x, z + h)),
        )

    height = 30 * floors
    slab(-40, -42, 0, 80, 42, height, wall)
    if heritage:
        panel(-40, 0.1, 0, 80, height, wall, 11)
    if hill:
        for sign in (-1, 1):
            mesh.face(
                (
                    pt(sign * 44, 3, height),
                    pt(sign * 44, -46, height),
                    pt(0, -46, height + 18),
                    pt(0, 3, height + 18),
                ),
                (104, 54, 41),
            )
    else:
        slab(-42, -43, height, 84, 46, 2, stone)
        slab(-32, -28, height + 2, 26, 14, 9, wall)
    for level in range(floors):
        z = level * 30
        slab(-41, 0, z + 26, 82, 2, 1.6, stone)
        for i in range(bays):
            x = -39 + i * width
            lit = rng.random() < 0.23
            panel(
                x + 1,
                0.45,
                z + 4,
                width - 2,
                18,
                (210, 162, 93) if lit else glass,
                12 if lit else 3,
            )
            slab(x - 1, 0, z, 2, 3, 26, stone)
            panel(x + width * 0.5, 0.78, z + 4, 0.66, 18, stone, 0)
            panel(x + 1, 0.72, z + 17, width - 2, 0.75, stone, 0)
            if not level and i == bays // 2:
                # Recessed entry between the piers, stone sill, mullion and pull.
                slab(x + 1, 0.85, 0, width - 2, 3, 1.25, stone)
                panel(x + 2, 1, 1.25, width - 4, 19, (40, 50, 49), 3)
                panel(x + width * 0.5, 1.2, 1.25, 0.48, 19, stone, 0)
                slab(x + width * 0.5 - 1.2, 1.4, 8, 0.33, 0.45, 3.8, (142, 132, 108), 8)
            if heritage:
                for j in range(10):
                    a, b = j * math.pi / 10, (j + 1) * math.pi / 10
                    mesh.face(
                        [
                            pt(
                                x + width * 0.5 + math.cos(t) * (width * 0.5 - r),
                                3,
                                z + 16 + math.sin(t) * (7 - r),
                            )
                            for t, r in ((a, 0), (b, 0), (b, 2), (a, 2))
                        ],
                        stone,
                    )
            elif level and (port or i % 2):
                slab(x, 0, z + 2, width, 7, 1.1, stone)
                panel(x, 7, z + 3, width, 6, (82, 104, 111), 3)
                panel(x, 7.1, z + 9, width, 0.64, stone, 0)
            elif not level:
                mesh.face(
                    [
                        pt(x, 1, z + 21),
                        pt(x + width, 1, z + 21),
                        pt(x + width, 8, z + 18),
                        pt(x, 8, z + 18),
                    ],
                    (131, 56, 38) if port else (43, 66, 64),
                )
