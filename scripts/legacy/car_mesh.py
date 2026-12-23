"""Original low-poly vehicle bodywork in local coordinates."""

import math
from functools import lru_cache

from gullyshift.body_styles import STYLES
from gullyshift.garage import paint_shade
from gullyshift.vehicle import damage_marks


def rear_lamps(body):
    """Rear lamp outlines in unscaled body coordinates."""
    lamp = STYLES[body].lamp
    if lamp == "triple":
        return [((2.5, 6), (8.2, 6), (7.5, 8.5), (3, 8.5))]
    if lamp == "vertical":
        return [((5.5, 4), (8, 4), (8, 9), (5.5, 9))]
    if lamp == "tall":
        return [((6, 4), (8.2, 4), (8.2, 10), (6.5, 10))]
    if lamp == "swept":
        return [((3, 6), (7.8, 6), (7.2, 8.5), (3.8, 8))]
    if lamp == "square":
        return [((4, 5), (7.8, 5), (7.8, 8.5), (4, 8.5))]
    return [((3, 6), (7.8, 6), (7.8, 8.5), (3, 8.5))]


@lru_cache(maxsize=96)
def body_mesh(appearance, wheels=True):
    faces = []
    paint = appearance.color
    dark = paint_shade(paint, 0.68)
    light = paint_shade(paint, 1.12)
    glass = (45, 67, 72)
    trim = (29, 33, 34)

    def face(color, *points):
        faces.append((color, points))

    # Longitudinal body sections, with a sill, shoulder and bonnet bevel.
    length, width, height = STYLES[appearance.body].scale
    sections = [
        (-22, 8.0, 8.0),
        (-19, 10, 10),
        (-12, 10.2, 11),
        (4, 10.2, 11),
        (16, 9.7, 10),
        (22, 8.2, 8),
    ]

    def ring(x, w, z):
        return [
            (x, -w * 0.91, 3),
            (x, -w, z - 2),
            (x, -w * 0.82, z),
            (x, w * 0.82, z),
            (x, w, z - 2),
            (x, w * 0.91, 3),
        ]

    # Distinct nose, tail and shoulder profiles for each body family.
    sections[0] = (
        (-22, 8.0, 8.0),
        (-22, 9.1, 12.0),
        (-22, 8.7, 10.5),
        (-22, 8.0, 8.5),
        (-22, 8.4, 8.5),
        (-22, 8.8, 8.0),
    )[appearance.body]
    sections[-1] = (
        (22, 8.2, 8),
        (22, 8.0, 10),
        (22, 8.4, 9),
        (22, 8.2, 9),
        (22, 8.7, 8),
        (22, 9.0, 7.5),
    )[appearance.body]
    rings = [ring(*s) for s in sections]
    face(dark, *rings[0])
    face(paint, *rings[-1])
    for a, b in zip(rings, rings[1:], strict=False):
        for j in range(5):
            face((dark, paint, light, paint, dark)[j], a[j], b[j], b[j + 1], a[j + 1])
    rear, roof_a, roof_b, front, roof_z = STYLES[appearance.body].cabin
    face(
        light, (roof_a, -7, roof_z), (roof_b, -7, roof_z), (roof_b, 7, roof_z), (roof_a, 7, roof_z)
    )
    face(glass, (rear, -8, 11), (rear, 8, 11), (roof_a, 7, roof_z), (roof_a, -7, roof_z))
    face(glass, (front, -8, 11), (roof_b, -7, roof_z), (roof_b, 7, roof_z), (front, 8, 11))
    for sign in (-1, 1):
        face(
            glass,
            (rear, sign * 8, 11),
            (roof_a, sign * 7, roof_z),
            (roof_b, sign * 7, roof_z),
            (front, sign * 8, 11),
        )
        x = (roof_a + roof_b) / 2
        face(
            dark,
            (x, sign * 8.1, 11),
            (x, sign * 7.1, roof_z),
            (x + 1, sign * 7.1, roof_z),
            (x + 1, sign * 8.1, 11),
        )
        face(
            trim,
            (-19, sign * 10.2, 6),
            (18, sign * 10.2, 6),
            (18, sign * 10.2, 6.6),
            (-19, sign * 10.2, 6.6),
        )
        face(
            (165, 163, 145),
            (-4, sign * 10.3, 9),
            (-1, sign * 10.3, 9),
            (-1, sign * 10.3, 9.7),
            (-4, sign * 10.3, 9.7),
        )
        if wheels:
            for axle in (-14, 13):
                for radius, color, y in (
                    (5, trim, 10.4),
                    (3.1, (125, 132, 127), 10.5),
                    (1.1, trim, 10.6),
                ):
                    points = [
                        (
                            axle + radius * math.cos(i * math.tau / 16),
                            sign * y,
                            4 + radius * math.sin(i * math.tau / 16),
                        )
                        for i in range(16)
                    ]
                    face(color, *points)
                spokes = (5, 0, 8)[appearance.wheels]
                for spoke in range(spokes):
                    angle = spoke * math.tau / spokes
                    face(
                        (172, 174, 161),
                        *(
                            (
                                axle + r * math.cos(angle + a),
                                sign * 10.8,
                                4 + r * math.sin(angle + a),
                            )
                            for r, a in ((1, 0), (3, 0), (3, 0.28), (1, 0.4))
                        ),
                    )
    # Each reference has a different lamp and grille signature.
    lamp = STYLES[appearance.body].lamp
    for sign in (-1, 1):
        for outline in rear_lamps(appearance.body):
            face((183, 48, 30), *((-22.1, sign * y, z) for y, z in outline))
        if lamp == "triple":
            for y in (2.8, 4.5, 6.2):
                face(
                    (235, 222, 184),
                    (22.1, sign * y, 5.5),
                    (22.1, sign * (y + 1.3), 5.5),
                    (22.1, sign * (y + 1.3), 8),
                    (22.1, sign * y, 8),
                )
            continue
        if lamp == "swept":
            outline = ((3, 5), (8, 6), (7, 8.5), (3.5, 8))
        elif lamp == "square":
            outline = ((4, 5), (8, 5), (8, 8), (4, 8))
        elif lamp == "tall":
            outline = ((4, 5), (8, 5), (7.5, 9), (4, 9))
        else:
            outline = ((3, 5), (7.6, 5), (7.2, 8), (3, 8))
        face((232, 218, 171), *((22.1, sign * y, z) for y, z in outline))
    grille = STYLES[appearance.body].grille
    face(trim, (22.2, -3, 4), (22.2, 3, 4), (22.2, 3, 7), (22.2, -3, 7))
    face(trim, (-22.2, -3, 4), (-22.2, 3, 4), (-22.2, 3, 6), (-22.2, -3, 6))
    for z in (5.2, 6.2) if grille == "slats" else (5.6,) if grille in ("split", "wide") else (5.5,):
        face(
            (120, 123, 112), (22.3, -3, z), (22.3, 3, z), (22.3, 3, z + 0.25), (22.3, -3, z + 0.25)
        )
    if appearance.decal == 1:
        for y in (-4, 2):
            face(
                (236, 226, 196),
                (roof_a, y, roof_z + 0.2),
                (roof_b, y, roof_z + 0.2),
                (roof_b, y + 2, roof_z + 0.2),
                (roof_a, y + 2, roof_z + 0.2),
            )
            face(
                (236, 226, 196),
                (9, y, 10.8),
                (18, y, 9.7),
                (18, y + 2, 9.7),
                (9, y + 2, 10.8),
            )
    elif appearance.decal == 2:
        for y in (-10.3, 10.3):
            face((236, 226, 196), (-17, y, 5), (2, y, 5), (10, y, 9), (-9, y, 9))

    def scaled(points):
        return tuple((x * length, y * width, z * height) for x, y, z in points)

    return tuple((color, scaled(points)) for color, points in faces)


