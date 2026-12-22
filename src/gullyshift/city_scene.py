"""Original, bounded roadside scenery for the four Pakistan circuits."""

import math
import random
from dataclasses import dataclass
from functools import lru_cache

from pygame import Vector2

# Colours are opaque and deliberately shared with the road renderer.
STONE = (120, 108, 86)
DARK = (56, 61, 55)
LEAF = (65, 94, 65)
LIGHT_LEAF = (88, 116, 76)
WATER = (67, 107, 111)


@dataclass(frozen=True)
class Theme:
    ground: tuple[int, int, int]
    water: tuple[int, int, int] | None
    trees: str
    buildings: tuple[str, ...]
    landmark: str
    ridge: tuple[int, int, int]


THEMES = {
    "canal_ring": Theme(
        (88, 99, 74), WATER, "broadleaf", ("garden_wall", "arcade"), "gate", (91, 109, 98)
    ),
    "karachi_seafront": Theme(
        (116, 110, 89), (55, 106, 119), "palm", ("pavilion", "lowrise"), "pavilion", (82, 109, 116)
    ),
    "islamabad_margalla": Theme(
        (82, 96, 75), None, "broadleaf", ("modern", "garden_wall"), "monument", (74, 98, 85)
    ),
    "murree_hill": Theme(
        (100, 90, 73), None, "pine", ("hill_house", "retaining"), "hill_house", (72, 88, 83)
    ),
}


