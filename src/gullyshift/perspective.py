"""Near-plane clipped, heading-aligned street views."""

import math
import random

import pygame
from pygame import Vector2

from gullyshift import design as d
from gullyshift.body_styles import STYLES
from gullyshift.car_mesh import damaged_mesh, distant_mesh, rear_lamps
from gullyshift.city_scene import THEMES, horizon_art, sign_sprite, tree_sprite
from gullyshift.track import visual_path


class Perspective:
    def __init__(self, street):
        self.street = street
        path = visual_path(street.track.path)
        self.edges = []
        for i, p in enumerate(path):
            tangent = (path[(i + 1) % len(path)] - path[i - 1]).normalize()
            self.edges.append((p, Vector2(-tangent.y, tangent.x)))
        self.markings = []
        self.lamps = []
        distance = 0.0
        for i, a in enumerate(path):
            b = path[(i + 1) % len(path)]
            length = (b - a).length()
            if not length:
                continue
            tangent = (b - a).normalize()
            side = Vector2(-tangent.y, tangent.x)
            for spacing, items in ((35, self.markings), (180, self.lamps)):
                mark = math.ceil(distance / spacing) * spacing
                while mark < distance + length:
                    pos = a + tangent * (mark - distance)
                    items.append((pos, tangent, side))
                    mark += spacing
            distance += length
        # Seeded, world-space wear patches remain fixed to the road as the camera moves.
        rng = random.Random(street.track.seed + 93)
        self.road_wear = []
        for i, a in enumerate(path):
            b = path[(i + 1) % len(path)]
            tangent = (b - a).normalize()
            side = Vector2(-tangent.y, tangent.x)
            for _ in range(max(1, int((b - a).length() / 12))):
                center = a.lerp(b, rng.random()) + side * rng.uniform(
                    -street.track.width * 0.43, street.track.width * 0.43
                )
                length, width = rng.uniform(2, 9), rng.uniform(0.4, 2.4)
                points = [
                    center - tangent * length - side * width,
                    center + tangent * length - side * width * 0.5,
                    center + tangent * length * 0.5 + side * width,
                    center - tangent * length * 0.7 + side * width,
                ]
                self.road_wear.append(
                    (center, points, rng.choice(((62, 66, 67), (48, 53, 55), (69, 71, 70))))
                )
        self.trees = []
        for i, a in enumerate(path):
            b = path[(i + 1) % len(path)]
            tangent = (b - a).normalize()
            side = Vector2(-tangent.y, tangent.x)
            for distance in range(25, int((b - a).length()), 55):
                for sign in (-1, 1):
                    pos = (
                        a
                        + tangent * distance
                        + side * sign * (street.track.width / 2 + rng.uniform(32, 55))
                    )
                    self.trees.append((pos, rng.uniform(20, 34), rng.random()))
        self.tree_sprites = {}
        for variant in range(3):
            tree = pygame.Surface((64, 80), pygame.SRCALPHA)
            pygame.draw.polygon(tree, (82, 67, 46), [(29, 80), (35, 80), (34, 38), (30, 38)])
            for x, y, radius, color in (
                (19, 36, 16, (54, 83, 56)),
                (44, 32, 17, (65, 96, 62)),
                (30, 23, 21, (77, 108, 69)),
                (23, 15, 12, (90, 118, 73)),
            ):
                pygame.draw.circle(tree, color, (x + variant, y), radius)
            for size in range(8, 161, 8):
                self.tree_sprites[variant, size] = pygame.transform.smoothscale(
                    tree, (round(size * 0.8), size)
                )
        self.skyline = pygame.Surface((1280, 100), pygame.SRCALPHA)
        rng = random.Random(street.track.seed)
        x = 0
        while x < 1280:
            width = rng.randint(18, 48)
            tall = rng.randint(12, 42)
            pygame.draw.rect(self.skyline, (74, 88, 85), (x, 100 - tall, width, tall))
            x += width + rng.randint(1, 5)
        for x in (165, 615, 1020):
            color = (64, 80, 77)
            pygame.draw.rect(self.skyline, color, (x, 62, 74, 38))
            dome = [
                (x, 64),
                (x + 7, 49),
                (x + 20, 40),
                (x + 34, 35),
                (x + 37, 29),
                (x + 40, 35),
                (x + 54, 40),
                (x + 67, 49),
                (x + 74, 64),
            ]
            pygame.draw.polygon(self.skyline, color, dome)
            for tower in (x - 10, x + 78):
                pygame.draw.rect(self.skyline, color, (tower, 40, 6, 60))
                pygame.draw.polygon(
                    self.skyline, color, [(tower - 2, 40), (tower + 3, 29), (tower + 8, 40)]
                )

    def render(
        self,
        target,
        car,
        heading,
        mode,
        rear,
        gate,
        effects=None,
        vehicles=(),
        camera_position=None,
        fov=1,
    ):
        forward = Vector2(math.cos(heading), math.sin(heading))
        if rear:
            forward = -forward
            origin = car.position + Vector2(math.cos(heading), math.sin(heading)) * 20
            height, horizon = 65, 240
        else:
            distance, height, horizon = (100, 55, 220) if mode == 2 else (190, 95, 240)
            origin = (
                camera_position if camera_position is not None else car.position
            ) - forward * distance
        right = Vector2(-forward.y, forward.x)
        speed = car.speed_kmh
        # Widen the chase lens gradually as speed rises.
        focal = (680 if rear else 680 - min(95, speed * 0.45)) * (1.15, 1.0, 0.85)[fov]
        near = 12
        clip = target.get_clip()
        if effects and effects.shake:
            horizon += round(math.sin(effects.shake * 170) * effects.shake * 38)
        target.fill((130, 151, 153))
        pan = round((heading % math.tau) / math.tau * 1280) % 1280
        themed = bool(self.street.city_props)
        skyline = horizon_art(self.street.track.id) if themed else self.skyline
        target.blit(skyline, (-pan, horizon - 110))
        target.blit(skyline, (1280 - pan, horizon - 110))
        ground = THEMES[self.street.track.id].ground if themed else d.GROUND
        pygame.draw.rect(target, ground, (0, horizon, 1280, 720 - horizon))

        def camera_point(p, z):
            rel = p - origin
            return (rel.dot(right), rel.dot(forward), z)

        def polygon(color, vertices):
            # Clip in camera space before projection to avoid near-plane explosions.
            if all(v[1] >= near for v in vertices):
                clipped = vertices
            else:
                if all(v[1] < near for v in vertices):
                    return
                clipped = []
                for a, b in zip(vertices, vertices[1:] + vertices[:1], strict=True):
                    if a[1] >= near:
                        clipped.append(a)
                    if (a[1] >= near) != (b[1] >= near):
                        t = (near - a[1]) / (b[1] - a[1])
                        clipped.append(tuple(a[i] + t * (b[i] - a[i]) for i in range(3)))
            if len(clipped) < 3:
                return
            points = [
                (round(640 + x * focal / depth), round(horizon + (height - z) * focal / depth))
                for x, depth, z in clipped
            ]
            if max(p[0] for p in points) < 0 or min(p[0] for p in points) > 1280:
                return
            if max(p[1] for p in points) < clip.top or min(p[1] for p in points) > clip.bottom:
                return
            pygame.draw.polygon(target, color, points)

        def world(color, points, z=0):
            polygon(color, [camera_point(p, z) for p in points])

        for color, coords in self.street.water_strips:
            center = (coords[0] + coords[2]) * 0.5
            rel = center - origin
            if -150 < rel.dot(forward) < 1600 and abs(rel.dot(right)) < 1900:
                world(color, coords, 0)

        width = self.street.track.width / 2
        edges = self.edges
        segments = []
        for i, (a, side_a) in enumerate(edges):
            b, side_b = edges[(i + 1) % len(edges)]
            depth = ((a + b) * 0.5 - origin).dot(forward)
            if -300 < depth < 2000:
                segments.append((depth, a, b, side_a, side_b))
        for _, a, b, sa, sb in sorted(segments, key=lambda s: s[0], reverse=True):
            for w, color, z in (
                (width + 15, (132, 124, 106), 0),
                (width + 5, (211, 183, 136), 0.2),
                (width, d.ASPHALT, 0.4),
            ):
                world(color, [a - sa * w, b - sb * w, b + sb * w, a + sa * w], z)
        if self.street.quality:
            for center, patch, color in self.road_wear:
                rel = center - origin
                depth = rel.dot(forward)
                if 18 < depth < 650 and abs(rel.dot(right)) < depth * 1.2:
                    world(color, patch, 0.65)
        for i, (pos, tangent, side) in enumerate(self.markings):
            depth = (pos - origin).dot(forward)
            if not 12 < depth < 1500:
                continue
            if i % 2 == 0:
                world(
                    (153, 149, 133),
                    [pos - side, pos + tangent * 16 - side, pos + tangent * 16 + side, pos + side],
                    0.8,
                )
                for sign in (-1, 1):
                    line = pos + side * (width - 2) * sign
                    world(
                        (173, 168, 147),
                        [
                            line,
                            line + tangent * 30,
                            line + tangent * 30 + side * sign,
                            line + side * sign,
                        ],
                        0.85,
                    )
                    edge = pos + side * (width + 8) * sign
                    world(
                        d.ORANGE,
                        [
                            edge - side * 3,
                            edge + side * 3,
                            edge + side * 3 + tangent * 5,
                            edge - side * 3 + tangent * 5,
                        ],
                        0.8,
                    )

        for center, tangent in self.street.track.grid_slots():
            side = Vector2(-tangent.y, tangent.x)
            if not 12 < (center - origin).dot(forward) < 1500:
                continue
            for sign in (-1, 1):
                edge = center + side * 13 * sign
                a, b = edge - tangent * 20, edge + tangent * 20
                world((175, 167, 145), [a - side, b - side, b + side, a + side], 0.9)

        if effects:
            for pos, angle in effects.marks:
                end = pos - Vector2(1, 0).rotate_rad(angle) * 6
                side = Vector2(0, 1).rotate_rad(angle)
                world((40, 44, 44), [pos - side, end - side, end + side, pos + side], 1)

        buildings = []
        for item in self.street.buildings:
            x, y, w, h, tall, style = item
            center = Vector2(x + w / 2, y + h / 2)
            depth = (center - origin).dot(forward)
            if 0 < depth < 1700 and abs((center - origin).dot(right)) < depth * 1.2 + 180:
                buildings.append((depth, item))
        colors = d.CITY_PALETTES.get(self.street.track.id, d.CITY_PALETTES["canal_ring"])
        for depth, (x, y, w, h, tall, style) in sorted(buildings, reverse=True):
            base = [Vector2(a, b) for a, b in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
            low = [camera_point(p, 0) for p in base]
            top = [camera_point(p, tall) for p in base]
            faces = [(sum(low[j][1] for j in (i, (i + 1) % 4)) / 2, i) for i in range(4)]
            for _, i in sorted(faces, reverse=True):
                j = (i + 1) % 4
                # Only the two faces oriented toward the camera can be seen.
                edge = base[j] - base[i]
                outward = Vector2(edge.y, -edge.x)
                if outward.dot(origin - base[i]) <= 0:
                    continue
                polygon(
                    colors[style][0] if i % 2 else colors[style][1],
                    [low[i], low[j], top[j], top[i]],
                )
                for k in (
                    range(1, 4)
                    if self.street.quality and (clip.height == 720 or depth < 750)
                    else ()
                ):
                    a = base[i].lerp(base[j], k / 5)
                    b = base[i].lerp(base[j], (k + 0.55) / 5)
                    polygon(
                        (42, 54, 52),
                        [
                            camera_point(a, tall * 0.28),
                            camera_point(b, tall * 0.28),
                            camera_point(b, tall * 0.63),
                            camera_point(a, tall * 0.63),
                        ],
                    )
            polygon(colors[style][2], top)

        if self.street.track.scenery is not None:
            from gullyshift.studio_art import scenery_faces

            items = sorted(
                self.street.track.scenery,
                key=lambda obj: (Vector2(obj["x"], obj["y"]) - origin).dot(forward),
                reverse=True,
            )
            for item in items:
                for color, vertices in scenery_faces(item):
                    polygon(color, [camera_point(p, z) for p, z in vertices])
            for pos, sprite in getattr(self.street, "studio_images", ()):
                x, depth, _ = camera_point(pos, 0)
                if depth < near or depth > 1800:
                    continue
                scale = min(3, focal / depth / 4)
                size = (
                    max(1, round(sprite.get_width() * scale)),
                    max(1, round(sprite.get_height() * scale)),
                )
                image = pygame.transform.scale(sprite, size)
                px = round(640 + x * focal / depth)
                py = round(horizon + height * focal / depth)
                target.blit(image, image.get_rect(midbottom=(px, py)))
        for prop in sorted(
            self.street.city_props + self.street.furniture + self.street.terrain,
            key=lambda p: (p.center - origin).dot(forward),
            reverse=True,
        ):
            rel = prop.center - origin
            depth = rel.dot(forward)
            if (
                not -prop.radius < depth < 1400
                or abs(rel.dot(right)) > max(0, depth) * 1.2 + prop.radius
            ):
                continue
            if prop.kind in ("broadleaf", "pine", "palm") and depth > 20:
                x = round(640 + rel.dot(right) * focal / depth)
                y = round(horizon + height * focal / depth)
                size = min(320, max(8, round(prop.height * focal / depth / 4) * 4))
                sprite = tree_sprite(prop.kind, size)
                target.blit(sprite, sprite.get_rect(midbottom=(x, y)))
                continue
            faces = []
            for color, vertices in prop.faces:
                points = [camera_point(p, z) for p, z in vertices]
                faces.append((sum(p[1] + p[2] * 0.25 for p in points) / len(points), color, points))
            for _, color, points in sorted(faces, key=lambda face: face[0], reverse=True):
                polygon(color, points)
        if self.street.track.scenery is None and not themed:
            for pos, tall, variation in sorted(
                self.trees, key=lambda tree: (tree[0] - origin).dot(forward), reverse=True
            ):
                rel = pos - origin
                depth = rel.dot(forward)
                if not 20 < depth < 850 or abs(rel.dot(right)) > depth * 1.2:
                    continue
                x, _, _ = camera_point(pos, 0)
                px = round(640 + x * focal / depth)
                py = round(horizon + height * focal / depth)
                size = max(8, min(160, round(tall * focal / depth * 1.6 / 8) * 8))
                sprite = self.tree_sprites[min(2, int(variation * 3)), size]
                target.blit(sprite, sprite.get_rect(midbottom=(px, py)))
        for pos, tangent, side in self.lamps if self.street.track.scenery is None else ():
            depth = (pos - origin).dot(forward)
            if not 15 < depth < 1000 or abs((pos - origin).dot(right)) > depth * 1.1 + 100:
                continue
            for sign in (-1, 1):
                foot = pos + side * (width + 23) * sign
                tip = foot - side * 13 * sign
                polygon(
                    (49, 55, 53),
                    [
                        camera_point(foot - tangent, 0),
                        camera_point(foot + tangent, 0),
                        camera_point(foot + tangent, 54),
                        camera_point(foot - tangent, 54),
                    ],
                )
                polygon(
                    (221, 178, 112),
                    [
                        camera_point(foot, 54),
                        camera_point(tip, 54),
                        camera_point(tip, 51),
                        camera_point(foot, 51),
                    ],
                )
        if gate is not None:
            side = Vector2(-gate.direction.y, gate.direction.x) * gate.half_width
            a, b = gate.center - side, gate.center + side
            world(d.ORANGE, [a, b, b + gate.direction * 3, a + gate.direction * 3], 1)
            for p in (a, b):
                polygon(
                    d.ORANGE,
                    [
                        camera_point(p - Vector2(2, 0), 0),
                        camera_point(p + Vector2(2, 0), 0),
                        camera_point(p + Vector2(2, 0), 20),
                        camera_point(p - Vector2(2, 0), 20),
                    ],
                )

        for sign in self.street.signs:
            rel = sign.center - origin
            depth = rel.dot(forward)
            if not 20 < depth < 850 or sign.direction.dot(forward) < 0.25:
                continue
            x = round(640 + rel.dot(right) * focal / depth)
            if not -100 < x < 1380:
                continue
            y = round(horizon + (height - 32) * focal / depth)
            bottom = round(horizon + height * focal / depth)
            pygame.draw.line(
                target, (63, 68, 60), (x, y), (x, bottom), max(1, min(6, round(2 * focal / depth)))
            )
            w = min(240, max(8, round(44 * focal / depth / 8) * 8))
            h = min(96, max(8, round(16 * focal / depth / 8) * 8))
            sprite = sign_sprite(sign.label, w, h)
            target.blit(sprite, sprite.get_rect(midtop=(x, y)))

        def vehicle_model(car):
            f = Vector2(math.cos(car.heading), math.sin(car.heading))
            side = Vector2(-f.y, f.x)
            faces = []
            distance = (car.position - origin).dot(forward)
            mesh = (
                distant_mesh(car.appearance)
                if distance > 160
                else damaged_mesh(car.appearance, car.damage)
            )
            for color, coords in mesh:
                vertices = [camera_point(car.position + f * x + side * y, z) for x, y, z in coords]
                depth = sum(p[1] for p in vertices) / len(vertices)
                faces.append((depth, color, vertices))
            length, width, scale_z = STYLES[car.appearance.body].scale

            def add(coords, color):
                vertices = [camera_point(car.position + f * x + side * y, z) for x, y, z in coords]
                faces.append((sum(p[1] for p in vertices) / len(vertices), color, vertices))

            for axle in (-14, 13) if distance <= 160 else ():
                steer = car.steer_angle if axle > 0 else 0
                for sign in (-1, 1):

                    def wheel_point(u, v, z, axle=axle, sign=sign, steer=steer):
                        x = axle * length + u * math.cos(steer) - v * math.sin(steer)
                        y = sign * 10.6 * width + u * math.sin(steer) + v * math.cos(steer)
                        return x, y, z

                    for radius, color in (
                        (5, (26, 29, 30)),
                        (3.3, (114, 120, 117)),
                        (1, (40, 44, 44)),
                    ):
                        add(
                            [
                                wheel_point(
                                    radius * math.cos(t * math.tau / 16),
                                    0,
                                    4 + radius * math.sin(t * math.tau / 16),
                                )
                                for t in range(16)
                            ],
                            color,
                        )
                    spokes = (5, 0, 8)[car.appearance.wheels] if self.street.quality else 0
                    for spoke in range(spokes):
                        a = car.wheel_phase + spoke * math.tau / spokes
                        add(
                            [
                                wheel_point(
                                    r * math.cos(a + offset),
                                    0.04 * sign,
                                    4 + r * math.sin(a + offset),
                                )
                                for r, offset in ((1, 0), (3.1, 0), (3.1, 0.27), (1, 0.4))
                            ],
                            (170, 174, 164),
                        )
            for sign in (-1, 1):
                for outline in rear_lamps(car.appearance.body):
                    add(
                        [(-22.3 * length, y * width * sign, z * scale_z) for y, z in outline],
                        (255, 72, 34) if car.braking else (183, 48, 30),
                    )
            if car.reversing:
                for sign in (-1, 1):
                    add(
                        [
                            (-22.4 * length, y * width * sign, z * scale_z)
                            for y, z in ((3.1, 4.5), (4.5, 4.5), (4.5, 5.6), (3.1, 5.6))
                        ],
                        (245, 230, 188),
                    )
            # Contact shadow sits on the road below the chassis.
            world(
                (35, 38, 36),
                [
                    car.position + f * x + side * y
                    for x, y in ((-24, -12), (24, -12), (24, 12), (-24, 12))
                ],
                1.1,
            )
            for _, color, vertices in sorted(faces, key=lambda face: face[0], reverse=True):
                polygon(color, vertices)

        visible = list(vehicles)
        if not rear:
            visible.append(car)
        for other in sorted(
            visible, key=lambda item: camera_point(item.position, 0)[1], reverse=True
        ):
            x, depth, z = camera_point(other.position, 0)
            if near <= depth <= 3000 and abs(x) < depth * 1.2:
                vehicle_model(other)

        if effects:
            for piece in effects.debris:
                x, depth, _ = camera_point(piece.position, 0)
                if near < depth < 1600:
                    px = round(640 + x * focal / depth)
                    py = round(horizon + (height - 3 - piece.age * 8) * focal / depth)
                    if 0 <= px < 1280 and 0 <= py < 720:
                        pygame.draw.circle(target, (239, 160, 82), (px, py), 2)
            for puff in effects.puffs:
                x, depth, z = camera_point(puff.position, puff.age * 12)
                if depth < near:
                    continue
                px = round(640 + x * focal / depth)
                py = round(horizon + (height - z) * focal / depth)
                radius = min(35, max(1, round((2 + puff.age * 9) * focal / depth / 3)))
                if -radius < px < 1280 + radius and -radius < py < 720 + radius:
                    pygame.draw.circle(target, (122, 124, 116), (px, py), radius)
