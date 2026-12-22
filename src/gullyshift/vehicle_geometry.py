"""Original unbranded vehicle forms from verified overall dimensions.

Lengths are in 0.1 m game units. Shapes are hand-authored interpretations,
not manufacturer CAD or road-test specifications.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Dimensions:
    length: float
    width: float
    height: float
    wheelbase: float
    radius: float
    tyre: float
    # rear deck, rear roof edge, front roof edge, base of windscreen
    cabin: tuple[float, float, float, float]
    belt: float
    nose: float
    tail: float


DIMENSIONS = (
    Dimensions(33.95, 14.75, 14.9, 24.6, 2.8, 1.45, (-0.94, -0.81, 0.18, 0.57), 0.58, 0.43, 0.51),
    Dimensions(36, 14.75, 16.7, 24, 2.8, 1.45, (-0.97, -0.88, 0.34, 0.66), 0.55, 0.44, 0.55),
    Dimensions(36, 16, 15.4, 24.25, 2.85, 1.65, (-0.94, -0.72, 0.22, 0.65), 0.58, 0.43, 0.52),
    Dimensions(40.5, 16.1, 13.85, 24, 2.9, 1.65, (-0.55, -0.36, 0.15, 0.48), 0.61, 0.52, 0.58),
    Dimensions(47.6, 17.55, 14, 27.3, 3.15, 1.95, (-0.63, -0.35, 0.14, 0.48), 0.63, 0.50, 0.56),
    Dimensions(47.3, 17.75, 14.35, 28.5, 3.15, 2.05, (-0.69, -0.36, 0.12, 0.48), 0.63, 0.46, 0.57),
)


def body(mesh, appearance):
    spec = DIMENSIONS[appearance.body]
    length, width, height = spec.length / 2, spec.width / 2, spec.height
    belt = height * spec.belt
    paint = appearance.color
    black = (29, 32, 35)
    glass = (47, 66, 72)
    silver = (174, 182, 183)
    rear, roof_rear, roof_front, front = spec.cabin
    # Closely spaced cross-sections preserve separate nose/tail and pronounced arches.
    positions = sorted(
        set(
            [
                -1,
                -0.98,
                -0.94,
                -0.88,
                -0.76,
                -0.58,
                -0.4,
                -0.2,
                0,
                0.2,
                0.4,
                0.58,
                0.76,
                0.88,
                0.94,
                0.98,
                1,
            ]
            + [
                (a + s) / length
                for a in (-spec.wheelbase / 2, spec.wheelbase / 2)
                for s in (
                    -spec.radius - 0.4,
                    -spec.radius * 0.7,
                    0,
                    spec.radius * 0.7,
                    spec.radius + 0.4,
                )
                if -length < a + s < length
            ]
        )
    )

    def shell(t):
        x = t * length
        end = abs(t)
        shoulder = width * (1 - 0.10 * max(0, (end - 0.76) / 0.24) ** 2)
        top = belt
        if t > front:
            top = belt + (height * spec.nose - belt) * ((t - front) / (1 - front)) ** 1.2
        elif t < rear:
            top = belt + (height * spec.tail - belt) * ((rear - t) / (rear + 1))
        # Cut arches into side skirt rather than pushing tyres through the panels.
        lower = height * 0.13
        for axle in (-spec.wheelbase / 2, spec.wheelbase / 2):
            distance = abs(x - axle)
            radius = spec.radius + 0.37
            if distance < radius:
                lower = max(lower, spec.radius + (radius**2 - distance**2) ** 0.5)
        lower = min(lower, top - 0.38)
        return [
            (x, -shoulder * 0.90, lower),
            (x, -shoulder, lower + 0.22),
            (x, -shoulder, top - 0.55),
            (x, -shoulder * 0.95, top - 0.12),
            (x, -shoulder * 0.76, top),
            (x, 0, top + 0.16),
            (x, shoulder * 0.76, top),
            (x, shoulder * 0.95, top - 0.12),
            (x, shoulder, top - 0.55),
            (x, shoulder, lower + 0.22),
            (x, shoulder * 0.90, lower),
        ]

    # Run full continuous body shell; roof and glass form distinct surfaces.
    rings = [shell(t) for t in positions]
    for a, b in zip(rings, rings[1:], strict=False):
        for i in range(len(a) - 1):
            mesh.face((a[i], b[i], b[i + 1], a[i + 1]), paint, 2)
    for ring in (rings[0], rings[-1]):
        mesh.face(ring, paint, 2)

    def panel(points, color=paint, material=2):
        mesh.face(points, color, material)

    # Glass flows through separate windscreen, rear window and side windows;
    # frame bars remain in the body colour.
    roof_width = width * (0.77 if appearance.body >= 3 else 0.84)
    cabin_width = width * 0.91
    for side in (-1, 1):
        a = (rear * length, side * cabin_width, belt + 0.1)
        b = (roof_rear * length, side * roof_width, height - 0.35)
        c = (roof_front * length, side * roof_width, height - 0.35)
        d = (front * length, side * cabin_width, belt + 0.1)
        panel((a, b, c, d), black, 3)

        def lerp(p, q, t):
            return tuple(v + (w - v) * t for v, w in zip(p, q, strict=True))

        # Individual side glazing with pillars, framing and a separate quarter-light.
        for lo, hi in ((0.045, 0.48), (0.53, 0.94)):
            p, q = lerp(a, d, lo), lerp(a, d, hi)
            r, s = lerp(b, c, hi), lerp(b, c, lo)
            panel(
                tuple(
                    (x, y + side * 0.045, z)
                    for x, y, z in (
                        lerp(p, s, 0.10),
                        lerp(q, r, 0.10),
                        lerp(r, q, 0.08),
                        lerp(s, p, 0.08),
                    )
                ),
                glass,
                3,
            )
        panel((lerp(a, d, 0.48), lerp(a, d, 0.53), lerp(b, c, 0.53), lerp(b, c, 0.48)), paint, 2)
        # door gaps/trim and handles on both sides
        for t in (-0.08, 0.39):
            x = t * length
            panel(
                [
                    (x, side * (width + 0.04), 2.25),
                    (x + 0.11, side * (width + 0.04), 2.25),
                    (x + 0.11, side * (width + 0.04), belt - 0.6),
                    (x, side * (width + 0.04), belt - 0.6),
                ],
                black,
            )
            mesh.box(x - 2, side * width - 0.15, belt - 0.83, 1.6, 0.30, 0.33, silver, 2)
        mesh.box(
            front * length - 1.2, side * (width + 0.35) - 0.6, belt + 0.7, 2.1, 1.2, 0.85, paint, 2
        )
        panel(
            [
                (front * length - 1.25, side * (width + 0.35) - 0.45, belt + 0.8),
                (front * length - 1.25, side * (width + 0.35) + 0.45, belt + 0.8),
                (front * length - 1.25, side * (width + 0.35) + 0.45, belt + 1.45),
                (front * length - 1.25, side * (width + 0.35) - 0.45, belt + 1.45),
            ],
            glass,
            3,
        )
    for bottom, top in ((rear, roof_rear), (front, roof_front)):
        panel(
            [
                (bottom * length, -cabin_width, belt + 0.12),
                (bottom * length, cabin_width, belt + 0.12),
                (top * length, roof_width, height - 0.4),
                (top * length, -roof_width, height - 0.4),
            ],
            glass,
            3,
        )
        # Narrow frame across base of glazing, distinct deck line.
        panel(
            [
                (bottom * length - 0.07, -cabin_width, belt + 0.13),
                (bottom * length - 0.07, cabin_width, belt + 0.13),
                (bottom * length + 0.12, cabin_width, belt + 0.25),
                (bottom * length + 0.12, -cabin_width, belt + 0.25),
            ],
            black,
        )
    # Raised curved roof using a transverse crown and rounded leading edges.
    for i in range(8):
        y0 = -roof_width + 2 * roof_width * i / 8
        y1 = -roof_width + 2 * roof_width * (i + 1) / 8
        z0 = height - 0.35 * (y0 / roof_width) ** 2
        z1 = height - 0.35 * (y1 / roof_width) ** 2
        panel(
            [
                (roof_rear * length, y0, z0),
                (roof_front * length, y0, z0),
                (roof_front * length, y1, z1),
                (roof_rear * length, y1, z1),
            ]
        )
    # Face detailing follows each generation's independent light geometry.
    for sign in (-1, 1):

        def face_at(t, coords, color, mat, sign=sign):
            panel([(t * length, sign * y * width, z * height) for y, z in coords], color, mat)

        rear_shapes = (
            ((0.62, 0.20), (0.86, 0.20), (0.86, 0.47), (0.62, 0.47)),
            ((0.70, 0.20), (0.91, 0.20), (0.91, 0.52), (0.70, 0.52)),
            ((0.52, 0.39), (0.91, 0.36), (0.85, 0.52), (0.58, 0.54)),
            ((0.42, 0.37), (0.88, 0.37), (0.88, 0.53), (0.42, 0.53)),
            ((0.18, 0.40), (0.88, 0.40), (0.88, 0.53), (0.18, 0.53)),
            ((0.39, 0.38), (0.89, 0.35), (0.80, 0.53), (0.47, 0.52)),
        )
        fronts = (
            ((0.42, 0.30), (0.90, 0.32), (0.85, 0.44), (0.54, 0.45)),
            ((0.44, 0.31), (0.90, 0.31), (0.90, 0.45), (0.44, 0.45)),
            ((0.40, 0.28), (0.88, 0.34), (0.78, 0.46), (0.40, 0.40)),
            ((0.46, 0.35), (0.90, 0.35), (0.90, 0.49), (0.46, 0.49)),
            ((0.31, 0.33), (0.87, 0.33), (0.89, 0.46), (0.32, 0.46)),
            ((0.31, 0.31), (0.91, 0.36), (0.77, 0.46), (0.36, 0.43)),
        )
        face_at(-1.002, rear_shapes[appearance.body], (125, 17, 24), 4)
        low, _high = (
            min(z for _, z in rear_shapes[appearance.body]),
            max(z for _, z in rear_shapes[appearance.body]),
        )
        y0, y1 = (
            min(y for y, _ in rear_shapes[appearance.body]),
            max(y for y, _ in rear_shapes[appearance.body]),
        )
        face_at(
            -1.004,
            (
                (y0 + 0.03, low + 0.045),
                (y1 - 0.04, low + 0.045),
                (y1 - 0.04, low + 0.087),
                (y0 + 0.03, low + 0.087),
            ),
            (230, 58, 46),
            4,
        )
        face_at(1.003, fronts[appearance.body], (199, 210, 212), 3)
        for offset in (0.58, 0.73):
            face_at(
                1.006,
                ((offset, 0.34), (offset + 0.09, 0.34), (offset + 0.09, 0.40), (offset, 0.40)),
                (230, 227, 198),
                4,
            )
    for end in (-1, 1):
        t = end * 1.004
        x = t * length
        w = width * (0.44 if end == 1 else 0.23)
        panel(
            [
                (x, -w, height * 0.18),
                (x, w, height * 0.18),
                (x, w, height * 0.30),
                (x, -w, height * 0.30),
            ],
            black,
        )
        if end == 1:
            for i in range(4):
                z = height * (0.20 + i * 0.026)
                panel(
                    [
                        (x + 0.02, -w, z),
                        (x + 0.02, w, z),
                        (x + 0.02, w, z + 0.055),
                        (x + 0.02, -w, z + 0.055),
                    ],
                    silver,
                )
        else:
            panel(
                [
                    (x - 0.03, -w, height * 0.32),
                    (x - 0.03, w, height * 0.32),
                    (x - 0.03, w, height * 0.43),
                    (x - 0.03, -w, height * 0.43),
                ],
                (202, 204, 190),
                2,
            )
            # Recessed plate glyph-like strokes and dual lower reflectors.
            for j in range(6):
                y = -w * 0.72 + j * w * 0.25
                panel(
                    [
                        (x - 0.06, y, height * 0.34),
                        (x - 0.06, y + 0.22, height * 0.34),
                        (x - 0.06, y + 0.22, height * 0.40),
                        (x - 0.06, y, height * 0.40),
                    ],
                    black,
                )
    # Custom paint graphics remain geometry, attached to the visible body.
    if appearance.decal == 1:
        for side in (-1, 1):
            y = side * roof_width * 0.35
            panel(
                [
                    (roof_rear * length, y - 0.4, height + 0.015),
                    (roof_front * length, y - 0.4, height + 0.015),
                    (roof_front * length, y + 0.4, height + 0.015),
                    (roof_rear * length, y + 0.4, height + 0.015),
                ],
                (235, 230, 211),
                2,
            )
    elif appearance.decal == 2:
        for side in (-1, 1):
            y = side * (width + 0.02)
            panel(
                [
                    (-length * 0.44, y, belt - 0.7),
                    (length * 0.40, y, belt - 2.5),
                    (length * 0.38, y, belt - 1.6),
                    (-length * 0.38, y, belt - 0.3),
                ],
                (235, 230, 211),
                2,
            )
    return mesh