@lru_cache(maxsize=32)
def model(kind):
    """Return local polygons in metres of game space, with z above the road."""
    faces = []

    def face(color, *coords):
        faces.append((color, coords))

    def box(x, y, w, d, bottom, top, color):
        c = tuple(max(0, round(v * 0.76)) for v in color)
        a, b, e, f = (x, y), (x + w, y), (x + w, y + d), (x, y + d)
        for p, q, shade in ((a, b, color), (b, e, c), (e, f, color), (f, a, c)):
            face(shade, (*p, bottom), (*q, bottom), (*q, top), (*p, top))
        face(color, (*a, top), (*b, top), (*e, top), (*f, top))

    if kind == "pit":
        box(-34, -13, 68, 26, 0, 4, STONE)
        box(-32, -11, 64, 22, 4, 23, (135, 123, 96))
        for x in (-27, -8, 11):
            box(x, -12, 15, 1, 5, 18, (65, 79, 74))
        box(-35, -14, 70, 28, 23, 26, (113, 108, 91))
        box(-35, -14, 70, 2, 20, 22, (188, 115, 63))
    elif kind == "bridge":
        for y in (-112, 104):
            box(-7, y, 14, 8, 0, 59, (139, 112, 78))
        box(-9, -112, 18, 224, 57, 63, (157, 125, 87))
        for x in (-9, 8):
            box(x, -112, 1, 224, 68, 70, STONE)
            for y in range(-108, 109, 12):
                box(x, y, 1, 1, 63, 69, STONE)
    elif kind == "broadleaf":
        box(-2, -2, 4, 4, 0, 20, (95, 72, 48))
        for x, y, z, radius in ((0, 0, 22, 13), (-8, 1, 20, 9), (7, -3, 23, 10)):
            ring = [
                (
                    x + radius * math.cos(i * math.tau / 7),
                    y + radius * math.sin(i * math.tau / 7),
                    z,
                )
                for i in range(7)
            ]
            for i in range(7):
                face(LEAF if i % 2 else LIGHT_LEAF, ring[i], ring[(i + 1) % 7], (x, y, z + radius))
    elif kind == "pine":
        box(-2, -2, 4, 4, 0, 14, (89, 69, 48))
        for z, radius in ((9, 13), (19, 11), (29, 8)):
            ring = [
                (radius * math.cos(i * math.tau / 6), radius * math.sin(i * math.tau / 6), z)
                for i in range(6)
            ]
            for i in range(6):
                face(
                    (48, 75, 58) if i % 2 else (68, 96, 70),
                    ring[i],
                    ring[(i + 1) % 6],
                    (0, 0, z + 18),
                )
    elif kind == "palm":
        box(-2, -2, 4, 4, 0, 31, (116, 89, 57))
        for i in range(8):
            a = i * math.tau / 8
            x, y = math.cos(a), math.sin(a)
            face(
                (75, 104, 70),
                (0, 0, 33),
                (x * 10 - y * 4, y * 10 + x * 4, 36),
                (x * 22, y * 22, 28),
                (x * 10 + y * 4, y * 10 - x * 4, 35),
            )
    elif kind == "garden_wall":
        box(-29, -3, 58, 6, 0, 15, (145, 111, 76))
        box(-30, -4, 60, 8, 15, 18, STONE)
        for x in (-27, -9, 9, 27):
            box(x - 2, -5, 4, 10, 0, 22, (158, 124, 85))
    elif kind in ("arcade", "gate"):
        size = 38 if kind == "gate" else 28
        for x in (-size, size - 8):
            box(x, -9, 8, 18, 0, 35, (153, 109, 73))
        box(-size, -9, size * 2, 18, 32, 39, (167, 126, 85))
        box(-size - 2, -10, size * 2 + 4, 20, 39, 42, STONE)
        for x in range(-size + 4, size - 3, 8):
            box(x, -9.6, 3, 1, 34, 37, (93, 72, 53))
        for x in (-size, size - 8):
            box(x - 1, -10, 10, 20, 27, 30, STONE)
        if kind == "arcade":
            box(-4, -9, 8, 18, 0, 32, (153, 109, 73))
    elif kind == "modern":
        box(-28, -16, 56, 32, 0, 32, (135, 140, 129))
        for z in (9, 18, 27):
            box(-25, -16.5, 50, 1, z, z + 3, (62, 91, 91))
    elif kind == "monument":
        box(-25, -20, 50, 40, 0, 5, STONE)
        for x in (-17, -6, 6, 17):
            face((165, 151, 123), (x - 4, -10, 5), (x + 4, 9, 5), (x * 0.5, 0, 44), (x - 2, -8, 24))
    elif kind == "pavilion":
        box(-22, -14, 44, 28, 0, 4, STONE)
        for x in (-18, 18):
            for y in (-10, 10):
                box(x - 2, y - 2, 4, 4, 4, 25, (170, 153, 114))
        box(-25, -17, 50, 34, 24, 28, (160, 131, 91))
        face(STONE, (-26, -18, 28), (26, -18, 28), (16, 0, 36), (-16, 0, 36))
        face((143, 124, 91), (-16, 0, 36), (16, 0, 36), (26, 18, 28), (-26, 18, 28))
    elif kind in ("lowrise", "hill_house"):
        box(-20, -14, 40, 28, 0, 22, (141, 120, 91))
        for x in (-14, -3, 8):
            box(x, -14.5, 6, 1, 8, 15, (60, 78, 74))
        face((103, 76, 56), (-24, -18, 22), (24, -18, 22), (20, 0, 33), (-20, 0, 33))
        face((122, 89, 64), (-20, 0, 33), (20, 0, 33), (24, 18, 22), (-24, 18, 22))
    elif kind == "retaining":
        box(-30, -4, 60, 8, 0, 17, (112, 102, 83))
        for x in range(-27, 30, 9):
            box(x, -4.5, 2, 9, 0, 19, (129, 118, 95))
    elif kind == "rail":
        for x in (-16, 0, 16):
            box(x, -1, 2, 2, 0, 10, (112, 113, 102))
        box(-17, -1, 35, 2, 7, 9, (151, 148, 130))
    elif kind == "sign":
        box(-1, -1, 2, 2, 0, 16, DARK)
        box(-8, -1, 16, 2, 13, 23, (61, 89, 78))
        face(
            (220, 210, 180),
            (-5, -1.1, 17),
            (1, -1.1, 17),
            (1, -1.1, 15),
            (6, -1.1, 18),
            (1, -1.1, 21),
            (1, -1.1, 19),
            (-5, -1.1, 19),
        )
    return tuple(faces)


@dataclass
class Prop:
    center: Vector2
    radius: float
    faces: tuple
    kind: str = ""
    height: float = 0


def place(kind, center, tangent, scale=1):
    side = Vector2(-tangent.y, tangent.x)
    faces = tuple(
        (color, tuple((center + (tangent * x + side * y) * scale, z * scale) for x, y, z in coords))
        for color, coords in model(kind)
    )
    return Prop(
        center,
        (48 if kind in ("gate", "arcade", "garden_wall", "retaining") else 32) * scale,
        faces,
        kind,
        max(z for _, vertices in faces for _, z in vertices),
    )