def damaged_mesh(appearance, damage):
    yield from body_mesh(appearance, wheels=False)
    yield from damage_marks(damage)


@lru_cache(maxsize=96)
def distant_mesh(appearance):
    """Reduced body geometry for cars too small to show wheel detail."""
    paint = appearance.color
    dark = paint_shade(paint, 0.7)
    light = paint_shade(paint, 1.1)
    length, width, height = STYLES[appearance.body].scale
    faces = (
        (dark, ((-22, -10, 3), (22, -10, 3), (22, -9, 9), (-22, -9, 9))),
        (dark, ((-22, 10, 3), (22, 10, 3), (22, 9, 9), (-22, 9, 9))),
        (paint, ((-22, -9, 9), (22, -9, 9), (22, 9, 9), (-22, 9, 9))),
        (dark, ((-22, -10, 3), (-22, 10, 3), (-22, 9, 9), (-22, -9, 9))),
        (paint, ((22, -10, 3), (22, 10, 3), (22, 9, 9), (22, -9, 9))),
        ((45, 67, 72), ((-15, -8, 10), (-15, 8, 10), (-8, 7, 17), (-8, -7, 17))),
        ((45, 67, 72), ((5, -8, 10), (5, 8, 10), (0, 7, 17), (0, -7, 17))),
        ((45, 67, 72), ((-15, -8, 10), (5, -8, 10), (0, -7, 17), (-8, -7, 17))),
        ((45, 67, 72), ((-15, 8, 10), (5, 8, 10), (0, 7, 17), (-8, 7, 17))),
        (light, ((-8, -7, 17), (0, -7, 17), (0, 7, 17), (-8, 7, 17))),
    )
    return tuple(
        (color, tuple((x * length, y * width, z * height) for x, y, z in points))
        for color, points in faces
    )