def make_scene(track):
    """Place authored landmarks and bounded repeats clear of every road segment."""
    theme = THEMES.get(track.id)
    if not theme or track.scenery is not None:
        return []
    props = []
    plan = [(0.035, -1, 110, theme.landmark)]
    landmarks = {
        "canal_ring": (0.14, 0.60),
        "karachi_seafront": (0.19, 0.57),
        "islamabad_margalla": (0.18, 0.61),
        "murree_hill": (0.19, 0.64),
    }
    if track.id == "canal_ring":
        for fraction in landmarks[track.id]:
            pos, tangent = track.sample(fraction * track.length)
            props.append(place("bridge", pos, tangent))
    else:
        fraction = landmarks[track.id][0]
        pos, tangent = track.sample(fraction * track.length)
        side = Vector2(-tangent.y, tangent.x)
        center = pos - side * (track.width / 2 + 130)
        landmark = place(theme.landmark, center, -tangent, 1.8)
        if track.nearest(center)[2] >= track.width / 2 + landmark.radius:
            props.append(landmark)
    pos, tangent = track.sample(track.length * 0.965)
    side = Vector2(-tangent.y, tangent.x)
    pit_center = pos - side * (track.width / 2 + 120)
    if track.nearest(pit_center)[2] >= track.width / 2 + 45:
        props.append(place("pit", pit_center, -tangent))
    for n in range(24):
        fraction = (n + 0.35) / 24
        sign = -1 if n % 2 else 1
        kind = theme.trees if n % 3 else theme.buildings[(n // 3) % len(theme.buildings)]
        offset = 52 if kind == theme.trees else 105
        if theme.water and sign > 0:
            kind, offset = theme.trees, 24
        plan.append((fraction, sign, offset, kind))
    # A second planting row gives the road a continuous sense of place.
    for n in range(64):
        fraction = (n + 0.43) / 64
        sign = 1 if n % 2 else -1
        if theme.water and sign > 0:
            offset, scale = 23, 0.85
        else:
            offset, scale = 43 + (n % 3) * 9, 1.15 + (n % 4) * 0.12
        pos, tangent = track.sample(fraction * track.length)
        side = Vector2(-tangent.y, tangent.x)
        center = pos + side * sign * (track.width / 2 + offset)
        radius = 16 * scale
        if track.nearest(center)[2] < track.width / 2 + radius + 3:
            continue
        if any(center.distance_to(p.center) < radius + p.radius for p in props):
            continue
        props.append(place(theme.trees, center, tangent * sign, scale))
    for n in range(10):
        plan.append(((n + 0.7) / 10, -1, 22, "sign" if n % 3 == 0 else "rail"))
    for fraction, sign, offset, kind in plan:
        pos, tangent = track.sample(fraction * track.length)
        side = Vector2(-tangent.y, tangent.x)
        center = pos + side * sign * (track.width / 2 + offset)
        radius = 16 if kind in ("broadleaf", "pine", "palm") else 36
        if kind in ("gate", "arcade", "garden_wall", "retaining"):
            radius = 48
        if track.nearest(center)[2] < track.width / 2 + radius + 5:
            continue
        if any(center.distance_to(p.center) < radius + p.radius for p in props):
            continue
        # Reverse the local frame on the far side so signs face the road.
        props.append(place(kind, center, tangent * (1 if sign > 0 else -1)))
    return props


def waterside_strips(track):
    """Water and promenade strips stay outside the drivable road."""
    theme = THEMES.get(track.id)
    if not theme or not theme.water or track.scenery is not None:
        return []
    strips = []
    for i, a in enumerate(track.path):
        b = track.path[(i + 1) % len(track.path)]
        tangent = (b - a).normalize()
        side = Vector2(-tangent.y, tangent.x)
        width = track.width / 2
        # Clip strips near another part of the circuit.
        center = (a + b) / 2 + side * (width + 82)
        if track.nearest(center)[2] < width + 28:
            continue
        for start, end, color in ((17, 38, STONE), (40, 280, theme.water)):
            strips.append(
                (
                    color,
                    (
                        a + side * (width + start),
                        b + side * (width + start),
                        b + side * (width + end),
                        a + side * (width + end),
                    ),
                )
            )
    return strips


@lru_cache(maxsize=8)
def horizon_art(track_id):
    """A seamless, original horizon strip with city-specific silhouettes."""
    import pygame

    theme = THEMES[track_id]
    rng = random.Random(100 + list(THEMES).index(track_id))
    surface = pygame.Surface((1280, 110), pygame.SRCALPHA)
    if track_id in ("islamabad_margalla", "murree_hill"):
        for layer, base in enumerate(((110, 128, 119), theme.ridge)):
            points = []
            for x in range(0, 1281, 8):
                t = math.tau * x / 1280
                wave = math.sin(3 * t + layer) * 13 + math.sin(7 * t) * 8 + math.sin(13 * t) * 3
                points.append((x, round(45 + layer * 24 + wave)))
            pygame.draw.polygon(surface, base, [*points, (1280, 110), (0, 110)])
        if track_id == "murree_hill":
            for x in range(0, 1280, 8):
                y = rng.randint(65, 85)
                pygame.draw.polygon(surface, (57, 78, 64), [(x - 5, 110), (x + 5, 110), (x, y)])
    elif track_id == "karachi_seafront":
        x = 0
        while x < 1280:
            width, height = rng.randint(14, 38), rng.randint(12, 49)
            pygame.draw.rect(surface, theme.ridge, (x, 110 - height, width, height))
            x += width + rng.randint(1, 5)
        pygame.draw.rect(surface, (75, 110, 119), (0, 99, 1280, 11))
    else:
        for x in range(0, 1280, 36):
            height = rng.randint(12, 33)
            pygame.draw.rect(surface, theme.ridge, (x, 110 - height, 32, height))
        for x in (190, 710, 1100):
            pygame.draw.rect(surface, theme.ridge, (x, 73, 54, 37))
            pygame.draw.polygon(
                surface,
                theme.ridge,
                [(x, 74), (x + 12, 60), (x + 27, 55), (x + 42, 60), (x + 54, 74)],
            )
    return surface


def road_furniture(track):
    """Guardrails and wall sections outside the collision boundary."""
    if track.id not in THEMES or track.scenery is not None:
        return []
    from gullyshift.track import visual_path

    path = visual_path(track.path)
    props = []
    for i, a in enumerate(path):
        b = path[(i + 1) % len(path)]
        tangent = (b - a).normalize()
        side = Vector2(-tangent.y, tangent.x)
        for sign in (-1, 1):
            if track.id == "canal_ring" and i % 8 > 3:
                continue
            if track.id == "islamabad_margalla" and i % 8 > 1:
                continue
            offset = side * sign * (track.width / 2 + 12)
            p, q = a + offset, b + offset
            center = (p + q) / 2
            color = (147, 142, 124) if track.id != "murree_hill" else (129, 121, 103)
            faces = [(color, ((p, 7), (q, 7), (q, 10), (p, 10)))]
            if track.id == "murree_hill":
                faces.append(((100, 92, 77), ((p, 0), (q, 0), (q, 5), (p, 5))))
            for t in (0.15, 0.75):
                foot = p.lerp(q, t)
                end = foot + tangent * 1.5
                faces.append((color, ((foot, 0), (end, 0), (end, 10), (foot, 10))))
            props.append(Prop(center, a.distance_to(b) / 2 + 12, tuple(faces)))
    return props


SIGN_LABELS = {
    "canal_ring": ("CANAL", "GARDENS", "BRIDGE"),
    "karachi_seafront": ("SEAFRONT", "PROMENADE", "COAST"),
    "islamabad_margalla": ("MARGALLA", "AVENUE", "HILLS"),
    "murree_hill": ("HILL RUN", "BEND 01", "BEND 02"),
}


@dataclass
class RoadSign:
    center: Vector2
    direction: Vector2
    label: str


def road_signs(track):
    if track.id not in SIGN_LABELS or track.scenery is not None:
        return []
    signs = []
    for fraction, label in zip((0.055, 0.34, 0.71), SIGN_LABELS[track.id], strict=True):
        pos, tangent = track.sample(track.length * fraction)
        side = Vector2(-tangent.y, tangent.x)
        center = pos - side * (track.width / 2 + 26)
        if track.nearest(center)[2] >= track.width / 2 + 15:
            signs.append(RoadSign(center, tangent, label))
    return signs


def sign_font(size):
    import pygame

    from gullyshift.resources import load_font

    if not pygame.font.get_init():
        pygame.font.init()
    return load_font(size)


@lru_cache(maxsize=96)
def sign_sprite(label, width, height):
    """Cache small, opaque roadside sign faces at quantised screen sizes."""
    import pygame

    surface = pygame.Surface((width, height))
    surface.fill((43, 77, 64))
    pygame.draw.rect(surface, (212, 206, 177), surface.get_rect(), max(1, height // 18))
    font = sign_font(max(8, round(height * 0.55)))
    text = font.render(label, True, (238, 229, 198))
    if text.get_width() > width - 4:
        text = pygame.transform.smoothscale(
            text, (width - 4, max(1, round(text.get_height() * (width - 4) / text.get_width())))
        )
    surface.blit(text, text.get_rect(center=surface.get_rect().center))
    return surface


def hillside_terrain(track):
    """Faceted roadside cuttings, kept outside the road and collision envelope."""
    if track.id not in ("islamabad_margalla", "murree_hill") or track.scenery is not None:
        return []
    murree = track.id == "murree_hill"
    colors = (
        ((105, 95, 77), (117, 106, 84), (83, 91, 67), (94, 101, 76))
        if murree
        else ((84, 98, 73), (92, 105, 79), (76, 94, 71), (83, 99, 75))
    )
    edges = []
    count = max(40, round(track.length / 45))
    for i in range(count):
        pos, tangent = track.sample(track.length * i / count)
        side = Vector2(-tangent.y, tangent.x)
        sign = 1 if (i // 12) % 2 else -1
        side *= sign
        width = track.width / 2
        wave = (math.sin(i * 0.71) + math.sin(i * 0.29)) / 2
        points = (
            (pos + side * (width + 30), 0),
            (pos + side * (width + 78 + wave * 9), (34 if murree else 14) + wave * 10),
            (pos + side * (width + 153 + wave * 16), (70 if murree else 32) + wave * 18),
        )
        if any(track.nearest(p)[2] < width + 16 for p, _ in points):
            edges.append(None)
        else:
            edges.append(points)
    terrain = []
    for i, edge in enumerate(edges):
        other = edges[(i + 1) % count]
        if not edge or not other or edge[0][0].distance_to(other[0][0]) > 100:
            continue
        faces = []
        for row in range(2):
            a, b, c, d = edge[row], other[row], other[row + 1], edge[row + 1]
            faces.append((colors[(i + row) % 4], (a, b, c)))
            faces.append((colors[(i + row + 1) % 4], (a, c, d)))
        center = (edge[1][0] + other[1][0]) / 2
        terrain.append(Prop(center, 115, tuple(faces)))
    return terrain


@lru_cache(maxsize=3)
def tree_template(kind):
    """Bake the original tree geometry into a small reusable billboard."""
    import pygame

    polygons = []
    for color, coords in model(kind):
        projected = [(x * 0.85 - y * 0.55, x * 0.30 + y * 0.38 - z) for x, y, z in coords]
        depth = sum(x + y + z * 0.3 for x, y, z in coords) / len(coords)
        polygons.append((depth, color, projected))
    xs = [x for _, _, points in polygons for x, _ in points]
    ys = [y for _, _, points in polygons for _, y in points]
    left, top = min(xs), min(ys)
    scale = 120 / (max(ys) - top)
    surface = pygame.Surface((math.ceil((max(xs) - left) * scale) + 2, 122), pygame.SRCALPHA)
    for _, color, points in sorted(polygons, key=lambda p: p[0]):
        pygame.draw.polygon(
            surface,
            color,
            [(round((x - left) * scale) + 1, round((y - top) * scale) + 1) for x, y in points],
        )
    return surface


@lru_cache(maxsize=192)
def tree_sprite(kind, height):
    import pygame

    source = tree_template(kind)
    return pygame.transform.smoothscale(
        source, (max(1, round(source.get_width() * height / source.get_height())), height)
    )
